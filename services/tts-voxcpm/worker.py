#!/usr/bin/env python3
"""Charmy local TTS worker — VoxCPM2 (2B, 30 languages incl. Japanese, 48 kHz, zero-shot clone).

Run (from repo root; uv does NOT change the working directory):

    uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py --host 127.0.0.1 --port 8766

or from this directory:

    cd services/tts-voxcpm && uv run python worker.py --host 127.0.0.1 --port 8766

Endpoints (see .docs/CONTRACT.md §5):
    GET  /health           -> {"ok": true, "engine": "voxcpm2", "loaded": bool, "models": {...}}
    POST /synthesize       -> 200 audio/wav (PCM16 mono, 48 kHz, native model rate)
                              headers: X-Synth-Ms, X-Gen-Ms, X-Clone-Prompt-Ms, X-Total-Ms,
                                       X-Sample-Rate, X-Engine: voxcpm2, X-Audio-Seconds, ...
                              JSON body:
                              {"text": "...", "language": "Japanese",
                               "mode": "custom" | "clone",       # both are cloning on VoxCPM2
                               "speaker": null,                   # ignored (no built-in speakers)
                               "instruct": null | "...",          # style prefix "(...)" prepended to text
                               "ref_audio": "/path.wav" | null,   # null -> placeholder ref_ja.wav
                               "ref_text": "..." | null,          # prompt transcript (ultimate cloning)
                               "stream": false}                   # ignored here; see /synthesize_stream
    POST /synthesize_stream -> 200 Transfer-Encoding: chunked, Content-Type: application/octet-stream
                              protocol CHARMY_STREAM_V1 (ASCII header line + length-prefixed frames):
                                line:  CHARMY_STREAM_V1 {json header}\\n
                                frame: <u8 type><u32 BE length><payload>
                                  0x01 = PCM16 LE mono audio chunk (sample rate from header)
                                  0x02 = JSON metadata / end-of-stream trailer (timings)
                                  0x03 = JSON error {"detail": "..."} (terminal)
    POST /unload           -> drops the model, clears prompt cache, frees VRAM

Environment variables (all optional):
    CHARMY_VOXCPM_MODEL            HF repo id or local dir (default "openbmb/VoxCPM2")
    CHARMY_VOXCPM_DEVICE           "cuda"/"cuda:0"/"cpu"/"auto" (default: auto -> cuda if available)
    CHARMY_VOXCPM_OPTIMIZE         "1" (default) torch.compile; "0" disables
    CHARMY_VOXCPM_LOAD_DENOISER    "0" (default)
    CHARMY_VOXCPM_CFG_VALUE        default 2.0
    CHARMY_VOXCPM_TIMESTEPS        default 10
    CHARMY_VOXCPM_MAX_LEN          default 4096
    CHARMY_VOXCPM_NORMALIZE        "0" (default)
    CHARMY_VOXCPM_RETRY_BADCASE    "1" (default, non-streaming only)
    CHARMY_VOXCPM_STREAM_PREFIX_LEN default 4
    CHARMY_VOXCPM_CACHE_PROMPT     "1" (default) cache reference prompt features per (clip, transcript)
    CHARMY_VOXCPM_WARM_DEFAULT_PROMPT "1" (default) pre-build the placeholder reference prompt during model load
    CHARMY_VOXCPM_PLACEHOLDER_AUDIO  default <repo>/data/voices/placeholder/ref_ja.wav
    CHARMY_VOXCPM_PLACEHOLDER_TEXT   default <repo>/data/voices/placeholder/ref_ja.txt
    CHARMY_VOXCPM_PRELOAD          "1" loads the model at startup instead of on first request
    CHARMY_VOXCPM_LOCAL_ONLY       "1" never contact Hugging Face (use the cached snapshot / local dir only)
    CHARMY_VOXCPM_HF_HOME / CHARMY_TTS_HF_HOME  optional HF cache dir (sets HF_HOME before import)
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import io
import json
import logging
import os
import struct
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import wave
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlparse

if os.environ.get("CHARMY_VOXCPM_HF_HOME"):
    os.environ.setdefault("HF_HOME", os.environ["CHARMY_VOXCPM_HF_HOME"])
elif os.environ.get("CHARMY_TTS_HF_HOME"):
    os.environ.setdefault("HF_HOME", os.environ["CHARMY_TTS_HF_HOME"])
# Reduce CUDA allocator fragmentation (must be set before torch initialises CUDA).
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import numpy as np  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse, Response, StreamingResponse  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402
import uvicorn  # noqa: E402

log = logging.getLogger("charmy-tts-voxcpm")

ENGINE_NAME = "voxcpm2"
DEFAULT_MODEL = "openbmb/VoxCPM2"
DEFAULT_LANGUAGE = "Japanese"
MODES = ("custom", "clone")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLACEHOLDER_AUDIO = REPO_ROOT / "data" / "voices" / "placeholder" / "ref_ja.wav"
DEFAULT_PLACEHOLDER_TEXT = REPO_ROOT / "data" / "voices" / "placeholder" / "ref_ja.txt"

STREAM_MAGIC = "CHARMY_STREAM_V1"
FRAME_AUDIO = 0x01
FRAME_META = 0x02
FRAME_ERROR = 0x03

EXPOSE_HEADERS = (
    "X-Synth-Ms, X-Gen-Ms, X-Clone-Prompt-Ms, X-Total-Ms, X-Sample-Rate, X-Audio-Seconds, "
    "X-Engine, X-Mode, X-Ref-Mode, X-Ref-Source, X-RTF, X-Timesteps, X-Cfg-Value, "
    "X-Charmy-Stream, X-Stream-Protocol"
)


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in ("0", "false", "no", "off")


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    return float(raw) if raw else default


@dataclass
class Config:
    model: str
    device: str | None
    optimize: bool
    load_denoiser: bool
    cfg_value: float
    inference_timesteps: int
    max_len: int
    normalize: bool
    retry_badcase: bool
    stream_prefix_len: int
    cache_prompt: bool
    warm_default_prompt: bool
    placeholder_audio: Path
    placeholder_text: Path
    preload: bool
    local_only: bool

    @classmethod
    def from_env(cls) -> "Config":
        model = os.environ.get("CHARMY_VOXCPM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
        # Allow a relative local model directory to be given relative to the repo root.
        candidate = Path(os.path.expanduser(model))
        if not candidate.is_absolute() and "/" in model and not candidate.exists():
            alt = REPO_ROOT / candidate
            if alt.exists():
                model = str(alt)
        elif candidate.is_absolute() and candidate.exists():
            model = str(candidate)

        device = os.environ.get("CHARMY_VOXCPM_DEVICE", "").strip() or None
        if device and device.lower() == "auto":
            device = None

        placeholder_audio = Path(
            os.path.expanduser(
                os.environ.get("CHARMY_VOXCPM_PLACEHOLDER_AUDIO", str(DEFAULT_PLACEHOLDER_AUDIO))
            )
        )
        placeholder_text = Path(
            os.path.expanduser(
                os.environ.get("CHARMY_VOXCPM_PLACEHOLDER_TEXT", str(DEFAULT_PLACEHOLDER_TEXT))
            )
        )
        return cls(
            model=model,
            device=device,
            optimize=_env_bool("CHARMY_VOXCPM_OPTIMIZE", True),
            load_denoiser=_env_bool("CHARMY_VOXCPM_LOAD_DENOISER", False),
            cfg_value=_env_float("CHARMY_VOXCPM_CFG_VALUE", 2.0),
            inference_timesteps=_env_int("CHARMY_VOXCPM_TIMESTEPS", 10),
            max_len=_env_int("CHARMY_VOXCPM_MAX_LEN", 4096),
            normalize=_env_bool("CHARMY_VOXCPM_NORMALIZE", False),
            retry_badcase=_env_bool("CHARMY_VOXCPM_RETRY_BADCASE", True),
            stream_prefix_len=_env_int("CHARMY_VOXCPM_STREAM_PREFIX_LEN", 4),
            cache_prompt=_env_bool("CHARMY_VOXCPM_CACHE_PROMPT", True),
            warm_default_prompt=_env_bool("CHARMY_VOXCPM_WARM_DEFAULT_PROMPT", True),
            placeholder_audio=placeholder_audio,
            placeholder_text=placeholder_text,
            preload=_env_bool("CHARMY_VOXCPM_PRELOAD", False),
            local_only=_env_bool("CHARMY_VOXCPM_LOCAL_ONLY", False),
        )


# --------------------------------------------------------------------------- #
# Request parsing
# --------------------------------------------------------------------------- #
class RequestError(ValueError):
    """Bad client request -> HTTP 400 with {"detail": ...}."""


@dataclass(frozen=True)
class SynthRequest:
    text: str  # final text sent to the model (style prefix already prepended)
    raw_text: str
    mode: str
    language: str
    speaker: str | None
    instruct: str | None
    ref_audio: str  # resolved local file path
    ref_text: str | None
    prompt_mode: str  # "ultimate" (reference + transcript) | "reference_only" (timbre only)
    ref_source: str  # "request" | "default" | "url"
    ref_was_default: bool


def _resolve_local_path(raw: str) -> Path:
    p = Path(os.path.expanduser(raw))
    if not p.is_absolute():
        cwd_p = Path.cwd() / p
        if cwd_p.is_file():
            return cwd_p.resolve()
        repo_p = REPO_ROOT / p
        if repo_p.is_file():
            return repo_p.resolve()
        return cwd_p
    return p


def _download_ref(url: str) -> Path:
    """Download an http(s) reference clip once into a cache dir and return the local path."""
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    cache_dir = Path(tempfile.gettempdir()) / "charmy-voxcpm-refs"
    cache_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix not in (".wav", ".mp3", ".flac", ".ogg", ".m4a"):
        suffix = ".wav"
    dst = cache_dir / f"{h}{suffix}"
    if dst.is_file() and dst.stat().st_size > 0:
        return dst
    tmp = dst.with_name(dst.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "charmy-tts-voxcpm/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp, open(tmp, "wb") as fh:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
    if tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RequestError(f"ref_audio URL returned an empty body: {url}")
    tmp.replace(dst)
    return dst


def _read_text_file(path: Path) -> str | None:
    try:
        if path.is_file():
            txt = path.read_text(encoding="utf-8").strip()
            return txt or None
    except OSError:
        pass
    return None


def _style_prefix(instruct: str | None) -> str | None:
    if not instruct:
        return None
    s = instruct.strip()
    if not s:
        return None
    if s.startswith("(") and s.endswith(")"):
        return s
    return f"({s})"


def prepare_request(payload: dict[str, Any], cfg: Config) -> SynthRequest:
    """Validate the JSON body and resolve the reference clip/transcript. Blocking (may download)."""
    if not isinstance(payload, dict):
        raise RequestError("request body must be a JSON object")

    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise RequestError("'text' must be a non-empty string")
    text = text.strip()

    mode = payload.get("mode", "custom")
    if mode is None:
        mode = "custom"
    if mode not in MODES:
        raise RequestError(f"'mode' must be one of {list(MODES)}, got {mode!r}")

    language = payload.get("language") or DEFAULT_LANGUAGE
    if not isinstance(language, str):
        raise RequestError("'language' must be a string")

    speaker = payload.get("speaker")
    if speaker is not None and not isinstance(speaker, str):
        raise RequestError("'speaker' must be a string or null")

    instruct = payload.get("instruct")
    if instruct is not None and not isinstance(instruct, str):
        raise RequestError("'instruct' must be a string or null")
    instruct = (instruct or "").strip() or None

    # `stream` is accepted for contract compatibility; /synthesize always returns a full WAV.
    ref_audio_raw = payload.get("ref_audio")
    if ref_audio_raw is not None and not isinstance(ref_audio_raw, str):
        raise RequestError("'ref_audio' must be a string or null")
    ref_audio_raw = (ref_audio_raw or "").strip() or None

    ref_text = payload.get("ref_text")
    if ref_text is not None and not isinstance(ref_text, str):
        raise RequestError("'ref_text' must be a string or null")
    ref_text = (ref_text or "").strip() or None

    # --- resolve reference clip ------------------------------------------- #
    ref_was_default = False
    if ref_audio_raw:
        u = urlparse(ref_audio_raw)
        if u.scheme in ("http", "https"):
            try:
                ref_path = _download_ref(ref_audio_raw)
            except RequestError:
                raise
            except Exception as e:  # noqa: BLE001
                raise RequestError(f"failed to download ref_audio {ref_audio_raw!r}: {e}") from e
            ref_source = "url"
        elif u.scheme == "file":
            ref_path = _resolve_local_path(u.path)
            ref_source = "request"
            if not ref_path.is_file():
                raise RequestError(f"ref_audio file not found: {ref_audio_raw}")
        else:
            ref_path = _resolve_local_path(ref_audio_raw)
            ref_source = "request"
            if not ref_path.is_file():
                raise RequestError(f"ref_audio file not found: {ref_audio_raw}")
    else:
        ref_path = cfg.placeholder_audio
        ref_source = "default"
        ref_was_default = True
        if not ref_path.is_file():
            raise RequestError(
                "no 'ref_audio' provided and the default placeholder reference does not exist: "
                f"{ref_path} (VoxCPM2 has no built-in speaker; pass ref_audio/ref_text in clone "
                "mode or restore data/voices/placeholder/ref_ja.wav)"
            )
        ref_was_default = True

    # If the caller explicitly passed the placeholder clip but no transcript, use its transcript.
    if not ref_text and ref_path.resolve() == cfg.placeholder_audio.resolve():
        ref_text = _read_text_file(cfg.placeholder_text)

    if ref_text:
        prompt_mode = "ultimate"
    else:
        prompt_mode = "reference_only"

    prefix = _style_prefix(instruct)
    final_text = f"{prefix}{text}" if prefix else text

    return SynthRequest(
        text=final_text,
        raw_text=text,
        mode=mode,
        language=language,
        speaker=speaker,
        instruct=instruct,
        ref_audio=str(ref_path.resolve()),
        ref_text=ref_text,
        prompt_mode=prompt_mode,
        ref_source=ref_source,
        ref_was_default=ref_was_default,
    )


# --------------------------------------------------------------------------- #
# Audio helpers
# --------------------------------------------------------------------------- #
def float_to_pcm16(wav: np.ndarray) -> bytes:
    arr = np.nan_to_num(np.asarray(wav, dtype=np.float32).reshape(-1), nan=0.0, posinf=1.0, neginf=-1.0)
    return (np.clip(arr, -1.0, 1.0) * 32767.0).round().astype("<i2").tobytes()


def encode_wav_pcm16(wav: np.ndarray, sr: int) -> bytes:
    """Encode a float waveform in [-1, 1] as PCM16 mono RIFF/WAVE."""
    pcm = float_to_pcm16(wav)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm)
    return buf.getvalue()


def _stream_frame(ftype: int, payload: bytes) -> bytes:
    return struct.pack(">BI", ftype, len(payload)) + payload


def _to_numpy_wav(wav: Any) -> np.ndarray:
    if hasattr(wav, "detach"):
        wav = wav.detach().to("cpu").float().numpy()
    return np.asarray(wav, dtype=np.float32).reshape(-1)


# --------------------------------------------------------------------------- #
# Engine
# --------------------------------------------------------------------------- #
@dataclass
class EngineState:
    model: Any = None
    sample_rate: int = 48000
    load_ms: float | None = None
    last_error: str | None = None
    prompt_build_ms: float | None = None
    prompt_cache: dict[tuple[Any, ...], Any] = field(default_factory=dict)


class Engine:
    """Lazy VoxCPM2 model + prompt cache + single-lock inference (serialised)."""

    MAX_PROMPT_CACHE = 4

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.state = EngineState()
        self.lock = threading.Lock()

    # -- lifecycle --------------------------------------------------------- #
    def loaded(self) -> bool:
        return self.state.model is not None

    def sample_rate(self) -> int:
        return int(self.state.sample_rate or 48000)

    def _load_locked(self):
        if self.state.model is not None:
            return self.state.model
        from voxcpm import VoxCPM

        log.info(
            "loading %s (device=%s, optimize=%s, denoiser=%s) — first load may download from HF",
            self.cfg.model,
            self.cfg.device or "auto",
            self.cfg.optimize,
            self.cfg.load_denoiser,
        )
        t0 = time.perf_counter()
        kwargs: dict[str, Any] = {
            "load_denoiser": self.cfg.load_denoiser,
            "optimize": self.cfg.optimize,
        }
        if self.cfg.device:
            kwargs["device"] = self.cfg.device
        if self.cfg.local_only and not os.path.isdir(self.cfg.model):
            kwargs["local_files_only"] = True
        try:
            model = VoxCPM.from_pretrained(self.cfg.model, **kwargs)
        except Exception as e:
            self.state.last_error = f"model load failed: {type(e).__name__}: {e}"
            log.error("model load failed:\n%s", traceback.format_exc())
            raise
        tts = getattr(model, "tts_model", None)
        self.state.sample_rate = int(getattr(tts, "sample_rate", 48000) or 48000)
        self.state.model = model
        self._warm_default_prompt_locked(model)
        self.state.load_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        log.info(
            "model loaded in %.0f ms (device=%s, dtype=%s, sample_rate=%d)",
            self.state.load_ms,
            getattr(tts, "device", "?"),
            getattr(getattr(tts, "config", None), "dtype", "?"),
            self.state.sample_rate,
        )
        return model

    def _warm_default_prompt_locked(self, model: Any) -> None:
        """Pre-build the placeholder reference prompt so the very first default-voice request streams fast."""
        if not self.cfg.warm_default_prompt or not self.cfg.cache_prompt:
            return
        try:
            warm_req = prepare_request({"text": "warmup", "mode": "custom"}, self.cfg)
            if not warm_req.ref_was_default:
                return
            t0 = time.perf_counter()
            self._prompt_for_locked(model, warm_req)
            log.info("warmed default reference prompt in %.0f ms", (time.perf_counter() - t0) * 1000.0)
        except Exception as e:  # noqa: BLE001
            log.warning("default prompt warmup skipped: %s", e)

    def ensure_loaded(self) -> None:
        with self.lock:
            self._load_locked()

    def unload(self) -> None:
        with self.lock:
            self.state.model = None
            self.state.prompt_cache.clear()
            self.state.load_ms = None
            self.state.prompt_build_ms = None
            gc.collect()
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.ipc_collect()
            except Exception:  # noqa: BLE001
                pass
            gc.collect()
            log.info("model unloaded")

    def health_info(self) -> dict[str, Any]:
        s = self.state
        tts = getattr(s.model, "tts_model", None)
        return {
            "repo": self.cfg.model,
            "device": getattr(tts, "device", self.cfg.device or "auto"),
            "device_requested": self.cfg.device or "auto",
            "dtype": getattr(getattr(tts, "config", None), "dtype", None),
            "sample_rate": self.sample_rate(),
            "optimize": self.cfg.optimize,
            "load_denoiser": self.cfg.load_denoiser,
            "cfg_value": self.cfg.cfg_value,
            "inference_timesteps": self.cfg.inference_timesteps,
            "max_len": self.cfg.max_len,
            "normalize": self.cfg.normalize,
            "retry_badcase": self.cfg.retry_badcase,
            "stream_prefix_len": self.cfg.stream_prefix_len,
            "cache_prompt": self.cfg.cache_prompt,
            "warm_default_prompt": self.cfg.warm_default_prompt,
            "local_only": self.cfg.local_only,
            "prompt_cache_entries": len(s.prompt_cache),
            "streaming": (hasattr(tts, "_generate_with_prompt_cache") if tts is not None else None),
            "load_ms": s.load_ms,
            "prompt_build_ms": s.prompt_build_ms,
            "last_error": s.last_error,
            "default_ref_audio": str(self.cfg.placeholder_audio),
            "default_ref_text": str(self.cfg.placeholder_text),
            "default_ref_available": self.cfg.placeholder_audio.is_file(),
            "language": DEFAULT_LANGUAGE,
            "license": "Apache-2.0",
        }

    # -- prompt cache ------------------------------------------------------ #
    @staticmethod
    def _prompt_key(req: SynthRequest) -> tuple[Any, ...]:
        st = os.stat(req.ref_audio)
        return (
            req.ref_audio,
            st.st_mtime_ns,
            st.st_size,
            req.ref_text if req.prompt_mode == "ultimate" else None,
            req.prompt_mode,
        )

    def _prompt_for_locked(self, model: Any, req: SynthRequest) -> tuple[Any, float]:
        """Build or fetch the reference prompt cache. Returns (prompt_cache, build_ms)."""
        tts = getattr(model, "tts_model", None)
        if tts is None or not hasattr(tts, "build_prompt_cache"):
            return None, 0.0
        key = self._prompt_key(req)
        if self.cfg.cache_prompt:
            cached = self.state.prompt_cache.get(key)
            if cached is not None:
                return cached, 0.0
        t0 = time.perf_counter()
        if req.prompt_mode == "ultimate":
            cache = tts.build_prompt_cache(
                prompt_text=req.ref_text,
                prompt_wav_path=req.ref_audio,
                reference_wav_path=req.ref_audio,
            )
        else:
            cache = tts.build_prompt_cache(reference_wav_path=req.ref_audio)
        ms = (time.perf_counter() - t0) * 1000.0
        self.state.prompt_build_ms = round(ms, 1)
        if self.cfg.cache_prompt:
            if len(self.state.prompt_cache) >= self.MAX_PROMPT_CACHE:
                self.state.prompt_cache.clear()
            self.state.prompt_cache[key] = cache
        return cache, ms

    @staticmethod
    def _fast_path(model: Any, cache: Any) -> bool:
        tts = getattr(model, "tts_model", None)
        return cache is not None and tts is not None and hasattr(tts, "_generate_with_prompt_cache")

    def _public_prompt_kwargs(self, req: SynthRequest) -> dict[str, Any]:
        if req.prompt_mode == "ultimate":
            return {
                "prompt_wav_path": req.ref_audio,
                "prompt_text": req.ref_text,
                "reference_wav_path": req.ref_audio,
            }
        return {"reference_wav_path": req.ref_audio}

    # -- generation -------------------------------------------------------- #
    def _generate_full_locked(self, model: Any, cache: Any, req: SynthRequest) -> np.ndarray:
        cfg = self.cfg
        if self._fast_path(model, cache) and not cfg.normalize:
            tts = model.tts_model
            gen = tts._generate_with_prompt_cache(
                target_text=req.text,
                prompt_cache=cache,
                min_len=2,
                max_len=cfg.max_len,
                inference_timesteps=cfg.inference_timesteps,
                cfg_value=cfg.cfg_value,
                retry_badcase=cfg.retry_badcase,
                streaming=False,
            )
            try:
                out = next(gen)
            finally:
                gen.close()
            wav = out[0]
        else:
            wav = model.generate(
                text=req.text,
                cfg_value=cfg.cfg_value,
                inference_timesteps=cfg.inference_timesteps,
                max_len=cfg.max_len,
                normalize=cfg.normalize,
                retry_badcase=cfg.retry_badcase,
                **self._public_prompt_kwargs(req),
            )
        return _to_numpy_wav(wav)

    def _open_stream_locked(self, model: Any, cache: Any, req: SynthRequest):
        cfg = self.cfg
        if self._fast_path(model, cache) and not cfg.normalize:
            return model.tts_model._generate_with_prompt_cache(
                target_text=req.text,
                prompt_cache=cache,
                min_len=2,
                max_len=cfg.max_len,
                inference_timesteps=cfg.inference_timesteps,
                cfg_value=cfg.cfg_value,
                retry_badcase=False,  # retry_badcase is not supported in streaming mode
                streaming=True,
                streaming_prefix_len=cfg.stream_prefix_len,
            )
        if not hasattr(model, "generate_streaming"):
            raise RuntimeError("this voxcpm build has no streaming API")
        return model.generate_streaming(
            text=req.text,
            cfg_value=cfg.cfg_value,
            inference_timesteps=cfg.inference_timesteps,
            max_len=cfg.max_len,
            normalize=cfg.normalize,
            **self._public_prompt_kwargs(req),
        )

    def synthesize(self, req: SynthRequest) -> tuple[bytes, dict[str, str]]:
        """Non-streaming synthesis -> (wav_bytes, headers). Caller must pass a validated request."""
        with self.lock:
            t_all = time.perf_counter()
            try:
                model = self._load_locked()
                sr = self.sample_rate()
                t0 = time.perf_counter()
                cache, prompt_ms = self._prompt_for_locked(model, req)
                t1 = time.perf_counter()
                wav = self._generate_full_locked(model, cache, req)
                gen_ms = (time.perf_counter() - t1) * 1000.0
                synth_ms = (time.perf_counter() - t0) * 1000.0
                audio_s = (wav.size / float(sr)) if sr else 0.0
                rtf = (synth_ms / 1000.0 / audio_s) if audio_s > 0 else 0.0
                wav_bytes = encode_wav_pcm16(wav, sr)
                total_ms = (time.perf_counter() - t_all) * 1000.0
                self.state.last_error = None
            except RequestError:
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
            "X-Sample-Rate": str(sr),
            "X-Engine": ENGINE_NAME,
            "X-Audio-Seconds": f"{audio_s:.3f}",
            "X-RTF": f"{rtf:.3f}",
            "X-Mode": req.mode,
            "X-Ref-Mode": req.prompt_mode,
            "X-Ref-Source": req.ref_source,
            "X-Timesteps": str(self.cfg.inference_timesteps),
            "X-Cfg-Value": f"{self.cfg.cfg_value:g}",
            "Access-Control-Expose-Headers": EXPOSE_HEADERS,
        }
        return wav_bytes, headers

    def stream(self, req: SynthRequest) -> Iterator[bytes]:
        """Streaming synthesis: yields CHARMY_STREAM_V1 header + framed audio + end/error frames.

        Holds the engine lock for the whole stream; it is released in `finally` when the
        generator is exhausted or closed (client disconnect / GeneratorExit).
        """
        with self.lock:
            t_all = time.perf_counter()
            gen = None
            header_sent = False
            chunks = 0
            total_samples = 0
            first_chunk_ms: float | None = None
            sr = self.sample_rate()
            try:
                model = self._load_locked()
                sr = self.sample_rate()
                header = {
                    "charmy_stream": "v1",
                    "engine": ENGINE_NAME,
                    "format": "pcm16",
                    "channels": 1,
                    "sample_rate": sr,
                    "mode": req.mode,
                    "ref_mode": req.prompt_mode,
                    "ref_source": req.ref_source,
                    "timesteps": self.cfg.inference_timesteps,
                    "cfg_value": self.cfg.cfg_value,
                }
                yield (STREAM_MAGIC + " " + json.dumps(header, ensure_ascii=False) + "\n").encode("utf-8")
                header_sent = True

                t_prep = time.perf_counter()
                cache, prompt_ms = self._prompt_for_locked(model, req)
                t1 = time.perf_counter()
                gen = self._open_stream_locked(model, cache, req)
                for item in gen:
                    raw = item[0] if isinstance(item, tuple) else item
                    arr = _to_numpy_wav(raw)
                    if arr.size == 0:
                        continue
                    if first_chunk_ms is None:
                        first_chunk_ms = (time.perf_counter() - t_all) * 1000.0
                    chunks += 1
                    total_samples += int(arr.size)
                    yield _stream_frame(FRAME_AUDIO, float_to_pcm16(arr))

                gen_ms = (time.perf_counter() - t1) * 1000.0
                synth_ms = (time.perf_counter() - t_prep) * 1000.0
                total_ms = (time.perf_counter() - t_all) * 1000.0
                audio_s = total_samples / float(sr) if sr else 0.0
                rtf = (synth_ms / 1000.0 / audio_s) if audio_s > 0 else 0.0
                meta = {
                    "event": "end",
                    "engine": ENGINE_NAME,
                    "sample_rate": sr,
                    "mode": req.mode,
                    "ref_mode": req.prompt_mode,
                    "ref_source": req.ref_source,
                    "chunks": chunks,
                    "audio_seconds": round(audio_s, 3),
                    "first_chunk_ms": round(first_chunk_ms, 2) if first_chunk_ms is not None else None,
                    "gen_ms": round(gen_ms, 2),
                    "synth_ms": round(synth_ms, 2),
                    "clone_prompt_ms": round(prompt_ms, 2),
                    "total_ms": round(total_ms, 2),
                    "rtf": round(rtf, 3),
                    "timesteps": self.cfg.inference_timesteps,
                    "cfg_value": self.cfg.cfg_value,
                }
                self.state.last_error = None
                yield _stream_frame(FRAME_META, json.dumps(meta, ensure_ascii=False).encode("utf-8"))
            except GeneratorExit:
                raise
            except Exception as e:  # noqa: BLE001
                self.state.last_error = f"{type(e).__name__}: {e}"
                log.error("streaming synthesis failed:\n%s", traceback.format_exc())
                if not header_sent:
                    try:
                        hdr = {
                            "charmy_stream": "v1",
                            "engine": ENGINE_NAME,
                            "format": "pcm16",
                            "channels": 1,
                            "sample_rate": sr,
                            "error": True,
                        }
                        yield (STREAM_MAGIC + " " + json.dumps(hdr) + "\n").encode("utf-8")
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    yield _stream_frame(
                        FRAME_ERROR,
                        json.dumps({"detail": f"streaming synthesis failed: {type(e).__name__}: {e}"}).encode("utf-8"),
                    )
                except Exception:  # noqa: BLE001
                    pass
            finally:
                if gen is not None:
                    try:
                        gen.close()
                    except Exception:  # noqa: BLE001
                        pass


# --------------------------------------------------------------------------- #
# HTTP app
# --------------------------------------------------------------------------- #
async def _json_body(request: Request) -> tuple[dict[str, Any] | None, JSONResponse | None]:
    try:
        payload = await request.json()
    except Exception:  # noqa: BLE001
        return None, JSONResponse({"detail": "request body must be valid JSON"}, status_code=400)
    if not isinstance(payload, dict):
        return None, JSONResponse({"detail": "request body must be a JSON object"}, status_code=400)
    return payload, None


def create_app(cfg: Config) -> FastAPI:
    engine = Engine(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        log.info(
            "worker ready (lazy load=%s): model=%s device=%s optimize=%s placeholder_ref=%s (%s)",
            not cfg.preload,
            cfg.model,
            cfg.device or "auto",
            cfg.optimize,
            cfg.placeholder_audio,
            "present" if cfg.placeholder_audio.is_file() else "MISSING",
        )
        if cfg.preload:
            try:
                await run_in_threadpool(engine.ensure_loaded)
            except Exception as e:  # noqa: BLE001
                log.error("preload failed (will retry lazily on first request): %s", e)
        yield

    app = FastAPI(title="Charmy TTS worker (VoxCPM2)", version="0.1.0", lifespan=lifespan)
    app.state.engine = engine
    app.state.config = cfg

    @app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse(
            {
                "ok": True,
                "engine": ENGINE_NAME,
                "loaded": engine.loaded(),
                "models": engine.health_info(),
            }
        )

    @app.post("/synthesize")
    async def synthesize(request: Request) -> Response:
        payload, err = await _json_body(request)
        if err is not None:
            return err
        try:
            req = await run_in_threadpool(prepare_request, payload, cfg)
            wav_bytes, headers = await run_in_threadpool(engine.synthesize, req)
        except RequestError as e:
            return JSONResponse({"detail": str(e)}, status_code=400)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"detail": f"synthesis failed: {e}"}, status_code=500)
        headers = {"Content-Type": "audio/wav", "Cache-Control": "no-store", **headers}
        return Response(content=wav_bytes, status_code=200, media_type="audio/wav", headers=headers)

    @app.post("/synthesize_stream")
    async def synthesize_stream(request: Request) -> Response:
        payload, err = await _json_body(request)
        if err is not None:
            return err
        try:
            req = await run_in_threadpool(prepare_request, payload, cfg)
            # Load the model before committing to a 200 stream so load failures are HTTP 500 JSON.
            await run_in_threadpool(engine.ensure_loaded)
        except RequestError as e:
            return JSONResponse({"detail": str(e)}, status_code=400)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"detail": f"model load failed: {e}"}, status_code=500)
        headers = {
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
            "X-Charmy-Stream": "v1",
            "X-Stream-Protocol": "charmy-stream-v1",
            "X-Engine": ENGINE_NAME,
            "X-Sample-Rate": str(engine.sample_rate()),
            "Access-Control-Expose-Headers": EXPOSE_HEADERS,
        }
        return StreamingResponse(
            engine.stream(req),
            status_code=200,
            media_type="application/octet-stream",
            headers=headers,
        )

    @app.post("/unload")
    async def unload() -> JSONResponse:
        await run_in_threadpool(engine.unload)
        return JSONResponse({"ok": True, "loaded": engine.loaded()})

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Charmy VoxCPM2 TTS worker")
    parser.add_argument("--host", default=os.environ.get("CHARMY_TTS_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CHARMY_TTS_PORT", "8766")))
    parser.add_argument("--log-level", default=os.environ.get("CHARMY_TTS_LOG_LEVEL", "info"))
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )
    for noisy in ("httpx", "httpcore", "urllib3", "filelock", "huggingface_hub", "voxcpm", "transformers", "modelscope"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    cfg = Config.from_env()
    app = create_app(cfg)
    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level, access_log=True)


if __name__ == "__main__":
    main()
