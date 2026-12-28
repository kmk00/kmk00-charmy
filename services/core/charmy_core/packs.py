"""Ładowanie i walidacja paczek companionów (``packs/companions/<id>/``)."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .config import AUTONOMY_TRIGGERS, BUBBLE_LANGUAGES, EMOTIONS, LLM_PROVIDERS
from .util import clamp, safe_float

logger = logging.getLogger("charmy.packs")

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_REACTION_KEYS: tuple[str, ...] = ("poke_head", "poke_cheek", "poke_body", "pat", "drag_start", "drag_end")
_RELATIONSHIP_MODES = ("friend", "mentor", "romance")
_CANONS = ("arima-kana", "original")
_AVATAR_TYPES = ("live2d", "vrm")
_LEVELS = ("off", "gentle", "active")


class PackError(Exception):
    """Pojedynczy błąd walidacji paczki (z nazwą pola)."""

    def __init__(self, pack_dir: Path, message: str):
        super().__init__(message)
        self.pack_dir = pack_dir
        self.message = message

    def __str__(self) -> str:  # pragma: no cover - proste formatowanie
        return f"{self.pack_dir.name}: {self.message}"


@dataclass
class Pack:
    """Zweryfikowana paczka companiona."""

    id: str
    name: str
    tagline: str
    adult: bool
    relationship: dict[str, Any]
    persona_text: str
    examples: list[dict[str, Any]]
    avatar: dict[str, Any]
    voice: dict[str, Any]
    llm: dict[str, Any]
    bubble: dict[str, Any]
    autonomy: dict[str, Any]
    greeting: dict[str, Any] | None
    events: dict[str, Any]
    pack_dir: Path
    boundaries: list[str] = field(default_factory=list)

    def reaction(self, key: str) -> dict[str, Any] | None:
        reactions = self.events.get("reactions", {}) if isinstance(self.events, dict) else {}
        value = reactions.get(key)
        return value if isinstance(value, dict) else None


def _err(errors: list[str], message: str) -> None:
    errors.append(message)


def _require_str(obj: dict, key: str, errors: list[str], *, allow_empty: bool = False) -> str | None:
    value = obj.get(key)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        _err(errors, f"pole '{key}' musi być niepustym tekstem")
        return None
    return value.strip()


def _validate_variant(raw: Any, where: str, errors: list[str]) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        _err(errors, f"{where}: wariant musi być obiektem")
        return None
    ja = raw.get("ja")
    gloss = raw.get("gloss")
    if not isinstance(ja, str) or not ja.strip():
        _err(errors, f"{where}.ja musi być niepustym tekstem")
        return None
    if not isinstance(gloss, str):
        _err(errors, f"{where}.gloss musi być tekstem")
        return None
    emotion = raw.get("emotion", "neutral")
    if not isinstance(emotion, str) or emotion not in EMOTIONS:
        _err(errors, f"{where}.emotion musi być jednym z: {', '.join(EMOTIONS)}")
        return None
    intensity = safe_float(raw.get("intensity", 0.5), 0.5)
    motion = raw.get("motion")
    if motion is not None and not isinstance(motion, str):
        _err(errors, f"{where}.motion musi być tekstem lub null")
        return None
    return {
        "ja": ja.strip(),
        "gloss": gloss.strip(),
        "emotion": emotion,
        "intensity": round(clamp(intensity, 0.0, 1.0), 3),
        "motion": motion.strip() if isinstance(motion, str) and motion.strip() else None,
    }


def _parse_examples(path: Path, errors: list[str]) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        _err(errors, f"nie można odczytać {path.name}: {exc}")
        return examples
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        where = f"examples.jsonl:{lineno}"
        try:
            obj = json.loads(stripped)
        except ValueError as exc:
            _err(errors, f"{where}: niepoprawny JSON ({exc})")
            continue
        if not isinstance(obj, dict):
            _err(errors, f"{where}: wpis musi być obiektem")
            continue
        user = obj.get("user")
        lines_raw = obj.get("lines")
        if not isinstance(user, str) or not user.strip():
            _err(errors, f"{where}.user musi być niepustym tekstem")
            continue
        if not isinstance(lines_raw, list) or not lines_raw:
            _err(errors, f"{where}.lines musi być niepustą listą")
            continue
        parsed_lines: list[dict[str, Any]] = []
        ok = True
        for idx, raw_line in enumerate(lines_raw):
            variant = _validate_variant(raw_line, f"{where}.lines[{idx}]", errors)
            if variant is None:
                ok = False
                break
            parsed_lines.append(variant)
        if ok:
            examples.append({"user": user.strip(), "lines": parsed_lines})
    if not examples and not errors:
        _err(errors, "examples.jsonl nie zawiera żadnych przykładów")
    return examples


def _parse_events(path: Path, errors: list[str]) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        _err(errors, f"nie można odczytać events.yaml: {exc}")
        return {}
    except yaml.YAMLError as exc:
        _err(errors, f"events.yaml: niepoprawny YAML ({exc})")
        return {}
    if not isinstance(data, dict):
        _err(errors, "events.yaml musi być mapą")
        return {}
    reactions_raw = data.get("reactions")
    if not isinstance(reactions_raw, dict):
        _err(errors, "events.yaml: brak sekcji 'reactions'")
        return {"reactions": {}}
    reactions: dict[str, Any] = {}
    for key in _REACTION_KEYS:
        entry = reactions_raw.get(key)
        if not isinstance(entry, dict):
            _err(errors, f"events.yaml: brak reakcji '{key}'")
            continue
        cooldown = entry.get("cooldown_s")
        if not isinstance(cooldown, (int, float)) or isinstance(cooldown, bool) or cooldown < 0:
            _err(errors, f"events.yaml: reactions.{key}.cooldown_s musi być liczbą >= 0")
            continue
        variants_raw = entry.get("variants")
        if not isinstance(variants_raw, list) or len(variants_raw) < 3:
            _err(errors, f"events.yaml: reactions.{key}.variants musi mieć min. 3 warianty")
            continue
        variants: list[dict[str, Any]] = []
        for idx, raw_variant in enumerate(variants_raw):
            variant = _validate_variant(raw_variant, f"events.yaml: reactions.{key}.variants[{idx}]", errors)
            if variant is not None:
                variants.append(variant)
        if len(variants) >= 3:
            reactions[key] = {"cooldown_s": float(cooldown), "variants": variants}
        elif len(variants) == len(variants_raw):
            _err(errors, f"events.yaml: reactions.{key}.variants musi mieć min. 3 poprawne warianty")
    return {"reactions": reactions}


def load_pack(pack_dir: Path) -> tuple[Pack | None, list[str]]:
    """Wczytuje i waliduje jedną paczkę. Zwraca ``(pack, błędy)``."""
    errors: list[str] = []
    pack_yaml = pack_dir / "pack.yaml"
    if not pack_yaml.is_file():
        return None, [f"brak pliku {pack_yaml.name}"]
    try:
        raw = yaml.safe_load(pack_yaml.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return None, [f"nie można odczytać pack.yaml: {exc}"]
    if not isinstance(raw, dict):
        return None, ["pack.yaml musi być mapą"]

    schema = raw.get("schema")
    if schema != 1 or isinstance(schema, bool):
        _err(errors, "pole 'schema' musi wynosić 1")
    pack_id = raw.get("id")
    if not isinstance(pack_id, str) or not _ID_RE.match(pack_id):
        _err(errors, "pole 'id' musi być małymi literami/cyframi/myślnikiem")
        pack_id = None
    elif pack_id != pack_dir.name:
        _err(errors, f"pole 'id' ({pack_id}) musi być zgodne z nazwą katalogu ({pack_dir.name})")
    name = _require_str(raw, "name", errors)
    tagline = raw.get("tagline", "")
    if not isinstance(tagline, str):
        _err(errors, "pole 'tagline' musi być tekstem")
        tagline = ""
    adult = raw.get("adult")
    if not isinstance(adult, bool):
        _err(errors, "pole 'adult' musi być wartością true/false")
        adult = False

    # relationship
    relationship_raw = raw.get("relationship")
    relationship: dict[str, Any] = {}
    if not isinstance(relationship_raw, dict):
        _err(errors, "brak sekcji 'relationship'")
    else:
        mode = relationship_raw.get("mode")
        canon = relationship_raw.get("canon")
        boundaries = relationship_raw.get("boundaries", [])
        if mode not in _RELATIONSHIP_MODES:
            _err(errors, f"relationship.mode musi być jednym z: {', '.join(_RELATIONSHIP_MODES)}")
        if canon not in _CANONS:
            _err(errors, f"relationship.canon musi być jednym z: {', '.join(_CANONS)}")
        if not isinstance(boundaries, list) or any(not isinstance(b, str) for b in boundaries):
            _err(errors, "relationship.boundaries musi być listą tekstów")
            boundaries = []
        if mode == "romance" and not (adult is True and canon == "original"):
            _err(errors, "relationship.mode 'romance' wymaga adult: true oraz canon: original")
        relationship = {"mode": mode, "canon": canon, "boundaries": list(boundaries)}

    # persona + examples
    persona_raw = raw.get("persona")
    persona_text = ""
    examples: list[dict[str, Any]] = []
    if not isinstance(persona_raw, dict):
        _err(errors, "brak sekcji 'persona'")
    else:
        persona_file = persona_raw.get("file")
        examples_file = persona_raw.get("examples")
        if not isinstance(persona_file, str) or not persona_file.strip():
            _err(errors, "persona.file jest wymagane")
        else:
            ppath = (pack_dir / persona_file).resolve()
            if not _is_within(ppath, pack_dir) or not ppath.is_file():
                _err(errors, f"persona.file: brak pliku '{persona_file}' w katalogu paczki")
            else:
                try:
                    persona_text = ppath.read_text(encoding="utf-8").strip()
                    if not persona_text:
                        _err(errors, f"persona.file '{persona_file}' jest pusty")
                except OSError as exc:
                    _err(errors, f"persona.file: nie można odczytać ({exc})")
        if not isinstance(examples_file, str) or not examples_file.strip():
            _err(errors, "persona.examples jest wymagane")
        else:
            epath = (pack_dir / examples_file).resolve()
            if not _is_within(epath, pack_dir) or not epath.is_file():
                _err(errors, f"persona.examples: brak pliku '{examples_file}' w katalogu paczki")
            else:
                examples = _parse_examples(epath, errors)

    # avatar
    avatar_raw = raw.get("avatar")
    avatar: dict[str, Any] = {}
    if not isinstance(avatar_raw, dict):
        _err(errors, "brak sekcji 'avatar'")
    else:
        atype = avatar_raw.get("type")
        amodel = avatar_raw.get("model")
        if atype not in _AVATAR_TYPES:
            _err(errors, f"avatar.type musi być jednym z: {', '.join(_AVATAR_TYPES)}")
        if not isinstance(amodel, str) or not amodel.strip():
            _err(errors, "avatar.model musi być niepustym tekstem")
        scale = avatar_raw.get("scale", 1.0)
        if not isinstance(scale, (int, float)) or isinstance(scale, bool) or scale <= 0:
            _err(errors, "avatar.scale musi być liczbą > 0")
            scale = 1.0
        avatar = {"type": atype, "model": amodel, "scale": float(scale)}

    # voice
    voice_raw = raw.get("voice")
    voice: dict[str, Any] = {}
    if not isinstance(voice_raw, dict):
        _err(errors, "brak sekcji 'voice'")
    else:
        profile = voice_raw.get("profile")
        if not isinstance(profile, str) or not profile.strip():
            _err(errors, "voice.profile musi być niepustym tekstem")
        engine = voice_raw.get("engine", "qwen3-tts")
        if not isinstance(engine, str) or not engine.strip():
            _err(errors, "voice.engine musi być niepustym tekstem")
            engine = "qwen3-tts"
        placeholder_voice = voice_raw.get("placeholder_voice", "ono_anna")
        if not isinstance(placeholder_voice, str) or not placeholder_voice.strip():
            _err(errors, "voice.placeholder_voice musi być niepustym tekstem")
            placeholder_voice = "ono_anna"
        ref_audio = voice_raw.get("ref_audio")
        ref_text = voice_raw.get("ref_text")
        if ref_audio is not None and not isinstance(ref_audio, str):
            _err(errors, "voice.ref_audio musi być tekstem lub null")
            ref_audio = None
        if ref_text is not None and not isinstance(ref_text, str):
            _err(errors, "voice.ref_text musi być tekstem lub null")
            ref_text = None
        mode = "clone" if (ref_audio and ref_text) else "placeholder"
        voice = {
            "profile": profile,
            "engine": engine,
            "mode": mode,
            "placeholderVoice": placeholder_voice,
            "refAudio": ref_audio or None,
            "refText": ref_text or None,
        }

    # llm
    llm_raw = raw.get("llm")
    llm: dict[str, Any] = {}
    if not isinstance(llm_raw, dict):
        _err(errors, "brak sekcji 'llm'")
    else:
        provider = llm_raw.get("provider", "opencode-go")
        model = llm_raw.get("model") or "deepseek-v4.1-flash"
        if provider not in LLM_PROVIDERS:
            _err(errors, f"llm.provider musi być jednym z: {', '.join(LLM_PROVIDERS)}")
        if not isinstance(model, str) or not model.strip():
            _err(errors, "llm.model musi być niepustym tekstem")
        llm = {"provider": provider, "model": model if isinstance(model, str) else "deepseek-v4.1-flash"}

    # bubble
    bubble_raw = raw.get("bubble", {})
    if not isinstance(bubble_raw, dict):
        _err(errors, "sekcja 'bubble' musi być mapą")
        bubble_raw = {}
    bubble_lang = bubble_raw.get("language", "en")
    if bubble_lang not in BUBBLE_LANGUAGES:
        _err(errors, f"bubble.language musi być jednym z: {', '.join(BUBBLE_LANGUAGES)}")
    bubble = {"language": bubble_lang}

    # autonomy
    auto_raw = raw.get("autonomy", {})
    if not isinstance(auto_raw, dict):
        _err(errors, "sekcja 'autonomy' musi być mapą")
        auto_raw = {}
    level = auto_raw.get("level", "gentle")
    if level not in _LEVELS:
        _err(errors, f"autonomy.level musi być jednym z: {', '.join(_LEVELS)}")
    triggers = auto_raw.get("triggers", [])
    if not isinstance(triggers, list) or any(not isinstance(t, str) for t in triggers):
        _err(errors, "autonomy.triggers musi być listą tekstów")
        triggers = []
    else:
        bad = [t for t in triggers if t not in AUTONOMY_TRIGGERS]
        if bad:
            _err(errors, f"autonomy.triggers: nieznane triggery: {', '.join(bad)}")
    apps = auto_raw.get("apps", [])
    if not isinstance(apps, list) or any(not isinstance(a, str) for a in apps):
        _err(errors, "autonomy.apps musi być listą tekstów")
        apps = []
    autonomy = {"level": level, "triggers": list(triggers), "apps": [a.strip() for a in apps if a.strip()]}

    # greeting (opcjonalne)
    greeting: dict[str, Any] | None = None
    if raw.get("greeting") is not None:
        greeting = _validate_variant(raw.get("greeting"), "greeting", errors)

    # events.yaml
    events_path = pack_dir / "events.yaml"
    events: dict[str, Any] = {"reactions": {}}
    if not events_path.is_file():
        _err(errors, "brak pliku events.yaml")
    else:
        events = _parse_events(events_path, errors)

    if errors or pack_id is None or name is None:
        return None, errors

    pack = Pack(
        id=pack_id,
        name=name,
        tagline=tagline.strip(),
        adult=adult,
        relationship=relationship,
        boundaries=list(relationship.get("boundaries", [])),
        persona_text=persona_text,
        examples=examples,
        avatar=avatar,
        voice=voice,
        llm=llm,
        bubble=bubble,
        autonomy=autonomy,
        greeting=greeting,
        events=events,
        pack_dir=pack_dir,
    )
    return pack, []


def _is_within(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def load_packs(packs_dir: Path) -> tuple[dict[str, Pack], list[str]]:
    """Ładuje wszystkie poprawne paczki z katalogu; zwraca mapę i listę błędów."""
    packs: dict[str, Pack] = {}
    problems: list[str] = []
    if not packs_dir.is_dir():
        problems.append(f"katalog paczek nie istnieje: {packs_dir}")
        return packs, problems
    for sub in sorted(packs_dir.iterdir(), key=lambda p: p.name):
        if not sub.is_dir() or sub.name.startswith("."):
            continue
        if not (sub / "pack.yaml").is_file():
            logger.warning("Pomijam katalog %s – brak pack.yaml", sub.name)
            continue
        pack, errors = load_pack(sub)
        if pack is None:
            msg = f"Paczka '{sub.name}' odrzucona: " + "; ".join(errors)
            logger.warning(msg)
            problems.append(msg)
            continue
        if pack.id in packs:
            msg = f"Paczka '{sub.name}' odrzucona: zduplikowane id '{pack.id}'"
            logger.warning(msg)
            problems.append(msg)
            continue
        packs[pack.id] = pack
    if not packs:
        logger.warning("Nie znaleziono żadnych poprawnych paczek companionów w %s", packs_dir)
    else:
        logger.info("Załadowano paczki: %s", ", ".join(sorted(packs)))
    return packs, problems
