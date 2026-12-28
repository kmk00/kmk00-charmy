"""Testy banku aizuchi (M2-06): wybór klipu + natychmiastowe zdarzenie WS."""

from __future__ import annotations

import base64
import json
import random
from pathlib import Path

from fastapi.testclient import TestClient

from charmy_core.aizuchi import load_bank, pick_aizuchi
from charmy_core.config import Config
from charmy_core.server import create_app
from charmy_core.tts import pcm16_to_wav

from conftest import hello, send


def _wav(marker: bytes = b"\x01\x00") -> bytes:
    return pcm16_to_wav(marker * 120, 24000)


def _write_bank(data_dir: Path, profile: str, clips: list[dict], *, files: dict[str, bytes] | None = None) -> Path:
    base = data_dir / "voices" / "placeholder" / "aizuchi" / profile
    base.mkdir(parents=True, exist_ok=True)
    for clip in clips:
        wav = base / str(clip.get("file") or "")
        if files is not None:
            if clip.get("file") in files:
                wav.write_bytes(files[clip["file"]])
        elif "/" not in str(clip.get("file")) and clip.get("file"):
            wav.write_bytes(_wav())
    (base / "manifest.json").write_text(json.dumps({"schema": 1, "voice_profile": profile, "clips": clips}, ensure_ascii=False), encoding="utf-8")
    return base


def _clip(cid: str, category: str = "neutral", duration: float = 0.8, text: str = "うん。") -> dict:
    return {"id": cid, "category": category, "text": text, "file": f"{cid}.wav", "duration_s": duration}


def test_load_bank_filters_invalid_and_long_clips(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _write_bank(
        data,
        "kana",
        [
            _clip("un", "neutral", 0.8),
            _clip("un_un", "listening", 0.9, "うん、うん。"),
            _clip("too_long", "neutral", 9.5),
            _clip("too_short", "neutral", 0.01),
            {"id": "bad_path", "category": "neutral", "text": "x", "file": "../evil.wav", "duration_s": 0.8},
            _clip("missing_wav", "neutral", 0.7),
        ],
        files={"un.wav": _wav(b"\x02\x00"), "un_un.wav": _wav(b"\x03\x00"), "too_long.wav": _wav(), "too_short.wav": _wav()},
    )
    clips = load_bank(data, "kana")
    assert [c["id"] for c in clips] == ["un", "un_un"]
    assert clips[1]["text"] == "うん、うん。" and clips[1]["category"] == "listening"
    # brak profilu / brak manifestu / zepsuty manifest -> pusto
    assert load_bank(data, "shiori") == []
    (data / "voices" / "placeholder" / "aizuchi" / "broken").mkdir(parents=True)
    (data / "voices" / "placeholder" / "aizuchi" / "broken" / "manifest.json").write_text("{nie json", encoding="utf-8")
    assert load_bank(data, "broken") == []


def test_pick_aizuchi_prefers_mode_category_and_avoids_repeat(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _write_bank(
        data,
        "kana",
        [
            _clip("un", "neutral", 0.8),
            _clip("un_un", "listening", 0.9),
            _clip("un_un2", "listening", 1.1),
            _clip("fuun", "thinking", 0.7),
        ],
    )
    rng = random.Random(1)
    # tryb text wybiera najpierw kategorię listening
    first = pick_aizuchi(data, "kana", mode="text", rng=rng)
    assert first is not None and first["category"] == "listening"
    # bez powtórki ostatniego
    other = pick_aizuchi(data, "kana", mode="ptt", last_id=first["id"], rng=rng)
    assert other is not None and other["category"] == "listening" and other["id"] != first["id"]
    # gdy w kategorii jest tylko jeden klip = ostatni, wolno go powtórzyć (nie zwracamy None)
    _write_bank(data, "shiori", [_clip("un", "listening", 0.8), _clip("fuun", "thinking", 0.7)])
    only = pick_aizuchi(data, "shiori", mode="text", last_id="un", rng=rng)
    assert only is not None and only["id"] == "un"
    # gdy brak preferowanej kategorii -> fallback do dowolnej z banku
    _write_bank(data, "mika", [_clip("fuun", "thinking", 0.7), _clip("maa", "teasing", 1.0)])
    fb = pick_aizuchi(data, "mika", mode="text", rng=rng)
    assert fb is not None and fb["category"] in {"thinking", "teasing"}
    assert pick_aizuchi(data, "nobody", mode="text") is None


def test_ws_user_text_emits_aizuchi_before_reply_and_no_repeat(tmp_path: Path, packs_dir: Path, monkeypatch) -> None:
    wav_a, wav_b = _wav(b"\x0a\x00"), _wav(b"\x0b\x00")
    data_dir = tmp_path / "data"
    _write_bank(
        data_dir,
        "kana",
        [_clip("un", "listening", 0.8, "うん。"), _clip("hee", "listening", 0.6, "へえ。")],
        files={"un.wav": wav_a, "hee.wav": wav_b},
    )
    monkeypatch.delenv("CHARMY_AIZUCHI", raising=False)
    cfg = Config(
        repo_root=tmp_path,
        data_dir=data_dir,
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        extraction_timeout_s=2.0,
        autonomy_tick_s=0.05,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            seen_ids: list[str] = []
            for turn_no in (1, 2, 3):
                idx = 0
                send(ws, "user.text", {"text": f"Hej Kana, test {turn_no}"})
                events: list[dict] = []
                while True:
                    ev = ws.receive_json()
                    events.append(ev)
                    if ev.get("type") == "state" and ev.get("payload", {}).get("state") == "idle" and any(
                        e.get("type") == "utterance.line" for e in events
                    ):
                        break
                    idx += 1
                    if idx > 200:
                        raise AssertionError("no idle")
                types = [e["type"] for e in events]
                aiz = [e for e in events if e["type"] == "aizuchi"]
                assert len(aiz) == 1, types
                # aizuchi leci przed stanem thinking i przed pierwszą linią odpowiedzi
                assert types.index("aizuchi") < types.index("utterance.line")
                payload = aiz[0]["payload"]
                assert payload["companionId"] == "kana" and payload["turnId"] == f"turn-{turn_no}"
                assert payload["mime"] == "audio/wav" and payload["category"] == "listening"
                assert payload["id"] in {"un", "hee"}
                raw = base64.b64decode(payload["dataBase64"])
                assert raw == (wav_a if payload["id"] == "un" else wav_b)
                assert payload["durationMs"] in {800, 600}
                if seen_ids:
                    assert payload["id"] != seen_ids[-1], "kolejne aizuchi nie powinny się powtarzać"
                seen_ids.append(payload["id"])
                # poczekaj na memory.snapshot z tła, żeby nie mieszać go z kolejną turą
                ws.receive_json()
            assert len(set(seen_ids)) == 2

            # env wyłącza aizuchi
            monkeypatch.setenv("CHARMY_AIZUCHI", "0")
            send(ws, "user.text", {"text": "Cisza proszę"})
            events = []
            while True:
                ev = ws.receive_json()
                events.append(ev)
                if ev.get("type") == "state" and ev.get("payload", {}).get("state") == "idle" and any(
                    e.get("type") == "utterance.line" for e in events
                ):
                    break
            assert not any(e["type"] == "aizuchi" for e in events)
