"""Testy importu/eksportu paczek companionów (M3-01)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import shutil
import zipfile
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from charmy_core.config import Config
from charmy_core.pack_transfer import (
    MANIFEST_KIND,
    MAX_ZIP_BYTES,
    PackTransferError,
    export_pack,
    install_pack_zip,
    inspect_pack_zip,
    pack_summary,
)
from charmy_core.packs import load_packs
from charmy_core.server import create_app

from conftest import hello, send, write_pack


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


def _zip_files(files: dict[str, bytes], *, kind: str = MANIFEST_KIND, schema: object = 1, include_manifest: bool = True) -> bytes:
    buf = io.BytesIO()
    manifest = {
        "kind": kind,
        "schema": schema,
        "appVersion": "0.1.0",
        "exportedAt": "2026-12-28T00:00:00+00:00",
        "pack": {"id": "kana"},
        "files": [
            {"name": name, "sizeBytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in sorted(files.items())
        ],
        "privateVoice": {"stripped": False, "fields": []},
    }
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if include_manifest:
            zf.writestr("manifest.json", json.dumps(manifest))
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _zip_entries(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def _read_export_zip(result: dict) -> tuple[bytes, dict[str, bytes]]:
    path = Path(result["_data_dir"]) / result["file"]
    data = path.read_bytes()
    return data, _zip_entries(data)


def test_export_pack_manifest_hashes_and_inspect(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    packs, problems = load_packs(packs_dir)
    assert not problems
    res = export_pack(cfg, packs, "kana")
    assert res["ok"] is True and res["kind"] == "pack_export" and res["companionId"] == "kana"
    assert res["file"].startswith("exports/packs/kana-") and res["file"].endswith(".zip")
    assert res["privateVoiceStripped"] is False and res["warnings"] == []
    zip_path = cfg.data_dir / res["file"]
    assert zip_path.is_file() and res["sizeBytes"] == zip_path.stat().st_size
    raw = zip_path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = set(zf.namelist())
        assert names == {"manifest.json", "pack.yaml", "persona.md", "examples.jsonl", "events.yaml"}
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["kind"] == "charmy-pack" and manifest["schema"] == 1
        assert manifest["pack"]["id"] == "kana" and manifest["pack"]["name"] == "Arima Kana"
        assert manifest["privateVoice"] == {"stripped": False, "fields": []}
        declared = {item["name"]: item for item in manifest["files"]}
        assert set(declared) == {"pack.yaml", "persona.md", "examples.jsonl", "events.yaml"}
        for name, item in declared.items():
            content = zf.read(name)
            assert item["sizeBytes"] == len(content)
            assert item["sha256"] == hashlib.sha256(content).hexdigest()
        assert yaml.safe_load(zf.read("pack.yaml"))["id"] == "kana"
        assert all(not name.endswith(".wav") for name in names)

    preview = inspect_pack_zip(cfg, raw, filename="kana.zip", existing_ids={"kana"})
    assert preview["ok"] is True and preview["kind"] == "pack_inspect"
    assert preview["source"] == "kana.zip" and preview["id"] == "kana" and preview["name"] == "Arima Kana"
    assert preview["examplesCount"] == 3 and preview["reactionsCount"] == 6 and preview["personaChars"] > 0
    assert preview["hasGreeting"] is True
    assert preview["voice"]["privateVoice"] is False and preview["voice"]["engine"] == "qwen3-tts"
    assert preview["avatar"] == {"type": "live2d", "model": "haru", "scale": 1.0}
    assert preview["existing"] is True and preview["needsOverwrite"] is True
    assert any("już istnieje" in w for w in preview["warnings"])
    fresh = inspect_pack_zip(cfg, raw, filename="kana.zip", existing_ids=set())
    assert fresh["existing"] is False and fresh["warnings"] == []


def test_export_strips_private_voice_and_import_blocks_private_refs(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    pack_yaml = packs_dir / "kana" / "pack.yaml"
    raw = yaml.safe_load(pack_yaml.read_text(encoding="utf-8"))
    raw["voice"]["ref_audio"] = "data/voices/seiyuu/private_ref.wav"
    raw["voice"]["ref_text"] = "こんにちは"
    pack_yaml.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False), encoding="utf-8")
    packs, _ = load_packs(packs_dir)
    assert packs["kana"].voice["mode"] == "clone"
    summary = pack_summary(cfg, packs)
    assert next(row for row in summary if row["id"] == "kana")["voice"]["privateVoice"] is True

    res = export_pack(cfg, packs, "kana")
    assert res["privateVoiceStripped"] is True
    assert res["privateVoiceFields"] == ["voice.ref_audio", "voice.ref_text"]
    assert any("Prywatny głos" in w for w in res["warnings"])
    zip_bytes = (cfg.data_dir / res["file"]).read_bytes()
    entries = _zip_entries(zip_bytes)
    exported_yaml = yaml.safe_load(entries["pack.yaml"])
    assert exported_yaml["voice"]["ref_audio"] is None and exported_yaml["voice"]["ref_text"] is None
    assert not any(name.endswith((".wav", ".mp3", ".flac")) for name in entries)
    manifest = json.loads(entries["manifest.json"])
    assert manifest["privateVoice"] == {"stripped": True, "fields": ["voice.ref_audio", "voice.ref_text"]}
    preview = inspect_pack_zip(cfg, zip_bytes, filename="kana-export.zip", existing_ids=set())
    assert preview["ok"] is True and preview["privateVoiceStripped"] is True and preview["voice"]["privateVoice"] is False
    assert any("usunął prywatne refy" in w for w in preview["warnings"])

    # Ręcznie spreparowana paczka z ref_audio w pack.yaml -> import zablokowany
    bad_yaml = dict(exported_yaml)
    bad_yaml["voice"] = {**exported_yaml["voice"], "ref_audio": "data/voices/private.wav", "ref_text": "secret"}
    bad_files = dict(entries)
    bad_files.pop("manifest.json")
    bad_files["pack.yaml"] = yaml.safe_dump(bad_yaml, allow_unicode=True, sort_keys=False).encode("utf-8")
    with pytest.raises(PackTransferError) as exc:
        inspect_pack_zip(cfg, _zip_files(bad_files))
    assert exc.value.code == "private_voice" and "prywatny głos" in str(exc.value).lower()

    # Plik audio w ZIP (nawet z manifestem) -> zablokowany
    audio_files = dict(entries)
    audio_files.pop("manifest.json")
    audio_files["ref.wav"] = b"RIFF....WAVEfmt "
    with pytest.raises(PackTransferError) as exc2:
        inspect_pack_zip(cfg, _zip_files(audio_files))
    assert exc2.value.code == "private_voice" and "audio" in str(exc2.value).lower()


def test_roundtrip_install_into_fresh_packs_dir_and_overwrite(tmp_path: Path, packs_dir: Path) -> None:
    src_cfg = _cfg(tmp_path, packs_dir, "src-data")
    src_packs, _ = load_packs(packs_dir)
    export = export_pack(src_cfg, src_packs, "kana")
    data = (src_cfg.data_dir / export["file"]).read_bytes()

    dest_packs = tmp_path / "dest-packs"
    dest_packs.mkdir()
    dest_cfg = _cfg(tmp_path, dest_packs, "dest-data")
    result = install_pack_zip(dest_cfg, data, filename="kana.zip", overwrite=False, existing_ids=set())
    assert result["ok"] is True and result["kind"] == "pack_import" and result["id"] == "kana"
    assert result["overwritten"] is False and result["privateVoiceStripped"] is False
    assert sorted(p.name for p in (dest_packs / "kana").iterdir()) == ["events.yaml", "examples.jsonl", "pack.yaml", "persona.md"]
    loaded, problems = load_packs(dest_packs)
    assert not problems and loaded["kana"].name == "Arima Kana"
    assert not list(dest_packs.glob(".import-*")) and not list(dest_packs.glob(".backup-*"))

    # bez overwrite -> odmowa z needs_overwrite
    with pytest.raises(PackTransferError) as exc:
        install_pack_zip(dest_cfg, data, overwrite=False, existing_ids={"kana"})
    assert exc.value.code == "pack_exists" and exc.value.needs_overwrite is True

    # overwrite z podmienioną personą w ZIP
    entries = _zip_entries(data)
    entries.pop("manifest.json")
    entries["persona.md"] = b"# Nowa persona\nZaktualizowana charakterystyka postaci.\n"
    changed = _zip_files(entries)
    with pytest.raises(PackTransferError):
        install_pack_zip(dest_cfg, changed, overwrite=False, existing_ids={"kana"})
    result2 = install_pack_zip(dest_cfg, changed, overwrite=True, existing_ids={"kana"})
    assert result2["overwritten"] is True
    loaded2, _ = load_packs(dest_packs)
    assert "Nowa persona" in loaded2["kana"].persona_text
    assert not list(dest_packs.glob(".import-*")) and not list(dest_packs.glob(".backup-*"))


def test_install_rejects_tampered_and_malicious_zips(tmp_path: Path, packs_dir: Path) -> None:
    cfg = _cfg(tmp_path, packs_dir)
    packs, _ = load_packs(packs_dir)
    export = export_pack(cfg, packs, "kana")
    good = (cfg.data_dir / export["file"]).read_bytes()
    entries = _zip_entries(good)
    entries.pop("manifest.json")

    # nie-ZIP / pusty / za duży
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, b"")
    assert e.value.code == "pack_empty"
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, b"to nie jest zip")
    assert e.value.code == "pack_not_zip"
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, b"PK" + b"\x00" * (MAX_ZIP_BYTES + 10))
    assert e.value.code == "pack_too_large"

    # brak manifestu / zły kind / zła wersja
    with pytest.raises(PackTransferError):
        inspect_pack_zip(cfg, _zip_files(entries, include_manifest=False))
    with pytest.raises(PackTransferError):
        inspect_pack_zip(cfg, _zip_files(entries, kind="other"))
    with pytest.raises(PackTransferError):
        inspect_pack_zip(cfg, _zip_files(entries, schema=2))

    # brak pliku z manifestu
    missing = dict(entries)
    missing.pop("persona.md")
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, _zip_files(missing))
    assert e.value.code == "pack_invalid"

    # plik spoza manifestu
    extra = dict(entries)
    extra["extra.txt"] = b"hello"
    # manifest generated from files without extra.txt -> extra spoza manifestu
    manifest_buf = io.BytesIO()
    with zipfile.ZipFile(manifest_buf, "w") as zf:
        zf.writestr("manifest.json", json.dumps({
            "kind": MANIFEST_KIND, "schema": 1, "files": [
                {"name": n, "sizeBytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in entries.items()
            ],
        }))
        for name, data in extra.items():
            zf.writestr(name, data)
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, manifest_buf.getvalue())
    assert "spoza manifestu" in str(e.value)

    # zmieniona treść pliku (zła suma kontrolna)
    tampered = dict(entries)
    tampered["persona.md"] = b"X" + entries["persona.md"][1:]  # ta sama długość, inna treść
    # manifest z oryginalnymi hashami, plik podmieniony
    manifest_buf = io.BytesIO()
    with zipfile.ZipFile(manifest_buf, "w") as zf:
        orig_entries = _zip_entries(good)
        zf.writestr("manifest.json", orig_entries["manifest.json"])
        for name, data in tampered.items():
            zf.writestr(name, data)
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, manifest_buf.getvalue())
    assert "Suma kontrolna" in str(e.value)

    # katalog / traversal w ZIP
    for evil_name in ("sub/", "../evil.txt"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("manifest.json", entries.get("manifest.json", b"{}"))
            zf.writestr(evil_name, b"x")
        with pytest.raises(PackTransferError) as e:
            inspect_pack_zip(cfg, buf.getvalue())
        assert e.value.code == "pack_invalid"

    # niepoprawny pack.yaml -> błędy walidacji load_pack
    bad_yaml = yaml.safe_load(entries["pack.yaml"])
    bad_yaml["relationship"] = {"mode": "invalid_mode", "canon": "original", "boundaries": []}
    bad = dict(entries)
    bad["pack.yaml"] = yaml.safe_dump(bad_yaml, allow_unicode=True, sort_keys=False).encode("utf-8")
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, _zip_files(bad))
    assert e.value.code == "pack_invalid" and e.value.problems
    # brak wymaganego pola w pack.yaml (persona.file) też daje pack_invalid
    with pytest.raises(PackTransferError) as e2:
        inspect_pack_zip(cfg, _zip_files({**entries, "pack.yaml": b"schema: 1\nid: kana\nname: Broken\n"}))
    assert e2.value.code == "pack_invalid"

    # persona.file ze ścieżką (nie płaska nazwa) -> odrzucone
    nested = yaml.safe_load(entries["pack.yaml"])
    nested["persona"]["file"] = "sub/persona.md"
    nested_entries = dict(entries)
    nested_entries["pack.yaml"] = yaml.safe_dump(nested, allow_unicode=True, sort_keys=False).encode("utf-8")
    with pytest.raises(PackTransferError) as e:
        inspect_pack_zip(cfg, _zip_files(nested_entries))
    assert e.value.code == "pack_invalid"


def test_ws_pack_list_export_inspect_import_flow(tmp_path: Path, packs_dir: Path) -> None:
    local_packs = tmp_path / "packs-live"
    shutil.copytree(packs_dir, local_packs)
    cfg = _cfg(tmp_path, local_packs)
    app = create_app(cfg)
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws") as ws:
            hello(ws)
            send(ws, "packs.list")
            listed = ws.receive_json()
            while listed.get("type") != "packs.list.result":
                listed = ws.receive_json()
            payload = listed["payload"]
            assert payload["ok"] is True and payload["exportsDir"] == "exports/packs"
            ids = {row["id"] for row in payload["packs"]}
            assert ids == {"kana", "mika"}
            kana_row = next(row for row in payload["packs"] if row["id"] == "kana")
            assert kana_row["examplesCount"] == 3 and kana_row["voice"]["privateVoice"] is False
            assert kana_row["personaChars"] > 0 and kana_row["bubbleLanguage"] == "en"
            mika_row = next(row for row in payload["packs"] if row["id"] == "mika")
            assert mika_row["relationship"]["mode"] == "romance" and mika_row["avatar"]["type"] == "vrm"

            send(ws, "pack.export", {"companionId": "kana"})
            exported = ws.receive_json()
            while exported.get("type") != "pack.export.result":
                exported = ws.receive_json()
            exp = exported["payload"]
            assert exp["ok"] is True and exp["file"].startswith("exports/packs/kana-")
            zip_path = cfg.data_dir / exp["file"]
            b64 = base64.b64encode(zip_path.read_bytes()).decode("ascii")

            send(ws, "pack.export", {"companionId": "nope"})
            bad_export = ws.receive_json()
            while bad_export.get("type") != "pack.export.result":
                bad_export = ws.receive_json()
            assert bad_export["payload"]["ok"] is False and bad_export["payload"]["code"] == "pack_not_found"

            # podgląd istniejącej paczki
            send(ws, "pack.inspect", {"fileName": "kana.zip", "dataBase64": b64})
            inspected = ws.receive_json()
            while inspected.get("type") != "pack.inspect.result":
                inspected = ws.receive_json()
            prev = inspected["payload"]
            assert prev["ok"] is True and prev["id"] == "kana" and prev["existing"] is True
            assert prev["needsOverwrite"] is True and prev["source"] == "kana.zip"

            # import bez overwrite -> odmowa
            send(ws, "pack.import", {"fileName": "kana.zip", "dataBase64": b64, "overwrite": False})
            refused = ws.receive_json()
            while refused.get("type") != "pack.import.result":
                refused = ws.receive_json()
            assert refused["payload"]["ok"] is False
            assert refused["payload"]["code"] == "pack_exists" and refused["payload"]["needsOverwrite"] is True

            # import z overwrite -> snapshot + wynik
            send(ws, "pack.import", {"fileName": "kana.zip", "dataBase64": b64, "overwrite": True})
            got_snapshot = False
            imported = None
            for _ in range(10):
                ev = ws.receive_json()
                if ev.get("type") == "snapshot":
                    got_snapshot = True
                elif ev.get("type") == "pack.import.result":
                    imported = ev["payload"]
                    break
            assert got_snapshot and imported is not None
            assert imported["ok"] is True and imported["id"] == "kana" and imported["overwritten"] is True

            # nowa paczka z innego katalogu -> import bez overwrite
            src_root = tmp_path / "src-extra"
            write_pack(src_root, "nova", name="Nova Original", adult=True, canon="original", mode="romance", bubble_language="pl")
            src_cfg = _cfg(tmp_path, src_root, "src-extra-data")
            src_packs, _ = load_packs(src_root)
            nova_export = export_pack(src_cfg, src_packs, "nova")
            nova_b64 = base64.b64encode((src_cfg.data_dir / nova_export["file"]).read_bytes()).decode("ascii")
            send(ws, "pack.inspect", {"fileName": "nova.zip", "dataBase64": nova_b64})
            nova_prev = ws.receive_json()
            while nova_prev.get("type") != "pack.inspect.result":
                nova_prev = ws.receive_json()
            assert nova_prev["payload"]["ok"] is True and nova_prev["payload"]["existing"] is False
            assert any("romance" in w for w in nova_prev["payload"]["warnings"])
            send(ws, "pack.import", {"fileName": "nova.zip", "dataBase64": nova_b64, "overwrite": False})
            nova_res = None
            snapshot_ids: set[str] = set()
            for _ in range(10):
                ev = ws.receive_json()
                if ev.get("type") == "snapshot":
                    snapshot_ids = {c["id"] for c in ev["payload"]["companions"]}
                elif ev.get("type") == "pack.import.result":
                    nova_res = ev["payload"]
                    break
            assert nova_res is not None and nova_res["ok"] is True and nova_res["overwritten"] is False
            assert "nova" in snapshot_ids
            assert (local_packs / "nova" / "pack.yaml").is_file()

            # uszkodzone base64
            send(ws, "pack.inspect", {"fileName": "x.zip", "dataBase64": "%%%not-base64%%%"})
            bad_b64 = ws.receive_json()
            while bad_b64.get("type") != "pack.inspect.result":
                bad_b64 = ws.receive_json()
            assert bad_b64["payload"]["ok"] is False

            send(ws, "packs.list")
            after = ws.receive_json()
            while after.get("type") != "packs.list.result":
                after = ws.receive_json()
            assert {row["id"] for row in after["payload"]["packs"]} == {"kana", "mika", "nova"}
