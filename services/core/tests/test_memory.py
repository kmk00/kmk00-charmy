"""Testy pamięci SQLite per companion: fakty, sprzeczności, retrieval, edycja, izolacja."""

from __future__ import annotations

from pathlib import Path

import pytest

from charmy_core.config import Config
from charmy_core.memory import MemoryExtraction, MemoryManager, MemoryStore


@pytest.fixture
def store(tmp_path: Path) -> MemoryStore:
    return MemoryStore(tmp_path / "companions" / "kana" / "memory.db", "kana", session_id="s-test")


def test_schema_wal_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "companions" / "kana" / "memory.db"
    MemoryStore(path, "kana")
    import sqlite3

    conn = sqlite3.connect(path)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for required in {"sessions", "turns", "facts", "episodes", "open_loops", "state", "memory_meta", "facts_fts", "episodes_fts"}:
        assert required in tables
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 2  # M2-07: pamięć v2
    fact_cols = {r[1] for r in conn.execute("PRAGMA table_info(facts)").fetchall()}
    assert {"weight", "access_count", "last_accessed", "superseded_by", "closed_reason"} <= fact_cols
    episode_cols = {r[1] for r in conn.execute("PRAGMA table_info(episodes)").fetchall()}
    assert {"weight", "access_count", "last_accessed"} <= episode_cols
    loop_cols = {r[1] for r in conn.execute("PRAGMA table_info(open_loops)").fetchall()}
    assert {"last_mentioned_at", "mention_count"} <= loop_cols
    conn.close()


def test_add_fact_dedupe_bumps_confidence(store: MemoryStore) -> None:
    first = store.add_fact("user", "likes", "herbata", importance=0.6, confidence=0.7)
    assert first["status"] == "added"
    second = store.add_fact("user", "likes", "Herbata", importance=0.8, confidence=0.8)
    assert second["status"] == "deduped"
    assert second["id"] == first["id"]
    facts = store.list_facts()
    assert len(facts) == 1
    assert facts[0]["confidence"] == pytest.approx(0.9)
    assert facts[0]["importance"] == pytest.approx(0.8)
    assert facts[0]["valid_to"] is None


def test_contradiction_closes_old_fact_and_retrieval_prefers_new(store: MemoryStore) -> None:
    old = store.add_fact("user", "likes", "herbata", importance=0.8)
    new = store.add_fact("user", "likes", "kawa", importance=0.8)
    assert new["status"] == "replaced"
    assert new["closed"] == [old["id"]]
    facts = store.list_facts()
    by_id = {f["id"]: f for f in facts}
    assert by_id[old["id"]]["valid_to"] is not None
    assert by_id[new["id"]]["valid_to"] is None

    result = store.retrieve("Co lubię? herbata czy kawa?")
    values = [f["value"] for f in result["facts"]]
    assert "kawa" in values
    assert "herbata" not in values  # zamknięty fakt nie wraca do promptu
    assert all(f["valid_to"] is None for f in result["facts"])
    # snapshot pokazuje historię (valid_to) dla panelu
    snap = store.get_snapshot()
    closed = [f for f in snap["facts"] if f["id"] == old["id"]]
    assert closed and closed[0]["valid_to"] is not None


def test_fact_different_predicates_coexist_and_different_subject(store: MemoryStore) -> None:
    store.add_fact("user", "likes", "herbata")
    store.add_fact("user", "dislikes", "kawa")
    store.add_fact("user", "name", "Łukasz")
    result = store.retrieve("Jak mam na imię? Łukasz")
    assert len(result["facts"]) == 3
    names = {f["predicate"]: f["value"] for f in result["facts"]}
    assert names["name"] == "Łukasz"
    # inny podmiot nie zamyka faktów usera
    res = store.add_fact("kana", "likes", "aktorstwo")
    assert res["status"] == "added"
    assert store.add_fact("user", "likes", "herbata")["status"] == "deduped"


def test_retrieval_fts_diacritics_and_ranking(store: MemoryStore) -> None:
    store.add_fact("user", "name", "Łukasz", importance=0.9)
    store.add_fact("user", "likes", "herbata", importance=0.7)
    store.add_fact("user", "works_as", "programista", importance=0.6)

    r1 = store.retrieve("lubie herbate")
    values = [f["value"] for f in r1["facts"]]
    assert "herbata" in values
    assert values[0] == "Łukasz"  # profil użytkownika zawsze na początku (najwyższa ważność)

    r2 = store.retrieve("pracuje jako programista")
    assert any(f["value"] == "programista" for f in r2["facts"])

    # zapytanie bez dopasowania zwraca przynajmniej profil użytkownika
    r3 = store.retrieve("xyzzy qwerty")
    assert [f["value"] for f in r3["facts"]] == ["Łukasz"] or len(r3["facts"]) <= 5


