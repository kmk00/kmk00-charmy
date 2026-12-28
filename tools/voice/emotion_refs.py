#!/usr/bin/env python3
"""Generate per-emotion placeholder reference clips (Qwen3-TTS) and validate them on VoxCPM2.

Foundation for M2-05 "voice direction": short Japanese reference clips in Kana's register for the
four emotions Core will map to references: neutral / teasing / angry / soft.

Two steps (the script does NOT start or stop the workers itself — start them yourself on free ports):

  1. GENERATE (default): asks a running Qwen3-TTS worker (CustomVoice, speaker Ono_Anna) for one
     clip per emotion with an emotion-specific ``instruct``, normalizes it with
     ``tools/voice/prep_ref.py`` (silence trim + loudnorm -18 LUFS, mono 24 kHz PCM16) and writes:
         <out-dir>/<emotion>.wav
         <out-dir>/<emotion>.txt        exact transcript (use as ref_text)
         <out-dir>/manifest.json        emotion, instruct, text, duration_s, rms, sample_rate, ...
     ``instruct`` is only honored by the 1.7B CustomVoice model. If the worker runs 0.6B, the script
     refuses by default (use --allow-no-instruct to generate anyway and record the limitation).

  2. VALIDATE (--validate-voxcpm): uses a running VoxCPM2 worker to clone a test line through
     ``/synthesize_stream`` with ref_audio=<emotion>.wav and ref_text=<emotion>.txt (mode clone).
     Measures client TTFA (first audio frame), server first_chunk_ms, prompt build time, synth time,
     audio duration and RTF, saves <out-dir>/check_<emotion>.wav, optionally runs faster-whisper
     (small, CPU int8) on each result, and writes <out-dir>/bench_report.md (+ bench_report.json).

Workers (start in separate terminals, stop with POST /unload + kill your own PID when done):

    # Qwen3-TTS 1.7B (needed for instruct):
    CHARMY_TTS_MODEL=1.7B uv run --project services/tts-qwen python services/tts-qwen/worker.py \\
        --host 127.0.0.1 --port 51901

    # VoxCPM2 (run only after the Qwen worker is unloaded/stopped — GPU memory!):
    uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py \\
        --host 127.0.0.1 --port 51902

Usage (from the repo root, core env or uv):

    uv run --project services/core python tools/voice/emotion_refs.py
    uv run --project services/core python tools/voice/emotion_refs.py --worker-url http://127.0.0.1:51901
    uv run --project services/core python tools/voice/emotion_refs.py --validate-voxcpm \\
        --voxcpm-url http://127.0.0.1:51902
    uv run --project services/core python tools/voice/emotion_refs.py --generate --validate-voxcpm

No extra Python dependencies are required: HTTP uses the stdlib, faster-whisper (ASR) is optional
(graceful skip if missing; pass --no-asr to disable).
"""
from __future__ import annotations

import argparse
import array
import datetime as dt
import http.client
import io
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "voices" / "placeholder" / "emotions"
PREP_REF = Path(__file__).resolve().with_name("prep_ref.py")

DEFAULT_QWEN_URL = "http://127.0.0.1:51901"
DEFAULT_VOXCPM_URL = "http://127.0.0.1:51902"

QWEN_SPEAKER = "Ono_Anna"
QWEN_LANGUAGE = "Japanese"
QWEN_MODE = "custom"
TARGET_LUFS = -18.0

# Test line for VoxCPM2 validation (neutral-ish Kana line; the reference clip carries the emotion).
CHECK_TEXT = "ちょっと、何してるのよ。"
WARMUP_TEXT = "……しょうがないわね。"

# Kana placeholder references: short Japanese lines in her register, no emoji/romaji, 2-4 s each.
EMOTION_SPECS: list[dict[str, str]] = [
    {
        "emotion": "neutral",
        "text": "……ふうん。別にいいわよ。",
        "instruct": "落ち着いたトーンで、少しだけ気だるそうに、自然体で話してください。",
    },
    {
        "emotion": "teasing",
        "text": "ふふん、また忘れちゃったの？",
        "instruct": "楽しそうに、少しからかうような笑みを含んだ、上げ気味の声で話してください。",
    },
    {
        "emotion": "angry",
        "text": "もう！何度言ったら分かるのよ。いい加減にしなさい！",
        "instruct": "かなり怒って、声を張り上げて、早口で鋭く話してください。",
    },
    {
        "emotion": "soft",
        "text": "……無理しなくていいわよ。",
        "instruct": "小さな声で、やさしく、落ち着いて、相手を気遣うように話してください。",
    },
]
EMOTIONS = [s["emotion"] for s in EMOTION_SPECS]


