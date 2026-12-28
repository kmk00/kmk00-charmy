#!/usr/bin/env python3
"""Charmy local TTS worker — Qwen3-TTS (CustomVoice + Base zero-shot clone).

Run from the repository root:

    uv run --project services/tts-qwen python worker.py --host 127.0.0.1 --port 8765

Endpoints (see .docs/CONTRACT.md §5):
    GET  /health      -> {"ok": true, "engine": "qwen3-tts", "loaded": bool, "models": {...}}
    POST /synthesize  -> 200 audio/wav (PCM16 mono, model sample rate, 24 kHz) + header X-Synth-Ms
                        JSON body:
                        {"text": "...", "language": "Japanese",
                         "mode": "custom" | "clone",
                         "speaker": "Ono_Anna",          # custom only
                         "instruct": null,                # optional, 1.7B CustomVoice only
                         "ref_audio": "/abs/path.wav",    # clone only (local path or http(s) URL)
                         "ref_text": "..."}               # clone only (transcript of ref audio)
    POST /unload      -> unloads models, frees VRAM

Environment variables:
    CHARMY_TTS_MODEL       "0.6B" (default) or "1.7B"
    CHARMY_TTS_DEVICE      "cuda:0" (default if CUDA available), "cpu", ...
    CHARMY_TTS_DTYPE       "bfloat16" (default on CUDA), "float16", "float32"
    CHARMY_TTS_ATTN        "sdpa" (default, no flash-attn needed), "eager", "flash_attention_2"
    CHARMY_TTS_MODELS_DIR  optional local dir containing Qwen3-TTS-12Hz-<size>-CustomVoice / -Base
    CHARMY_TTS_HF_HOME     optional HF cache dir (sets HF_HOME before importing HF libs)
    CHARMY_TTS_MAX_NEW_TOKENS  optional cap for generated codec tokens (default: model config, 2048)
    CHARMY_TTS_CLONE_NON_STREAMING  "1" (default) / "0" — non_streaming_mode for clone mode
"""
from __future__ import annotations

import argparse
import gc
import io
import logging
import os
import sys
import threading
import time
import traceback
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# Allow overriding the HF cache before huggingface_hub / transformers are imported.
if os.environ.get("CHARMY_TTS_HF_HOME"):
    os.environ.setdefault("HF_HOME", os.environ["CHARMY_TTS_HF_HOME"])

import numpy as np  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse, Response  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402
import uvicorn  # noqa: E402

log = logging.getLogger("charmy-tts")

VALID_SIZES = {"0.6b": "0.6B", "1.7b": "1.7B"}
MODES = ("custom", "clone")
DEFAULT_SPEAKER = "Ono_Anna"
DEFAULT_LANGUAGE = "Japanese"


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
@dataclass
class Config:
    size: str
    device: str
    dtype: str
    attn: str
    models_dir: str | None
    max_new_tokens: int | None
    clone_non_streaming: bool

    @classmethod
    def from_env(cls) -> "Config":
        raw = os.environ.get("CHARMY_TTS_MODEL", "0.6B").strip().lower()
        # Accept "0.6B", "0.6b", "Qwen/...0.6B-..." style values.
        if "1.7b" in raw:
            size = "1.7B"
        elif "0.6b" in raw:
            size = "0.6B"
        else:
            raise SystemExit(
                f"Invalid CHARMY_TTS_MODEL={raw!r}: expected '0.6B' or '1.7B'"
            )

        dtype = os.environ.get("CHARMY_TTS_DTYPE", "").strip().lower()
        device = os.environ.get("CHARMY_TTS_DEVICE", "").strip()
        if not device:
            try:
                import torch

                device = "cuda:0" if torch.cuda.is_available() else "cpu"
            except Exception:
                device = "cpu"
        if not dtype:
            dtype = "float32" if device == "cpu" else "bfloat16"

        max_tokens = os.environ.get("CHARMY_TTS_MAX_NEW_TOKENS", "").strip()
        return cls(
            size=size,
            device=device,
            dtype=dtype,
            attn=os.environ.get("CHARMY_TTS_ATTN", "sdpa").strip() or "sdpa",
            models_dir=os.environ.get("CHARMY_TTS_MODELS_DIR") or None,
            max_new_tokens=int(max_tokens) if max_tokens else None,
            clone_non_streaming=os.environ.get("CHARMY_TTS_CLONE_NON_STREAMING", "1")
            not in ("0", "false", "False"),
        )

    def repo_id(self, kind: str) -> str:
        name = f"Qwen3-TTS-12Hz-{self.size}-{kind}"
        if self.models_dir:
            local = Path(self.models_dir) / name
            if local.is_dir():
                return str(local)
        return f"Qwen/{name}"


