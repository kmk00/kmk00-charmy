"""Edytor persony w panelu (M3-02): odczyt, walidacja, podgląd promptu, zapis do paczki.

Zapis modyfikuje wyłącznie pliki paczki companiona w ``packs_dir/<id>`` (``pack.yaml``
— nazwa/tagline, plik persony, ``examples.jsonl``), robiąc najpierw kopię zapasową
w ``data/backups/packs/<id>-<stamp>/``. Walidacja jest taka sama jak przy starcie
rdzenia (``load_pack``) + budżety promptu (``MAX_PERSONA_CHARS``, ``MAX_EXAMPLES``).
"""

from __future__ import annotations

import copy
import json
import shutil
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from .config import EMOTIONS, MOTIONS
from .packs import load_pack
from .prompts import MAX_EXAMPLES, MAX_PERSONA_CHARS, build_chat_messages, current_time_context
from .util import utc_now_iso

MAX_NAME_CHARS = 80
MAX_TAGLINE_CHARS = 300
MAX_USER_CHARS = 500
MAX_LINE_JA_CHARS = 300
MAX_LINE_GLOSS_CHARS = 400
MAX_EXAMPLE_LINES = 3
DEFAULT_TEST_TEXT = "Hej, co tam? Opowiedz mi coś krótko."

_DEFAULT_STATE = {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}


class PersonaEditorError(ValueError):
    """Błąd zapisu/edycji persony z listą problemów walidacji."""

    def __init__(self, message: str, *, code: str = "persona_invalid", problems: list[str] | None = None):
        super().__init__(message)
        self.code = code
        self.problems = list(problems or [])


