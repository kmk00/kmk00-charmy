"""Testy edytora persony (M3-02): walidacja, podgląd promptu, test LLM, zapis do paczki."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from charmy_core import persona_editor
from charmy_core.config import Config
from charmy_core.packs import load_packs
from charmy_core.persona_editor import (
    MAX_EXAMPLES,
    MAX_PERSONA_CHARS,
    PersonaEditorError,
    is_strict_json_lines,
    normalize_draft,
    save_persona,
)
from charmy_core.server import create_app

from conftest import hello, send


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


def _line(ja: str = "そうなの？", gloss: str = "Really?", emotion: str = "teasing", intensity: float = 0.6, motion=None) -> dict:
    return {"ja": ja, "gloss": gloss, "emotion": emotion, "intensity": intensity, "motion": motion}


def _example(user: str = "Cześć!", lines: list | None = None) -> dict:
    return {"user": user, "lines": lines if lines is not None else [_line()]}


def _valid_draft(pack, **overrides) -> dict:
    draft = {
        "name": pack.name,
        "tagline": pack.tagline,
        "personaText": pack.persona_text,
        "examples": copy.deepcopy(pack.examples),
    }
    draft.update(overrides)
    return draft


def _recv_until(ws, msg_type: str, limit: int = 30) -> tuple[dict, list[dict]]:
    events: list[dict] = []
    for _ in range(limit):
        ev = ws.receive_json()
        events.append(ev)
        if ev.get("type") == msg_type:
            return ev, events
    raise AssertionError(f"Nie doczekano się {msg_type}")


def test_normalize_draft_valid_and_errors(packs_dir: Path) -> None:
    packs, problems = load_packs(packs_dir)
    assert not problems
    pack = packs["kana"]
    draft, errs = normalize_draft(_valid_draft(pack), pack)
    assert errs == []
    assert draft["name"] == "Arima Kana" and len(draft["examples"]) == 3
    assert draft["examples"][0]["lines"][0]["intensity"] == 0.4

    # persona za długa: strict odrzuca, preview (non-strict) przyjmuje
    long_text = "あ" * (MAX_PERSONA_CHARS + 5)
    assert any("limit promptu" in e for e in normalize_draft(_valid_draft(pack, personaText=long_text), pack, strict_persona=True)[1])
    lax_draft, lax_errs = normalize_draft(_valid_draft(pack, personaText=long_text), pack, strict_persona=False)
    assert lax_errs == [] and len(lax_draft["personaText"]) == MAX_PERSONA_CHARS + 5

    assert any("pusta" in e for e in normalize_draft(_valid_draft(pack, personaText="   "), pack)[1])
    assert any("'name'" in e for e in normalize_draft(_valid_draft(pack, name="  "), pack)[1])
    assert any("'tagline'" in e for e in normalize_draft(_valid_draft(pack, tagline="x" * 301), pack)[1])
    assert any("examples" in e for e in normalize_draft(_valid_draft(pack, examples="nope"), pack)[1])
    assert any("co najmniej jeden" in e for e in normalize_draft(_valid_draft(pack, examples=[]), pack)[1])
    many = [_example(f"user {i}") for i in range(MAX_EXAMPLES + 1)]
    assert any("Maksymalnie 20" in e for e in normalize_draft(_valid_draft(pack, examples=many), pack)[1])

    bad_examples = [
        {"user": "", "lines": [_line()]},
        {"user": "x" * 501, "lines": [_line()]},
        {"user": "brak linii", "lines": []},
        {"user": "za dużo linii", "lines": [_line(), _line(), _line(), _line()]},
        {"user": "złe pola", "lines": [{"ja": "", "gloss": "", "emotion": "unknown", "intensity": 1.5, "motion": "fly"}]},
        {"user": "zła intensywność", "lines": [_line(intensity="abc")]},
        "not-a-dict",
    ]
    _draft, errs = normalize_draft(_valid_draft(pack, examples=bad_examples), pack)
    joined = "\n".join(errs)
    assert "Przykład 1: pole 'user' nie może być puste" in joined
    assert "Przykład 2: 'user' może mieć maks" in joined
    assert "Przykład 3: dodaj co najmniej jedną linię" in joined
    assert "Przykład 4: maksymalnie 3 linie" in joined
    assert "Przykład 5, linia 1: pole 'ja' nie może być puste" in joined
    assert "nieznana emocja 'unknown'" in joined
    assert "'intensity' musi być w zakresie 0–1" in joined
    assert "nieznany ruch 'fly'" in joined
    assert "Przykład 6, linia 1: 'intensity' musi być liczbą" in joined
    assert "Przykład 7: musi być obiektem" in joined
    # pusty motion i brak motion są dozwolone
    ok = _example("ok", [_line(motion=""), _line(motion="nod")])
    draft_ok, errs_ok = normalize_draft(_valid_draft(pack, examples=[ok]), pack)
    assert errs_ok == [] and draft_ok["examples"][0]["lines"][0]["motion"] is None
    assert draft_ok["examples"][0]["lines"][1]["motion"] == "nod"


def test_is_strict_json_lines() -> None:
    assert is_strict_json_lines('{"ja":"あ","gloss":"Oh"}\n{"ja":"い","gloss":"Eh"}') is True
    assert is_strict_json_lines('```json\n{"ja":"あ"}\n```') is False
    assert is_strict_json_lines('Sure!\n{"ja":"あ"}') is False
    assert is_strict_json_lines("plain text") is False
    assert is_strict_json_lines("") is False
    assert is_strict_json_lines('{"gloss":"no ja"}') is False


def test_ws_persona_get_preview_test_save_roundtrip(tmp_path: Path, packs_dir: Path) -> None:
    local_packs = tmp_path / "packs-live"
    shutil.copytree(packs_dir, local_packs)
    cfg = _cfg(tmp_path, local_packs)
    original_persona = (local_packs / "kana" / "persona.md").read_text(encoding="utf-8")
    mika_persona_before = (local_packs / "mika" / "persona.md").read_text(encoding="utf-8")
    app = create_app(cfg)

    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            # 1) odczyt
            send(ws, "persona.get", {"companionId": "kana"})
            got, _ = _recv_until(ws, "persona.result")
            payload = got["payload"]
            assert payload["ok"] is True and payload["companionId"] == "kana" and payload["name"] == "Arima Kana"
            assert payload["personaText"] == original_persona.strip()
            assert len(payload["examples"]) == 3
            assert payload["limits"]["maxPersonaChars"] == MAX_PERSONA_CHARS
            assert payload["limits"]["maxExamples"] == MAX_EXAMPLES and payload["limits"]["maxLines"] == 3
            assert "teasing" in payload["limits"]["emotions"] and "nod" in payload["limits"]["motions"]

            send(ws, "persona.get", {"companionId": "nope"})
            bad, _ = _recv_until(ws, "persona.result")
            assert bad["payload"]["ok"] is False and bad["payload"]["code"] == "persona_not_found"

            # 2) draft z nową sekcją persony, nowym tagline i 4. przykładem
            new_example = _example("A co tam słychać w radiu?", [_line("ふふ、今日は静かな夜よ。", "Fufu, it's a quiet night today.", "soft", 0.5, None)])
            draft = {
                "companionId": "kana",
                "name": "Arima Kana (wersja testowa)",
                "tagline": "Nowy tagline z edytora.",
                "personaText": original_persona.strip() + "\n\nSEKCJA TESTOWA: lubisz zieloną herbatę i nie boisz się sceny.",
                "examples": copy.deepcopy(payload["examples"]) + [new_example],
            }

            # 3) podgląd promptu (offline)
            send(ws, "persona.preview", {**draft, "testText": "Hej Kana, co tam?"})
            prev, _ = _recv_until(ws, "persona.preview.result")
            pv = prev["payload"]
            assert pv["ok"] is True and pv["kind"] == "persona_preview"
            assert "SEKCJA TESTOWA: lubisz zieloną herbatę" in pv["systemPrompt"]
            assert "A co tam słychać w radiu?" in pv["systemPrompt"]
            assert "Arima Kana (wersja testowa)" in pv["systemPrompt"]
            assert pv["systemChars"] == len(pv["systemPrompt"]) and pv["approxTokens"] > 0
            assert pv["personaChars"] == len(draft["personaText"])
            assert pv["personaIncludedChars"] == len(draft["personaText"]) and pv["personaTruncated"] is False
            assert pv["examplesCount"] == 4 and pv["examplesIncluded"] == 4 and pv["examplesTruncated"] is False
            assert pv["testText"] == "Hej Kana, co tam?"

            # podgląd z za długą personą -> nie odrzuca, raportuje truncację
            send(ws, "persona.preview", {**draft, "personaText": "あ" * (MAX_PERSONA_CHARS + 50)})
            prev_long, _ = _recv_until(ws, "persona.preview.result")
            pl = prev_long["payload"]
            assert pl["ok"] is True and pl["personaTruncated"] is True
            assert pl["personaIncludedChars"] == MAX_PERSONA_CHARS and pl["personaChars"] == MAX_PERSONA_CHARS + 50

            # podgląd z błędnym draftem
            send(ws, "persona.preview", {**draft, "examples": []})
            prev_bad, _ = _recv_until(ws, "persona.preview.result")
            assert prev_bad["payload"]["ok"] is False and prev_bad["payload"]["problems"]

            # 4) test promptu (mock LLM z paczki testowej) — bez zapisu pamięci/historii
            send(ws, "persona.test", {**draft, "testText": "Hej Kana, co tam?"})
            test_ev, _ = _recv_until(ws, "persona.test.result")
            tr = test_ev["payload"]
            assert tr["ok"] is True and tr["kind"] == "persona_test"
            assert tr["provider"] == "mock" and tr["model"] == "mock-1"
            assert tr["userText"] == "Hej Kana, co tam?" and tr["jsonOk"] is True
            assert len(tr["lines"]) == 2
            assert tr["lines"][0]["ja"] == "ふうん、そういうことね。" and tr["lines"][0]["emotion"] == "thinking"
            assert tr["lines"][1]["gloss"] == "Well, not bad, I guess."
            assert tr["latencyMs"] >= 0 and tr["systemChars"] > 1000
            assert "ふうん、そういうことね。" in tr["raw"]
            project = app.state.orchestrator
            assert project.memory.store("kana").get_history(5) == []
            assert project.memory.store("kana").list_facts() == []

            send(ws, "persona.test", {**draft, "personaText": "  "})
            test_bad, _ = _recv_until(ws, "persona.test.result")
            assert test_bad["payload"]["ok"] is False and test_bad["payload"]["problems"]

            # 5) zapis z błędem (za długa persona) -> pliki bez zmian
            before_errors = {f: (local_packs / "kana" / f).read_bytes() for f in ("persona.md", "examples.jsonl", "pack.yaml")}
            send(ws, "persona.save", {**draft, "personaText": "あ" * (MAX_PERSONA_CHARS + 1)})
            save_bad, _ = _recv_until(ws, "persona.save.result")
            assert save_bad["payload"]["ok"] is False and save_bad["payload"]["code"] == "persona_invalid"
            assert save_bad["payload"]["problems"]
            for f, data in before_errors.items():
                assert (local_packs / "kana" / f).read_bytes() == data
            assert not (cfg.data_dir / "backups" / "packs").exists()

            # 6) poprawny zapis -> backup + pliki + snapshot + reload paczek
            send(ws, "persona.save", draft)
            save_ev, events = _recv_until(ws, "persona.save.result")
            sv = save_ev["payload"]
            assert sv["ok"] is True and sv["kind"] == "persona_save" and sv["companionId"] == "kana"
            assert sv["name"] == "Arima Kana (wersja testowa)" and sv["tagline"] == "Nowy tagline z edytora."
            assert sv["personaChars"] == len(draft["personaText"]) and sv["examplesCount"] == 4
            assert sv["backup"].startswith("backups/packs/kana-")
            snapshots = [e for e in events if e["type"] == "snapshot"]
            assert snapshots and any(c["name"] == "Arima Kana (wersja testowa)" for c in snapshots[-1]["payload"]["companions"])

            backup_dir = cfg.data_dir / sv["backup"]
            assert (backup_dir / "persona.md").read_text(encoding="utf-8") == original_persona
            assert (backup_dir / "pack.yaml").is_file() and (backup_dir / "events.yaml").is_file()

            saved_persona = (local_packs / "kana" / "persona.md").read_text(encoding="utf-8")
            assert "SEKCJA TESTOWA: lubisz zieloną herbatę" in saved_persona
            example_lines = [json.loads(line) for line in (local_packs / "kana" / "examples.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
            assert len(example_lines) == 4 and example_lines[3]["user"] == "A co tam słychać w radiu?"
            assert example_lines[3]["lines"][0]["emotion"] == "soft"
            raw_yaml = yaml.safe_load((local_packs / "kana" / "pack.yaml").read_text(encoding="utf-8"))
            assert raw_yaml["name"] == "Arima Kana (wersja testowa)" and raw_yaml["tagline"] == "Nowy tagline z edytora."
            assert raw_yaml["relationship"]["mode"] == "friend" and raw_yaml["voice"]["engine"] == "qwen3-tts"
            # druga postać nietknięta
            assert (local_packs / "mika" / "persona.md").read_text(encoding="utf-8") == mika_persona_before

            reloaded, problems = load_packs(local_packs)
            assert not problems and reloaded["kana"].name == "Arima Kana (wersja testowa)"
            assert "SEKCJA TESTOWA" in reloaded["kana"].persona_text and len(reloaded["kana"].examples) == 4
            assert "kana" in project.packs and project.packs["kana"].name == "Arima Kana (wersja testowa)"

            send(ws, "persona.get", {"companionId": "kana"})
            got2, _ = _recv_until(ws, "persona.result")
            assert got2["payload"]["name"] == "Arima Kana (wersja testowa)" and len(got2["payload"]["examples"]) == 4
            assert "SEKCJA TESTOWA" in got2["payload"]["personaText"]


def test_save_persona_rolls_back_when_validation_fails(tmp_path: Path, packs_dir: Path, monkeypatch) -> None:
    local_packs = tmp_path / "packs-rb"
    shutil.copytree(packs_dir, local_packs)
    cfg = _cfg(tmp_path, local_packs)
    packs, _ = load_packs(local_packs)
    pack = packs["kana"]
    draft = _valid_draft(pack, name="Zmieniona nazwa", personaText=pack.persona_text + "\nNOWY TEKST")
    before = {f: (local_packs / "kana" / f).read_bytes() for f in ("persona.md", "examples.jsonl", "pack.yaml")}

    def fake_load_pack(pack_dir: Path):
        return None, ["symulowany błąd walidacji"]

    monkeypatch.setattr(persona_editor, "load_pack", fake_load_pack)
    with pytest.raises(PersonaEditorError) as exc:
        save_persona(cfg, packs, "kana", draft)
    assert "symulowany błąd walidacji" in str(exc.value) and exc.value.problems == ["symulowany błąd walidacji"]
    for f, data in before.items():
        assert (local_packs / "kana" / f).read_bytes() == data