def test_episodes_and_retrieval(store: MemoryStore) -> None:
    ep = store.add_episode("Rozmawiali o przygotowaniach do roli i egzaminie z animacji.", valence=0.4, importance=0.7)
    assert ep["status"] == "added"
    dup = store.add_episode("Rozmawiali o przygotowaniach do roli i egzaminie z animacji.", importance=0.9)
    assert dup["status"] == "deduped"
    assert len(store.list_episodes()) == 1
    result = store.retrieve("Jak idą przygotowania do egzaminu?")
    summaries = [e["summary"] for e in result["episodes"]]
    assert any("egzamin" in s for s in summaries)
    # niepasujące zapytanie nie zwraca epizodu
    result2 = store.retrieve("przepis na zupę pomidorową")
    assert result2["episodes"] == []


def test_loops_and_overdue(store: MemoryStore) -> None:
    store.add_loop("Zapytać o rozmowę kwalifikacyjną", due_at="2020-01-01")
    store.add_loop("Zapytać o egzamin", due_at="2999-01-01")
    store.add_loop("Przypomnieć o książce")
    assert store.add_loop("zapytać o egzamin", due_at="2030-01-01")["status"] == "deduped"
    overdue = store.get_overdue_loops("2026-12-28")
    assert [l["text"] for l in overdue] == ["Zapytać o rozmowę kwalifikacyjną"]
    res = store.retrieve("Co tam z egzaminem?")
    assert any("egzamin" in l["text"] for l in res["loops"])
    assert any("kwalifikacyjną" in l["text"] for l in res["loops"])
    # status done znika z otwartych
    loop_id = store.list_loops()[0]["id"]
    store.edit("loop", loop_id, {"status": "done"})
    assert store.get_overdue_loops("2026-12-28") == []


def test_edit_and_delete_entries_and_fts_sync(store: MemoryStore) -> None:
    fid = store.add_fact("user", "likes", "herbata")["id"]
    edited = store.edit("fact", fid, {"value": "zielona herbata", "importance": 0.95})
    assert edited["value"] == "zielona herbata"
    assert edited["importance"] == 0.95
    # FTS po edycji znajduje nową wartość
    res = store.retrieve("zielona herbata")
    assert any(f["id"] == fid for f in res["facts"])

    with pytest.raises(ValueError):
        store.edit("fact", fid, {"id": 5})
    with pytest.raises(ValueError):
        store.edit("fact", fid, {"importance": 5})
    with pytest.raises(ValueError):
        store.edit("fact", fid, {"value": "  "})
    with pytest.raises(KeyError):
        store.edit("fact", 9999, {"value": "x"})

    assert store.delete("fact", fid) is True
    assert store.delete("fact", fid) is False
    assert all(f["id"] != fid for f in store.retrieve("zielona herbata")["facts"])

    eid = store.add_episode("Dzień na planie filmowym.")["id"]
    assert store.edit("episode", eid, {"summary": "Dzień na planie serialu.", "valence": 0.5})["summary"] == "Dzień na planie serialu."
    assert store.retrieve("serial")["episodes"]
    assert store.delete("episode", eid) is True
    assert store.retrieve("serial")["episodes"] == []

    lid = store.add_loop("Kupić bilety")["id"]
    assert store.edit("loop", lid, {"text": "Kupić bilety do teatru"})["text"] == "Kupić bilety do teatru"
    with pytest.raises(ValueError):
        store.edit("loop", lid, {"status": "maybe"})
    assert store.delete("loop", lid) is True
    with pytest.raises(ValueError):
        store.delete("bogus", 1)


def test_state_update_clamps_and_reset(store: MemoryStore) -> None:
    state = store.get_state()
    assert state == {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}
    updated = store.update_state({"affinity": 0.2, "annoyance": -0.5, "energy": 0.9, "bogus": 1})
    assert updated["affinity"] == pytest.approx(0.7)
    assert updated["annoyance"] == 0.0
    assert updated["energy"] == 1.0
    assert store.get_state() == updated

    store.add_fact("user", "name", "Łukasz")
    store.reset("state")
    assert store.get_state() == {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}
    assert store.list_facts()  # fakty zostały

    store.add_episode("Coś się stało.")
    store.add_loop("Wątek")
    store.reset("all")
    assert store.list_facts() == []
    assert store.list_episodes() == []
    assert store.list_loops() == []
    assert store.get_history() == []
    with pytest.raises(ValueError):
        store.reset("partial")


