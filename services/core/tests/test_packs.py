"""Testy ładowania i walidacji paczek companionów."""

from __future__ import annotations

from pathlib import Path

import yaml

from charmy_core.packs import load_pack, load_packs

from conftest import write_pack


def test_loads_valid_packs(packs_dir: Path) -> None:
    packs, problems = load_packs(packs_dir)
    assert problems == []
    assert set(packs) == {"kana", "mika"}
    kana = packs["kana"]
    assert kana.name == "Arima Kana"
    assert kana.adult is False
    assert kana.relationship["mode"] == "friend"
    assert kana.avatar == {"type": "live2d", "model": "haru", "scale": 1.0}
    assert kana.voice["mode"] == "placeholder"
    assert kana.voice["placeholderVoice"] == "ono_anna"
    assert kana.llm == {"provider": "mock", "model": "mock-1"}
    assert len(kana.examples) == 3
    assert kana.greeting is not None and kana.greeting["emotion"] == "teasing"
    assert kana.reaction("poke_head") is not None
    assert len(kana.reaction("pat")["variants"]) == 4
    mika = packs["mika"]
    assert mika.adult is True and mika.relationship["mode"] == "romance"
    assert mika.avatar["type"] == "vrm"
    assert mika.greeting is None


def test_repo_packs_default_to_opencode_go() -> None:
    """Domyślny mózg postaci to OpenCode Go (deepseek-v4.1-flash), nie Ollama."""
    repo_packs = Path(__file__).resolve().parents[3] / "packs" / "companions"
    packs, problems = load_packs(repo_packs)
    assert problems == []
    assert set(packs) == {"kana", "shiori"}
    for pack in packs.values():
        assert pack.llm == {"provider": "opencode-go", "model": "deepseek-v4.1-flash"}


def test_missing_llm_defaults_to_opencode_go(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "p1")
    _patch_yaml(pdir, lambda d: d.update({"llm": {}}))
    pack, errors = load_pack(pdir)
    assert errors == []
    assert pack is not None
    assert pack.llm == {"provider": "opencode-go", "model": "deepseek-v4.1-flash"}


def test_empty_dir_returns_empty_and_problem(tmp_path: Path) -> None:
    packs, problems = load_packs(tmp_path / "missing")
    assert packs == {}
    assert problems
    empty = tmp_path / "empty"
    empty.mkdir()
    packs, problems = load_packs(empty)
    assert packs == {}


def _patch_yaml(pack_dir: Path, mutate) -> None:
    data = yaml.safe_load((pack_dir / "pack.yaml").read_text(encoding="utf-8"))
    mutate(data)
    (pack_dir / "pack.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_romance_requires_adult_and_original_canon(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "bad1", adult=False, canon="original", mode="romance")
    pack, errors = load_pack(pdir)
    assert pack is None
    assert any("romance" in e for e in errors)

    pdir2 = write_pack(tmp_path / "b", "bad2", adult=True, canon="arima-kana", mode="romance")
    pack2, errors2 = load_pack(pdir2)
    assert pack2 is None
    assert any("romance" in e for e in errors2)

    pdir3 = write_pack(tmp_path / "c", "okrom", adult=True, canon="original", mode="romance")
    pack3, errors3 = load_pack(pdir3)
    assert pack3 is not None
    assert errors3 == []


def test_invalid_avatar_type_and_enum_fields(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "p1")
    _patch_yaml(pdir, lambda d: d["avatar"].update({"type": "spine"}))
    _patch_yaml(pdir, lambda d: d.update({"bubble": {"language": "de"}}))
    _patch_yaml(pdir, lambda d: d.update({"autonomy": {"level": "turbo", "triggers": ["startup", "nope"], "apps": []}}))
    pack, errors = load_pack(pdir)
    assert pack is None
    joined = " ".join(errors)
    assert "avatar.type" in joined
    assert "bubble.language" in joined
    assert "autonomy.level" in joined
    assert "autonomy.triggers" in joined


def test_missing_files_and_id_mismatch(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "p1")
    (pdir / "persona.md").unlink()
    (pdir / "events.yaml").unlink()
    pack, errors = load_pack(pdir)
    assert pack is None
    joined = " ".join(errors)
    assert "persona" in joined
    assert "events.yaml" in joined

    pdir2 = write_pack(tmp_path, "folder-name")
    _patch_yaml(pdir2, lambda d: d.update({"id": "other-id"}))
    pack2, errors2 = load_pack(pdir2)
    assert pack2 is None
    assert any("id" in e for e in errors2)


def test_events_requires_all_keys_and_three_variants(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "p1")
    events = yaml.safe_load((pdir / "events.yaml").read_text(encoding="utf-8"))
    del events["reactions"]["pat"]
    events["reactions"]["poke_head"]["variants"] = events["reactions"]["poke_head"]["variants"][:2]
    (pdir / "events.yaml").write_text(yaml.safe_dump(events, allow_unicode=True), encoding="utf-8")
    pack, errors = load_pack(pdir)
    assert pack is None
    joined = " ".join(errors)
    assert "pat" in joined
    assert "poke_head" in joined


def test_examples_validation(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "p1")
    bad = '{"user":"hej","lines":[{"ja":"やあ","gloss":"Yo","emotion":"furious"}]}\nnot-json\n'
    (pdir / "examples.jsonl").write_text(bad, encoding="utf-8")
    pack, errors = load_pack(pdir)
    assert pack is None
    joined = " ".join(errors)
    assert "examples.jsonl:1" in joined
    assert "examples.jsonl:2" in joined


def test_duplicate_pack_id_rejected(tmp_path: Path) -> None:
    root = tmp_path / "packs"
    write_pack(root, "dup")
    # druga paczka w katalogu o innej nazwie, ale z tym samym id -> błąd zgodności id
    write_pack(root, "dup2")
    _patch_yaml(root / "dup2", lambda d: d.update({"id": "dup"}))
    packs, problems = load_packs(root)
    assert set(packs) == {"dup"}
    assert any("dup2" in p for p in problems)


def test_path_escape_in_persona_rejected(tmp_path: Path) -> None:
    pdir = write_pack(tmp_path, "p1")
    outside = tmp_path / "outside.md"
    outside.write_text("secret", encoding="utf-8")
    _patch_yaml(pdir, lambda d: d["persona"].update({"file": "../outside.md"}))
    pack, errors = load_pack(pdir)
    assert pack is None
    assert any("persona" in e for e in errors)