# --------------------------------------------------------------------------- #
# Small utilities
# --------------------------------------------------------------------------- #
def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def norm_url(url: str) -> str:
    return url.rstrip("/")


def parse_emotions(raw: str | None) -> list[str]:
    if not raw:
        return list(EMOTIONS)
    wanted = [e.strip() for e in raw.split(",") if e.strip()]
    unknown = [e for e in wanted if e not in EMOTIONS]
    if unknown:
        raise SystemExit(f"error: unknown emotion(s) {unknown}; available: {EMOTIONS}")
    # keep canonical order, drop duplicates
    return [e for e in EMOTIONS if e in wanted]


def http_get_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_json(url: str, payload: dict[str, Any], timeout: float) -> tuple[int, dict[str, str], bytes]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
    except urllib.error.URLError as e:
        raise RuntimeError(f"cannot reach {url}: {e.reason}") from e


def wav_metrics(wav_bytes: bytes) -> dict[str, Any]:
    """Read PCM16 WAV bytes/stream -> duration, sample rate, channels, RMS, peak."""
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
        return {"duration_s": 0.0, "sample_rate": sr, "channels": ch, "rms": 0.0, "rms_dbfs": None, "peak": 0.0, "clipped_ratio": 0.0}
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
    return {
        "duration_s": round(n / float(sr * ch), 4),
        "sample_rate": sr,
        "channels": ch,
        "rms": round(rms, 5),
        "rms_dbfs": round(20.0 * math.log10(rms), 2) if rms > 0 else None,
        "peak": round(peak / 32768.0, 5),
        "clipped_ratio": round(clipped / n, 6),
    }


def wav_metrics_file(path: Path) -> dict[str, Any]:
    return wav_metrics(path.read_bytes())


