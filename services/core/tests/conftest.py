"""Wspólne fixture'y testów: tymczasowe paczki companionów, konfiguracja, klient WS."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from charmy_core.config import Config

EMOTIONS_OK = ["neutral", "happy", "teasing", "soft", "annoyed", "angry", "sad", "surprised", "shy", "thinking", "pout"]


def _reaction(key: str, cooldown: float, prefix: str) -> dict[str, Any]:
    variants = []
    for idx, (emotion, motion) in enumerate(
        [("angry", "shake"), ("surprised", "shake"), ("pout", "turn_away"), ("annoyed", "shout")]
    ):
        variants.append(
            {
                "ja": f"{prefix}の反応{idx + 1}",
                "gloss": f"{prefix} reaction {idx + 1}",
                "emotion": emotion,
                "intensity": 0.6 + idx * 0.05,
                "motion": motion if idx < 3 else None,
            }
        )
    return {"cooldown_s": cooldown, "variants": variants}


def write_pack(
    packs_root: Path,
    pack_id: str,
    *,
    name: str | None = None,
    adult: bool = False,
    canon: str = "original",
    mode: str = "friend",
    avatar_type: str = "live2d",
    avatar_model: str | None = None,
    provider: str = "mock",
    model: str = "mock-1",
    bubble_language: str = "en",
    greeting: dict[str, Any] | None | bool = True,
    triggers: list[str] | None = None,
    apps: list[str] | None = None,
    autonomy_level: str = "gentle",
) -> Path:
    """Tworzy poprawną paczkę testową w ``packs_root/<pack_id>``."""
    pdir = packs_root / pack_id
    pdir.mkdir(parents=True, exist_ok=True)
    pack = {
        "schema": 1,
        "id": pack_id,
        "name": name or pack_id.title(),
        "tagline": f"Tagline dla {pack_id}.",
        "adult": adult,
        "relationship": {"mode": mode, "canon": canon, "boundaries": ["no-sexual-content"]},
        "persona": {"file": "persona.md", "examples": "examples.jsonl"},
        "avatar": {"type": avatar_type, "model": avatar_model or ("haru" if avatar_type == "live2d" else "vrm-sample"), "scale": 1.0},
        "voice": {
            "profile": pack_id,
            "engine": "qwen3-tts",
            "placeholder_voice": "ono_anna",
            "ref_audio": None,
            "ref_text": None,
        },
        "llm": {"provider": provider, "model": model},
        "bubble": {"language": bubble_language},
        "autonomy": {
            "level": autonomy_level,
            "triggers": triggers if triggers is not None else ["startup", "return", "idle", "late_night", "active_app"],
            "apps": apps if apps is not None else [],
        },
    }
    if greeting is True:
        pack["greeting"] = {
            "ja": "……何よ、やっと来たの？",
            "gloss": "...What? Finally decided to show up?",
            "emotion": "teasing",
            "intensity": 0.5,
            "motion": "greet",
        }
    elif isinstance(greeting, dict):
        pack["greeting"] = greeting
    import yaml

    (pdir / "pack.yaml").write_text(yaml.safe_dump(pack, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (pdir / "persona.md").write_text(
        f"# {pack_id}\nJesteś {pack_id}. Mówisz krótko i żywo. Lubisz teatr i aktorstwo.\n", encoding="utf-8"
    )
    examples = [
        {"user": "Cześć!", "lines": [{"ja": "やあ。", "gloss": "Hey.", "emotion": "neutral", "intensity": 0.4, "motion": "nod"}]},
        {"user": "How are you?", "lines": [{"ja": "まあまあね。", "gloss": "So-so.", "emotion": "teasing", "intensity": 0.5, "motion": None}]},
        {"user": "ありがとう", "lines": [{"ja": "べ、別に礼なんていいわよ。", "gloss": "I-it's not like I need thanks.", "emotion": "shy", "intensity": 0.6, "motion": "turn_away"}]},
    ]
    (pdir / "examples.jsonl").write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in examples) + "\n", encoding="utf-8")
    import yaml as _yaml

    events = {
        "reactions": {
            "poke_head": _reaction("poke_head", 20, "頭"),
            "poke_cheek": _reaction("poke_cheek", 15, "頬"),
            "poke_body": _reaction("poke_body", 15, "体"),
            "pat": _reaction("pat", 25, "撫で"),
            "drag_start": _reaction("drag_start", 30, "引っ張り"),
            "drag_end": _reaction("drag_end", 20, "置き"),
        }
    }
    (pdir / "events.yaml").write_text(_yaml.safe_dump(events, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return pdir


@pytest.fixture
def packs_dir(tmp_path: Path) -> Path:
    root = tmp_path / "packs"
    write_pack(root, "kana", name="Arima Kana", adult=False, canon="arima-kana", mode="friend", avatar_type="live2d")
    write_pack(
        root,
        "mika",
        name="Mika Original",
        adult=True,
        canon="original",
        mode="romance",
        avatar_type="vrm",
        bubble_language="pl",
        greeting=None,
    )
    return root


@pytest.fixture
def make_config(tmp_path: Path, packs_dir: Path):
    def _make(**overrides: Any) -> Config:
        data = tmp_path / "data"
        values: dict[str, Any] = {
            "repo_root": tmp_path,
            "data_dir": data,
            "packs_dir": packs_dir,
            "tts_disable": True,
            "autonomy_disable": True,
            "token": "test-token",
            "tts_start_timeout_s": 10.0,
            "tts_timeout_s": 15.0,
            "autonomy_startup_delay_s": 0.0,
            "autonomy_tick_s": 0.03,
            "extraction_timeout_s": 3.0,
        }
        values.update(overrides)
        return Config(**values)

    return _make


# ------------------------------------------------------------------ WS helpers
def hello(ws: Any, token: str = "test-token") -> dict[str, Any]:
    """Wysyła ``hello`` i zwraca ``init``."""
    ws.send_json({"type": "hello", "payload": {"token": token}})
    return ws.receive_json()


def send(ws: Any, msg_type: str, payload: dict[str, Any] | None = None) -> None:
    ws.send_json({"type": msg_type, "payload": payload or {}})


def recv_until_idle(ws: Any, limit: int = 200) -> list[dict[str, Any]]:
    """Czyta komunikaty aż do ``state: idle`` (włącznie)."""
    events: list[dict[str, Any]] = []
    for _ in range(limit):
        msg = ws.receive_json()
        events.append(msg)
        if msg.get("type") == "state" and msg.get("payload", {}).get("state") == "idle":
            return events
    raise AssertionError("Nie doczekano się state: idle")


def recv_until_type(ws: Any, msg_type: str, limit: int = 50) -> list[dict[str, Any]]:
    """Czyta komunikaty aż do pierwszego o podanym typie (włącznie)."""
    events: list[dict[str, Any]] = []
    for _ in range(limit):
        msg = ws.receive_json()
        events.append(msg)
        if msg.get("type") == msg_type:
            return events
    raise AssertionError(f"Nie doczekano się komunikatu {msg_type}")


def recv_memory_snapshot(ws: Any, companion_id: str | None = None, limit: int = 40) -> dict[str, Any]:
    """Czyta komunikaty aż do ``memory.snapshot`` (opcjonalnie dla danego companiona)."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg.get("type") == "memory.snapshot":
            if companion_id is None or msg.get("payload", {}).get("companionId") == companion_id:
                return msg
    raise AssertionError("Nie doczekano się memory.snapshot")


def turn_events(events: list[dict[str, Any]], turn_id: str) -> list[dict[str, Any]]:
    """Filtruje zdarzenia należące do tury + stany."""
    result = []
    for event in events:
        if event.get("type") == "state":
            result.append(event)
        elif event.get("payload", {}).get("turnId") == turn_id:
            result.append(event)
    return result


class FailingProvider:
    """Provider, który zawsze rzuca zadany błąd (do testów fallbacku)."""

    def __init__(self, name: str, error: Exception):
        self.name = name
        self.error = error
        self.calls = 0

    async def stream(self, messages, model, options):
        self.calls += 1
        raise self.error
        yield ""  # pragma: no cover

    async def complete(self, messages, model, options):
        self.calls += 1
        raise self.error

    async def test(self, model, options, api_key=None):
        self.calls += 1
        from charmy_core.llm import TestResult

        return TestResult(False, str(self.error))

    async def check(self, model):
        return False, str(self.error)

    async def aclose(self):
        return None
