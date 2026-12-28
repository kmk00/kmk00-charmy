"""Import/eksport paczek companionów (M3-01).

Paczka to ZIP z manifestem (``manifest.json``) i plikami tekstowymi: ``pack.yaml``,
persona, przykłady i ``events.yaml``. Prywatne głosy (klon z klipu: ``voice.ref_audio`` /
``voice.ref_text``) nigdy nie trafiają do eksportu — są usuwane z ``pack.yaml`` i oznaczane
w manifeście; import paczki z niepustymi refami głosu lub plikami audio jest blokowany.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from .packs import load_pack
from .util import utc_now_iso

APP_VERSION = "0.1.0"
MANIFEST_NAME = "manifest.json"
MANIFEST_KIND = "charmy-pack"
MANIFEST_SCHEMA = 1
MAX_ZIP_BYTES = 2_000_000
MAX_UNCOMPRESSED_BYTES = 4_000_000
MAX_ENTRIES = 20

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_AUDIO_SUFFIXES = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac"}


class PackTransferError(ValueError):
    """Błąd eksportu/importu paczki z czytelnym komunikatem dla użytkownika."""

    def __init__(self, message: str, *, code: str = "pack_invalid", problems: list[str] | None = None, needs_overwrite: bool = False):
        super().__init__(message)
        self.code = code
        self.problems = list(problems or [])
        self.needs_overwrite = needs_overwrite


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unique_path(directory: Path, stem: str, suffix: str) -> Path:
    candidate = directory / f"{stem}{suffix}"
    counter = 2
    while candidate.exists():
        candidate = directory / f"{stem}-{counter}{suffix}"
        counter += 1
    return candidate


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _is_private_voice_raw(raw: dict[str, Any]) -> bool:
    voice = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
    ref_audio = voice.get("ref_audio")
    ref_text = voice.get("ref_text")
    return bool((isinstance(ref_audio, str) and ref_audio.strip()) or (isinstance(ref_text, str) and ref_text.strip()))


def _pack_file_names(raw: dict[str, Any]) -> list[str]:
    """Nazwy plików paczki do zabrania do ZIP (płaskie, bezpieczne)."""
    persona = raw.get("persona") if isinstance(raw.get("persona"), dict) else {}
    names: list[str] = ["pack.yaml"]
    for key in ("file", "examples"):
        value = persona.get(key)
        if not isinstance(value, str) or not value.strip():
            raise PackTransferError(f"pack.yaml: brak persona.{key}.", code="pack_invalid")
        name = value.strip()
        if not _SAFE_NAME_RE.match(name):
            raise PackTransferError(
                f"pack.yaml: persona.{key} musi być płaską nazwą pliku w katalogu paczki (bez ścieżek).",
                code="pack_invalid",
            )
        if name not in names:
            names.append(name)
    if "events.yaml" not in names:
        names.append("events.yaml")
    return names


def pack_summary(config: Any, packs: dict[str, Any]) -> list[dict[str, Any]]:
    """Krótka lista paczek do panelu (M3-01)."""
    rows: list[dict[str, Any]] = []
    for cid in sorted(packs):
        pack = packs[cid]
        private_voice = bool(pack.voice.get("refAudio") or pack.voice.get("refText")) or pack.voice.get("mode") == "clone"
        rows.append(
            {
                "id": pack.id,
                "name": pack.name,
                "tagline": pack.tagline,
                "adult": pack.adult,
                "relationship": pack.relationship,
                "avatar": {"type": pack.avatar.get("type"), "model": pack.avatar.get("model")},
                "voice": {
                    "profile": pack.voice.get("profile"),
                    "engine": pack.voice.get("engine"),
                    "mode": pack.voice.get("mode"),
                    "placeholderVoice": pack.voice.get("placeholderVoice"),
                    "privateVoice": private_voice,
                },
                "llm": {"provider": pack.llm.get("provider"), "model": pack.llm.get("model")},
                "bubbleLanguage": (pack.bubble or {}).get("language"),
                "personaChars": len(pack.persona_text or ""),
                "examplesCount": len(pack.examples or []),
                "files": [p.name for p in sorted(Path(pack.pack_dir).iterdir()) if p.is_file()] if pack.pack_dir.is_dir() else [],
            }
        )
    return rows


# --------------------------------------------------------------------------- export
def export_pack(config: Any, packs: dict[str, Any], companion_id: str, *, now: datetime | None = None) -> dict[str, Any]:
    """Eksportuje paczkę companiona do ZIP w ``data/exports/packs`` (bez prywatnych głosów)."""
    pack = packs.get(companion_id)
    if pack is None:
        raise PackTransferError(f"Nie znaleziono paczki '{companion_id}'.", code="pack_not_found")
    pack_dir = Path(pack.pack_dir)
    pack_yaml_path = pack_dir / "pack.yaml"
    try:
        raw = yaml.safe_load(pack_yaml_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PackTransferError(f"Nie można odczytać pack.yaml: {exc.__class__.__name__}.", code="pack_invalid") from exc
    if not isinstance(raw, dict):
        raise PackTransferError("pack.yaml musi być mapą.", code="pack_invalid")

    names = _pack_file_names(raw)
    contents: dict[str, bytes] = {}
    for name in names:
        if name.endswith(".tmp"):
            raise PackTransferError(f"Niedozwolona nazwa pliku paczki: {name}.", code="pack_invalid")
        path = pack_dir / name
        if not path.is_file():
            raise PackTransferError(f"Brak pliku '{name}' w paczce '{companion_id}'.", code="pack_invalid")
        contents[name] = path.read_bytes()

    private_voice = _is_private_voice_raw(raw)
    warnings: list[str] = []
    if private_voice:
        voice = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
        stripped_fields: list[str] = []
        if voice.get("ref_audio"):
            stripped_fields.append("voice.ref_audio")
        if voice.get("ref_text"):
            stripped_fields.append("voice.ref_text")
        voice["ref_audio"] = None
        voice["ref_text"] = None
        raw["voice"] = voice
        contents["pack.yaml"] = yaml.safe_dump(raw, allow_unicode=True, sort_keys=False).encode("utf-8")
        warnings.append(
            "Prywatny głos (klon z klipu) nie jest eksportowany: usunięto voice.ref_audio/voice.ref_text z pack.yaml. "
            "Zaimportowana paczka użyje głosu placeholder."
        )
    else:
        stripped_fields = []

    exported_at = utc_now_iso()
    files_meta = [
        {"name": name, "sizeBytes": len(contents[name]), "sha256": _sha256(contents[name])}
        for name in sorted(contents)
    ]
    manifest = {
        "kind": MANIFEST_KIND,
        "schema": MANIFEST_SCHEMA,
        "appVersion": APP_VERSION,
        "exportedAt": exported_at,
        "pack": {"id": pack.id, "name": pack.name, "tagline": pack.tagline},
        "files": files_meta,
        "privateVoice": {"stripped": private_voice, "fields": stripped_fields},
        "note": "Paczka Charmy: tekstowe pliki companiona (pack.yaml, persona, examples, events). Klipy głosu i dane z data/ nie są dołączane.",
    }
    dest_dir: Path = config.data_dir / "exports" / "packs"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    zip_path = _unique_path(dest_dir, f"{pack.id}-{stamp}", ".zip")
    tmp_path = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2))
        for name in sorted(contents):
            zf.writestr(name, contents[name])
    os.replace(tmp_path, zip_path)
    return {
        "ok": True,
        "kind": "pack_export",
        "companionId": pack.id,
        "name": zip_path.name,
        "file": f"exports/packs/{zip_path.name}",
        "sizeBytes": zip_path.stat().st_size,
        "files": files_meta,
        "privateVoiceStripped": private_voice,
        "privateVoiceFields": stripped_fields,
        "warnings": warnings,
        "exportedAt": exported_at,
    }


# --------------------------------------------------------------------------- inspect / import
def _decode_zip(data: bytes) -> zipfile.ZipFile:
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise PackTransferError("Pusty plik paczki.", code="pack_empty")
    if len(data) > MAX_ZIP_BYTES:
        raise PackTransferError(
            f"Plik paczki jest za duży ({len(data)} B; limit {MAX_ZIP_BYTES} B).", code="pack_too_large"
        )
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise PackTransferError("To nie jest poprawny plik ZIP z paczką companiona.", code="pack_not_zip") from exc
    return zf


def _read_zip(data: bytes) -> tuple[dict[str, Any], dict[str, Any], dict[str, bytes]]:
    """Czyta i wstępnie waliduje ZIP paczki. Zwraca (manifest, raw pack.yaml, pliki)."""
    with _decode_zip(data) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRIES or len(infos) == 0:
            raise PackTransferError("Paczka ma nieprawidłową liczbę plików.", code="pack_invalid")
        total_uncompressed = 0
        names: list[str] = []
        for info in infos:
            name = info.filename
            if info.is_dir() or name.endswith("/"):
                raise PackTransferError("Paczka nie może zawierać katalogów — dozwolone są tylko pliki w katalogu głównym ZIP.", code="pack_invalid")
            if name != Path(name).name or "/" in name or "\\" in name or name in {".", ".."}:
                raise PackTransferError(f"Niedozwolona ścieżka w paczce: {name!r}.", code="pack_invalid")
            if not _SAFE_NAME_RE.match(name):
                raise PackTransferError(f"Niedozwolona nazwa pliku w paczce: {name!r}.", code="pack_invalid")
            if Path(name).suffix.lower() in _AUDIO_SUFFIXES:
                raise PackTransferError(
                    f"Paczka zawiera plik audio ({name}) — klipy głosu są prywatne i nie mogą być importowane.", code="private_voice"
                )
            total_uncompressed += int(info.file_size)
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise PackTransferError("Paczka po rozpakowaniu jest za duża.", code="pack_too_large")
            names.append(name)
        if len(set(names)) != len(names):
            raise PackTransferError("Paczka zawiera zduplikowane nazwy plików.", code="pack_invalid")
        if MANIFEST_NAME not in names:
            raise PackTransferError("Paczka nie zawiera manifest.json — to nie jest paczka eksportowana z Charmy.", code="pack_invalid")
        try:
            manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise PackTransferError("manifest.json jest uszkodzony (niepoprawny JSON).", code="pack_invalid") from exc
        if not isinstance(manifest, dict) or manifest.get("kind") != MANIFEST_KIND:
            raise PackTransferError("manifest.json nie jest manifestem paczki Charmy (kind != charmy-pack).", code="pack_invalid")
        if manifest.get("schema") != MANIFEST_SCHEMA:
            raise PackTransferError(f"Nieobsługiwana wersja manifestu paczki: {manifest.get('schema')!r}.", code="pack_invalid")
        files_meta = manifest.get("files")
        if not isinstance(files_meta, list) or not files_meta:
            raise PackTransferError("manifest.json nie zawiera listy plików.", code="pack_invalid")
        declared: dict[str, dict[str, Any]] = {}
        for item in files_meta:
            if not isinstance(item, dict):
                raise PackTransferError("manifest.json: niepoprawny wpis listy plików.", code="pack_invalid")
            name = item.get("name")
            if not isinstance(name, str) or not _SAFE_NAME_RE.match(name) or name == MANIFEST_NAME:
                raise PackTransferError(f"manifest.json: niedozwolona nazwa pliku {name!r}.", code="pack_invalid")
            if name in declared:
                raise PackTransferError(f"manifest.json: zduplikowany plik {name}.", code="pack_invalid")
            declared[name] = item
        extra = sorted(set(names) - set(declared) - {MANIFEST_NAME})
        if extra:
            raise PackTransferError(f"Paczka zawiera pliki spoza manifestu: {', '.join(extra)}.", code="pack_invalid")
        missing = sorted(set(declared) - set(names))
        if missing:
            raise PackTransferError(f"Brakuje plików z manifestu: {', '.join(missing)}.", code="pack_invalid")
        contents: dict[str, bytes] = {}
        for name, item in declared.items():
            raw_bytes = zf.read(name)
            if "sizeBytes" in item and int(item.get("sizeBytes") or 0) != len(raw_bytes):
                raise PackTransferError(f"Rozmiar pliku {name} nie zgadza się z manifestem.", code="pack_invalid")
            expected_hash = item.get("sha256")
            if isinstance(expected_hash, str) and expected_hash and expected_hash != _sha256(raw_bytes):
                raise PackTransferError(f"Suma kontrolna pliku {name} nie zgadza się z manifestem (uszkodzona paczka).", code="pack_invalid")
            contents[name] = raw_bytes
    if "pack.yaml" not in contents:
        raise PackTransferError("Paczka nie zawiera pack.yaml.", code="pack_invalid")
    try:
        raw_pack = yaml.safe_load(contents["pack.yaml"].decode("utf-8"))
    except (ValueError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise PackTransferError("pack.yaml jest uszkodzony (niepoprawny YAML).", code="pack_invalid") from exc
    if not isinstance(raw_pack, dict):
        raise PackTransferError("pack.yaml musi być mapą.", code="pack_invalid")
    return manifest, raw_pack, contents


def _validate_and_preview(
    config: Any,
    data: bytes,
    *,
    filename: str | None = None,
    existing_ids: set[str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, bytes], str]:
    """Waliduje paczkę (manifest + pliki + load_pack + prywatność). Zwraca (preview, raw, contents, pack_id)."""
    manifest, raw_pack, contents = _read_zip(data)
    pack_id = raw_pack.get("id")
    if not isinstance(pack_id, str) or not _ID_RE.match(pack_id):
        raise PackTransferError("pack.yaml: pole 'id' musi być małymi literami/cyframi/myślnikiem.", code="pack_invalid")
    if _is_private_voice_raw(raw_pack):
        raise PackTransferError(
            "Paczka zawiera prywatny głos (voice.ref_audio / voice.ref_text) — import zablokowany. "
            "Klipy głosu są prywatne; użyj paczki z głosem placeholder.",
            code="private_voice",
        )
    names = _pack_file_names(raw_pack)
    missing = [n for n in names if n not in contents]
    if missing:
        raise PackTransferError(f"Brakuje plików wymaganych przez pack.yaml: {', '.join(missing)}.", code="pack_invalid")
    unexpected = sorted(set(contents) - set(names))
    if unexpected:
        raise PackTransferError(f"Paczka zawiera nieoczekiwane pliki: {', '.join(unexpected)}.", code="pack_invalid")

    with tempfile.TemporaryDirectory(prefix="charmy-pack-") as tmp:
        pack_dir = Path(tmp) / pack_id
        pack_dir.mkdir(parents=True)
        for name in names:
            (pack_dir / name).write_bytes(contents[name])
        pack, errors = load_pack(pack_dir)
    if pack is None:
        raise PackTransferError("Paczka nie przeszła walidacji: " + "; ".join(errors), code="pack_invalid", problems=errors)

    existing = bool(existing_ids and pack_id in existing_ids)
    warnings: list[str] = []
    private_meta = manifest.get("privateVoice") if isinstance(manifest.get("privateVoice"), dict) else {}
    if private_meta.get("stripped"):
        warnings.append("Eksport usunął prywatne refy głosu — paczka używa placeholdera głosu.")
    if existing:
        warnings.append(
            f"Paczka o id '{pack_id}' już istnieje — import zastąpi pliki paczki (ustawienia postaci i pamięć zostaną zachowane)."
        )
    if pack.relationship.get("mode") == "romance":
        warnings.append("Paczka deklaruje relację romance (dozwolone tylko dla dorosłych oryginalnych postaci).")
    known_avatars = {("live2d", "haru"), ("vrm", "vrm-sample")}
    if (str(pack.avatar.get("type")), str(pack.avatar.get("model"))) not in known_avatars:
        warnings.append(
            f"Awatar {pack.avatar.get('type')}/{pack.avatar.get('model')} nie jest znanym lokalnym modelem "
            "(dostępne: live2d/haru, vrm/vrm-sample) — overlay może nie wyświetlić tego awatara."
        )
    preview = {
        "ok": True,
        "kind": "pack_inspect",
        "source": filename or "",
        "id": pack.id,
        "name": pack.name,
        "tagline": pack.tagline,
        "adult": pack.adult,
        "relationship": pack.relationship,
        "avatar": {"type": pack.avatar.get("type"), "model": pack.avatar.get("model"), "scale": pack.avatar.get("scale", 1.0)},
        "voice": {
            "profile": pack.voice.get("profile"),
            "engine": pack.voice.get("engine"),
            "mode": pack.voice.get("mode"),
            "placeholderVoice": pack.voice.get("placeholderVoice"),
            "privateVoice": False,
        },
        "llm": {"provider": pack.llm.get("provider"), "model": pack.llm.get("model")},
        "bubble": {"language": (pack.bubble or {}).get("language")},
        "autonomy": {"level": pack.autonomy.get("level"), "triggers": list(pack.autonomy.get("triggers") or [])},
        "hasGreeting": pack.greeting is not None,
        "personaChars": len(pack.persona_text or ""),
        "examplesCount": len(pack.examples or []),
        "reactionsCount": len((pack.events or {}).get("reactions") or {}),
        "files": [{"name": item["name"], "sizeBytes": item.get("sizeBytes")} for item in manifest.get("files", [])],
        "privateVoiceStripped": bool(private_meta.get("stripped")),
        "existing": existing,
        "warnings": warnings,
        "needsOverwrite": existing,
    }
    return preview, raw_pack, contents, pack_id


def inspect_pack_zip(
    config: Any,
    data: bytes,
    *,
    filename: str | None = None,
    existing_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Podgląd paczki przed importem (bez zapisu na dysk)."""
    preview, _raw, _contents, _pid = _validate_and_preview(
        config, data, filename=filename, existing_ids=existing_ids
    )
    return preview


