"""Testy integracyjne WS (TestClient): tury, anulowanie, pamięć, autonomia, interakcje."""

from __future__ import annotations

import base64
import json
import os
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from charmy_core.asr import ASRService
from charmy_core.config import EMOTIONS, MOTIONS
from charmy_core.llm import LLMError, MockProvider
from charmy_core.server import create_app

from conftest import FailingProvider, hello, recv_memory_snapshot, recv_until_idle, recv_until_type, send

WAV_STUB = b"RIFF" + (36).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little") + b"\x01\x00\x01\x00" + (16000).to_bytes(4, "little") + (32000).to_bytes(4, "little") + b"\x02\x00\x10\x00data" + (0).to_bytes(4, "little")


def _types_states(events: list[dict]) -> list[tuple]:
    out = []
    for e in events:
        p = e.get("payload", {})
        if e["type"] == "state":
            out.append(("state", p.get("state")))
        else:
            out.append((e["type"], p.get("lineId") or p.get("code") or p.get("turnId") or p.get("trigger") or p.get("reason")))
    return out


def _chat_calls(mock: MockProvider) -> list[list[dict]]:
    result = []
    for call in mock.calls:
        system = next((m.get("content", "") for m in call if m.get("role") == "system"), "")
        if "MEMORY_EXTRACTOR" in system or "AUTONOMY_DIRECTOR" in system:
            continue
        result.append(call)
    return result


# ------------------------------------------------------------------ handshake
def test_health_bad_token_and_hello_init(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        resp = tc.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"ok": True, "name": "charmy-core", "version": "0.1.0"}

        with tc.websocket_connect("/ws") as ws:
            ws.send_json({"type": "hello", "payload": {"token": "zly-token"}})
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 4401

        with tc.websocket_connect("/ws") as ws:
            # pierwsza wiadomość inna niż hello -> 4401
            send(ws, "ping")
            with pytest.raises(WebSocketDisconnect) as exc2:
                ws.receive_json()
            assert exc2.value.code == 4401

        with tc.websocket_connect("/ws") as ws:
            init = hello(ws)
            assert init["type"] == "init"
            payload = init["payload"]
            assert payload["version"] == "0.1.0"
            snap = payload["snapshot"]
            assert snap["activeCompanionId"] == "kana"
            companions = {c["id"]: c for c in snap["companions"]}
            assert set(companions) == {"kana", "mika"}
            kana = companions["kana"]
            assert kana["name"] == "Arima Kana"
            assert kana["adult"] is False
            assert kana["relationship"] == {"mode": "friend", "canon": "arima-kana"}
            assert kana["avatar"] == {"type": "live2d", "model": "haru", "scale": 1.0}
            assert kana["voice"] == {
                "profile": "kana",
                "engine": "qwen3-tts",
                "mode": "placeholder",
                "placeholderVoice": "ono_anna",
                "refAudio": None,
                "refText": None,
            }
            assert kana["llm"] == {"provider": "mock", "model": "mock-1"}
            assert kana["bubble"] == {"language": "en"}
            assert kana["autonomy"]["level"] == "gentle"
            assert "startup" in kana["autonomy"]["triggers"]
            assert kana["active"] is True
            assert companions["mika"]["active"] is False
            assert companions["mika"]["adult"] is True
            assert companions["mika"]["bubble"] == {"language": "en"}  # global default nadpisuje pack
            settings = snap["settings"]
            assert settings["bubbleLanguage"] == "en"
            assert settings["pttHotkey"] == "F9"
            assert settings["asrLanguage"] == "auto"
            assert settings["llm"]["fallbackEnabled"] is True
            assert settings["opencode"] == {"hasKey": False, "baseUrl": "https://opencode.ai/inference/go", "apiKeyMasked": ""}
            assert settings["autonomy"]["master"] is True
            assert settings["autonomy"]["dndMinutes"] == 15
            assert settings["privacy"] == {"screenCapture": False}
            assert snap["autonomy"] == {"dndUntil": None, "muted": False, "focusMode": "off", "history": []}  # M2-08: focusMode + historia decyzji
            health = payload["health"]
            assert set(health) == {"llm", "tts", "asr"}
            assert health["llm"]["ok"] is True
            assert health["llm"]["provider"] == "mock"
            assert health["llm"]["model"] == "mock-1"
            assert health["tts"]["ok"] is False  # tts_disable=True w testach
            assert "asr" in health and isinstance(health["asr"]["ok"], bool)

            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}

            send(ws, "nieznany.typ")
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["payload"]["code"] == "unknown_message"

            ws.send_text("to nie json")
            err2 = ws.receive_json()
            assert err2["type"] == "error"
            assert err2["payload"]["code"] == "invalid_json"


