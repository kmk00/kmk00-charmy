"""Pamięć companiona: SQLite (WAL) per companion + FTS5 + opcjonalne embeddingi.

Każdy companion ma osobną bazę ``<data>/companions/<id>/memory.db`` – zero
przepływu pamięci między postaciami. Retrieval miesza FTS5/LIKE, świeżość,
ważność i pewność; embeddingi (fastembed) są opcjonalne i degradowane łagodnie.
"""

from __future__ import annotations

import array
import contextlib
import json
import logging
import math
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .character_state import mood_summary
from .config import DEFAULT_STATE, Config
from .memory_v2 import (
    ACCESS_REINFORCEMENT,
    CLOSED_FACT_RETENTION_DAYS,
    EPISODE_HALF_LIFE_DAYS,
    EPISODE_SIMILARITY,
    FACT_HALF_LIFE_DAYS,
    LOOP_EXPIRE_AFTER_DAYS,
    LOOP_LOOKAHEAD_DAYS,
    LOOP_MENTION_COOLDOWN_HOURS,
    LOOP_SIMILARITY,
    MAX_EPISODES,
    MAX_WEIGHT,
    MIN_WEIGHT,
    SCHEMA_VERSION,
    decay_factor,
    due_window,
    effective_weight,
    mention_cooldown_active,
    overdue_days,
    parse_due_date,
    reinforce_weight,
    should_prune,
    text_similarity,
)
from .util import clamp, fold_text, safe_float, utc_now, utc_now_iso

logger = logging.getLogger("charmy.memory")

STATE_KEYS: tuple[str, ...] = tuple(DEFAULT_STATE.keys())

_FACT_EDITABLE = {"subject", "predicate", "value", "importance", "confidence"}
_EPISODE_EDITABLE = {"summary", "valence", "importance"}
_LOOP_EDITABLE = {"text", "due_at", "status"}
_LOOP_STATUSES = ("open", "done", "dropped", "expired")

_STOPWORDS = {
    "the", "and", "you", "are", "for", "with", "that", "this", "have", "was", "what", "about", "your",
    "czy", "jak", "sie", "jest", "mam", "cos", "tak", "nie", "ale", "dla", "przy", "tym", "ten", "tego",
    "jestem", "masz", "mnie", "mi", "na", "do", "ze", "to", "co", "ja", "ty", "we", "wy", "on", "ona",
    "in", "on", "at", "of", "to", "is", "it", "my", "me", "do", "did",
}


# --------------------------------------------------------------------- embedder
class OptionalEmbedder:
    """Opcjonalne embeddingi przez ``fastembed`` (import leniwy, błędy ignorowane)."""

    def __init__(self) -> None:
        self._tried = False
        self._model = None

    def _ensure(self) -> bool:
        if self._tried:
            return self._model is not None
        self._tried = True
        try:
            from fastembed import TextEmbedding  # type: ignore[import-not-found]

            self._model = TextEmbedding(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
            logger.info("Embeddingi: fastembed dostępny")
        except Exception:  # brak pakietu lub modelu – działamy bez embeddingów
            self._model = None
        return self._model is not None

    def embed(self, text: str) -> bytes | None:
        if not text or not self._ensure():
            return None
        try:
            vector = next(iter(self._model.embed([text])))
            values = [float(x) for x in vector]
            return array.array("f", values).tobytes()
        except Exception:
            return None

    @staticmethod
    def cosine(a: bytes | None, b: bytes | None) -> float | None:
        if not a or not b:
            return None
        try:
            va = array.array("f")
            va.frombytes(a)
            vb = array.array("f")
            vb.frombytes(b)
            if len(va) != len(vb) or not len(va):
                return None
            dot = sum(x * y for x, y in zip(va, vb))
            na = math.sqrt(sum(x * x for x in va))
            nb = math.sqrt(sum(y * y for y in vb))
            if na == 0 or nb == 0:
                return None
            return dot / (na * nb)
        except Exception:
            return None


# ------------------------------------------------------------------ extraction models
class ExtractedFact(BaseModel):
    model_config = ConfigDict(extra="ignore")
    subject: str = "user"
    predicate: str
    value: str
    importance: float = 0.5
    confidence: float = 0.8


class ExtractedEpisode(BaseModel):
    model_config = ConfigDict(extra="ignore")
    summary: str
    valence: float | None = None
    importance: float = 0.5


class ExtractedLoop(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str
    due_at: str | None = None


class MemoryExtraction(BaseModel):
    model_config = ConfigDict(extra="ignore")
    facts: list[ExtractedFact] = Field(default_factory=list)
    episodes: list[ExtractedEpisode] = Field(default_factory=list)
    state_delta: dict[str, float] = Field(default_factory=dict)
    open_loops: list[ExtractedLoop] = Field(default_factory=list)

    @field_validator("facts", "episodes", "open_loops", mode="before")
    @classmethod
    def _none_to_list(cls, value: Any) -> Any:
        return [] if value is None else value

    @field_validator("state_delta", mode="before")
    @classmethod
    def _clean_delta(cls, value: Any) -> dict[str, float]:
        if not isinstance(value, dict):
            return {}
        result: dict[str, float] = {}
        for key, raw in value.items():
            if key not in STATE_KEYS or isinstance(raw, bool):
                continue
            try:
                result[str(key)] = float(raw)
            except (TypeError, ValueError):
                continue
        return result


# ------------------------------------------------------------------------ helpers
def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _age_days(ts: str | None, now: datetime | None = None) -> float:
    dt = _parse_iso(ts)
    if dt is None:
        return 30.0
    now = now or utc_now()
    return max(0.0, (now - dt).total_seconds() / 86400.0)


def _local_today() -> str:
    return date.today().isoformat()


def _safe_due(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def _tokenize(query: str) -> list[str]:
    raw = re.findall(r"\w+", query or "", flags=re.UNICODE)
    tokens: list[str] = []
    seen: set[str] = set()
    for word in raw:
        folded = fold_text(word)
        if len(folded) < 2 or folded in _STOPWORDS or folded.isdigit():
            continue
        if folded not in seen:
            seen.add(folded)
            tokens.append(folded)
        if len(tokens) >= 12:
            break
    return tokens


def _token_in(token: str, hay_folded: str) -> bool:
    """Czy token (z prostym stemmingiem po polsku) występuje w znormalizowanym tekście."""
    if not token or not hay_folded:
        return False
    if token in hay_folded:
        return True
    if len(token) >= 5:
        prefix = token[: max(3, len(token) - 2)]
        if prefix in hay_folded:
            return True
    return False


def _raw_words(query: str) -> list[str]:
    words = [w.lower() for w in re.findall(r"\w+", query or "", flags=re.UNICODE)]
    return [w for w in dict.fromkeys(words) if len(w) >= 3 and fold_text(w) not in _STOPWORDS][:8]


def _col(row: sqlite3.Row, key: str, default: Any = None) -> Any:
    """Bezpieczny odczyt kolumny (starsze wiersze bez migracji dostają default)."""
    try:
        value = row[key]
    except (IndexError, KeyError):
        return default
    return default if value is None else value


def _fact_to_dict(row: sqlite3.Row, now: datetime | None = None) -> dict[str, Any]:
    now = now or utc_now()
    weight = float(_col(row, "weight", 1.0))
    last_touch = _col(row, "last_accessed") or row["created_at"]
    closed_reason = _col(row, "closed_reason")
    return {
        "id": row["id"],
        "subject": row["subject"],
        "predicate": row["predicate"],
        "value": row["value"],
        "importance": row["importance"],
        "confidence": row["confidence"],
        "valid_from": row["valid_from"],
        "valid_to": row["valid_to"],
        "created_at": row["created_at"],
        "weight": round(weight, 4),
        "effectiveWeight": effective_weight(weight, age_days=_age_days(last_touch, now), half_life_days=FACT_HALF_LIFE_DAYS),
        "access_count": int(_col(row, "access_count", 0)),
        "last_accessed": _col(row, "last_accessed"),
        "superseded_by": _col(row, "superseded_by"),
        "closed_reason": closed_reason or ("contradicted" if row["valid_to"] and closed_reason is None and _col(row, "superseded_by") else closed_reason),
    }


def _episode_to_dict(row: sqlite3.Row, now: datetime | None = None) -> dict[str, Any]:
    now = now or utc_now()
    weight = float(_col(row, "weight", 1.0))
    last_touch = _col(row, "last_accessed") or row["ts"]
    return {
        "id": row["id"],
        "ts": row["ts"],
        "summary": row["summary"],
        "valence": row["valence"],
        "importance": row["importance"],
        "weight": round(weight, 4),
        "effectiveWeight": effective_weight(weight, age_days=_age_days(last_touch, now), half_life_days=EPISODE_HALF_LIFE_DAYS),
        "access_count": int(_col(row, "access_count", 0)),
        "last_accessed": _col(row, "last_accessed"),
    }


def _loop_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "due_at": row["due_at"],
        "text": row["text"],
        "status": row["status"],
        "last_mentioned_at": _col(row, "last_mentioned_at"),
        "mention_count": int(_col(row, "mention_count", 0)),
    }


_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  summary TEXT,
  embedding BLOB
);
CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  turn_id TEXT,
  ts TEXT NOT NULL,
  role TEXT NOT NULL,
  user_text TEXT,
  lang TEXT,
  ja TEXT,
  gloss TEXT,
  emotion TEXT,
  motion TEXT,
  lines_json TEXT,
  audio_ref TEXT
);
CREATE INDEX IF NOT EXISTS idx_turns_session ON turns(session_id);
CREATE INDEX IF NOT EXISTS idx_turns_turn_id ON turns(turn_id);
CREATE TABLE IF NOT EXISTS facts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject TEXT NOT NULL,
  predicate TEXT NOT NULL,
  value TEXT NOT NULL,
  valid_from TEXT NOT NULL,
  valid_to TEXT,
  confidence REAL NOT NULL DEFAULT 0.8,
  importance REAL NOT NULL DEFAULT 0.5,
  source_turn INTEGER,
  created_at TEXT NOT NULL,
  weight REAL NOT NULL DEFAULT 1.0,
  access_count INTEGER NOT NULL DEFAULT 0,
  last_accessed TEXT,
  superseded_by INTEGER,
  closed_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_facts_active ON facts(subject, predicate, valid_to);
