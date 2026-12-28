#!/usr/bin/env python3
"""Generate placeholder Japanese aizuchi/reaction clips (Qwen3-TTS) for M2-06.

The bank is a set of short (0.4-1.5 s) Japanese backchannels in Kana's register, grouped into
categories Core can map to conversation state: neutral / listening / thinking / teasing / soft.
Clips are meant to be played *instantly* from disk (pre-recorded audio, no LLM/TTS in the loop)
when the user starts a turn or while the companion is "thinking".

What it does:

  * Synthesizes each clip with Qwen3-TTS CustomVoice (speaker ``Ono_Anna``, ``language: Japanese``,
    ``mode: custom``). 0.6B is enough for aizuchi; ``instruct`` is sent for style variants only when
    the worker reports ``supports_instruct`` (1.7B) — ``/health`` is checked and
    ``instruct_honored`` is recorded in the manifest (no 1.7B requirement, no refusal on 0.6B).
  * Very short Japanese interjections make Qwen3-TTS occasionally loop/babble (both 0.6B and 1.7B,
    sampling temperature 0.9). Each clip is therefore generated with retries (``--attempts``,
    default 16): an attempt is accepted only if the normalized clip passes duration/RMS/format
    checks AND (when ASR is on) faster-whisper hears the expected text (CER <= 0.34). When the
    script starts its own worker it also defaults ``CHARMY_TTS_MAX_NEW_TOKENS=24`` (~1.9 s cap)
    unless already set, so runaway attempts end quickly instead of burning GPU time.
  * Normalizes each clip with ``tools/voice/prep_ref.py`` (silence trim + loudnorm -18 LUFS, mono
    24 kHz PCM16) and checks duration/RMS/peak/clipping/format.
  * Writes a per-profile layout so the bank is genuinely "per voice" from day one:

        <out-dir>/<voice_profile>/<id>.wav
        <out-dir>/<voice_profile>/<id>.txt     exact transcript
        <out-dir>/<voice_profile>/manifest.json
        <out-dir>/manifest.json                index of profiles
        <out-dir>/bench_report.md              (+ bench_report.json)

    Default profiles are ``kana`` and ``shiori``; both currently use the same placeholder voice
    (``ono_anna``), so the clips are synthesized once (for the first profile) and byte-copied into
    the other profile directories with profile-specific manifests. When a real per-seiyuu bank is
    available, re-run with that profile and its own worker/voice (the layout already supports it).
  * Optionally validates every clip with faster-whisper ``small`` (CPU int8, language ja) and
    writes the ASR transcript + CER + match into the report (``--no-asr`` disables; missing
    faster-whisper is a graceful skip).

Worker handling:

  * By default the script talks to an already-running worker at ``--worker-url``
    (default ``http://127.0.0.1:51903``) and never starts/stops processes.
  * ``--start-worker`` starts its OWN Qwen3-TTS worker on the port from ``--worker-url`` (log in
    ``--worker-log``), waits for ``/health``, and on exit calls ``POST /unload`` + terminates only
    that own PID. It uses ``services/tts-qwen/.venv/bin/python`` when present (offline, no uv
    resolution), otherwise ``uv run --project services/tts-qwen python``. It sets
    ``CHARMY_TTS_MAX_NEW_TOKENS=24`` by default (override via env) to cap runaway short-clip loops.
  * ``--stop-worker`` calls ``POST /unload`` on an already-running worker when the run finishes
    (does not kill anything it did not start).
  * ``--skip-existing`` skips synthesis for clips whose .wav + .txt already exist; if everything
    is present the worker is not needed at all (offline verification/report mode).

Usage (from the repo root, core env or uv):

    uv run --project services/core python tools/voice/aizuchi.py --start-worker
    uv run --project services/core python tools/voice/aizuchi.py --worker-url http://127.0.0.1:51903
    uv run --project services/core python tools/voice/aizuchi.py --skip-existing --no-asr
    uv run --project services/core python tools/voice/aizuchi.py --profiles kana --force

No extra Python dependencies beyond the core env (stdlib HTTP; optional faster-whisper/numpy for
ASR; ffmpeg/ffprobe for normalization via prep_ref.py).
"""
from __future__ import annotations

import argparse
import array
import datetime as dt
import io
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "voices" / "placeholder" / "aizuchi"
PREP_REF = Path(__file__).resolve().with_name("prep_ref.py")
TTS_PROJECT = REPO_ROOT / "services" / "tts-qwen"
TTS_WORKER = TTS_PROJECT / "worker.py"

DEFAULT_WORKER_URL = "http://127.0.0.1:51903"
DEFAULT_PROFILES = ["kana", "shiori"]
DEFAULT_WORKER_LOG = "/tmp/charmy-aizuchi-qwen.log"

QWEN_SPEAKER = "Ono_Anna"
QWEN_LANGUAGE = "Japanese"
QWEN_MODE = "custom"
TARGET_LUFS = -18.0
SAMPLE_RATE = 24000
MIN_DURATION_S = 0.4
MAX_DURATION_S = 1.5