def _clean_str(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _pack_files(pack_dir: Path) -> tuple[str, str]:
    """Zwraca (nazwa pliku persony, nazwa pliku przykładów) z pack.yaml."""
    raw = yaml.safe_load((pack_dir / "pack.yaml").read_text(encoding="utf-8"))
    persona = raw.get("persona") if isinstance(raw, dict) and isinstance(raw.get("persona"), dict) else {}
    persona_file = str(persona.get("file") or "persona.md")
    examples_file = str(persona.get("examples") or "examples.jsonl")
    for name in (persona_file, examples_file):
        if not name or "/" in name or "\\" in name or name.startswith("."):
            raise PersonaEditorError(f"Nieprawidłowa nazwa pliku w pack.yaml: {name!r}.")
    return persona_file, examples_file


def read_persona_draft(pack: Any) -> dict[str, Any]:
    """Odczytuje draft persony z paczki do edytora."""
    return {
        "ok": True,
        "kind": "persona",
        "companionId": pack.id,
        "name": pack.name,
        "tagline": pack.tagline,
        "personaText": pack.persona_text or "",
        "examples": copy.deepcopy(pack.examples or []),
        "limits": {
            "maxPersonaChars": MAX_PERSONA_CHARS,
            "maxExamples": MAX_EXAMPLES,
            "maxLines": MAX_EXAMPLE_LINES,
            "maxNameChars": MAX_NAME_CHARS,
            "maxTaglineChars": MAX_TAGLINE_CHARS,
            "emotions": list(EMOTIONS),
            "motions": list(MOTIONS),
        },
    }


def normalize_draft(payload: dict[str, Any], pack: Any, *, strict_persona: bool = True) -> tuple[dict[str, Any], list[str]]:
    """Waliduje i normalizuje draft (nazwa, tagline, persona, przykłady). Zwraca (draft, problemy)."""
    problems: list[str] = []
    if not isinstance(payload, dict):
        return {}, ["Niepoprawny payload."]

    name = _clean_str(payload.get("name", pack.name))
    if not name:
        problems.append("Pole 'name' nie może być puste.")
    elif len(name) > MAX_NAME_CHARS:
        problems.append(f"Pole 'name' może mieć maks. {MAX_NAME_CHARS} znaków.")

    tagline = _clean_str(payload.get("tagline", pack.tagline))
    if len(tagline) > MAX_TAGLINE_CHARS:
        problems.append(f"Pole 'tagline' może mieć maks. {MAX_TAGLINE_CHARS} znaków.")

    raw_persona = payload.get("personaText")
    if not isinstance(raw_persona, str):
        problems.append("Pole 'personaText' musi być tekstem.")
        persona_text = ""
    else:
        persona_text = raw_persona.strip()
        if not persona_text:
            problems.append("Persona nie może być pusta — opisz charakter i zasady postaci.")
        elif strict_persona and len(persona_text) > MAX_PERSONA_CHARS:
            problems.append(
                f"Persona ma {len(persona_text)} znaków; limit promptu to {MAX_PERSONA_CHARS} znaków. Skróć tekst."
            )

    raw_examples = payload.get("examples")
    examples: list[dict[str, Any]] = []
    if not isinstance(raw_examples, list):
        problems.append("Pole 'examples' musi być listą przykładów.")
    else:
        if not raw_examples:
            problems.append("Dodaj co najmniej jeden przykład rozmowy.")
        if len(raw_examples) > MAX_EXAMPLES:
            problems.append(f"Maksymalnie {MAX_EXAMPLES} przykładów (budżet promptu); jest {len(raw_examples)}.")
        for idx, raw_ex in enumerate(raw_examples, start=1):
            if idx > MAX_EXAMPLES:
                break
            where = f"Przykład {idx}"
            if not isinstance(raw_ex, dict):
                problems.append(f"{where}: musi być obiektem.")
                continue
            user = _clean_str(raw_ex.get("user"))
            if not user:
                problems.append(f"{where}: pole 'user' nie może być puste.")
            elif len(user) > MAX_USER_CHARS:
                problems.append(f"{where}: 'user' może mieć maks. {MAX_USER_CHARS} znaków.")
            raw_lines = raw_ex.get("lines")
            lines: list[dict[str, Any]] = []
            if not isinstance(raw_lines, list) or not raw_lines:
                problems.append(f"{where}: dodaj co najmniej jedną linię odpowiedzi.")
            elif len(raw_lines) > MAX_EXAMPLE_LINES:
                problems.append(f"{where}: maksymalnie {MAX_EXAMPLE_LINES} linie odpowiedzi; jest {len(raw_lines)}.")
            else:
                for lidx, raw_line in enumerate(raw_lines, start=1):
                    lwhere = f"{where}, linia {lidx}"
                    if not isinstance(raw_line, dict):
                        problems.append(f"{lwhere}: musi być obiektem.")
                        continue
                    ja = _clean_str(raw_line.get("ja"))
                    gloss = _clean_str(raw_line.get("gloss"))
                    if not ja:
                        problems.append(f"{lwhere}: pole 'ja' nie może być puste.")
                    elif len(ja) > MAX_LINE_JA_CHARS:
                        problems.append(f"{lwhere}: 'ja' może mieć maks. {MAX_LINE_JA_CHARS} znaków.")
                    if not gloss:
                        problems.append(f"{lwhere}: pole 'gloss' nie może być puste.")
                    elif len(gloss) > MAX_LINE_GLOSS_CHARS:
                        problems.append(f"{lwhere}: 'gloss' może mieć maks. {MAX_LINE_GLOSS_CHARS} znaków.")
                    emotion = _clean_str(raw_line.get("emotion")) or "neutral"
                    if emotion not in EMOTIONS:
                        problems.append(f"{lwhere}: nieznana emocja {emotion!r} (dozwolone: {', '.join(EMOTIONS)}).")
                    raw_intensity = raw_line.get("intensity", 0.5)
                    intensity = 0.5
                    if isinstance(raw_intensity, bool) or not isinstance(raw_intensity, (int, float)):
                        try:
                            intensity = float(str(raw_intensity))
                        except (TypeError, ValueError):
                            problems.append(f"{lwhere}: 'intensity' musi być liczbą 0–1.")
                    else:
                        intensity = float(raw_intensity)
                    if not (0.0 <= intensity <= 1.0):
                        problems.append(f"{lwhere}: 'intensity' musi być w zakresie 0–1.")
                        intensity = max(0.0, min(1.0, intensity))
                    raw_motion = raw_line.get("motion")
                    motion: str | None = None
                    if raw_motion not in (None, ""):
                        motion = _clean_str(raw_motion)
                        if motion not in MOTIONS:
                            problems.append(f"{lwhere}: nieznany ruch {motion!r} (dozwolone: {', '.join(MOTIONS)} lub null).")
                            motion = None
                    lines.append(
                        {
                            "ja": ja,
                            "gloss": gloss,
                            "emotion": emotion if emotion in EMOTIONS else "neutral",
                            "intensity": round(intensity, 2),
                            "motion": motion,
                        }
                    )
            examples.append({"user": user, "lines": lines})

    draft = {"name": name, "tagline": tagline, "personaText": persona_text, "examples": examples}
    return draft, problems


def pack_with_draft(pack: Any, draft: dict[str, Any]) -> Any:
    """Kopia Pack z podmienioną nazwą, tagline, personą i przykładami (do podglądu/testu)."""
    return replace(
        pack,
        name=draft.get("name") or pack.name,
        tagline=draft.get("tagline") or "",
        persona_text=draft.get("personaText") or "",
        examples=copy.deepcopy(draft.get("examples") or []),
    )


def preview_prompt(
    pack: Any,
    eff: Any,
    draft: dict[str, Any],
    *,
    test_text: str = DEFAULT_TEST_TEXT,
    state: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Buduje prompt (system + wiadomość testowa) z draftu bez zapisu i zwraca statystyki."""
    temp_pack = pack_with_draft(pack, draft)
    user_text = (test_text or DEFAULT_TEST_TEXT).strip()[:MAX_USER_CHARS]
    messages = build_chat_messages(
        temp_pack,
        eff,
        state or _DEFAULT_STATE,
        {"facts": [], "episodes": [], "loops": []},
        [],
        user_text,
        {"time": current_time_context(), "active_app": None},
    )
    system_prompt = messages[0]["content"] if messages else ""
    persona_len = len(draft.get("personaText") or "")
    examples_count = len(draft.get("examples") or [])
    return {
        "ok": True,
        "kind": "persona_preview",
        "companionId": pack.id,
        "systemPrompt": system_prompt,
        "systemChars": len(system_prompt),
        "approxTokens": int(round(len(system_prompt) / 3)),
        "personaChars": persona_len,
        "personaIncludedChars": min(persona_len, MAX_PERSONA_CHARS),
        "personaTruncated": persona_len > MAX_PERSONA_CHARS,
        "examplesCount": examples_count,
        "examplesIncluded": min(examples_count, MAX_EXAMPLES),
        "examplesTruncated": examples_count > MAX_EXAMPLES,
        "testText": user_text,
        "limits": {"maxPersonaChars": MAX_PERSONA_CHARS, "maxExamples": MAX_EXAMPLES, "maxLines": MAX_EXAMPLE_LINES},
    }


def is_strict_json_lines(raw: str) -> bool:
    """Czy surowa odpowiedź to wyłącznie poprawne linie JSON (protokół bez fallbacku)."""
    lines = [line.strip() for line in (raw or "").splitlines() if line.strip()]
    if not lines:
        return False
    for line in lines:
        if line.startswith("```") or not (line.startswith("{") and line.endswith("}")):
            return False
        try:
            obj = json.loads(line)
        except ValueError:
            return False
        if not isinstance(obj, dict) or not str(obj.get("ja") or "").strip():
            return False
    return True


def _backup_pack_dir(config: Any, pack_dir: Path, companion_id: str, now: datetime | None = None) -> Path:
    backups_root: Path = config.data_dir / "backups" / "packs"
    backups_root.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = backups_root / f"{companion_id}-{stamp}"
    counter = 2
    while target.exists():
        target = backups_root / f"{companion_id}-{stamp}-{counter}"
        counter += 1
    target.mkdir(parents=True)
    for entry in pack_dir.iterdir():
        if entry.is_file():
            shutil.copy2(entry, target / entry.name)
    return target


def save_persona(
    config: Any,
    packs: dict[str, Any],
    companion_id: str,
    payload: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Waliduje i zapisuje personę + przykłady + nazwę/tagline do paczki (z backupem i rollbackiem)."""
    pack = packs.get(companion_id)
    if pack is None:
        raise PersonaEditorError(f"Nie znaleziono postaci '{companion_id}'.", code="persona_not_found")
    draft, problems = normalize_draft(payload, pack, strict_persona=True)
    if problems:
        raise PersonaEditorError("Popraw błędy w edytorze persony: " + problems[0], problems=problems)
    pack_dir = Path(pack.pack_dir)
    persona_file, examples_file = _pack_files(pack_dir)
    pack_yaml_path = pack_dir / "pack.yaml"
    persona_path = pack_dir / persona_file
    examples_path = pack_dir / examples_file
    originals: dict[Path, bytes] = {}
    for path in (pack_yaml_path, persona_path, examples_path):
        if path.is_file():
            originals[path] = path.read_bytes()

    backup_dir = _backup_pack_dir(config, pack_dir, companion_id, now=now)

    raw = yaml.safe_load(pack_yaml_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise PersonaEditorError("pack.yaml musi być mapą.", code="persona_invalid")
    raw["name"] = draft["name"]
    raw["tagline"] = draft["tagline"]
    new_pack_yaml = yaml.safe_dump(raw, allow_unicode=True, sort_keys=False).encode("utf-8")
    new_persona = (draft["personaText"].strip() + "\n").encode("utf-8")
    new_examples = (
        "\n".join(
            json.dumps({"user": ex["user"], "lines": ex["lines"]}, ensure_ascii=False) for ex in draft["examples"]
        )
        + "\n"
    ).encode("utf-8")
    try:
        pack_yaml_path.write_bytes(new_pack_yaml)
        persona_path.write_bytes(new_persona)
        examples_path.write_bytes(new_examples)
        _validated, errors = load_pack(pack_dir)
        if errors:
            raise PersonaEditorError(
                "Paczka nie przeszła walidacji po zapisie: " + "; ".join(errors), problems=errors
            )
    except Exception:
        # rollback: przywróć oryginalne pliki paczki
        for path, data in originals.items():
            try:
                path.write_bytes(data)
            except OSError:
                pass
        for path in (persona_path, examples_path):
            if path not in originals and path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass
        raise

    return {
        "ok": True,
        "kind": "persona_save",
        "companionId": companion_id,
        "name": draft["name"],
        "tagline": draft["tagline"],
        "personaChars": len(draft["personaText"]),
        "examplesCount": len(draft["examples"]),
        "personaFile": persona_file,
        "examplesFile": examples_file,
        "backup": f"backups/packs/{backup_dir.name}",
        "savedAt": utc_now_iso(),
    }
