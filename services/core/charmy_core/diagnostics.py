"""Diagnostyka (M3-07) i backupy pamięci (M3-08).

Wszystko działa lokalnie na katalogu danych: rozmiary, zdrowie silników, GPU (opcjonalnie
``nvidia-smi``), eksport logów do ZIP z redakcją sekretów oraz backup/import pamięci
wszystkich companionów do ``data/backups/memory-*.json``.
"""

from __future__ import annotations

import contextlib
import json
import os
import platform
import re
import shutil
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from .util import utc_now_iso

APP_VERSION = "0.1.0"

#: Maksymalny rozmiar jednego pliku logu w eksporcie (starsze bajty są ucinane).
MAX_LOG_FILE_BYTES = 2_000_000
#: Maksymalny rozmiar importowanego backupu pamięci.
MAX_BACKUP_BYTES = 20_000_000
#: Maksymalna liczba backupów pokazywanych na liście.
MAX_BACKUPS_LISTED = 20

_TEXT_LOG_SUFFIXES = {".log", ".jsonl", ".txt", ".json", ""}

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\boc_[A-Za-z0-9_\-]{6,}\b"), "oc_[REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{6,}\b"), "sk-[REDACTED]"),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]{6,}"), r"\1[REDACTED]"),
    (re.compile(r'("opencodeApiKey"\s*:\s*")[^"]+(")'), r"\1[REDACTED]\2"),
]

_COMPANION_ID_RE = re.compile(r"[A-Za-z0-9_-]+")


# --------------------------------------------------------------------------- helpers
def dir_size(path: Path) -> int:
    """Suma rozmiarów plików w katalogu (0, gdy katalog nie istnieje)."""
    if not path.exists():
        return 0
    if path.is_file():
        with contextlib.suppress(OSError):
            return path.stat().st_size
        return 0
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            with contextlib.suppress(OSError):
                total += (Path(root) / name).stat().st_size
    return total


def _iso_from_mtime(path: Path) -> str | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
    except OSError:
        return None


