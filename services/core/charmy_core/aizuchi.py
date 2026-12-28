"""Bank aizuchi/reakcji (M2-06): krótkie gotowe klipy JP odtwarzane natychmiast.

Klipy leżą w ``data/voices/placeholder/aizuchi/<voice_profile>/`` (generowane przez
``tools/voice/aizuchi.py``: ``<id>.wav`` + manifest per profil). Core wybiera jeden
krótki klip (≤ ~2 s) na początku tury użytkownika i wysyła go jako zdarzenie
``aizuchi`` — bez LLM i bez TTS, więc odtwarzanie jest natychmiastowe.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

#: Maksymalny czas klipu aizuchi (sekundy) — dłuższe (np. wadliwe generacje TTS) są pomijane.
MAX_AITZUCHI_SECONDS = 2.2

#: Preferowane kategorie per tryb tury (pierwsza istniejąca wygrywa).
CATEGORY_PREFERENCE: dict[str, tuple[str, ...]] = {
    "text": ("listening", "neutral", "teasing", "thinking", "soft"),
    "ptt": ("listening", "neutral", "teasing", "soft", "thinking"),
}

_MODE_ALIASES = {"text": "text", "user": "text", "ptt": "ptt", "audio": "ptt", "voice": "ptt"}


def bank_dir(data_dir: Path, profile: str) -> Path:
    return Path(data_dir) / "voices" / "placeholder" / "aizuchi" / profile


def load_bank(data_dir: Path, profile: str) -> list[dict[str, Any]]:
    """Wczytuje poprawny bank klipów z manifestu profilu (puste, gdy brak/psuty)."""
    base = bank_dir(data_dir, profile)
    manifest = base / "manifest.json"
    if not manifest.is_file():
        return []
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    clips = data.get("clips") if isinstance(data, dict) else None
    if not isinstance(clips, list):
        return []
    result: list[dict[str, Any]] = []
    for clip in clips:
        if not isinstance(clip, dict):
            continue
        file_name = clip.get("file")
        if not isinstance(file_name, str) or not file_name or "/" in file_name or "\\" in file_name:
            continue
        wav = base / file_name
        if not wav.is_file():
            continue
        try:
            size = wav.stat().st_size
            duration = float(clip.get("duration_s") or 0.0)
        except (OSError, TypeError, ValueError):
            continue
        if size < 44:
            continue
        # Zależnie od metadanych: gdy duration_s nieznane, sprawdzamy tylko rozmiar.
        if duration > 0 and not (0.1 <= duration <= MAX_AITZUCHI_SECONDS):
            continue
        if duration <= 0 and size > 400_000:  # ~4 s 24 kHz PCM16 — za długie na aizuchi
            continue
        result.append(
            {
                "id": str(clip.get("id") or wav.stem),
                "category": str(clip.get("category") or "neutral").lower(),
                "text": str(clip.get("text") or ""),
                "file": file_name,
                "duration_s": duration,
                "path": wav,
            }
        )
    return result


def pick_aizuchi(
    data_dir: Path,
    profile: str,
    *,
    mode: str = "text",
    last_id: str | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any] | None:
    """Wybiera klip aizuchi: preferencja kategorii wg trybu, bez powtórki ostatniego."""
    clips = load_bank(data_dir, profile)
    if not clips:
        return None
    prefs = CATEGORY_PREFERENCE.get(_MODE_ALIASES.get(mode, "text"), CATEGORY_PREFERENCE["text"])
    pool: list[dict[str, Any]] = []
    for category in prefs:
        pool = [clip for clip in clips if clip["category"] == category]
        if pool:
            break
    if not pool:
        pool = clips
    fresh = [clip for clip in pool if clip["id"] != last_id]
    pool = fresh or pool
    chooser = rng or random
    return chooser.choice(pool)