# --------------------------------------------------------------------------- #
# Engine (lazy loading + prompt cache)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class CloneKey:
    source: str
    ref_text: str | None
    x_vector_only: bool
    mtime_ns: int | None = None
    size: int | None = None


@dataclass
class EngineState:
    custom_model: Any = None
    base_model: Any = None
    clone_cache: dict[CloneKey, Any] = field(default_factory=dict)
    load_ms: dict[str, float] = field(default_factory=dict)
    last_error: str | None = None


class Engine:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.state = EngineState()
        self.lock = threading.Lock()

    # -- helpers ---------------------------------------------------------- #
    def _dtype(self):
        import torch

        return {
            "bfloat16": torch.bfloat16,
            "float16": torch.float16,
            "float32": torch.float32,
        }[self.cfg.dtype]

    def _load(self, kind: str):
        """kind: 'custom' or 'base'. Must be called with self.lock held."""
        from qwen_tts import Qwen3TTSModel

        repo = self.cfg.repo_id("CustomVoice" if kind == "custom" else "Base")
        attn = self.cfg.attn
        if attn == "flash_attention_2":
            try:
                import flash_attn  # noqa: F401
            except Exception:
                log.warning("flash_attention_2 requested but flash-attn is not importable; falling back to sdpa")
                attn = "sdpa"

        log.info("loading %s model %s on %s (dtype=%s, attn=%s)", kind, repo, self.cfg.device, self.cfg.dtype, attn)
        t0 = time.perf_counter()
        kwargs: dict[str, Any] = {
            "device_map": self.cfg.device,
            "dtype": self._dtype(),
            "attn_implementation": attn,
        }
        try:
            model = Qwen3TTSModel.from_pretrained(repo, **kwargs)
        except Exception as e:
            # SDPA is not supported on every architecture/transformers combo; fall back to eager once.
            msg = str(e).lower()
            if attn == "sdpa" and ("sdpa" in msg or "attention" in msg):
                log.warning("loading with sdpa failed (%s); retrying with eager attention", e)
                kwargs["attn_implementation"] = "eager"
                model = Qwen3TTSModel.from_pretrained(repo, **kwargs)
            else:
                raise
        ms = (time.perf_counter() - t0) * 1000.0
        self.state.load_ms[kind] = round(ms, 1)
        if kind == "custom":
            self.state.custom_model = model
        else:
            self.state.base_model = model
        log.info("loaded %s model in %.0f ms", kind, ms)
        return model

    def _get(self, kind: str):
        """Lazy getter. Caller must hold self.lock."""
        state = self.state
        model = state.custom_model if kind == "custom" else state.base_model
        if model is None:
            model = self._load(kind)
        return model

    def _gen_kwargs(self) -> dict[str, Any]:
        if self.cfg.max_new_tokens:
            return {"max_new_tokens": self.cfg.max_new_tokens}
        return {}

    # -- public API ------------------------------------------------------- #
    def loaded(self) -> bool:
        return self.state.custom_model is not None or self.state.base_model is not None

    def health_info(self) -> dict[str, Any]:
        s = self.state
        return {
            "size": self.cfg.size,
            "device": self.cfg.device,
            "dtype": self.cfg.dtype,
            "attn": self.cfg.attn,
            "custom_repo": self.cfg.repo_id("CustomVoice"),
            "base_repo": self.cfg.repo_id("Base"),
            "default_speaker": DEFAULT_SPEAKER,
            "custom_loaded": s.custom_model is not None,
            "base_loaded": s.base_model is not None,
            "supports_instruct": self.cfg.size == "1.7B",
            "sample_rate": 24000,
            "load_ms": s.load_ms,
            "clone_prompts_cached": len(s.clone_cache),
            "last_error": s.last_error,
        }

    def unload(self) -> None:
        with self.lock:
            self.state.custom_model = None
            self.state.base_model = None
            self.state.clone_cache.clear()
            self.state.load_ms.clear()
            self._free_memory()

    @staticmethod
    def _free_memory() -> None:
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
        except Exception:
            pass

    @staticmethod
    def _clone_key(ref_audio: str, ref_text: str | None, x_vector_only: bool) -> CloneKey:
        u = urlparse(ref_audio)
        if u.scheme in ("http", "https"):
            return CloneKey(ref_audio, ref_text, x_vector_only)
        # For local files include size/mtime so an edited reference re-builds the prompt.
        try:
            st = os.stat(os.path.expanduser(ref_audio))
            return CloneKey(os.path.abspath(os.path.expanduser(ref_audio)), ref_text, x_vector_only, st.st_mtime_ns, st.st_size)
        except OSError:
            return CloneKey(ref_audio, ref_text, x_vector_only)

    def synthesize(self, req: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
        """Returns (wav_bytes, headers). Raises ValueError for bad requests."""
        # Validate before taking the lock.
        text = req.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("'text' must be a non-empty string")
        mode = req.get("mode", "custom")
        if mode not in MODES:
            raise ValueError(f"'mode' must be one of {list(MODES)}, got {mode!r}")
        language = req.get("language") or DEFAULT_LANGUAGE
        if not isinstance(language, str):
            raise ValueError("'language' must be a string")
        speaker = req.get("speaker") or DEFAULT_SPEAKER
        instruct = req.get("instruct")
        if instruct is not None and not isinstance(instruct, str):
            raise ValueError("'instruct' must be a string or null")
        instruct = (instruct or "").strip() or None
        ref_audio = req.get("ref_audio")
        ref_text = req.get("ref_text")
        if ref_text is not None and not isinstance(ref_text, str):
            raise ValueError("'ref_text' must be a string or null")
        ref_text = (ref_text or "").strip() or None
        x_vector_only = bool(req.get("x_vector_only", False))

        if mode == "clone":
            if not isinstance(ref_audio, str) or not ref_audio.strip():
                raise ValueError("'ref_audio' is required in clone mode")
            u = urlparse(ref_audio)
            if u.scheme not in ("http", "https"):
                p = Path(os.path.expanduser(ref_audio))
                if not p.is_file():
                    raise ValueError(f"ref_audio file not found: {ref_audio}")
            if not ref_text:
                # Base model can still clone from speaker embedding only, with lower similarity.
                x_vector_only = True
                log.warning("clone mode without ref_text: falling back to x_vector_only_mode=True (lower similarity)")
        if mode == "custom" and not isinstance(speaker, str):
            raise ValueError("'speaker' must be a string")

        with self.lock:
            t_all = time.perf_counter()
            try:
                if mode == "custom":
                    model = self._get("custom")
                    if instruct and self.cfg.size == "0.6B":
                        log.warning("instruct is ignored by the 0.6B CustomVoice model (use CHARMY_TTS_MODEL=1.7B)")
                    t0 = time.perf_counter()
                    kwargs = self._gen_kwargs()
                    wavs, sr = model.generate_custom_voice(
                        text=text,
                        language=language,
                        speaker=speaker,
                        instruct=instruct,
                        **kwargs,
                    )
                    prompt_ms = 0.0
                    gen_ms = (time.perf_counter() - t0) * 1000.0
                else:
                    model = self._get("base")
                    key = self._clone_key(ref_audio, ref_text, x_vector_only)
                    t0 = time.perf_counter()
                    prompt = self.state.clone_cache.get(key)
                    if prompt is None:
                        prompt = model.create_voice_clone_prompt(
                            ref_audio=ref_audio,
                            ref_text=ref_text,
                            x_vector_only_mode=x_vector_only,
                        )
                        # Bound the cache; prompts are large (ref codes on GPU).
                        if len(self.state.clone_cache) >= 8:
                            self.state.clone_cache.clear()
                        self.state.clone_cache[key] = prompt
                    prompt_ms = (time.perf_counter() - t0) * 1000.0
                    t1 = time.perf_counter()
                    wavs, sr = model.generate_voice_clone(
                        text=text,
                        language=language,
                        voice_clone_prompt=prompt,
                        non_streaming_mode=self.cfg.clone_non_streaming,
                        **self._gen_kwargs(),
                    )
                    gen_ms = (time.perf_counter() - t1) * 1000.0
                wav = np.asarray(wavs[0], dtype=np.float32).reshape(-1)
                wav_bytes = encode_wav_pcm16(wav, int(sr))
                synth_ms = (time.perf_counter() - t0) * 1000.0
                total_ms = (time.perf_counter() - t_all) * 1000.0
                self.state.last_error = None
            except ValueError as e:
                self.state.last_error = str(e)
                raise
            except Exception as e:  # noqa: BLE001
                self.state.last_error = f"{type(e).__name__}: {e}"
                log.error("synthesis failed:\n%s", traceback.format_exc())
                raise RuntimeError(f"{type(e).__name__}: {e}") from e

        headers = {
            "X-Synth-Ms": f"{synth_ms:.2f}",
            "X-Gen-Ms": f"{gen_ms:.2f}",
            "X-Clone-Prompt-Ms": f"{prompt_ms:.2f}",
            "X-Total-Ms": f"{total_ms:.2f}",
            "X-Sample-Rate": str(int(sr)),
            "X-Mode": mode,
            "X-Model-Size": self.cfg.size,
            "Access-Control-Expose-Headers": "X-Synth-Ms, X-Gen-Ms, X-Clone-Prompt-Ms, X-Total-Ms, X-Sample-Rate, X-Mode, X-Model-Size",
        }
        return wav_bytes, headers


def encode_wav_pcm16(wav: np.ndarray, sr: int) -> bytes:
    """Encode float waveform in [-1, 1] as PCM16 mono RIFF/WAVE."""
    wav = np.nan_to_num(wav, nan=0.0, posinf=1.0, neginf=-1.0)
    pcm = np.clip(wav, -1.0, 1.0)
    pcm = (pcm * 32767.0).round().astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# HTTP app
# --------------------------------------------------------------------------- #
def create_app(cfg: Config) -> FastAPI:
    engine = Engine(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        log.info(
            "worker ready (lazy load): model=%s device=%s dtype=%s attn=%s custom=%s base=%s",
            cfg.size, cfg.device, cfg.dtype, cfg.attn, cfg.repo_id("CustomVoice"), cfg.repo_id("Base"),
        )
        yield

    app = FastAPI(title="Charmy TTS worker (Qwen3-TTS)", version="0.1.0", lifespan=lifespan)
    app.state.engine = engine

    @app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse(
            {
                "ok": True,
                "engine": "qwen3-tts",
                "loaded": engine.loaded(),
                "models": engine.health_info(),
            }
        )

    @app.post("/synthesize")
    async def synthesize(request: Request) -> Response:
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"detail": "request body must be valid JSON"}, status_code=400)
        if not isinstance(payload, dict):
            return JSONResponse({"detail": "request body must be a JSON object"}, status_code=400)
        try:
            # Run the blocking model call off the event loop so /health stays responsive.
            wav_bytes, headers = await run_in_threadpool(engine.synthesize, payload)
        except ValueError as e:
            return JSONResponse({"detail": str(e)}, status_code=400)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"detail": f"synthesis failed: {e}"}, status_code=500)
        headers = {"Content-Type": "audio/wav", "Cache-Control": "no-store", **headers}
        return Response(content=wav_bytes, status_code=200, media_type="audio/wav", headers=headers)

    @app.post("/unload")
    async def unload() -> JSONResponse:
        await run_in_threadpool(engine.unload)
        return JSONResponse({"ok": True, "loaded": engine.loaded()})

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Charmy Qwen3-TTS worker")
    parser.add_argument("--host", default=os.environ.get("CHARMY_TTS_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CHARMY_TTS_PORT", "8765")))
    parser.add_argument("--log-level", default=os.environ.get("CHARMY_TTS_LOG_LEVEL", "info"))
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )
    # Quiet noisy third-party loggers a bit.
    for noisy in ("httpx", "httpcore", "urllib3", "filelock", "huggingface_hub", "qwen_tts", "transformers"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    cfg = Config.from_env()
    app = create_app(cfg)
    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level, access_log=True)


if __name__ == "__main__":
    main()