def test_empty_packs_starts_without_companions(tmp_path, make_config) -> None:
    empty = tmp_path / "empty-packs"
    empty.mkdir()
    app = create_app(make_config(packs_dir=empty))
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            init = hello(ws)
            snap = init["payload"]["snapshot"]
            assert snap["activeCompanionId"] is None
            assert snap["companions"] == []
            payload = init["payload"]["health"]
            assert payload["llm"]["ok"] is False
            send(ws, "user.text", {"text": "hej"})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "no_companion"


# ---------------------------------------------------------------- user turns
def test_user_text_turn_event_order_and_latency(make_config) -> None:
    cfg = make_config()
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "Cześć, mam na imię Łukasz."})
            events = recv_until_idle(ws)
            assert _types_states(events) == [
                ("state", "thinking"),
                ("state", "speaking"),
                ("utterance.line", "turn-1-0"),
                ("audio.none", "turn-1-0"),
                ("utterance.line", "turn-1-1"),
                ("audio.none", "turn-1-1"),
                ("utterance.end", "turn-1"),
                ("state", "idle"),
            ]
            lines = [e for e in events if e["type"] == "utterance.line"]
            assert [l["payload"]["index"] for l in lines] == [0, 1]
            for line, expected_ja in zip(lines, ["ふうん、そういうことね。", "まあ、悪くないんじゃない？"]):
                p = line["payload"]
                assert p["turnId"] == "turn-1"
                assert p["companionId"] == "kana"
                assert p["ja"] == expected_ja
                assert isinstance(p["gloss"], str) and p["gloss"]
                assert p["emotion"] in EMOTIONS
                assert 0.0 <= p["intensity"] <= 1.0
                assert p["motion"] is None or p["motion"] in MOTIONS
            for none in [e for e in events if e["type"] == "audio.none"]:
                assert none["payload"]["reason"] == "tts_unavailable"
                assert none["payload"]["companionId"] == "kana"
            end = next(e for e in events if e["type"] == "utterance.end")
            assert end["payload"] == {"turnId": "turn-1", "companionId": "kana"}
            idle = events[-1]
            assert idle["payload"] == {"companionId": "kana", "state": "idle"}

    latency_path = cfg.logs_dir / "latency.jsonl"
    entries = [json.loads(l) for l in latency_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    entry = next(e for e in entries if e["turnId"] == "turn-1")
    for key in ("t_llm_first", "t_first_line", "t_tts_first", "t_audio_sent", "t_end"):
        assert key in entry
    assert entry["t_llm_first"] is not None and entry["t_llm_first"] >= 0
    assert entry["t_first_line"] is not None
    assert entry["t_tts_first"] is None  # TTS wyłączony
    assert entry["t_audio_sent"] is not None
    assert entry["t_end"] >= entry["t_audio_sent"]
    assert entry["companionId"] == "kana"
    assert (cfg.logs_dir / "core.log").is_file()


def test_invalid_user_text(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "   "})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_payload"
            send(ws, "user.text", {"text": "hej", "companionId": "nie-ma"})
            err2 = ws.receive_json()
            assert err2["payload"]["code"] == "unknown_companion"


def test_cancellation_new_input_cancels_old_turn(make_config) -> None:
    mock = MockProvider(delay=0.15)
    app = create_app(make_config(), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "pierwsza wiadomość"})
            first = ws.receive_json()
            assert first == {"type": "state", "payload": {"companionId": "kana", "state": "thinking"}}
            # nowe wejście w trakcie trwającej tury
            send(ws, "user.text", {"text": "druga wiadomość"})
            events = recv_until_idle(ws)
            types = _types_states(events)
            assert types == [
                ("state", "thinking"),
                ("state", "speaking"),
                ("utterance.line", "turn-2-0"),
                ("audio.none", "turn-2-0"),
                ("utterance.line", "turn-2-1"),
                ("audio.none", "turn-2-1"),
                ("utterance.end", "turn-2"),
                ("state", "idle"),
            ]
            for e in events:
                p = e.get("payload", {})
                if "turnId" in p:
                    assert p["turnId"].startswith("turn-2"), e
                if "lineId" in p:
                    assert p["lineId"].startswith("turn-2-")


def test_llm_error_path(make_config) -> None:
    failing = FailingProvider("ollama", LLMError("ollama_unreachable", "Nie można połączyć się z Ollama.", "Uruchom Ollama (`ollama serve`)."))
    app = create_app(make_config(), providers={"ollama": failing})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "settings.update", {"scope": "companion", "companionId": "kana", "patch": {"llm": {"provider": "ollama", "model": "mistral:latest"}}})
            assert ws.receive_json()["type"] == "snapshot"
            send(ws, "user.text", {"text": "hej"})
            events = recv_until_idle(ws)
            assert _types_states(events) == [
                ("state", "thinking"),
                ("error", "ollama_unreachable"),
                ("utterance.end", "turn-1"),
                ("state", "idle"),
            ]
            err = next(e for e in events if e["type"] == "error")["payload"]
            assert err["turnId"] == "turn-1"
            assert "Uruchom Ollama" in err["hint"]
            # brak fallbacku, bo primary to ollama (nie opencode-go)
            assert failing.calls == 1