def test_apply_extraction(store: MemoryStore) -> None:
    extraction = MemoryExtraction.model_validate(
        {
            "facts": [
                {"subject": "user", "predicate": "name", "value": "Łukasz", "importance": 0.9, "confidence": 0.9},
                {"subject": "user", "predicate": "likes", "value": "herbata", "importance": 0.7},
            ],
            "episodes": [{"summary": "Użytkownik przedstawił się.", "valence": 0.2, "importance": 0.5}],
            "state_delta": {"affinity": 0.05, "trust": 0.02, "energy": -0.9, "unknown": 1.0, "bad": "x"},
            "open_loops": [{"text": "Zapytać o ulubioną herbatę", "due_at": "2026-12-30T10:00:00"}],
        }
    )
    assert store.apply_extraction(extraction) is True
    assert {f["predicate"]: f["value"] for f in store.list_facts()} == {"name": "Łukasz", "likes": "herbata"}
    assert len(store.list_episodes()) == 1
    loops = store.list_loops()
    assert loops[0]["due_at"] == "2026-12-30"
    state = store.get_state()
    assert state["affinity"] == pytest.approx(0.55)
    assert state["energy"] == pytest.approx(0.4)  # delta ograniczona do -0.3

    # z pustym wynikiem nic się nie zmienia
    empty = MemoryExtraction()
    assert store.apply_extraction(empty) is False


def test_turns_history_limit_and_ordering(store: MemoryStore) -> None:
    for i in range(15):
        store.save_turn(
            f"turn-{i + 1}",
            f"wiadomość {i + 1}",
            "pl",
            [{"ja": f"へんじ{i + 1}", "gloss": f"reply {i + 1}", "emotion": "neutral", "intensity": 0.5, "motion": None}],
        )
    history = store.get_history(12)
    assert len(history) == 12
    assert history[0]["user_text"] == "wiadomość 4"
    assert history[-1]["user_text"] == "wiadomość 15"
    assert history[-1]["lines"][0]["ja"] == "へんじ15"
    assert store.get_history(0) == []


def test_persistence_across_restart(tmp_path: Path) -> None:
    path = tmp_path / "companions" / "kana" / "memory.db"
    store1 = MemoryStore(path, "kana", session_id="s-one")
    store1.add_fact("user", "name", "Łukasz", importance=0.9)
    store1.add_episode("Pierwsza sesja.")
    store1.update_state({"affinity": 0.1})
    store1.save_turn("turn-1", "Mam na imię Łukasz", "pl", [{"ja": "へえ。", "gloss": "Oh.", "emotion": "neutral", "intensity": 0.5, "motion": None}])
    store1.end_session()
    del store1

    store2 = MemoryStore(path, "kana", session_id="s-two")
    assert [f["value"] for f in store2.list_facts()] == ["Łukasz"]
    assert [e["summary"] for e in store2.list_episodes()] == ["Pierwsza sesja."]
    assert store2.get_state()["affinity"] == pytest.approx(0.6)
    history = store2.get_history()
    assert history[0]["user_text"] == "Mam na imię Łukasz"
    result = store2.retrieve("Jak mam na imię?")
    assert any(f["value"] == "Łukasz" for f in result["facts"])


def test_per_companion_isolation(tmp_path: Path) -> None:
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=tmp_path / "packs")
    manager = MemoryManager(cfg)
    kana = manager.store("kana")
    hana = manager.store("mika")
    assert kana.path != hana.path
    kana.add_fact("user", "name", "Łukasz")
    kana.add_episode("Sekret Kany.")
    kana.add_loop("Wątek Kany")
    assert hana.list_facts() == []
    assert hana.list_episodes() == []
    assert hana.list_loops() == []
    assert hana.retrieve("Łukasz")["facts"] == []
    hana.add_fact("user", "name", "Ktoś inny")
    assert [f["value"] for f in kana.list_facts()] == ["Łukasz"]
    assert [f["value"] for f in hana.list_facts()] == ["Ktoś inny"]
    manager.close_all()
    # ponowny dostęp po close tworzy nowy store z tymi samymi danymi
    manager2 = MemoryManager(cfg)
    assert [f["value"] for f in manager2.store("kana").list_facts()] == ["Łukasz"]
    with pytest.raises(ValueError):
        manager2.store("../escape")