# Local-only opener: never route 127.0.0.1 worker calls through an HTTP proxy from the environment.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# Short Japanese aizuchi/reactions in Kana's register (no emoji/romaji), grouped for M2-06.
# `instruct` is a style hint for Qwen3-TTS 1.7B CustomVoice; 0.6B ignores it (recorded in manifest).
# Texts are chosen so a 0.6B placeholder worker renders them reliably; very short interjections
# (e.g. 「うん、うん。」「……ふうん。」) tend to loop/babble in Qwen3-TTS sampling and were omitted.
AIZUCHI_SPECS: list[dict[str, str]] = [
    {
        "id": "un",
        "category": "neutral",
        "text": "うん。",
        "instruct": "短く、自然に、落ち着いた相づちで一言。",
    },
    {
        "id": "hee",
        "category": "neutral",
        "text": "へえ。",
        "instruct": "少し興味を持ったように、軽い驚きの相づち。",
    },
    {
        "id": "un_sou",
        "category": "listening",
        "text": "うん、そう。",
        "instruct": "聞き上手な相づち。落ち着いて、軽く同意。",
    },
    {
        "id": "hee_sou",
        "category": "listening",
        "text": "へえ、そう？",
        "instruct": "興味を持って、やわらかく聞き返す相づち。",
    },
    {
        "id": "sou_nano",
        "category": "thinking",
        "text": "そうなの？",
        "instruct": "疑問を帯びた、少し上ずった聞き返し。",
    },
    {
        "id": "uun",
        "category": "thinking",
        "text": "うーん。",
        "instruct": "少し考え込むように、低めに間を取って。",
    },
    {
        "id": "naruhodo_ne",
        "category": "soft",
        "text": "なるほどね。",
        "instruct": "やさしく納得した、落ち着いた相づち。",
    },
    {
        "id": "sokka",
        "category": "soft",
        "text": "そっか。",
        "instruct": "やわらかく納得した、短い相づち。",
    },
    {
        "id": "maa_ne",
        "category": "teasing",
        "text": "まあね。",
        "instruct": "少し得意げに、からかうような軽い口調。",
    },
    {
        "id": "a_haihai",
        "category": "teasing",
        "text": "あ、はい、はい。",
        "instruct": "適当に流すような、少しからかう口調。",
    },
]
AIZUCHI_IDS = [s["id"] for s in AIZUCHI_SPECS]
CATEGORIES = ["neutral", "listening", "thinking", "teasing", "soft"]


# --------------------------------------------------------------------------- #
# Small utilities
# --------------------------------------------------------------------------- #
def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def norm_url(url: str) -> str:
    return url.rstrip("/")


def parse_profiles(raw: str | None) -> list[str]:
    if not raw:
        return list(DEFAULT_PROFILES)
    out: list[str] = []
    for part in raw.split(","):
        name = part.strip()
        if not name:
            continue
        if "/" in name or "\\" in name or name in (".", ".."):
            raise SystemExit(f"error: invalid voice profile name {name!r}")
        if name not in out:
            out.append(name)
    if not out:
        raise SystemExit("error: --profiles must name at least one voice profile")
    return out


def parse_ids(raw: str | None) -> list[str]:
    if not raw:
        return list(AIZUCHI_IDS)
    wanted = [x.strip() for x in raw.split(",") if x.strip()]
    unknown = [x for x in wanted if x not in AIZUCHI_IDS]
    if unknown:
        raise SystemExit(f"error: unknown aizuchi id(s) {unknown}; available: {AIZUCHI_IDS}")
    return [x for x in AIZUCHI_IDS if x in wanted]


def http_get_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    with _OPENER.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_json(url: str, payload: dict[str, Any], timeout: float) -> tuple[int, dict[str, str], bytes]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
    except urllib.error.URLError as e:
        raise RuntimeError(f"cannot reach {url}: {e.reason}") from e


