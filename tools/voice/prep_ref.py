#!/usr/bin/env python3
"""Prepare a reference voice clip for zero-shot cloning (Qwen3-TTS Base / VoxCPM2 / CosyVoice).

Usage:
    python tools/voice/prep_ref.py INPUT OUTPUT.wav [--start S] [--end E] [--target-lufs -18]

What it does (via ffmpeg, no extra Python deps):
    * cuts INPUT to [--start, --end] seconds (accurate re-encode; omit to use the whole file),
    * trims leading/trailing silence (threshold -45 dB, keeps ~50 ms padding),
    * normalizes loudness to --target-lufs (single-pass EBU R128 loudnorm, true peak -1.5 dBTP),
    * converts to mono, 24 kHz, PCM16 WAV (the sample rate of Qwen3-TTS's output / reference encoder).

Examples:
    python tools/voice/prep_ref.py raw.mp3 data/voices/me/ref_ja.wav --start 12.5 --end 24.0
    python tools/voice/prep_ref.py recording.mp4 out.wav --start 3 --end 11 --target-lufs -18

Tips:
    * Prefer 5-15 s of clean, single-speaker speech cut at a sentence boundary.
    * Write down the exact transcript of the produced clip (it is the `ref_text` for cloning).
    * If the source has music/noise/other speakers, separate vocals first (UVR5 / MVSEP /
      demucs) and feed the vocal stem into this script; that is optional and not done here.
    * Accepted inputs: anything ffmpeg can decode (wav, mp3, mp4, m4a, flac, ogg, webm, ...).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SAMPLE_RATE = 24000
SILENCE_DB = "-45dB"


def require_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        sys.exit("error: ffmpeg not found in PATH (install ffmpeg first)")
    if not shutil.which("ffprobe"):
        sys.exit("error: ffprobe not found in PATH (install ffmpeg first)")


def probe(path: Path) -> dict:
    out = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,codec_name,sample_rate,channels",
            "-of", "json", str(path),
        ],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)


def measure_loudnorm(path: Path, target_i: float) -> dict | None:
    """Optional first loudnorm pass to report measured loudness (not required for correctness)."""
    filters = (
        f"silenceremove=start_periods=1:start_silence=0.05:start_threshold={SILENCE_DB}:detection=peak,"
        "areverse,"
        f"silenceremove=start_periods=1:start_silence=0.05:start_threshold={SILENCE_DB}:detection=peak,"
        "areverse,"
        f"loudnorm=I={target_i}:TP=-1.5:LRA=11:print_format=json"
    )
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", filters, "-f", "null", "-"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return None
    err = proc.stderr
    start = err.rfind("{")
    end = err.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(err[start : end + 1])
    except json.JSONDecodeError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Cut/trim/loudnorm a reference clip to mono 24 kHz PCM16 WAV.",
        epilog="See the module docstring for details and tips.",
    )
    ap.add_argument("input", type=Path, help="input media file (wav/mp3/mp4/...)")
    ap.add_argument("output", type=Path, help="output WAV path (PCM16 mono 24 kHz)")
    ap.add_argument("--start", type=float, default=None, help="start time in seconds (default 0)")
    ap.add_argument("--end", type=float, default=None, help="end time in seconds (default EOF)")
    ap.add_argument("--target-lufs", type=float, default=-18.0, help="target integrated loudness in LUFS (default -18)")
    ap.add_argument("--keep-silence", action="store_true", help="do not trim leading/trailing silence")
    ap.add_argument("--no-loudnorm", action="store_true", help="skip loudness normalization")
    args = ap.parse_args()

    require_ffmpeg()
    src: Path = args.input
    dst: Path = args.output
    if not src.is_file():
        sys.exit(f"error: input not found: {src}")
    if args.start is not None and args.start < 0:
        sys.exit("error: --start must be >= 0")
    if args.start is not None and args.end is not None and args.end <= args.start:
        sys.exit("error: --end must be greater than --start")
    if args.end is not None and args.end <= 0:
        sys.exit("error: --end must be > 0")

    dst.parent.mkdir(parents=True, exist_ok=True)

    af: list[str] = []
    if not args.keep_silence:
        # Trim leading and trailing silence (two one-sided silenceremove passes with areverse).
        af += [
            f"silenceremove=start_periods=1:start_silence=0.05:start_threshold={SILENCE_DB}:detection=peak",
            "areverse",
            f"silenceremove=start_periods=1:start_silence=0.05:start_threshold={SILENCE_DB}:detection=peak",
            "areverse",
        ]
    if not args.no_loudnorm:
        af.append(f"loudnorm=I={args.target_lufs}:TP=-1.5:LRA=11")
    af += [f"aresample={SAMPLE_RATE}", "aformat=sample_fmts=s16:channel_layouts=mono"]
    filtergraph = ",".join(af)

    cmd: list[str] = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    start = args.start or 0.0
    if args.start is not None and args.start > 0:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(src)]
    if args.end is not None:
        cmd += ["-t", f"{max(0.0, args.end - start):.3f}"]
    cmd += ["-vn", "-map_metadata", "-1", "-af", filtergraph, "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(dst)]

    with tempfile.TemporaryDirectory() as _:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit(f"error: ffmpeg failed (exit {proc.returncode})")

    info = probe(dst)
    duration = float(info.get("format", {}).get("duration", 0.0) or 0.0)
    stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
    if duration <= 0:
        sys.exit("error: output has zero duration (check --start/--end and input audio)")

    summary = {
        "output": str(dst),
        "duration_s": round(duration, 3),
        "sample_rate": int(stream.get("sample_rate", 0) or 0),
        "channels": int(stream.get("channels", 0) or 0),
        "codec": stream.get("codec_name"),
        "size_bytes": dst.stat().st_size,
        "target_lufs": None if args.no_loudnorm else args.target_lufs,
        "loudnorm_measured": measure_loudnorm(dst, args.target_lufs) if not args.no_loudnorm else None,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