def test_fallback_opencode_to_ollama_and_fallback_disabled(make_config) -> None:
    failing = FailingProvider("opencode-go", LLMError("missing_api_key", "Brak klucza API OpenCode Go.", "Dodaj klucz."))
    ollama_mock = MockProvider()
    app = create_app(make_config(), providers={"opencode-go": failing, "ollama": ollama_mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(
                ws,
                "settings.update",
                {
                    "scope": "companion",
                    "companionId": "kana",
                    "patch": {
                        "llm": {
                            "provider": "opencode-go",
                            "model": "gpt-5-mini",
                            "fallbackEnabled": True,
                            "fallbackModel": "gemma-4-abliterated:e4b",
                        }
                    },
                },
            )
            assert ws.receive_json()["type"] == "snapshot"
            send(ws, "user.text", {"text": "Hej, jesteś tam?"})
            events = recv_until_idle(ws)
            toasts = [e for e in events if e["type"] == "toast"]
            assert len(toasts) == 1
            assert toasts[0]["payload"]["level"] == "warn"
            assert "OpenCode Go" in toasts[0]["payload"]["message"]
            assert "gemma-4-abliterated:e4b" in toasts[0]["payload"]["message"]
            lines = [e for e in events if e["type"] == "utterance.line"]
            assert len(lines) == 2
            assert failing.calls >= 1
            assert len(toasts) == 1  # dokładnie jedna próba fallbacku
            assert ollama_mock.last_model == "gemma-4-abliterated:e4b"
            assert events[-1]["payload"]["state"] == "idle"

            # fallback wyłączony -> błąd + utterance.end + idle, bez toastu
            failing.calls = 0
            ollama_mock.calls.clear()
            send(ws, "settings.update", {"scope": "companion", "companionId": "kana", "patch": {"llm": {"fallbackEnabled": False}}})
            assert ws.receive_json()["type"] == "snapshot"
            send(ws, "user.text", {"text": "Druga próba"})
            events2 = recv_until_idle(ws)
            assert [e["type"] for e in events2 if e["type"] == "toast"] == []
            assert _types_states(events2) == [
                ("state", "thinking"),
                ("error", "missing_api_key"),
                ("utterance.end", "turn-2"),
                ("state", "idle"),
            ]
            assert failing.calls >= 1
            assert ollama_mock.calls == []


def test_multi_client_broadcast(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws1, tc.websocket_connect("/ws") as ws2:
            hello(ws1)
            hello(ws2)
            send(ws1, "user.text", {"text": "Hej do wszystkich"})
            events1 = recv_until_idle(ws1)
            events2 = recv_until_idle(ws2)
            assert events1 == events2
            assert len([e for e in events2 if e["type"] == "utterance.line"]) == 2
            # oba klienty dostają też snapshot pamięci po ekstrakcji
            assert recv_until_type(ws1, "memory.snapshot")[-1]["type"] == "memory.snapshot"
            assert recv_until_type(ws2, "memory.snapshot")[-1]["type"] == "memory.snapshot"
            # ping tylko do pytającego
            send(ws2, "ping")
            assert ws2.receive_json() == {"type": "pong", "payload": {}}


# --------------------------------------------------------------------- PTT/ASR
def test_ptt_audio_asr_unavailable_degrades_gracefully(make_config) -> None:
    if ASRService.is_available():
        pytest.skip("faster-whisper zainstalowany w tym env – test unavailable nie ma zastosowania")
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "ptt.audio", {"audioBase64": base64.b64encode(WAV_STUB).decode(), "mime": "audio/wav"})
            events = recv_until_idle(ws)
            assert _types_states(events) == [
                ("state", "listening"),
                ("state", "transcribing"),
                ("error", "asr_unavailable"),
                ("state", "idle"),
            ]
            err = events[2]["payload"]
            assert "hint" in err and "faster-whisper" in err["hint"]
            assert err["turnId"] == "turn-1"
            # niepoprawne base64
            send(ws, "ptt.audio", {"audioBase64": "!!!nie-base64!!!", "mime": "audio/wav"})
            err2 = ws.receive_json()
            assert err2["type"] == "error" and err2["payload"]["code"] == "invalid_audio"
            # rdzeń dalej działa
            send(ws, "user.text", {"text": "hej"})
            events2 = recv_until_idle(ws)
            assert any(e["type"] == "utterance.end" for e in events2)


# ------------------------------------------------------------------- settings
def test_settings_update_whitelist_persist_and_prompt_language(make_config, packs_dir: Path) -> None:
    cfg = make_config()
    mock = MockProvider()
    app = create_app(cfg, providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            # niepoprawny patch
            send(ws, "settings.update", {"scope": "global", "patch": {"bubbleLanguage": "de"}})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_settings"
            send(ws, "settings.update", {"scope": "global", "patch": {"hack": 1}})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_settings"
            send(ws, "settings.update", {"scope": "companion", "companionId": "kana", "patch": {"llm": {"provider": "bogus"}}})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_settings"

            # poprawny patch globalny
            send(
                ws,
                "settings.update",
                {"scope": "global", "patch": {"bubbleLanguage": "pl", "pttHotkey": "F10", "asrLanguage": "pl", "autonomy": {"hourlyBudget": 2, "master": True}}},
            )
            snapshot = ws.receive_json()
            assert snapshot["type"] == "snapshot"
            snap = snapshot["payload"]
            assert snap["settings"]["bubbleLanguage"] == "pl"
            assert snap["settings"]["pttHotkey"] == "F10"
            assert snap["settings"]["asrLanguage"] == "pl"
            assert snap["settings"]["autonomy"]["hourlyBudget"] == 2
            companions = {c["id"]: c for c in snap["companions"]}
            assert companions["kana"]["bubble"]["language"] == "pl"
            assert companions["mika"]["bubble"]["language"] == "pl"  # global nadpisuje pack

            # per companion: język dymka + LLM
            send(
                ws,
                "settings.update",
                {"scope": "companion", "companionId": "kana", "patch": {"bubble": {"language": "ja"}, "llm": {"temperature": 0.4}}},
            )
            snap2 = ws.receive_json()["payload"]
            companions2 = {c["id"]: c for c in snap2["companions"]}
            assert companions2["kana"]["bubble"]["language"] == "ja"
            assert companions2["mika"]["bubble"]["language"] == "pl"

            # kolejna tura używa nowego języka gloss (pl dla hana)
            mock.calls.clear()
            send(ws, "user.text", {"text": "Hej", "companionId": "kana"})
            recv_until_idle(ws)
            chat = _chat_calls(mock)
            assert "Write \"gloss\" in Japanese" in chat[-1][0]["content"]

            send(ws, "settings.update", {"scope": "companion", "companionId": "kana", "patch": {"bubble": {"language": "pl"}}})
            assert recv_until_type(ws, "snapshot")[-1]["type"] == "snapshot"
            mock.calls.clear()
            send(ws, "user.text", {"text": "Hej"})
            recv_until_idle(ws)
            chat = _chat_calls(mock)
            assert "Write \"gloss\" as a natural Polish rendering" in chat[-1][0]["content"]

    # pliki zapisane
    disk = json.loads(cfg.settings_path.read_text(encoding="utf-8"))
    assert disk["bubbleLanguage"] == "pl" and disk["pttHotkey"] == "F10"
    comp = json.loads(cfg.companion_settings_path("kana").read_text(encoding="utf-8"))
    assert comp["bubble"]["language"] == "pl"
    assert comp["llm"]["temperature"] == 0.4


def test_apikey_set_masked_and_permissions(make_config) -> None:
    cfg = make_config()
    app = create_app(cfg)
    key = "sk-live-very-secret-key-987654321"
    collected: list[dict] = []
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "apikey.set", {"provider": "opencode", "key": key})
            snapshot = ws.receive_json()
            toast = ws.receive_json()
            collected.extend([snapshot, toast])
            assert snapshot["type"] == "snapshot"
            assert toast["type"] == "toast" and toast["payload"]["level"] == "info"
            oc = snapshot["payload"]["settings"]["opencode"]
            assert oc["hasKey"] is True
            assert oc["apiKeyMasked"].endswith("4321")
            assert oc["apiKeyMasked"] != key
            assert key not in json.dumps(collected)
            assert cfg.secrets_path.is_file()
            assert stat.S_IMODE(os.stat(cfg.secrets_path).st_mode) == 0o600
            assert json.loads(cfg.secrets_path.read_text(encoding="utf-8")) == {"opencodeApiKey": key}
            assert key not in cfg.settings_path.read_text(encoding="utf-8")

            send(ws, "apikey.set", {"provider": "opencode", "key": "   "})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_key"
            send(ws, "apikey.set", {"provider": "other", "key": "x"})
            err2 = ws.receive_json()
            assert err2["type"] == "error" and err2["payload"]["code"] == "invalid_provider"
    assert key not in (cfg.logs_dir / "core.log").read_text(encoding="utf-8")


# --------------------------------------------------------------------- memory
def test_memory_flow_via_ws_and_prompt_injection(make_config) -> None:
    mock = MockProvider()
    app = create_app(make_config(), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "Mam na imię Łukasz i lubię herbatę."})
            recv_until_idle(ws)
            extra = recv_until_type(ws, "memory.snapshot")
            snap = extra[-1]["payload"]
            assert snap["companionId"] == "kana"
            facts = {f["predicate"]: f["value"] for f in snap["facts"]}
            assert facts["name"] == "Łukasz"
            assert "herbat" in facts["likes"]
            assert len(snap["episodes"]) == 1
            assert snap["state"]["affinity"] > 0.5

            # kolejna tura: prompt zawiera fakt i historię
            mock.calls.clear()
            send(ws, "user.text", {"text": "Co tam wiesz o mnie?"})
            recv_until_idle(ws)
            recv_until_type(ws, "memory.snapshot")  # ekstrakcja drugiej tury
            chat = _chat_calls(mock)
            assert len(chat) >= 1
            system = chat[0][0]["content"]
            assert "Łukasz" in system and "herbat" in system
            # historia: poprzednia wypowiedź użytkownika i odpowiedź asystenta
            history_users = [m["content"] for m in chat[0] if m["role"] == "user"]
            assert history_users[0] == "Mam na imię Łukasz i lubię herbatę."
            assert history_users[-1] == "Co tam wiesz o mnie?"
            history_assistant = [m for m in chat[0] if m["role"] == "assistant"]
            assert len(history_assistant) == 1
            parsed_hist = [json.loads(line) for line in history_assistant[0]["content"].splitlines()]
            assert len(parsed_hist) == 2 and "ja" in parsed_hist[0]

            # memory.query
            send(ws, "memory.query", {})
            msg = ws.receive_json()
            assert msg["type"] == "memory.snapshot"
            assert msg["payload"]["companionId"] == "kana"
            likes = next(f for f in msg["payload"]["facts"] if f["predicate"] == "likes")
            for key in ("id", "subject", "predicate", "value", "importance", "valid_to", "created_at"):
                assert key in likes
            episode = msg["payload"]["episodes"][0]
            for key in ("id", "ts", "summary", "valence", "importance"):
                assert key in episode
            for key in ("affinity", "trust", "annoyance", "energy", "valence"):
                assert key in msg["payload"]["state"]

            # memory.edit
            send(ws, "memory.edit", {"kind": "fact", "id": likes["id"], "patch": {"value": "kawę"}})
            edited = ws.receive_json()
            assert edited["type"] == "memory.snapshot"
            assert next(f for f in edited["payload"]["facts"] if f["id"] == likes["id"])["value"] == "kawę"
            assert all(f["value"] != "herbat" for f in edited["payload"]["facts"])
            # memory.edit błędy
            send(ws, "memory.edit", {"kind": "fact", "id": 99999, "patch": {"value": "x"}})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "memory_not_found"
            send(ws, "memory.edit", {"kind": "fact", "id": likes["id"], "patch": {"hacked": 1}})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_payload"

            # memory.delete
            send(ws, "memory.delete", {"kind": "fact", "id": likes["id"]})
            deleted = ws.receive_json()
            assert deleted["type"] == "memory.snapshot"
            assert all(f["id"] != likes["id"] for f in deleted["payload"]["facts"])

            # memory.reset state / all
            send(ws, "memory.reset", {"scope": "state"})
            reset_state = ws.receive_json()
            assert reset_state["payload"]["state"] == {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}
            assert reset_state["payload"]["facts"]  # fakty zostały
            send(ws, "memory.reset", {"scope": "all"})
            reset_all = ws.receive_json()
            assert reset_all["payload"]["facts"] == []
            assert reset_all["payload"]["episodes"] == []
            assert reset_all["payload"]["loops"] == []
            # kolejna tura po resecie nie ma już faktów w promptcie
            mock.calls.clear()
            send(ws, "user.text", {"text": "Co tam wiesz o mnie?"})
            recv_until_idle(ws)
            chat = _chat_calls(mock)
            assert "herbat" not in chat[0][0]["content"] and "Łukasz" not in chat[0][0]["content"]
            # sprzątanie ewentualnego snapshotu z ekstrakcji
            recv_until_type(ws, "memory.snapshot")


def test_memory_isolation_between_companions_in_prompt(make_config) -> None:
    mock = MockProvider()
    app = create_app(make_config(), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            app.state.orchestrator.memory.store("kana").add_fact("user", "secret_hobby", "szachy", importance=0.9)
            mock.calls.clear()
            send(ws, "user.text", {"text": "Hej", "companionId": "kana"})
            recv_until_idle(ws)
            kana_chat = _chat_calls(mock)
            assert "szachy" in kana_chat[-1][0]["content"]

            mock.calls.clear()
            send(ws, "user.text", {"text": "Hej", "companionId": "mika"})
            recv_until_idle(ws)
            hana_chat = _chat_calls(mock)
            assert hana_chat, "brak wywołania czatu dla hana"
            assert "szachy" not in hana_chat[-1][0]["content"]
            assert "secret_hobby" not in hana_chat[-1][0]["content"]

            send(ws, "memory.query", {"companionId": "mika"})
            mika_snap = recv_memory_snapshot(ws, "mika")["payload"]
            assert mika_snap["facts"] == []
            send(ws, "memory.query", {"companionId": "kana"})
            kana_snap = recv_memory_snapshot(ws, "kana")["payload"]
            assert any(f["value"] == "szachy" for f in kana_snap["facts"])


def test_restart_persists_memory_and_active_companion(make_config) -> None:
    cfg = make_config()
    app1 = create_app(cfg)
    with TestClient(app1) as tc:
        with tc.websocket_connect("/ws") as ws:
            init = hello(ws)
            assert init["payload"]["snapshot"]["activeCompanionId"] == "kana"
            send(ws, "user.text", {"text": "Mam na imię Łukasz."})
            recv_until_idle(ws)
            snap = recv_until_type(ws, "memory.snapshot")[-1]["payload"]
            assert any(f["predicate"] == "name" and f["value"] == "Łukasz" for f in snap["facts"])
            send(ws, "companion.activate", {"companionId": "mika"})
            activated = ws.receive_json()
            assert activated["type"] == "snapshot"
            assert activated["payload"]["activeCompanionId"] == "mika"
            idle_state = ws.receive_json()
            assert idle_state == {"type": "state", "payload": {"companionId": "mika", "state": "idle"}}
    disk = json.loads(cfg.settings_path.read_text(encoding="utf-8"))
    assert disk["activeCompanionId"] == "mika"
    assert cfg.companion_memory_path("kana").is_file()

    # restart: nowa aplikacja na tym samym data_dir
    app2 = create_app(cfg)
    with TestClient(app2) as tc:
        with tc.websocket_connect("/ws") as ws:
            init = hello(ws)
            assert init["payload"]["snapshot"]["activeCompanionId"] == "mika"
            active = [c for c in init["payload"]["snapshot"]["companions"] if c["active"]]
            assert [c["id"] for c in active] == ["mika"]
            send(ws, "memory.query", {"companionId": "kana"})
            snap = ws.receive_json()["payload"]
            assert any(f["predicate"] == "name" and f["value"] == "Łukasz" for f in snap["facts"])
            # odpowiedź po restarcie nadal korzysta z faktów w promptcie
            mock_calls_before = len(app2.state.orchestrator.llm.get("mock").calls)  # type: ignore[attr-defined]
            send(ws, "user.text", {"text": "Jak mam na imię?", "companionId": "kana"})
            recv_until_idle(ws)
            provider = app2.state.orchestrator.llm.get("mock")
            chats = _chat_calls(provider)  # type: ignore[arg-type]
            assert chats and "Łukasz" in chats[-1][0]["content"]
            send(ws, "memory.query", {"companionId": "mika"})
            assert recv_memory_snapshot(ws, "mika")["payload"]["facts"] == []


# ------------------------------------------------------------------- greeting
def test_stage_ready_greeting_once_and_autonomy_skip(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "stage.ready", {"companionId": "kana", "renderer": "live2d", "model": "haru"})
            events = recv_until_idle(ws)
            assert _types_states(events) == [
                ("state", "speaking"),
                ("utterance.line", "greet-1-0"),
                ("audio.none", "greet-1-0"),
                ("utterance.end", "greet-1"),
                ("state", "idle"),
            ]
            line = events[1]["payload"]
            assert line["ja"] == "……何よ、やっと来たの？"
            assert line["gloss"] == "...What? Finally decided to show up?"
            assert line["emotion"] == "teasing"
            assert line["motion"] == "greet"
            assert line["turnId"] == "greet-1"
            # drugi stage.ready nie powtarza powitania
            send(ws, "stage.ready", {"companionId": "kana", "renderer": "live2d", "model": "haru"})
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}
            # stage.ready dla nieaktywnej postaci ignorowany
            send(ws, "stage.ready", {"companionId": "mika", "renderer": "vrm", "model": "vrm-sample"})
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}
            # po ponownej aktywacji powitanie znowu działa
            send(ws, "companion.activate", {"companionId": "kana"})
            assert ws.receive_json()["type"] == "snapshot"
            assert ws.receive_json()["type"] == "state"
            send(ws, "stage.ready", {"companionId": "kana", "renderer": "live2d", "model": "haru"})
            events2 = recv_until_idle(ws)
            assert any(e["type"] == "utterance.end" and e["payload"]["turnId"] == "greet-2" for e in events2)