def install_pack_zip(
    config: Any,
    data: bytes,
    *,
    filename: str | None = None,
    overwrite: bool = False,
    existing_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Waliduje i instaluje paczkę w ``packs_dir/<id>`` (atomowo; wymaga ``overwrite`` gdy istnieje)."""
    preview, _raw, contents, pack_id = _validate_and_preview(
        config, data, filename=filename, existing_ids=existing_ids
    )
    if preview["existing"] and not overwrite:
        raise PackTransferError(
            f"Paczka o id '{pack_id}' już istnieje. Potwierdź nadpisanie, aby zastąpić pliki paczki.",
            code="pack_exists",
            needs_overwrite=True,
        )
    packs_dir: Path = Path(config.packs_dir)
    packs_dir.mkdir(parents=True, exist_ok=True)
    target = packs_dir / pack_id
    staging_root = Path(tempfile.mkdtemp(prefix=f".import-{pack_id}-", dir=str(packs_dir)))
    staged = staging_root / pack_id
    backup: Path | None = None
    try:
        staged.mkdir(parents=True)
        for name, raw_bytes in contents.items():
            (staged / name).write_bytes(raw_bytes)
        pack, errors = load_pack(staged)
        if pack is None:
            raise PackTransferError("Paczka nie przeszła walidacji: " + "; ".join(errors), code="pack_invalid", problems=errors)
        if target.exists():
            backup = packs_dir / f".backup-{pack_id}-{os.getpid()}"
            if backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            os.replace(target, backup)
        os.replace(staged, target)
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
            backup = None
    except Exception:
        # rollback: usuń nieudany staging, przywróć backup jeśli istnieje
        if backup is not None and backup.exists() and not target.exists():
            os.replace(backup, target)
            backup = None
        raise
    finally:
        shutil.rmtree(staging_root, ignore_errors=True)
        if backup is not None and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
    return {
        "ok": True,
        "kind": "pack_import",
        "id": pack_id,
        "name": preview["name"],
        "overwritten": bool(preview["existing"]),
        "files": [item["name"] for item in preview["files"]],
        "privateVoiceStripped": preview["privateVoiceStripped"],
        "warnings": preview["warnings"],
    }