def wav_metrics(wav_bytes: bytes) -> dict[str, Any]:
    """Read PCM16 WAV bytes -> duration, sample rate, channels, RMS, peak, clipping."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        width = wf.getsampwidth()
        frames = wf.getnframes()
        raw = wf.readframes(frames)
    if width != 2:
        raise ValueError(f"expected PCM16 WAV, got sample width {width} bytes")
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    n = len(samples)
    if n == 0:
        return {
            "duration_s": 0.0,
            "sample_rate": sr,
            "channels": ch,
            "codec": "pcm_s16le",
            "rms": 0.0,
            "rms_dbfs": None,
            "peak": 0.0,
            "peak_dbfs": None,
            "clipped_ratio": 0.0,
        }
    peak = 0
    sumsq = 0.0
    clipped = 0
    for v in samples:
        av = -v if v < 0 else v
        if av > peak:
            peak = av
        if av >= 32767:
            clipped += 1
        sumsq += float(v) * float(v)
    rms = math.sqrt(sumsq / n) / 32768.0
    peak_f = peak / 32768.0
    return {
        "duration_s": round(n / float(sr * ch), 4),
        "sample_rate": sr,
        "channels": ch,
        "codec": "pcm_s16le",
        "rms": round(rms, 5),
        "rms_dbfs": round(20.0 * math.log10(rms), 2) if rms > 0 else None,
        "peak": round(peak_f, 5),
        "peak_dbfs": round(20.0 * math.log10(peak_f), 2) if peak_f > 0 else None,
        "clipped_ratio": round(clipped / n, 6),
    }


def wav_metrics_file(path: Path) -> dict[str, Any]:
    return wav_metrics(path.read_bytes())


def _float_or_none(raw: Any) -> float | None:
    try:
        return round(float(raw), 2)
    except (TypeError, ValueError):
        return None


def atomic_write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def atomic_write_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# --------------------------------------------------------------------------- #
# Worker lifecycle (own process only)
# --------------------------------------------------------------------------- #
def worker_port(worker_url: str) -> int:
    import urllib.parse

    parsed = urllib.parse.urlparse(worker_url)
    return parsed.port or (443 if parsed.scheme == "https" else 80)


def worker_host(worker_url: str) -> str:
    import urllib.parse

    parsed = urllib.parse.urlparse(worker_url)
    return parsed.hostname or "127.0.0.1"


class OwnWorker:
    """A Qwen3-TTS worker started by this script; cleaned up by PID/process-group only."""

    def __init__(self, worker_url: str, log_path: Path):
        self.worker_url = norm_url(worker_url)
        self.log_path = log_path
        self.proc: subprocess.Popen[bytes] | None = None
        self.log_file: Any = None
        self.pid: int | None = None
        self.cmd: list[str] = []

    def start(self, timeout: float = 180.0) -> None:
        host = worker_host(self.worker_url)
        port = worker_port(self.worker_url)
        venv_python = TTS_PROJECT / ".venv" / "bin" / "python"
        if venv_python.is_file():
            self.cmd = [
                str(venv_python),
                str(TTS_WORKER),
                "--host",
                host,
                "--port",
                str(port),
            ]
        else:
            self.cmd = [
                "uv",
                "run",
                "--project",
                str(TTS_PROJECT),
                "python",
                str(TTS_WORKER),
                "--host",
                host,
                "--port",
                str(port),
            ]
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_path.open("ab")
        env = os.environ.copy()
        # Aizuchi clips are short: 0.6B is enough and much lighter on the shared GPU.
        env.setdefault("CHARMY_TTS_MODEL", "0.6B")
        # 12 Hz codec -> ~12.5 tokens/s; 24 tokens ≈ 1.9 s cap keeps runaway loops short
        # while still leaving room for ~1.3-1.4 s natural lines (longer ones fail duration check).
        env.setdefault("CHARMY_TTS_MAX_NEW_TOKENS", "24")
        print(f"[worker] starting own Qwen3-TTS worker on {self.worker_url} (log: {self.log_path})")
        self.proc = subprocess.Popen(
            self.cmd,
            cwd=str(REPO_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=self.log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.pid = self.proc.pid
        deadline = time.monotonic() + timeout
        last_err: str | None = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    f"own worker exited early with code {self.proc.returncode}; see {self.log_path}"
                )
            try:
                health = http_get_json(f"{self.worker_url}/health", timeout=3.0)
                if health.get("ok"):
                    print(f"[worker] ready (pid {self.pid})")
                    return
            except Exception as e:  # noqa: BLE001
                last_err = f"{type(e).__name__}: {e}"
            time.sleep(0.5)
        raise RuntimeError(
            f"own worker did not become healthy within {timeout:.0f}s ({last_err}); see {self.log_path}"
        )

    def stop(self) -> None:
        if self.proc is None and self.pid is None:
            return
        print(f"[worker] unloading and stopping own worker (pid {self.pid})")
        try:
            http_post_json(f"{self.worker_url}/unload", {}, timeout=30.0)
        except Exception:  # noqa: BLE001
            pass
        proc = self.proc
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                proc.terminate()
            try:
                proc.wait(timeout=10.0)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    proc.kill()
                try:
                    proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    pass
        if self.log_file is not None:
            try:
                self.log_file.close()
            except OSError:
                pass
            self.log_file = None
        self.proc = None
        self.pid = None


def model_short_name(repo: str | None, size: str | None) -> str:
    if repo:
        name = Path(str(repo)).name if "/" in str(repo) else str(repo)
        if name:
            return name
    return f"Qwen3-TTS-12Hz-{size or '?'}-CustomVoice"


def check_worker(worker_url: str, timeout: float = 10.0) -> dict[str, Any]:
    health = http_get_json(f"{worker_url}/health", timeout=timeout)
    models = health.get("models") or {}
    size = models.get("size")
    return {
        "health": health,
        "models": models,
        "size": size,
        "model_name": model_short_name(models.get("custom_repo"), size),
        "supports_instruct": bool(models.get("supports_instruct", str(size).lower() == "1.7b")),
    }


# --------------------------------------------------------------------------- #
# Synthesis + normalization
# --------------------------------------------------------------------------- #
def synth_and_prep(
    spec: dict[str, str],
    worker_url: str,
    worker_info: dict[str, Any],
    args: argparse.Namespace,
) -> dict[str, Any]:
    """Synthesize one clip, normalize it with prep_ref.py, return (wav_bytes, txt, extra)."""
    payload = {
        "text": spec["text"],
        "language": QWEN_LANGUAGE,
        "mode": QWEN_MODE,
        "speaker": QWEN_SPEAKER,
        # Only 1.7B CustomVoice honors instruct; keep it null on 0.6B (recorded in manifest).
        "instruct": spec["instruct"] if worker_info["supports_instruct"] else None,
    }
    clip_id = spec["id"]
    print(f"[{clip_id}] synthesizing 「{spec['text']}」 with Qwen3-TTS ({worker_info['model_name']})...")
    status, headers, audio = http_post_json(f"{worker_url}/synthesize", payload, timeout=args.timeout)
    if status != 200 or not audio.startswith(b"RIFF"):
        detail = audio.decode("utf-8", "replace")[:500] if not audio.startswith(b"RIFF") else f"HTTP {status}"
        raise RuntimeError(f"Qwen /synthesize returned {status}: {detail}")

    with tempfile.TemporaryDirectory(prefix="charmy-aizuchi-") as tmpdir:
        raw_path = Path(tmpdir) / f"{clip_id}_raw.wav"
        raw_path.write_bytes(audio)
        out_path = Path(tmpdir) / f"{clip_id}.wav"
        cmd = [
            sys.executable,
            str(PREP_REF),
            str(raw_path),
            str(out_path),
            "--target-lufs",
            str(TARGET_LUFS),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not out_path.is_file():
            raise RuntimeError(f"prep_ref.py failed: {proc.stderr.strip()}")
        wav_bytes = out_path.read_bytes()
    return {
        "wav_bytes": wav_bytes,
        "qwen_synth_ms": _float_or_none(headers.get("x-synth-ms")),
        "qwen_gen_ms": _float_or_none(headers.get("x-gen-ms")),
        "qwen_total_ms": _float_or_none(headers.get("x-total-ms")),
    }


def build_clip_entry(
    spec: dict[str, str],
    profile: str,
    wav_path: Path,
    txt_path: Path,
    *,
    worker_info: dict[str, Any] | None,
    source_profile: str,
    extra: dict[str, Any] | None = None,
    ts: str | None = None,
) -> dict[str, Any]:
    metrics = wav_metrics_file(wav_path)
    extra = extra or {}
    if "instruct_honored" in extra and extra["instruct_honored"] is not None:
        instruct_honored = bool(extra["instruct_honored"])
    else:
        instruct_honored = bool(worker_info["supports_instruct"]) if worker_info else None
    entry: dict[str, Any] = {
        "id": spec["id"],
        "category": spec["category"],
        "text": txt_path.read_text(encoding="utf-8").strip(),
        "file": wav_path.name,
        "duration_s": metrics["duration_s"],
        "rms_db": metrics["rms_dbfs"],
        "rms_dbfs": metrics["rms_dbfs"],
        "peak": metrics["peak"],
        "peak_dbfs": metrics["peak_dbfs"],
        "clipped_ratio": metrics["clipped_ratio"],
        "sample_rate": metrics["sample_rate"],
        "channels": metrics["channels"],
        "codec": metrics["codec"],
        "instruct": spec["instruct"],
        "instruct_honored": instruct_honored,
        "engine": "qwen3-tts",
        "model": extra.get("model") or (worker_info["model_name"] if worker_info else None),
        "engine_model": f"qwen3-tts:{extra.get('model') or (worker_info['model_name'] if worker_info else 'unknown')}",
        "speaker": QWEN_SPEAKER,
        "language": QWEN_LANGUAGE,
        "ts": ts or now_iso(),
    }
    if source_profile == profile:
        entry.update(
            {
                "source_profile": profile,
                "copied_from": None,
                "qwen_synth_ms": extra.get("qwen_synth_ms"),
                "qwen_gen_ms": extra.get("qwen_gen_ms"),
                "qwen_total_ms": extra.get("qwen_total_ms"),
            }
        )
    else:
        entry.update({"source_profile": source_profile, "copied_from": source_profile})
    if "attempts" in extra:
        entry["attempts"] = extra["attempts"]
        entry["accepted_attempt"] = extra.get("accepted_attempt")
    return entry


# --------------------------------------------------------------------------- #
# Optional ASR (faster-whisper, CPU int8) — same approach as emotion_refs.py
# --------------------------------------------------------------------------- #
def load_asr_model(model_name: str):
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]

    return WhisperModel(model_name, device="cpu", compute_type="int8")


def decode_wav_16k(wav_bytes: bytes):
    import numpy as np  # type: ignore[import-not-found]

    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    if width != 2:
        raise ValueError("ASR decoder supports PCM16 WAV only")
    data = np.frombuffer(frames, dtype="<i2").astype("float32") / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    if rate != 16000 and len(data) > 1:
        n = int(round(len(data) * 16000 / rate))
        old_x = np.linspace(0.0, 1.0, len(data), endpoint=False)
        new_x = np.linspace(0.0, 1.0, n, endpoint=False)
        data = np.interp(new_x, old_x, data).astype("float32")
    return np.ascontiguousarray(data, dtype="float32")


_PUNCT = " \t\r\n　、。！？!?…‥.,・「」『』（）()\"'" + "・ー〜"
_SMALL_KANA = str.maketrans("ぁぃぅぇぉっゃゅょゎ", "あいうえおつやゆよわ")
_VOWELS = set("あいうえお")


def normalize_ja_text(text: str) -> str:
    """Canonical comparison form: katakana->hiragana, drop punctuation/long-vowel marks,
    collapse repeated vowels (へえ/へー/へぇ -> へ, ふうん/ふーん -> ふん)."""
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:  # katakana -> hiragana
            ch = chr(code - 0x60)
        if ch in _PUNCT:
            continue
        ch = ch.translate(_SMALL_KANA)
        if out and ch in _VOWELS and out[-1] == ch:
            continue
        out.append(ch)
    return "".join(out)


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, start=1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1]


def asr_transcribe(model: Any, wav_bytes: bytes) -> dict[str, Any]:
    audio = decode_wav_16k(wav_bytes)
    # No VAD: aizuchi clips are very short and VAD can drop them entirely.
    segments, info = model.transcribe(
        audio,
        language="ja",
        vad_filter=False,
        beam_size=5,
        temperature=0.0,
        condition_on_previous_text=False,
    )
    text = "".join(getattr(seg, "text", "") for seg in segments).strip()
    return {"text": text, "language": getattr(info, "language", None) or "ja"}


def asr_score(model: Any, args: argparse.Namespace, expected: str, wav_bytes: bytes) -> dict[str, Any]:
    res = asr_transcribe(model, wav_bytes)
    exp_norm = normalize_ja_text(expected)
    got_norm = normalize_ja_text(res["text"])
    dist = levenshtein(exp_norm, got_norm)
    cer = round(dist / max(1, len(exp_norm)), 3)
    # Reject repetition loops (e.g. 「へぇぇぇぇ…」) even if they normalize to the expected kana.
    compact = "".join(ch for ch in res["text"] if ch not in _PUNCT and not ch.isspace())
    loop_suspected = len(compact) > max(12, 4 * len(exp_norm))
    match = (exp_norm == got_norm or cer <= 0.34) and not loop_suspected
    return {
        "model": args.asr_model,
        "text": res["text"],
        "language": res["language"],
        "expected": expected,
        "exact": exp_norm == got_norm,
        "cer": cer,
        "loop_suspected": loop_suspected,
        "match": match,
    }


def run_asr(
    args: argparse.Namespace,
    profile_dir: Path,
    ids: list[str],
    model: Any = None,
    note: str | None = None,
) -> tuple[dict[str, Any], str | None]:
    result: dict[str, Any] = {}
    if not args.asr:
        return result, "disabled (--no-asr)"
    if model is None:
        if note:
            return result, note
        try:
            model = load_asr_model(args.asr_model)
        except Exception as e:  # noqa: BLE001
            note = f"ASR unavailable ({type(e).__name__}: {e})"
            print(f"warning: {note}; continuing without ASR", file=sys.stderr)
            return result, note
    specs = {s["id"]: s for s in AIZUCHI_SPECS}
    for clip_id in ids:
        wav_path = profile_dir / f"{clip_id}.wav"
        if not wav_path.is_file():
            continue
        expected = specs[clip_id]["text"]
        try:
            res = asr_score(model, args, expected, wav_path.read_bytes())
            result[clip_id] = res
            print(f"[{clip_id}] ASR: 「{res['text']}」 (CER {res['cer']:.3f})")
        except Exception as e:  # noqa: BLE001
            result[clip_id] = {"model": args.asr_model, "error": f"{type(e).__name__}: {e}", "match": False}
    return result, None


# --------------------------------------------------------------------------- #
# Validation + report
# --------------------------------------------------------------------------- #
def check_metrics(m: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    dur = m.get("duration_s") or 0.0
    if dur < MIN_DURATION_S:
        issues.append(f"duration {dur:.2f}s < {MIN_DURATION_S}s")
    if dur > MAX_DURATION_S:
        issues.append(f"duration {dur:.2f}s > {MAX_DURATION_S}s")
    rms_db = m.get("rms_dbfs")
    if rms_db is None or rms_db < -50.0:
        issues.append(f"silent/too quiet (RMS {rms_db} dBFS)")
    if m.get("clipped_ratio", 0.0) > 0.0 or (m.get("peak") or 0.0) >= 0.999:
        issues.append(f"clipping (peak {m.get('peak')}, clipped_ratio {m.get('clipped_ratio')})")
    if m.get("sample_rate") != SAMPLE_RATE:
        issues.append(f"sample_rate {m.get('sample_rate')} != {SAMPLE_RATE}")
    if m.get("channels") != 1:
        issues.append(f"channels {m.get('channels')} != 1")
    if m.get("codec") != "pcm_s16le":
        issues.append(f"codec {m.get('codec')} != pcm_s16le")
    return {"ok": not issues, "issues": issues}


def validate_entry(entry: dict[str, Any]) -> dict[str, Any]:
    m = dict(entry)
    m["rms_dbfs"] = entry.get("rms_db", entry.get("rms_dbfs"))
    return check_metrics(m)


def _fmt(v: Any, digits: int = 2, dash: str = "—") -> str:
    if v is None:
        return dash
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return str(v)


def write_report(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bench_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    primary = report["primary_profile"]
    items = report["items"]
    asr_map = report.get("asr", {}).get("clips", {})
    ok_count = sum(1 for i in items if i["validation"]["ok"])
    asr_match = sum(1 for v in asr_map.values() if v.get("match"))

    lines: list[str] = []
    lines.append("# Aizuchi bank — placeholder generation & validation (M2-06)")
    lines.append("")
    lines.append(f"- Generated: {report['generated_at']}")
    lines.append(f"- Engine: `{report.get('engine')}` · model `{report.get('model')}` · speaker `{report.get('speaker')}` · language `{report.get('language')}`")
    if report.get("worker_url"):
        lines.append(f"- Worker: {report['worker_url']} (instruct honored: {report.get('instruct_honored')})")
    else:
        lines.append(f"- Worker: not needed for this run (synthesis skipped / --skip-existing; instruct honored: {report.get('instruct_honored')})")
    lines.append(f"- Profiles: {', '.join('`' + p['voice_profile'] + '`' for p in report['profiles'])} (placeholder voice `ono_anna`; identical audio copied into each profile dir)")
    lines.append(f"- Primary profile for measurements: `{primary}`")
    asr_info = report.get("asr") or {}
    if not asr_info.get("requested"):
        lines.append("- ASR: disabled (`--no-asr`)")
    elif asr_info.get("note"):
        lines.append(f"- ASR: {asr_info['note']}")
    else:
        lines.append(f"- ASR: faster-whisper `{asr_info.get('model')}` on {asr_info.get('device')}/{asr_info.get('compute_type')}, language ja, no VAD")
    lines.append(
        f"- Summary: {ok_count}/{len(items)} clips pass format/length/RMS/clipping checks "
        f"(duration {MIN_DURATION_S}–{MAX_DURATION_S} s, no silence, no clipping, 24 kHz mono PCM16); "
        f"ASR match {asr_match}/{len(asr_map)}"
    )
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append("| id | category | text | duration s | RMS dBFS | peak | próby | ASR transcript | CER | pasuje? | checks |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---:|---|---|")
    for it in items:
        asr = asr_map.get(it["id"]) or {}
        asr_text = asr.get("text")
        if asr_text is None:
            asr_text = asr.get("error") or ("skipped" if not asr_info.get("requested") or asr_info.get("note") else "—")
        asr_text = str(asr_text).replace("|", "\\|") or "—"
        if not asr:
            match_txt = "—"
        else:
            match_txt = "tak" if asr.get("match") else "nie"
        issues = it["validation"]["issues"]
        checks = "ok" if it["validation"]["ok"] else "; ".join(issues).replace("|", "\\|")
        lines.append(
            f"| `{it['id']}` | {it['category']} | {it['text']} | {_fmt(it.get('duration_s'), 2)} | "
            f"{_fmt(it.get('rms_db'), 1)} | {_fmt(it.get('peak'), 3)} | {it.get('attempts', '—')} | {asr_text} | "
            f"{_fmt(asr.get('cer'), 3) if 'cer' in asr else '—'} | {match_txt} | {checks} |"
        )
    lines.append("")
    lines.append("Notes:")
    lines.append("- Clips are placeholders synthesized with Qwen3-TTS CustomVoice (`Ono_Anna`), normalized via `prep_ref.py` (silence trim + loudnorm -18 LUFS, mono 24 kHz PCM16).")
    lines.append("- `instruct` is recorded per clip; on a 0.6B worker it is ignored (and not sent; prosody differences between clips come from the text itself), on 1.7B it is honored.")
    lines.append("- `próby` = number of synthesis attempts until the clip passed duration/format checks and (with ASR on) the expected-text check; very short interjections can loop in Qwen3-TTS sampling, so rejected attempts are retried (own worker caps output with CHARMY_TTS_MAX_NEW_TOKENS=24).")
    lines.append("- `pasuje?` = ASR transcript matches the expected text after punctuation/long-vowel normalization (exact or CER <= 0.34); CER is character error rate.")
    lines.append("- Audio is identical across profiles while both use the `ono_anna` placeholder; per-profile dirs/manifests already have the final M2-06 layout.")
    lines.append("")
    lines.append("## Files")
    lines.append("")
    for p in report["profiles"]:
        lines.append(f"- `{p['voice_profile']}/` — {p['clips']} clips ({p['wav_count']} WAV + {p['txt_count']} TXT), manifest `{p['manifest']}`, source: `{p['source']}`")
    lines.append("")
    lines.append("- `manifest.json` — index of profiles + shared engine/model info")
    lines.append("- `bench_report.md` / `bench_report.json` — this report")
    lines.append("")
    (out_dir / "bench_report.md").write_text("\n".join(lines), encoding="utf-8")


# --------------------------------------------------------------------------- #
# Main flow
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    epilog = """\
Worker handling (default port 51903):
  (default)       use an already-running Qwen3-TTS worker at --worker-url; never start/kill processes
  --start-worker  start this script's OWN worker (0.6B by default, log in --worker-log), wait for
                  /health, and stop ONLY that own worker on exit (POST /unload + SIGTERM own PID/group)
  --stop-worker   with an already-running worker: POST /unload when the run finishes (does not kill it)
  --skip-existing skip clips whose .wav+.txt already exist; if all are present no worker is needed