def test_interactions_reactions_cooldowns_and_expressions(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "interaction", {"kind": "pat"})
            events = recv_until_idle(ws)
            assert _types_states(events) == [
                ("state", "speaking"),
                ("utterance.line", "react-1-0"),
                ("audio.none", "react-1-0"),
                ("utterance.end", "react-1"),
                ("state", "idle"),
            ]
            line = events[1]["payload"]
            assert line["ja"].startswith("撫で")
            assert "reaction" in line["gloss"]
            # drugi pat w cooldownie -> tylko expression
            send(ws, "interaction", {"kind": "pat"})
            expr = ws.receive_json()
            assert expr["type"] == "expression"
            assert expr["payload"]["companionId"] == "kana"
            assert expr["payload"]["emotion"] in EMOTIONS
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}

            # poke bez strefy -> poke_body
            send(ws, "interaction", {"kind": "poke"})
            events2 = recv_until_idle(ws)
            assert events2[1]["payload"]["ja"].startswith("体")
            # poke w głowę w cooldownie -> ignorowany (brak odpowiedzi poza pongiem)
            send(ws, "interaction", {"kind": "poke", "zone": "head"})
            events3 = recv_until_idle(ws)
            assert events3[1]["payload"]["ja"].startswith("頭")
            send(ws, "interaction", {"kind": "poke", "zone": "head"})
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}

            # drag_start / drag_end działają
            send(ws, "interaction", {"kind": "drag_start"})
            ev = recv_until_idle(ws)
            assert ev[1]["payload"]["ja"].startswith("引っ張り")
            send(ws, "interaction", {"kind": "drag_end"})
            ev2 = recv_until_idle(ws)
            assert ev2[1]["payload"]["ja"].startswith("置き")

            # nieznany kind -> błąd
            send(ws, "interaction", {"kind": "bite"})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_payload"


