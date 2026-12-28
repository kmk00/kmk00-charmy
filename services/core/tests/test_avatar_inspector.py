"""Testy inspektora mapowań awatarów (M3-03): katalog JSON + WS avatar.models."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from charmy_core.avatar_inspector import (
    MAPPINGS_RELPATH,
    REQUIRED_MOTIONS,
    AvatarCatalogError,
    load_avatar_catalog,
)
from charmy_core.config import EMOTIONS, Config
from charmy_core.server import create_app

from conftest import hello, send

REPO_ROOT = Path(__file__).resolve().parents[3]


def _real_mapping() -> dict:
    return json.loads((REPO_ROOT / MAPPINGS_RELPATH).read_text(encoding="utf-8"))


def _tmp_repo_with_mapping(tmp_path: Path, raw: dict | None) -> Path:
    repo = tmp_path / "repo"
    target = repo / MAPPINGS_RELPATH
    target.parent.mkdir(parents=True)
    if raw is not None:
        target.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    # skopiuj pliki modeli, żeby available było True
    src_assets = REPO_ROOT / "apps/desktop/public/avatars"
    if src_assets.is_dir():
        shutil.copytree(src_assets, repo / "apps/desktop/public/avatars")
    return repo


def test_real_catalog_is_complete_and_files_exist() -> None:
    catalog = load_avatar_catalog(REPO_ROOT)
    assert catalog["ok"] is True and catalog["errors"] == []
    assert catalog["source"] == str(MAPPINGS_RELPATH)
    models = {m["key"]: m for m in catalog["models"]}
    assert set(models) == {"live2d/haru", "vrm/vrm-sample"}
    for key, item in models.items():
        assert item["available"] is True and item["filesBytes"] > 0
        assert any(entry["path"].endswith(item["asset"].split("/")[-1]) for entry in item["files"])
        assert list(item["emotions"]) == list(EMOTIONS)
        assert all(motion in item["motions"] for motion in REQUIRED_MOTIONS)
        assert list(item["hitZones"]) == ["head", "cheek", "body"] if False else {"head", "cheek", "body"} <= set(item["hitZones"])
        for motion, spec in item["motions"].items():
            assert spec["durationS"] > 0 and spec["description"] and spec["mapping"]
        assert item["notes"] and item["emotionFormula"] and item["lookAt"]["description"]
    # Live2D: params + vowelForm, neutral baseline
    l2d = models["live2d/haru"]
    assert l2d["kind"] == "live2d" and "haru_greeter_t03.model3.json" in l2d["asset"]
    assert isinstance(l2d["neutral"], dict) and "ParamMouthForm" in l2d["neutral"]
    assert l2d["emotions"]["neutral"]["params"] == {}
    assert l2d["emotions"]["angry"]["params"]["ParamMouthForm"] == -0.9
    assert set(l2d["lipSync"]["vowelForm"]) == {"a", "i", "u", "e", "o"}
    assert set(l2d["hitZones"]) == {"head", "cheek", "body"}
    # VRM: expression weights + visemes
    vrm = models["vrm/vrm-sample"]
    assert vrm["kind"] == "vrm" and vrm["asset"].endswith("sample.vrm")
    assert vrm["expressionKeys"] == ["happy", "relaxed", "angry", "sad", "surprised"]
    for emotion in EMOTIONS:
        weights = vrm["emotions"][emotion]["weights"]
        assert weights and set(weights) <= set(vrm["expressionKeys"])
    assert vrm["lipSync"]["visemes"] == ["aa", "ih", "ou", "ee", "oh"]
    assert vrm["lipSync"]["vowelToPreset"]["a"] == "aa"
    assert vrm["emotions"]["angry"]["weights"] == {"angry": 0.95}


def test_catalog_validation_errors(tmp_path: Path) -> None:
    with pytest.raises(AvatarCatalogError):
        load_avatar_catalog(tmp_path)  # brak pliku

    repo = tmp_path / "bad-json"
    (repo / MAPPINGS_RELPATH).parent.mkdir(parents=True)
    (repo / MAPPINGS_RELPATH).write_text("{nie json", encoding="utf-8")
    with pytest.raises(AvatarCatalogError):
        load_avatar_catalog(repo)

    for bad in ({"models": {}}, {"schema": 2, "models": {"a": {}}}, {"schema": 1, "models": {}}):
        repo = _tmp_repo_with_mapping(tmp_path / f"case-{abs(hash(str(bad)))}", bad)
        with pytest.raises(AvatarCatalogError):
            load_avatar_catalog(repo)

    # model z brakami: zgłasza błędy, ale zwraca katalog z available=False
    raw = _real_mapping()
    broken = copy.deepcopy(raw)
    del broken["models"]["live2d/haru"]["emotions"]["angry"]
    del broken["models"]["live2d/haru"]["motions"]["nod"]
    broken["models"]["live2d/haru"]["asset"] = "apps/desktop/public/avatars/live2d/haru/missing.model3.json"
    del broken["models"]["vrm/vrm-sample"]["hitZones"]["cheek"]
    broken["models"]["vrm/vrm-sample"]["lipSync"].pop("visemes")
    repo = _tmp_repo_with_mapping(tmp_path / "broken", broken)
    catalog = load_avatar_catalog(repo)
    assert catalog["ok"] is True
    joined = "\n".join(catalog["errors"])
    assert "live2d/haru: brak pliku modelu" in joined
    assert "brak mapowań emocji: angry" in joined
    assert "brak mapowań ruchów: nod" in joined
    assert "vrm/vrm-sample: lipSync wymaga" in joined
    assert "vrm/vrm-sample: brak stref dotyku: cheek" in joined
    l2d = next(m for m in catalog["models"] if m["key"] == "live2d/haru")
    assert l2d["available"] is False
    vrm = next(m for m in catalog["models"] if m["key"] == "vrm/vrm-sample")
    assert vrm["available"] is True


def test_ws_avatar_models_returns_catalog(tmp_path: Path, packs_dir: Path) -> None:
    cfg = Config(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        autonomy_tick_s=0.05,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "avatar.models")
            ev = ws.receive_json()
            while ev.get("type") != "avatar.models.result":
                ev = ws.receive_json()
            payload = ev["payload"]
            assert payload["ok"] is True and payload["kind"] == "avatar.models"
            assert payload["errors"] == []
            keys = {m["key"] for m in payload["models"]}
            assert keys == {"live2d/haru", "vrm/vrm-sample"}
            l2d = next(m for m in payload["models"] if m["key"] == "live2d/haru")
            assert l2d["emotionsCount"] == 11 and l2d["motionsCount"] == 8
            assert l2d["filesBytes"] > 0 and l2d["available"] is True
            assert len(l2d["emotions"]["teasing"]["params"]) >= 6


def test_ws_avatar_models_reports_missing_catalog(tmp_path: Path, packs_dir: Path) -> None:
    cfg = Config(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        autonomy_tick_s=0.05,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "avatar.models")
            ev = ws.receive_json()
            while ev.get("type") != "avatar.models.result":
                ev = ws.receive_json()
            payload = ev["payload"]
            assert payload["ok"] is False and payload["code"] == "avatar_catalog_invalid"
            assert payload["detail"]
