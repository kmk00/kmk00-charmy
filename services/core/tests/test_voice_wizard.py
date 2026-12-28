"""Testy kreatora głosu (M3-04): normalizacja klipu, transkrypt, test syntezy, zapis profilu, WS."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import math
import struct
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from charmy_core.asr import ASRError, ASRService
from charmy_core.config import Config
from charmy_core.server import create_app
from charmy_core.voice_wizard import (
    VoiceWizardError,
    cleanup_drafts,
    get_draft,
    prepare_clip,
    save_voice_profile,
    validate_transcript,
)

from conftest import hello, send

REPO_ROOT = Path(__file__).resolve().parents[3]


def _cfg(tmp_path: Path, packs_dir: Path) -> Config:
    return Config(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        autonomy_tick_s=0.05,
    )


def _wav_bytes(seconds: float, *, rate: int = 16000, freq: float = 220.0, amp: float = 0.3, lead_silence: float = 0.0) -> bytes:
    """Generuje WAV PCM16 mono: opcjonalna cisza na początku + ton sinusoidalny."""
    buf = io.BytesIO()
    total = lead_silence + seconds
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(int(total * rate)):
            t = i / rate
            value = 0.0 if t < lead_silence else amp * math.sin(2 * math.pi * freq * t)
            frames += struct.pack("<h", int(max(-1.0, min(1.0, value)) * 32767))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _recv_until(ws, msg_type: str, limit: int = 40) -> tuple[dict, list[dict]]:
    events: list[dict] = []
    for _ in range(limit):
        ev = ws.receive_json()
        events.append(ev)
        if ev.get("type") == msg_type:
            return ev, events
    raise AssertionError(f"Nie doczekano się {msg_type}")


# ------------------------------------------------------------------ prepare_clip


def test_prepare_clip_normalizes_and_trims(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, tmp_path / "packs")
    raw = _wav_bytes(4.0, lead_silence=1.0)  # 1 s ciszy + 4 s tonu
    res = prepare_clip(cfg, raw, filename="moj_klip.wav")
    assert res["ok"] is True and res["kind"] == "voice_prepare"
    assert res["sampleRate"] == 24000 and res["channels"] == 1
    assert 3.5 <= res["durationS"] <= 4.4  # cisza przycięta (z ~50 ms paddingu)
    assert res["trimmedS"] and res["trimmedS"] >= 0.5
    assert res["originalDurationS"] and 4.9 <= res["originalDurationS"] <= 5.1
    assert -19.5 <= res["rmsDb"] <= -16.5  # loudnorm ~ -18 LUFS (zależne od sinusoidy)
    assert res["peakDb"] < 0.0
    assert any("Krótki klip" in w for w in res["warnings"])
    wav = base64.b64decode(res["refWavBase64"])
    assert wav[:4] == b"RIFF" and len(wav) == res["sizeBytes"] and len(wav) > 50_000

    draft = get_draft(cfg, res["draftId"])
    assert draft["wavPath"].is_file() and draft["meta"]["sourceName"] == "moj_klip.wav"
    assert draft["meta"]["durationS"] == res["durationS"]
    assert not list(draft["draftDir"].glob("input.*"))  # źródłowy plik nie jest trzymany
    meta = json.loads((draft["draftDir"] / "meta.json").read_text(encoding="utf-8"))
    assert meta["targetLufs"] == -18.0


def test_prepare_clip_validation_errors(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, tmp_path / "packs")
    with pytest.raises(VoiceWizardError) as exc:
        prepare_clip(cfg, b"")
    assert exc.value.code == "voice_empty"

    with pytest.raises(VoiceWizardError) as exc:
        prepare_clip(cfg, _wav_bytes(0.5))
    assert exc.value.code == "voice_too_short"

    with pytest.raises(VoiceWizardError) as exc:
        prepare_clip(cfg, _wav_bytes(31.0, rate=8000))
    assert exc.value.code == "voice_too_long"

    with pytest.raises(VoiceWizardError) as exc:
        prepare_clip(cfg, b"to nie jest audio")
    assert exc.value.code == "decode_failed"

    # nieudane próby nie zostawiają śmieci w voice-drafts
    drafts_root = cfg.data_dir / "voice-drafts"
    assert not drafts_root.exists() or not any(drafts_root.iterdir())


def test_prepare_clip_ideal_length_has_no_warning(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, tmp_path / "packs")
    res = prepare_clip(cfg, _wav_bytes(9.0))
    assert 8.5 <= res["durationS"] <= 9.4
    assert res["warnings"] == []
    assert abs(res["trimmedS"]) <= 0.1


def test_cleanup_drafts_removes_old_and_excess(tmp_path: Path) -> None:
    root = tmp_path / "voice-drafts"
    root.mkdir()
    for idx, mtime in enumerate([1000.0, 2000.0, 3000.0, 4000.0]):
        d = root / f"draft{idx}"
        d.mkdir()
        (d / "ref.wav").write_bytes(b"x")
        import os

        os.utime(d, (mtime, mtime))
    removed = cleanup_drafts(root, max_age_s=1500.0, now=4100.0, max_keep=2)
    assert removed == 2
    assert sorted(p.name for p in root.iterdir()) == ["draft2", "draft3"]


# ------------------------------------------------------------------ transcript + save


def test_validate_transcript() -> None:
    assert validate_transcript("  こんにちは。 ") == "こんにちは。"
    with pytest.raises(VoiceWizardError) as exc:
        validate_transcript("   ")
    assert exc.value.code == "voice_transcript_empty"
    with pytest.raises(VoiceWizardError) as exc:
        validate_transcript("あ" * 501)
    assert exc.value.code == "voice_transcript_too_long"


def test_save_voice_profile_creates_files_backup_and_payload(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, tmp_path / "packs")
    prepared = prepare_clip(cfg, _wav_bytes(8.0), filename="kana_ref.wav")
    payload = {
        "companionId": "kana",
        "draftId": prepared["draftId"],
        "profileId": "kana-voice",
        "name": "Głos Kany",
        "engine": "qwen3-tts",
        "transcript": "……何よ、そんな顔して。",
    }
    saved = save_voice_profile(cfg, "kana", payload)
    assert saved["ok"] is True and saved["kind"] == "voice_save"
    assert saved["id"] == "kana-voice" and saved["name"] == "Głos Kany"
    assert saved["engine"] == "qwen3-tts" and saved["refText"] == "……何よ、そんな顔して。"
    assert saved["backup"] is None and saved["warnings"] == []
    assert saved["refAudio"].endswith("voices/kana-voice/ref_audio.wav")
    target = cfg.data_dir / "voices" / "kana-voice"
    assert (target / "ref_audio.wav").is_file() and (target / "ref_text.txt").read_text(encoding="utf-8").strip() == payload["transcript"]
    profile = json.loads((target / "profile.json").read_text(encoding="utf-8"))
    assert profile["schema"] == 1 and profile["language"] == "ja" and profile["id"] == "kana-voice"
    assert profile["transcript"] == payload["transcript"] and profile["durationS"] == prepared["durationS"]
    assert profile["sourceName"] == "kana_ref.wav"
    assert set(saved["profile"]["files"]) == {"ref_audio.wav", "ref_text.txt", "profile.json"}

    # nadpisanie istniejącego profilu → backup w data/backups/voices/<id>-<stamp>/
    again = save_voice_profile(
        cfg,
        "kana",
        {**payload, "transcript": "新しい台詞です。", "engine": "voxcpm2", "name": "Nowa nazwa"},
    )
    assert again["engine"] == "voxcpm2" and again["backup"] and again["backup"].startswith("backups/voices/")
    backup_dir = cfg.data_dir / again["backup"]
    assert (backup_dir / "ref_text.txt").read_text(encoding="utf-8").strip() == "……何よ、そんな顔して。"
    assert any("Nadpisano istniejący profil" in w for w in again["warnings"])
    profile2 = json.loads((target / "profile.json").read_text(encoding="utf-8"))
    assert profile2["name"] == "Nowa nazwa" and profile2["engine"] == "voxcpm2"
    assert (target / "ref_text.txt").read_text(encoding="utf-8").strip() == "新しい台詞です。"


def test_save_voice_profile_errors(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, tmp_path / "packs")
    prepared = prepare_clip(cfg, _wav_bytes(8.0))
    base = {"companionId": "kana", "draftId": prepared["draftId"], "profileId": "kana-voice", "engine": "qwen3-tts", "transcript": "これはテストです。"}

    with pytest.raises(VoiceWizardError) as exc:
        save_voice_profile(cfg, "kana", {**base, "profileId": "Zły Id!"})
    assert exc.value.code == "voice_invalid_profile"
    with pytest.raises(VoiceWizardError) as exc:
        save_voice_profile(cfg, "kana", {**base, "profileId": "placeholder"})
    assert exc.value.code == "voice_reserved_profile"
    with pytest.raises(VoiceWizardError) as exc:
        save_voice_profile(cfg, "kana", {**base, "engine": "xtts"})
    assert exc.value.code == "voice_invalid_engine"
    with pytest.raises(VoiceWizardError) as exc:
        save_voice_profile(cfg, "kana", {**base, "transcript": "  "})
    assert exc.value.code == "voice_transcript_empty"
    with pytest.raises(VoiceWizardError) as exc:
        save_voice_profile(cfg, "kana", {**base, "draftId": "deadbeef"})
    assert exc.value.code == "draft_not_found"
    with pytest.raises(VoiceWizardError) as exc:
        get_draft(cfg, "../../etc")
    assert exc.value.code == "draft_invalid"
    # nieudane walidacje nie tworzą katalogu profilu
    assert not (cfg.data_dir / "voices" / "kana-voice").exists()


# ------------------------------------------------------------------ WS


def test_ws_voice_wizard_prepare_test_save(tmp_path: Path, packs_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_transcribe(self, wav_bytes: bytes, language: str = "auto") -> tuple[str, str]:
        assert wav_bytes[:4] == b"RIFF"
        return "こんにちは、テストです。", "ja"

    monkeypatch.setattr(ASRService, "transcribe", fake_transcribe)
    cfg = _cfg(tmp_path, packs_dir)
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            audio_b64 = base64.b64encode(_wav_bytes(8.0)).decode("ascii")
            send(ws, "voice.prepare", {"audioBase64": audio_b64, "fileName": "nagranie.wav", "language": "ja"})
            ev, _ = _recv_until(ws, "voice.prepare.result")
            prep = ev["payload"]
            assert prep["ok"] is True and prep["kind"] == "voice_prepare"
            assert prep["sampleRate"] == 24000 and 7.5 <= prep["durationS"] <= 8.4
            assert prep["transcript"] == "こんにちは、テストです。" and prep["transcriptLang"] == "ja"
            assert prep["asrError"] is None and prep["warnings"] == []
            draft_id = prep["draftId"]
            assert (cfg.data_dir / "voice-drafts" / draft_id / "ref.wav").is_file()

            # test syntezy bez działającego TTS → czytelny błąd (nie crash)
            send(ws, "voice.test", {"companionId": "kana", "draftId": draft_id, "transcript": prep["transcript"]})
            ev, _ = _recv_until(ws, "voice.test.result")
            test_res = ev["payload"]
            assert test_res["ok"] is False and test_res["kind"] == "voice_test" and test_res["detail"]

            # zły draft → błąd walidacji
            send(ws, "voice.test", {"companionId": "kana", "draftId": "000000000000"})
            ev, _ = _recv_until(ws, "voice.test.result")
            assert ev["payload"]["ok"] is False

            # zapis profilu → pliki + zastosowanie w ustawieniach + snapshot
            send(
                ws,
                "voice.save",
                {
                    "companionId": "kana",
                    "draftId": draft_id,
                    "profileId": "kana-voice",
                    "name": "Głos Kany",
                    "engine": "qwen3-tts",
                    "transcript": prep["transcript"],
                },
            )
            ev, events = _recv_until(ws, "voice.save.result")
            save_res = ev["payload"]
            assert save_res["ok"] is True and save_res["applied"] is True and save_res["warnings"] == []
            assert save_res["profile"]["id"] == "kana-voice" and save_res["profile"]["refText"] == prep["transcript"]
            snap = next(e for e in events if e["type"] == "snapshot")
            kana = next(c for c in snap["payload"]["companions"] if c["id"] == "kana")
            assert kana["voice"]["mode"] == "clone" and kana["voice"]["profile"] == "kana-voice"
            assert kana["voice"]["engine"] == "qwen3-tts"
            assert kana["voice"]["refAudio"].endswith("voices/kana-voice/ref_audio.wav")
            assert kana["voice"]["refText"] == prep["transcript"]
            assert (cfg.data_dir / "voices" / "kana-voice" / "profile.json").is_file()

            # ponowny zapis → backup
            send(
                ws,
                "voice.save",
                {"companionId": "kana", "draftId": draft_id, "profileId": "kana-voice", "engine": "voxcpm2", "transcript": "別の台詞。"},
            )
            ev, _ = _recv_until(ws, "voice.save.result")
            assert ev["payload"]["ok"] is True and ev["payload"]["profile"]["backup"]
            assert any("Nadpisano" in w for w in ev["payload"]["warnings"])


def test_ws_voice_prepare_reports_asr_unavailable_and_bad_input(tmp_path: Path, packs_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_asr(self, wav_bytes: bytes, language: str = "auto") -> tuple[str, str]:
        raise ASRError("asr_unavailable", "Brak modelu ASR.")

    monkeypatch.setattr(ASRService, "transcribe", no_asr)
    cfg = _cfg(tmp_path, packs_dir)
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "voice.prepare", {"audioBase64": "!!!nie-base64!!!"})
            ev, _ = _recv_until(ws, "voice.prepare.result")
            assert ev["payload"]["ok"] is False and ev["payload"]["code"] == "voice_invalid"

            send(ws, "voice.prepare", {})
            ev, _ = _recv_until(ws, "voice.prepare.result")
            assert ev["payload"]["ok"] is False and ev["payload"]["code"] == "voice_empty"

            audio_b64 = base64.b64encode(_wav_bytes(8.0)).decode("ascii")
            send(ws, "voice.prepare", {"audioBase64": audio_b64, "fileName": "x.wav"})
            ev, _ = _recv_until(ws, "voice.prepare.result")
            prep = ev["payload"]
            assert prep["ok"] is True and prep["transcript"] == "" and prep["asrError"] == "Brak modelu ASR."
            assert any("wpisz transkrypt ręcznie" in w for w in prep["warnings"])

            # save bez transkryptu → błąd (transkrypt wymagany)
            send(ws, "voice.save", {"companionId": "kana", "draftId": prep["draftId"], "profileId": "kana-voice"})
            ev, _ = _recv_until(ws, "voice.save.result")
            assert ev["payload"]["ok"] is False and ev["payload"]["code"] == "voice_transcript_empty"

            # nieznana postać
            send(ws, "voice.save", {"companionId": "nie-ma", "draftId": prep["draftId"], "profileId": "kana-voice", "transcript": "テスト"})
            ev, _ = _recv_until(ws, "voice.save.result")
            assert ev["payload"]["ok"] is False and ev["payload"]["code"] == "unknown_companion"