def test_interaction_variants_no_immediate_repeat(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            orch = app.state.orchestrator
            now = {"t": 1000.0}
            orch.clock = lambda: now["t"]
            seen: list[str] = []
            for i in range(6):
                now["t"] += 1000
                send(ws, "interaction", {"kind": "pat"})
                events = recv_until_idle(ws)
                ja = next(e for e in events if e["type"] == "utterance.line")["payload"]["ja"]
                seen.append(ja)
                assert next(e for e in events if e["type"] == "utterance.end")["payload"]["turnId"] == f"react-{i + 1}"
            for a, b in zip(seen, seen[1:]):
                assert a != b


def test_interaction_ignored_during_user_turn(make_config) -> None:
    mock = MockProvider(delay=0.2)
    app = create_app(make_config(), providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "Opowiedz coś"})
            first = ws.receive_json()
            assert first["type"] == "state" and first["payload"]["state"] == "thinking"
            send(ws, "interaction", {"kind": "pat"})
            events = recv_until_idle(ws)
            for e in events:
                p = e.get("payload", {})
                assert e["type"] != "expression"
                assert not str(p.get("turnId", "")).startswith("react-")
                assert not str(p.get("turnId", "")).startswith("greet-")
            assert any(e["type"] == "utterance.end" and e["payload"]["turnId"] == "turn-1" for e in events)