CREATE TABLE IF NOT EXISTS episodes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  summary TEXT NOT NULL,
  valence REAL,
  importance REAL NOT NULL DEFAULT 0.5,
  embedding BLOB,
  source_turns TEXT,
  weight REAL NOT NULL DEFAULT 1.0,
  access_count INTEGER NOT NULL DEFAULT 0,
  last_accessed TEXT
);
CREATE TABLE IF NOT EXISTS open_loops (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  due_at TEXT,
  text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  source_turn INTEGER,
  last_mentioned_at TEXT,
  mention_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS memory_meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""

# Migracja v1 → v2 (M2-07): kolumny wag, sprzeczności i wspomnień wątków.
_MIGRATION_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "facts": [
        ("weight", "REAL NOT NULL DEFAULT 1.0"),
        ("access_count", "INTEGER NOT NULL DEFAULT 0"),
        ("last_accessed", "TEXT"),
        ("superseded_by", "INTEGER"),
        ("closed_reason", "TEXT"),
    ],
    "episodes": [
        ("weight", "REAL NOT NULL DEFAULT 1.0"),
        ("access_count", "INTEGER NOT NULL DEFAULT 0"),
        ("last_accessed", "TEXT"),
    ],
    "open_loops": [
        ("last_mentioned_at", "TEXT"),
        ("mention_count", "INTEGER NOT NULL DEFAULT 0"),
    ],
}

_FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(
  subject, predicate, value, content='facts', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
CREATE VIRTUAL TABLE IF NOT EXISTS episodes_fts USING fts5(
  summary, content='episodes', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS facts_ai AFTER INSERT ON facts BEGIN
  INSERT INTO facts_fts(rowid, subject, predicate, value) VALUES (new.id, new.subject, new.predicate, new.value);
END;
CREATE TRIGGER IF NOT EXISTS facts_ad AFTER DELETE ON facts BEGIN
  INSERT INTO facts_fts(facts_fts, rowid, subject, predicate, value) VALUES ('delete', old.id, old.subject, old.predicate, old.value);
END;
CREATE TRIGGER IF NOT EXISTS facts_au AFTER UPDATE ON facts BEGIN
  INSERT INTO facts_fts(facts_fts, rowid, subject, predicate, value) VALUES ('delete', old.id, old.subject, old.predicate, old.value);
  INSERT INTO facts_fts(rowid, subject, predicate, value) VALUES (new.id, new.subject, new.predicate, new.value);
END;
CREATE TRIGGER IF NOT EXISTS episodes_ai AFTER INSERT ON episodes BEGIN
  INSERT INTO episodes_fts(rowid, summary) VALUES (new.id, new.summary);
END;
CREATE TRIGGER IF NOT EXISTS episodes_ad AFTER DELETE ON episodes BEGIN
  INSERT INTO episodes_fts(episodes_fts, rowid, summary) VALUES ('delete', old.id, old.summary);
END;
CREATE TRIGGER IF NOT EXISTS episodes_au AFTER UPDATE ON episodes BEGIN
  INSERT INTO episodes_fts(episodes_fts, rowid, summary) VALUES ('delete', old.id, old.summary);
  INSERT INTO episodes_fts(rowid, summary) VALUES (new.id, new.summary);
END;
"""


class MemoryStore:
    """Pamięć jednego companiona (własny plik SQLite)."""

    def __init__(
        self,
        path: Path,
        companion_id: str,
        *,
        embedder: OptionalEmbedder | None = None,
        session_id: str | None = None,
    ):
        self.path = path
        self.companion_id = companion_id
        self._embedder = embedder or OptionalEmbedder()
        self._fts = True
        path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self.session_id = session_id or f"s-{utc_now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
        self._ensure_session()

    # ------------------------------------------------------------------ sqlite
    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.create_function("fold_text", 1, lambda value: fold_text(str(value or "")))
        try:
            conn.execute("PRAGMA busy_timeout = 5000")
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn
            conn.commit()
        except BaseException:
            with contextlib.suppress(Exception):
                conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            previous_version = int(conn.execute("PRAGMA user_version").fetchone()[0] or 0)
            conn.executescript(_SCHEMA)
            self._migrate(conn)
            try:
                conn.executescript(_FTS_SCHEMA)
                if 0 < previous_version < SCHEMA_VERSION:
                    # migracja v1 → v2: przebuduj indeksy FTS (stare wiersze nie były w nich zaindeksowane,
                    # a triggery UPDATE/DELETE wymagają spójnego indeksu FTS5 z content='facts'/'episodes')
                    conn.execute("INSERT INTO facts_fts(facts_fts) VALUES ('rebuild')")
                    conn.execute("INSERT INTO episodes_fts(episodes_fts) VALUES ('rebuild')")
            except sqlite3.OperationalError as exc:  # pragma: no cover - rzadkie buildy bez FTS5
                logger.warning("FTS5 niedostępne (%s) – pamięć działa bez wyszukiwania pełnotekstowego", exc)
                self._fts = False
                conn.executescript(_SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @staticmethod
    def _migrate(conn: sqlite3.Connection) -> None:
        """Dokłada brakujące kolumny z wersji 1 (M2-07) — idempotentnie."""
        for table, columns in _MIGRATION_COLUMNS.items():
            existing = {str(r["name"]) for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            for name, definition in columns:
                if name not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def _ensure_session(self) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO sessions (id, started_at) VALUES (?, ?)",
                (self.session_id, utc_now_iso()),
            )

    def _fts_enabled(self, conn: sqlite3.Connection) -> bool:
        if not self._fts:
            return False
        try:
            conn.execute("SELECT 1 FROM facts_fts LIMIT 1").fetchall()
            return True
        except sqlite3.OperationalError:  # pragma: no cover
            self._fts = False
            return False

    # ------------------------------------------------------------------ state
    def get_state(self) -> dict[str, float]:
        state = dict(DEFAULT_STATE)
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM state").fetchall()
        for row in rows:
            if row["key"] in STATE_KEYS:
                state[row["key"]] = clamp(safe_float(row["value"], DEFAULT_STATE[row["key"]]), 0.0, 1.0)
        return {k: round(float(state[k]), 4) for k in STATE_KEYS}

    def update_state(self, delta: dict[str, float]) -> dict[str, float]:
        state = self.get_state()
        now = utc_now_iso()
        with self._connect() as conn:
            for key, raw in delta.items():
                if key not in STATE_KEYS or isinstance(raw, bool):
                    continue
                value = clamp(state[key] + safe_float(raw, 0.0), 0.0, 1.0)
                state[key] = value
                conn.execute(
                    "INSERT INTO state (key, value, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                    (key, f"{value:.4f}", now),
                )
        return {k: round(float(state[k]), 4) for k in STATE_KEYS}

    def reset_state(self) -> dict[str, float]:
        with self._connect() as conn:
            conn.execute("DELETE FROM state")
        return dict(DEFAULT_STATE)

    # ------------------------------------------------------------------ facts
    def add_fact(
        self,
        subject: str,
        predicate: str,
        value: str,
        *,
        importance: float = 0.5,
        confidence: float = 0.8,
        source_turn: int | None = None,
    ) -> dict[str, Any]:
        """Dodaje fakt z deduplikacją i rozwiązywaniem sprzeczności (M2-07).

        - ta sama wartość (bez względu na wielkość liter) → wzmocnienie pewności, ważności i wagi,
        - inna wartość dla tego samego ``subject`` + ``predicate`` → stary fakt zostaje zamknięty
          (``valid_to``, ``closed_reason='contradicted'``, ``superseded_by=<nowy id>``), nowy jest aktywny.
        """
        subject_n = " ".join(str(subject or "user").strip().lower().split()) or "user"
        predicate_n = " ".join(str(predicate or "").strip().lower().split())
        value_n = " ".join(str(value or "").strip().split())
        if not predicate_n or not value_n:
            raise ValueError("Fakt wymaga niepustego predicate i value.")
        importance_f = clamp(safe_float(importance, 0.5), 0.0, 1.0)
        confidence_f = clamp(safe_float(confidence, 0.8), 0.0, 1.0)
        now = utc_now_iso()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM facts WHERE subject = ? AND predicate = ? AND valid_to IS NULL ORDER BY id",
                (subject_n, predicate_n),
            ).fetchall()
            for row in rows:
                if fold_text(str(row["value"])).strip() == fold_text(value_n).strip():
                    new_conf = clamp(max(float(row["confidence"]), confidence_f) + 0.1, 0.0, 1.0)
                    new_imp = max(float(row["importance"]), importance_f)
                    new_weight = reinforce_weight(row["weight"], ACCESS_REINFORCEMENT)
                    conn.execute(
                        "UPDATE facts SET confidence = ?, importance = ?, weight = ?, access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                        (new_conf, new_imp, new_weight, now, row["id"]),
                    )
                    return {"id": int(row["id"]), "status": "deduped", "closed": [], "supersedes": []}
            closed: list[int] = []
            supersedes: list[dict[str, Any]] = []
            for row in rows:
                conn.execute(
                    "UPDATE facts SET valid_to = ?, closed_reason = 'contradicted' WHERE id = ?",
                    (now, row["id"]),
                )
                closed.append(int(row["id"]))
                supersedes.append(
                    {"id": int(row["id"]), "predicate": row["predicate"], "value": row["value"], "importance": row["importance"]}
                )
            cur = conn.execute(
                "INSERT INTO facts (subject, predicate, value, valid_from, valid_to, confidence, importance, source_turn, created_at, weight) "
                "VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, 1.0)",
                (subject_n, predicate_n, value_n, now, confidence_f, importance_f, source_turn, now),
            )
            new_id = int(cur.lastrowid)
            for old_id in closed:
                conn.execute("UPDATE facts SET superseded_by = ? WHERE id = ?", (new_id, old_id))
            return {"id": new_id, "status": "replaced" if closed else "added", "closed": closed, "supersedes": supersedes}

    def list_facts(self, include_closed: bool = True) -> list[dict[str, Any]]:
        query = "SELECT * FROM facts"
        if not include_closed:
            query += " WHERE valid_to IS NULL"
        query += " ORDER BY id"
        with self._connect() as conn:
            return [_fact_to_dict(r) for r in conn.execute(query).fetchall()]

    def _match_fact_ids(self, conn: sqlite3.Connection, tokens: list[str], raw_words: list[str]) -> tuple[set[int], set[int]]:
        fts_ids: set[int] = set()
        like_ids: set[int] = set()
        if tokens and self._fts_enabled(conn):
            fts_query = " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)
            try:
                rows = conn.execute(
                    "SELECT f.id FROM facts_fts JOIN facts f ON f.id = facts_fts.rowid "
                    "WHERE facts_fts MATCH ? AND f.valid_to IS NULL",
                    (fts_query,),
                ).fetchall()
                fts_ids = {int(r["id"]) for r in rows}
            except sqlite3.OperationalError:
                fts_ids = set()
        for word in raw_words:
            pattern = f"%{fold_text(word)}%"
            rows = conn.execute(
                "SELECT id FROM facts WHERE valid_to IS NULL AND ("
                "fold_text(subject) LIKE ? OR fold_text(predicate) LIKE ? OR fold_text(value) LIKE ?)",
                (pattern, pattern, pattern),
            ).fetchall()
            like_ids.update(int(r["id"]) for r in rows)
        return fts_ids, like_ids

    def _match_episode_ids(self, conn: sqlite3.Connection, tokens: list[str], raw_words: list[str]) -> tuple[set[int], set[int]]:
        fts_ids: set[int] = set()
        like_ids: set[int] = set()
        if tokens and self._fts_enabled(conn):
            fts_query = " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)
            try:
                rows = conn.execute(
                    "SELECT e.id FROM episodes_fts JOIN episodes e ON e.id = episodes_fts.rowid WHERE episodes_fts MATCH ?",
                    (fts_query,),
                ).fetchall()
                fts_ids = {int(r["id"]) for r in rows}
            except sqlite3.OperationalError:
                fts_ids = set()
        for word in raw_words:
            rows = conn.execute("SELECT id FROM episodes WHERE fold_text(summary) LIKE ?", (f"%{fold_text(word)}%",)).fetchall()
            like_ids.update(int(r["id"]) for r in rows)
        return fts_ids, like_ids

    def retrieve(
        self,
        query: str,
        *,
        limit_facts: int = 8,
        limit_episodes: int = 4,
        limit_loops: int = 5,
        reinforce: bool = True,
    ) -> dict[str, Any]:
        """Retrieval: FTS5 + LIKE + wagi/świeżość + ważność (+ embeddingi gdy dostępne).

        Domyślnie wzmacnia zwrócone fakty/epizody (``reinforce=False`` daje czysty odczyt).
        """
        tokens = _tokenize(query)
        raw_words = _raw_words(query)
        now = utc_now()
        token_set = set(tokens)

        with self._connect() as conn:
            # --- fakty
            profile_rows = conn.execute(
                "SELECT * FROM facts WHERE valid_to IS NULL AND subject = 'user' "
                "ORDER BY importance DESC, created_at DESC, id DESC LIMIT 5"
            ).fetchall()
            fts_ids, like_ids = self._match_fact_ids(conn, tokens, raw_words)
            candidate_ids = fts_ids | like_ids
            fact_scored: list[tuple[float, dict[str, Any]]] = []
            if candidate_ids:
                placeholders = ",".join("?" for _ in candidate_ids)
                rows = conn.execute(
                    f"SELECT * FROM facts WHERE id IN ({placeholders}) AND valid_to IS NULL", tuple(candidate_ids)
                ).fetchall()
                for row in rows:
                    hay = fold_text(f"{row['subject']} {row['predicate']} {row['value']}")
                    overlap = sum(1 for t in token_set if _token_in(t, hay)) / max(1, len(token_set))
                    sim = max(1.0 if int(row["id"]) in fts_ids else 0.0, overlap)
                    if sim <= 0:
                        continue
                    recency = math.exp(-_age_days(row["created_at"], now) / FACT_HALF_LIFE_DAYS)
                    eff = effective_weight(
                        row["weight"],
                        age_days=_age_days(row["last_accessed"] or row["created_at"], now),
                        half_life_days=FACT_HALF_LIFE_DAYS,
                    )
                    score = (
                        0.42 * sim
                        + 0.23 * (eff / MAX_WEIGHT)
                        + 0.15 * float(row["importance"])
                        + 0.10 * float(row["confidence"])
                        + 0.10 * recency
                    )
                    fact_scored.append((score, _fact_to_dict(row, now)))
            fact_scored.sort(key=lambda pair: pair[0], reverse=True)
            facts: list[dict[str, Any]] = []
            seen_fact_ids: set[int] = set()
            for row in profile_rows:
                facts.append(_fact_to_dict(row, now))
                seen_fact_ids.add(int(row["id"]))
                if len(facts) >= limit_facts:
                    break
            for _, fact in fact_scored:
                if len(facts) >= limit_facts:
                    break
                if int(fact["id"]) not in seen_fact_ids:
                    facts.append(fact)
                    seen_fact_ids.add(int(fact["id"]))
            # Wzmacniamy wszystkie zwrócone fakty, które zostały wybrane przez dopasowanie
            # (także te, które trafiły już w stałym bloku profilu użytkownika).
            matched_fact_ids: set[int] = {int(fact["id"]) for _, fact in fact_scored if int(fact["id"]) in seen_fact_ids}

            # --- epizody
            query_embedding = self._embedder.embed(query) if query else None
            e_fts, e_like = self._match_episode_ids(conn, tokens, raw_words)
            e_ids = e_fts | e_like
            episode_rows: list[sqlite3.Row] = []
            if e_ids:
                placeholders = ",".join("?" for _ in e_ids)
                episode_rows = conn.execute(
                    f"SELECT * FROM episodes WHERE id IN ({placeholders})", tuple(e_ids)
                ).fetchall()
            elif query_embedding is not None:
                # bez dopasowania leksykalnego sprawdź semantyczne podobieństwo (top 50 ostatnich)
                episode_rows = conn.execute("SELECT * FROM episodes ORDER BY id DESC LIMIT 50").fetchall()
            ep_scored: list[tuple[float, dict[str, Any]]] = []
            for row in episode_rows:
                summary_folded = fold_text(str(row["summary"]))
                overlap = sum(1 for t in token_set if _token_in(t, summary_folded)) / max(1, len(token_set))
                sim = max(0.6 if int(row["id"]) in e_fts else 0.0, overlap)
                if query_embedding is not None and row["embedding"] is not None:
                    cos = OptionalEmbedder.cosine(query_embedding, row["embedding"])
                    if cos is not None:
                        sim = max(sim, (cos + 1.0) / 2.0 if cos < 0.5 else cos)
                if sim <= 0:
                    continue
                recency = math.exp(-_age_days(row["ts"], now) / EPISODE_HALF_LIFE_DAYS)
                eff = effective_weight(
                    row["weight"],
                    age_days=_age_days(row["last_accessed"] or row["ts"], now),
                    half_life_days=EPISODE_HALF_LIFE_DAYS,
                )
                score = 0.46 * sim + 0.24 * (eff / MAX_WEIGHT) + 0.18 * float(row["importance"]) + 0.12 * recency
                ep_scored.append((score, _episode_to_dict(row, now)))
            ep_scored.sort(key=lambda pair: pair[0], reverse=True)
            episodes = [item for _, item in ep_scored[:limit_episodes]]

            # --- otwarte wątki (zaległe albo pasujące do zapytania)
            today = _local_today()
            loop_rows = conn.execute(
                "SELECT * FROM open_loops WHERE status = 'open' ORDER BY "
                "CASE WHEN due_at IS NOT NULL THEN 0 ELSE 1 END, due_at, id"
            ).fetchall()
            loops: list[dict[str, Any]] = []
            due_loops: list[dict[str, Any]] = []
            for row in loop_rows:
                loop = _loop_to_dict(row)
                due = row["due_at"]
                overdue = bool(due and str(due)[:10] <= today)
                text_folded = fold_text(str(row["text"]))
                matches = any(_token_in(t, text_folded) for t in token_set)
                if overdue:
                    due_loops.append(loop)
                elif matches:
                    loops.append(loop)
            loops = (due_loops + loops)[:limit_loops]

            # M2-07: wzmocnienie pamięci, po którą sięgnięto (waga rośnie, licznik dostępu ++).
            if reinforce:
                now_iso = now.isoformat(timespec="seconds")
                for fact in facts:
                    # Wzmacniamy tylko fakty wybrane przez dopasowanie (nie stały blok profilu użytkownika).
                    if int(fact["id"]) not in matched_fact_ids:
                        continue
                    conn.execute(
                        "UPDATE facts SET weight = ?, access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                        (reinforce_weight(fact["weight"]), now_iso, fact["id"]),
                    )
                    fact["weight"] = reinforce_weight(fact["weight"])
                    fact["access_count"] = int(fact["access_count"]) + 1
                    fact["last_accessed"] = now_iso
                for episode in episodes:
                    conn.execute(
                        "UPDATE episodes SET weight = ?, access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                        (reinforce_weight(episode["weight"]), now_iso, episode["id"]),
                    )
                    episode["weight"] = reinforce_weight(episode["weight"])
                    episode["access_count"] = int(episode["access_count"]) + 1
                    episode["last_accessed"] = now_iso

        return {"facts": facts, "episodes": episodes, "loops": loops}

    # ---------------------------------------------------------------- episodes
    def add_episode(
        self,
        summary: str,
        *,
        valence: float | None = None,
        importance: float = 0.5,
        source_turns: str | None = None,
    ) -> dict[str, Any]:
        summary_n = " ".join(str(summary or "").split())
        if not summary_n:
            raise ValueError("Epizod wymaga niepustego summary.")
        now = utc_now_iso()
        importance_f = clamp(safe_float(importance, 0.5), 0.0, 1.0)
        valence_f: float | None = None
        if valence is not None and not isinstance(valence, bool):
            try:
                valence_f = clamp(float(valence), -1.0, 1.0)
            except (TypeError, ValueError):
                valence_f = None
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM episodes WHERE lower(summary) = lower(?) ORDER BY id DESC LIMIT 1", (summary_n,)
            ).fetchone()
            if existing is not None:
                old_row = conn.execute("SELECT weight FROM episodes WHERE id = ?", (existing["id"],)).fetchone()
                conn.execute(
                    "UPDATE episodes SET ts = ?, valence = COALESCE(?, valence), importance = MAX(importance, ?), "
                    "weight = ?, access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                    (
                        now,
                        valence_f,
                        importance_f,
                        reinforce_weight(old_row["weight"] if old_row else 1.0, ACCESS_REINFORCEMENT),
                        now,
                        existing["id"],
                    ),
                )
                return {"id": int(existing["id"]), "status": "deduped"}
            embedding = self._embedder.embed(summary_n)
            cur = conn.execute(
                "INSERT INTO episodes (ts, summary, valence, importance, embedding, source_turns) VALUES (?, ?, ?, ?, ?, ?)",
                (now, summary_n, valence_f, importance_f, embedding, source_turns),
            )
            return {"id": int(cur.lastrowid), "status": "added"}

    def list_episodes(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [_episode_to_dict(r) for r in conn.execute("SELECT * FROM episodes ORDER BY id").fetchall()]

    # ------------------------------------------------------------- open loops
    def add_loop(self, text: str, *, due_at: str | None = None, source_turn: int | None = None) -> dict[str, Any]:
        text_n = " ".join(str(text or "").split())
        if not text_n:
            raise ValueError("Otwarty wątek wymaga niepustego tekstu.")
        due = _safe_due(due_at)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM open_loops WHERE status = 'open' AND lower(text) = lower(?) ORDER BY id DESC LIMIT 1",
                (text_n,),
            ).fetchone()
            if existing is not None:
                if due is not None:
                    conn.execute("UPDATE open_loops SET due_at = COALESCE(due_at, ?) WHERE id = ?", (due, existing["id"]))
                return {"id": int(existing["id"]), "status": "deduped"}
            cur = conn.execute(
                "INSERT INTO open_loops (created_at, due_at, text, status, source_turn) VALUES (?, ?, ?, 'open', ?)",
                (utc_now_iso(), due, text_n, source_turn),
            )
            return {"id": int(cur.lastrowid), "status": "added"}

    def list_loops(self, status: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM open_loops"
        params: tuple[Any, ...] = ()
        if status is not None:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY id"
        with self._connect() as conn:
            return [_loop_to_dict(r) for r in conn.execute(query, params).fetchall()]

    def get_overdue_loops(self, today: str | None = None) -> list[dict[str, Any]]:
        today = today or _local_today()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM open_loops WHERE status = 'open' AND due_at IS NOT NULL AND substr(due_at, 1, 10) <= ? "
                "ORDER BY due_at, id",
                (today,),
            ).fetchall()
        return [_loop_to_dict(r) for r in rows]

    def get_due_loops(
        self,
        today: str | None = None,
        *,
        now: datetime | None = None,
        lookahead_days: int = LOOP_LOOKAHEAD_DAYS,
        mention_cooldown_hours: float = LOOP_MENTION_COOLDOWN_HOURS,
    ) -> list[dict[str, Any]]:
        """Otwarte wątki z terminem do ``lookahead_days`` (zaległe i nadchodzące) do autonomii.

        Pomija wątki wspomniane w ostatnich ``mention_cooldown_hours`` godzinach (M2-07: bez nagabywania).
        Każdy wpis ma ``daysUntilDue`` (ujemne = po terminie, 0 = dziś).
        """
        try:
            today_d = date.fromisoformat(str(today)[:10]) if today else date.today()
        except ValueError:
            today_d = date.today()
        now_dt = now or utc_now()
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM open_loops WHERE status = 'open' AND due_at IS NOT NULL ORDER BY due_at, id"
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            days = due_window(row["due_at"], today_d, lookahead_days)
            if days is None:
                continue
            if mention_cooldown_active(row["last_mentioned_at"], now_dt, mention_cooldown_hours):
                continue
            loop = _loop_to_dict(row)
            loop["daysUntilDue"] = days
            result.append(loop)
        return result

    def mark_loops_mentioned(self, loop_ids: list[Any], *, now: datetime | None = None) -> int:
        """Oznacza wątki jako wspomniane w autonomii (cooldown + licznik wspomnień)."""
        ids: list[int] = []
        for raw in loop_ids or []:
            if isinstance(raw, bool):
                continue
            if isinstance(raw, int):
                ids.append(raw)
            elif isinstance(raw, str) and raw.strip().isdigit():
                ids.append(int(raw.strip()))
        if not ids:
            return 0
        now_dt = now or utc_now()
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
        now_iso = now_dt.astimezone(timezone.utc).isoformat(timespec="seconds")
        placeholders = ",".join("?" for _ in ids)
        with self._connect() as conn:
            cur = conn.execute(
                f"UPDATE open_loops SET last_mentioned_at = ?, mention_count = mention_count + 1 "
                f"WHERE id IN ({placeholders}) AND status = 'open'",
                (now_iso, *ids),
            )
            return int(cur.rowcount or 0)

    # ------------------------------------------------------ memory v2 (M2-07)
    @staticmethod
    def _meta_get(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
        row = conn.execute("SELECT value FROM memory_meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row is not None and row["value"] is not None else default

    @staticmethod
    def _meta_set(conn: sqlite3.Connection, key: str, value: str) -> None:
        conn.execute(
            "INSERT INTO memory_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    @classmethod
    def _read_meta(cls, conn: sqlite3.Connection) -> dict[str, Any]:
        last_report: Any = None
        raw_report = cls._meta_get(conn, "last_report")
        if raw_report:
            with contextlib.suppress(ValueError, TypeError):
                last_report = json.loads(raw_report)
        return {
            "lastConsolidation": cls._meta_get(conn, "last_consolidation"),
            "lastDecayAt": cls._meta_get(conn, "last_decay_at"),
            "consolidationCount": int(safe_float(cls._meta_get(conn, "consolidation_count"), 0.0)),
            "lastReport": last_report,
        }

    def get_meta(self) -> dict[str, Any]:
        """Metadane pamięci v2 (ostatnia konsolidacja, licznik, raport)."""
        with self._connect() as conn:
            return self._read_meta(conn)

    def fact_history(self, subject: str, predicate: str) -> list[dict[str, Any]]:
        """Pełna historia faktów dla ``subject`` + ``predicate`` (aktywny + zamknięte, od najstarszego)."""
        subject_n = " ".join(str(subject or "user").strip().lower().split()) or "user"
        predicate_n = " ".join(str(predicate or "").strip().lower().split())
        now = utc_now()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM facts WHERE subject = ? AND predicate = ? ORDER BY id", (subject_n, predicate_n)
            ).fetchall()
        return [_fact_to_dict(row, now) for row in rows]

    def contradiction_history(self, limit: int = 20) -> list[dict[str, Any]]:
        """Łańcuchy sprzeczności: dla każdego zestawu (subject, predicate) aktywny fakt + zastąpione."""
        now = utc_now()
        with self._connect() as conn:
            closed = conn.execute(
                "SELECT * FROM facts WHERE closed_reason = 'contradicted' OR superseded_by IS NOT NULL ORDER BY id"
            ).fetchall()
            active_rows = conn.execute("SELECT * FROM facts WHERE valid_to IS NULL").fetchall()
        groups: dict[tuple[str, str], dict[str, Any]] = {}
        for row in closed:
            key = (str(row["subject"]), str(row["predicate"]))
            group = groups.setdefault(key, {"subject": key[0], "predicate": key[1], "active": None, "previous": []})
            group["previous"].append(_fact_to_dict(row, now))
        for row in active_rows:
            key = (str(row["subject"]), str(row["predicate"]))
            if key in groups:
                groups[key]["active"] = _fact_to_dict(row, now)
        result: list[dict[str, Any]] = []
        for group in groups.values():
            group["previous"].sort(key=lambda f: int(f["id"]), reverse=True)
            group["count"] = len(group["previous"])
            result.append(group)
        result.sort(key=lambda g: max((int(f["id"]) for f in g["previous"]), default=0), reverse=True)
        return result[:limit]

    def consolidate(self, now: datetime | None = None) -> dict[str, Any]:
        """Konsolidacja pamięci (M2-07) — wygaszanie, sprzątanie, scalanie.

        * wygaszanie wag: fakty × 0.5^(dni/45), epizody × 0.5^(dni/21) — dni od ostatniej konsolidacji,
        * wygaszone słabe wpisy: fakt (ważność < 0.5, waga < 0.2, nigdy nie odczytany) → zamknięty
          (``closed_reason='decayed'``), epizod (ważność < 0.4, waga < 0.2) → usunięty; wpisy o ważności ≥ 0.7 przypięte,
        * scalanie podobnych epizodów (Dice ≥ 0.75) i otwartych wątków (≥ 0.7),
        * wygaszanie zaległych otwartych wątków (po terminie > 21 dni → status ``expired``),
        * limit 300 epizodów (najsłabsze usuwane), czyszczenie faktów zamkniętych sprzed 180 dni.
        """
        now_dt = now or utc_now()
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
        now_dt = now_dt.astimezone(timezone.utc)
        now_iso = now_dt.isoformat(timespec="seconds")
        today = now_dt.astimezone().date()
        report: dict[str, Any] = {
            "at": now_iso,
            "elapsedDays": 0.0,
            "decayed": {"facts": 0, "episodes": 0},
            "pruned": {"facts": 0, "episodes": 0, "purgedFacts": 0, "cappedEpisodes": 0},
            "mergedEpisodes": 0,
            "dedupedLoops": 0,
            "expiredLoops": 0,
            "remaining": {},
        }
        with self._connect() as conn:
            last_dt = _parse_iso(self._meta_get(conn, "last_decay_at"))
            elapsed = max(0.0, (now_dt - last_dt).total_seconds() / 86400.0) if last_dt is not None else 0.0
            elapsed = min(elapsed, 365.0)
            report["elapsedDays"] = round(elapsed, 4)

            # 1) wygaszanie wag
            if elapsed > 0:
                plan = [
                    ("facts", decay_factor(elapsed, FACT_HALF_LIFE_DAYS), "WHERE valid_to IS NULL"),
                    ("episodes", decay_factor(elapsed, EPISODE_HALF_LIFE_DAYS), ""),
                ]
                for table, factor, where in plan:
                    rows = conn.execute(f"SELECT id, weight FROM {table} {where}").fetchall()
                    for row in rows:
                        old_w = float(row["weight"])
                        new_w = max(MIN_WEIGHT, round(old_w * factor, 4))
                        # pomijamy mikroskopijne zmiany (poniżej połowy precyzji zapisu 4 miejsc) — ponowna
                        # konsolidacja chwilę po poprzedniej nie „wygasza” niczego pozornie
                        if abs(new_w - old_w) >= 0.0005:
                            conn.execute(f"UPDATE {table} SET weight = ? WHERE id = ?", (new_w, row["id"]))
                            report["decayed"]["facts" if table == "facts" else "episodes"] += 1

            # 2) wygaszanie słabych wpisów
            for row in conn.execute("SELECT id, weight, importance, access_count FROM facts WHERE valid_to IS NULL").fetchall():
                if should_prune(row["weight"], row["importance"], row["access_count"], kind="fact"):
                    conn.execute(
                        "UPDATE facts SET valid_to = ?, closed_reason = 'decayed' WHERE id = ?", (now_iso, row["id"])
                    )
                    report["pruned"]["facts"] += 1
            for row in conn.execute("SELECT id, weight, importance FROM episodes").fetchall():
                if should_prune(row["weight"], row["importance"], 0, kind="episode"):
                    conn.execute("DELETE FROM episodes WHERE id = ?", (row["id"],))
                    report["pruned"]["episodes"] += 1
            cutoff = (now_dt - timedelta(days=CLOSED_FACT_RETENTION_DAYS)).isoformat(timespec="seconds")
            cur = conn.execute("DELETE FROM facts WHERE valid_to IS NOT NULL AND valid_to < ?", (cutoff,))
            report["pruned"]["purgedFacts"] = max(0, int(cur.rowcount or 0))

            # 3) scalanie podobnych epizodów (starszy wchłania nowszy)
            kept: list[sqlite3.Row] = []
            for row in conn.execute("SELECT * FROM episodes ORDER BY id").fetchall():
                target = next(
                    (prev for prev in kept if text_similarity(prev["summary"], row["summary"]) >= EPISODE_SIMILARITY),
                    None,
                )
                if target is None:
                    kept.append(row)
                    continue
                new_importance = max(float(target["importance"]), float(row["importance"]))
                new_valence = row["valence"] if row["valence"] is not None else target["valence"]
                new_weight = min(MAX_WEIGHT, max(float(target["weight"]), float(row["weight"])))
                new_count = int(_col(target, "access_count", 0)) + int(_col(row, "access_count", 0))
                new_ts = max(str(target["ts"]), str(row["ts"]))
                lasts = [v for v in (_col(target, "last_accessed"), _col(row, "last_accessed")) if v]
                new_last = max(lasts) if lasts else None
                conn.execute(
                    "UPDATE episodes SET ts = ?, valence = ?, importance = ?, weight = ?, access_count = ?, last_accessed = ? WHERE id = ?",
                    (new_ts, new_valence, new_importance, new_weight, new_count, new_last, target["id"]),
                )
                conn.execute("DELETE FROM episodes WHERE id = ?", (row["id"],))
                report["mergedEpisodes"] += 1
                refreshed = conn.execute("SELECT * FROM episodes WHERE id = ?", (target["id"],)).fetchone()
                kept = [refreshed if int(r["id"]) == int(target["id"]) else r for r in kept]

            # 4) limit liczby epizodów
            total_e = int(conn.execute("SELECT COUNT(*) AS c FROM episodes").fetchone()["c"])
            if total_e > MAX_EPISODES:
                excess = total_e - MAX_EPISODES
                victims = conn.execute(
                    "SELECT id FROM episodes WHERE importance < 0.7 ORDER BY weight ASC, importance ASC, id ASC LIMIT ?",
                    (excess,),
                ).fetchall()
                for victim in victims:
                    conn.execute("DELETE FROM episodes WHERE id = ?", (victim["id"],))
                    report["pruned"]["cappedEpisodes"] += 1

            # 5) scalanie podobnych otwartych wątków + wygaszanie zaległych
            kept_loops: list[sqlite3.Row] = []
            for row in conn.execute("SELECT * FROM open_loops WHERE status = 'open' ORDER BY id").fetchall():
                target = next(
                    (prev for prev in kept_loops if text_similarity(prev["text"], row["text"]) >= LOOP_SIMILARITY),
                    None,
                )
                if target is None:
                    kept_loops.append(row)
                    continue
                dues = sorted(d for d in (target["due_at"], row["due_at"]) if d)
                new_due = dues[0] if dues else None
                lasts = [v for v in (_col(target, "last_mentioned_at"), _col(row, "last_mentioned_at")) if v]
                new_last = max(lasts) if lasts else None
                conn.execute(
                    "UPDATE open_loops SET due_at = ?, mention_count = mention_count + ?, last_mentioned_at = ? WHERE id = ?",
                    (new_due, int(_col(row, "mention_count", 0)), new_last, target["id"]),
                )
                conn.execute("DELETE FROM open_loops WHERE id = ?", (row["id"],))
                report["dedupedLoops"] += 1
                refreshed = conn.execute("SELECT * FROM open_loops WHERE id = ?", (target["id"],)).fetchone()
                kept_loops = [refreshed if int(r["id"]) == int(target["id"]) else r for r in kept_loops]
            for row in conn.execute("SELECT id, due_at FROM open_loops WHERE status = 'open' AND due_at IS NOT NULL").fetchall():
                age = overdue_days(row["due_at"], today)
                if age is not None and age > LOOP_EXPIRE_AFTER_DAYS:
                    conn.execute("UPDATE open_loops SET status = 'expired' WHERE id = ?", (row["id"],))
                    report["expiredLoops"] += 1

            report["remaining"] = {
                "factsActive": int(conn.execute("SELECT COUNT(*) AS c FROM facts WHERE valid_to IS NULL").fetchone()["c"]),
                "factsTotal": int(conn.execute("SELECT COUNT(*) AS c FROM facts").fetchone()["c"]),
                "episodes": int(conn.execute("SELECT COUNT(*) AS c FROM episodes").fetchone()["c"]),
                "loopsOpen": int(conn.execute("SELECT COUNT(*) AS c FROM open_loops WHERE status = 'open'").fetchone()["c"]),
            }
            self._meta_set(conn, "last_decay_at", now_iso)
            self._meta_set(conn, "last_consolidation", now_iso)
            prev_count = int(safe_float(self._meta_get(conn, "consolidation_count"), 0.0))
            self._meta_set(conn, "consolidation_count", str(prev_count + 1))
            self._meta_set(conn, "last_report", json.dumps(report, ensure_ascii=False))
        logger.info(
            "Konsolidacja pamięci %s: wygaszono fakty=%d epizody=%d, scalono epizody=%d, wątki=%d (wygasłe %d), zostało %s",
            self.companion_id,
            report["decayed"]["facts"],
            report["decayed"]["episodes"],
            report["mergedEpisodes"],
            report["dedupedLoops"],
            report["expiredLoops"],
            report["remaining"],
        )
        return report

    # -------------------------------------------------------------- snapshot
    def get_snapshot(self) -> dict[str, Any]:
        """Kształt ``memory.snapshot`` z CONTRACT §3.3 (pełna lista wpisów + wagi, nastrój, konsolidacja)."""
        now = utc_now()
        with self._connect() as conn:
            fact_rows = conn.execute("SELECT * FROM facts ORDER BY id").fetchall()
            episode_rows = conn.execute("SELECT * FROM episodes ORDER BY id").fetchall()
            loop_rows = conn.execute("SELECT * FROM open_loops ORDER BY id").fetchall()
            meta = self._read_meta(conn)
        facts = [_fact_to_dict(r, now) for r in fact_rows]
        episodes = [_episode_to_dict(r, now) for r in episode_rows]
        loops = [_loop_to_dict(r) for r in loop_rows]
        state = self.get_state()
        return {
            "companionId": self.companion_id,
            "facts": facts,
            "episodes": episodes,
            "loops": loops,
            "state": state,
            "mood": mood_summary(state),
            "consolidation": meta,
            "contradictions": self.contradiction_history(),
        }

    # --------------------------------------------------------- delete / edit
    def _table_for(self, kind: str) -> str:
        mapping = {"fact": "facts", "episode": "episodes", "loop": "open_loops"}
        if kind not in mapping:
            raise ValueError("kind musi być jednym z: fact, episode, loop")
        return mapping[kind]

    def delete(self, kind: str, entry_id: int) -> bool:
        table = self._table_for(kind)
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (entry_id,))
            return cur.rowcount > 0

    def edit(self, kind: str, entry_id: int, patch: dict[str, Any]) -> dict[str, Any]:
        table = self._table_for(kind)
        if not isinstance(patch, dict) or not patch:
            raise ValueError("patch musi być niepustym obiektem")
        allowed = {"fact": _FACT_EDITABLE, "episode": _EPISODE_EDITABLE, "loop": _LOOP_EDITABLE}[kind]
        unknown = set(patch) - allowed
        if unknown:
            raise ValueError(f"Pola nieedytowalne dla {kind}: {', '.join(sorted(unknown))}")
        updates: dict[str, Any] = {}
        for key, raw in patch.items():
            if kind == "fact":
                if key in {"subject", "predicate", "value"}:
                    if not isinstance(raw, str) or not raw.strip():
                        raise ValueError(f"Pole '{key}' musi być niepustym tekstem")
                    updates[key] = " ".join(raw.strip().split())
                else:
                    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not (0.0 <= float(raw) <= 1.0):
                        raise ValueError(f"Pole '{key}' musi być liczbą 0..1")
                    updates[key] = float(raw)
            elif kind == "episode":
                if key == "summary":
                    if not isinstance(raw, str) or not raw.strip():
                        raise ValueError("Pole 'summary' musi być niepustym tekstem")
                    updates[key] = " ".join(raw.strip().split())
                elif key == "valence":
                    if raw is None:
                        updates[key] = None
                    elif isinstance(raw, bool) or not isinstance(raw, (int, float)) or not (-1.0 <= float(raw) <= 1.0):
                        raise ValueError("Pole 'valence' musi być liczbą -1..1 lub null")
                    else:
                        updates[key] = float(raw)
                else:
                    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not (0.0 <= float(raw) <= 1.0):
                        raise ValueError("Pole 'importance' musi być liczbą 0..1")
                    updates[key] = float(raw)
            else:  # loop
                if key == "text":
                    if not isinstance(raw, str) or not raw.strip():
                        raise ValueError("Pole 'text' musi być niepustym tekstem")
                    updates[key] = " ".join(raw.strip().split())
                elif key == "due_at":
                    updates[key] = _safe_due(raw)
                elif key == "status":
                    if raw not in _LOOP_STATUSES:
                        raise ValueError("Pole 'status' musi być jednym z: open, done, dropped, expired")
                    updates[key] = raw
        with self._connect() as conn:
            exists = conn.execute(f"SELECT id FROM {table} WHERE id = ?", (entry_id,)).fetchone()
            if exists is None:
                raise KeyError(entry_id)
            set_clause = ", ".join(f"{key} = ?" for key in updates)
            conn.execute(f"UPDATE {table} SET {set_clause} WHERE id = ?", (*updates.values(), entry_id))
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (entry_id,)).fetchone()
        if kind == "fact":
            return _fact_to_dict(row)
        if kind == "episode":
            return _episode_to_dict(row)
        return _loop_to_dict(row)

    def reset(self, scope: str) -> None:
        if scope == "state":
            self.reset_state()
            return
        if scope != "all":
            raise ValueError("scope musi być jednym z: state, all")
        with self._connect() as conn:
            for table in ("facts", "episodes", "open_loops", "state", "turns", "sessions", "memory_meta"):
                conn.execute(f"DELETE FROM {table}")
            if self._fts_enabled(conn):
                with contextlib.suppress(sqlite3.OperationalError):
                    conn.execute("INSERT INTO facts_fts(facts_fts) VALUES ('rebuild')")
                    conn.execute("INSERT INTO episodes_fts(episodes_fts) VALUES ('rebuild')")
            conn.execute(
                "INSERT INTO sessions (id, started_at) VALUES (?, ?)",
                (self.session_id, utc_now_iso()),
            )

    # ---------------------------------------------------------------- turns
    def save_turn(
        self,
        turn_id: str,
        user_text: str,
        lang: str | None,
        lines: list[dict[str, Any]],
        *,
        ts: str | None = None,
    ) -> int:
        """Zapisuje turę (wiersz user + wiersz assistant). Zwraca id wiersza assistant."""
        ts = ts or utc_now_iso()
        first = lines[0] if lines else {}
        lines_json = json.dumps(lines, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO turns (session_id, turn_id, ts, role, user_text, lang) VALUES (?, ?, ?, 'user', ?, ?)",
                (self.session_id, turn_id, ts, user_text, lang),
            )
            cur = conn.execute(
                "INSERT INTO turns (session_id, turn_id, ts, role, ja, gloss, emotion, motion, lines_json) "
                "VALUES (?, ?, ?, 'assistant', ?, ?, ?, ?, ?)",
                (
                    self.session_id,
                    turn_id,
                    ts,
                    first.get("ja"),
                    first.get("gloss"),
                    first.get("emotion"),
                    first.get("motion"),
                    lines_json,
                ),
            )
            return int(cur.lastrowid)

    def get_history(self, limit: int = 12) -> list[dict[str, Any]]:
        """Ostatnie ≤ ``limit`` tur (chronologicznie) z liniami odpowiedzi asystenta."""
        limit = max(0, min(int(limit), 50))
        if limit == 0:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT u.turn_id AS turn_id, u.user_text AS user_text, u.lang AS lang, "
                "a.lines_json AS lines_json, a.ja AS ja, a.gloss AS gloss, a.emotion AS emotion, a.motion AS motion "
                "FROM turns u LEFT JOIN turns a ON a.turn_id = u.turn_id AND a.role = 'assistant' "
                "WHERE u.role = 'user' AND u.turn_id IS NOT NULL ORDER BY u.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        history: list[dict[str, Any]] = []
        for row in reversed(rows):
            lines: list[dict[str, Any]] = []
            if row["lines_json"]:
                try:
                    parsed = json.loads(row["lines_json"])
                    if isinstance(parsed, list):
                        lines = [item for item in parsed if isinstance(item, dict)]
                except ValueError:
                    lines = []
            if not lines and row["ja"]:
                lines = [
                    {
                        "ja": row["ja"],
                        "gloss": row["gloss"] or "",
                        "emotion": row["emotion"] or "neutral",
                        "intensity": 0.5,
                        "motion": row["motion"],
                    }
                ]
            history.append({"turn_id": row["turn_id"], "user_text": row["user_text"], "lang": row["lang"], "lines": lines})
        return history

    def last_user_turn_at(self) -> str | None:
        """ISO timestamp ostatniej wiadomości użytkownika (M2-08: trigger idle nie nagabuje po świeżej rozmowie)."""
        with self._connect() as conn:
            row = conn.execute("SELECT ts FROM turns WHERE role = 'user' ORDER BY id DESC LIMIT 1").fetchone()
        return str(row["ts"]) if row is not None and row["ts"] else None

    # ----------------------------------------------------------- backup (M3-08)
    def export_data(self) -> dict[str, Any]:
        """Eksportuje całą pamięć companiona do przenośnego słownika (JSON)."""
        with self._connect() as conn:
            facts = [
                dict(row)
                for row in conn.execute(
                    "SELECT subject, predicate, value, valid_from, valid_to, confidence, importance, source_turn, created_at, "
                    "weight, access_count, last_accessed, superseded_by, closed_reason FROM facts ORDER BY id"
                ).fetchall()
            ]
            episodes = [
                dict(row)
                for row in conn.execute(
                    "SELECT ts, summary, valence, importance, source_turns, weight, access_count, last_accessed "
                    "FROM episodes ORDER BY id"
                ).fetchall()
            ]
            loops = [
                dict(row)
                for row in conn.execute(
                    "SELECT created_at, due_at, text, status, source_turn, last_mentioned_at, mention_count "
                    "FROM open_loops ORDER BY id"
                ).fetchall()
            ]
            turns = [
                dict(row)
                for row in conn.execute(
                    "SELECT turn_id, ts, role, user_text, lang, ja, gloss, emotion, motion, lines_json FROM turns ORDER BY id"
                ).fetchall()
            ]
        return {
            "schema": 1,
            "companionId": self.companion_id,
            "exportedAt": utc_now_iso(),
            "state": self.get_state(),
            "facts": facts,
            "episodes": episodes,
            "loops": loops,
            "turns": turns,
        }

    def import_data(self, data: dict[str, Any], *, replace: bool = True) -> dict[str, int]:
        """Importuje pamięć z backupu (``export_data``). Domyślnie zastępuje obecną pamięć."""
        if not isinstance(data, dict):
            raise ValueError("Backup pamięci musi być obiektem JSON.")
        if data.get("schema") != 1:
            raise ValueError(f"Nieobsługiwana wersja backupu pamięci: {data.get('schema')!r}.")
        facts = data.get("facts") or []
        episodes = data.get("episodes") or []
        loops = data.get("loops") or []
        turns = data.get("turns") or []
        state = data.get("state") or {}
        if not all(isinstance(x, list) for x in (facts, episodes, loops, turns)) or not isinstance(state, dict):
            raise ValueError("Backup pamięci ma niepoprawną strukturę.")

        def _opt_int(value: Any) -> int | None:
            if isinstance(value, bool) or value is None:
                return None
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        now = utc_now_iso()
        counts = {"facts": 0, "episodes": 0, "loops": 0, "turns": 0, "state": 0}
        with self._connect() as conn:
            if replace:
                for table in ("facts", "episodes", "open_loops", "state", "turns", "memory_meta"):
                    conn.execute(f"DELETE FROM {table}")
            for item in facts:
                if not isinstance(item, dict):
                    continue
                subject = " ".join(str(item.get("subject") or "user").strip().lower().split()) or "user"
                predicate = " ".join(str(item.get("predicate") or "").strip().lower().split())
                value = " ".join(str(item.get("value") or "").strip().split())
                if not predicate or not value:
                    continue
                valid_to = item.get("valid_to")
                closed_reason = item.get("closed_reason")
                if closed_reason not in {"contradicted", "decayed"}:
                    closed_reason = "contradicted" if valid_to and _opt_int(item.get("superseded_by")) else None
                conn.execute(
                    "INSERT INTO facts (subject, predicate, value, valid_from, valid_to, confidence, importance, source_turn, created_at, "
                    "weight, access_count, last_accessed, superseded_by, closed_reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        subject,
                        predicate,
                        value,
                        str(item.get("valid_from") or now),
                        str(valid_to) if valid_to else None,
                        clamp(safe_float(item.get("confidence"), 0.8), 0.0, 1.0),
                        clamp(safe_float(item.get("importance"), 0.5), 0.0, 1.0),
                        _opt_int(item.get("source_turn")),
                        str(item.get("created_at") or now),
                        clamp(safe_float(item.get("weight"), 1.0), MIN_WEIGHT, MAX_WEIGHT),
                        max(0, _opt_int(item.get("access_count")) or 0),
                        str(item["last_accessed"]) if item.get("last_accessed") else None,
                        _opt_int(item.get("superseded_by")),
                        closed_reason,
                    ),
                )
                counts["facts"] += 1
            for item in episodes:
                if not isinstance(item, dict):
                    continue
                summary = " ".join(str(item.get("summary") or "").split())
                if not summary:
                    continue
                valence = item.get("valence")
                valence_f: float | None = None
                if valence is not None and not isinstance(valence, bool):
                    with contextlib.suppress(TypeError, ValueError):
                        valence_f = clamp(float(valence), -1.0, 1.0)
                source_turns = item.get("source_turns")
                conn.execute(
                    "INSERT INTO episodes (ts, summary, valence, importance, embedding, source_turns, weight, access_count, last_accessed) "
                    "VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?)",
                    (
                        str(item.get("ts") or now),
                        summary,
                        valence_f,
                        clamp(safe_float(item.get("importance"), 0.5), 0.0, 1.0),
                        source_turns if isinstance(source_turns, str) else None,
                        clamp(safe_float(item.get("weight"), 1.0), MIN_WEIGHT, MAX_WEIGHT),
                        max(0, _opt_int(item.get("access_count")) or 0),
                        str(item["last_accessed"]) if item.get("last_accessed") else None,
                    ),
                )
                counts["episodes"] += 1
            for item in loops:
                if not isinstance(item, dict):
                    continue
                text = " ".join(str(item.get("text") or "").split())
                if not text:
                    continue
                status = str(item.get("status") or "open")
                if status not in _LOOP_STATUSES:
                    status = "open"
                conn.execute(
                    "INSERT INTO open_loops (created_at, due_at, text, status, source_turn, last_mentioned_at, mention_count) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        str(item.get("created_at") or now),
                        _safe_due(item.get("due_at")),
                        text,
                        status,
                        _opt_int(item.get("source_turn")),
                        str(item["last_mentioned_at"]) if item.get("last_mentioned_at") else None,
                        max(0, _opt_int(item.get("mention_count")) or 0),
                    ),
                )
                counts["loops"] += 1
            for item in turns:
                if not isinstance(item, dict):
                    continue
                role = str(item.get("role") or "")
                if role not in {"user", "assistant"}:
                    continue
                conn.execute(
                    "INSERT INTO turns (session_id, turn_id, ts, role, user_text, lang, ja, gloss, emotion, motion, lines_json) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        self.session_id,
                        item.get("turn_id") if isinstance(item.get("turn_id"), str) else None,
                        str(item.get("ts") or now),
                        role,
                        item.get("user_text") if isinstance(item.get("user_text"), str) else None,
                        item.get("lang") if isinstance(item.get("lang"), str) else None,
                        item.get("ja") if isinstance(item.get("ja"), str) else None,
                        item.get("gloss") if isinstance(item.get("gloss"), str) else None,
                        item.get("emotion") if isinstance(item.get("emotion"), str) else None,
                        item.get("motion") if isinstance(item.get("motion"), str) else None,
                        item.get("lines_json") if isinstance(item.get("lines_json"), str) else None,
                    ),
                )
                counts["turns"] += 1
            for key in STATE_KEYS:
                if key not in state:
                    continue
                value = clamp(safe_float(state.get(key), DEFAULT_STATE[key]), 0.0, 1.0)
                conn.execute(
                    "INSERT INTO state (key, value, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                    (key, f"{value:.4f}", now),
                )
                counts["state"] += 1
            if self._fts_enabled(conn):
                with contextlib.suppress(sqlite3.OperationalError):
                    conn.execute("INSERT INTO facts_fts(facts_fts) VALUES ('rebuild')")
                    conn.execute("INSERT INTO episodes_fts(episodes_fts) VALUES ('rebuild')")
        return counts

    def end_session(self) -> None:
        """Konsolidacja przy zamykaniu: zamknięcie sesji + prosty summary, gdy brak."""
        with self._connect() as conn:
            row = conn.execute("SELECT summary FROM sessions WHERE id = ?", (self.session_id,)).fetchone()
            summary = row["summary"] if row is not None else None
            if not summary:
                texts = conn.execute(
                    "SELECT user_text FROM turns WHERE session_id = ? AND role = 'user' AND user_text IS NOT NULL "
                    "ORDER BY id DESC LIMIT 10",
                    (self.session_id,),
                ).fetchall()
                joined = " | ".join(str(r["user_text"]) for r in reversed(texts)).strip()
                summary = joined[:400] if joined else None
            conn.execute(
                "UPDATE sessions SET ended_at = ?, summary = ? WHERE id = ?",
                (utc_now_iso(), summary, self.session_id),
            )

    # -------------------------------------------------------------- extraction
    def apply_extraction(self, extraction: MemoryExtraction | dict[str, Any]) -> bool:
        """Waliduje i zapisuje wynik ekstrakcji pamięci. Zwraca czy coś się zmieniło."""
        if not isinstance(extraction, MemoryExtraction):
            extraction = MemoryExtraction.model_validate(extraction)
        changed = False
        for fact in extraction.facts[:8]:
            if not fact.predicate.strip() or not fact.value.strip():
                continue
            self.add_fact(
                fact.subject or "user",
                fact.predicate,
                fact.value,
                importance=clamp(safe_float(fact.importance, 0.5), 0.0, 1.0),
                confidence=clamp(safe_float(fact.confidence, 0.8), 0.0, 1.0),
            )
            changed = True
        for episode in extraction.episodes[:3]:
            if not episode.summary.strip():
                continue
            self.add_episode(episode.summary, valence=episode.valence, importance=episode.importance)
            changed = True
        delta = {k: clamp(v, -0.3, 0.3) for k, v in extraction.state_delta.items() if abs(v) > 1e-6}
        if delta:
            self.update_state(delta)
            changed = True
        for loop in extraction.open_loops[:5]:
            if not loop.text.strip():
                continue
            self.add_loop(loop.text, due_at=loop.due_at)
            changed = True
        return changed


class MemoryManager:
    """Leniwie tworzy i trzyma :class:`MemoryStore` per companion."""

    def __init__(self, config: Config):
        self.config = config
        self._embedder = OptionalEmbedder()
        self._stores: dict[str, MemoryStore] = {}

    @staticmethod
    def _valid_id(companion_id: str) -> bool:
        return bool(re.fullmatch(r"[A-Za-z0-9_-]+", companion_id or ""))

    def store(self, companion_id: str) -> MemoryStore:
        if not self._valid_id(companion_id):
            raise ValueError(f"Niepoprawne id companiona: {companion_id!r}")
        store = self._stores.get(companion_id)
        if store is None:
            store = MemoryStore(
                self.config.companion_memory_path(companion_id),
                companion_id,
                embedder=self._embedder,
            )
            self._stores[companion_id] = store
        return store

    def close_all(self) -> None:
        for store in self._stores.values():
            with contextlib.suppress(Exception):
                store.end_session()
        self._stores.clear()
