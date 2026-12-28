"""Testy pamięci v2 (M2-07): wagi/wygaszanie, sprzeczności, konsolidacja, otwarte wątki, trafność."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from charmy_core.config import Config
from charmy_core.llm import MockProvider
from charmy_core.memory import MemoryStore
from charmy_core.memory_v2 import (
    FACT_HALF_LIFE_DAYS,
    MAX_WEIGHT,
    PRUNE_WEIGHT,
    decay_factor,
    effective_weight,
    reinforce_weight,
    should_prune,
    text_similarity,
)
from charmy_core.server import create_app

from conftest import hello, send

T0 = datetime(2026, 12, 28, 22, 0, tzinfo=timezone.utc)


@pytest.fixture
def store(tmp_path: Path) -> MemoryStore:
    return MemoryStore(tmp_path / "companions" / "kana" / "memory.db", "kana", session_id="s-test")


def _recv_until(ws, msg_type: str, limit: int = 80) -> tuple[dict, list[dict]]:
    events: list[dict] = []
    for _ in range(limit):
        ev = ws.receive_json()
        events.append(ev)
        if ev.get("type") == msg_type:
            return ev, events
    raise AssertionError(f"Nie doczekano się {msg_type}")


# ------------------------------------------------------------------ czyste funkcje


def test_decay_and_weight_math() -> None:
    assert decay_factor(0, 45) == 1.0
    assert decay_factor(45, FACT_HALF_LIFE_DAYS) == pytest.approx(0.5)
    assert decay_factor(-5, 45) == 1.0
    assert decay_factor(90, 45) == pytest.approx(0.25)
    assert decay_factor(10, 0) == 1.0  # zabezpieczenie przed złym half-life
    assert decay_factor("x", 45) == 1.0

    # świeżość: dziś pełna waga, po half-life 0.35 + 0.65*0.5 = 0.675
    assert effective_weight(1.0, age_days=0, half_life_days=45) == pytest.approx(1.0)
    assert effective_weight(1.0, age_days=45, half_life_days=45) == pytest.approx(0.675)
    assert effective_weight("złe", age_days=0, half_life_days=45) == pytest.approx(1.0)

    assert reinforce_weight(1.0) == 1.05
    assert reinforce_weight(1.48) == MAX_WEIGHT
    assert reinforce_weight(0.1) == pytest.approx(0.15)

    # wygaszanie: słabe i mało ważne tak; przypięte (importance >= 0.7) i kiedykolwiek czytane — nie
    assert should_prune(0.15, 0.3, 0, kind="fact") is True
    assert should_prune(0.15, 0.3, 0, kind="episode") is True
    assert should_prune(0.15, 0.3, 2, kind="fact") is False
    assert should_prune(0.05, 0.9, 0, kind="episode") is False
    assert should_prune(0.05, 0.2, 0, kind="fact") is True
    assert should_prune(PRUNE_WEIGHT, 0.1, 0, kind="episode") is False
    assert should_prune(0.05, 0.45, 0, kind="episode") is False  # epizody: próg ważności 0.4

    assert text_similarity("Zapytać o egzamin z matematyki jutro", "Zapytać o egzamin z matematyki") >= 0.8
    assert text_similarity("kot Mochi lubi ryby", "premiera sztuki w teatrze") == 0.0


# ------------------------------------------------------------------ migracja v1 → v2


_V1_SCHEMA = """
CREATE TABLE sessions (id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT, summary TEXT, embedding BLOB);
CREATE TABLE turns (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, turn_id TEXT, ts TEXT NOT NULL, role TEXT NOT NULL,
  user_text TEXT, lang TEXT, ja TEXT, gloss TEXT, emotion TEXT, motion TEXT, lines_json TEXT, audio_ref TEXT);
CREATE TABLE facts (id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, predicate TEXT NOT NULL, value TEXT NOT NULL,
  valid_from TEXT NOT NULL, valid_to TEXT, confidence REAL NOT NULL DEFAULT 0.8, importance REAL NOT NULL DEFAULT 0.5,
  source_turn INTEGER, created_at TEXT NOT NULL);
CREATE TABLE episodes (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, summary TEXT NOT NULL, valence REAL,
  importance REAL NOT NULL DEFAULT 0.5, embedding BLOB, source_turns TEXT);
