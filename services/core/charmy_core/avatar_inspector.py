"""Inspektor mapowań awatarów (M3-03): katalog mapowań Live2D/VRM + pliki modeli.

Źródłem prawdy jest ``apps/desktop/src/shared/avatar-mappings.json`` — ten sam plik
importuje renderer (``live2d.ts``/``vrm.ts``) i panel (inspektor). Core dokłada listę
plików modelu, rozmiary i waliduje kompletność mapowań (11 emocji, 8 ruchów).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import EMOTIONS

MAPPINGS_RELPATH = Path("apps/desktop/src/shared/avatar-mappings.json")
REQUIRED_MOTIONS: tuple[str, ...] = ("greet", "nod", "shake", "laugh", "tease", "turn_away", "pout", "think")
ALLOWED_KINDS = ("live2d", "vrm")


class AvatarCatalogError(ValueError):
    """Błąd wczytania katalogu mapowań awatarów."""


def load_avatar_catalog(repo_root: Path) -> dict[str, Any]:
    """Wczytuje katalog mapowań i dokłada informacje o plikach modeli z repo."""
    repo = Path(repo_root)
    path = repo / MAPPINGS_RELPATH
    if not path.is_file():
        raise AvatarCatalogError(f"Brak pliku mapowań awatarów: {MAPPINGS_RELPATH}.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AvatarCatalogError(f"Nie można odczytać mapowań awatarów: {exc.__class__.__name__}.") from exc
    if not isinstance(raw, dict) or raw.get("schema") != 1 or not isinstance(raw.get("models"), dict) or not raw["models"]:
        raise AvatarCatalogError("Niepoprawny katalog mapowań awatarów (wymagany schema: 1 i niepuste models).")
    models: list[dict[str, Any]] = []
    errors: list[str] = []
    for key in sorted(raw["models"]):
        item = raw["models"][key]
        if not isinstance(item, dict):
            errors.append(f"{key}: wpis nie jest obiektem")
            continue
        kind = item.get("kind")
        model = item.get("model")
        if kind not in ALLOWED_KINDS or not isinstance(model, str) or not model.strip():
            errors.append(f"{key}: niepoprawne kind/model")
            continue
        if key != f"{kind}/{model}":
            errors.append(f"{key}: klucz musi być 'kind/model' ({kind}/{model})")
        asset_rel = item.get("asset")
        asset_path = (repo / str(asset_rel)) if isinstance(asset_rel, str) and asset_rel else None
        available = bool(asset_path and asset_path.is_file())
        if not available:
            errors.append(f"{key}: brak pliku modelu {asset_rel!r}")
        files: list[dict[str, Any]] = []
        if asset_path and asset_path.parent.is_dir():
            for file_path in sorted(asset_path.parent.rglob("*")):
                if file_path.is_file():
                    files.append(
                        {
                            "name": str(file_path.relative_to(asset_path.parent)),
                            "path": str(file_path.relative_to(repo)),
                            "sizeBytes": file_path.stat().st_size,
                        }
                    )
        emotions = item.get("emotions") if isinstance(item.get("emotions"), dict) else {}
        motions = item.get("motions") if isinstance(item.get("motions"), dict) else {}
        missing_emotions = [emotion for emotion in EMOTIONS if emotion not in emotions]
        missing_motions = [motion for motion in REQUIRED_MOTIONS if motion not in motions]
        if missing_emotions:
            errors.append(f"{key}: brak mapowań emocji: {', '.join(missing_emotions)}")
        if missing_motions:
            errors.append(f"{key}: brak mapowań ruchów: {', '.join(missing_motions)}")
        lip = item.get("lipSync") if isinstance(item.get("lipSync"), dict) else {}
        if kind == "live2d" and not isinstance(lip.get("vowelForm"), dict):
            errors.append(f"{key}: lipSync.vowelForm musi być mapą (a/i/u/e/o)")
        if kind == "vrm" and (not isinstance(lip.get("vowelToPreset"), dict) or not isinstance(lip.get("visemes"), list)):
            errors.append(f"{key}: lipSync wymaga vowelToPreset i visemes")
        zones = item.get("hitZones") if isinstance(item.get("hitZones"), dict) else {}
        missing_zones = [zone for zone in ("head", "cheek", "body") if zone not in zones]
        if missing_zones:
            errors.append(f"{key}: brak stref dotyku: {', '.join(missing_zones)}")
        models.append(
            {
                **item,
                "key": key,
                "available": available,
                "files": files,
                "filesBytes": sum(int(entry["sizeBytes"]) for entry in files),
                "emotionsCount": len(emotions),
                "motionsCount": len(motions),
            }
        )
    if not models:
        raise AvatarCatalogError("Katalog mapowań awatarów jest pusty.")
    return {
        "ok": True,
        "kind": "avatar.models",
        "source": str(MAPPINGS_RELPATH),
        "models": models,
        "errors": errors,
    }
