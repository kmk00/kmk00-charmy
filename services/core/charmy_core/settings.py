"""Ustawienia globalne/per companion, sekrety i scalanie z paczkami.

Priorytet (CONTRACT §4 / PROJECT §6.3): wartości domyślne w kodzie → pack.yaml
→ ``data/settings.json`` → ``data/companions/<id>/settings.json``.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass
from typing import Any, TYPE_CHECKING

from .config import (
    ASR_LANGUAGES,
    AUTONOMY_TRIGGERS,
    BUBBLE_LANGUAGES,
    DEFAULT_GLOBAL_SETTINGS,
    LLM_PROVIDERS,
    Config,
)
from .util import atomic_write_json, mask_secret, read_json

if TYPE_CHECKING:  # pragma: no cover
    from .packs import Pack

logger = logging.getLogger("charmy.settings")


class SettingsError(ValueError):
    """Błąd walidacji patcha ustawień (czytelny dla użytkownika)."""


@dataclass
class EffectiveSettings:
    """Wynik scalenia ustawień dla konkretnego companiona."""

    bubble_language: str
    llm_provider: str
    llm_model: str
    llm_temperature: float
    llm_max_lines: int
    llm_fallback_enabled: bool
    llm_fallback_model: str
    llm_timeout_s: float
    voice: dict[str, Any]
    autonomy: dict[str, Any]


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_dict(value: Any, field: str) -> dict:
    if not isinstance(value, dict):
        raise SettingsError(f"Pole '{field}' musi być obiektem.")
    return value


def _check_enum(value: Any, allowed: tuple[str, ...], field: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise SettingsError(f"Pole '{field}' musi być jednym z: {', '.join(allowed)}.")
    return value


def _check_bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise SettingsError(f"Pole '{field}' musi być wartością true/false.")
    return value


def _check_str(value: Any, field: str, *, allow_none: bool = False, allow_empty: bool = False) -> str | None:
    if value is None and allow_none:
        return None
    if not isinstance(value, str):
        raise SettingsError(f"Pole '{field}' musi być tekstem.")
    if not allow_empty and not value.strip():
        raise SettingsError(f"Pole '{field}' nie może być puste.")
    return value


def _check_number(value: Any, field: str, lo: float, hi: float, *, integer: bool = False) -> float | int:
    if integer:
        if not isinstance(value, int) or isinstance(value, bool):
            raise SettingsError(f"Pole '{field}' musi być liczbą całkowitą.")
    elif not _is_number(value):
        raise SettingsError(f"Pole '{field}' musi być liczbą.")
    if not (lo <= value <= hi):
        raise SettingsError(f"Pole '{field}' musi mieścić się w zakresie {lo}..{hi}.")
    return value


def _check_url(value: Any, field: str) -> str:
    value = _check_str(value, field)
    assert isinstance(value, str)
    if not (value.startswith("http://") or value.startswith("https://")):
        raise SettingsError(f"Pole '{field}' musi być adresem http(s).")
    return value.rstrip("/")


def _validate_global_patch(patch: Any) -> dict[str, Any]:
    """Waliduje i normalizuje patch ustawień globalnych (whitelist pól)."""
    patch = _check_dict(patch, "patch")
    out: dict[str, Any] = {}
    for key, value in patch.items():
        if key == "bubbleLanguage":
            out[key] = _check_enum(value, BUBBLE_LANGUAGES, key)
        elif key == "pttHotkey":
            if not isinstance(value, str) or not value.strip() or len(value) > 64:
                raise SettingsError("Pole 'pttHotkey' musi być niepustym skrótem (do 64 znaków).")
            out[key] = value.strip()
        elif key == "asrLanguage":
            out[key] = _check_enum(value, ASR_LANGUAGES, key)
        elif key == "llm":
            sub = _check_dict(value, key)
            res: dict[str, Any] = {}
            for k, v in sub.items():
                if k == "fallbackEnabled":
                    res[k] = _check_bool(v, f"llm.{k}")
                elif k == "fallbackModel":
                    res[k] = _check_str(v, f"llm.{k}")
                elif k == "timeoutS":
                    res[k] = float(_check_number(v, f"llm.{k}", 5, 600))
                elif k == "temperature":
                    res[k] = float(_check_number(v, f"llm.{k}", 0, 2))
                elif k == "maxLines":
                    res[k] = int(_check_number(v, f"llm.{k}", 1, 3, integer=True))
                else:
                    raise SettingsError(f"Nieznane pole 'llm.{k}'.")
            out[key] = res
        elif key == "opencode":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                if k == "baseUrl":
                    res[k] = _check_url(v, f"opencode.{k}")
                else:
                    # Pola pochodne (hasKey, apiKeyMasked) są tylko do odczytu w snapshotcie.
                    raise SettingsError(f"Nieznane pole 'opencode.{k}'.")
            out[key] = res
        elif key == "autonomy":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                field = f"autonomy.{k}"
                if k == "master":
                    res[k] = _check_bool(v, field)
                elif k == "dndMinutes":
                    res[k] = _check_number(v, field, 0, 1440)
                elif k in {"hourlyBudget", "dailyBudget"}:
                    res[k] = int(_check_number(v, field, 0, 1000, integer=True))
                elif k == "idleProbability":
                    res[k] = float(_check_number(v, field, 0, 1))
                elif k in {"idleThresholdS", "returnThresholdS", "minGapS"}:
                    res[k] = float(_check_number(v, field, 0, 86400))
                elif k == "focusMode":
                    res[k] = _check_enum(v, ("off", "work", "study", "relax"), field)
                else:
                    raise SettingsError(f"Nieznane pole '{field}'.")
            out[key] = res
        elif key == "privacy":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                if k == "screenCapture":
                    res[k] = _check_bool(v, f"privacy.{k}")
                else:
                    raise SettingsError(f"Nieznane pole 'privacy.{k}'.")
            out[key] = res
        elif key == "schemaVersion":
            continue
        else:
            raise SettingsError(f"Nieznane pole ustawień globalnych: '{key}'.")
    return out


def _validate_companion_patch(patch: Any) -> dict[str, Any]:
    """Waliduje i normalizuje patch ustawień per companion (whitelist pól)."""
    patch = _check_dict(patch, "patch")
    out: dict[str, Any] = {}
    for key, value in patch.items():
        if key == "bubble":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                if k == "language":
                    res[k] = _check_enum(v, BUBBLE_LANGUAGES, "bubble.language")
                else:
                    raise SettingsError(f"Nieznane pole 'bubble.{k}'.")
            out[key] = res
        elif key == "llm":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                field = f"llm.{k}"
                if k == "provider":
                    res[k] = _check_enum(v, LLM_PROVIDERS, field)
                elif k == "model":
                    res[k] = _check_str(v, field)
                elif k == "temperature":
                    res[k] = float(_check_number(v, field, 0, 2))
                elif k == "maxLines":
                    res[k] = int(_check_number(v, field, 1, 3, integer=True))
                elif k == "fallbackEnabled":
                    res[k] = _check_bool(v, field)
                elif k == "fallbackModel":
                    res[k] = _check_str(v, field)
                elif k == "timeoutS":
                    res[k] = float(_check_number(v, field, 5, 600))
                else:
                    raise SettingsError(f"Nieznane pole '{field}'.")
            out[key] = res
        elif key == "voice":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                field = f"voice.{k}"
                if k == "profile":
                    res[k] = _check_str(v, field)
                elif k == "engine":
                    res[k] = _check_str(v, field)
                elif k == "mode":
                    res[k] = _check_enum(v, ("placeholder", "clone"), field)
                elif k == "placeholderVoice":
                    res[k] = _check_str(v, field)
                elif k == "refAudio":
                    res[k] = _check_str(v, field, allow_none=True)
                elif k == "refText":
                    res[k] = _check_str(v, field, allow_none=True)
                else:
                    raise SettingsError(f"Nieznane pole '{field}'.")
            out[key] = res
        elif key == "autonomy":
            sub = _check_dict(value, key)
            res = {}
            for k, v in sub.items():
                field = f"autonomy.{k}"
                if k == "level":
                    res[k] = _check_enum(v, ("off", "gentle", "active"), field)
                elif k == "triggers":
                    if not isinstance(v, list) or any(not isinstance(t, str) for t in v):
                        raise SettingsError(f"Pole '{field}' musi być listą nazw triggerów.")
                    bad = [t for t in v if t not in AUTONOMY_TRIGGERS]
                    if bad:
                        raise SettingsError(f"Nieznany trigger autonomii: {', '.join(bad)}.")
                    res[k] = list(dict.fromkeys(v))
                elif k == "apps":
                    if not isinstance(v, list) or any(not isinstance(t, str) or not t.strip() for t in v):
                        raise SettingsError(f"Pole '{field}' musi być listą nazw aplikacji.")
                    res[k] = [t.strip() for t in v]
                else:
                    raise SettingsError(f"Nieznane pole '{field}'.")
            out[key] = res
        else:
            raise SettingsError(f"Nieznane pole ustawień companiona: '{key}'.")
    return out


def deep_merge(base: dict, patch: dict) -> dict:
    """Rekurencyjnie scala ``patch`` w ``base`` (zwraca nowy obiekt; listy są zastępowane)."""
    result = copy.deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


class SettingsManager:
    """Wczytuje, skaluje i zapisuje ustawienia oraz sekrety (0600)."""

    def __init__(self, config: Config):
        self.config = config
        self.logger = logger
        self._file_data: dict[str, Any] = {}
        self._companion_raw: dict[str, dict[str, Any]] = {}
        self._secrets: dict[str, Any] = {}
        self._load()

    # ------------------------------------------------------------------ load
    def _load(self) -> None:
        raw = read_json(self.config.settings_path, default={})
        if not isinstance(raw, dict):
            self.logger.warning("settings.json nie jest obiektem – używam wartości domyślnych")
            raw = {}
        self._file_data = raw
        secrets = read_json(self.config.secrets_path, default={})
        if not isinstance(secrets, dict):
            secrets = {}
        self._secrets = secrets
        # surowe nadpisania per companion wczytywane leniwie (pliki są małe – czytamy od razu)
        self._companion_raw = self._load_all_companion_files()

    def _load_all_companion_files(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        base = self.config.companions_data_dir
        if base.is_dir():
            for sub in base.iterdir():
                if not sub.is_dir():
                    continue
                data = read_json(sub / "settings.json", default={})
                if isinstance(data, dict):
                    result[sub.name] = data
        return result

    def reload(self) -> None:
        """Ponowny odczyt plików z dysku (np. po zewnętrznej edycji)."""
        self._load()

    # ----------------------------------------------------------- values view
    @property
    def global_values(self) -> dict[str, Any]:
        """Scalone ustawienia globalne (domyślne <- data/settings.json)."""
        file_part = {k: v for k, v in self._file_data.items() if k not in {"activeCompanionId", "schemaVersion"}}
        merged = deep_merge(DEFAULT_GLOBAL_SETTINGS, file_part)
        merged["schemaVersion"] = DEFAULT_GLOBAL_SETTINGS["schemaVersion"]
        return merged

    def companion_overrides(self, companion_id: str) -> dict[str, Any]:
        """Surowy patch per companion (data/companions/<id>/settings.json)."""
        return copy.deepcopy(self._companion_raw.get(companion_id, {}))

    def get_active_companion_id(self) -> str | None:
        value = self._file_data.get("activeCompanionId")
        return value if isinstance(value, str) and value else None

    def set_active_companion_id(self, companion_id: str | None) -> None:
        if companion_id is None:
            self._file_data.pop("activeCompanionId", None)
        else:
            self._file_data["activeCompanionId"] = companion_id
        self._persist_global()

    # -------------------------------------------------------------- effective
    def effective(self, pack: "Pack") -> EffectiveSettings:
        """Scala ustawienia dla companiona: defaults -> pack -> global -> companion."""
        glob = self.global_values
        over = self._companion_raw.get(pack.id, {})
        over_llm = over.get("llm", {}) if isinstance(over.get("llm"), dict) else {}
        over_bubble = over.get("bubble", {}) if isinstance(over.get("bubble"), dict) else {}
        over_voice = over.get("voice", {}) if isinstance(over.get("voice"), dict) else {}
        over_auto = over.get("autonomy", {}) if isinstance(over.get("autonomy"), dict) else {}

        bubble_language = over_bubble.get("language") or glob.get("bubbleLanguage") or pack.bubble.get("language", "en")
        if bubble_language not in BUBBLE_LANGUAGES:
            bubble_language = "en"
        provider = over_llm.get("provider") or pack.llm.get("provider", "opencode-go")
        model = over_llm.get("model") or pack.llm.get("model") or "deepseek-v4.1-flash"
        g_llm = glob.get("llm", {})
        temperature = float(over_llm.get("temperature", g_llm.get("temperature", 0.9)))
        max_lines = int(over_llm.get("maxLines", g_llm.get("maxLines", 3)))
        max_lines = max(1, min(3, max_lines))
        fallback_enabled = bool(over_llm.get("fallbackEnabled", g_llm.get("fallbackEnabled", True)))
        fallback_model = str(over_llm.get("fallbackModel", g_llm.get("fallbackModel", "mistral:latest")))
        timeout_s = float(over_llm.get("timeoutS", g_llm.get("timeoutS", 60.0)))

        voice = dict(pack.voice)
        voice.update(over_voice)
        autonomy = dict(pack.autonomy)
        autonomy.update(over_auto)
        return EffectiveSettings(
            bubble_language=bubble_language,
            llm_provider=provider,
            llm_model=model,
            llm_temperature=temperature,
            llm_max_lines=max_lines,
            llm_fallback_enabled=fallback_enabled,
            llm_fallback_model=fallback_model,
            llm_timeout_s=timeout_s,
            voice=voice,
            autonomy=autonomy,
        )

    # ----------------------------------------------------------------- update
    def update_global(self, patch: Any) -> dict[str, Any]:
        """Waliduje, scala i zapisuje patch ustawień globalnych; zwraca snapshot."""
        clean = _validate_global_patch(patch)
        merged = deep_merge(self.global_values, clean)
        merged["schemaVersion"] = DEFAULT_GLOBAL_SETTINGS["schemaVersion"]
        if "activeCompanionId" in self._file_data:
            merged["activeCompanionId"] = self._file_data["activeCompanionId"]
        self._file_data = merged
        self._persist_global()
        return self.snapshot_global()

    def update_companion(self, companion_id: str, patch: Any) -> dict[str, Any]:
        """Waliduje, scala i zapisuje patch ustawień per companion."""
        clean = _validate_companion_patch(patch)
        current = self._companion_raw.get(companion_id, {})
        merged = deep_merge(current, clean)
        path = self.config.companion_settings_path(companion_id)
        atomic_write_json(path, merged, mode=0o644)
        self._companion_raw[companion_id] = merged
        return copy.deepcopy(merged)

    def _persist_global(self) -> None:
        full = deep_merge(self.global_values, {})
        full["schemaVersion"] = DEFAULT_GLOBAL_SETTINGS["schemaVersion"]
        if "activeCompanionId" in self._file_data:
            full["activeCompanionId"] = self._file_data["activeCompanionId"]
        self._file_data = full
        atomic_write_json(self.config.settings_path, full, mode=0o644)

    # ---------------------------------------------------------- snapshot view
    def snapshot_global(self) -> dict[str, Any]:
        """Kształt ``snapshot.settings`` z CONTRACT §3.3 (bez sekretów)."""
        glob = self.global_values
        key = self.get_opencode_key()
        return {
            "bubbleLanguage": glob["bubbleLanguage"],
            "pttHotkey": glob["pttHotkey"],
            "asrLanguage": glob["asrLanguage"],
            "llm": copy.deepcopy(glob["llm"]),
            "opencode": {
                "hasKey": bool(key),
                "baseUrl": glob["opencode"]["baseUrl"],
                "apiKeyMasked": mask_secret(key),
            },
            "autonomy": copy.deepcopy(glob["autonomy"]),
            "privacy": copy.deepcopy(glob["privacy"]),
        }

    # ---------------------------------------------------------------- secrets
    def get_opencode_key(self) -> str | None:
        key = self._secrets.get("opencodeApiKey")
        return key if isinstance(key, str) and key else None

    def set_opencode_key(self, key: str) -> None:
        if not isinstance(key, str) or not key.strip():
            raise SettingsError("Klucz API nie może być pusty.")
        self._secrets["opencodeApiKey"] = key.strip()
        self._persist_secrets()

    def _persist_secrets(self) -> None:
        atomic_write_json(self.config.secrets_path, self._secrets, mode=0o600)
