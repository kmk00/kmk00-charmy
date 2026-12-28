"""Drobne narzędzia wspólne: zapis atomowy, czas, maskowanie sekretów, JSONL."""

from __future__ import annotations

import json
import os
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> datetime:
    """Zwraca bieżący czas UTC (aware)."""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Zwraca bieżący czas UTC w formacie ISO 8601 (sekundy)."""
    return utc_now().isoformat(timespec="seconds")


def atomic_write_text(path: Path, text: str, mode: int = 0o644) -> None:
    """Zapisuje plik atomowo (tmp + rename) i ustawia uprawnienia."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
        try:
            os.chmod(path, mode)
        except OSError:  # pragma: no cover - egzotyczne systemy plików
            pass
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_json(path: Path, data: Any, mode: int = 0o644) -> None:
    """Zapisuje JSON atomowo (UTF-8, czytelnie sformatowany)."""
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    atomic_write_text(path, text, mode=mode)


def read_json(path: Path, default: Any = None) -> Any:
    """Wczytuje JSON; przy braku pliku lub błędzie zwraca ``default``."""
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def append_jsonl(path: Path, entry: dict[str, Any]) -> None:
    """Dopisuje jedną linię JSON do pliku (tworzy katalogi w razie potrzeby)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:  # pragma: no cover - logowanie nie może wywalać rdzenia
        pass


def mask_secret(value: str | None) -> str:
    """Maskuje sekret do pokazania w UI (nigdy nie zwraca pełnej wartości)."""
    if not value:
        return ""
    if len(value) <= 8:
        return "•" * len(value)
    return f"{value[:3]}…{value[-4:]}"


def fold_text(value: str) -> str:
    """Normalizuje tekst do porównań: lowercase, bez diakrytyków (także ł)."""
    value = value.replace("ł", "l").replace("Ł", "L")
    decomposed = unicodedata.normalize("NFKD", value.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def clamp(value: float, lo: float, hi: float) -> float:
    """Ogranicza wartość do przedziału [lo, hi]."""
    return max(lo, min(hi, value))


def safe_float(value: Any, default: float = 0.0) -> float:
    """Konwersja do float z bezpiecznym fallbackiem."""
    try:
        if isinstance(value, bool):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default