# ------------------------------------------------------------------- autonomy
def test_autonomy_return_trigger_speaks_via_ws(make_config, packs_dir: Path) -> None:
    cfg = make_config(autonomy_disable=False, autonomy_tick_s=0.02, autonomy_startup_delay_s=10.0)
    mock = MockProvider(autonomy_speak=True)
    app = create_app(cfg, providers={"mock": mock})
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "settings.update", {"scope": "companion", "companionId": "kana", "patch": {"autonomy": {"triggers": ["startup", "return", "active_app"]}}})
            assert ws.receive_json()["type"] == "snapshot"
            send(ws, "context.update", {"idleSeconds": 2500, "activeApp": "firefox"})
            send(ws, "context.update", {"idleSeconds": 0, "activeApp": "firefox"})
            events = recv_until_idle(ws)
            types = _types_states(events)
            assert types == [
                ("autonomy.decision", "return"),
                ("state", "speaking"),
                ("utterance.line", "auto-1-0"),
                ("audio.none", "auto-1-0"),
                ("utterance.end", "auto-1"),
                ("state", "idle"),
            ]
            decision = events[0]["payload"]
            assert decision["companionId"] == "kana"
            assert decision["trigger"] == "return"
            assert decision["speak"] is True
            assert "at" in decision
            line = events[2]["payload"]
            assert line["ja"] == "……まだ起きてたの？"
            assert line["turnId"] == "auto-1"
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}
    entries = (cfg.logs_dir / "autonomy.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert any(json.loads(line)["trigger"] == "return" and json.loads(line)["speak"] is True for line in entries)


def test_autonomy_silent_default_and_dnd_mute(make_config) -> None:
    cfg = make_config(autonomy_disable=False, autonomy_tick_s=0.02, autonomy_startup_delay_s=10.0)
    app = create_app(cfg)  # domyślny MockProvider: dyrektor milczy
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            # autonomy.dnd / mute -> snapshot z autonomy
            send(ws, "autonomy.mute", {"muted": True})
            snap = ws.receive_json()["payload"]
            assert snap["autonomy"]["muted"] is True
            assert snap["autonomy"]["dndUntil"] is None
            send(ws, "autonomy.dnd", {"minutes": 15})
            snap2 = ws.receive_json()["payload"]
            assert snap2["autonomy"]["dndUntil"] is not None
            assert snap2["autonomy"]["muted"] is True
            send(ws, "autonomy.dnd", {"minutes": 0})
            snap3 = ws.receive_json()["payload"]
            assert snap3["autonomy"]["dndUntil"] is None
            send(ws, "autonomy.mute", {"muted": False})
            snap4 = ws.receive_json()["payload"]
            assert snap4["autonomy"]["muted"] is False
            send(ws, "autonomy.mute", {"muted": "yes"})
            err = ws.receive_json()
            assert err["type"] == "error" and err["payload"]["code"] == "invalid_payload"

            send(ws, "settings.update", {"scope": "companion", "companionId": "kana", "patch": {"autonomy": {"triggers": ["startup", "return", "active_app"]}}})
            assert ws.receive_json()["type"] == "snapshot"
            send(ws, "context.update", {"idleSeconds": 2000})
            send(ws, "context.update", {"idleSeconds": 0})
            decision = ws.receive_json()
            assert decision["type"] == "autonomy.decision"
            assert decision["payload"]["trigger"] == "return"
            assert decision["payload"]["speak"] is False
            assert decision["payload"]["reason"] == "mock: staying quiet"
            # cisza: żadnych tur autononomicznych
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}


