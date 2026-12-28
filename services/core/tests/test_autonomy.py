"""Testy jednostkowe autonomii (wstrzykiwany zegar/losowość, atrapa orkiestratora)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from charmy_core.autonomy import AutonomyManager
from charmy_core.config import Config
from charmy_core.llm import LLMService, MockProvider
from charmy_core.memory import MemoryManager
from charmy_core.packs import load_packs
from charmy_core.settings import SettingsError, SettingsManager

from conftest import write_pack


class FakeHub:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    async def broadcast(self, msg_type: str, payload: dict[str, Any]) -> None:
        self.events.append((msg_type, payload))

    async def send_to(self, client: Any, msg_type: str, payload: dict[str, Any]) -> None:
        self.events.append((msg_type, payload))


class FakeOrchestrator:
    def __init__(self, config: Config, packs_dir: Path, *, speak: bool = False, turn_active: bool = False) -> None:
        self.settings = SettingsManager(config)
        self.packs, _ = load_packs(packs_dir)
        self.active_companion_id = sorted(self.packs)[0]
        self.memory = MemoryManager(config)
        self.mock = MockProvider(autonomy_speak=speak)
        self.llm = LLMService(config, self.settings, providers={"mock": self.mock})
        self.hub = FakeHub()
        self.turn_active = turn_active
        self.autonomy_turns: list[tuple[str, list[Any]]] = []

    def is_turn_active(self) -> bool:
        return self.turn_active

    async def start_autonomy_turn(self, trigger: str, lines: list[Any]) -> bool:
        if self.turn_active:
            return False
        self.autonomy_turns.append((trigger, lines))
        return True


def _ts(year: int, month: int, day: int, hour: int, minute: int = 0) -> float:
    return datetime(year, month, day, hour, minute).timestamp()


def _make(tmp_path: Path, speech: dict | None = None, *, speak: bool = False, trigger_list: list[str] | None = None):
    packs_root = tmp_path / "packs"
    write_pack(
        packs_root,
        "kana",
        triggers=trigger_list if trigger_list is not None else ["startup", "return", "idle", "late_night", "active_app", "open_loop"],
        apps=["code", "spotify"],
    )
    cfg = Config(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=packs_root,
        autonomy_tick_s=60.0,
        autonomy_startup_delay_s=4.0,
        token="t",
    )
    if speech:
        cfg = Config(**{**cfg.__dict__, "data_dir": tmp_path / "data"})
    orch = FakeOrchestrator(cfg, packs_root, speak=speak)
    if speech:
        for key, value in speech.items():
            orch.settings.update_global({key: value})
    clock = {"now": _ts(2026, 12, 28, 14, 0)}
    rand = {"value": 0.0}
    mgr = AutonomyManager(orch, cfg, clock=lambda: clock["now"], random_fn=lambda: rand["value"])
    return mgr, orch, clock, rand


def _decisions(orch: FakeOrchestrator) -> list[dict[str, Any]]:
    return [payload for msg_type, payload in orch.hub.events if msg_type == "autonomy.decision"]


@pytest.mark.asyncio
async def test_startup_once_and_skipped_when_greeting_handled(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    await mgr.tick()  # przed delay
    assert _decisions(orch) == []
    clock["now"] += 5
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1
    assert decisions[0]["trigger"] == "startup"
    assert decisions[0]["speak"] is False
    await mgr.tick()
    assert len(_decisions(orch)) == 1  # tylko raz

    # powitanie obsłużone -> startup pomijany
    mgr2, orch2, clock2, _ = _make(tmp_path / "b", speak=False)
    mgr2.notify_greeting_handled("kana")
    clock2["now"] += 10
    await mgr2.tick()
    assert _decisions(orch2) == []
    # nawet po ponownej aktywacji (bez powitania) startup już nie wraca
    mgr2.on_companion_activated("kana")
    await mgr2.tick()
    assert _decisions(orch2) == []


@pytest.mark.asyncio
async def test_idle_threshold_cooldown_probability_and_speak(tmp_path: Path) -> None:
    mgr, orch, clock, rand = _make(tmp_path, speak=True)
    mgr._startup_done = True  # izolujemy trigger idle
    # poniżej progu
    mgr.on_context({"idleSeconds": 800})
    await mgr.tick()
    assert _decisions(orch) == []
    # powyżej progu, ale losowanie nie przechodzi
    mgr.on_context({"idleSeconds": 1000})
    rand["value"] = 0.9
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1
    assert decisions[0] == {**decisions[0], "trigger": "idle", "speak": False, "reason": "idle_probability"}
    assert orch.autonomy_turns == []
    # w cooldownie (1500 s) nawet przy sprzyjającym losowaniu nic
    rand["value"] = 0.0
    clock["now"] += 600
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    # po cooldownie losowanie przechodzi -> dyrektor mówi
    clock["now"] += 1000
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 2
    assert decisions[1]["trigger"] == "idle"
    assert decisions[1]["speak"] is True
    assert len(orch.autonomy_turns) == 1
    trigger, lines = orch.autonomy_turns[0]
    assert trigger == "idle"
    assert lines[0].ja == "……まだ起きてたの？"
    # log autonomy.jsonl
    log_lines = (tmp_path / "data" / "logs" / "autonomy.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(log_lines) == 2
    assert json.loads(log_lines[-1])["speak"] is True


@pytest.mark.asyncio
async def test_budgets_hourly_and_daily(tmp_path: Path) -> None:
    mgr, orch, clock, rand = _make(
        tmp_path,
        speech={"autonomy": {"hourlyBudget": 1, "dailyBudget": 3, "idleProbability": 1.0}},
        speak=True,
    )
    mgr._startup_done = True
    mgr.on_context({"idleSeconds": 1000})
    await mgr.tick()
    assert len(orch.autonomy_turns) == 1
    # kolejna próba w tej samej godzinie – budżet wyczerpany, brak decyzji
    clock["now"] += 1600
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    # po godzinie budżet wraca, ale daily (3) nadal pozwala
    clock["now"] += 3700
    await mgr.tick()
    assert len(orch.autonomy_turns) == 2
    # wyczerpanie dziennego: kolejne 3 próby po godzinie
    for _ in range(4):
        clock["now"] += 3700
        await mgr.tick()
    # nadal maks 3 mówiące tury w ciągu doby
    assert len(orch.autonomy_turns) == 3
    clock["now"] += 86400
    await mgr.tick()
    assert len(orch.autonomy_turns) == 4


@pytest.mark.asyncio
async def test_late_night_window_once_per_night(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    mgr._startup_done = True
    clock["now"] = _ts(2026, 12, 28, 0, 10)
    await mgr.tick()
    assert _decisions(orch) == []
    clock["now"] = _ts(2026, 12, 28, 0, 35)
    await mgr.tick()
    assert _decisions(orch)[-1]["trigger"] == "late_night"
    clock["now"] = _ts(2026, 12, 28, 2, 0)
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    clock["now"] = _ts(2026, 12, 28, 5, 0)
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    clock["now"] = _ts(2026, 12, 29, 3, 0)
    await mgr.tick()
    assert len(_decisions(orch)) == 2
    assert _decisions(orch)[-1]["trigger"] == "late_night"


@pytest.mark.asyncio
async def test_return_trigger_after_long_idle(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    orch.settings.update_companion("kana", {"autonomy": {"triggers": ["startup", "return", "active_app"]}})
    mgr._startup_done = True
    mgr.on_context({"idleSeconds": 2000, "activeApp": "notatnik"})
    await mgr.tick()
    assert _decisions(orch) == []
    mgr.on_context({"idleSeconds": 0, "activeApp": "notatnik"})
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1
    assert decisions[0]["trigger"] == "return"
    # cooldown 2700 s
    mgr.on_context({"idleSeconds": 1900})
    mgr.on_context({"idleSeconds": 0})
    clock["now"] += 1000
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    clock["now"] += 2000
    mgr.on_context({"idleSeconds": 1900})
    mgr.on_context({"idleSeconds": 0})
    await mgr.tick()
    assert len(_decisions(orch)) == 2


@pytest.mark.asyncio
async def test_active_app_trigger_with_cooldown(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    mgr._startup_done = True
    mgr.on_context({"idleSeconds": 5, "activeApp": "firefox"})
    await mgr.tick()
    assert _decisions(orch) == []
    mgr.on_context({"idleSeconds": 5, "activeApp": "Code"})
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1
    assert decisions[0]["trigger"] == "active_app"
    assert "Code" in orch.mock.last_messages[1]["content"]
    # ten sam app w cooldownie 900 s
    mgr.on_context({"idleSeconds": 5, "activeApp": "firefox"})
    mgr.on_context({"idleSeconds": 5, "activeApp": "Code"})
    clock["now"] += 300
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    # inna aplikacja z listy ma własny cooldown
    mgr.on_context({"idleSeconds": 5, "activeApp": "Spotify"})
    await mgr.tick()
    assert _decisions(orch)[-1]["trigger"] == "active_app"
    # po cooldownie Code znowu może
    clock["now"] += 1000
    mgr.on_context({"idleSeconds": 5, "activeApp": "firefox"})
    mgr.on_context({"idleSeconds": 5, "activeApp": "Code"})
    await mgr.tick()
    assert len(_decisions(orch)) == 3


@pytest.mark.asyncio
async def test_open_loop_trigger_once_per_day(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    mgr._startup_done = True
    orch.memory.store("kana").add_loop("Zapytać o egzamin", due_at="2026-12-01")
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1
    assert decisions[0]["trigger"] == "open_loop"
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    clock["now"] += 86400
    await mgr.tick()
    assert len(_decisions(orch)) == 2


@pytest.mark.asyncio
async def test_open_loop_upcoming_due_mentions_and_cooldown(tmp_path: Path) -> None:
    """M2-07: wątek nadchodzący (do 2 dni) uruchamia trigger; po wypowiedzeniu cooldown 20 h i licznik."""
    mgr, orch, clock, _ = _make(tmp_path, speak=True)
    mgr._startup_done = True
    store = orch.memory.store("kana")
    due_soon = store.add_loop("Zapytać o prezent urodzinowy", due_at="2026-12-28")  # dziś
    far = store.add_loop("Kupić bilety na koncert", due_at="2027-01-10")  # poza oknem 2 dni

    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1 and decisions[0]["trigger"] == "open_loop" and decisions[0]["speak"] is True
    assert [t for t, _ in orch.autonomy_turns] == ["open_loop"]
    # prompt dyrektora zawiera podpowiedź FOLLOW-UP i treść wątku, a nie odległy wątek
    director_user = orch.mock.last_messages[-1]["content"]
    assert "FOLLOW-UP:" in director_user and "Zapytać o prezent urodzinowy" in director_user
    assert "Kupić bilety na koncert" not in director_user
    loops = {l["id"]: l for l in store.list_loops()}
    assert loops[due_soon["id"]]["mention_count"] == 1 and loops[due_soon["id"]]["last_mentioned_at"] is not None
    assert loops[far["id"]]["mention_count"] == 0

    # ten sam dzień: bez kolejnej decyzji (raz dziennie)
    await mgr.tick()
    assert len(_decisions(orch)) == 1

    # następny dzień rano (15 h po wspomnieniu, < 20 h cooldownu): nowy dzień, ale wątek w cooldownie → cisza
    clock["now"] += 15 * 3600
    await mgr.tick()
    assert len(_decisions(orch)) == 1

    # następny dzień po południu (21 h po wspomnieniu): cooldown minął → wątek wraca, licznik rośnie
    clock["now"] += 6 * 3600
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 2 and decisions[1]["trigger"] == "open_loop"
    loops = {l["id"]: l for l in store.list_loops()}
    assert loops[due_soon["id"]]["mention_count"] == 2


@pytest.mark.asyncio
async def test_open_loop_silent_director_does_not_mark_mention(tmp_path: Path) -> None:
    """Gdy dyrektor milczy, wątek nie dostaje cooldownu (może zostać poruszony później)."""
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    mgr._startup_done = True
    loop = orch.memory.store("kana").add_loop("Zapytać o egzamin", due_at="2026-12-27")
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1 and decisions[0]["trigger"] == "open_loop" and decisions[0]["speak"] is False
    row = {l["id"]: l for l in orch.memory.store("kana").list_loops()}[loop["id"]]
    assert row["mention_count"] == 0 and row["last_mentioned_at"] is None
    assert orch.autonomy_turns == []


@pytest.mark.asyncio
async def test_filters_dnd_mute_master_level_turn_active(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=True)
    mgr._startup_done = True
    mgr.on_context({"idleSeconds": 1000})

    mgr.set_muted(True)
    await mgr.tick()
    assert _decisions(orch) == []
    assert mgr.snapshot()["muted"] is True
    mgr.set_muted(False)

    mgr.set_dnd(15)
    assert mgr.snapshot()["dndUntil"] is not None
    await mgr.tick()
    assert _decisions(orch) == []
    clock["now"] += 15 * 60 + 1
    assert mgr.snapshot()["dndUntil"] is None
    # DND minął, ale budżet/dyrektor nadal może zadziałać
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    mgr.set_dnd(0)
    assert mgr.snapshot()["dndUntil"] is None

    # turn active blokuje
    mgr2, orch2, clock2, _ = _make(tmp_path / "b", speak=True)
    mgr2._startup_done = True
    mgr2.on_context({"idleSeconds": 1000})
    orch2.turn_active = True
    await mgr2.tick()
    assert _decisions(orch2) == []

    # master off
    mgr3, orch3, clock3, _ = _make(tmp_path / "c", speech={"autonomy": {"master": False}}, speak=True)
    mgr3._startup_done = True
    mgr3.on_context({"idleSeconds": 1000})
    await mgr3.tick()
    assert _decisions(orch3) == []

    # poziom off w paczce
    mgr4, orch4, clock4, _ = _make(tmp_path / "d", speak=True)
    mgr4._startup_done = True
    orch4.settings.update_companion("kana", {"autonomy": {"level": "off"}})
    mgr4.on_context({"idleSeconds": 1000})
    await mgr4.tick()
    assert _decisions(orch4) == []


@pytest.mark.asyncio
async def test_startup_delay_and_disabled(tmp_path: Path) -> None:
    packs_root = tmp_path / "packs"
    write_pack(packs_root, "kana")
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=packs_root, autonomy_disable=True)
    orch = FakeOrchestrator(cfg, packs_root)
    mgr = AutonomyManager(orch, cfg)
    await mgr.start()
    await mgr.tick()
    assert _decisions(orch) == []
    await mgr.stop()

    cfg2 = Config(repo_root=tmp_path, data_dir=tmp_path / "data2", packs_dir=packs_root, autonomy_startup_delay_s=4.0)
    orch2 = FakeOrchestrator(cfg2, packs_root)
    clock = {"now": _ts(2026, 12, 28, 14, 0)}
    mgr2 = AutonomyManager(orch2, cfg2, clock=lambda: clock["now"])
    await mgr2.tick()
    assert _decisions(orch2) == []
    clock["now"] += 4.5
    await mgr2.tick()
    assert _decisions(orch2)[0]["trigger"] == "startup"


@pytest.mark.asyncio
async def test_director_parse_error_and_busy_after_director(tmp_path: Path) -> None:
    packs_root = tmp_path / "packs"
    write_pack(packs_root, "kana")
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=packs_root, autonomy_startup_delay_s=0.0)
    orch = FakeOrchestrator(cfg, packs_root, speak=True)
    # dyrektor zwraca śmieci
    orch.mock.responder = lambda messages: "not json at all"
    clock = {"now": _ts(2026, 12, 28, 14, 0)}
    orch_mgr = AutonomyManager(orch, cfg, clock=lambda: clock["now"])
    await orch_mgr.tick()
    decision = _decisions(orch)[-1]
    assert decision["speak"] is False
    assert decision["reason"] == "parse_error"

    # dyrektor chce mówić, ale w międzyczasie ruszyła tura użytkownika
    mgr2, orch2, clock2, _ = _make(tmp_path / "b", speak=True)
    mgr2._startup_done = True
    mgr2.on_context({"idleSeconds": 1000})
    original_complete = orch2.mock.complete

    async def busy_complete(messages, model, options):
        result = await original_complete(messages, model, options)
        orch2.turn_active = True
        return result

    orch2.mock.complete = busy_complete  # type: ignore[method-assign]
    await mgr2.tick()
    decision2 = _decisions(orch2)[-1]
    assert decision2["speak"] is False
    assert decision2["reason"] == "user_turn_active"
    assert orch2.autonomy_turns == []


# ------------------------------------------------------------------ M2-08: autonomia v2


def _insert_user_turn(orch: FakeOrchestrator, ts_epoch: float) -> None:
    store = orch.memory.store("kana")
    ts = datetime.fromtimestamp(ts_epoch, tz=timezone.utc).isoformat(timespec="seconds")
    conn = sqlite3.connect(store.path)
    conn.execute("INSERT INTO sessions (id, started_at) VALUES ('s-test', ?) ON CONFLICT(id) DO NOTHING", (ts,))
    conn.execute(
        "INSERT INTO turns (session_id, turn_id, ts, role, user_text) VALUES ('s-test', 'turn-x', ?, 'user', 'hej')",
        (ts,),
    )
    conn.commit()
    conn.close()


@pytest.mark.asyncio
async def test_director_history_loaded_persisted_and_in_prompt(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    mgr._startup_done = True
    clock["now"] = _ts(2026, 12, 28, 0, 40)
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1 and decisions[0]["trigger"] == "late_night" and decisions[0]["speak"] is False
    snap = mgr.snapshot()
    assert snap["focusMode"] == "off"
    assert len(snap["history"]) == 1
    assert snap["history"][0]["trigger"] == "late_night" and snap["history"][0]["speak"] is False and snap["history"][0]["at"]

    # nowy menedżer (np. po restarcie) wczytuje historię z autonomy.jsonl
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=tmp_path / "packs", token="t")
    mgr2 = AutonomyManager(orch, cfg, clock=lambda: clock["now"], random_fn=lambda: 0.0)
    assert len(mgr2.snapshot()["history"]) == 1
    assert mgr2.snapshot()["history"][0]["trigger"] == "late_night"
    mgr2._startup_done = True

    # kolejna decyzja: prompt dyrektora zawiera historię, snapshot ma 2 wpisy (najnowszy pierwszy)
    clock["now"] = _ts(2026, 12, 29, 0, 40)
    await mgr2.tick()
    assert len(_decisions(orch)) == 2
    prompt = orch.mock.last_messages[-1]["content"]
    assert "RECENT AUTONOMY DECISIONS" in prompt
    assert "trigger=late_night" in prompt and "silent:" in prompt
    assert "mock: staying quiet" in prompt  # powód poprzedniej decyzji
    hist = mgr2.snapshot()["history"]
    assert len(hist) == 2 and hist[0]["trigger"] == "late_night" and hist[1]["trigger"] == "late_night"


@pytest.mark.asyncio
async def test_focus_mode_work_study_filters_triggers_and_prompt(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(tmp_path, speak=False)
    orch.settings.update_global({"autonomy": {"focusMode": "work"}})
    clock["now"] = _ts(2026, 12, 28, 0, 40)  # okno późnej nocy
    mgr.on_context({"idleSeconds": 2000, "activeApp": "Code"})
    await mgr.tick()
    # work: startup, late_night, active_app i idle są wyciszone
    assert _decisions(orch) == []
    assert mgr.snapshot()["focusMode"] == "work"

    # zaległy wątek nadal może się przebić i prompt zawiera instrukcję trybu pracy
    orch.memory.store("kana").add_loop("Zapytać o egzamin", due_at="2026-12-28")
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1 and decisions[0]["trigger"] == "open_loop"
    assert "FOCUS: Focus mode WORK" in orch.mock.last_messages[-1]["content"]

    # study: późna noc dozwolona, idle nadal nie
    orch.settings.update_global({"autonomy": {"focusMode": "study"}})
    clock["now"] = _ts(2026, 12, 29, 0, 40)
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 2 and decisions[-1]["trigger"] == "late_night"
    assert "FOCUS: Focus mode STUDY" in orch.mock.last_messages[-1]["content"]
    # w study idle nie przechodzi nawet przy sprzyjającym losowaniu
    mgr._startup_done = True
    mgr._late_night_done = "2026-12-29"
    mgr._open_loop_done = "2026-12-29"
    clock["now"] = _ts(2026, 12, 29, 14, 0)
    mgr.on_context({"idleSeconds": 1000})
    await mgr.tick()
    assert len(_decisions(orch)) == 2


@pytest.mark.asyncio
async def test_focus_relax_bonus_and_idle_after_recent_turn(tmp_path: Path) -> None:
    mgr, orch, clock, rand = _make(
        tmp_path,
        speech={"autonomy": {"idleProbability": 0.1, "idleThresholdS": 900}},
        speak=False,
        trigger_list=["idle"],
    )
    mgr._startup_done = True
    mgr.on_context({"idleSeconds": 1000})
    rand["value"] = 0.2  # > 0.10 → bez relaksu cisza
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 1 and decisions[0]["trigger"] == "idle" and decisions[0]["reason"] == "idle_probability"

    # świeża rozmowa (7 min) blokuje trigger idle, mimo minionego cooldownu
    clock["now"] += 1600
    rand["value"] = 0.05  # <= 0.10 → normalnie by się odezwała
    _insert_user_turn(orch, clock["now"] - 60)
    await mgr.tick()
    assert len(_decisions(orch)) == 1
    # po 7+ minutach od ostatniej wiadomości idle znowu działa
    clock["now"] += 400
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 2 and decisions[-1]["speak"] is False  # mock bez autonomy_speak → dyrektor milczy

    # focus=relax: 0.10 + 0.15 = 0.25 ≥ 0.20 → przechodzi; prompt z instrukcją RELAX
    orch.settings.update_global({"autonomy": {"focusMode": "relax"}})
    clock["now"] += 1600
    rand["value"] = 0.2
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 3 and decisions[-1]["trigger"] == "idle"
    assert "FOCUS: Focus mode RELAX" in orch.mock.last_messages[-1]["content"]


@pytest.mark.asyncio
async def test_min_gap_between_autonomous_utterances(tmp_path: Path) -> None:
    mgr, orch, clock, _ = _make(
        tmp_path,
        speech={"autonomy": {"hourlyBudget": 5, "dailyBudget": 10}},
        speak=True,
        trigger_list=["open_loop", "return"],
    )
    mgr._startup_done = True
    orch.memory.store("kana").add_loop("Zapytać o egzamin", due_at="2026-12-28")
    await mgr.tick()
    assert len(orch.autonomy_turns) == 1 and _decisions(orch)[-1]["trigger"] == "open_loop"
    # powrót po długiej nieobecności 30 s później — minimalny odstęp 900 s blokuje
    mgr.on_context({"idleSeconds": 2000})
    mgr.on_context({"idleSeconds": 0})
    clock["now"] += 30
    await mgr.tick()
    assert len(_decisions(orch)) == 1 and len(orch.autonomy_turns) == 1
    # po 900 s od ostatniej odzywki trigger return przechodzi
    clock["now"] += 900
    await mgr.tick()
    decisions = _decisions(orch)
    assert len(decisions) == 2 and decisions[-1]["trigger"] == "return" and len(orch.autonomy_turns) == 2


def test_settings_focus_mode_and_min_gap_validation(tmp_path: Path) -> None:
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=tmp_path / "packs", token="t")
    mgr = SettingsManager(cfg)
    assert mgr.global_values["autonomy"]["focusMode"] == "off" and mgr.global_values["autonomy"]["minGapS"] == 900
    mgr.update_global({"autonomy": {"focusMode": "work", "minGapS": 600}})
    assert mgr.global_values["autonomy"]["focusMode"] == "work" and mgr.global_values["autonomy"]["minGapS"] == 600.0
    with pytest.raises(SettingsError):
        mgr.update_global({"autonomy": {"focusMode": "party"}})
    with pytest.raises(SettingsError):
        mgr.update_global({"autonomy": {"minGapS": -1}})
    with pytest.raises(SettingsError):
        mgr.update_global({"autonomy": {"minGapS": "szybko"}})
    for mode in ("off", "study", "relax"):
        mgr.update_global({"autonomy": {"focusMode": mode}})
        assert mgr.global_values["autonomy"]["focusMode"] == mode
