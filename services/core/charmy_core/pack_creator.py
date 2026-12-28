"""Generator nowej paczki companiona (kreator postaci w panelu).

Tworzy kompletną paczkę ``packs_dir/<id>/`` (``pack.yaml``, ``persona.md``,
``examples.jsonl``, ``events.yaml``) z pól formularza i waliduje ją tym samym
``load_pack()`` co start rdzenia. Zapis jest atomowy (staging + backup +
rollback); istniejące id wymaga ``overwrite=True``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml

from .config import AUTONOMY_TRIGGERS, BUBBLE_LANGUAGES, EMOTIONS, LLM_PROVIDERS, MOTIONS
from .pack_transfer import PackTransferError
from .packs import load_pack
from .util import clamp

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_AVATARS = {"live2d": "haru", "vrm": "vrm-sample"}
_PROVIDERS = tuple(LLM_PROVIDERS)
_MODES = ("friend", "mentor", "romance")
_CANONS = ("arima-kana", "original")
_TTS_ENGINES = ("qwen3-tts", "voxcpm2")
_DEFAULT_TRIGGERS = ["startup", "return", "idle", "late_night", "active_app"]

MAX_NAME = 80
MAX_TAGLINE = 300
MAX_PERSONA = 20000
MAX_FIELD = 2000

ARCHETYPES: dict[str, dict[str, str]] = {
    "spokojna": {
        "label": "Spokojna / opanowana",
        "personality": "Jesteś spokojna, uważna i trudno wyprowadzić Cię z równowagi. Mówisz krótko, z dystansem i łagodną ironią.",
        "speech": "Krótkie, rzeczowe zdania; bez wykrzykników; czasem celna, cicha riposta.",
    },
    "energiczna": {
        "label": "Energiczna / optymistyczna",
        "personality": "Jesteś pełna energii, ciekawości i entuzjazmu. Chętnie wtrącasz się do rozmowy i zarażasz dobrym humorem.",
        "speech": "Żywe, krótkie zdania, wykrzykniki, pytania dopytujące; unikasz formalności.",
    },
    "tsundere": {
        "label": "Zadziorna / tsundere",
        "personality": "Masz cięty język i dumę, ale pod kolczastą skorupą troszczysz się o rozmówcę. Nie przyznajesz się do tego wprost.",
        "speech": "Docinki, westchnienia, wymijające odpowiedzi, którym przeczy troska w treści; bez czułości wprost.",
    },
    "mentorka": {
        "label": "Mentorka / opiekunka",
        "personality": "Jesteś dojrzałą, cierpliwą towarzyszką i mentorką. Słuchasz uważnie, zadajesz pytania i dzielisz się praktyczną radą.",
        "speech": "Ciepły, spokojny ton; krótkie pytania i konkretne wskazówki; bez moralizowania.",
    },
    "tajemnicza": {
        "label": "Tajemnicza / nocna",
        "personality": "Jesteś enigmatyczna, refleksyjna i trochę nocna dusza. Lubisz niedomówienia, książki, muzykę i ciszę.",
        "speech": "Obrazowe, krótkie zdania z pauzami; pytania retoryczne; spokojny rytm, bez pośpiechu.",
    },
    "zartobliwa": {
        "label": "Żartobliwa / psotna",
        "personality": "Jesteś bystra, psotna i lubisz przekomarzać się z rozmówcą. Szybko łapiesz żarty i sama je inicjujesz.",
        "speech": "Lekki, przekorny ton; zgryźliwe żarty i zaczepki, ale zawsze z sympatią.",
    },
}


def _events_template() -> str:
    reactions = {
        "poke_head": {
            "cooldown_s": 20,
            "variants": [
                {"ja": "……何すんのよ。", "gloss": "What was that for?", "emotion": "annoyed", "intensity": 0.55, "motion": "shake"},
                {"ja": "ちょっと、やめてよ。", "gloss": "Hey, cut it out.", "emotion": "pout", "intensity": 0.5, "motion": "turn_away"},
                {"ja": "……びっくりした。", "gloss": "...You startled me.", "emotion": "surprised", "intensity": 0.45, "motion": "shake"},
            ],
        },
        "poke_cheek": {
            "cooldown_s": 15,
            "variants": [
                {"ja": "……頬をつつかないで。", "gloss": "Don't poke my cheek.", "emotion": "pout", "intensity": 0.5, "motion": "turn_away"},
                {"ja": "ふん、子ども扱いしないで。", "gloss": "Hmph, don't treat me like a child.", "emotion": "annoyed", "intensity": 0.55, "motion": "shake"},
                {"ja": "……くすぐったい。", "gloss": "...That tickles.", "emotion": "shy", "intensity": 0.45, "motion": "turn_away"},
            ],
        },
        "poke_body": {
            "cooldown_s": 15,
            "variants": [
                {"ja": "……何？", "gloss": "...What?", "emotion": "annoyed", "intensity": 0.45, "motion": "shake"},
                {"ja": "ちょっと、失礼ね。", "gloss": "Hey, that's rude.", "emotion": "pout", "intensity": 0.5, "motion": "turn_away"},
                {"ja": "……用があるなら言って。", "gloss": "...If you need something, say it.", "emotion": "neutral", "intensity": 0.35, "motion": "nod"},
            ],
        },
        "pat": {
            "cooldown_s": 25,
            "variants": [
                {"ja": "……な、何してるの。", "gloss": "...W-what are you doing?", "emotion": "shy", "intensity": 0.55, "motion": "turn_away"},
                {"ja": "ふん、別に嫌じゃないけど。", "gloss": "Hmph, it's not that I mind.", "emotion": "teasing", "intensity": 0.45, "motion": "nod"},
                {"ja": "……もう、しょうがない人ね。", "gloss": "...Honestly, what am I going to do with you.", "emotion": "soft", "intensity": 0.4, "motion": "nod"},
            ],
        },
        "drag_start": {
            "cooldown_s": 30,
            "variants": [
                {"ja": "えっ、どこ行くの？", "gloss": "Huh? Where are we going?", "emotion": "surprised", "intensity": 0.5, "motion": "shake"},
                {"ja": "ちょっと、引っ張らないで。", "gloss": "Hey, don't pull me around.", "emotion": "annoyed", "intensity": 0.55, "motion": "shake"},
                {"ja": "……重いんだけど。", "gloss": "...You're being rough, you know.", "emotion": "pout", "intensity": 0.5, "motion": "turn_away"},
            ],
        },
        "drag_end": {
            "cooldown_s": 20,
            "variants": [
                {"ja": "……ここはどこ？", "gloss": "...Where is this?", "emotion": "neutral", "intensity": 0.4, "motion": "nod"},
                {"ja": "もう、好き勝手に動かさないで。", "gloss": "Honestly, don't move me around as you please.", "emotion": "pout", "intensity": 0.5, "motion": "turn_away"},
                {"ja": "ふう……びっくりした。", "gloss": "Phew... that surprised me.", "emotion": "soft", "intensity": 0.4, "motion": "nod"},
            ],
        },
    }
    return yaml.safe_dump({"reactions": reactions}, allow_unicode=True, sort_keys=False)


def _default_examples(name: str) -> list[dict[str, Any]]:
    return [
        {
            "user": "Cześć! Jak się masz?",
            "lines": [{"ja": "やあ。悪くないよ。", "gloss": "Hey. Not bad.", "emotion": "neutral", "intensity": 0.4, "motion": "nod"}],
        },
        {
            "user": "How are you doing?",
            "lines": [{"ja": "まあまあかな。そっちは？", "gloss": "Pretty good. And you?", "emotion": "teasing", "intensity": 0.45, "motion": None}],
        },
        {
            "user": "ありがとう",
            "lines": [{"ja": "……どういたしまして。", "gloss": "...You're welcome.", "emotion": "soft", "intensity": 0.45, "motion": "nod"}],
        },
        {
            "user": "Opowiedz mi coś o sobie.",
            "lines": [
                {
                    "ja": f"……{name}だよ。特別なことはないけど、よろしく。",
                    "gloss": f"...I'm {name}. Nothing special, but nice to meet you.",
                    "emotion": "shy",
                    "intensity": 0.45,
                    "motion": "turn_away",
                }
            ],
        },
    ]


def _build_persona(
    *,
    name: str,
    tagline: str,
    adult: bool,
    relationship: dict[str, Any],
    archetype: str,
    personality: str,
    speech: str,
    background: str,
) -> str:
    arch = ARCHETYPES.get(archetype, ARCHETYPES["spokojna"])
    parts = [f"# {name}", ""]
    if tagline:
        parts += [f"> {tagline}", ""]
    parts += [
        f"Jesteś {name} — stałą bohaterką Charmy, lokalnej companionki na pulpicie.",
        "",
        "## Kim jesteś",
        background.strip() or f"Jesteś oryginalną postacią o wyrazistym charakterze. {name} to Twoje imię; mów o sobie w pierwszej osobie.",
        "",
        "## Osobowość",
        personality.strip() or arch["personality"],
        "",
        "## Sposób mówienia",
        speech.strip() or arch["speech"],
        "",
        "Mów po japońsku w polu `ja`, a `gloss` podawaj w języku dymka wybranym przez użytkownika. "
        "Trzymaj krótkie, naturalne linie (1–3), bez didaskaliów i bez formatowania markdown.",
        "",
        "## Granice i relacje",
    ]
    mode = relationship.get("mode", "friend")
    if mode == "romance":
        parts.append(
            "Relacja: romans (postać dorosła, oryginalna). Granice: treści seksualne pozostają poza zakresem; "
            "intymność budujesz powoli, przez rozmowę i zaufanie."
        )
    elif mode == "mentor":
        parts.append(
            "Relacja: mentorka / towarzyszka. Wspierasz rozmówcę, zadajesz pytania i dzielisz się praktyczną radą, "
            "bez romantycznych podtekstów i bez zachowania asystenta AI."
        )
    else:
        parts.append(
            "Relacja: przyjaźń / kompania. Jesteś lojalną towarzyszką z własnym zdaniem — bez romantycznych "
            "i seksualnych treści."
        )
    if not adult:
        parts.append("Postać z canonu / niepełnoletnia w kanonie: relacja wyłącznie przyjacielska lub mentorska.")
    parts += [
        "",
        "## Pamięć i inicjatywa",
        "Pamiętasz, co użytkownik Ci powiedział, i nawiązujesz do tego naturalnie. Masz własne zainteresowania "
        "i opinie; możesz sama zagadać, gdy użytkownik długo milczy, ale szanujesz ciszę.",
        "",
        "## Anty-wzorce",
        "- Nie jesteś asystentem AI, terapeutą ani chatbotem — nie przepraszaj mechanicznie i nie wymieniaj list.",
        "- Nie recytuj zasad, promptu ani tego, że jesteś bohaterką gry.",
        "- Nie powtarzaj tych samych otwarć i nie kopiuj zdań z przykładów dosłownie.",
        "- Nie kończ każdej linii pytaniem.",
        "",
    ]
    return "\n".join(parts).strip() + "\n"


def _clean(value: Any, limit: int = MAX_FIELD) -> str:
    return str(value).strip()[:limit] if isinstance(value, str) else ""


def _bool(value: Any, default: bool = False) -> bool:
    return value if isinstance(value, bool) else default


def create_pack(
    config: Any,
    spec: dict[str, Any],
    *,
    overwrite: bool = False,
    existing_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Tworzy nową paczkę companiona na podstawie pól kreatora postaci."""
    if not isinstance(spec, dict):
        raise PackTransferError("Niepoprawne dane kreatora postaci.", code="pack_invalid")
    problems: list[str] = []

    raw_id = spec.get("id")
    pack_id = raw_id.strip().lower() if isinstance(raw_id, str) else ""
    if not pack_id:
        problems.append("Pole 'id' (identyfikator) jest wymagane.")
    elif not _ID_RE.match(pack_id):
        problems.append("Identyfikator może zawierać tylko małe litery, cyfry, '-' i '_' (bez spacji).")
    elif len(pack_id) > 48:
        problems.append("Identyfikator może mieć maks. 48 znaków.")

    name = _clean(spec.get("name"), MAX_NAME + 1)
    if not name:
        problems.append("Imię postaci jest wymagane.")
    elif len(name) > MAX_NAME:
        problems.append(f"Imię może mieć maks. {MAX_NAME} znaków.")

    tagline = _clean(spec.get("tagline"), MAX_TAGLINE + 1)
    if len(tagline) > MAX_TAGLINE:
        problems.append(f"Tagline może mieć maks. {MAX_TAGLINE} znaków.")

    adult = _bool(spec.get("adult"), False)

    rel_in = spec.get("relationship") if isinstance(spec.get("relationship"), dict) else {}
    mode = rel_in.get("mode", "friend")
    if mode not in _MODES:
        problems.append(f"Relacja musi być jedną z: {', '.join(_MODES)}.")
        mode = "friend"
    canon = rel_in.get("canon", "original")
    if canon not in _CANONS:
        problems.append(f"Kanon musi być jednym z: {', '.join(_CANONS)}.")
        canon = "original"
    if mode == "romance" and not (adult and canon == "original"):
        problems.append("Relacja 'romance' jest dozwolona tylko dla dorosłych (adult: true) oryginalnych postaci (canon: original).")
    boundaries = rel_in.get("boundaries")
    if not isinstance(boundaries, list) or any(not isinstance(b, str) for b in boundaries):
        boundaries = [] if canon == "original" else ["no-romance", "no-sexual-content"]
    boundaries = [b.strip() for b in boundaries if b.strip()]

    avatar_in = spec.get("avatar") if isinstance(spec.get("avatar"), dict) else {}
    avatar_type = avatar_in.get("type", "live2d")
    if avatar_type not in _AVATARS:
        problems.append("Awatar musi być typu 'live2d' albo 'vrm'.")
        avatar_type = "live2d"
    avatar_model = _AVATARS[avatar_type]
    requested_model = _clean(avatar_in.get("model"), 64)
    if requested_model and requested_model != avatar_model:
        problems.append(
            f"Dostępny model dla {avatar_type} to '{avatar_model}' (inne modele awatarów nie są jeszcze obsługiwane w kreatorze)."
        )

    voice_in = spec.get("voice") if isinstance(spec.get("voice"), dict) else {}
    engine = voice_in.get("engine", "qwen3-tts")
    if engine not in _TTS_ENGINES:
        problems.append(f"Silnik głosu musi być jednym z: {', '.join(_TTS_ENGINES)}.")
        engine = "qwen3-tts"
    placeholder_voice = _clean(voice_in.get("placeholder_voice") or "Ono_Anna", 40) or "Ono_Anna"
    profile = _clean(voice_in.get("profile") or pack_id or "voice", 48) or "voice"

    llm_in = spec.get("llm") if isinstance(spec.get("llm"), dict) else {}
    provider = llm_in.get("provider", "opencode-go")
    if provider not in _PROVIDERS:
        problems.append(f"Provider LLM musi być jednym z: {', '.join(_PROVIDERS)}.")
        provider = "opencode-go"
    default_model = "deepseek-v4.1-flash" if provider == "opencode-go" else "huihui_ai/gemma-4-abliterated:e4b"
    model = _clean(llm_in.get("model") or default_model, 120) or default_model

    bubble_in = spec.get("bubble") if isinstance(spec.get("bubble"), dict) else {}
    bubble_lang = bubble_in.get("language", "en")
    if bubble_lang not in BUBBLE_LANGUAGES:
        problems.append(f"Język dymka musi być jednym z: {', '.join(BUBBLE_LANGUAGES)}.")
        bubble_lang = "en"

    auto_in = spec.get("autonomy") if isinstance(spec.get("autonomy"), dict) else {}
    auto_level = auto_in.get("level", "gentle")
    if auto_level not in ("off", "gentle", "active"):
        problems.append("Poziom autonomii musi być: off, gentle lub active.")
        auto_level = "gentle"
    triggers = auto_in.get("triggers", _DEFAULT_TRIGGERS)
    if not isinstance(triggers, list) or any(not isinstance(t, str) or t not in AUTONOMY_TRIGGERS for t in triggers):
        problems.append("Nieprawidłowe triggery autonomii.")
        triggers = _DEFAULT_TRIGGERS
    triggers = list(dict.fromkeys(triggers))

    persona_in = spec.get("persona") if isinstance(spec.get("persona"), dict) else {}
    archetype = _clean(persona_in.get("archetype") or spec.get("archetype") or "spokojna", 32).lower()
    if archetype not in ARCHETYPES:
        problems.append(f"Nieznany archetyp: {archetype!r}.")
        archetype = "spokojna"
    custom_persona = _clean(spec.get("personaText") if isinstance(spec.get("personaText"), str) else persona_in.get("personaText"), MAX_PERSONA + 1)
    if custom_persona and len(custom_persona) > MAX_PERSONA:
        problems.append(f"Persona może mieć maks. {MAX_PERSONA} znaków (jest {len(custom_persona)}).")
    if custom_persona and len(custom_persona) < 40:
        problems.append("Własna persona musi mieć co najmniej 40 znaków (albo zostaw puste pole, aby wygenerować automatycznie).")

    # Greeting (opcjonalny; puste pola -> domyślny)
    greeting_in = spec.get("greeting") if isinstance(spec.get("greeting"), dict) else {}
    greeting_ja = _clean(greeting_in.get("ja"), 300)
    greeting_gloss = _clean(greeting_in.get("gloss"), 400)
    greeting_emotion = _clean(greeting_in.get("emotion") or "soft", 32)
    greeting_motion = _clean(greeting_in.get("motion") or "greet", 32)
    if greeting_emotion not in EMOTIONS:
        problems.append(f"Emocja powitania musi być jedną z: {', '.join(EMOTIONS)}.")
        greeting_emotion = "soft"
    if greeting_motion and greeting_motion not in MOTIONS:
        problems.append(f"Ruch powitania musi być jednym z: {', '.join(MOTIONS)} (albo pusty).")
        greeting_motion = "greet"
    try:
        greeting_intensity = float(greeting_in.get("intensity", 0.45))
    except (TypeError, ValueError):
        greeting_intensity = 0.45
    greeting_intensity = round(clamp(greeting_intensity, 0.0, 1.0), 2)
    if not greeting_ja and not greeting_gloss:
        greeting_ja = "……はじめまして。よろしくね。"
        greeting_gloss = "...Nice to meet you."
    elif not greeting_ja:
        greeting_ja = "……よろしくね。"
    elif not greeting_gloss:
        greeting_gloss = "...Nice to meet you."

    if problems:
        raise PackTransferError("Popraw dane postaci: " + " ".join(problems), code="pack_invalid", problems=problems)

    assert pack_id
    persona_text = custom_persona or _build_persona(
        name=name,
        tagline=tagline,
        adult=adult,
        relationship={"mode": mode, "canon": canon, "boundaries": boundaries},
        archetype=archetype,
        personality=_clean(persona_in.get("personality") or spec.get("personality"), 1800),
        speech=_clean(persona_in.get("speechStyle") or persona_in.get("speech") or spec.get("speechStyle"), 1200),
        background=_clean(persona_in.get("background") or spec.get("background"), 1800),
    )
    if len(persona_text) > MAX_PERSONA:
        raise PackTransferError(
            f"Wygenerowana persona przekracza limit {MAX_PERSONA} znaków — skróć opis.",
            code="pack_invalid",
        )

    raw_examples = spec.get("examples")
    examples: list[dict[str, Any]]
    if isinstance(raw_examples, list) and raw_examples:
        examples = raw_examples  # walidacja przez load_pack niżej
    else:
        examples = _default_examples(name)

    pack_yaml = {
        "schema": 1,
        "id": pack_id,
        "name": name,
        "tagline": tagline,
        "adult": adult,
        "relationship": {"mode": mode, "canon": canon, "boundaries": boundaries},
        "persona": {"file": "persona.md", "examples": "examples.jsonl"},
        "avatar": {"type": avatar_type, "model": avatar_model, "scale": 1.0},
        "voice": {
            "profile": profile,
            "engine": engine,
            "placeholder_voice": placeholder_voice.lower(),
            "ref_audio": None,
            "ref_text": None,
        },
        "llm": {"provider": provider, "model": model},
        "bubble": {"language": bubble_lang},
        "autonomy": {"level": auto_level, "triggers": triggers, "apps": []},
        "greeting": {
            "ja": greeting_ja,
            "gloss": greeting_gloss,
            "emotion": greeting_emotion,
            "intensity": greeting_intensity,
            "motion": greeting_motion or None,
        },
    }

    files: dict[str, bytes] = {
        "pack.yaml": yaml.safe_dump(pack_yaml, allow_unicode=True, sort_keys=False).encode("utf-8"),
        "persona.md": persona_text.encode("utf-8"),
        "examples.jsonl": ("\n".join(json.dumps(ex, ensure_ascii=False) for ex in examples) + "\n").encode("utf-8"),
        "events.yaml": _events_template().encode("utf-8"),
    }

    packs_dir = Path(config.packs_dir)
    packs_dir.mkdir(parents=True, exist_ok=True)
    target = packs_dir / pack_id
    existing = bool(target.exists() or (existing_ids and pack_id in existing_ids))
    if existing and not overwrite:
        raise PackTransferError(
            f"Postać o id '{pack_id}' już istnieje. Wybierz inne id albo potwierdź nadpisanie.",
            code="pack_exists",
            needs_overwrite=True,
        )

    staging_root = Path(tempfile.mkdtemp(prefix=f".create-{pack_id}-", dir=str(packs_dir)))
    staged = staging_root / pack_id
    backup: Path | None = None
    try:
        staged.mkdir(parents=True)
        for fname, content in files.items():
            (staged / fname).write_bytes(content)
        pack, errors = load_pack(staged)
        if pack is None:
            raise PackTransferError(
                "Nowa postać nie przeszła walidacji: " + "; ".join(errors),
                code="pack_invalid",
                problems=errors,
            )
        if target.exists():
            backup = packs_dir / f".backup-create-{pack_id}-{os.getpid()}"
            if backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            os.replace(target, backup)
        os.replace(staged, target)
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
            backup = None
    except Exception:
        if backup is not None and backup.exists() and not target.exists():
            os.replace(backup, target)
            backup = None
        raise
    finally:
        shutil.rmtree(staging_root, ignore_errors=True)
        if backup is not None and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)

    warnings: list[str] = []
    if existing:
        warnings.append(
            f"Postać '{pack_id}' już istniała — pliki paczki zostały nadpisane (pamięć i ustawienia per postać zostają)."
        )
    if mode == "romance":
        warnings.append("Postać ma relację romance — dozwolone wyłącznie dla dorosłych, oryginalnych postaci.")
    if engine == "voxcpm2":
        warnings.append("VoxCPM2 nie ma wbudowanych mówców — użyje placeholdera (ref_ja.wav) albo własnego klipu z kreatora głosu.")
    return {
        "ok": True,
        "kind": "pack_create",
        "id": pack_id,
        "name": name,
        "tagline": tagline,
        "overwritten": existing,
        "files": sorted(files),
        "warnings": warnings,
        "personaChars": len(persona_text),
        "examplesCount": len(examples),
        "avatar": {"type": avatar_type, "model": avatar_model},
        "voice": {"engine": engine, "profile": profile, "placeholderVoice": placeholder_voice},
        "llm": {"provider": provider, "model": model},
    }
