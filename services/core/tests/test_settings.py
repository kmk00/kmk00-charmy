"""Testy ustawień: scalanie, whitelist, persystencja atomowa, sekrety."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from charmy_core.packs import load_packs
from charmy_core.settings import SettingsError, SettingsManager


def test_merge_priority_defaults_pack_global_companion(make_config, packs_dir: Path) -> None:
    cfg = make_config()
    settings = SettingsManager(cfg)
    packs, _ = load_packs(packs_dir)
    kana = packs["kana"]

    eff = settings.effective(kana)
    assert eff.bubble_language == "en"
    assert eff.llm_provider == "mock"
    assert eff.llm_model == "mock-1"
    assert eff.llm_max_lines == 3
    assert eff.llm_fallback_enabled is True
    assert eff.llm_fallback_model == "mistral:latest"
    assert eff.voice["profile"] == "kana"
    assert eff.autonomy["level"] == "gentle"

    # globalny język dymka nadpisuje pack
    settings.update_global({"bubbleLanguage": "pl"})
    assert settings.effective(kana).bubble_language == "pl"
    assert settings.effective(packs["mika"]).bubble_language == "pl"

    # per companion nadpisuje globalny
    settings.update_companion("kana", {"bubble": {"language": "ja"}})
    assert settings.effective(kana).bubble_language == "ja"
    assert settings.effective(packs["mika"]).bubble_language == "pl"

    settings.update_companion(
        "kana",
        {"llm": {"provider": "ollama", "model": "qwen3.8:27b", "temperature": 0.7, "fallbackEnabled": False}},
    )
    eff = settings.effective(kana)
    assert eff.llm_provider == "ollama"
    assert eff.llm_model == "qwen3.8:27b"
    assert eff.llm_temperature == 0.7
    assert eff.llm_fallback_enabled is False


def test_pack_bubble_used_when_no_global_key(tmp_path: Path, make_config, packs_dir: Path) -> None:
    # hana ma w packu bubble.language=pl; globalny default en wygrywa zgodnie z priorytetem
    cfg = make_config(data_dir=tmp_path / "d")
    settings = SettingsManager(cfg)
    packs, _ = load_packs(packs_dir)
    assert settings.effective(packs["mika"]).bubble_language == "en"


def test_global_whitelist_validation(make_config) -> None:
    settings = SettingsManager(make_config())
    valid = {
        "bubbleLanguage": "ja",
        "pttHotkey": "F10",
        "asrLanguage": "pl",
        "llm": {"fallbackEnabled": False, "fallbackModel": "gemma-4-abliterated:e4b", "timeoutS": 90, "maxLines": 2},
        "opencode": {"baseUrl": "https://example.test/inference/go/"},
        "autonomy": {"master": False, "hourlyBudget": 2, "dailyBudget": 8, "idleProbability": 0.5},
        "privacy": {"screenCapture": True},
    }
    snap = settings.update_global(valid)
    assert snap["bubbleLanguage"] == "ja"
    assert snap["llm"]["fallbackEnabled"] is False
    assert snap["llm"]["timeoutS"] == 90.0
    assert snap["opencode"]["baseUrl"] == "https://example.test/inference/go"
    assert snap["autonomy"]["master"] is False
    assert snap["autonomy"]["hourlyBudget"] == 2
    assert snap["privacy"]["screenCapture"] is True

    bad_patches = [
        {"unknownField": 1},
        {"bubbleLanguage": "de"},
        {"pttHotkey": ""},
        {"asrLanguage": "fr"},
        {"llm": {"fallbackEnabled": "yes"}},
        {"llm": {"timeoutS": 1}},
        {"llm": {"hack": True}},
        {"opencode": {"baseUrl": "ftp://x"}},
        {"opencode": {"apiKeyMasked": "abc"}},
        {"autonomy": {"hourlyBudget": -1}},
        {"autonomy": {"master": 1}},
        {"privacy": {"screenCapture": "no"}},
        "not-a-dict",
    ]
    for patch in bad_patches:
        with pytest.raises(SettingsError):
            settings.update_global(patch)
    # stan nie zmienił się po błędnych patchach
    assert settings.global_values["bubbleLanguage"] == "ja"


def test_companion_whitelist_validation(make_config) -> None:
    settings = SettingsManager(make_config())
    valid = {
        "bubble": {"language": "pl"},
        "llm": {"provider": "opencode-go", "model": "gpt-5-mini", "maxLines": 2, "timeoutS": 45},
        "voice": {"mode": "clone", "refAudio": "data/voices/kana/ref.wav", "refText": "こんにちは", "placeholderVoice": "Ono_Anna"},
        "autonomy": {"level": "active", "triggers": ["startup", "idle", "active_app"], "apps": ["code", "spotify"]},
    }
    settings.update_companion("kana", valid)
    stored = settings.companion_overrides("kana")
    assert stored["bubble"]["language"] == "pl"
    assert stored["llm"]["provider"] == "opencode-go"
    assert stored["autonomy"]["apps"] == ["code", "spotify"]

    # deep merge: kolejny patch nie kasuje poprzednich pól
    settings.update_companion("kana", {"llm": {"model": "other-model"}})
    stored = settings.companion_overrides("kana")
    assert stored["llm"]["model"] == "other-model"
    assert stored["llm"]["provider"] == "opencode-go"
    assert stored["bubble"]["language"] == "pl"

    bad_patches = [
        {"bubble": {"language": "de"}},
        {"llm": {"provider": "openai"}},
        {"llm": {"maxLines": 5}},
        {"voice": {"mode": "magic"}},
        {"autonomy": {"level": "extreme"}},
        {"autonomy": {"triggers": ["unknown"]}},
        {"autonomy": {"apps": "code"}},
        {"unknown": {}},
    ]
    for patch in bad_patches:
        with pytest.raises(SettingsError):
            settings.update_companion("kana", patch)


def test_persistence_and_atomic_files(make_config) -> None:
    cfg = make_config()
    settings = SettingsManager(cfg)
    settings.update_global({"bubbleLanguage": "pl", "pttHotkey": "F8"})
    settings.update_companion("kana", {"llm": {"model": "custom:1"}})
    settings.set_active_companion_id("kana")

    assert cfg.settings_path.is_file()
    data = json.loads(cfg.settings_path.read_text(encoding="utf-8"))
    assert data["bubbleLanguage"] == "pl"
    assert data["pttHotkey"] == "F8"
    assert data["activeCompanionId"] == "kana"
    comp_file = cfg.companion_settings_path("kana")
    assert comp_file.is_file()
    assert json.loads(comp_file.read_text(encoding="utf-8")) == {"llm": {"model": "custom:1"}}
    # brak plików tymczasowych
    assert not [p for p in cfg.data_dir.iterdir() if p.name.endswith(".tmp")]

    # nowy menedżer czyta to samo z dysku
    reloaded = SettingsManager(cfg)
    assert reloaded.global_values["bubbleLanguage"] == "pl"
    assert reloaded.global_values["pttHotkey"] == "F8"
    assert reloaded.get_active_companion_id() == "kana"
    assert reloaded.companion_overrides("kana") == {"llm": {"model": "custom:1"}}


def test_secrets_masking_and_permissions(make_config) -> None:
    cfg = make_config()
    settings = SettingsManager(cfg)
    snap = settings.snapshot_global()
    assert snap["opencode"]["hasKey"] is False
    assert snap["opencode"]["apiKeyMasked"] == ""

    key = "sk-opencode-super-secret-1234567890"
    settings.set_opencode_key(key)
    assert settings.get_opencode_key() == key
    snap = settings.snapshot_global()
    assert snap["opencode"]["hasKey"] is True
    assert snap["opencode"]["apiKeyMasked"].endswith("7890")
    assert key not in json.dumps(snap)
    # settings.json nie zawiera klucza
    if cfg.settings_path.exists():
        assert key not in cfg.settings_path.read_text(encoding="utf-8")
    mode = stat.S_IMODE(os.stat(cfg.secrets_path).st_mode)
    assert mode == 0o600
    assert json.loads(cfg.secrets_path.read_text(encoding="utf-8")) == {"opencodeApiKey": key}

    with pytest.raises(SettingsError):
        settings.set_opencode_key("   ")

    # po restarcie klucz nadal jest
    assert SettingsManager(cfg).get_opencode_key() == key
    assert SettingsManager(cfg).snapshot_global()["opencode"]["apiKeyMasked"].endswith("7890")
