"""Kreator głosu (M3-04): klip → normalizacja → auto-transkrypt → test syntezy → profil.

Normalizacja używa tej samej receptury co ``tools/voice/prep_ref.py`` (ffmpeg:
przycięcie ciszy −45 dB, loudnorm −18 LUFS, mono 24 kHz PCM16). Szkice klipów leżą
w ``data/voice-drafts/<draftId>/`` (sprzątane po 24 h), gotowe profile w
``data/voices/<profileId>/`` (``ref_audio.wav``, ``ref_text.txt``, ``profile.json``).
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

from .tts import build_synthesize_payload
from .util import utc_now_iso

logger = logging.getLogger("charmy.voice_wizard")

APP_VERSION = "0.1.0"
MAX_UPLOAD_BYTES = 15_000_000
MIN_CLIP_SECONDS = 2.0
MAX_CLIP_SECONDS = 30.0
IDEAL_MIN_SECONDS = 5.0
IDEAL_MAX_SECONDS = 15.0
TARGET_LUFS = -18.0
SAMPLE_RATE = 24000
DRAFT_TTL_SECONDS = 24 * 3600
MAX_DRAFTS = 10
MAX_TRANSCRIPT_CHARS = 500
ALLOWED_ENGINES = ("qwen3-tts", "voxcpm2")
RESERVED_PROFILE_IDS = frozenset({"placeholder"})  # wbudowane refy w data/voices/placeholder/
_SAFE_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".flac", ".ogg", ".webm", ".opus", ".aac"}
_DRAFT_ID_RE = re.compile(r"^[a-f0-9]{8,32}$")
_PROFILE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")

_SILENCE_DB = "-45dB"


class VoiceWizardError(ValueError):
    """Błąd kreatora głosu z kodem i komunikatem dla użytkownika."""

    def __init__(self, message: str, *, code: str = "voice_error", hint: str | None = None):
        super().__init__(message)
        self.code = code
        self.hint = hint


def _drafts_root(config: Any) -> Path:
    return Path(config.data_dir) / "voice-drafts"


def cleanup_drafts(drafts_root: Path, *, max_age_s: float = DRAFT_TTL_SECONDS, max_keep: int = MAX_DRAFTS, now: float | None = None) -> int:
    """Usuwa stare/nadmiarowe szkice klipów. Zwraca liczbę usuniętych katalogów."""
    if not drafts_root.is_dir():
        return 0
    current = time.time() if now is None else now
    entries: list[tuple[float, Path]] = []
    for entry in drafts_root.iterdir():
        if not entry.is_dir():
            continue
        try:
            mtime = entry.stat().st_mtime
        except OSError:
            continue
        entries.append((mtime, entry))
    entries.sort(key=lambda item: item[0], reverse=True)  # najnowsze pierwsze
    removed = 0
    for index, (mtime, entry) in enumerate(entries):
        too_old = current - mtime > max_age_s
        too_many = index >= max_keep
        if too_old or too_many:
            shutil.rmtree(entry, ignore_errors=True)
            removed += 1
    return removed


def _safe_extension(filename: str) -> str:
    ext = Path(str(filename or "")).suffix.lower()
    return ext if ext in _SAFE_EXTENSIONS else ".bin"


def _probe_duration(path: Path, ffprobe: str) -> float | None:
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    try:
        return float(proc.stdout.strip().splitlines()[0])
    except (ValueError, IndexError):
        return None


def _wav_stats(wav_bytes: bytes) -> dict[str, Any]:
    """Duration + RMS/peak z WAV PCM16 mono 24 kHz (numpy, bez ffmpeg)."""
    import numpy as np  # type: ignore[import-not-found]

    with wave.open(__import__("io").BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
        nframes = wf.getnframes()
    if width != 2 or rate <= 0:
        raise VoiceWizardError("Przetworzony klip nie jest poprawnym WAV PCM16.", code="decode_failed")
    data = np.frombuffer(frames, dtype="<i2").astype("float32") / 32768.0
    if data.size == 0:
        raise VoiceWizardError("Przetworzony klip jest pusty.", code="voice_too_short")
    rms = float(np.sqrt(np.mean(np.square(data))))
    peak = float(np.max(np.abs(data)))
    rms_db = 20.0 * float(np.log10(max(rms, 1e-9)))
    peak_db = 20.0 * float(np.log10(max(peak, 1e-9)))
    return {
        "durationS": round(nframes / float(rate), 3),
        "sampleRate": rate,
        "channels": channels,
        "rmsDb": round(rms_db, 2),
        "peakDb": round(peak_db, 2),
        "peak": round(peak, 3),
    }


def prepare_clip(
    config: Any,
    audio_bytes: bytes,
    *,
    filename: str = "clip",
    target_lufs: float = TARGET_LUFS,
    now: float | None = None,
) -> dict[str, Any]:
    """Dekoduje, przycina ciszę, normalizuje i zapisuje szkic klipu referencyjnego."""
    if not isinstance(audio_bytes, (bytes, bytearray)) or not audio_bytes:
        raise VoiceWizardError("Pusty plik audio.", code="voice_empty")
    if len(audio_bytes) > MAX_UPLOAD_BYTES:
        raise VoiceWizardError(
            f"Plik audio jest za duży ({len(audio_bytes)} B; limit {MAX_UPLOAD_BYTES // 1_000_000} MB).",
            code="voice_too_large",
        )
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise VoiceWizardError(
            "Brak ffmpeg/ffprobe w PATH — kreator głosu potrzebuje ffmpeg do normalizacji klipu.",
            code="ffmpeg_missing",
            hint="Zainstaluj ffmpeg (np. pakiet systemowy) albo użyj gotowego klipu z data/voices/.",
        )
    drafts_root = _drafts_root(config)
    drafts_root.mkdir(parents=True, exist_ok=True)
    cleanup_drafts(drafts_root, now=now)
    draft_id = secrets.token_hex(6)
    draft_dir = drafts_root / draft_id
    draft_dir.mkdir(parents=True)
    safe_name = Path(str(filename or "clip")).name
    src = draft_dir / f"input{_safe_extension(safe_name)}"
    out = draft_dir / "ref.wav"
    try:
        src.write_bytes(bytes(audio_bytes))
        original_duration = _probe_duration(src, ffprobe)
        filters = [
            f"silenceremove=start_periods=1:start_silence=0.05:start_threshold={_SILENCE_DB}:detection=peak",
            "areverse",
            f"silenceremove=start_periods=1:start_silence=0.05:start_threshold={_SILENCE_DB}:detection=peak",
            "areverse",
            f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
            f"aresample={SAMPLE_RATE}",
            "aformat=sample_fmts=s16:channel_layouts=mono",
        ]
        cmd = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(src), "-vn", "-map_metadata", "-1",
            "-af", ",".join(filters),
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired as exc:
            raise VoiceWizardError("Przetwarzanie klipu trwało zbyt długo (limit 90 s).", code="decode_timeout") from exc
        if proc.returncode != 0 or not out.is_file():
            tail = (proc.stderr or "").strip().splitlines()[-1:] or ["nieznany błąd"]
            raise VoiceWizardError(
                f"Nie udało się zdekodować klipu audio ({tail[0][:160]}).",
                code="decode_failed",
                hint="Obsługiwane formaty: WAV, MP3, M4A, MP4, FLAC, OGG, WEBM, OPUS.",
            )
        wav_bytes = out.read_bytes()
        stats = _wav_stats(wav_bytes)
        duration = float(stats["durationS"])
        if duration < MIN_CLIP_SECONDS:
            raise VoiceWizardError(
                f"Klip po przycięciu ciszy ma {duration:.1f} s — minimum to {MIN_CLIP_SECONDS:.0f} s (zalecane 8–15 s).",
                code="voice_too_short",
            )
        if duration > MAX_CLIP_SECONDS:
            raise VoiceWizardError(
                f"Klip ma {duration:.1f} s — maksimum to {MAX_CLIP_SECONDS:.0f} s (zalecane 8–15 s). Przytnij klip.",
                code="voice_too_long",
            )
        warnings: list[str] = []
        if duration < IDEAL_MIN_SECONDS:
            warnings.append(f"Krótki klip ({duration:.1f} s) — zalecane 8–15 s czystej mowy.")
        if duration > IDEAL_MAX_SECONDS:
            warnings.append(f"Długi klip ({duration:.1f} s) — zalecane 8–15 s; dłuższy klip wolniej się przetwarza.")
        if float(stats["peak"]) >= 0.999:
            warnings.append("Klip może mieć clipping — sprawdź jakość nagrania.")
        meta = {
            "schema": 1,
            "draftId": draft_id,
            "createdAt": utc_now_iso(),
            "sourceName": safe_name,
            "originalDurationS": round(original_duration, 3) if original_duration is not None else None,
            "durationS": duration,
            "sampleRate": stats["sampleRate"],
            "channels": stats["channels"],
            "rmsDb": stats["rmsDb"],
            "peakDb": stats["peakDb"],
            "targetLufs": target_lufs,
            "warnings": warnings,
        }
        (draft_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            src.unlink()
        except OSError:
            pass
    except Exception:
        shutil.rmtree(draft_dir, ignore_errors=True)
        raise
    original_s = meta.get("originalDurationS")
    return {
        "ok": True,
        "kind": "voice_prepare",
        "draftId": draft_id,
        "sourceName": safe_name,
        "durationS": duration,
        "originalDurationS": original_s,
        "trimmedS": round(max(0.0, float(original_s or duration) - duration), 2),
        "sampleRate": stats["sampleRate"],
        "channels": stats["channels"],
        "rmsDb": stats["rmsDb"],
        "peakDb": stats["peakDb"],
        "sizeBytes": len(wav_bytes),
        "warnings": warnings,
        "refWavBase64": base64.b64encode(wav_bytes).decode("ascii"),
    }


def get_draft(config: Any, draft_id: Any) -> dict[str, Any]:
    """Zwraca ``{draftDir, wavPath, meta}`` dla szkicu albo rzuca ``VoiceWizardError``."""
    if not isinstance(draft_id, str) or not _DRAFT_ID_RE.match(draft_id):
        raise VoiceWizardError("Niepoprawny identyfikator szkicu klipu.", code="draft_invalid")
    draft_dir = _drafts_root(config) / draft_id
    wav_path = draft_dir / "ref.wav"
    meta_path = draft_dir / "meta.json"
    if not wav_path.is_file() or not meta_path.is_file():
        raise VoiceWizardError(
            "Nie znaleziono szkicu klipu (wygasł lub został usunięty) — wgraj klip ponownie.",
            code="draft_not_found",
        )
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {}
    if not isinstance(meta, dict):
        meta = {}
    return {"draftId": draft_id, "draftDir": draft_dir, "wavPath": wav_path, "meta": meta}


def validate_transcript(raw: Any) -> str:
    text = raw.strip() if isinstance(raw, str) else ""
    if not text:
        raise VoiceWizardError(
            "Transkrypt klipu nie może być pusty — wpisz dokładnie to, co jest wypowiedziane w klipie.",
            code="voice_transcript_empty",
        )
    if len(text) > MAX_TRANSCRIPT_CHARS:
        raise VoiceWizardError(
            f"Transkrypt może mieć maks. {MAX_TRANSCRIPT_CHARS} znaków (jest {len(text)}).",
            code="voice_transcript_too_long",
        )
    return text


def _relative_or_absolute(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def save_voice_profile(config: Any, companion_id: str, payload: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """Zapisuje profil głosu (klip + transkrypt + profile.json) do ``data/voices/<id>``."""
    draft_id = payload.get("draftId")
    draft = get_draft(config, draft_id)
    profile_id = payload.get("profileId")
    if not isinstance(profile_id, str) or not _PROFILE_ID_RE.match(profile_id.strip()):
        raise VoiceWizardError(
            "Id profilu musi mieć 2–32 znaki: małe litery, cyfry, myślnik lub podkreślenie (np. kana-voice).",
            code="voice_invalid_profile",
        )
    profile_id = profile_id.strip()
    if profile_id in RESERVED_PROFILE_IDS:
        raise VoiceWizardError(
            f"Id '{profile_id}' jest zarezerwowane dla wbudowanych głosów referencyjnych — wybierz inną nazwę (np. {companion_id}-voice).",
            code="voice_reserved_profile",
        )
    engine = str(payload.get("engine") or "qwen3-tts").strip().lower()
    if engine not in ALLOWED_ENGINES:
        raise VoiceWizardError(f"Nieznany silnik głosu: {engine!r} (dozwolone: {', '.join(ALLOWED_ENGINES)}).", code="voice_invalid_engine")
    transcript = validate_transcript(payload.get("transcript"))
    raw_name = payload.get("name")
    name = (raw_name.strip() if isinstance(raw_name, str) else "")[:80] or profile_id

    voices_root: Path = Path(config.data_dir) / "voices"
    target_dir = voices_root / profile_id
    target_dir.mkdir(parents=True, exist_ok=True)
    backup: str | None = None
    if (target_dir / "profile.json").is_file():
        backups_root: Path = Path(config.data_dir) / "backups" / "voices"
        backups_root.mkdir(parents=True, exist_ok=True)
        stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
        backup_dir = backups_root / f"{profile_id}-{stamp}"
        counter = 2
        while backup_dir.exists():
            backup_dir = backups_root / f"{profile_id}-{stamp}-{counter}"
            counter += 1
        backup_dir.mkdir(parents=True)
        for entry in target_dir.iterdir():
            if entry.is_file():
                shutil.copy2(entry, backup_dir / entry.name)
        backup = f"backups/voices/{backup_dir.name}"

    ref_wav = target_dir / "ref_audio.wav"
    shutil.copy2(draft["wavPath"], ref_wav)
    (target_dir / "ref_text.txt").write_text(transcript + "\n", encoding="utf-8")
    meta = draft["meta"]
    created_at = utc_now_iso()
    profile = {
        "schema": 1,
        "id": profile_id,
        "name": name,
        "engine": engine,
        "language": "ja",
        "durationS": meta.get("durationS"),
        "sampleRate": meta.get("sampleRate", SAMPLE_RATE),
        "rmsDb": meta.get("rmsDb"),
        "transcript": transcript,
        "sourceName": meta.get("sourceName"),
        "createdAt": created_at,
        "appVersion": APP_VERSION,
    }
    (target_dir / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    ref_audio_value = _relative_or_absolute(ref_wav, Path(config.repo_root))
    # sanity: payload builder musi zbudować tryb clone z tym klipem
    synth_payload = build_synthesize_payload(
        "テスト", {"engine": engine, "profile": profile_id, "mode": "clone", "refAudio": ref_audio_value, "refText": transcript}, Path(config.repo_root)
    )
    if synth_payload.get("mode") != "clone" or synth_payload.get("ref_audio") != str(ref_wav.resolve()):
        raise VoiceWizardError("Nie udało się zweryfikować profilu głosu (payload klonowania).", code="voice_save_failed")
    warnings: list[str] = []
    if backup:
        warnings.append(f"Nadpisano istniejący profil — kopia zapasowa: data/{backup}.")
    profile.update(
        {
            "refAudio": ref_audio_value,
            "refAudioPath": _relative_or_absolute(ref_wav, Path(config.data_dir)),
            "refText": transcript,
            "backup": backup,
            "files": ["ref_audio.wav", "ref_text.txt", "profile.json"],
        }
    )
    return {
        "ok": True,
        "kind": "voice_save",
        "companionId": companion_id,
        "id": profile_id,
        "name": name,
        "engine": engine,
        "transcript": transcript,
        "refAudio": ref_audio_value,
        "refAudioPath": profile["refAudioPath"],
        "refText": transcript,
        "durationS": meta.get("durationS"),
        "sampleRate": meta.get("sampleRate", SAMPLE_RATE),
        "rmsDb": meta.get("rmsDb"),
        "createdAt": created_at,
        "backup": backup,
        "warnings": warnings,
        "profile": profile,
    }