def pcm16_to_wav(pcm: bytes, sr: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm)
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# CHARMY_STREAM_V1 client (same protocol as services/tts-voxcpm)
# --------------------------------------------------------------------------- #
def stream_request(host: str, port: int, path: str, payload: dict[str, Any], timeout: float = 300.0) -> dict[str, Any]:
    """POST a JSON payload, parse a CHARMY_STREAM_V1 response and time the first audio frame."""
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    t0 = time.perf_counter()
    try:
        conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        result: dict[str, Any] = {
            "status": resp.status,
            "headers": {k.lower(): v for k, v in resp.getheaders()},
            "ttfb_ms": None,
            "ttfa_ms": None,
            "done_ms": None,
            "header": None,
            "chunks": 0,
            "pcm": bytearray(),
            "meta": None,
            "error": None,
        }
        if resp.status != 200:
            detail = resp.read().decode("utf-8", "replace").strip()
            result["error"] = detail[:1000] or f"HTTP {resp.status}"
            result["done_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            return result

        buf = bytearray()
        header_parsed = False
        first_byte = True
        while True:
            data = resp.read1(65536)
            now = time.perf_counter()
            if not data:
                break
            if first_byte:
                result["ttfb_ms"] = (now - t0) * 1000.0
                first_byte = False
            buf.extend(data)
            if not header_parsed:
                nl = buf.find(b"\n")
                if nl < 0:
                    continue
                line = bytes(buf[:nl]).decode("utf-8", "replace")
                del buf[: nl + 1]
                magic, _, rest = line.partition(" ")
                if magic != "CHARMY_STREAM_V1":
                    result["error"] = f"unexpected stream magic: {line[:200]!r}"
                    break
                try:
                    result["header"] = json.loads(rest)
                except json.JSONDecodeError as e:
                    result["error"] = f"bad stream header JSON: {e}"
                    break
                header_parsed = True
            while len(buf) >= 5:
                ftype, flen = struct.unpack(">BI", buf[:5])
                if len(buf) < 5 + flen:
                    break
                payload_bytes = bytes(buf[5 : 5 + flen])
                del buf[: 5 + flen]
                if ftype == 0x01:
                    if result["ttfa_ms"] is None:
                        result["ttfa_ms"] = (now - t0) * 1000.0
                    result["chunks"] += 1
                    result["pcm"].extend(payload_bytes)
                elif ftype == 0x02:
                    try:
                        result["meta"] = json.loads(payload_bytes.decode("utf-8"))
                    except json.JSONDecodeError as e:
                        result["error"] = f"bad stream meta JSON: {e}"
                elif ftype == 0x03:
                    try:
                        detail = json.loads(payload_bytes.decode("utf-8")).get("detail", "")
                    except Exception:  # noqa: BLE001
                        detail = payload_bytes.decode("utf-8", "replace")
                    result["error"] = str(detail) or "stream error frame"
        result["done_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return result
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Step 1: generate references with Qwen3-TTS CustomVoice
# --------------------------------------------------------------------------- #
def load_manifest(path: Path) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("clips"), list):
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return {"schema": 1, "clips": []}


def save_manifest(path: Path, manifest: dict[str, Any]) -> None:
    clips_by_emotion = {c.get("emotion"): c for c in manifest.get("clips", []) if isinstance(c, dict)}
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for emo in EMOTIONS:
        if emo in clips_by_emotion:
            ordered.append(clips_by_emotion[emo])
            seen.add(emo)
    for emo, clip in clips_by_emotion.items():
        if emo not in seen and clip:
            ordered.append(clip)
    manifest["clips"] = ordered
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def model_short_name(repo: str | None, size: str | None) -> str:
    if repo:
        name = Path(str(repo)).name if "/" in str(repo) else str(repo)
        if name:
            return name
    return f"Qwen3-TTS-12Hz-{size or '?'}-CustomVoice"


def generate_refs(args: argparse.Namespace, emotions: list[str], out_dir: Path, manifest: dict[str, Any]) -> int:
    worker_url = norm_url(args.worker_url)
    try:
        health = http_get_json(f"{worker_url}/health", timeout=10.0)
    except Exception as e:  # noqa: BLE001
        print(
            f"error: Qwen worker not reachable at {worker_url} ({e}).\n"
            "Start it first, e.g.:\n"
            "  CHARMY_TTS_MODEL=1.7B uv run --project services/tts-qwen python "
            "services/tts-qwen/worker.py --host 127.0.0.1 --port 51901",
            file=sys.stderr,
        )
        return 2

    models = health.get("models") or {}
    size = models.get("size")
    supports_instruct = bool(models.get("supports_instruct", str(size).lower() == "1.7b"))
    model_name = model_short_name(models.get("custom_repo"), size)
    if not supports_instruct and not args.allow_no_instruct:
        print(
            f"error: Qwen worker at {worker_url} runs {model_name} (size={size}) which ignores "
            "'instruct' (only 1.7B CustomVoice honors it). Restart the worker with "
            "CHARMY_TTS_MODEL=1.7B, or pass --allow-no-instruct to generate without style control.",
            file=sys.stderr,
        )
        return 2
    if not supports_instruct:
        print(
            "warning: worker model ignores 'instruct'; generated refs will not differ in style "
            "(recorded as instruct_honored=false in manifest.json).",
            file=sys.stderr,
        )
    if not PREP_REF.is_file():
        print(f"error: missing helper {PREP_REF}", file=sys.stderr)
        return 2
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("error: ffmpeg/ffprobe not found in PATH (needed by prep_ref.py)", file=sys.stderr)
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest.update(
        {
            "schema": 1,
            "description": "Placeholder per-emotion reference clips for Kana (M2-05 foundation)",
            "engine": "qwen3-tts",
            "model": model_name,
            "speaker": QWEN_SPEAKER,
            "language": QWEN_LANGUAGE,
            "updated_at": now_iso(),
        }
    )
    existing = {c.get("emotion"): c for c in manifest.get("clips", []) if isinstance(c, dict)}
    specs = {s["emotion"]: s for s in EMOTION_SPECS}
    failures = 0

    for emotion in emotions:
        spec = specs[emotion]
        wav_path = out_dir / f"{emotion}.wav"
        txt_path = out_dir / f"{emotion}.txt"
        if args.skip_existing and wav_path.is_file() and txt_path.is_file():
            print(f"[{emotion}] skip existing ({wav_path.name}, {txt_path.name})")
            if emotion not in existing:
                # Reconstruct a minimal entry so the manifest stays complete.
                m = wav_metrics_file(wav_path)
                existing[emotion] = {
                    "emotion": emotion,
                    "instruct": spec["instruct"],
                    "text": txt_path.read_text(encoding="utf-8").strip(),
                    "duration_s": m["duration_s"],
                    "rms": m["rms"],
                    "rms_dbfs": m["rms_dbfs"],
                    "peak": m["peak"],
                    "sample_rate": m["sample_rate"],
                    "channels": m["channels"],
                    "codec": "pcm_s16le",
                    "engine": "qwen3-tts",
                    "model": model_name,
                    "speaker": QWEN_SPEAKER,
                    "language": QWEN_LANGUAGE,
                    "ts": now_iso(),
                    "instruct_honored": supports_instruct,
                    "note": "reconstructed from existing files with --skip-existing",
                }
            continue

        payload = {
            "text": spec["text"],
            "language": QWEN_LANGUAGE,
            "mode": QWEN_MODE,
            "speaker": QWEN_SPEAKER,
            "instruct": spec["instruct"],
        }
        print(f"[{emotion}] synthesizing with Qwen3-TTS ({model_name})...")
        try:
            status, headers, audio = http_post_json(f"{worker_url}/synthesize", payload, timeout=args.timeout)
        except Exception as e:  # noqa: BLE001
            print(f"[{emotion}] FAILED: request error: {e}", file=sys.stderr)
            failures += 1
            continue
        if status != 200 or not audio.startswith(b"RIFF"):
            detail = audio.decode("utf-8", "replace")[:500] if not audio.startswith(b"RIFF") else f"HTTP {status}"
            print(f"[{emotion}] FAILED: Qwen /synthesize returned {status}: {detail}", file=sys.stderr)
            failures += 1
            continue

        ts = now_iso()
        with tempfile.TemporaryDirectory(prefix="charmy-emotion-ref-") as tmpdir:
            raw_path = Path(tmpdir) / f"{emotion}_raw.wav"
            raw_path.write_bytes(audio)
            tmp_out = Path(tmpdir) / f"{emotion}.wav"
            cmd = [
                sys.executable,
                str(PREP_REF),
                str(raw_path),
                str(tmp_out),
                "--target-lufs",
                str(TARGET_LUFS),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0 or not tmp_out.is_file():
                print(f"[{emotion}] FAILED: prep_ref.py error: {proc.stderr.strip()}", file=sys.stderr)
                failures += 1
                continue
            prep_summary: dict[str, Any] = {}
            try:
                prep_summary = json.loads(proc.stdout)
            except json.JSONDecodeError:
                pass
            wav_path.write_bytes(tmp_out.read_bytes())
        txt_path.write_text(spec["text"] + "\n", encoding="utf-8")

        metrics = wav_metrics_file(wav_path)
        entry: dict[str, Any] = {
            "emotion": emotion,
            "instruct": spec["instruct"],
            "text": spec["text"],
            "duration_s": metrics["duration_s"],
            "rms": metrics["rms"],
            "rms_dbfs": metrics["rms_dbfs"],
            "peak": metrics["peak"],
            "clipped_ratio": metrics["clipped_ratio"],
            "sample_rate": metrics["sample_rate"],
            "channels": metrics["channels"],
            "codec": "pcm_s16le",
            "engine": "qwen3-tts",
            "model": model_name,
            "engine_model": f"qwen3-tts:{model_name}",
            "speaker": QWEN_SPEAKER,
            "language": QWEN_LANGUAGE,
            "ts": ts,
            "instruct_honored": supports_instruct,
            "qwen_model_size": size,
            "wav": wav_path.name,
            "txt": txt_path.name,
            "qwen_synth_ms": _float_or_none(headers.get("x-synth-ms")),
            "qwen_gen_ms": _float_or_none(headers.get("x-gen-ms")),
            "qwen_total_ms": _float_or_none(headers.get("x-total-ms")),
            "prep_ref_duration_s": prep_summary.get("duration_s"),
        }
        existing[emotion] = entry
        manifest["clips"] = [c for c in existing.values() if c]
        save_manifest(out_dir / "manifest.json", manifest)
        rms_note = f"{metrics['rms_dbfs']} dBFS" if metrics["rms_dbfs"] is not None else "silent!"
        print(
            f"[{emotion}] wrote {wav_path.name} ({metrics['duration_s']:.2f} s, "
            f"{metrics['sample_rate']} Hz, RMS {rms_note}, peak {metrics['peak']:.3f})"
        )

    manifest["updated_at"] = now_iso()
    manifest["clips"] = [c for c in existing.values() if c]
    manifest.setdefault("engine", "qwen3-tts")
    save_manifest(out_dir / "manifest.json", manifest)
    if failures:
        print(f"generation finished with {failures} failure(s)", file=sys.stderr)
        return 1
    print(f"manifest: {out_dir / 'manifest.json'}")
    return 0


def _float_or_none(raw: Any) -> float | None:
    try:
        return round(float(raw), 2)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Optional ASR (faster-whisper, CPU int8)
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


_PUNCT = " \t\r\n　、。！？!?…‥.,・「」『』（）()\"'" + "・"


def normalize_ja_text(text: str) -> str:
    return "".join(ch for ch in text if ch not in _PUNCT)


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
    segments, info = model.transcribe(audio, language="ja", vad_filter=True)
    text = "".join(getattr(seg, "text", "") for seg in segments).strip()
    return {"text": text, "language": getattr(info, "language", None) or "ja"}


# --------------------------------------------------------------------------- #
# Step 2: validate references on VoxCPM2 via /synthesize_stream
# --------------------------------------------------------------------------- #
def validate_voxcpm(args: argparse.Namespace, emotions: list[str], out_dir: Path) -> int:
    worker_url = norm_url(args.voxcpm_url)
    parsed = urllib.parse.urlparse(worker_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 80
    try:
        health_before = http_get_json(f"{worker_url}/health", timeout=10.0)
    except Exception as e:  # noqa: BLE001
        print(
            f"error: VoxCPM2 worker not reachable at {worker_url} ({e}).\n"
            "Start it first (after stopping the Qwen worker), e.g.:\n"
            "  uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py "
            "--host 127.0.0.1 --port 51902",
            file=sys.stderr,
        )
        return 2

    missing = [e for e in emotions if not ((out_dir / f"{e}.wav").is_file() and (out_dir / f"{e}.txt").is_file())]
    if missing:
        print(
            f"error: missing reference files for {missing} in {out_dir}; run generation first.",
            file=sys.stderr,
        )
        return 2

    asr_model = None
    asr_note: str | None = None
    if args.asr:
        try:
            asr_model = load_asr_model(args.asr_model)
        except Exception as e:  # noqa: BLE001
            asr_note = f"ASR unavailable ({type(e).__name__}: {e})"
            print(f"warning: {asr_note}; continuing without ASR", file=sys.stderr)

    out_dir.mkdir(parents=True, exist_ok=True)
    generated_at = now_iso()
    results: list[dict[str, Any]] = []

    # Warmup / cold start: load model + warm the default placeholder prompt (if present).
    default_wav = REPO_ROOT / "data" / "voices" / "placeholder" / "ref_ja.wav"
    warmup_payload: dict[str, Any] = {
        "text": WARMUP_TEXT,
        "language": "Japanese",
        "mode": "custom" if default_wav.is_file() else "clone",
        "speaker": None,
        "instruct": None,
        "ref_audio": None,
        "ref_text": None,
    }
    if not default_wav.is_file():
        first = emotions[0]
        warmup_payload.update(
            {
                "mode": "clone",
                "ref_audio": str((out_dir / f"{first}.wav").resolve()),
                "ref_text": (out_dir / f"{first}.txt").read_text(encoding="utf-8").strip(),
            }
        )
    print("[warmup] loading VoxCPM2 / warming default prompt...")
    warm = stream_request(host, port, "/synthesize_stream", warmup_payload, timeout=args.timeout)
    warmup_info = {
        "status": warm["status"],
        "ttfb_ms": _round(warm["ttfb_ms"]),
        "ttfa_ms": _round(warm["ttfa_ms"]),
        "done_ms": _round(warm["done_ms"]),
        "chunks": warm["chunks"],
        "meta": warm["meta"],
        "error": warm["error"],
        "loaded_before": health_before.get("loaded"),
    }
    if warm["status"] != 200 or warm["error"]:
        print(f"warning: warmup request failed: {warm['error'] or warm['status']}", file=sys.stderr)

    failures = 0
    for emotion in emotions:
        wav_path = (out_dir / f"{emotion}.wav").resolve()
        txt_path = out_dir / f"{emotion}.txt"
        ref_text = txt_path.read_text(encoding="utf-8").strip()
        ref_metrics = wav_metrics_file(wav_path)
        payload = {
            "text": args.check_text,
            "language": "Japanese",
            "mode": "clone",
            "speaker": None,
            "instruct": None,
            "ref_audio": str(wav_path),
            "ref_text": ref_text,
        }
        print(f"[{emotion}] validating ref on VoxCPM2 ({args.runs} run(s))...")
        runs: list[dict[str, Any]] = []
        last_pcm = bytearray()
        last_sr = 0
        last_header = None
        for run_idx in range(args.runs):
            r = stream_request(host, port, "/synthesize_stream", payload, timeout=args.timeout)
            meta = r["meta"] or {}
            sr = int((r["header"] or {}).get("sample_rate") or meta.get("sample_rate") or 48000)
            pcm_len = len(r["pcm"])
            audio_s = (pcm_len / 2.0 / sr) if sr else 0.0
            run_rec: dict[str, Any] = {
                "run": run_idx,
                "status": r["status"],
                "ok": r["status"] == 200 and not r["error"] and pcm_len > 0 and meta is not None,
                "error": r["error"],
                "ttfb_ms": _round(r["ttfb_ms"]),
                "ttfa_ms": _round(r["ttfa_ms"]),
                "done_ms": _round(r["done_ms"]),
                "chunks": r["chunks"],
                "audio_s": round(audio_s, 3),
                "sample_rate": sr,
                "server_first_chunk_ms": meta.get("first_chunk_ms"),
                "synth_ms": meta.get("synth_ms"),
                "gen_ms": meta.get("gen_ms"),
                "clone_prompt_ms": meta.get("clone_prompt_ms"),
                "total_ms": meta.get("total_ms"),
                "rtf": meta.get("rtf"),
                "wall_rtf": round((r["done_ms"] or 0.0) / 1000.0 / audio_s, 3) if audio_s > 0 else None,
            }
            if not run_rec["ok"]:
                print(f"[{emotion}] run {run_idx} FAILED: status={r['status']} error={r['error']}", file=sys.stderr)
            runs.append(run_rec)
            if run_rec["ok"]:
                last_pcm = r["pcm"]
                last_sr = sr
                last_header = r["header"]

        ok_runs = [r for r in runs if r["ok"]]
        record: dict[str, Any] = {
            "emotion": emotion,
            "ref_audio": str(wav_path),
            "ref_text": ref_text,
            "ref_duration_s": ref_metrics["duration_s"],
            "ref_rms_dbfs": ref_metrics["rms_dbfs"],
            "ref_sample_rate": ref_metrics["sample_rate"],
            "check_text": args.check_text,
            "status": 200 if ok_runs else (runs[0]["status"] if runs else None),
            "ok": len(ok_runs) == len(runs) and bool(ok_runs),
            "error": None if ok_runs else (runs[0]["error"] if runs else "no runs"),
            "runs": runs,
        }
        if ok_runs:
            first = ok_runs[0]
            warm_runs = ok_runs[1:] if len(ok_runs) > 1 else ok_runs
            last = ok_runs[-1]
            record.update(
                {
                    "first_ttfa_ms": first["ttfa_ms"],
                    "warm_ttfa_ms": round(sum(r["ttfa_ms"] for r in warm_runs if r["ttfa_ms"] is not None) / len([r for r in warm_runs if r["ttfa_ms"] is not None]), 2) if any(r["ttfa_ms"] is not None for r in warm_runs) else None,
                    "prompt_build_ms": first["clone_prompt_ms"],
                    "synth_ms": last["synth_ms"],
                    "gen_ms": last["gen_ms"],
                    "done_ms": last["done_ms"],
                    "chunks": last["chunks"],
                    "audio_s": last["audio_s"],
                    "sample_rate": last["sample_rate"],
                    "rtf": last["rtf"],
                    "wall_rtf": last["wall_rtf"],
                    "server_first_chunk_ms": last["server_first_chunk_ms"],
                    "stream_header": last_header,
                }
            )
            check_wav = out_dir / f"check_{emotion}.wav"
            wav_bytes = pcm16_to_wav(bytes(last_pcm), last_sr)
            check_wav.write_bytes(wav_bytes)
            chk_metrics = wav_metrics(wav_bytes)
            record.update(
                {
                    "check_wav": check_wav.name,
                    "check_duration_s": chk_metrics["duration_s"],
                    "check_rms": chk_metrics["rms"],
                    "check_rms_dbfs": chk_metrics["rms_dbfs"],
                    "check_peak": chk_metrics["peak"],
                    "check_clipped_ratio": chk_metrics["clipped_ratio"],
                }
            )
            if asr_model is not None:
                try:
                    asr_res = asr_transcribe(asr_model, wav_bytes)
                    expected_norm = normalize_ja_text(args.check_text)
                    got_norm = normalize_ja_text(asr_res["text"])
                    dist = levenshtein(expected_norm, got_norm)
                    record["asr"] = {
                        "model": args.asr_model,
                        "text": asr_res["text"],
                        "language": asr_res["language"],
                        "expected": args.check_text,
                        "exact": expected_norm == got_norm,
                        "cer": round(dist / max(1, len(expected_norm)), 3),
                    }
                except Exception as e:  # noqa: BLE001
                    record["asr"] = {"model": args.asr_model, "error": f"{type(e).__name__}: {e}"}
            else:
                record["asr"] = {"skipped": True, "reason": asr_note or "disabled (--no-asr)"}
            print(
                f"[{emotion}] OK: ref {ref_metrics['duration_s']:.2f}s, warm TTFA {record['warm_ttfa_ms']} ms "
                f"(first {record['first_ttfa_ms']} ms, prompt {record['prompt_build_ms']} ms), "
                f"audio {record['audio_s']:.2f}s, RTF {record['rtf']}, "
                f"ASR: {record.get('asr', {}).get('text', record.get('asr', {}).get('error', 'skipped'))!r}"
            )
        else:
            failures += 1

        results.append(record)

    try:
        health_after = http_get_json(f"{worker_url}/health", timeout=10.0)
    except Exception:  # noqa: BLE001
        health_after = None
    report = {
        "generated_at": generated_at,
        "engine": "voxcpm2",
        "worker_url": worker_url,
        "check_text": args.check_text,
        "runs_per_ref": args.runs,
        "health_before": health_before,
        "health_after": health_after,
        "warmup": warmup_info,
        "asr": {
            "requested": bool(args.asr),
            "model": args.asr_model if args.asr else None,
            "device": "cpu",
            "compute_type": "int8",
            "note": asr_note,
        },
        "items": results,
    }
    write_bench_report(report, out_dir)
    print(f"report: {out_dir / 'bench_report.md'}")
    print(f"json:   {out_dir / 'bench_report.json'}")
    return 1 if failures else 0


def _round(v: float | None) -> float | None:
    return round(v, 2) if v is not None else None


def _fmt(v: Any, digits: int = 1, dash: str = "—") -> str:
    if v is None:
        return dash
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return str(v)


def write_bench_report(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bench_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    hb = report.get("health_before") or {}
    models = hb.get("models") or {}
    ha = report.get("health_after") or {}
    ma = ha.get("models") or {}
    config_src = ma if ma else models
    warm = report.get("warmup") or {}
    wm = warm.get("meta") or {}
    asr_info = report.get("asr") or {}

    lines: list[str] = []
    lines.append("# Emotion reference validation on VoxCPM2 (M2-05 foundation)")
    lines.append("")
    lines.append(f"- Generated: {report['generated_at']}")
    lines.append(f"- Worker: {report['worker_url']} (engine `voxcpm2`)")
    if config_src:
        lines.append(
            f"- Config: repo={config_src.get('repo')} device={config_src.get('device')} "
            f"dtype={config_src.get('dtype')} sample_rate={config_src.get('sample_rate')} "
            f"optimize={config_src.get('optimize')} timesteps={config_src.get('inference_timesteps')} "
            f"cfg_value={config_src.get('cfg_value')} cache_prompt={config_src.get('cache_prompt')}"
        )
    lines.append(f"- Test line (`text`): 「{report['check_text']}」")
    lines.append(
        f"- Mode: `clone` with `ref_audio=<emotion>.wav` + `ref_text=<emotion>.txt`, endpoint `/synthesize_stream`, "
        f"{report['runs_per_ref']} run(s) per reference (first call builds the prompt cache; later calls are warm)."
    )
    if warm:
        lines.append(
            f"- Warmup/cold-start request: status {warm.get('status')}, wall {warm.get('done_ms')} ms, "
            f"TTFA {warm.get('ttfa_ms')} ms, audio {_fmt(wm.get('audio_seconds'), 2)} s "
            f"(loaded before: {warm.get('loaded_before')}; error: {warm.get('error')})"
        )
    if asr_info.get("requested"):
        if asr_info.get("note"):
            lines.append(f"- ASR: {asr_info['note']}")
        else:
            lines.append(
                f"- ASR: faster-whisper `{asr_info.get('model')}` on {asr_info.get('device')}/{asr_info.get('compute_type')}, language ja"
            )
    else:
        lines.append("- ASR: disabled (`--no-asr`)")

    ok_items = [i for i in report["items"] if i.get("ok")]
    lines.append(f"- Summary: {len(ok_items)}/{len(report['items'])} references validated OK")
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append(
        "| emotion | ref s | ref RMS dBFS | TTFA warm ms | TTFA first ms | prompt build ms | synth ms | audio s | RTF | chunks | check RMS dBFS | ASR transcript | CER |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for it in report["items"]:
        asr = it.get("asr") or {}
        asr_text = asr.get("text")
        if asr_text is None:
            asr_text = asr.get("error") or ("skipped" if asr.get("skipped") else "—")
        asr_text = str(asr_text).replace("|", "\\|")
        cer = asr.get("cer")
        lines.append(
            f"| {it['emotion']} | {_fmt(it.get('ref_duration_s'), 2)} | {_fmt(it.get('ref_rms_dbfs'), 1)} | "
            f"{_fmt(it.get('warm_ttfa_ms'), 1)} | {_fmt(it.get('first_ttfa_ms'), 1)} | "
            f"{_fmt(it.get('prompt_build_ms'), 0)} | {_fmt(it.get('synth_ms'), 0)} | "
            f"{_fmt(it.get('audio_s'), 2)} | {_fmt(it.get('rtf'), 3)} | {_fmt(it.get('chunks'), 0)} | "
            f"{_fmt(it.get('check_rms_dbfs'), 1)} | {asr_text or '—'} | {_fmt(cer, 3) if cer is not None else '—'} |"
        )
    lines.append("")
    lines.append("Notes:")
    lines.append("- **TTFA warm** = client wall time from POST to first PCM audio frame on a run whose reference prompt was already cached.")
    lines.append("- **TTFA first** = first call for that reference (includes VoxCPM2 prompt-feature build, reported separately as **prompt build ms**).")
    lines.append("- **synth ms / RTF** are server-reported (`meta` trailer of `/synthesize_stream`) for the last run; RTF = synth seconds / audio seconds.")
    lines.append("- **CER** = character error rate of the ASR transcript vs. the test line after stripping punctuation/whitespace.")
    lines.append("- Audio outputs: `check_<emotion>.wav` (48 kHz PCM16 mono, streamed result of the last run).")

    failed = [i for i in report["items"] if not i.get("ok")]
    if failed:
        lines += ["", "## Failures", ""]
        for it in failed:
            lines.append(f"- **{it['emotion']}**: status={it.get('status')} error={str(it.get('error'))[:400]}")
    lines.append("")
    (out_dir / "bench_report.md").write_text("\n".join(lines), encoding="utf-8")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    epilog = """\
Workers are NOT started/stopped by this script. Start them manually on free ports:
  Qwen (1.7B — required for instruct):
    CHARMY_TTS_MODEL=1.7B uv run --project services/tts-qwen python services/tts-qwen/worker.py --host 127.0.0.1 --port 51901
  VoxCPM2 (run only after the Qwen worker is unloaded and stopped):
    uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py --host 127.0.0.1 --port 51902
Stop each worker afterwards with `curl -X POST <url>/unload` and kill your own PID.

Modes:
  (default)             generate reference clips + manifest.json with Qwen3-TTS
  --generate            same as default (explicit)
  --validate-voxcpm     validate existing clips on VoxCPM2 (/synthesize_stream) and write bench_report.md
  --generate --validate-voxcpm   run both steps sequentially (workers must both be reachable during run —
                                 avoid this on a 16 GB GPU; run them in separate invocations instead)
"""
    ap = argparse.ArgumentParser(
        description="Generate per-emotion placeholder reference clips and validate them on VoxCPM2.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog,
    )
    ap.add_argument("--generate", action="store_true", help="generate reference clips with Qwen3-TTS (default if no mode flag is given)")
    ap.add_argument("--validate-voxcpm", action="store_true", help="validate reference clips on VoxCPM2 via /synthesize_stream and write bench_report.md")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help=f"output directory (default: {DEFAULT_OUT_DIR})")
    ap.add_argument("--worker-url", default=DEFAULT_QWEN_URL, help=f"Qwen3-TTS worker URL (default: {DEFAULT_QWEN_URL})")
    ap.add_argument("--voxcpm-url", default=DEFAULT_VOXCPM_URL, help=f"VoxCPM2 worker URL (default: {DEFAULT_VOXCPM_URL})")
    ap.add_argument("--emotions", default=",".join(EMOTIONS), help=f"comma-separated subset of: {','.join(EMOTIONS)} (default: all)")
    ap.add_argument("--force", action="store_true", help="overwrite existing clips (default behavior; kept for clarity)")
    ap.add_argument("--skip-existing", action="store_true", help="skip emotions whose .wav and .txt already exist")
    ap.add_argument("--allow-no-instruct", action="store_true", help="allow generating on Qwen 0.6B even though it ignores instruct")
    ap.add_argument("--timeout", type=float, default=300.0, help="HTTP timeout in seconds (default: 300)")
    ap.add_argument("--runs", type=int, default=2, help="VoxCPM2 streaming runs per reference (default: 2: first builds prompt, rest warm)")
    ap.add_argument("--check-text", default=CHECK_TEXT, help=f"test line synthesized on VoxCPM2 (default: {CHECK_TEXT})")
    ap.add_argument("--asr", dest="asr", action="store_true", default=True, help="run faster-whisper ASR on check WAVs when available (default: on)")
    ap.add_argument("--no-asr", dest="asr", action="store_false", help="disable ASR transcription")
    ap.add_argument("--asr-model", default="small", help="faster-whisper model name/size (default: small, CPU int8)")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.runs < 1:
        ap.error("--runs must be >= 1")
    emotions = parse_emotions(args.emotions)
    out_dir = args.out_dir if args.out_dir.is_absolute() else (Path.cwd() / args.out_dir)
    out_dir = out_dir.resolve()

    do_generate = args.generate or not args.validate_voxcpm
    do_validate = args.validate_voxcpm
    exit_code = 0

    if do_generate:
        manifest = load_manifest(out_dir / "manifest.json")
        rc = generate_refs(args, emotions, out_dir, manifest)
        exit_code = max(exit_code, rc)

    if do_validate:
        rc = validate_voxcpm(args, emotions, out_dir)
        exit_code = max(exit_code, rc)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
