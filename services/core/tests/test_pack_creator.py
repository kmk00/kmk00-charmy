"""Testy kreatora postaci (M3-10): generator paczki + WS pack.create."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from charmy_core.config import Config
from charmy_core.pack_creator import ARCHETYPES, create_pack
from charmy_core.pack_transfer import PackTransferError
from charmy_core.packs import load_packs
from charmy_core.server import create_app

from conftest import hello, send


def _cfg(tmp_path: Path, packs_dir: Path, data_name: str = "data") -> Config:
    return Config(
        repo_root=tmp_path,
        data_dir=tmp_path / data_name,
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        autonomy_tick_s=0.05,
    )


def _spec(**overrides):
    base = {
        "id": "yuki",
        "name": "Yuki Amamiya",
        "tagline": "Nocna bibliotekarka o ciepłym głosie i ciętej ironii.",
        "adult": True,
        "relationship": {"mode": "friend", "canon": "original"},
        "avatar": {"type": "vrm"},
        "voice": {"engine": "qwen3-tts", "placeholder_voice": "Ono_Anna"},
        "llm": {"provider": "opencode-go", "model": "deepseek-v4.1-flash"},
        "bubble": {"language": "pl"},
        "persona": {"archetype": "tajemnicza", "background": "Prowadzi nocną czytelnię w starym mieście."},
    }
    base.update(overrides)
    return base


def test_create_pack_generates_valid_pack(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    res = create_pack(cfg, _spec(), existing_ids={"kana", "mika"})
    assert res["ok"] is True and res["kind"] == "pack_create" and res["id"] == "yuki"
    assert res["overwritten"] is False and res["files"] == ["events.yaml", "examples.jsonl", "pack.yaml", "persona.md"]
    assert res["personaChars"] > 200 and res["examplesCount"] == 4
    assert res["avatar"] == {"type": "vrm", "model": "vrm-sample"}
    assert res["llm"] == {"provider": "opencode-go", "model": "deepseek-v4.1-flash"}

    packs, problems = load_packs(cfg.packs_dir)
    assert problems == []
    pack = packs["yuki"]
    assert pack.name == "Yuki Amamiya" and pack.adult is True
    assert pack.relationship == {"mode": "friend", "canon": "original", "boundaries": []}
    assert pack.avatar == {"type": "vrm", "model": "vrm-sample", "scale": 1.0}
    assert pack.voice["engine"] == "qwen3-tts" and pack.voice["mode"] == "placeholder"
    assert pack.voice["refAudio"] is None and pack.voice["refText"] is None
    assert pack.bubble == {"language": "pl"}
    assert pack.llm == {"provider": "opencode-go", "model": "deepseek-v4.1-flash"}
    assert pack.greeting is not None and pack.greeting["emotion"] == "soft"
    assert len(pack.examples) == 4
    assert set(pack.events["reactions"]) == {"poke_head", "poke_cheek", "poke_body", "pat", "drag_start", "drag_end"}
    assert all(len(v["variants"]) >= 3 for v in pack.events["reactions"].values())
    assert "Nocna czytelnicza" in pack.persona_text or "czytelnię" in pack.persona_text
    assert not list(cfg.packs_dir.glob(".create-*")) and not list(cfg.packs_dir.glob(".backup-create-*"))


def test_create_pack_supports_archetypes_and_custom_greeting(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    for idx, arch in enumerate(ARCHETYPES):
        cid = f"arch-{idx}"
        spec = _spec(
            id=cid,
            name=f"Postać {idx}",
            avatar={"type": "live2d"},
            greeting={
                "ja": "こんばんは。",
                "gloss": "Good evening.",
                "emotion": "teasing",
                "intensity": 0.7,
                "motion": "nod",
            },
            relationship={"mode": "mentor", "canon": "original"},
        )
        spec["persona"] = {"archetype": arch}
        res = create_pack(cfg, spec)
        assert res["ok"] is True and res["avatar"] == {"type": "live2d", "model": "haru"}
    packs, problems = load_packs(cfg.packs_dir)
    assert problems == []
    yuki = packs["arch-0"]
    assert yuki.greeting == {
        "ja": "こんばんは。",
        "gloss": "Good evening.",
        "emotion": "teasing",
        "intensity": 0.7,
        "motion": "nod",
    }
    assert "mentorka" in yuki.persona_text.lower() or "mentorka" in yuki.persona_text or "mentork" in yuki.persona_text.lower()


def test_create_pack_validation_and_overwrite(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    with pytest.raises(PackTransferError) as exc:
        create_pack(cfg, _spec(id="Zły Id"))
    assert exc.value.code == "pack_invalid" and exc.value.problems

    with pytest.raises(PackTransferError) as exc:
        create_pack(cfg, _spec(id="rom", adult=False, relationship={"mode": "romance", "canon": "original"}))
    assert exc.value.code == "pack_invalid" and any("romance" in p for p in exc.value.problems)

    with pytest.raises(PackTransferError) as exc:
        create_pack(cfg, _spec(id="badav", avatar={"type": "vrm", "model": "other.vrm"}))
    assert exc.value.code == "pack_invalid"

    # kolidujące id: błąd z needs_overwrite, potem nadpisanie
    assert create_pack(cfg, _spec(id="yuki", name="Pierwsza Yuki"))["ok"] is True
    with pytest.raises(PackTransferError) as exc2:
        create_pack(cfg, _spec(id="yuki", name="Druga Yuki"))
    assert exc2.value.code == "pack_exists" and exc2.value.needs_overwrite is True
    res = create_pack(cfg, _spec(id="yuki", name="Druga Yuki"), overwrite=True)
    assert res["ok"] is True and res["overwritten"] is True and res["warnings"]
    packs, _ = load_packs(cfg.packs_dir)
    assert packs["yuki"].name == "Druga Yuki"
    # nadpisanie istniejącej paczki z katalogu (kana)
    assert create_pack(cfg, _spec(id="kana", name="Nowa Kana"), overwrite=True)["overwritten"] is True

    # własna persona i powitanie puste -> domyślne
    long_persona = "Jesteś spokojną, ciekawą świata postacią. " * 5
    res2 = create_pack(
        cfg,
        _spec(
            id="custom",
            personaText=long_persona,
            greeting={"ja": "", "gloss": ""},
            voice={"engine": "voxcpm2"},
        ),
    )
    assert res2["ok"] is True
    assert any("VoxCPM2" in w for w in res2["warnings"])
    packs, _ = load_packs(cfg.packs_dir)
    assert packs["custom"].persona_text == long_persona.strip()
    assert packs["custom"].greeting["ja"] == "……はじめまして。よろしくね。"


def test_ws_pack_create_flow(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "pack.create", _spec())
            events = []
            result = None
            for _ in range(30):
                ev = ws.receive_json()
                events.append(ev)
                if ev.get("type") == "pack.create.result":
                    result = ev["payload"]
                    break
            assert result is not None and result["ok"] is True
            assert result["kind"] == "pack_create" and result["id"] == "yuki"
            assert any(e.get("type") == "snapshot" and any(c["id"] == "yuki" for c in e["payload"]["companions"]) for e in events)

            # powtórny create bez overwrite -> needsOverwrite
            send(ws, "pack.create", _spec())
            refused = None
            for _ in range(20):
                ev = ws.receive_json()
                if ev.get("type") == "pack.create.result":
                    refused = ev["payload"]
                    break
            assert refused is not None and refused["ok"] is False
            assert refused["code"] == "pack_exists" and refused["needsOverwrite"] is True

            # z overwrite -> OK
            send(ws, "pack.create", {**_spec(), "overwrite": True})
            overwritten = None
            for _ in range(20):
                ev = ws.receive_json()
                if ev.get("type") == "pack.create.result":
                    overwritten = ev["payload"]
                    break
            assert overwritten is not None and overwritten["ok"] is True and overwritten["overwritten"] is True
