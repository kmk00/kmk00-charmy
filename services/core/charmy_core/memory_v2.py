"""Pamięć v2 (M2-07): wagi i wygaszanie, podobieństwo tekstów, progi konsolidacji.

Czyste funkcje bez zależności od SQLite — używane przez :class:`charmy_core.memory.MemoryStore`
(retrieval, konsolidacja nocna, otwarte wątki w autonomii) i łatwe do testowania.

Model wagi:
- każdy fakt/epizod ma zapisaną ``weight`` (siłę, domyślnie 1.0, maks. 1.5),
- dostęp (retrieval) wzmacnia wagę o ``ACCESS_REINFORCEMENT`` i zwiększa ``access_count``,
- konsolidacja nocna mnoży wagę przez ``decay_factor(dni_od_ostatniej_konsolidacji, half_life)``
  (po 45 dniach fakt ma połowę wagi, po 21 dniach epizod ma połowę wagi),
- retrieval liczy bieżącą wagę efektywną: ``weight × (0.35 + 0.65 × świeżość od ostatniego dotknięcia)``,
- słabe i mało ważne wpisy są wygaszane (fakt zamknięty z powodem ``decayed``, epizod usunięty);
  wpisy z ``importance ≥ PIN_IMPORTANCE`` są przypięte i nigdy nie są wygaszane przez decay.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .util import clamp, fold_text, safe_float

SCHEMA_VERSION = 2

FACT_HALF_LIFE_DAYS = 45.0
EPISODE_HALF_LIFE_DAYS = 21.0

PRUNE_WEIGHT = 0.2
PRUNE_FACT_IMPORTANCE = 0.5
PRUNE_EPISODE_IMPORTANCE = 0.4
PIN_IMPORTANCE = 0.7
ACCESS_REINFORCEMENT = 0.05
MAX_WEIGHT = 1.5
MIN_WEIGHT = 0.05

EPISODE_SIMILARITY = 0.75
LOOP_SIMILARITY = 0.7
LOOP_EXPIRE_AFTER_DAYS = 21.0
MAX_EPISODES = 300
CLOSED_FACT_RETENTION_DAYS = 180.0

LOOP_LOOKAHEAD_DAYS = 2
LOOP_MENTION_COOLDOWN_HOURS = 20.0

_SIM_STOPWORDS = {
    "the", "and", "you", "are", "for", "with", "that", "this", "have", "was", "what", "about", "your",
    "czy", "jak", "jest", "mam", "cos", "tak", "nie", "ale", "dla", "przy", "tym", "ten", "tego",
    "jestem", "masz", "mnie", "na", "do", "ze", "to", "co", "ja", "ty", "we", "wy", "on", "ona",
    "in", "on", "at", "of", "is", "it", "my", "me", "did", "oraz", "jego", "jej", "ich", "sie",
}


def decay_factor(days: float, half_life_days: float) -> float:
    """Mnożnik wygaszania po ``days`` dniach (1.0 dla 0, 0.5 po ``half_life_days``)."""
    try:
        days_f = float(days)
        half_f = float(half_life_days)
    except (TypeError, ValueError):
        return 1.0
    if days_f <= 0 or half_f <= 0:
        return 1.0
    return clamp(0.5 ** (days_f / half_f), 0.0, 1.0)


def effective_weight(weight: Any, *, age_days: float, half_life_days: float) -> float:
    """Bieżąca waga wpisu: zapisana ``weight`` × świeżość od ostatniego dotknięcia."""
    base = clamp(safe_float(weight, 1.0), MIN_WEIGHT, MAX_WEIGHT)
    freshness = 0.35 + 0.65 * decay_factor(age_days, half_life_days)
    return round(base * freshness, 4)


def reinforce_weight(weight: Any, delta: float = ACCESS_REINFORCEMENT) -> float:
    """Wzmacnia wagę przy dostępie (z ograniczeniem do ``MAX_WEIGHT``)."""
    base = clamp(safe_float(weight, 1.0), MIN_WEIGHT, MAX_WEIGHT)
    return round(min(MAX_WEIGHT, base + max(0.0, float(delta))), 4)


def content_tokens(text: Any) -> set[str]:
    """Zbiór znaczących tokenów (foldowane, bez stopwordów, długość ≥ 3)."""
    words = re.findall(r"\w+", fold_text(str(text or "")), flags=re.UNICODE)
    return {w for w in words if len(w) >= 3 and w not in _SIM_STOPWORDS}


def text_similarity(a: Any, b: Any) -> float:
    """Współczynnik Dice na znaczących tokenach (0..1) — do scalania epizodów i wątków.

    Dice (2·|A∩B| / (|A|+|B|)) lepiej wykrywa near-duplikaty, gdy jeden tekst jest krótszym
    wariantem drugiego (np. „Zapytać o egzamin z matematyki” vs „…jutro rano” → 0.75).
    """
    tokens_a = content_tokens(a)
    tokens_b = content_tokens(b)
    if not tokens_a or not tokens_b:
        return 0.0
    inter = len(tokens_a & tokens_b)
    return 2.0 * inter / (len(tokens_a) + len(tokens_b))


def should_prune(weight: Any, importance: Any, access_count: Any = 0, *, kind: str = "episode") -> bool:
    """Czy wpis jest tak słaby, że konsolidacja powinna go wygasić (fakt zamknąć, epizod usunąć)."""
    importance_f = clamp(safe_float(importance, 0.5), 0.0, 1.0)
    if importance_f >= PIN_IMPORTANCE:
        return False  # wpisy o wysokiej ważności są przypięte
    if kind == "fact" and int(safe_float(access_count, 0.0)) > 0:
        return False  # fakt, do którego wracaliśmy, nie jest wygaszany
    limit = PRUNE_FACT_IMPORTANCE if kind == "fact" else PRUNE_EPISODE_IMPORTANCE
    weight_f = clamp(safe_float(weight, 1.0), 0.0, MAX_WEIGHT)
    return weight_f < PRUNE_WEIGHT and importance_f < limit


def parse_iso(ts: Any) -> datetime | None:
    """Parsuje ISO 8601 do aware UTC (None dla śmieci)."""
    if not isinstance(ts, str) or not ts.strip():
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_due_date(value: Any) -> date | None:
    """Zwraca datę terminu z ``due_at`` (YYYY-MM-DD lub ISO); None gdy brak/niepoprawne."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def due_window(due_at: Any, today: date, lookahead_days: int = LOOP_LOOKAHEAD_DAYS) -> int | None:
    """Zwraca liczbę dni do terminu (ujemna = zaległy) albo None, gdy poza oknem/bez terminu."""
    due = parse_due_date(due_at)
    if due is None:
        return None
    days = (due - today).days
    return days if days <= max(0, int(lookahead_days)) else None


def overdue_days(due_at: Any, today: date) -> float | None:
    """Ile dni po terminie (0 gdy dziś, None bez terminu)."""
    due = parse_due_date(due_at)
    if due is None:
        return None
    delta = (today - due).days
    return float(delta) if delta > 0 else 0.0


def mention_cooldown_active(last_mentioned_at: Any, now: datetime, cooldown_hours: float = LOOP_MENTION_COOLDOWN_HOURS) -> bool:
    """Czy wątek był wspominany w oknie cooldownu (nie należy go nagabywać ponownie)."""
    last = parse_iso(last_mentioned_at)
    if last is None:
        return False
    elapsed = (now - last).total_seconds() / 3600.0
    return elapsed < max(0.0, float(cooldown_hours))


def plus_days(base: date | None, days: int) -> date:
    return (base or date.today()) + timedelta(days=int(days))
