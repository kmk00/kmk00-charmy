"""Testy klienta TTS: payloady, graceful degradation i współpraca z atrapą workera."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from charmy_core.config import Config
from charmy_core.server import create_app
from charmy_core.tts import TTSError, TTSManager, build_synthesize_payload, voice_key

from conftest import hello, recv_until_idle, recv_until_type, send


def make_fake_tts_repo(tmp_path: Path) -> Path:
    """Tworzy atrapę repo z ``services/tts-qwen`` (stdlibowy serwer HTTP)."""
    repo = tmp_path / "fake-repo"
    project = repo / "services" / "tts-qwen"
    project.mkdir(parents=True, exist_ok=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "fake-tts"\nversion = "0.0.1"\nrequires-python = ">=3.10"\n', encoding="utf-8"
    )
    worker = r'''
import argparse, json, os, struct, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WAV = (
    b"RIFF" + (40).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
    + (1).to_bytes(2, "little") + (1).to_bytes(2, "little")
    + (24000).to_bytes(4, "little") + (48000).to_bytes(4, "little")
    + (2).to_bytes(2, "little") + (16).to_bytes(2, "little")
    + b"data" + (4).to_bytes(4, "little") + b"\x01\x00\x02\x00"
)

def log(entry):
    path = os.environ.get("CHARMY_FAKE_TTS_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *args):
        pass
    def _json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"ok": True, "engine": "qwen3-tts", "loaded": False, "models": {}})
        else:
            self._json(404, {"detail": "not found"})
    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}")
        except Exception:
            body = {}
        if self.path == "/synthesize":
            log({"path": "/synthesize", "body": body})
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(WAV)))
            self.send_header("X-Synth-Ms", "5")
            self.end_headers()
            self.wfile.write(WAV)
        elif self.path == "/synthesize_stream":
            log({"path": "/synthesize_stream", "body": body})
            hdr = {"charmy_stream": "v1", "engine": "voxcpm2", "format": "pcm16", "channels": 1, "sample_rate": 24000}
            pcm = b"\x10\x00\xf0\xff" * 120  # 240 samples = 10 ms @ 24 kHz
            meta = json.dumps({"event": "end", "audio_seconds": 0.01}).encode("utf-8")
            frames = b"CHARMY_STREAM_V1 " + json.dumps(hdr).encode("utf-8") + b"\n"
            if body.get("text") == "stream-error":
                err = json.dumps({"detail": "boom"}).encode("utf-8")
                frames += struct.pack(">BI", 3, len(err)) + err
            else:
                frames += (
                    struct.pack(">BI", 1, len(pcm)) + pcm
                    + struct.pack(">BI", 2, len(meta)) + meta
                )
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            # Partial chunks: header + half a frame, then the rest, then trailer.
            cut = max(1, len(frames) // 2)
            for part in (frames[:cut], frames[cut:]):
                self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
                self.wfile.flush()
                time.sleep(0.02)
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        elif self.path == "/unload":
            log({"path": "/unload"})
            self._json(200, {"ok": True})
        else:
            self._json(404, {"detail": "not found"})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
'''
    (project / "worker.py").write_text(worker, encoding="utf-8")
    # Atrapa workera VoxCPM2 (ten sam serwer obsługuje /synthesize_stream)
    vox = repo / "services" / "tts-voxcpm"
    vox.mkdir(parents=True, exist_ok=True)
    (vox / "pyproject.toml").write_text(
        '[project]\nname = "fake-tts-voxcpm"\nversion = "0.0.1"\nrequires-python = ">=3.10"\n', encoding="utf-8"
    )
    (vox / "worker.py").write_text(worker, encoding="utf-8")
    return repo


def test_build_payload_custom_and_clone(tmp_path: Path) -> None:
    custom = build_synthesize_payload(
        "こんにちは",
        {"profile": "kana", "engine": "qwen3-tts", "mode": "placeholder", "placeholderVoice": "ono_anna"},
        tmp_path,
    )
    assert custom == {
        "text": "こんにちは",
        "language": "Japanese",
        "mode": "custom",
        "speaker": "Ono_Anna",
        "instruct": None,
        "ref_audio": None,
        "ref_text": None,
    }
    clone = build_synthesize_payload(
        "さようなら",
        {"profile": "kana", "engine": "qwen3-tts", "mode": "clone", "placeholderVoice": "ono_anna", "refAudio": "data/voices/kana/ref.wav", "refText": "こんにちは"},
        tmp_path,
    )
    assert clone["mode"] == "clone"
    assert clone["ref_audio"] == str((tmp_path / "data/voices/kana/ref.wav").resolve())
    assert clone["ref_text"] == "こんにちは"
    assert clone["speaker"] is None
    # sam refAudio bez refText -> custom
    partial = build_synthesize_payload("x", {"mode": "clone", "refAudio": "a.wav"}, tmp_path)
    assert partial["mode"] == "custom"
    assert voice_key({"profile": "a"}) != voice_key({"profile": "b"})
    assert voice_key({"profile": "a", "refAudio": "x", "refText": "y"}) != voice_key({"profile": "a"})


def test_build_payload_emotion_refs_for_voxcpm2(tmp_path: Path) -> None:
    from charmy_core.tts import resolve_emotion_ref

    emo = tmp_path / "data" / "voices" / "placeholder" / "emotions"
    emo.mkdir(parents=True)
    for key, txt in {"neutral": "neutral line", "teasing": "teasing line", "angry": "angry line", "soft": "soft line"}.items():
        (emo / f"{key}.wav").write_bytes(b"RIFFxxxx")
        (emo / f"{key}.txt").write_text(txt, encoding="utf-8")
    data_dir = tmp_path / "data"
    voice = {"profile": "kana", "engine": "voxcpm2", "mode": "placeholder", "placeholderVoice": "Ono_Anna"}

    def payload(emotion: str | None = None, v: dict | None = None) -> dict:
        return build_synthesize_payload("テスト", v or voice, tmp_path, emotion=emotion, data_dir=data_dir)

    p = payload("teasing")
    assert p["mode"] == "clone" and p["ref_audio"] == str((emo / "teasing.wav").resolve()) and p["ref_text"] == "teasing line"
    assert payload("happy")["ref_audio"].endswith("teasing.wav")
    assert payload("surprised")["ref_audio"].endswith("teasing.wav")
    assert payload("annoyed")["ref_audio"].endswith("angry.wav")
    assert payload("pout")["ref_audio"].endswith("angry.wav")
    assert payload("sad")["ref_audio"].endswith("soft.wav")
    assert payload("shy")["ref_audio"].endswith("soft.wav")
    assert payload(None)["ref_audio"].endswith("neutral.wav")
    assert payload("thinking")["ref_audio"].endswith("neutral.wav")
    assert payload("neutral")["ref_text"] == "neutral line"
    # Qwen3-TTS nie używa refów emocji (placeholder Ono_Anna)
    q = payload("teasing", {**voice, "engine": "qwen3-tts"})
    assert q["mode"] == "custom" and q["ref_audio"] is None and q["speaker"] == "Ono_Anna"
    # jawny klip użytkownika ma pierwszeństwo przed refem emocji
    clone = payload("angry", {**voice, "refAudio": "data/voices/kana/ref.wav", "refText": "こんにちは"})
    assert clone["ref_audio"] == str((tmp_path / "data/voices/kana/ref.wav").resolve()) and clone["ref_text"] == "こんにちは"
    # brak plików w kubełku -> fallback (np. gdyby został tylko neutral, a szukamy soft)
    (emo / "soft.wav").unlink()
    assert resolve_emotion_ref("sad", data_dir)[0].endswith("neutral.wav")
    # brak wszystkich plików -> dotychczasowy placeholder
    for key in ("neutral", "teasing", "angry", "soft"):
        (emo / f"{key}.wav").unlink(missing_ok=True)
    assert resolve_emotion_ref("teasing", data_dir) is None
    fb = payload("teasing")
    assert fb["mode"] == "custom" and fb["speaker"] == "Ono_Anna"


@pytest.mark.asyncio
async def test_disabled_tts_manager_raises_tts_unavailable(tmp_path: Path) -> None:
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=tmp_path / "packs", tts_disable=True)
    mgr = TTSManager(cfg)
    assert mgr.available is False
    assert mgr.health()["ok"] is False
    with pytest.raises(TTSError) as exc:
        await mgr.synthesize("テスト", {"profile": "kana"})
    assert exc.value.reason == "tts_unavailable"
    await mgr.stop()


@pytest.mark.asyncio
async def test_missing_worker_raises_tts_unavailable(tmp_path: Path) -> None:
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=tmp_path / "packs", tts_disable=False)
    mgr = TTSManager(cfg)
    assert mgr.available is False
    with pytest.raises(TTSError) as exc:
        await mgr.synthesize("テスト", {"profile": "kana"})
    assert exc.value.reason == "tts_unavailable"
    assert mgr.health()["ok"] is False


@pytest.mark.asyncio
async def test_manager_spawns_fake_worker_synthesizes_and_unloads(tmp_path: Path, monkeypatch) -> None:
    repo = make_fake_tts_repo(tmp_path)
    log_path = tmp_path / "tts_requests.jsonl"
    monkeypatch.setenv("CHARMY_FAKE_TTS_LOG", str(log_path))
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=tmp_path / "packs",
        tts_disable=False,
        tts_start_timeout_s=40.0,
        tts_timeout_s=15.0,
        token="t",
    )
    mgr = TTSManager(cfg)
    try:
        wav = await mgr.synthesize("こんにちは", {"profile": "kana", "engine": "qwen3-tts", "mode": "placeholder", "placeholderVoice": "ono_anna"})
        assert wav[:4] == b"RIFF"
        assert mgr.health()["ok"] is True
        wav2 = await mgr.synthesize(
            "さようなら",
            {
                "profile": "hana",
                "engine": "qwen3-tts",
                "mode": "clone",
                "placeholderVoice": "ono_anna",
                "refAudio": "data/voices/hana/ref.wav",
                "refText": "こんにちは",
            },
        )
        assert wav2[:4] == b"RIFF"
        # zmiana głosu -> /unload
        await mgr.switch_voice({"profile": "kana", "engine": "qwen3-tts", "mode": "placeholder", "placeholderVoice": "ono_anna"})
        entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        synths = [e for e in entries if e["path"] == "/synthesize"]
        assert len(synths) == 2
        assert synths[0]["body"] == {
            "text": "こんにちは",
            "language": "Japanese",
            "mode": "custom",
            "speaker": "Ono_Anna",
            "instruct": None,
            "ref_audio": None,
            "ref_text": None,
        }
        assert synths[1]["body"]["mode"] == "clone"
        assert synths[1]["body"]["ref_audio"] == str((repo / "data/voices/hana/ref.wav").resolve())
        assert synths[1]["body"]["ref_text"] == "こんにちは"
        assert any(e["path"] == "/unload" for e in entries)
        proc = mgr._proc
        assert proc is not None and proc.returncode is None
    finally:
        await mgr.stop()
    assert proc is not None and proc.returncode is not None


@pytest.mark.asyncio
async def test_worker_crash_maps_to_tts_error(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "crash-repo"
    project = repo / "services" / "tts-qwen"
    project.mkdir(parents=True, exist_ok=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "fake-tts-crash"\nversion = "0.0.1"\nrequires-python = ">=3.10"\n', encoding="utf-8"
    )
    (project / "worker.py").write_text("import sys\nsys.stderr.write('boom\\n')\nsys.exit(3)\n", encoding="utf-8")
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=tmp_path / "packs",
        tts_disable=False,
        tts_start_timeout_s=30.0,
        tts_timeout_s=10.0,
        token="t",
    )
    mgr = TTSManager(cfg)
    try:
        with pytest.raises(TTSError) as exc:
            await mgr.synthesize("テスト", {"profile": "kana"})
        assert exc.value.reason == "tts_error"
        assert (cfg.logs_dir / "tts-worker.log").is_file()
    finally:
        await mgr.stop()


def test_ws_turn_and_tts_test_with_fake_worker(tmp_path: Path, packs_dir: Path, monkeypatch) -> None:
    repo = make_fake_tts_repo(tmp_path)
    monkeypatch.setenv("CHARMY_FAKE_TTS_LOG", str(tmp_path / "tts_requests.jsonl"))
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=False,
        autonomy_disable=True,
        token="test-token",
        tts_start_timeout_s=40.0,
        tts_timeout_s=15.0,
        extraction_timeout_s=2.0,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            init = hello(ws)
            assert init["payload"]["health"]["tts"]["ok"] is True
            send(ws, "user.text", {"text": "Hej"})
            events = recv_until_idle(ws)
            compact = []
            for e in events:
                p = e.get("payload", {})
                compact.append(("state", p.get("state")) if e["type"] == "state" else (e["type"], p.get("lineId") or p.get("turnId")))
            assert compact == [
                ("state", "thinking"),
                ("state", "speaking"),
                ("utterance.line", "turn-1-0"),
                ("audio.line", "turn-1-0"),
                ("utterance.line", "turn-1-1"),
                ("audio.line", "turn-1-1"),
                ("utterance.end", "turn-1"),
                ("state", "idle"),
            ]
            for audio in [e for e in events if e["type"] == "audio.line"]:
                wav = base64.b64decode(audio["payload"]["dataBase64"])
                assert wav[:4] == b"RIFF"
                assert audio["payload"]["format"] == "wav"
            # ekstrakcja pamięci mogła wysłać snapshot w tle
            recv_until_type(ws, "memory.snapshot")

            send(ws, "tts.test", {"text": "テストです。"})
            msgs = [ws.receive_json() for _ in range(6)]
            kinds = [(m["type"], m["payload"].get("state") or m["payload"].get("turnId")) for m in msgs]
            assert kinds == [
                ("tts.test.result", None),
                ("state", "speaking"),
                ("utterance.line", "tts-test-1"),
                ("audio.line", "tts-test-1"),
                ("utterance.end", "tts-test-1"),
                ("state", "idle"),
            ]
            assert msgs[0]["payload"]["ok"] is True
            assert "latencyMs" in msgs[0]["payload"]
            assert msgs[2]["payload"]["ja"] == "テストです。"
            assert base64.b64decode(msgs[3]["payload"]["dataBase64"])[:4] == b"RIFF"

            entries = [json.loads(line) for line in (tmp_path / "tts_requests.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
            # 2 linie tury + 1 linia tts.test
            assert len([e for e in entries if e["path"] == "/synthesize"]) == 3
            ws_ping = "/synthesize"
            assert any(e["path"] == ws_ping and e["body"]["text"] == "テストです。" for e in entries)
    # worker zatrzymany przy shutdownie
    orch = app.state.orchestrator
    assert orch.tts._proc is None


@pytest.mark.asyncio
async def test_tts_disk_cache_serves_repeated_line_without_worker_call(tmp_path: Path, monkeypatch) -> None:
    repo = make_fake_tts_repo(tmp_path)
    log_path = tmp_path / "tts_requests.jsonl"
    monkeypatch.setenv("CHARMY_FAKE_TTS_LOG", str(log_path))
    monkeypatch.delenv("CHARMY_TTS_CACHE", raising=False)
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=tmp_path / "packs",
        tts_disable=False,
        tts_start_timeout_s=40.0,
        tts_timeout_s=15.0,
        token="t",
    )
    voice = {"profile": "kana", "engine": "qwen3-tts", "mode": "placeholder", "placeholderVoice": "ono_anna"}
    mgr = TTSManager(cfg)
    try:
        first = await mgr.synthesize("こんにちは", voice)
        second = await mgr.synthesize("こんにちは", voice)
        assert first[:4] == b"RIFF" and second == first
        entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len([e for e in entries if e["path"] == "/synthesize"]) == 1
        assert len(list((tmp_path / "data" / "tts-cache").glob("*.wav"))) == 1
        # inny tekst -> nowa synteza
        await mgr.synthesize("さようなら", voice)
        entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len([e for e in entries if e["path"] == "/synthesize"]) == 2
    finally:
        await mgr.stop()


def test_pcm16_wav_roundtrip() -> None:
    from charmy_core.tts import parse_wav_pcm, pcm16_to_wav

    pcm = b"\x01\x00\x02\x00\xff\x7f\x00\x80"
    wav = pcm16_to_wav(pcm, 24000, 1)
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE"
    sr, ch, parsed = parse_wav_pcm(wav)
    assert (sr, ch, parsed) == (24000, 1, pcm)
    with pytest.raises(ValueError):
        parse_wav_pcm(b"not a wav file at all......................................")


@pytest.mark.asyncio
async def test_stream_voxcpm2_parses_charmy_stream_frames_and_caches(tmp_path: Path, monkeypatch) -> None:
    repo = make_fake_tts_repo(tmp_path)
    log_path = tmp_path / "tts_requests.jsonl"
    monkeypatch.setenv("CHARMY_FAKE_TTS_LOG", str(log_path))
    monkeypatch.delenv("CHARMY_TTS_CACHE", raising=False)
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=tmp_path / "packs",
        tts_disable=False,
        tts_start_timeout_s=40.0,
        tts_timeout_s=15.0,
        token="t",
    )
    voice = {"profile": "kana", "engine": "voxcpm2", "mode": "placeholder", "placeholderVoice": "Ono_Anna"}
    mgr = TTSManager(cfg)
    try:
        assert mgr.supports_stream(voice) is True
        assert mgr.supports_stream({**voice, "engine": "qwen3-tts"}) is False
        events = [ev async for ev in mgr.stream("こんにちは", voice)]
        kinds = [k for k, _ in events]
        assert kinds == ["start", "chunk", "end"]
        start = events[0][1]
        assert start["sample_rate"] == 24000 and start["channels"] == 1 and start["engine"] == "voxcpm2" and start["cached"] is False
        pcm = events[1][1]
        assert len(pcm) == 480
        end = events[2][1]
        assert end["cached"] is False and end["chunks"] == 1 and abs(end["audio_seconds"] - 0.01) < 1e-6
        # cache: powtórka nie woła workera
        again = [ev async for ev in mgr.stream("こんにちは", voice)]
        assert [k for k, _ in again] == ["start", "chunk", "end"]
        assert again[0][1]["cached"] is True and again[1][1] == pcm and again[2][1]["cached"] is True
        entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len([e for e in entries if e["path"] == "/synthesize_stream"]) == 1
        assert len(list((tmp_path / "data" / "tts-cache").glob("*.wav"))) == 1
    finally:
        await mgr.stop()


@pytest.mark.asyncio
async def test_stream_error_frame_maps_to_tts_error(tmp_path: Path, monkeypatch) -> None:
    repo = make_fake_tts_repo(tmp_path)
    monkeypatch.setenv("CHARMY_FAKE_TTS_LOG", str(tmp_path / "tts_requests.jsonl"))
    monkeypatch.delenv("CHARMY_TTS_CACHE", raising=False)
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=tmp_path / "packs",
        tts_disable=False,
        tts_start_timeout_s=40.0,
        tts_timeout_s=15.0,
        token="t",
    )
    voice = {"profile": "kana", "engine": "voxcpm2", "mode": "placeholder", "placeholderVoice": "Ono_Anna"}
    mgr = TTSManager(cfg)
    try:
        got = []
        with pytest.raises(TTSError) as exc:
            async for ev in mgr.stream("stream-error", voice):
                got.append(ev)
        assert exc.value.reason == "tts_error" and "boom" in exc.value.message
        # nagłówek mógł zostać wysłany przed ramką błędu, ale żaden chunk audio nie wyciekł
        assert [k for k, _ in got] in ([], ["start"])
        # błąd nie trafia do cache
        again = []
        with pytest.raises(TTSError):
            async for ev in mgr.stream("stream-error", voice):
                again.append(ev)
        assert again == [] or again[0][0] == "start"
    finally:
        await mgr.stop()


def test_ws_turn_streams_audio_for_voxcpm2_pack(tmp_path: Path, packs_dir: Path, monkeypatch) -> None:
    import yaml

    repo = make_fake_tts_repo(tmp_path)
    log_path = tmp_path / "tts_requests.jsonl"
    monkeypatch.setenv("CHARMY_FAKE_TTS_LOG", str(log_path))
    monkeypatch.delenv("CHARMY_TTS_CACHE", raising=False)
    pack_path = packs_dir / "kana" / "pack.yaml"
    pack = yaml.safe_load(pack_path.read_text(encoding="utf-8"))
    pack["voice"]["engine"] = "voxcpm2"
    pack_path.write_text(yaml.safe_dump(pack, allow_unicode=True, sort_keys=False), encoding="utf-8")
    emo = tmp_path / "data" / "voices" / "placeholder" / "emotions"
    emo.mkdir(parents=True, exist_ok=True)
    for key in ("neutral", "teasing"):
        (emo / f"{key}.wav").write_bytes(b"RIFFfake")
        (emo / f"{key}.txt").write_text(f"{key} ref", encoding="utf-8")
    cfg = Config(
        repo_root=repo,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=False,
        autonomy_disable=True,
        token="test-token",
        tts_start_timeout_s=40.0,
        tts_timeout_s=15.0,
        extraction_timeout_s=2.0,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "user.text", {"text": "Hej"})
            events = recv_until_idle(ws)
            compact = []
            for e in events:
                p = e.get("payload", {})
                if e["type"] == "state":
                    compact.append(("state", p.get("state")))
                elif e["type"] in ("utterance.line", "audio.stream.start", "audio.stream.chunk", "audio.stream.end", "audio.line"):
                    compact.append((e["type"], p.get("lineId")))
            assert ("audio.line", "turn-1-0") not in compact and ("audio.line", "turn-1-1") not in compact
            assert compact[:4] == [
                ("state", "thinking"),
                ("state", "speaking"),
                ("utterance.line", "turn-1-0"),
                ("audio.stream.start", "turn-1-0"),
            ]
            line0 = compact[2:compact.index(("utterance.line", "turn-1-1"))]
            assert line0[1:] == [
                ("audio.stream.start", "turn-1-0"),
                ("audio.stream.chunk", "turn-1-0"),
                ("audio.stream.end", "turn-1-0"),
            ]
            chunks = [e for e in events if e["type"] == "audio.stream.chunk" and e["payload"]["lineId"] == "turn-1-0"]
            assert base64.b64decode(chunks[0]["payload"]["dataBase64"]) == b"\x10\x00\xf0\xff" * 120
            starts = [e for e in events if e["type"] == "audio.stream.start"]
            assert starts[0]["payload"]["sampleRate"] == 24000 and starts[0]["payload"]["engine"] == "voxcpm2"
            ends = [e for e in events if e["type"] == "audio.stream.end"]
            assert len(ends) == 2 and ends[0]["payload"]["chunks"] == 1 and ends[0]["payload"]["cached"] is False
            # druga linia tego samego tekstu? (przykładowe odpowiedzi mocka są różne) — sprawdzamy tylko brak audio.line
            recv_until_type(ws, "memory.snapshot")
    entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len([e for e in entries if e["path"] == "/synthesize_stream"]) >= 1
    assert not any(e["path"] == "/synthesize" for e in entries)
    # M2-05: linie mocka mają emocje "thinking" (kubełek neutral) i "teasing" -> refy emocji w payloadzie
    bodies = [e["body"] for e in entries if e["path"] == "/synthesize_stream"]
    assert bodies[0]["mode"] == "clone" and bodies[0]["ref_audio"].endswith("neutral.wav") and bodies[0]["ref_text"] == "neutral ref"
    assert bodies[1]["mode"] == "clone" and bodies[1]["ref_audio"].endswith("teasing.wav") and bodies[1]["ref_text"] == "teasing ref"