# --------------------------------------------------------------- llm/tts test
def test_llm_test_and_tts_test_disabled(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "llm.test", {"provider": "mock", "model": "mock-1"})
            res = ws.receive_json()
            assert res["type"] == "llm.test.result"
            assert res["payload"]["ok"] is True
            assert res["payload"]["latencyMs"] == 1
            assert "detail" in res["payload"]

            send(ws, "llm.test", {"provider": "opencode-go", "model": "gpt-5-mini"})
            res2 = ws.receive_json()
            assert res2["type"] == "llm.test.result"
            assert res2["payload"]["ok"] is False
            assert "Brak klucza" in res2["payload"]["detail"]

            # apiKey override bez zapisu (nieznany provider -> błąd czytelny)
            send(ws, "llm.test", {"provider": "bogus", "model": "x"})
            res3 = ws.receive_json()
            assert res3["type"] == "llm.test.result" and res3["payload"]["ok"] is False

            send(ws, "llm.models", {"provider": "mock"})
            models_res = ws.receive_json()
            assert models_res["type"] == "llm.models.result"
            assert models_res["payload"]["provider"] == "mock"
            assert models_res["payload"]["ok"] is True
            assert models_res["payload"]["models"] == ["mock-charmy-1", "mock-charmy-2"]

            send(ws, "llm.models", {"provider": "opencode-go"})
            models_res2 = ws.receive_json()
            assert models_res2["type"] == "llm.models.result"
            assert models_res2["payload"]["ok"] is False
            assert models_res2["payload"]["models"] == []
            assert "Brak klucza" in models_res2["payload"]["detail"]

            send(ws, "llm.models", {"provider": "bogus"})
            models_res3 = ws.receive_json()
            assert models_res3["type"] == "llm.models.result"
            assert models_res3["payload"]["ok"] is False
            assert models_res3["payload"]["models"] == []
            assert "Nieznany provider" in models_res3["payload"]["detail"]

            send(ws, "tts.test", {})
            tts_res = ws.receive_json()
            assert tts_res["type"] == "tts.test.result"
            assert tts_res["payload"]["ok"] is False
            assert "latencyMs" in tts_res["payload"]
            assert "TTS" in tts_res["payload"]["detail"]
            # brak tury utterance przy nieudanym tts.test
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}


