"""Stany postaci (M2-04): nastrój wyprowadzany z pamięci relacji.

Pięć wartości stanu (0..1) — ``affinity``, ``trust``, ``annoyance``, ``energy``, ``valence`` —
jest aktualizowanych przez ekstrakcję pamięci po każdej turze. Ten moduł zamienia je w
**nastrój** (``irritated`` / ``tired`` / ``down`` / ``distant`` / ``warm`` / ``cheerful`` /
``calm``), z którego wynikają:

* sekcja promptu (``format_mood_prompt``) — ton, limit długości, preferowane/unikane emocje,
  skala intensywności i podpowiedź ruchu,
* deterministyczny wpływ na odpowiedź (``apply_mood_to_line`` / ``apply_mood_to_lines``):
  obcięcie liczby linii do limitu nastroju, skalowanie intensywności i podmiana ``neutral``
  na emocję nastroju (wyraz twarzy), gdy model zignoruje prompt.

Wszystkie funkcje są czyste, tolerują brakujące/niepoprawne wartości i nigdy nie rzucają
wyjątków dla danych spoza 0..1 (stabilność: ``normalize_state``).
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Iterable

from .config import DEFAULT_STATE

_STATE_KEYS: tuple[str, ...] = tuple(DEFAULT_STATE.keys())

# Kolejność ma znaczenie: pierwszy pasujący nastrój wygrywa.
MOODS: dict[str, dict[str, Any]] = {
    "irritated": {
        "label": "zirytowana",
        "tone": "short, clipped and prickly; patience is thin and banter turns sharp instead of playful",
        "maxLines": 2,
        "neutralEmotion": "annoyed",
        "preferEmotions": ["annoyed", "angry", "pout", "teasing"],
        "avoidEmotions": ["soft", "shy", "happy"],
        "intensityScale": 1.1,
        "motionHint": "small, tense motions (shake, turn_away); avoid laugh/greet",
    },
    "tired": {
        "label": "zmęczona",
        "tone": "quiet, slower and lower-energy; fewer words and less teasing, care still shows in small ways",
        "maxLines": 2,
        "neutralEmotion": "soft",
        "preferEmotions": ["soft", "thinking", "neutral"],
        "avoidEmotions": ["happy", "surprised"],
        "intensityScale": 0.8,
        "motionHint": "slow, minimal motions (nod, think, turn_away); avoid laugh/greet",
    },
    "down": {
        "label": "przygaszona",
        "tone": "subdued and a little vulnerable; less biting banter, more honest quiet warmth",
        "maxLines": 2,
        "neutralEmotion": "soft",
        "preferEmotions": ["soft", "sad", "thinking"],
        "avoidEmotions": ["happy", "teasing"],
        "intensityScale": 0.85,
        "motionHint": "quiet motions (nod, think, turn_away); avoid laugh",
    },
    "distant": {
        "label": "zdystansowana",
        "tone": "guarded and reserved; shorter answers, fewer personal details, polite instead of warm",
        "maxLines": 2,
        "neutralEmotion": "thinking",
        "preferEmotions": ["neutral", "thinking", "annoyed"],
        "avoidEmotions": ["soft", "shy", "happy"],
        "intensityScale": 0.9,
        "motionHint": "reserved motions (think, turn_away, nod); avoid greet/laugh/tease",
    },
    "warm": {
        "label": "ciepła",
        "tone": "open, warm and playful; the guard comes down a little and she teases gently",
        "maxLines": 3,
        "neutralEmotion": "soft",
        "preferEmotions": ["soft", "happy", "teasing", "shy"],
        "avoidEmotions": ["angry", "annoyed"],
        "intensityScale": 1.05,
        "motionHint": "expressive motions (nod, greet, laugh, tease)",
    },
    "cheerful": {
        "label": "ożywiona",
        "tone": "energetic, upbeat and quick-witted; lively quips with momentum",
        "maxLines": 3,
        "neutralEmotion": "happy",
        "preferEmotions": ["happy", "teasing", "surprised"],
        "avoidEmotions": ["sad"],
        "intensityScale": 1.05,
        "motionHint": "lively motions (greet, laugh, tease, nod)",
    },
    "calm": {
        "label": "spokojna",
        "tone": "even and balanced — follow the character bible's default register",
        "maxLines": 3,
        "neutralEmotion": None,
        "preferEmotions": [],
        "avoidEmotions": [],
        "intensityScale": 1.0,
        "motionHint": "any motion that fits the line",
    },
}

MOOD_KEYS: tuple[str, ...] = tuple(MOODS.keys())

MIN_INTENSITY = 0.05
MAX_INTENSITY = 1.0


def _clamp01(value: Any, fallback: float) -> float:
    if isinstance(value, bool) or value is None:
        return fallback
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(number):
        return fallback
    return max(0.0, min(1.0, number))


def normalize_state(state: Any) -> dict[str, float]:
    """Zwraca kompletny, ograniczony do 0..1 stan (brakujące/śmieciowe → wartości domyślne)."""
    src = state if isinstance(state, dict) else {}
    return {key: _clamp01(src.get(key), float(DEFAULT_STATE[key])) for key in _STATE_KEYS}


def classify_mood(state: dict[str, float]) -> str:
    """Wybiera klucz nastroju na podstawie znormalizowanego stanu."""
    s = normalize_state(state)
    affinity, trust = s["affinity"], s["trust"]
    annoyance, energy, valence = s["annoyance"], s["energy"], s["valence"]
    if annoyance >= 0.6 or (annoyance >= 0.45 and valence <= 0.1):
        return "irritated"
    if energy <= 0.35:
        return "tired"
    if valence <= 0.05:
        return "down"
    if affinity <= 0.35 and trust <= 0.4 and valence <= 0.45:
        return "distant"
    if affinity >= 0.7 and trust >= 0.65 and valence >= 0.35:
        return "warm"
    if energy >= 0.75 and valence >= 0.35:
        return "cheerful"
    return "calm"


def derive_mood(state: dict[str, float]) -> dict[str, Any]:
    """Pełny opis nastroju (kopia wpisu ``MOODS`` + ``key`` + ``state``)."""
    s = normalize_state(state)
    key = classify_mood(s)
    spec = MOODS[key]
    return {
        "key": key,
        "label": spec["label"],
        "tone": spec["tone"],
        "maxLines": spec["maxLines"],
        "neutralEmotion": spec["neutralEmotion"],
        "preferEmotions": list(spec["preferEmotions"]),
        "avoidEmotions": list(spec["avoidEmotions"]),
        "intensityScale": spec["intensityScale"],
        "motionHint": spec["motionHint"],
        "state": s,
    }


def mood_summary(state: dict[str, float]) -> dict[str, Any]:
    """Krótki opis nastroju dla panelu (bez zagnieżdżonego stanu)."""
    mood = derive_mood(state)
    mood.pop("state", None)
    return mood


def _fmt_emotions(items: Iterable[str]) -> str:
    return "/".join(items)


def format_mood_prompt(state: dict[str, float], effective_max_lines: int | None = None) -> str:
    """Sekcja promptu opisująca nastrój: ton, długość, wyraz twarzy, intensywność."""
    mood = derive_mood(state)
    max_lines = mood["maxLines"]
    if effective_max_lines is not None:
        max_lines = max(1, min(3, int(effective_max_lines), mood["maxLines"]))
    parts = [
        f"Current inner state (0..1; never state numbers aloud): "
        f"affinity={mood['state']['affinity']:.2f} trust={mood['state']['trust']:.2f} "
        f"annoyance={mood['state']['annoyance']:.2f} energy={mood['state']['energy']:.2f} "
        f"valence={mood['state']['valence']:.2f}",
        f"Current mood: {mood['key']} ({mood['label']}). Tone: {mood['tone']}.",
        f"Length in this mood: prefer 1-{max_lines} short spoken line{'s' if max_lines != 1 else ''}; never exceed {max_lines}.",
    ]
    if mood["preferEmotions"] or mood["avoidEmotions"]:
        expr = "Facial expression: "
        if mood["preferEmotions"]:
            expr += f"lean toward {_fmt_emotions(mood['preferEmotions'])}"
        if mood["avoidEmotions"]:
            expr += ("; " if mood["preferEmotions"] else "") + f"avoid {_fmt_emotions(mood['avoidEmotions'])}"
        if mood["neutralEmotion"]:
            expr += f"; express neutral lines as \"{mood['neutralEmotion']}\""
        expr += "."
        parts.append(expr)
    else:
        parts.append("Facial expression: any emotion that fits the line.")
    parts.append(f"Intensity and motion: scale intensity by about {mood['intensityScale']:.2f}; {mood['motionHint']}.")
    return "\n".join(parts)


def _apply_line_attrs(emotion: Any, intensity: Any, *, neutral_emotion: str | None, scale: float) -> tuple[Any, float]:
    new_emotion = emotion if isinstance(emotion, str) and emotion else "neutral"
    if new_emotion == "neutral" and neutral_emotion:
        new_emotion = neutral_emotion
    base = _clamp01(intensity, 0.5)
    new_intensity = round(max(MIN_INTENSITY, min(MAX_INTENSITY, base * scale)), 2)
    return new_emotion, new_intensity


def apply_mood_to_line(line: Any, mood: dict[str, Any]):
    """Skaluje intensywność i podmienia ``neutral`` na emocję nastroju (nowy obiekt ``Line``)."""
    emotion, intensity = _apply_line_attrs(
        getattr(line, "emotion", "neutral"),
        getattr(line, "intensity", 0.5),
        neutral_emotion=mood.get("neutralEmotion"),
        scale=float(mood.get("intensityScale", 1.0)),
    )
    if emotion == getattr(line, "emotion", None) and intensity == getattr(line, "intensity", None):
        return line
    try:
        return replace(line, emotion=emotion, intensity=intensity)
    except TypeError:  # pragma: no cover - obiekt nie-dataclass
        line.emotion = emotion
        line.intensity = intensity
        return line


def apply_mood_to_lines(lines: Iterable[Any], mood: dict[str, Any], *, max_lines: int | None = None) -> list[Any]:
    """Nakłada nastrój na listę linii i obcina ją do limitu długości nastroju."""
    cap = int(mood.get("maxLines", 3))
    if max_lines is not None:
        cap = max(1, min(cap, int(max_lines)))
    result: list[Any] = []
    for line in lines:
        if len(result) >= cap:
            break
        result.append(apply_mood_to_line(line, mood))
    return result


def mood_for_lines(state: dict[str, float], lines: Iterable[Any], *, max_lines: int | None = None) -> list[Any]:
    """Wygodny skrót: ``derive_mood`` + ``apply_mood_to_lines``."""
    return apply_mood_to_lines(lines, derive_mood(state), max_lines=max_lines)
