"""Testy stanów postaci (M2-04): nastrój ze stanu relacji → prompt, długość, wyraz twarzy."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from charmy_core.character_state import (
    MOODS,
    MOOD_KEYS,
    apply_mood_to_line,
    apply_mood_to_lines,
    classify_mood,
    derive_mood,
    format_mood_prompt,
    mood_summary,
    normalize_state,
)
from charmy_core.config import DEFAULT_STATE, Config
from charmy_core.llm import MockProvider
from charmy_core.packs import load_packs
from charmy_core.parser import Line
from charmy_core.prompts import build_chat_messages, build_director_messages
from charmy_core.server import create_app
from charmy_core.settings import SettingsManager

from conftest import hello, recv_until_idle, recv_until_type, send


def _state(**overrides: float) -> dict[str, float]:
    return {**DEFAULT_STATE, **overrides}


# ------------------------------------------------------------------ normalizacja


def test_normalize_state_bounds_and_garbage() -> None:
    assert normalize_state(None) == {k: float(v) for k, v in DEFAULT_STATE.items()}
    assert normalize_state("nie-dict") == {k: float(v) for k, v in DEFAULT_STATE.items()}
    dirty = {
        "affinity": 1.7,
        "trust": -0.4,
        "annoyance": "0.8",
        "energy": float("nan"),
        "valence": True,  # bool to nie liczba
        "unknown": 0.9,
    }
    norm = normalize_state(dirty)
    assert set(norm) == set(DEFAULT_STATE)
    assert norm["affinity"] == 1.0 and norm["trust"] == 0.0 and norm["annoyance"] == 0.8
    assert norm["energy"] == DEFAULT_STATE["energy"]  # NaN → domyślna
    assert norm["valence"] == DEFAULT_STATE["valence"]  # bool → domyślna
    assert normalize_state({"energy": float("inf")})["energy"] == DEFAULT_STATE["energy"]


def test_default_state_is_calm() -> None:
    mood = derive_mood(dict(DEFAULT_STATE))
    assert mood["key"] == "calm" and mood["label"] == "spokojna"
    assert mood["maxLines"] == 3 and mood["neutralEmotion"] is None
    assert mood["intensityScale"] == 1.0
    assert mood["state"] == {k: float(v) for k, v in DEFAULT_STATE.items()}
    prompt = format_mood_prompt(dict(DEFAULT_STATE))
    assert "Current mood: calm (spokojna)." in prompt
    assert "never exceed 3" in prompt
    assert "Facial expression: any emotion that fits the line." in prompt
    assert "affinity=0.50 trust=0.50 annoyance=0.10 energy=0.70 valence=0.10" in prompt


# ------------------------------------------------------------------ klasyfikacja


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (_state(annoyance=0.6), "irritated"),
        (_state(annoyance=0.45, valence=0.1), "irritated"),
        (_state(annoyance=0.45, valence=0.3), "calm"),  # sama irytacja 0.45 bez niskiego nastroju nie wystarcza
        (_state(annoyance=0.5, valence=0.1), "irritated"),
        (_state(energy=0.35), "tired"),
        (_state(energy=0.2, annoyance=0.7), "irritated"),  # irytacja ma priorytet nad zmęczeniem
        (_state(energy=0.2, valence=0.02), "tired"),  # zmęczenie ma priorytet nad przygaszeniem
        (_state(valence=0.05), "down"),
        (_state(valence=0.0), "down"),
        (_state(valence=0.3, affinity=0.3, trust=0.4), "distant"),
        (_state(valence=0.4, affinity=0.3, trust=0.4), "distant"),
        (_state(valence=0.5, affinity=0.3, trust=0.4), "calm"),  # zdystansowana tylko przy niższym nastroju
        (_state(affinity=0.7, trust=0.65, valence=0.35), "warm"),
        (_state(affinity=0.7, trust=0.65, valence=0.35, energy=0.9), "warm"),  # ciepło ma priorytet nad energią
        (_state(energy=0.75, valence=0.35), "cheerful"),
        (_state(energy=0.9, valence=0.9, affinity=0.7, trust=0.65), "warm"),
        (_state(energy=0.9, valence=0.9), "cheerful"),
    ],
)
def test_classify_mood_table(state: dict[str, float], expected: str) -> None:
    assert classify_mood(state) == expected


def test_mood_stability_grid() -> None:
    """Każda kombinacja wartości brzegowych/śmieci daje poprawny, deterministyczny nastrój."""
    edge_values = [0.0, 0.35, 0.5, 0.65, 0.75, 1.0, -1.0, 2.0, "x", None, float("nan")]
    keys = list(DEFAULT_STATE.keys())
    seen: set[str] = set()
    for combo in itertools.product(edge_values, repeat=len(keys)):
        state = dict(zip(keys, combo))
        mood = derive_mood(state)
        assert mood["key"] in MOOD_KEYS
        seen.add(mood["key"])
        assert 1 <= mood["maxLines"] <= 3
        assert 0.75 <= mood["intensityScale"] <= 1.15
        assert mood["label"] == MOODS[mood["key"]]["label"]
        assert all(0.0 <= v <= 1.0 for v in mood["state"].values())
        prompt = format_mood_prompt(state)
        assert prompt == format_mood_prompt(state)  # deterministycznie
        assert "Current mood:" in prompt and "nan" not in prompt.lower() and "None" not in prompt
        lines = [Line(ja=f"台詞{i}", gloss=f"line {i}", emotion="neutral", intensity=1.0, motion=None) for i in range(4)]
        out = apply_mood_to_lines(lines, mood)
        assert 1 <= len(out) <= mood["maxLines"]
        assert all(0.05 <= ln.intensity <= 1.0 for ln in out)
        if mood["neutralEmotion"]:
            assert all(ln.emotion == mood["neutralEmotion"] for ln in out)
        else:
            assert all(ln.emotion == "neutral" for ln in out)
    assert seen == set(MOOD_KEYS)  # wszystkie nastroje osiągalne


# ------------------------------------------------------------------ prompt


def test_format_mood_prompt_irritated_and_tired() -> None:
    irritated = format_mood_prompt(_state(annoyance=0.7), effective_max_lines=3)
    assert "Current mood: irritated (zirytowana). Tone: short, clipped and prickly" in irritated
    assert "never exceed 2" in irritated  # limit nastroju, mimo eff.llm_max_lines=3
    assert "lean toward annoyed/angry/pout/teasing" in irritated
    assert "avoid soft/shy/happy" in irritated
    assert 'express neutral lines as "annoyed"' in irritated
    assert "scale intensity by about 1.10" in irritated
    assert "small, tense motions" in irritated

    tired = format_mood_prompt(_state(energy=0.2))
    assert "Current mood: tired (zmęczona)." in tired
    assert "never exceed 2" in tired
    assert "scale intensity by about 0.80" in tired
    assert "slow, minimal motions" in tired

    # twardszy limit konfiguracji (eff.llm_max_lines) wygrywa, gdy jest mniejszy
    assert "never exceed 1" in format_mood_prompt(_state(annoyance=0.7), effective_max_lines=1)
    # ... ale nie podnosi limitu nastroju
    assert "never exceed 2" in format_mood_prompt(_state(annoyance=0.7), effective_max_lines=3)


def test_mood_summary_for_panel_has_no_nested_state() -> None:
    summary = mood_summary(_state(energy=0.2))
    assert summary["key"] == "tired" and summary["label"] == "zmęczona"
    assert "state" not in summary
    assert summary["maxLines"] == 2 and summary["tone"] and summary["motionHint"]
    json.dumps(summary)  # serializowalne do WS


def test_chat_and_director_prompt_contain_mood(tmp_path: Path, packs_dir: Path) -> None:
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=packs_dir, token="t")
    settings = SettingsManager(cfg)
    packs, _ = load_packs(packs_dir)
    pack = packs["kana"]
    eff = settings.effective(pack)
    state = _state(annoyance=0.7)
    messages = build_chat_messages(pack, eff, state, {"facts": [], "episodes": [], "loops": []}, [], "Hej")
    system = messages[0]["content"]
    assert "Current mood: irritated (zirytowana)." in system
    assert "never exceed 2" in system
    assert 'express neutral lines as "annoyed"' in system
    assert "affinity=0.50 trust=0.50 annoyance=0.70 energy=0.70 valence=0.10" in system

    director = build_director_messages(
        pack, eff, "idle", state, {"idleSeconds": 300}, {"facts": [], "episodes": [], "loops": []}, [], "23:00"
    )
    user = director[-1]["content"]
    assert "MOOD: irritated (zirytowana)" in user and "Keep the message to 1-2 lines." in user


# ------------------------------------------------------------------ deterministyczny wpływ na linie


def test_apply_mood_to_line_and_lines() -> None:
    mood = derive_mood(_state(annoyance=0.7))  # irritated: ×1.10, neutral → annoyed, max 2
    neutral = Line(ja="そう。", gloss="I see.", emotion="neutral", intensity=0.6, motion="nod")
    out = apply_mood_to_line(neutral, mood)
    assert out is not neutral and neutral.emotion == "neutral"  # oryginał nietknięty
    assert out.emotion == "annoyed" and out.intensity == 0.66 and out.motion == "nod" and out.ja == "そう。"

    soft = Line(ja="……ありがと。", gloss="...Thanks.", emotion="soft", intensity=0.9, motion=None)
    out2 = apply_mood_to_line(soft, mood)
    assert out2.emotion == "soft"  # nie-neutralna emocja zostaje
    assert out2.intensity == 0.99

    calm = derive_mood(dict(DEFAULT_STATE))
    same = Line(ja="うん。", gloss="Yeah.", emotion="neutral", intensity=0.5, motion=None)
    assert apply_mood_to_line(same, calm) is same  # calm nic nie zmienia

    # skalowanie i przycięcie do granic
    tired = derive_mood(_state(energy=0.2))  # ×0.80
    assert apply_mood_to_line(Line(ja="a", gloss="a", emotion="neutral", intensity=0.05), tired).intensity == 0.05
    assert apply_mood_to_line(Line(ja="a", gloss="a", emotion="neutral", intensity=1.0), tired).intensity == 0.8

    lines = [Line(ja=f"l{i}", gloss=f"l{i}", emotion="neutral", intensity=0.5) for i in range(3)]
    trimmed = apply_mood_to_lines(lines, mood)
    assert [ln.ja for ln in trimmed] == ["l0", "l1"]
    assert all(ln.emotion == "annoyed" and ln.intensity == 0.55 for ln in trimmed)
    # max_lines z konfiguracji może tylko obniżyć limit
    assert len(apply_mood_to_lines(lines, mood, max_lines=1)) == 1
    assert len(apply_mood_to_lines(lines, mood, max_lines=3)) == 2


# ------------------------------------------------------------------ WS end-to-end


def _cfg(tmp_path: Path, packs_dir: Path) -> Config:
    return Config(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        extraction_timeout_s=2.0,
        autonomy_tick_s=0.05,
    )


def _three_neutral_lines(_messages: list[dict[str, str]]) -> str:
    return "\n".join(
        json.dumps({"ja": f"台詞{i}", "gloss": f"line {i}", "emotion": "neutral", "intensity": 0.6, "motion": "nod"}, ensure_ascii=False)
        for i in range(3)
    )


def test_ws_turn_uses_mood_for_length_expression_and_intensity(tmp_path: Path, packs_dir: Path) -> None:
    mock = MockProvider(responder=_three_neutral_lines)
    app = create_app(_cfg(tmp_path, packs_dir), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            orch = app.state.orchestrator
            orch.memory.store("kana").update_state({"annoyance": 0.55, "valence": -0.05})  # → irritated
            send(ws, "user.text", {"text": "Hej, co tam?"})
            events = recv_until_idle(ws)
            lines = [e["payload"] for e in events if e["type"] == "utterance.line"]
            assert len(lines) == 2  # limit nastroju (było 3)
            assert all(ln["emotion"] == "annoyed" and ln["intensity"] == 0.66 for ln in lines)
            assert all(ln["motion"] == "nod" for ln in lines)
            # prompt wysłany do modelu zawiera sekcję nastroju
            chat = next(
                call for call in mock.calls if "MEMORY_EXTRACTOR" not in call[0]["content"]
            )
            system = chat[0]["content"]
            assert "Current mood: irritated (zirytowana)." in system and "never exceed 2" in system

            send(ws, "memory.query", {"companionId": "kana"})
            snap = recv_until_type(ws, "memory.snapshot")[-1]["payload"]
            assert snap["mood"]["key"] == "irritated" and snap["mood"]["label"] == "zirytowana"
            assert snap["mood"]["maxLines"] == 2 and snap["mood"]["neutralEmotion"] == "annoyed"
            assert snap["state"]["annoyance"] == 0.65


def test_ws_turn_calm_keeps_three_lines_and_neutral(tmp_path: Path, packs_dir: Path) -> None:
    mock = MockProvider(responder=_three_neutral_lines)
    app = create_app(_cfg(tmp_path, packs_dir), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "Hej, co tam?"})
            events = recv_until_idle(ws)
            lines = [e["payload"] for e in events if e["type"] == "utterance.line"]
            assert len(lines) == 3
            assert all(ln["emotion"] == "neutral" and ln["intensity"] == 0.6 for ln in lines)
            chat = next(call for call in mock.calls if "MEMORY_EXTRACTOR" not in call[0]["content"])
            assert "Current mood: calm (spokojna)." in chat[0]["content"]
            send(ws, "memory.query", {"companionId": "kana"})
            snap = recv_until_type(ws, "memory.snapshot")[-1]["payload"]
            assert snap["mood"]["key"] == "calm" and snap["mood"]["neutralEmotion"] is None


def test_ws_extraction_updates_state_and_mood(tmp_path: Path, packs_dir: Path) -> None:
    def responder(messages: list[dict[str, str]]) -> str:
        system = messages[0]["content"]
        if "MEMORY_EXTRACTOR" in system:
            return json.dumps({"state_delta": {"affinity": 0.3, "trust": 0.3, "valence": 0.3}}, ensure_ascii=False)
        return _three_neutral_lines(messages)

    mock = MockProvider(responder=responder)
    app = create_app(_cfg(tmp_path, packs_dir), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            # przed ekstrakcją: stan domyślny → calm
            send(ws, "memory.query", {"companionId": "kana"})
            snap0 = recv_until_type(ws, "memory.snapshot")[-1]["payload"]
            assert snap0["mood"]["key"] == "calm"
            send(ws, "user.text", {"text": "Dzięki, że jesteś."})
            recv_until_idle(ws)
            # ekstrakcja po turze podnosi affinity/trust/valence → warm i broadcastuje memory.snapshot
            deadline_snap = None
            for _ in range(80):
                ev = ws.receive_json()
                if ev.get("type") == "memory.snapshot" and ev["payload"].get("mood", {}).get("key") == "warm":
                    deadline_snap = ev["payload"]
                    break
            assert deadline_snap is not None, "brak memory.snapshot z nastrojem warm po ekstrakcji"
            assert deadline_snap["state"]["affinity"] == pytest.approx(0.8)
            assert deadline_snap["state"]["trust"] == pytest.approx(0.8)
            assert deadline_snap["state"]["valence"] == pytest.approx(0.4)
            assert deadline_snap["mood"]["label"] == "ciepła" and deadline_snap["mood"]["maxLines"] == 3