Examples:
  uv run --project services/core python tools/voice/aizuchi.py --start-worker
  uv run --project services/core python tools/voice/aizuchi.py --worker-url http://127.0.0.1:51903
  uv run --project services/core python tools/voice/aizuchi.py --skip-existing --no-asr
"""
    ap = argparse.ArgumentParser(
        description="Generate + validate placeholder Japanese aizuchi clips per voice profile (M2-06).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog,
    )
    ap.add_argument("--worker-url", default=DEFAULT_WORKER_URL, help=f"Qwen3-TTS worker URL (default: {DEFAULT_WORKER_URL})")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help=f"output root (default: {DEFAULT_OUT_DIR})")
    ap.add_argument("--profiles", default=",".join(DEFAULT_PROFILES), help=f"comma-separated voice profiles (default: {','.join(DEFAULT_PROFILES)})")
    ap.add_argument("--ids", default=None, help="comma-separated subset of aizuchi ids (default: all)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--force", action="store_true", help="re-synthesize and overwrite existing clips (default)")
    mode.add_argument("--skip-existing", action="store_true", help="skip synthesis for clips whose .wav and .txt already exist")
    ap.add_argument("--start-worker", action="store_true", help="start own Qwen3-TTS worker on --worker-url and stop it on exit")
    ap.add_argument("--stop-worker", action="store_true", help="POST /unload to an existing worker on exit (does not kill it)")
    ap.add_argument("--worker-log", type=Path, default=Path(DEFAULT_WORKER_LOG), help=f"log file for --start-worker (default: {DEFAULT_WORKER_LOG})")
    ap.add_argument("--attempts", type=int, default=16, help="max synthesis attempts per clip until duration+ASR checks pass (default: 16)")
    ap.add_argument("--timeout", type=float, default=180.0, help="per-request HTTP timeout seconds (default: 180)")
    ap.add_argument("--asr", dest="asr", action="store_true", default=True, help="run faster-whisper ASR validation (default: on)")
    ap.add_argument("--no-asr", dest="asr", action="store_false", help="disable ASR validation")
    ap.add_argument("--asr-model", default="small", help="faster-whisper model name/size (default: small, CPU int8)")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    profiles = parse_profiles(args.profiles)
    ids = parse_ids(args.ids)
    specs = [s for s in AIZUCHI_SPECS if s["id"] in ids]
    out_dir = args.out_dir if args.out_dir.is_absolute() else (Path.cwd() / args.out_dir)
    out_dir = out_dir.resolve()
    primary = profiles[0]
    primary_dir = out_dir / primary
    worker_url = norm_url(args.worker_url)

    if args.attempts < 1:
        ap.error("--attempts must be >= 1")
    if not PREP_REF.is_file():
        print(f"error: missing helper {PREP_REF}", file=sys.stderr)
        return 2

    needs_synth = [
        s
        for s in specs
        if not (
            args.skip_existing
            and (primary_dir / f"{s['id']}.wav").is_file()
            and (primary_dir / f"{s['id']}.txt").is_file()
        )
    ]
    if needs_synth and (not shutil.which("ffmpeg") or not shutil.which("ffprobe")):
        print("error: ffmpeg/ffprobe not found in PATH (needed by prep_ref.py)", file=sys.stderr)
        return 2

    own_worker: OwnWorker | None = None
    worker_info: dict[str, Any] | None = None
    health_before: dict[str, Any] | None = None
    generated_extra: dict[str, dict[str, Any]] = {}
    failures = 0
    exit_code = 0
    asr_model: Any = None
    asr_note: str | None = None

    try:
        if needs_synth:
            if args.start_worker:
                own_worker = OwnWorker(worker_url, args.worker_log)
                own_worker.start()
            try:
                worker_info = check_worker(worker_url)
                health_before = worker_info["health"]
            except Exception as e:  # noqa: BLE001
                print(
                    f"error: Qwen worker not reachable at {worker_url} ({e}).\n"
                    "Start it first, or pass --start-worker to let this script start/stop its own "
                    "worker on that port, e.g.:\n"
                    "  uv run --project services/core python tools/voice/aizuchi.py --start-worker",
                    file=sys.stderr,
                )
                return 2
            if not worker_info["supports_instruct"]:
                print(
                    f"note: worker runs {worker_info['model_name']} (0.6B) — 'instruct' is ignored; "
                    "prosody comes from the text itself (recorded as instruct_honored=false). "
                    "Aizuchi clips are fine on 0.6B.",
                    file=sys.stderr,
                )
        else:
            print(f"all requested clips exist for primary profile '{primary}' — skipping synthesis")

        primary_dir.mkdir(parents=True, exist_ok=True)
        if needs_synth and args.asr:
            try:
                asr_model = load_asr_model(args.asr_model)
            except Exception as e:  # noqa: BLE001
                asr_note = f"ASR unavailable ({type(e).__name__}: {e})"
                print(f"warning: {asr_note}; retries will only check duration/format", file=sys.stderr)
        old_manifest = load_manifest(primary_dir / "manifest.json")
        old_by_id = {c.get("id"): c for c in old_manifest.get("clips", []) if isinstance(c, dict)}
        # 1) Ensure primary profile clips (synthesize with retries, or skip).
        for spec in specs:
            clip_id = spec["id"]
            wav_path = primary_dir / f"{clip_id}.wav"
            txt_path = primary_dir / f"{clip_id}.txt"
            existing_ok = args.skip_existing and wav_path.is_file() and txt_path.is_file()
            if existing_ok:
                print(f"[{clip_id}] skip existing ({wav_path.name}, {txt_path.name})")
                old_entry = old_by_id.get(clip_id, {})
                generated_extra[clip_id] = {
                    "model": old_entry.get("model"),
                    "qwen_synth_ms": old_entry.get("qwen_synth_ms"),
                    "qwen_gen_ms": old_entry.get("qwen_gen_ms"),
                    "qwen_total_ms": old_entry.get("qwen_total_ms"),
                    "qwen_model_size": old_entry.get("qwen_model_size"),
                    "instruct_honored": old_entry.get("instruct_honored"),
                    "attempts": old_entry.get("attempts"),
                    "accepted_attempt": old_entry.get("accepted_attempt"),
                }
                continue
            if worker_info is None:
                print(f"error: cannot synthesize {clip_id}: no worker info", file=sys.stderr)
                failures += 1
                continue

            best: tuple[tuple[Any, ...], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any] | None, int] | None = None
            attempts_log: list[dict[str, Any]] = []
            for attempt in range(1, args.attempts + 1):
                try:
                    res = synth_and_prep(spec, worker_url, worker_info, args)
                except Exception as e:  # noqa: BLE001
                    print(f"[{clip_id}] attempt {attempt}/{args.attempts} failed: {e}", file=sys.stderr)
                    attempts_log.append({"attempt": attempt, "error": str(e), "accepted": False})
                    continue
                m = wav_metrics(res["wav_bytes"])
                check = check_metrics(m)
                asr_res: dict[str, Any] | None = None
                if check["ok"] and asr_model is not None:
                    try:
                        asr_res = asr_score(asr_model, args, spec["text"], res["wav_bytes"])
                    except Exception as e:  # noqa: BLE001
                        asr_res = {"model": args.asr_model, "error": f"{type(e).__name__}: {e}", "match": False}
                accepted = check["ok"] and (
                    asr_model is None or bool(asr_res and asr_res.get("match"))
                )
                cer = asr_res.get("cer") if asr_res and "cer" in asr_res else None
                asr_text = asr_res.get("text") if asr_res else None
                attempts_log.append(
                    {
                        "attempt": attempt,
                        "duration_s": m["duration_s"],
                        "rms_db": m["rms_dbfs"],
                        "checks_ok": check["ok"],
                        "issues": check["issues"],
                        "asr_text": asr_text,
                        "cer": cer,
                        "accepted": accepted,
                    }
                )
                dur = m["duration_s"] or 0.0
                in_range = MIN_DURATION_S <= dur <= MAX_DURATION_S
                rank = (
                    1 if accepted else 0,
                    1 if check["ok"] else 0,
                    1 if (asr_res and asr_res.get("match")) else 0,
                    -(cer if cer is not None else 9.0),
                    1 if in_range else 0,
                    -attempt,
                )
                if best is None or rank > best[0]:
                    best = (rank, res, m, check, asr_res, attempt)
                if accepted:
                    break
                reason_bits = []
                if not check["ok"]:
                    reason_bits.extend(check["issues"])
                if asr_res is not None and not asr_res.get("match"):
                    reason_bits.append(
                        f"ASR 「{asr_res.get('text', asr_res.get('error', '—'))}」 CER {cer}"
                    )
                print(f"[{clip_id}] attempt {attempt}/{args.attempts} rejected: {'; '.join(reason_bits)}")

            if best is None:
                print(f"[{clip_id}] FAILED: all {args.attempts} attempt(s) errored", file=sys.stderr)
                failures += 1
                continue
            rank, res, m, check, asr_res, accepted_attempt = best
            accepted = bool(rank[0])
            ts = now_iso()
            atomic_write_bytes(wav_path, res["wav_bytes"])
            atomic_write_text(txt_path, spec["text"] + "\n")
            generated_extra[clip_id] = {
                "model": worker_info["model_name"],
                "qwen_synth_ms": res["qwen_synth_ms"],
                "qwen_gen_ms": res["qwen_gen_ms"],
                "qwen_total_ms": res["qwen_total_ms"],
                "qwen_model_size": worker_info["size"],
                "instruct_honored": worker_info["supports_instruct"],
                "ts": ts,
                "attempts": accepted_attempt,
                "accepted_attempt": accepted_attempt if accepted else None,
                "attempts_log": attempts_log,
            }
            extra_note = ""
            if not check["ok"]:
                extra_note = f"  [warn: {'; '.join(check['issues'])}]"
            elif not accepted:
                extra_note = "  [warn: no attempt passed ASR match]"
            print(
                f"[{clip_id}] wrote {wav_path.name} after {accepted_attempt} attempt(s) "
                f"({m['duration_s']:.2f} s, {m['sample_rate']} Hz, "
                f"RMS {m['rms_dbfs']} dBFS, peak {m['peak']:.3f}){extra_note}"
            )
            if not accepted:
                failures += 1

        # 2) Materialize the other profiles from the primary (same placeholder voice -> identical audio).
        for profile in profiles[1:]:
            pdir = out_dir / profile
            pdir.mkdir(parents=True, exist_ok=True)
            for spec in specs:
                clip_id = spec["id"]
                src_wav = primary_dir / f"{clip_id}.wav"
                src_txt = primary_dir / f"{clip_id}.txt"
                if not src_wav.is_file() or not src_txt.is_file():
                    continue
                dst_wav = pdir / f"{clip_id}.wav"
                dst_txt = pdir / f"{clip_id}.txt"
                atomic_write_bytes(dst_wav, src_wav.read_bytes())
                atomic_write_text(dst_txt, src_txt.read_text(encoding="utf-8"))

        # 3) Build manifests for each profile from files on disk.
        model_name = None
        instruct_honored: bool | None = None
        if worker_info is not None:
            model_name = worker_info["model_name"]
            instruct_honored = worker_info["supports_instruct"]
        for cid in ids:
            ex = generated_extra.get(cid) or {}
            if model_name is None and ex.get("model"):
                model_name = ex["model"]
            if instruct_honored is None and ex.get("instruct_honored") is not None:
                instruct_honored = ex["instruct_honored"]
        if model_name is None:
            old = load_manifest(primary_dir / "manifest.json")
            model_name = old.get("model")
            if instruct_honored is None:
                instruct_honored = old.get("instruct_honored")

        profile_meta: list[dict[str, Any]] = []
        profile_manifests: dict[str, dict[str, Any]] = {}
        for profile in profiles:
            pdir = out_dir / profile
            clips: list[dict[str, Any]] = []
            for spec in specs:
                clip_id = spec["id"]
                wav_path = pdir / f"{clip_id}.wav"
                txt_path = pdir / f"{clip_id}.txt"
                if not wav_path.is_file() or not txt_path.is_file():
                    continue
                ex = generated_extra.get(clip_id) or {}
                if profile != primary:
                    ex = dict(ex)
                    ex["model"] = ex.get("model") or model_name
                entry = build_clip_entry(
                    spec,
                    profile,
                    wav_path,
                    txt_path,
                    worker_info=worker_info,
                    source_profile=primary,
                    extra=ex,
                    ts=ex.get("ts") if profile == primary else None,
                )
                if entry.get("instruct_honored") is None and instruct_honored is not None:
                    entry["instruct_honored"] = instruct_honored
                if entry.get("model") is None:
                    entry["model"] = model_name
                    entry["engine_model"] = f"qwen3-tts:{model_name}"
                entry["validation"] = validate_entry(entry)
                clips.append(entry)
            manifest = {
                "schema": 1,
                "description": "Placeholder Japanese aizuchi/reaction bank (M2-06) — play instantly from disk",
                "voice_profile": profile,
                "placeholder_voice": "ono_anna",
                "engine": "qwen3-tts",
                "model": model_name,
                "engine_model": f"qwen3-tts:{model_name}" if model_name else "qwen3-tts",
                "speaker": QWEN_SPEAKER,
                "language": QWEN_LANGUAGE,
                "instruct_honored": instruct_honored,
                "updated_at": now_iso(),
                "clips": clips,
            }
            atomic_write_json(pdir / "manifest.json", manifest)
            profile_manifests[profile] = manifest
            wav_count = sum(1 for c in clips if (pdir / c["file"]).is_file())
            txt_count = sum(1 for c in clips if (pdir / f"{c['id']}.txt").is_file())
            profile_meta.append(
                {
                    "voice_profile": profile,
                    "manifest": f"{profile}/manifest.json",
                    "clips": len(clips),
                    "wav_count": wav_count,
                    "txt_count": txt_count,
                    "source": "generated" if profile == primary else f"copied_from:{primary}",
                }
            )

        index = {
            "schema": 1,
            "description": "Placeholder Japanese aizuchi/reaction bank (M2-06) — profiles index",
            "engine": "qwen3-tts",
            "model": model_name,
            "engine_model": f"qwen3-tts:{model_name}" if model_name else "qwen3-tts",
            "speaker": QWEN_SPEAKER,
            "language": QWEN_LANGUAGE,
            "updated_at": now_iso(),
            "profiles": {
                p["voice_profile"]: {
                    "manifest": p["manifest"],
                    "clips": p["clips"],
                    "source": p["source"],
                }
                for p in profile_meta
            },
        }
        atomic_write_json(out_dir / "manifest.json", index)

        # 4) ASR validation on the primary profile (other profiles are byte-identical copies).
        asr_clips, asr_note = run_asr(args, primary_dir, ids, model=asr_model, note=asr_note)
        asr_requested = bool(args.asr)

        # 5) Bench report.
        items = profile_manifests[primary]["clips"]
        report = {
            "generated_at": now_iso(),
            "engine": "qwen3-tts",
            "model": model_name,
            "speaker": QWEN_SPEAKER,
            "language": QWEN_LANGUAGE,
            "instruct_honored": instruct_honored,
            "worker_url": worker_url if needs_synth else None,
            "health_before": health_before,
            "primary_profile": primary,
            "profiles": profile_meta,
            "limits": {
                "duration_s": [MIN_DURATION_S, MAX_DURATION_S],
                "target_lufs": TARGET_LUFS,
                "sample_rate": SAMPLE_RATE,
            },
            "asr": {
                "requested": asr_requested,
                "model": args.asr_model if asr_requested else None,
                "device": "cpu",
                "compute_type": "int8",
                "note": asr_note,
                "clips": asr_clips,
            },
            "items": items,
        }
        write_report(report, out_dir)

        bad = [i["id"] for i in items if not i["validation"]["ok"]]
        asr_bad = [cid for cid, v in asr_clips.items() if not v.get("match")]
        if failures:
            print(f"generation finished with {failures} failure(s)", file=sys.stderr)
            exit_code = max(exit_code, 1)
        if bad:
            print(f"validation issues for: {', '.join(bad)}", file=sys.stderr)
            exit_code = max(exit_code, 1)
        if asr_requested and asr_note is None and asr_bad:
            print(f"ASR mismatch for: {', '.join(asr_bad)}", file=sys.stderr)
            exit_code = max(exit_code, 1)
        print(f"manifest: {out_dir / 'manifest.json'}")
        print(f"report:   {out_dir / 'bench_report.md'}")
        print(f"json:     {out_dir / 'bench_report.json'}")
    finally:
        if own_worker is not None:
            own_worker.stop()
        elif args.stop_worker:
            try:
                http_post_json(f"{worker_url}/unload", {}, timeout=30.0)
                print(f"[worker] POST /unload sent to {worker_url}")
            except Exception as e:  # noqa: BLE001
                print(f"warning: /unload failed: {e}", file=sys.stderr)

    return exit_code


def load_manifest(path: Path) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("clips"), list):
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return {"schema": 1, "clips": []}


if __name__ == "__main__":
    raise SystemExit(main())
