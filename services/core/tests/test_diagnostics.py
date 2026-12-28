"""Testy diagnostyki (M3-07) i backupów pamięci (M3-08)."""

from __future__ import annotations

import json
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from charmy_core.config import Config
from charmy_core.diagnostics import (
    collect_diagnostics,
    dir_size,
    export_logs,
    export_memory_backup,
    import_memory_backup,
    list_memory_backups,
    load_known_secrets,
    probe_gpu,
    sanitize_text,
)
from charmy_core.memory import MemoryManager
from charmy_core.server import create_app

from conftest import hello, send


def _make_cfg(tmp_path: Path) -> Config:
    return Config(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=tmp_path / "packs",
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
    )


def _seed_memory(mm: MemoryManager, cid: str) -> None:
    store = mm.store(cid)
    store.add_fact("user", "name", "Łukasz", importance=0.9, confidence=0.95)
    store.add_fact("user", "likes", "herbata", importance=0.7)
    store.add_episode("Rozmowa o teatrze i herbacie.", valence=0.4, importance=0.6)
    store.add_loop("Zapytać o premierę sztuki", due_at="2099-01-01")
    store.update_state({"affinity": 0.15, "trust": 0.1, "energy": -0.3})
    store.save_turn(
        "turn-1",
        "Lubię herbatę",
        "pl",
        [{"ja": "へえ、お茶好きなの。", "gloss": "Oh, you like tea.", "emotion": "teasing", "intensity": 0.5, "motion": None}],
    )


def test_dir_size_sums_files_recursively(tmp_path: Path) -> None:
    sub = tmp_path / "a" / "b"
    sub.mkdir(parents=True)
    (tmp_path / "a" / "x.txt").write_bytes(b"12345")
    (sub / "y.bin").write_bytes(b"123")
    assert dir_size(tmp_path) == 8
    assert dir_size(tmp_path / "missing") == 0


def test_sanitize_text_redacts_keys_and_patterns() -> None:
    raw = (
        "Authorization: Bearer abcdef123456\n"
        "key=oc_ABCDEF1234567890 and sk-supersecret999\n"
        '{"opencodeApiKey": "oc_ZZZZZZZZZZZZ"}\n'
        "my-secret-value-123 appears here\n"
    )
    clean, count = sanitize_text(raw, ["my-secret-value-123"])
    assert "abcdef123456" not in clean
    assert "oc_ABCDEF1234567890" not in clean and "oc_[REDACTED]" in clean
    assert "sk-supersecret999" not in clean and "sk-[REDACTED]" in clean
    assert "oc_ZZZZZZZZZZZZ" not in clean and '"[REDACTED]"' in clean
    assert "my-secret-value-123" not in clean and "[REDACTED]" in clean
    assert count >= 5
    # krótkie/bezpieczne teksty bez zmian
    assert sanitize_text("zwykły log bez kluczy") == ("zwykły log bez kluczy", 0)


def test_probe_gpu_parses_nvidia_smi_and_handles_failures(monkeypatch) -> None:
    monkeypatch.delenv("CHARMY_GPU_PROBE", raising=False)
    monkeypatch.setattr("charmy_core.diagnostics.shutil.which", lambda name: "/usr/bin/nvidia-smi")

    def ok_runner(cmd, **kwargs):
        assert cmd[1].startswith("--query-gpu=")
        return SimpleNamespace(returncode=0, stdout="NVIDIA GeForce RTX 5070 Ti, 2613, 16303\n")

    assert probe_gpu(ok_runner) == {
        "available": True,
        "name": "NVIDIA GeForce RTX 5070 Ti",
        "usedMb": 2613,
        "totalMb": 16303,
    }

    def failing_runner(cmd, **kwargs):
        raise FileNotFoundError("no nvidia-smi")

    assert probe_gpu(failing_runner) == {"available": False}
    assert probe_gpu(lambda *a, **k: SimpleNamespace(returncode=1, stdout="")) == {"available": False}
    monkeypatch.setenv("CHARMY_GPU_PROBE", "0")
    assert probe_gpu(lambda *a, **k: SimpleNamespace(returncode=0, stdout="GPU, 1, 2")) == {"available": False}