def load_known_secrets(config: Any) -> list[str]:
    """Wartości z ``secrets.json`` (i env), które trzeba zredagować w logach."""
    found: list[str] = []
    with contextlib.suppress(Exception):
        raw = json.loads(config.secrets_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for value in raw.values():
                if isinstance(value, str) and len(value.strip()) >= 8:
                    found.append(value.strip())
    env_key = os.environ.get("OPENCODE_API_KEY")
    if env_key and len(env_key.strip()) >= 8:
        found.append(env_key.strip())
    return list(dict.fromkeys(found))


def sanitize_text(text: str, extra_secrets: Iterable[str] = ()) -> tuple[str, int]:
    """Redaguje znane sekrety i wzorce kluczy; zwraca ``(tekst, liczba_redakcji)``."""
    if not text:
        return text, 0
    redactions = 0
    result = text
    for secret in extra_secrets:
        if secret and len(secret) >= 8 and secret in result:
            redactions += result.count(secret)
            result = result.replace(secret, "[REDACTED]")
    for pattern, replacement in _SECRET_PATTERNS:
        result, count = pattern.subn(replacement, result)
        redactions += count
    return result, redactions


def probe_gpu(runner: Callable[..., Any] | None = None) -> dict[str, Any]:
    """Opcjonalna informacja o GPU przez ``nvidia-smi`` (graceful, gdy brak)."""
    if os.environ.get("CHARMY_GPU_PROBE", "1").strip().lower() in {"0", "false", "no", "off"}:
        return {"available": False}
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"available": False}
    run = runner or subprocess.run
    try:
        out = run(
            [exe, "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2.0,
        )
    except Exception:
        return {"available": False}
    if getattr(out, "returncode", 1) != 0:
        return {"available": False}
    lines = [line for line in str(getattr(out, "stdout", "") or "").splitlines() if line.strip()]
    if not lines:
        return {"available": False}
    parts = [part.strip() for part in lines[0].split(",")]
    if len(parts) < 3:
        return {"available": False}
    try:
        used_mb = int(float(parts[1]))
        total_mb = int(float(parts[2]))
    except ValueError:
        return {"available": False}
    return {"available": True, "name": parts[0], "usedMb": used_mb, "totalMb": total_mb}


# --------------------------------------------------------------------------- diagnostics (M3-07)
def collect_diagnostics(
    config: Any,
    *,
    health: dict[str, Any],
    companions: list[dict[str, str]],
    memory_manager: Any,
    started_at: float | None = None,
    gpu: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Zbiera komplet diagnostyki: silniki, system, dysk, postacie, logi, backupy."""
    data_dir: Path = config.data_dir
    logs_dir: Path = config.logs_dir
    storage = {
        "dataBytes": dir_size(data_dir),
        "ttsCacheBytes": dir_size(data_dir / "tts-cache"),
        "logsBytes": dir_size(logs_dir),
        "voicesBytes": dir_size(data_dir / "voices"),
        "backupsBytes": dir_size(data_dir / "backups"),
        "exportsBytes": dir_size(data_dir / "exports"),
    }
    companion_rows: list[dict[str, Any]] = []
    for item in companions:
        cid = str(item.get("id") or "")
        if not cid:
            continue
        row: dict[str, Any] = {"id": cid, "name": item.get("name") or cid, "facts": 0, "activeFacts": 0, "episodes": 0, "openLoops": 0, "dbBytes": 0}
        try:
            snap = memory_manager.store(cid).get_snapshot()
            facts = snap.get("facts") or []
            episodes = snap.get("episodes") or []
            loops = snap.get("loops") or []
            row["facts"] = len(facts)
            row["activeFacts"] = sum(1 for fact in facts if not fact.get("valid_to"))
            row["episodes"] = len(episodes)
            row["openLoops"] = sum(1 for loop in loops if loop.get("status") == "open")
        except Exception as exc:  # pragma: no cover - defensywnie (uszkodzona DB)
            row["error"] = f"{type(exc).__name__}"
        with contextlib.suppress(OSError):
            row["dbBytes"] = config.companion_memory_path(cid).stat().st_size
        companion_rows.append(row)

    logs: list[dict[str, Any]] = []
    if logs_dir.is_dir():
        for path in sorted(logs_dir.iterdir()):
            if not path.is_file():
                continue
            logs.append({"name": path.name, "sizeBytes": path.stat().st_size, "modified": _iso_from_mtime(path)})

    now = time.time()
    return {
        "ok": True,
        "at": utc_now_iso(),
        "app": {
            "version": APP_VERSION,
            "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.release()}",
            "uptimeSeconds": int(max(0.0, now - started_at)) if started_at else None,
        },
        "health": health,
        "storage": storage,
        "gpu": gpu if gpu is not None else probe_gpu(),
        "companions": companion_rows,
        "logs": logs,
        "backups": list_memory_backups(config),
    }


def _unique_path(directory: Path, stem: str, suffix: str) -> Path:
    candidate = directory / f"{stem}{suffix}"
    counter = 2
    while candidate.exists():
        candidate = directory / f"{stem}-{counter}{suffix}"
        counter += 1
    return candidate


def _local_stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def export_logs(config: Any, *, extra_secrets: Iterable[str] | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Pakuje logi z ``data/logs`` do ZIP w ``data/exports`` z redakcją sekretów."""
    logs_dir: Path = config.logs_dir
    if not logs_dir.is_dir():
        raise ValueError("Brak katalogu z logami (data/logs).")
    dest_dir: Path = config.data_dir / "exports"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    zip_path = _unique_path(dest_dir, f"logs-{stamp}", ".zip")
    secrets_list = list(extra_secrets) if extra_secrets is not None else load_known_secrets(config)

    entries: list[dict[str, Any]] = []
    skipped: list[str] = []
    total_redactions = 0
    any_truncated = False
    created = utc_now_iso()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(logs_dir.iterdir()):
            if not path.is_file():
                continue
            if path.suffix.lower() not in _TEXT_LOG_SUFFIXES:
                skipped.append(path.name)
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                skipped.append(path.name)
                continue
            original_bytes = len(raw)
            truncated = original_bytes > MAX_LOG_FILE_BYTES
            if truncated:
                any_truncated = True
                raw = raw[-MAX_LOG_FILE_BYTES:]
            text = raw.decode("utf-8", "replace")
            if truncated:
                text = f"[... pominięto starsze bajty: {original_bytes - MAX_LOG_FILE_BYTES} B ...]\n" + text
            clean, redactions = sanitize_text(text, secrets_list)
            total_redactions += redactions
            zf.writestr(f"logs/{path.name}", clean.encode("utf-8"))
            entries.append(
                {
                    "name": path.name,
                    "originalBytes": original_bytes,
                    "includedBytes": len(clean.encode("utf-8")),
                    "redactions": redactions,
                    "truncated": truncated,
                }
            )
        manifest = {
            "kind": "charmy-logs-export",
            "schema": 1,
            "appVersion": APP_VERSION,
            "createdAt": created,
            "files": entries,
            "skipped": skipped,
            "redactions": total_redactions,
            "note": "Logi zredagowane (klucze API zamienione na [REDACTED]). Plik nie zawiera data/secrets.json.",
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    size_bytes = zip_path.stat().st_size
    return {
        "ok": True,
        "kind": "logs",
        "file": f"exports/{zip_path.name}",
        "name": zip_path.name,
        "sizeBytes": size_bytes,
        "files": entries,
        "skipped": skipped,
        "redactions": total_redactions,
        "truncated": any_truncated,
        "createdAt": created,
    }


# --------------------------------------------------------------------------- memory backup (M3-08)
def _backup_counts(data: dict[str, Any]) -> dict[str, int]:
    return {
        "facts": len(data.get("facts") or []),
        "episodes": len(data.get("episodes") or []),
        "loops": len(data.get("loops") or []),
        "turns": len(data.get("turns") or []),
    }


def export_memory_backup(
    config: Any,
    memory_manager: Any,
    companion_ids: Iterable[str],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Zapisuje backup pamięci wszystkich wskazanych companionów do ``data/backups``."""
    ids = [str(cid) for cid in companion_ids if isinstance(cid, str) and _COMPANION_ID_RE.fullmatch(cid)]
    if not ids:
        raise ValueError("Brak postaci do backupu.")
    dest_dir: Path = config.data_dir / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = _unique_path(dest_dir, f"memory-{stamp}", ".json")
    companions: dict[str, Any] = {}
    counts: dict[str, dict[str, int]] = {}
    for cid in ids:
        data = memory_manager.store(cid).export_data()
        companions[cid] = data
        counts[cid] = _backup_counts(data)
    exported_at = utc_now_iso()
    payload = {
        "schema": 1,
        "kind": "charmy-memory-backup",
        "appVersion": APP_VERSION,
        "exportedAt": exported_at,
        "companions": companions,
    }
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, target)
    return {
        "ok": True,
        "kind": "backup",
        "file": f"backups/{target.name}",
        "name": target.name,
        "sizeBytes": target.stat().st_size,
        "exportedAt": exported_at,
        "companions": counts,
    }


def list_memory_backups(config: Any) -> list[dict[str, Any]]:
    """Lista backupów pamięci z ``data/backups`` (najnowsze pierwsze)."""
    dest_dir: Path = config.data_dir / "backups"
    if not dest_dir.is_dir():
        return []
    files = [p for p in dest_dir.iterdir() if p.is_file() and p.name.startswith("memory-") and p.suffix == ".json"]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    result: list[dict[str, Any]] = []
    for path in files[:MAX_BACKUPS_LISTED]:
        entry: dict[str, Any] = {
            "file": f"backups/{path.name}",
            "name": path.name,
            "sizeBytes": path.stat().st_size,
            "created": _iso_from_mtime(path),
            "valid": False,
            "companions": {},
        }
        try:
            if path.stat().st_size > MAX_BACKUP_BYTES:
                raise ValueError("plik za duży")
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("kind") != "charmy-memory-backup" or data.get("schema") != 1:
                raise ValueError("to nie jest backup pamięci Charmy")
            companions = data.get("companions")
            if not isinstance(companions, dict):
                raise ValueError("brak sekcji companions")
            entry["valid"] = True
            entry["exportedAt"] = data.get("exportedAt")
            entry["companions"] = {
                cid: _backup_counts(cdata) for cid, cdata in companions.items() if isinstance(cdata, dict)
            }
        except Exception as exc:
            entry["error"] = str(exc) or type(exc).__name__
        result.append(entry)
    return result


def import_memory_backup(
    config: Any,
    memory_manager: Any,
    file: str,
    *,
    valid_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Importuje backup pamięci z ``data/backups`` (zastępuje pamięć postaci z backupu)."""
    if not isinstance(file, str) or not file.strip():
        raise ValueError("Podaj nazwę pliku backupu.")
    name = file.strip()
    if "/" in name or "\\" in name or name in {".", ".."} or not name.endswith(".json"):
        raise ValueError("Niepoprawna nazwa pliku backupu.")
    dest_dir: Path = config.data_dir / "backups"
    path = dest_dir / name
    if not path.is_file():
        raise ValueError(f"Nie znaleziono backupu: {name}")
    if path.stat().st_size > MAX_BACKUP_BYTES:
        raise ValueError("Plik backupu jest zbyt duży.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Nie można odczytać backupu: {exc.__class__.__name__}") from exc
    if not isinstance(data, dict) or data.get("kind") != "charmy-memory-backup":
        raise ValueError("To nie jest backup pamięci Charmy.")
    if data.get("schema") != 1:
        raise ValueError(f"Nieobsługiwana wersja backupu: {data.get('schema')!r}.")
    companions = data.get("companions")
    if not isinstance(companions, dict) or not companions:
        raise ValueError("Backup nie zawiera pamięci żadnej postaci.")
    allowed = set(valid_ids) if valid_ids is not None else None
    imported: dict[str, dict[str, int]] = {}
    skipped: list[str] = []
    for cid, cdata in companions.items():
        if not isinstance(cid, str) or not _COMPANION_ID_RE.fullmatch(cid) or (allowed is not None and cid not in allowed):
            skipped.append(str(cid))
            continue
        if not isinstance(cdata, dict):
            skipped.append(cid)
            continue
        imported[cid] = memory_manager.store(cid).import_data(cdata, replace=True)
    if not imported:
        raise ValueError("Backup nie pasuje do żadnej znanej postaci.")
    return {
        "ok": True,
        "kind": "import",
        "file": f"backups/{name}",
        "name": name,
        "imported": imported,
        "skipped": skipped,
    }
