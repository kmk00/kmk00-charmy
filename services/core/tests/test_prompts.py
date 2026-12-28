"""Testy budowy promptów (persona, przykłady, stan, pamięć, historia, czas)."""

from __future__ import annotations

import json
from pathlib import Path

from charmy_core.config import Config
from charmy_core.packs import load_packs
from charmy_core.parser import Line
from charmy_core.prompts import (
    build_chat_messages,
    build_director_messages,
    build_extraction_messages,
    format_memory_section,
)
from charmy_core.settings import SettingsManager


def _load(tmp_path: Path, packs_dir: Path):
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=packs_dir, token="t")
    settings = SettingsManager(cfg)
    packs, _ = load_packs(packs_dir)
    return packs, settings


def test_chat_prompt_contains_all_sections(tmp_path: Path, packs_dir: Path) -> None:
    packs, settings = _load(tmp_path, packs_dir)
    pack = packs["kana"]
    eff = settings.effective(pack)
    state = {"affinity": 0.7, "trust": 0.4, "annoyance": 0.2, "energy": 0.6, "valence": 0.3}
    retrieval = {
        "facts": [
            {"subject": "user", "predicate": "name", "value": "Łukasz", "importance": 0.9, "valid_to": None},
            {"subject": "user", "predicate": "likes", "value": "herbata", "importance": 0.7, "valid_to": None},
        ],
        "episodes": [{"ts": "2026-12-20T10:00:00+00:00", "summary": "Rozmawiali o aktorstwie.", "importance": 0.6}],
        "loops": [{"text": "Zapytać o egzamin", "due_at": "2026-12-30", "status": "open"}],
    }
    history = [
        {"user_text": f"wiadomość {i}", "lines": [{"ja": f"へんじ{i}", "gloss": f"reply {i}", "emotion": "soft", "intensity": 0.5, "motion": None}]}
        for i in range(15)
    ]
    messages = build_chat_messages(
        pack, eff, state, retrieval, history, "Ostatnie pytanie?", {"time": "2026-12-28 14:00 (Monday, afternoon)", "active_app": "code"}
    )
    assert messages[0]["role"] == "system"
    system = messages[0]["content"]
    assert "JSON Lines ONLY" in system
    assert "ALWAYS reply in natural spoken Japanese" in system
    assert 'Write "gloss" as a natural English rendering' in system
    assert "1 to 3 lines" in system
    assert "Jesteś kana" in system  # persona.md
    assert "Few-shot examples" in system
    assert "FIRST line is spoken immediately" in system
    assert "Vary your opening lines" in system
    assert system.count("Example ") <= 6
    assert "affinity=0.70" in system
    assert "Łukasz" in system and "herbata" in system
    assert "Rozmawiali o aktorstwie" in system
    assert "Zapytać o egzamin" in system
    assert "2026-12-28 14:00" in system
    assert "active application (window class): code" in system
    assert "boundaries" in system
    # historia: ostatnie 12 tur + bieżąca wiadomość
    user_msgs = [m["content"] for m in messages if m["role"] == "user"]
    assert user_msgs[0] == "wiadomość 3"
    assert user_msgs[-1] == "Ostatnie pytanie?"
    assert len(user_msgs) == 13
    assistant_msgs = [m for m in messages if m["role"] == "assistant"]
    assert len(assistant_msgs) == 12
    # asystent w historii używa formatu JSON Lines
    parsed = json.loads(assistant_msgs[-1]["content"])
    assert parsed["ja"].startswith("へんじ")


def test_examples_include_all_pack_examples_and_respect_cap(tmp_path: Path, packs_dir: Path) -> None:
    packs, settings = _load(tmp_path, packs_dir)
    pack = packs["kana"]
    eff = settings.effective(pack)
    messages = build_chat_messages(pack, eff, {}, {"facts": [], "episodes": [], "loops": []}, [], "hej")
    assert messages[0]["content"].count("Example ") == min(len(pack.examples), 20)
    pack.examples = [pack.examples[i % len(pack.examples)] for i in range(70)]
    messages = build_chat_messages(pack, eff, {}, {"facts": [], "episodes": [], "loops": []}, [], "hej")
    assert messages[0]["content"].count("Example ") == 20


def test_full_persona_bible_is_not_truncated(tmp_path: Path, packs_dir: Path) -> None:
    packs, settings = _load(tmp_path, packs_dir)
    pack = packs["kana"]
    eff = settings.effective(pack)
    # persony w prawdziwych paczkach mają >12 tys. znaków; kiedyś ucinało je na 9000
    pack.persona_text = "BIBLE " * 2200 + "OSTATNIA_LINIA_BIBLII"
    assert len(pack.persona_text) > 12000
    messages = build_chat_messages(pack, eff, {}, {"facts": [], "episodes": [], "loops": []}, [], "hej")
    system = messages[0]["content"]
    assert "OSTATNIA_LINIA_BIBLII" in system
    assert "BIBLE " in system


def test_gloss_language_switch(tmp_path: Path, packs_dir: Path) -> None:
    packs, settings = _load(tmp_path, packs_dir)
    pack = packs["kana"]
    settings.update_companion("kana", {"bubble": {"language": "pl"}})
    messages = build_chat_messages(pack, settings.effective(pack), {}, {"facts": [], "episodes": [], "loops": []}, [], "hej")
    assert 'Write "gloss" as a natural Polish rendering' in messages[0]["content"]
    settings.update_companion("kana", {"bubble": {"language": "ja"}})
    messages = build_chat_messages(pack, settings.effective(pack), {}, {"facts": [], "episodes": [], "loops": []}, [], "hej")
    assert 'Write "gloss" in Japanese' in messages[0]["content"]


def test_memory_section_no_memories_hint() -> None:
    text = format_memory_section({"facts": [], "episodes": [], "loops": []})
    assert "never invent memories" in text
    assert "No stored memories" in text


def test_extraction_prompt_marker(tmp_path: Path, packs_dir: Path) -> None:
    packs, _ = _load(tmp_path, packs_dir)
    pack = packs["kana"]
    messages = build_extraction_messages(pack, "Mam na imię Łukasz", [Line(ja="へえ。", gloss="Oh.")], {"affinity": 0.5})
    assert "MEMORY_EXTRACTOR" in messages[0]["content"]
    assert "USER: Mam na imię Łukasz" in messages[1]["content"]
    assert "ASSISTANT (ja): へえ。" in messages[1]["content"]
    assert "MEMORY_EXTRACTOR" not in messages[1]["content"]


def test_director_prompt_marker(tmp_path: Path, packs_dir: Path) -> None:
    packs, settings = _load(tmp_path, packs_dir)
    pack = packs["kana"]
    messages = build_director_messages(
        pack,
        settings.effective(pack),
        "return",
        {"affinity": 0.5},
        {"idleSeconds": 0, "activeApp": "code"},
        {"facts": [], "episodes": [], "loops": []},
        ["前のセリフ"],
        "2026-12-28 02:00 (Monday)",
    )
    assert "AUTONOMY_DIRECTOR" in messages[0]["content"]
    assert "TRIGGER: return" in messages[1]["content"]
    assert "前のセリフ" in messages[1]["content"]
    assert "JSON only" in messages[1]["content"]