def test_load_known_secrets_reads_secrets_json(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.data_dir.mkdir(parents=True)
    (cfg.data_dir / "secrets.json").write_text(json.dumps({"opencodeApiKey": "oc_TESTKEY1234567890"}), encoding="utf-8")
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    assert load_known_secrets(cfg) == ["oc_TESTKEY1234567890"]


def test_collect_diagnostics_counts_storage_and_memory(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.logs_dir.mkdir(parents=True)
    (cfg.logs_dir / "core.log").write_text("hello log\n", encoding="utf-8")
    (cfg.data_dir / "tts-cache").mkdir(parents=True)
    (cfg.data_dir / "tts-cache" / "x.wav").write_bytes(b"R" * 100)
    mm = MemoryManager(cfg)
    _seed_memory(mm, "kana")
    health = {"llm": {"ok": True, "provider": "opencode-go", "model": "deepseek-v4.1-flash"}, "tts": {"ok": True}, "asr": {"ok": False}}
    data = collect_diagnostics(
        cfg,
        health=health,
        companions=[{"id": "kana", "name": "Arima Kana"}, {"id": "shiori", "name": "Kurose Shiori"}],
        memory_manager=mm,
        started_at=time.time() - 30,
        gpu={"available": True, "name": "GPU", "usedMb": 100, "totalMb": 1000},
    )
    assert data["ok"] is True and data["health"]["llm"]["ok"] is True
    assert data["gpu"]["name"] == "GPU"
    assert data["app"]["version"] and data["app"]["uptimeSeconds"] >= 29
    assert data["storage"]["ttsCacheBytes"] == 100
    assert data["storage"]["logsBytes"] >= 10
    assert data["storage"]["dataBytes"] >= 100
    kana = next(c for c in data["companions"] if c["id"] == "kana")
    assert kana["name"] == "Arima Kana"
    assert (kana["facts"], kana["activeFacts"], kana["episodes"], kana["openLoops"]) == (2, 2, 1, 1)
    assert kana["dbBytes"] > 0
    shiori = next(c for c in data["companions"] if c["id"] == "shiori")
    assert (shiori["facts"], shiori["episodes"]) == (0, 0)
    assert [log["name"] for log in data["logs"]] == ["core.log"]
    assert data["backups"] == []
    mm.close_all()


def test_export_logs_sanitizes_skips_binary_and_writes_manifest(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.logs_dir.mkdir(parents=True)
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    (cfg.data_dir / "secrets.json").write_text(json.dumps({"opencodeApiKey": "oc_SUPERSECRET123456"}), encoding="utf-8")
    (cfg.logs_dir / "core.log").write_text(
        "start\nkey oc_SUPERSECRET123456 used\npattern oc_PATTERNKEY123456 here\n"
        "Authorization: Bearer tok_abcdef123456\nsk-LEAKEDKEY999\n",
        encoding="utf-8",
    )
    (cfg.logs_dir / "latency.jsonl").write_text('{"turnId":"turn-1"}\n', encoding="utf-8")
    (cfg.logs_dir / "ptt-debug.wav").write_bytes(b"RIFF....WAVEfmt binary")
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)

    result = export_logs(cfg)
    assert result["ok"] is True and result["kind"] == "logs"
    assert result["file"].startswith("exports/logs-") and result["file"].endswith(".zip")
    zip_path = cfg.data_dir / result["file"]
    assert zip_path.is_file() and result["sizeBytes"] == zip_path.stat().st_size
    assert result["skipped"] == ["ptt-debug.wav"]
    assert result["redactions"] >= 3
    assert [f["name"] for f in result["files"]] == ["core.log", "latency.jsonl"]
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        assert names == {"manifest.json", "logs/core.log", "logs/latency.jsonl"}
        core_log = zf.read("logs/core.log").decode("utf-8")
        assert "oc_SUPERSECRET123456" not in core_log and "oc_PATTERNKEY123456" not in core_log
        assert "tok_abcdef123456" not in core_log
        assert "sk-LEAKEDKEY999" not in core_log
        assert "key [REDACTED] used" in core_log and "pattern oc_[REDACTED] here" in core_log
        assert "sk-[REDACTED]" in core_log
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["kind"] == "charmy-logs-export"
        assert manifest["redactions"] == result["redactions"]
        assert manifest["skipped"] == ["ptt-debug.wav"]
        assert "secrets" not in json.dumps(manifest).lower() or "secrets.json" in json.dumps(manifest)
        assert "oc_SUPERSECRET123456" not in zf.read("manifest.json").decode("utf-8")


def test_export_logs_truncates_huge_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("charmy_core.diagnostics.MAX_LOG_FILE_BYTES", 64)
    cfg = _make_cfg(tmp_path)
    cfg.logs_dir.mkdir(parents=True)
    (cfg.logs_dir / "core.log").write_text("A" * 50 + "B" * 100, encoding="utf-8")
    result = export_logs(cfg, extra_secrets=[])
    assert result["truncated"] is True
    with zipfile.ZipFile(cfg.data_dir / result["file"]) as zf:
        content = zf.read("logs/core.log").decode("utf-8")
    assert content.startswith("[... pominięto starsze bajty:")
    assert content.endswith("B" * 64) and "A" not in content


def test_export_logs_without_logs_dir_raises(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    with pytest.raises(ValueError):
        export_logs(cfg)


def test_memory_backup_roundtrip_restores_facts_episodes_loops_state_and_history(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    mm = MemoryManager(cfg)
    _seed_memory(mm, "kana")
    _seed_memory(mm, "shiori")
    backup = export_memory_backup(cfg, mm, ["kana", "shiori"])
    assert backup["ok"] is True and backup["kind"] == "backup"
    assert backup["file"].startswith("backups/memory-") and backup["file"].endswith(".json")
    assert backup["companions"]["kana"] == {"facts": 2, "episodes": 1, "loops": 1, "turns": 2}
    path = cfg.data_dir / backup["file"]
    assert path.is_file() and backup["sizeBytes"] == path.stat().st_size
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["kind"] == "charmy-memory-backup" and payload["schema"] == 1
    assert set(payload["companions"]) == {"kana", "shiori"}

    listed = list_memory_backups(cfg)
    assert len(listed) == 1 and listed[0]["valid"] is True
    assert listed[0]["file"] == backup["file"]
    assert listed[0]["companions"]["shiori"]["facts"] == 2

    # niszczymy pamięć i importujemy backup
    store = mm.store("kana")
    store.reset("all")
    store.add_fact("user", "cat", "Mochi")
    assert store.get_snapshot()["facts"][0]["predicate"] == "cat"
    result = import_memory_backup(cfg, mm, path.name, valid_ids={"kana", "shiori"})
    assert result["ok"] is True and result["kind"] == "import"
    assert result["imported"]["kana"] == {"facts": 2, "episodes": 1, "loops": 1, "turns": 2, "state": 5}
    assert result["skipped"] == []

    snap = store.get_snapshot()
    assert {(f["predicate"], f["value"]) for f in snap["facts"]} == {("name", "Łukasz"), ("likes", "herbata")}
    assert snap["episodes"][0]["summary"] == "Rozmowa o teatrze i herbacie."
    assert snap["loops"][0]["text"] == "Zapytać o premierę sztuki" and snap["loops"][0]["status"] == "open"
    assert snap["state"]["affinity"] == pytest.approx(0.65) and snap["state"]["energy"] == pytest.approx(0.4)
    history = store.get_history(10)
    assert len(history) == 1 and history[0]["user_text"] == "Lubię herbatę"
    assert history[0]["lines"][0]["ja"] == "へえ、お茶好きなの。"
    assert store.retrieve("herbata")["facts"], "FTS powinien działać po imporcie"
    mm.close_all()


def test_import_backup_validation_and_filtering(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    mm = MemoryManager(cfg)
    _seed_memory(mm, "kana")
    backup = export_memory_backup(cfg, mm, ["kana", "shiori"])
    name = backup["name"]
    backups_dir = cfg.data_dir / "backups"

    # zła nazwa / traversal / brak pliku
    for bad in ("", "../x.json", "sub/x.json", "x.txt", "memory-missing.json"):
        with pytest.raises(ValueError):
            import_memory_backup(cfg, mm, bad, valid_ids={"kana"})

    # uszkodzony JSON i zły format
    (backups_dir / "memory-corrupt.json").write_text("{nie json", encoding="utf-8")
    (backups_dir / "memory-wrong.json").write_text(json.dumps({"kind": "other"}), encoding="utf-8")
    listed = list_memory_backups(cfg)
    by_name = {entry["name"]: entry for entry in listed}
    assert by_name["memory-corrupt.json"]["valid"] is False
    assert by_name["memory-wrong.json"]["valid"] is False
    with pytest.raises(ValueError):
        import_memory_backup(cfg, mm, "memory-corrupt.json")
    with pytest.raises(ValueError):
        import_memory_backup(cfg, mm, "memory-wrong.json")

    # zła wersja schematu w poprawnym pliku
    payload = json.loads((backups_dir / name).read_text(encoding="utf-8"))
    payload["schema"] = 2
    (backups_dir / "memory-v2.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        import_memory_backup(cfg, mm, "memory-v2.json")

    # backup niepasujący do żadnej znanej postaci
    with pytest.raises(ValueError):
        import_memory_backup(cfg, mm, name, valid_ids={"mika"})

    # częściowy import (część postaci pominięta)
    payload = json.loads((backups_dir / name).read_text(encoding="utf-8"))
    payload["companions"]["unknown"] = {"schema": 1, "facts": [], "episodes": [], "loops": [], "turns": [], "state": {}}
    (backups_dir / "memory-mixed.json").write_text(json.dumps(payload), encoding="utf-8")
    res = import_memory_backup(cfg, mm, "memory-mixed.json", valid_ids={"shiori"})
    assert res["imported"] == {"shiori": {"facts": 0, "episodes": 0, "loops": 0, "turns": 0, "state": 5}}
    assert res["skipped"] == ["kana", "unknown"]
    mm.close_all()


def test_ws_diagnostics_and_backup_flow(tmp_path: Path, packs_dir: Path) -> None:
    cfg = Config(
        repo_root=tmp_path,
        data_dir=tmp_path / "data",
        packs_dir=packs_dir,
        tts_disable=True,
        autonomy_disable=True,
        token="test-token",
        autonomy_tick_s=0.05,
    )
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    (cfg.logs_dir / "core.log").write_text("test log oc_WSKEY1234567890\n", encoding="utf-8")
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            project = app.state.orchestrator
            store = project.memory.store("kana")
            store.add_fact("user", "name", "Łukasz")

            send(ws, "diagnostics.get")
            diag = ws.receive_json()
            while diag.get("type") != "diagnostics.result":
                diag = ws.receive_json()
            payload = diag["payload"]
            assert payload["ok"] is True
            assert payload["app"]["version"]
            assert payload["health"]["tts"]["ok"] is False  # tts_disable
            kana = next(c for c in payload["companions"] if c["id"] == "kana")
            assert kana["facts"] == 1 and kana["activeFacts"] == 1
            assert any(log["name"] == "core.log" for log in payload["logs"])
            assert payload["backups"] == []

            send(ws, "diagnostics.exportLogs")
            exp = ws.receive_json()
            while exp.get("type") != "diagnostics.export.result":
                exp = ws.receive_json()
            assert exp["payload"]["ok"] is True and exp["payload"]["kind"] == "logs"
            assert exp["payload"]["redactions"] >= 1
            assert (tmp_path / "data" / exp["payload"]["file"]).is_file()

            send(ws, "memory.backup")
            bk = ws.receive_json()
            while bk.get("type") != "backup.result":
                bk = ws.receive_json()
            assert bk["payload"]["ok"] is True and bk["payload"]["kind"] == "backup"
            backup_name = bk["payload"]["name"]
            assert bk["payload"]["companions"]["kana"]["facts"] == 1
            assert bk["payload"]["companions"]["mika"]["facts"] == 0

            # diagnostics.get pokazuje nowy backup
            send(ws, "diagnostics.get")
            diag2 = ws.receive_json()
            while diag2.get("type") != "diagnostics.result":
                diag2 = ws.receive_json()
            assert len(diag2["payload"]["backups"]) == 1
            assert diag2["payload"]["backups"][0]["name"] == backup_name

            # import: najpierw zmieniamy pamięć, potem przywracamy backup
            store.reset("all")
            store.add_fact("user", "name", "Inny")
            send(ws, "memory.import", {"file": backup_name})
            got_import = False
            got_snapshot = False
            for _ in range(10):
                ev = ws.receive_json()
                if ev["type"] == "backup.import.result":
                    got_import = True
                    assert ev["payload"]["ok"] is True
                    assert ev["payload"]["imported"]["kana"]["facts"] == 1
                elif ev["type"] == "memory.snapshot" and ev["payload"]["companionId"] == "kana":
                    got_snapshot = True
                if got_import and got_snapshot:
                    break
            assert got_import and got_snapshot
            assert store.get_snapshot()["facts"][0]["value"] == "Łukasz"

            send(ws, "memory.import", {"file": "../etc/passwd.json"})
            bad = ws.receive_json()
            while bad.get("type") != "backup.import.result":
                bad = ws.receive_json()
            assert bad["payload"]["ok"] is False and bad["payload"]["detail"]