def test_playback_and_context_update_no_reply(make_config) -> None:
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "playback", {"companionId": "kana", "lineId": "turn-1-0", "event": "start"})
            send(ws, "context.update", {"idleSeconds": 12, "activeApp": "code", "activeTitle": "secret title", "music": None})
            send(ws, "ping")
            assert ws.receive_json() == {"type": "pong", "payload": {}}


def test_pat_after_poke_is_delivered_not_dropped(make_config) -> None:
    """Szybkie 3 kliknięcia: poke startuje reakcję, ale pat (trzecie kliknięcie) ma dojść."""
    app = create_app(make_config())
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "interaction", {"kind": "poke", "zone": "head"})
            send(ws, "interaction", {"kind": "pat"})
            events = []
            pat_turn = None
            for _ in range(80):
                ev = ws.receive_json()
                events.append(ev)
                p = ev.get("payload") or {}
                if ev["type"] == "utterance.line" and str(p.get("ja", "")).startswith("撫で"):
                    pat_turn = p.get("turnId")
                if ev["type"] == "utterance.end" and pat_turn and p.get("turnId") == pat_turn:
                    break
            assert pat_turn is not None, "pat nie został dostarczony po poke"
            assert any(e["type"] == "utterance.end" and (e.get("payload") or {}).get("turnId") == pat_turn for e in events)
            assert pat_turn == "react-2"