CREATE TABLE open_loops (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, due_at TEXT, text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', source_turn INTEGER);
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT);
PRAGMA user_version = 1;
"""


def test_schema_migration_from_v1_database(tmp_path: Path) -> None:
    path = tmp_path / "old" / "memory.db"
    path.parent.mkdir(parents=True)
    conn = sqlite3.connect(path)
    conn.executescript(_V1_SCHEMA)
    conn.execute(
        "INSERT INTO facts (subject, predicate, value, valid_from, valid_to, confidence, importance, created_at) "
        "VALUES ('user', 'name', 'Łukasz', '2026-01-01T00:00:00+00:00', NULL, 0.9, 0.9, '2026-01-01T00:00:00+00:00')"
    )
    conn.execute("INSERT INTO episodes (ts, summary, importance) VALUES ('2026-01-01T00:00:00+00:00', 'Stary epizod.', 0.5)")
    conn.execute("INSERT INTO open_loops (created_at, due_at, text, status) VALUES ('2026-01-01T00:00:00+00:00', '2030-01-01', 'Stary wątek', 'open')")
    conn.commit()
    conn.close()

    store = MemoryStore(path, "kana", session_id="s-mig")
    conn = sqlite3.connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
    fact_cols = {r[1] for r in conn.execute("PRAGMA table_info(facts)").fetchall()}
    assert {"weight", "access_count", "last_accessed", "superseded_by", "closed_reason"} <= fact_cols
    conn.close()

    facts = store.list_facts()
    assert len(facts) == 1 and facts[0]["value"] == "Łukasz"
    assert facts[0]["weight"] == 1.0 and facts[0]["access_count"] == 0 and facts[0]["closed_reason"] is None
    assert store.list_episodes()[0]["weight"] == 1.0
    loop = store.list_loops()[0]
    assert loop["mention_count"] == 0 and loop["last_mentioned_at"] is None
    # pamięć v2 działa na zmigrowanej bazie
    res = store.add_fact("user", "name", "Marek", importance=0.9)
    assert res["status"] == "replaced"
    assert store.retrieve("Jak mam na imię? Marek")["facts"][0]["value"] == "Marek"
    report = store.consolidate(T0)
    assert report["remaining"]["factsActive"] == 1 and report["remaining"]["loopsOpen"] == 1


# ------------------------------------------------------------------ wagi, wygaszanie, wzmacnianie


def test_consolidate_decays_and_prunes_weak_memories(store: MemoryStore) -> None:
    low_fact = store.add_fact("user", "hobby", "origami", importance=0.3, confidence=0.7)
    pinned_fact = store.add_fact("user", "name", "Łukasz", importance=0.9)
    read_fact = store.add_fact("user", "likes", "herbata", importance=0.3)
    store.retrieve("herbata")  # fakt przeczytany → access_count > 0, nie zostanie wygaszony
    weak_ep = store.add_episode("Błaha rozmowa o pogodzie.", importance=0.2)
    pinned_ep = store.add_episode("Ważna premiera w teatrze.", importance=0.8)

    first = store.consolidate(T0)
    assert first["elapsedDays"] == 0.0 and first["decayed"] == {"facts": 0, "episodes": 0}
    assert first["pruned"]["facts"] == 0 and first["pruned"]["episodes"] == 0
    assert first["remaining"] == {"factsActive": 3, "factsTotal": 3, "episodes": 2, "loopsOpen": 0}
    assert store.get_meta()["consolidationCount"] == 1 and store.get_meta()["lastConsolidation"] == T0.isoformat(timespec="seconds")

    # 120 dni później: fakty × 0.5^(120/45) ≈ 0.157; epizody × 0.5^(120/21) ≈ 0.019
    later = T0 + timedelta(days=120)
    report = store.consolidate(later)
    assert report["elapsedDays"] == pytest.approx(120.0)
    assert report["decayed"]["facts"] == 3 and report["decayed"]["episodes"] == 2
    facts = {f["id"]: f for f in store.list_facts()}
    assert facts[low_fact["id"]]["weight"] == pytest.approx(0.1575, abs=0.002)
    assert facts[low_fact["id"]]["valid_to"] is not None and facts[low_fact["id"]]["closed_reason"] == "decayed"
    assert facts[pinned_fact["id"]]["valid_to"] is None  # przypięty (importance 0.9)
    assert facts[read_fact["id"]]["valid_to"] is None and facts[read_fact["id"]]["access_count"] >= 1
    remaining_eps = {e["id"]: e for e in store.list_episodes()}
    assert weak_ep["id"] not in remaining_eps  # słaby epizod wygaszony (usunięty)
    assert pinned_ep["id"] in remaining_eps
    assert report["pruned"]["facts"] == 1 and report["pruned"]["episodes"] == 1
    assert report["remaining"]["factsActive"] == 2 and report["remaining"]["episodes"] == 1

    # druga konsolidacja tego samego dnia nie wygasza ponownie (idempotencja)
    again = store.consolidate(later + timedelta(minutes=5))
    assert again["decayed"] == {"facts": 0, "episodes": 0}
    assert {f["id"]: f for f in store.list_facts()}[pinned_fact["id"]]["weight"] == pytest.approx(facts[pinned_fact["id"]]["weight"])
    assert store.get_meta()["consolidationCount"] == 3
    # zamknięte słabe fakty nie wracają do retrievalu
    assert all(f["id"] != low_fact["id"] for f in store.retrieve("origami")["facts"])


def test_retrieval_reinforces_access_and_prefers_fresh_weighted_memory(store: MemoryStore) -> None:
    fact = store.add_fact("user", "likes", "herbata", importance=0.7, confidence=0.8)
    r1 = store.retrieve("herbata")
    f1 = next(f for f in r1["facts"] if f["id"] == fact["id"])
    assert f1["access_count"] == 1 and f1["weight"] == pytest.approx(1.05) and f1["last_accessed"] is not None
    r2 = store.retrieve("herbata")
    f2 = next(f for f in r2["facts"] if f["id"] == fact["id"])
    assert f2["access_count"] == 2 and f2["weight"] == pytest.approx(1.10)
    # reinforce=False nie zmienia licznika
    store.retrieve("herbata", reinforce=False)
    assert {f["id"]: f for f in store.list_facts()}[fact["id"]]["access_count"] == 2

    # stary fakt o niższej wadze efektywnej przegrywa z świeżym, mimo identycznego dopasowania
    old = store.add_fact("user", "drink_old", "kawa", importance=0.6)
    fresh = store.add_fact("user", "drink_new", "kawa", importance=0.6)
    conn = sqlite3.connect(store.path)
    old_ts = (datetime.now(timezone.utc) - timedelta(days=200)).isoformat(timespec="seconds")
    conn.execute("UPDATE facts SET weight = 0.2, last_accessed = NULL, created_at = ? WHERE id = ?", (old_ts, old["id"]))
    conn.commit()
    conn.close()
    ranked = [f for f in store.retrieve("kawa", reinforce=False)["facts"] if f["value"] == "kawa"]
    assert [f["id"] for f in ranked] == [fresh["id"], old["id"]]
    assert ranked[0]["effectiveWeight"] > ranked[1]["effectiveWeight"]
    assert ranked[1]["weight"] == 0.2


# ------------------------------------------------------------------ sprzeczności


def test_contradiction_chain_history_and_reversion(store: MemoryStore) -> None:
    a = store.add_fact("user", "city", "Kraków", importance=0.7, confidence=0.8)
    b = store.add_fact("user", "city", "Warszawa", importance=0.8, confidence=0.9)
    assert b["status"] == "replaced" and b["closed"] == [a["id"]]
    assert [s["value"] for s in b["supersedes"]] == ["Kraków"]
    c = store.add_fact("user", "city", "Gdańsk", importance=0.6)
    assert c["status"] == "replaced" and c["closed"] == [b["id"]]

    history = store.fact_history("user", "city")
    assert [(h["value"], h["valid_to"] is None) for h in history] == [("Kraków", False), ("Warszawa", False), ("Gdańsk", True)]
    assert history[0]["closed_reason"] == "contradicted" and history[0]["superseded_by"] == b["id"]
    assert history[1]["closed_reason"] == "contradicted" and history[1]["superseded_by"] == c["id"]
    assert history[2]["superseded_by"] is None and history[2]["closed_reason"] is None

    contradictions = store.contradiction_history()
    assert len(contradictions) == 1
    chain = contradictions[0]
    assert chain["predicate"] == "city" and chain["active"]["value"] == "Gdańsk" and chain["count"] == 2
    assert [p["value"] for p in chain["previous"]] == ["Warszawa", "Kraków"]  # najnowsza zamknięta pierwsza
    snap = store.get_snapshot()
    assert snap["contradictions"][0]["active"]["value"] == "Gdańsk"
    closed_in_snap = {f["id"]: f for f in snap["facts"] if f["id"] in (a["id"], b["id"])}
    assert closed_in_snap[a["id"]]["superseded_by"] == b["id"] and closed_in_snap[a["id"]]["closed_reason"] == "contradicted"

    # powrót do starej wartości to nowa zmiana w łańcuchu (A → B → C → A)
    back = store.add_fact("user", "city", "Kraków")
    assert back["status"] == "replaced" and back["closed"] == [c["id"]]
    assert [h["value"] for h in store.fact_history("user", "city")] == ["Kraków", "Warszawa", "Gdańsk", "Kraków"]
    assert store.retrieve("Gdzie mieszkam? Kraków")["facts"][0]["value"] == "Kraków"
    # dedupe wzmacnia wagę i licznik dostępu
    dup = store.add_fact("user", "city", "kraków")
    assert dup["status"] == "deduped"
    active = next(f for f in store.list_facts() if f["valid_to"] is None and f["predicate"] == "city")
    assert active["weight"] > 1.0 and active["access_count"] >= 1


# ------------------------------------------------------------------ konsolidacja: scalanie, wątki


def test_consolidate_merges_episodes_dedupes_and_expires_loops(store: MemoryStore) -> None:
    store.add_episode("Rozmawiali o egzaminie z matematyki i stresie przed nim.", importance=0.5, valence=-0.2)
    store.add_episode("Rozmawiali o egzaminie z matematyki i stresie przed nim jutro.", importance=0.7, valence=0.1)
    store.add_episode("Premiera sztuki w teatrze i próba generalna.", importance=0.6)

    keep_loop = store.add_loop("Zapytać o egzamin z matematyki", due_at="2026-12-29")
    dup_loop = store.add_loop("Zapytać o egzamin z matematyki jutro rano", due_at="2026-12-30")
    stale = store.add_loop("Zapytać o rozmowę kwalifikacyjną", due_at="2026-11-01")  # 57 dni po terminie
    fresh_overdue = store.add_loop("Przypomnieć o lekach", due_at="2026-12-26")  # 2 dni po terminie
    future = store.add_loop("Kupić bilety na koncert", due_at="2027-01-20")
    undated = store.add_loop("Przeczytać książkę o aktorstwie")

    report = store.consolidate(T0)  # 2026-12-28
    assert report["mergedEpisodes"] == 1
    episodes = store.list_episodes()
    assert len(episodes) == 2
    merged = next(e for e in episodes if "matematyki" in e["summary"])
    assert merged["importance"] == 0.7  # max z 0.5 i 0.7
    assert merged["valence"] == pytest.approx(0.1)  # nowszy epizod ma ważniejszy ładunek
    assert any("Premiera" in e["summary"] for e in episodes)

    assert report["dedupedLoops"] == 1 and report["expiredLoops"] == 1
    loops = {l["id"]: l for l in store.list_loops()}
    assert dup_loop["id"] not in loops
    assert keep_loop["id"] in loops and loops[keep_loop["id"]]["due_at"] == "2026-12-29"  # wcześniejszy termin zostaje
    assert loops[stale["id"]]["status"] == "expired"
    assert loops[fresh_overdue["id"]]["status"] == "open"
    assert loops[future["id"]]["status"] == "open" and loops[undated["id"]]["status"] == "open"
    assert report["remaining"]["loopsOpen"] == 4 and report["remaining"]["episodes"] == 2
    # powtórna konsolidacja nie dubluje statystyk
    again = store.consolidate(T0 + timedelta(hours=2))
    assert again["mergedEpisodes"] == 0 and again["dedupedLoops"] == 0 and again["expiredLoops"] == 0


# ------------------------------------------------------------------ otwarte wątki w autonomii (store)


def test_due_loops_lookahead_and_mention_cooldown(store: MemoryStore) -> None:
    overdue = store.add_loop("Zapytać o egzamin", due_at="2026-12-27")
    today_loop = store.add_loop("Zapytać o prezent", due_at="2026-12-28")
    tomorrow = store.add_loop("Zapytać o wyjazd", due_at="2026-12-29")
    later = store.add_loop("Zapytać o koncert", due_at="2027-01-05")
    undated = store.add_loop("Zapytać o książkę")
    recent = store.add_loop("Zapytać o siostrę", due_at="2026-12-28")
    store.mark_loops_mentioned([recent["id"]], now=T0 - timedelta(hours=2))

    due = store.get_due_loops("2026-12-28", now=T0)
    assert [l["id"] for l in due] == [overdue["id"], today_loop["id"], tomorrow["id"]]  # kolejn. wg due_at
    assert [l["daysUntilDue"] for l in due] == [-1, 0, 1]
    ids = {l["id"] for l in due}
    assert later["id"] not in ids and undated["id"] not in ids and recent["id"] not in ids
    assert due[0]["mention_count"] == 0

    # oznaczenie jako wspomniane → cooldown 20 h
    assert store.mark_loops_mentioned([overdue["id"], today_loop["id"]], now=T0) == 2
    after = store.get_due_loops("2026-12-28", now=T0 + timedelta(hours=3))
    assert [l["id"] for l in after] == [tomorrow["id"]]
    loop_row = {l["id"]: l for l in store.list_loops()}[overdue["id"]]
    assert loop_row["mention_count"] == 1 and loop_row["last_mentioned_at"] == T0.isoformat(timespec="seconds")
    # po 20 h cooldown mija i wątek wraca; licznik rośnie
    again = store.get_due_loops("2026-12-28", now=T0 + timedelta(hours=21))
    # po 21 h cooldown mija dla overdue/today oraz dla wcześniej wspomnianego recent (23 h)
    assert {l["id"] for l in again} == {overdue["id"], today_loop["id"], tomorrow["id"], recent["id"]}
    assert store.mark_loops_mentioned([overdue["id"]], now=T0 + timedelta(hours=21)) == 1
    assert {l["id"]: l for l in store.list_loops()}[overdue["id"]]["mention_count"] == 2
    # puste/śmieciowe id są ignorowane
    assert store.mark_loops_mentioned([], now=T0) == 0 and store.mark_loops_mentioned(["x", True, None], now=T0) == 0


# ------------------------------------------------------------------ trafność retrievalu


def test_retrieval_accuracy_on_fixture(store: MemoryStore) -> None:
    facts = [
        ("name", "Łukasz", 0.95),
        ("lives_in", "Kraków", 0.8),
        ("works_as", "programista", 0.7),
        ("likes", "herbata", 0.7),
        ("dislikes", "kawa", 0.6),
        ("pet", "kot Mochi", 0.7),
        ("sister", "Ola", 0.7),
        ("favorite_genre", "fantasy", 0.6),
        ("exam_date", "piątek", 0.8),
        ("car", "rower miejski", 0.5),
        ("plays", "gitara", 0.6),
        ("favorite_food", "pierogi", 0.6),
        ("studies", "aktorstwo", 0.6),
        ("sleep_schedule", "nocny marek", 0.5),
    ]
    for predicate, value, imp in facts:
        store.add_fact("user", predicate, value, importance=imp)
    episodes = [
        "Rozmowa o egzaminie z matematyki i stresie.",
        "Premiera sztuki w teatrze i próba generalna.",
        "Gotowanie ramenu we dwoje w sobotę.",
        "Wycieczka w góry i nocleg w schronisku.",
        "Długa rozmowa o książce fantasy.",
    ]
    for summary in episodes:
        store.add_episode(summary, importance=0.6)

    fact_queries = [
        ("Gdzie mieszkam? Kraków", "Kraków"),
        ("Czym się zajmuję? programista", "programista"),
        ("Co lubię pić? herbata", "herbata"),
        ("Czego nie lubię? kawa", "kawa"),
        ("Jak ma na imię mój kot? Mochi", "kot Mochi"),
        ("Jak ma na imię moja siostra? Ola", "Ola"),
        ("Jaki gatunek lubię? fantasy", "fantasy"),
        ("Kiedy egzamin? piątek", "piątek"),
        ("Na czym gram? gitara", "gitara"),
        ("Co jem? pierogi", "pierogi"),
        ("Co studiuję? aktorstwo", "aktorstwo"),
        ("Mój rower? rower miejski", "rower miejski"),
    ]
    hits = 0
    for query, expected in fact_queries:
        # najpierw stały blok profilu (do 5 faktów), potem dopasowane — sprawdzamy cały zwrócony zestaw (limit 8)
        values = [f["value"] for f in store.retrieve(query, reinforce=False)["facts"]]
        if any(expected in v for v in values):
            hits += 1
    assert hits == len(fact_queries), f"trafność faktów {hits}/{len(fact_queries)}"

    episode_queries = [
        ("Jak poszła premiera sztuki w teatrze?", "Premiera sztuki"),
        ("Co gotowaliśmy? ramenu", "ramenu"),
        ("Wycieczka w góry?", "Wycieczka w góry"),
        ("O jakiej książce rozmawialiśmy? fantasy", "książce fantasy"),
        ("Egzamin z matematyki?", "matematyki"),
    ]
    ep_hits = 0
    for query, expected in episode_queries:
        top = [e["summary"] for e in store.retrieve(query, reinforce=False)["episodes"][:2]]
        if any(expected in s for s in top):
            ep_hits += 1
    assert ep_hits == len(episode_queries), f"trafność epizodów {ep_hits}/{len(episode_queries)}"

    # zamknięty fakt (sprzeczność) nie wchodzi do top-4, nowy tak
    store.add_fact("user", "lives_in", "Warszawa", importance=0.8)
    top = [f["value"] for f in store.retrieve("Gdzie mieszkam? Kraków Warszawa", reinforce=False)["facts"]]
    assert "Warszawa" in top and "Kraków" not in top
    # niepasujące zapytanie nie zwraca epizodów
    assert store.retrieve("przepis na zapiekankę wegańską", reinforce=False)["episodes"] == []


# ------------------------------------------------------------------ WS + nocna konsolidacja


def _cfg(tmp_path: Path, packs_dir: Path, **overrides) -> Config:
    values = dict(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        extraction_timeout_s=2.0,
        autonomy_tick_s=0.05,
        consolidation_disable=True,
    )
    values.update(overrides)
    return Config(**values)


def test_ws_memory_consolidate_manual(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    app = create_app(cfg, providers={"mock": MockProvider()})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            store = app.state.orchestrator.memory.store("kana")
            store.add_episode("Rozmawiali o egzaminie z matematyki i stresie przed nim.", importance=0.6)
            store.add_episode("Rozmawiali o egzaminie z matematyki i stresie przed nim jutro.", importance=0.6)
            store.add_loop("Zapytać o egzamin z matematyki", due_at="2026-12-29")
            store.add_loop("Zapytać o egzamin z matematyki jutro rano", due_at="2026-12-30")
            store.add_fact("user", "likes", "herbata", importance=0.7)
            conn = sqlite3.connect(store.path)
            old = datetime.now(timezone.utc) - timedelta(days=120)
            conn.execute("UPDATE episodes SET ts = ?", (old.isoformat(timespec="seconds"),))
            conn.commit()
            conn.close()

            send(ws, "memory.consolidate", {"companionId": "kana"})
            ev, events = _recv_until(ws, "memory.consolidated.result")
            payload = ev["payload"]
            assert payload["ok"] is True and payload["kind"] == "memory.consolidated"
            assert payload["companionId"] == "kana" and payload["source"] == "manual"
            report = payload["report"]
            assert report["mergedEpisodes"] == 1 and report["dedupedLoops"] == 1
            assert report["remaining"]["episodes"] == 1 and report["remaining"]["loopsOpen"] == 1
            snap = next(e for e in events if e["type"] == "memory.snapshot")["payload"]
            assert snap["consolidation"]["consolidationCount"] == 1
            assert snap["consolidation"]["lastConsolidation"] is not None
            assert snap["consolidation"]["lastReport"]["mergedEpisodes"] == 1
            assert snap["facts"][0]["weight"] == 1.0 and snap["facts"][0]["effectiveWeight"] <= 1.0

            log_path = cfg.logs_dir / "consolidation.jsonl"
            entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            assert len(entries) == 1 and entries[0]["source"] == "manual" and entries[0]["companionId"] == "kana"

            # nieznana postać → błąd
            send(ws, "memory.consolidate", {"companionId": "nie-ma"})
            err = _recv_until(ws, "error")[0]["payload"]
            assert err["code"] == "unknown_companion"


def test_nightly_consolidation_runs_once_per_day(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(
        tmp_path,
        packs_dir,
        consolidation_disable=False,
        consolidation_tick_s=0.03,
        consolidation_hour=0,
    )
    app = create_app(cfg, providers={"mock": MockProvider()})
    orch = app.state.orchestrator
    # przed startem pętli: dane w pamięci obu postaci
    kana = orch.memory.store("kana")
    kana.add_episode("Krótka rozmowa o pogodzie.", importance=0.3)
    kana.add_loop("Zapytać o stare zaległości", due_at="2020-01-01")
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            deadline = datetime.now().timestamp() + 4.0
            snap = None
            while datetime.now().timestamp() < deadline:
                send(ws, "memory.query", {"companionId": "kana"})
                ev, _ = _recv_until(ws, "memory.snapshot")
                if ev["payload"]["consolidation"]["consolidationCount"] >= 1:
                    snap = ev["payload"]
                    break
            assert snap is not None, "nocna konsolidacja nie uruchomiła się w pętli w tle"
            # zegar lokalny: jeśli test wypada przed północą, wpis ma dzisiejszą datę; w każdym razie raport istnieje
            assert snap["consolidation"]["lastReport"]["expiredLoops"] == 1
            assert any(l["status"] == "expired" for l in snap["loops"])
            log_path = cfg.logs_dir / "consolidation.jsonl"
            entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            nightly = [e for e in entries if e["source"] == "nightly"]
            assert nightly and {e["companionId"] for e in nightly} >= {"kana"}

            # ręczne wywołanie tego samego dnia nic nie robi (raz na dobę)
            local_now = datetime.now().astimezone()
            assert asyncio.run(orch.run_due_consolidation(local_now)) == []


def test_nightly_consolidation_respects_hour_gate_and_runs_all_companions(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir, consolidation_disable=True, consolidation_hour=3)
    app = create_app(cfg, providers={"mock": MockProvider()})
    orch = app.state.orchestrator
    orch.memory.store("kana").add_episode("Krótka rozmowa o pogodzie.", importance=0.3)
    orch.memory.store("kana").add_loop("Zapytać o stare zaległości", due_at="2020-01-01")
    with TestClient(app):
        before = datetime(2026, 12, 28, 2, 30).astimezone()
        assert asyncio.run(orch.run_due_consolidation(before)) == []
        assert orch.memory.store("kana").get_meta()["consolidationCount"] == 0

        due = datetime(2026, 12, 28, 3, 5).astimezone()
        reports = asyncio.run(orch.run_due_consolidation(due))
        assert {r["companionId"] for r in reports} == set(orch.packs)
        kana_report = next(r for r in reports if r["companionId"] == "kana")
        assert kana_report["expiredLoops"] == 1 and kana_report["remaining"]["episodes"] == 1
        assert {l["id"]: l for l in orch.memory.store("mika").list_loops()} == {}

        # ten sam dzień → nic; następny dzień → znowu konsolidacja
        assert asyncio.run(orch.run_due_consolidation(datetime(2026, 12, 28, 23, 0).astimezone())) == []
        next_day = asyncio.run(orch.run_due_consolidation(datetime(2026, 12, 29, 3, 1).astimezone()))
        assert {r["companionId"] for r in next_day} == set(orch.packs)
        assert next_day[0]["elapsedDays"] > 0.9
        assert orch.memory.store("kana").get_meta()["consolidationCount"] == 2

        log_path = cfg.logs_dir / "consolidation.jsonl"
        entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(entries) == 4 and all(e["source"] == "nightly" for e in entries)
        assert {e["companionId"] for e in entries} == set(orch.packs)
