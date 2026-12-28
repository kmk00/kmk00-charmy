"""Konfiguracja rdzenia: ścieżki, zmienne środowiskowe i wartości domyślne."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

VERSION = "0.1.0"

#: Dozwolone emocje w protokole linii (CONTRACT §5 / §6).
EMOTIONS: tuple[str, ...] = (
    "neutral",
    "happy",
    "teasing",
    "soft",
    "annoyed",
    "angry",
    "sad",
    "surprised",
    "shy",
    "thinking",
    "pout",
)

#: Znane ruchy awatara (nieznane są ignorowane).
MOTIONS: tuple[str, ...] = ("greet", "nod", "shake", "laugh", "tease", "turn_away", "pout", "think")

BUBBLE_LANGUAGES: tuple[str, ...] = ("en", "pl", "ja")
ASR_LANGUAGES: tuple[str, ...] = ("auto", "pl", "en", "ja")
LLM_PROVIDERS: tuple[str, ...] = ("ollama", "opencode-go", "mock")
AUTONOMY_TRIGGERS: tuple[str, ...] = (
    "startup",
    "return",
    "idle",
    "late_night",
    "active_app",
    "open_loop",
    "music",
)

DEFAULT_OPENCODE_BASE_URL = "https://opencode.ai/inference/go"
DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"

#: Domyślne ustawienia globalne (CONTRACT §3.3). Plik data/settings.json nadpisuje je.
DEFAULT_GLOBAL_SETTINGS: dict = {
    "schemaVersion": 1,
    "bubbleLanguage": "en",
    "pttHotkey": "F9",
    "asrLanguage": "auto",
    "llm": {
        "fallbackEnabled": True,
        "fallbackModel": "mistral:latest",
        "timeoutS": 60.0,
        "temperature": 0.9,
        "maxLines": 3,
    },
    "opencode": {"baseUrl": DEFAULT_OPENCODE_BASE_URL},
    "autonomy": {
        "master": True,
        "dndMinutes": 15,
        "hourlyBudget": 3,
        "dailyBudget": 12,
        "idleProbability": 0.35,
        "idleThresholdS": 900,
        "returnThresholdS": 1800,
        "focusMode": "off",
        "minGapS": 900,
    },
    "privacy": {"screenCapture": False},
}

#: Domyślny stan relacji/nastroju companiona.
DEFAULT_STATE: dict[str, float] = {
    "affinity": 0.5,
    "trust": 0.5,
    "annoyance": 0.1,
    "energy": 0.7,
    "valence": 0.1,
}


@dataclass
class Config:
    """Niezmienna konfiguracja runtime przekazywana do aplikacji."""

    repo_root: Path
    data_dir: Path
    packs_dir: Path
    tts_disable: bool = False
    autonomy_disable: bool = False
    autonomy_tick_s: float = 20.0
    port: int = 0
    host: str = "127.0.0.1"
    token: str = ""
    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    tts_worker_project: str = "services/tts-qwen"
    tts_start_timeout_s: float = 150.0
    tts_timeout_s: float = 180.0
    tts_unload_timeout_s: float = 10.0
    autonomy_startup_delay_s: float = 4.0
    asr_model: str = "small"
    extraction_timeout_s: float = 25.0
    consolidation_disable: bool = False
    consolidation_tick_s: float = 900.0
    consolidation_hour: int = 3
    extra: dict = field(default_factory=dict)

    @property
    def settings_path(self) -> Path:
        return self.data_dir / "settings.json"

    @property
    def secrets_path(self) -> Path:
        return self.data_dir / "secrets.json"

    @property
    def runtime_path(self) -> Path:
        return self.data_dir / "runtime.json"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def companions_data_dir(self) -> Path:
        return self.data_dir / "companions"

    def companion_data_dir(self, companion_id: str) -> Path:
        return self.companions_data_dir / companion_id

    def companion_settings_path(self, companion_id: str) -> Path:
        return self.companion_data_dir(companion_id) / "settings.json"

    def companion_memory_path(self, companion_id: str) -> Path:
        return self.companion_data_dir(companion_id) / "memory.db"


def _env_bool(env: "os._Environ[str] | dict[str, str]", name: str, default: bool = False) -> bool:
    raw = env.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(env: "os._Environ[str] | dict[str, str]", name: str, default: float) -> float:
    raw = env.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(env: "os._Environ[str] | dict[str, str]", name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def load_config(environ: "os._Environ[str] | dict[str, str] | None" = None) -> Config:
    """Buduje :class:`Config` na podstawie zmiennych środowiskowych.

    Rozpoznawane env: ``CHARMY_DATA_DIR``, ``CHARMY_REPO_ROOT``,
    ``CHARMY_PACKS_DIR``, ``CHARMY_TTS_DISABLE``, ``CHARMY_AUTONOMY_DISABLE``,
    ``CHARMY_AUTONOMY_TICK_S``, ``CHARMY_CORE_PORT``, ``CHARMY_OLLAMA_BASE_URL``,
    ``CHARMY_TTS_START_TIMEOUT_S``, ``CHARMY_TTS_TIMEOUT_S``,
    ``CHARMY_AUTONOMY_STARTUP_DELAY_S``, ``CHARMY_ASR_MODEL``, ``CHARMY_CONSOLIDATION_DISABLE``,
    ``CHARMY_CONSOLIDATION_TICK_S``, ``CHARMY_CONSOLIDATION_HOUR``.
    """
    env = os.environ if environ is None else environ
    default_repo = Path(__file__).resolve().parents[3]
    repo_root = Path(env.get("CHARMY_REPO_ROOT") or default_repo).expanduser().resolve()
    data_dir = Path(env.get("CHARMY_DATA_DIR") or (repo_root / "data")).expanduser().resolve()
    packs_dir = Path(
        env.get("CHARMY_PACKS_DIR") or (repo_root / "packs" / "companions")
    ).expanduser().resolve()
    return Config(
        repo_root=repo_root,
        data_dir=data_dir,
        packs_dir=packs_dir,
        tts_disable=_env_bool(env, "CHARMY_TTS_DISABLE", False),
        autonomy_disable=_env_bool(env, "CHARMY_AUTONOMY_DISABLE", False),
        autonomy_tick_s=max(0.01, _env_float(env, "CHARMY_AUTONOMY_TICK_S", 20.0)),
        port=_env_int(env, "CHARMY_CORE_PORT", 0),
        ollama_base_url=(env.get("CHARMY_OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL).rstrip("/"),
        tts_start_timeout_s=max(0.5, _env_float(env, "CHARMY_TTS_START_TIMEOUT_S", 150.0)),
        tts_timeout_s=max(1.0, _env_float(env, "CHARMY_TTS_TIMEOUT_S", 180.0)),
        autonomy_startup_delay_s=max(0.0, _env_float(env, "CHARMY_AUTONOMY_STARTUP_DELAY_S", 4.0)),
        asr_model=env.get("CHARMY_ASR_MODEL") or "small",
        extraction_timeout_s=max(1.0, _env_float(env, "CHARMY_EXTRACTION_TIMEOUT_S", 25.0)),
        consolidation_disable=_env_bool(env, "CHARMY_CONSOLIDATION_DISABLE", False),
        consolidation_tick_s=max(0.01, _env_float(env, "CHARMY_CONSOLIDATION_TICK_S", 900.0)),
        consolidation_hour=max(0, min(23, _env_int(env, "CHARMY_CONSOLIDATION_HOUR", 3))),
    )
