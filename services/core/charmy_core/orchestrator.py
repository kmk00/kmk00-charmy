"""Orkiestrator: stan, tury, wiadomości WS, pamięć, interakcje i zdrowie."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
import logging.handlers
import os
import random
import re
import sys
import time
from datetime import datetime
from typing import Any

from .aizuchi import pick_aizuchi
from .asr import ASRError, ASRService
from .character_state import apply_mood_to_line, derive_mood
from .avatar_inspector import AvatarCatalogError, load_avatar_catalog
from .autonomy import AutonomyManager
from .config import Config
from .diagnostics import collect_diagnostics, export_logs, export_memory_backup, import_memory_backup
from .hub import Client, Hub
from .llm import PROVIDER_DISPLAY, ChatOptions, LLMError, LLMProvider, LLMService, TestResult
from .memory import MemoryExtraction, MemoryManager
from .pack_creator import create_pack
from .pack_transfer import PackTransferError, export_pack, install_pack_zip, inspect_pack_zip, pack_summary
from .persona_editor import (
    DEFAULT_TEST_TEXT,
    PersonaEditorError,
    is_strict_json_lines,
    normalize_draft,
    pack_with_draft,
    preview_prompt,
    read_persona_draft,
    save_persona,
)
from .packs import Pack, load_packs
from .parser import Line, LineStreamParser, normalize_line_dict, parse_json_loose
from .prompts import build_chat_messages, build_extraction_messages, current_time_context
from .settings import EffectiveSettings, SettingsError, SettingsManager
from .tts import TTSError, TTSManager, parse_wav_pcm
from .util import append_jsonl, utc_now, utc_now_iso
from .voice_wizard import VoiceWizardError, get_draft, prepare_clip, save_voice_profile, validate_transcript

DEFAULT_TTS_TEST_TEXT = "こんにちは、ちゃんと聞こえてる？"
_CHAT_MAX_TOKENS = 420
_REACTION_KINDS = {"poke", "pat", "drag_start", "drag_end"}


def detect_lang(text: str) -> str:
    """Prosta heurystyka języka wejścia (pl/en/ja) do zapisu w pamięci."""
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", text):
        return "ja"
    if re.search(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", text):
        return "pl"
    words = set(re.findall(r"[a-z']+", text.lower()))
    pl_markers = {"jest", "nie", "sie", "czy", "mam", "jak", "co", "lubie", "nazywam", "dobrze", "dzieki"}
    if words & pl_markers:
        return "pl"
    return "en"


class Orchestrator:
    """Rdzeń aplikacji: trzyma stan i obsługuje wszystkie komunikaty klientów."""

    def __init__(self, config: Config, providers: dict[str, LLMProvider] | None = None):
        self.config = config
        self.logger = logging.getLogger("charmy.orchestrator")
        self.hub = Hub()
        self.settings = SettingsManager(config)
        self.llm = LLMService(config, self.settings, providers)
        self.asr = ASRService(config.asr_model)
        self.tts = TTSManager(config)
        self.memory = MemoryManager(config)
        self.autonomy = AutonomyManager(self, config)

        self.packs: dict[str, Pack] = {}
        self.pack_problems: list[str] = []
        self.active_companion_id: str | None = None
        self.health: dict[str, Any] = {
            "llm": {"ok": False, "provider": "", "model": "", "detail": "Jeszcze nie sprawdzono."},
            "tts": self.tts.health(),
            "asr": self.asr.health(),
        }
        self.context: dict[str, Any] = {
            "idleSeconds": 0.0,
            "activeApp": None,
            "activeTitle": None,
            "music": None,
            "updatedAt": None,
        }

        # maszyna tur
        self._turn_task: asyncio.Task | None = None
        self._turn_id: str | None = None
        self._turn_kind: str | None = None
        self._counters: dict[str, int] = {}
        self._greeted_for: str | None = None
        self._session_tag = f"{int(time.time()) % 100000}-{random.randint(1000, 9999)}"
        self._bg_tasks: set[asyncio.Task] = set()
        self._consolidation_task: asyncio.Task | None = None
        self._started = False
        self._started_at: float | None = None
        self._log_handlers: list[logging.Handler] = []

        # interakcje (reakcje)
        self.clock = time.time
        self._reaction_random = random.Random()
        self._reaction_last_variant: dict[tuple[str, str], int] = {}
        self._reaction_cooldown_until: dict[tuple[str, str], float] = {}
        # aizuchi (M2-06): ostatnio odtworzony klip per companion (bez powtórki pod rząd)
        self._aizuchi_last: dict[str, str] = {}
        self._aizuchi_rng = random.Random()

    # =============================================================== lifecycle
    def _setup_logging(self) -> None:
        self._close_logging()
        base_logger = logging.getLogger("charmy")
        base_logger.setLevel(logging.INFO)
        base_logger.propagate = False
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setLevel(logging.WARNING)
        stream_handler.setFormatter(fmt)
        handlers: list[logging.Handler] = [stream_handler]
        try:
            self.config.logs_dir.mkdir(parents=True, exist_ok=True)
            file_handler = logging.handlers.RotatingFileHandler(
                self.config.logs_dir / "core.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
            )
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(fmt)
            handlers.append(file_handler)
        except OSError as exc:  # pragma: no cover
            self.logger.warning("Nie można otworzyć pliku logu core.log: %s", exc)
        for handler in handlers:
            base_logger.addHandler(handler)
        self._log_handlers = handlers

    def _close_logging(self) -> None:
        base_logger = logging.getLogger("charmy")
        for handler in self._log_handlers:
            with contextlib.suppress(Exception):
                base_logger.removeHandler(handler)
                handler.close()
        self._log_handlers = []

    async def start(self) -> None:
        """Start rdzenia: logi, paczki, aktywna postać, pętla autonomii."""
        if self._started:
            return
        self.config.data_dir.mkdir(parents=True, exist_ok=True)
        self._setup_logging()
        self.packs, self.pack_problems = load_packs(self.config.packs_dir)
        stored = self.settings.get_active_companion_id()
        if stored in self.packs:
            active = stored
        elif self.packs:
            active = sorted(self.packs)[0]
        else:
            active = None
        if active != stored:
            self.settings.set_active_companion_id(active)
        self.active_companion_id = active
        self._started = True
        self._started_at = time.time()
        await self.autonomy.start()
        if not self.config.consolidation_disable and (self._consolidation_task is None or self._consolidation_task.done()):
            self._consolidation_task = asyncio.create_task(self._consolidation_loop(), name="memory-consolidation")
        self.logger.info(
            "Charmy Core wystartował (packs=%d, active=%s, tts=%s, autonomy=%s)",
            len(self.packs),
            active,
            "off" if self.config.tts_disable else "on",
            "off" if self.config.autonomy_disable else "on",
        )

    async def shutdown(self) -> None:
        """Zatrzymuje pętlę autonomii, tury, taski w tle, TTS, LLM i pamięć."""
        if not self._started and not self._log_handlers:
            return
        self.logger.info("Zamykanie Charmy Core…")
        await self.autonomy.stop()
        consolidation_task = self._consolidation_task
        self._consolidation_task = None
        if consolidation_task is not None and not consolidation_task.done():
            consolidation_task.cancel()
            with contextlib.suppress(BaseException):
                await consolidation_task
        await self.cancel_current_turn()
        for task in list(self._bg_tasks):
            if not task.done():
                task.cancel()
        if self._bg_tasks:
            await asyncio.gather(*list(self._bg_tasks), return_exceptions=True)
        self._bg_tasks.clear()
        with contextlib.suppress(Exception):
            self.memory.close_all()
        with contextlib.suppress(Exception):
            await self.tts.stop()
        with contextlib.suppress(Exception):
            await self.llm.aclose()
        await self.hub.close_all()
        self._started = False
        self._close_logging()

    # ================================================================ helpers
    @staticmethod
    def _elapsed_ms(t0: float) -> int:
        return int(round((time.perf_counter() - t0) * 1000))

    @staticmethod
    def _fresh_timing() -> dict[str, int | None]:
        return {"t_llm_first": None, "t_first_line": None, "t_tts_first": None, "t_audio_sent": None}

    def _next_turn_id(self, prefix: str) -> str:
        self._counters[prefix] = self._counters.get(prefix, 0) + 1
        return f"{prefix}-{self._counters[prefix]}"

    def is_turn_active(self) -> bool:
        return self._turn_task is not None and not self._turn_task.done()

    @property
    def current_turn_id(self) -> str | None:
        return self._turn_id if self.is_turn_active() else None

    async def cancel_current_turn(self) -> None:
        """Anuluje bieżącą turę (nowe wejście użytkownika ma pierwszeństwo)."""
        task = self._turn_task
        self._turn_task = None
        self._turn_kind = None
        self._turn_id = None
        if task is None:
            return
        if not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    def _on_turn_done(self, task: asyncio.Task) -> None:
        if self._turn_task is task:
            self._turn_task = None
            self._turn_kind = None
            self._turn_id = None
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:  # pragma: no cover - nieoczekiwane błędy tury
            self.logger.error("Nieobsłużony błąd tury: %s", exc.__class__.__name__, exc_info=exc)

    def _spawn_turn(self, kind: str, turn_id: str, coro: Any) -> asyncio.Task:
        task = asyncio.create_task(coro, name=f"turn-{turn_id}")
        self._turn_task = task
        self._turn_id = turn_id
        self._turn_kind = kind
        task.add_done_callback(self._on_turn_done)
        return task

    def _record_latency(
        self,
        turn_id: str,
        companion_id: str,
        kind: str,
        provider: str,
        model: str,
        t0: float,
        timing: dict[str, int | None],
        *,
        error: str | None = None,
    ) -> None:
        entry: dict[str, Any] = {
            "ts": utc_now_iso(),
            "turnId": turn_id,
            "companionId": companion_id,
            "kind": kind,
            "provider": provider,
            "model": model,
            "t_llm_first": timing.get("t_llm_first"),
            "t_first_line": timing.get("t_first_line"),
            "t_tts_first": timing.get("t_tts_first"),
            "t_audio_sent": timing.get("t_audio_sent"),
            "t_end": self._elapsed_ms(t0),
        }
        if error:
            entry["error"] = error
        append_jsonl(self.config.logs_dir / "latency.jsonl", entry)

    def _schedule_bg(self, coro: Any, name: str) -> asyncio.Task:
        task = asyncio.create_task(coro, name=name)
        self._bg_tasks.add(task)

        def _done(t: asyncio.Task) -> None:
            self._bg_tasks.discard(t)
            if t.cancelled():
                return
            exc = t.exception()
            if exc is not None:  # pragma: no cover
                self.logger.warning("Błąd zadania w tle %s: %s", name, exc.__class__.__name__)

        task.add_done_callback(_done)
        return task

    # ----------------------------------------------------------- snapshot/health
    def _effective_for_active(self) -> tuple[Pack | None, EffectiveSettings | None]:
        if not self.active_companion_id:
            return None, None
        pack = self.packs.get(self.active_companion_id)
        if pack is None:
            return None, None
        return pack, self.settings.effective(pack)

    def build_snapshot(self) -> dict[str, Any]:
        """Pełny snapshot stanu (``snapshot`` / ``init.snapshot``)."""
        companions: list[dict[str, Any]] = []
        for pack in sorted(self.packs.values(), key=lambda p: p.id):
            eff = self.settings.effective(pack)
            autonomy = eff.autonomy or {}
            companions.append(
                {
                    "id": pack.id,
                    "name": pack.name,
                    "tagline": pack.tagline,
                    "adult": pack.adult,
                    "relationship": {"mode": pack.relationship.get("mode"), "canon": pack.relationship.get("canon")},
                    "avatar": {
                        "type": pack.avatar.get("type"),
                        "model": pack.avatar.get("model"),
                        "scale": pack.avatar.get("scale", 1.0),
                    },
                    "voice": {
                        "profile": eff.voice.get("profile"),
                        "engine": eff.voice.get("engine", "qwen3-tts"),
                        "mode": eff.voice.get("mode", "placeholder"),
                        "placeholderVoice": eff.voice.get("placeholderVoice"),
                        "refAudio": eff.voice.get("refAudio"),
                        "refText": eff.voice.get("refText"),
                    },
                    "llm": {"provider": eff.llm_provider, "model": eff.llm_model},
                    "bubble": {"language": eff.bubble_language},
                    "autonomy": {
                        "level": autonomy.get("level", "gentle"),
                        "triggers": list(autonomy.get("triggers") or []),
                        "apps": list(autonomy.get("apps") or []),
                    },
                    "active": pack.id == self.active_companion_id,
                }
            )
        return {
            "activeCompanionId": self.active_companion_id,
            "companions": companions,
            "settings": self.settings.snapshot_global(),
            "autonomy": self.autonomy.snapshot(),
        }

    async def compute_health(self) -> dict[str, Any]:
        """Best-effort health dla aktywnej postaci (szybkie timeouty)."""
        pack, eff = self._effective_for_active()
        if pack is None or eff is None:
            llm_health = {"ok": False, "provider": "", "model": "", "detail": "Brak aktywnej postaci (brak paczek)."}
        else:
            try:
                provider = self.llm.get(eff.llm_provider)
                ok, detail = await asyncio.wait_for(provider.check(eff.llm_model), timeout=3.0)
            except LLMError as exc:
                ok, detail = False, exc.display
            except asyncio.TimeoutError:
                ok, detail = False, "Sprawdzanie zdrowia LLM przekroczyło limit czasu."
            except Exception as exc:  # pragma: no cover
                ok, detail = False, f"Błąd sprawdzania LLM ({exc.__class__.__name__})."
            llm_health = {"ok": bool(ok), "provider": eff.llm_provider, "model": eff.llm_model, "detail": detail}
        self.health = {"llm": llm_health, "tts": self.tts.health(), "asr": self.asr.health()}
        return self.health

    def _refresh_health_bg(self) -> None:
        if not self._started:
            return
        self._schedule_bg(self.compute_health(), "health-refresh")

    # ================================================================ emitting
    async def _emit_state(self, companion_id: str, state: str) -> None:
        await self.hub.broadcast("state", {"companionId": companion_id, "state": state})

    @staticmethod
    def _line_payload(turn_id: str, companion_id: str, line_id: str, index: int, line: Line) -> dict[str, Any]:
        return {
            "turnId": turn_id,
            "companionId": companion_id,
            "lineId": line_id,
            "index": index,
            "ja": line.ja,
            "gloss": line.gloss,
            "emotion": line.emotion,
            "intensity": line.intensity,
            "motion": line.motion,
        }

    async def _emit_utterance_line(
        self,
        turn_id: str,
        companion_id: str,
        index: int,
        line: Line,
        voice: dict[str, Any],
        timing: dict[str, int | None] | None,
        t0: float,
    ) -> bool:
        """Emituje ``utterance.line`` → syntezuje TTS → ``audio.line``/``audio.none``."""
        line_id = f"{turn_id}-{index}"
        await self.hub.broadcast("utterance.line", self._line_payload(turn_id, companion_id, line_id, index, line))
        if timing is not None and timing.get("t_first_line") is None:
            timing["t_first_line"] = self._elapsed_ms(t0)
        if self.tts.supports_stream(voice):
            # VoxCPM2: strumień PCM (pierwszy chunk ~TTFA), zamiast czekania na cały WAV
            return await self._emit_streaming_audio(turn_id, companion_id, line_id, line, voice, timing, t0)
        wav: bytes | None = None
        failure_reason: str | None = None
        try:
            wav = await self.tts.synthesize(line.ja, voice, emotion=line.emotion)
        except TTSError as exc:
            failure_reason = exc.reason
            self.logger.warning("TTS niedostępny dla %s: %s – %s", line_id, exc.reason, exc.message)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            failure_reason = "tts_error"
            self.logger.warning("Nieoczekiwany błąd TTS dla %s: %s", line_id, exc.__class__.__name__)
        if wav is None:
            reason = failure_reason or "tts_error"
            await self.hub.broadcast(
                "audio.none",
                {"turnId": turn_id, "companionId": companion_id, "lineId": line_id, "reason": reason},
            )
            if timing is not None and timing.get("t_audio_sent") is None:
                timing["t_audio_sent"] = self._elapsed_ms(t0)
            return False
        await self.hub.broadcast(
            "audio.line",
            {
                "turnId": turn_id,
                "companionId": companion_id,
                "lineId": line_id,
                "format": "wav",
                "dataBase64": base64.b64encode(wav).decode("ascii"),
            },
        )
        if timing is not None:
            now_ms = self._elapsed_ms(t0)
            if timing.get("t_tts_first") is None:
                timing["t_tts_first"] = now_ms
            if timing.get("t_audio_sent") is None:
                timing["t_audio_sent"] = now_ms
        return True

    async def _emit_streaming_audio(
        self,
        turn_id: str,
        companion_id: str,
        line_id: str,
        line: Line,
        voice: dict[str, Any],
        timing: dict[str, int | None] | None,
        t0: float,
    ) -> bool:
        """Strumieniuje audio linii (``audio.stream.start/chunk/end``) zamiast pełnego ``audio.line``."""
        stream_obj = self.tts.stream(line.ja, voice, emotion=line.emotion)
        started = False
        chunks = 0
        failure: str | None = None
        try:
            async for kind, data in stream_obj:
                if kind == "start":
                    started = True
                    info = data if isinstance(data, dict) else {}
                    await self.hub.broadcast(
                        "audio.stream.start",
                        {
                            "turnId": turn_id,
                            "companionId": companion_id,
                            "lineId": line_id,
                            "format": "pcm16",
                            "sampleRate": int(info.get("sample_rate") or 48000),
                            "channels": int(info.get("channels") or 1),
                            "engine": info.get("engine"),
                        },
                    )
                elif kind == "chunk":
                    if not isinstance(data, (bytes, bytearray)) or not data:
                        continue
                    await self.hub.broadcast(
                        "audio.stream.chunk",
                        {
                            "turnId": turn_id,
                            "lineId": line_id,
                            "seq": chunks,
                            "dataBase64": base64.b64encode(bytes(data)).decode("ascii"),
                        },
                    )
                    chunks += 1
                    if timing is not None and timing.get("t_tts_first") is None:
                        now_ms = self._elapsed_ms(t0)
                        timing["t_tts_first"] = now_ms
                        timing["t_audio_sent"] = now_ms
                elif kind == "end":
                    if chunks == 0:
                        # Zero audio chunks: the post-loop failure path sends audio.stream.error
                        # instead of end, so clients never get an "end" without audio.
                        continue
                    meta = data if isinstance(data, dict) else {}
                    await self.hub.broadcast(
                        "audio.stream.end",
                        {
                            "turnId": turn_id,
                            "companionId": companion_id,
                            "lineId": line_id,
                            "audioSeconds": meta.get("audio_seconds") or 0,
                            "chunks": chunks,
                            "cached": bool(meta.get("cached")),
                        },
                    )
        except asyncio.CancelledError:
            raise
        except TTSError as exc:
            failure = exc.reason
            self.logger.warning("TTS (stream) niedostępny dla %s: %s – %s", line_id, exc.reason, exc.message)
        except Exception as exc:  # pragma: no cover - defensywnie
            failure = "tts_error"
            self.logger.warning("Nieoczekiwany błąd strumienia TTS dla %s: %s", line_id, exc.__class__.__name__)
        finally:
            with contextlib.suppress(Exception):
                await stream_obj.aclose()
        if failure is not None or chunks == 0:
            reason = failure or "tts_error"
            if started:
                await self.hub.broadcast(
                    "audio.stream.error",
                    {"turnId": turn_id, "companionId": companion_id, "lineId": line_id, "reason": reason},
                )
            else:
                await self.hub.broadcast(
                    "audio.none",
                    {"turnId": turn_id, "companionId": companion_id, "lineId": line_id, "reason": reason},
                )
            if timing is not None and timing.get("t_audio_sent") is None:
                timing["t_audio_sent"] = self._elapsed_ms(t0)
            return False
        return True

    # ================================================================== errors
    @staticmethod
    def _error_payload(code: str, message: str, hint: str | None = None, turn_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": code, "message": message}
        if hint:
            payload["hint"] = hint
        if turn_id:
            payload["turnId"] = turn_id
        return payload

    async def _error(self, client: Client | None, code: str, message: str, hint: str | None = None, turn_id: str | None = None) -> None:
        await self.hub.send_to(client, "error", self._error_payload(code, message, hint, turn_id))

    async def _broadcast_error(self, code: str, message: str, hint: str | None = None, turn_id: str | None = None) -> None:
        await self.hub.broadcast("error", self._error_payload(code, message, hint, turn_id))

    def _resolve_companion_id(self, payload: dict[str, Any]) -> tuple[str | None, tuple[str, str, str | None] | None]:
        """Zwraca (id, błąd) – błąd jako (code, message, hint)."""
        raw = payload.get("companionId")
        cid = raw if isinstance(raw, str) and raw.strip() else self.active_companion_id
        if not cid:
            return None, ("no_companion", "Brak aktywnej postaci.", "Dodaj paczkę companiona do packs/companions i uruchom ponownie.")
        if cid not in self.packs:
            return None, ("unknown_companion", f"Nieznana postać: {cid}.", None)
        return cid, None

    async def _require_companion_id(self, client: Client | None, payload: dict[str, Any]) -> str | None:
        cid, err = self._resolve_companion_id(payload)
        if err is not None:
            await self._error(client, err[0], err[1], err[2])
            return None
        return cid

    # ================================================================ turns
    async def _static_turn(self, turn_id: str, kind: str, companion_id: str, lines: list[Line], *, emit_state: bool = True) -> None:
        """Tura bez LLM (powitanie, reakcja, autonomia): linie → TTS → end."""
        t0 = time.perf_counter()
        timing = self._fresh_timing()
        pack = self.packs.get(companion_id)
        if pack is None:
            return
        eff = self.settings.effective(pack)
        try:
            if emit_state:
                await self._emit_state(companion_id, "speaking")
            for idx, line in enumerate(lines):
                await self._emit_utterance_line(turn_id, companion_id, idx, line, eff.voice, timing, t0)
            await self.hub.broadcast("utterance.end", {"turnId": turn_id, "companionId": companion_id})
            await self._emit_state(companion_id, "idle")
            self._record_latency(turn_id, companion_id, kind, eff.llm_provider, eff.llm_model, t0, timing)
        except asyncio.CancelledError:
            self.logger.info("Tura %s (%s) anulowana", turn_id, kind)
            raise
        except Exception:
            self.logger.exception("Błąd tury %s (%s)", turn_id, kind)
            with contextlib.suppress(Exception):
                await self._emit_state(companion_id, "idle")

    async def _user_text_turn(self, turn_id: str, companion_id: str, text: str) -> None:
        t0 = time.perf_counter()
        timing = self._fresh_timing()
        pack = self.packs.get(companion_id)
        if pack is None:
            return
        eff = self.settings.effective(pack)
        try:
            await self._emit_state(companion_id, "thinking")
            await self._reply_flow(turn_id, companion_id, text, None, t0, timing)
        except asyncio.CancelledError:
            self.logger.info("Tura %s (user) anulowana", turn_id)
            raise
        except Exception:
            self.logger.exception("Nieoczekiwany błąd tury %s", turn_id)
            await self._broadcast_error(
                "internal_error",
                "Wystąpił nieoczekiwany błąd podczas przetwarzania wiadomości.",
                "Sprawdź logi core (data/logs/core.log).",
                turn_id,
            )
            await self.hub.broadcast("utterance.end", {"turnId": turn_id, "companionId": companion_id})
            with contextlib.suppress(Exception):
                await self._emit_state(companion_id, "idle")
            self._record_latency(turn_id, companion_id, "user", eff.llm_provider, eff.llm_model, t0, timing, error="internal_error")

    async def _ptt_turn(self, turn_id: str, companion_id: str, wav: bytes) -> None:
        t0 = time.perf_counter()
        timing = self._fresh_timing()
        pack = self.packs.get(companion_id)
        if pack is None:
            return
        eff = self.settings.effective(pack)
        try:
            await self._emit_state(companion_id, "listening")
            await self._emit_state(companion_id, "transcribing")
            language = str(self.settings.global_values.get("asrLanguage", "auto"))
            try:
                text, lang = await self.asr.transcribe(wav, language)
            except ASRError as exc:
                self.logger.warning("ASR niedostępny/błąd (%s)", exc.code)
                await self.hub.broadcast("error", exc.to_payload(turn_id))
                await self._emit_state(companion_id, "idle")
                self._record_latency(turn_id, companion_id, "user", eff.llm_provider, eff.llm_model, t0, timing, error=exc.code)
                return
            text = (text or "").strip()
            if not text:
                await self._broadcast_error(
                    "asr_empty",
                    "Nie rozpoznano mowy w nagraniu.",
                    "Spróbuj mówić bliżej mikrofonu albo wpisz wiadomość tekstem.",
                    turn_id,
                )
                await self._emit_state(companion_id, "idle")
                self._record_latency(turn_id, companion_id, "user", eff.llm_provider, eff.llm_model, t0, timing, error="asr_empty")
                return
            await self.hub.broadcast("transcript", {"companionId": companion_id, "turnId": turn_id, "text": text, "lang": lang})
            await self._emit_state(companion_id, "thinking")
            await self._reply_flow(turn_id, companion_id, text, lang, t0, timing)
        except asyncio.CancelledError:
            self.logger.info("Tura %s (ptt) anulowana", turn_id)
            raise
        except Exception:
            self.logger.exception("Nieoczekiwany błąd tury PTT %s", turn_id)
            await self._broadcast_error(
                "internal_error",
                "Wystąpił nieoczekiwany błąd podczas przetwarzania nagrania.",
                "Sprawdź logi core (data/logs/core.log).",
                turn_id,
            )
            with contextlib.suppress(Exception):
                await self._emit_state(companion_id, "idle")
            self._record_latency(turn_id, companion_id, "user", eff.llm_provider, eff.llm_model, t0, timing, error="internal_error")

    async def _stream_with_fallback(
        self,
        eff: EffectiveSettings,
        messages: list[dict[str, str]],
        companion_id: str,
        pack: Pack,
    ) -> Any:
        """Strumień LLM z opcjonalnym fallbackiem OpenCode Go → Ollama (przed pierwszym chunkem)."""
        opts = ChatOptions(
            temperature=eff.llm_temperature,
            max_tokens=_CHAT_MAX_TOKENS,
            timeout=eff.llm_timeout_s,
            companion_id=companion_id,
            session_id=self._session_tag,
        )
        primary_name = eff.llm_provider
        provider = self.llm.get(primary_name)
        got_any = False
        try:
            async for chunk in provider.stream(messages, eff.llm_model, opts):
                got_any = True
                yield chunk
            return
        except LLMError as exc:
            if got_any or not eff.llm_fallback_enabled or primary_name != "opencode-go":
                raise
            primary_error = exc
        fallback_model = (eff.llm_fallback_model or "mistral:latest").strip() or "mistral:latest"
        toast = (
            f"{PROVIDER_DISPLAY.get(primary_name, primary_name)} niedostępny ({primary_error.message}) "
            f"— ponawiam przez Ollama ({fallback_model})."
        )
        self.logger.warning("Fallback LLM: %s → ollama/%s (%s)", primary_name, fallback_model, primary_error.code)
        await self.hub.broadcast("toast", {"level": "warn", "message": toast})
        fallback_provider = self.llm.get("ollama")
        opts = ChatOptions(
            temperature=eff.llm_temperature,
            max_tokens=_CHAT_MAX_TOKENS,
            timeout=eff.llm_timeout_s,
            companion_id=companion_id,
            session_id=self._session_tag,
        )
        async for chunk in fallback_provider.stream(messages, fallback_model, opts):
            yield chunk

    async def _reply_flow(
        self,
        turn_id: str,
        companion_id: str,
        text: str,
        lang: str | None,
        t0: float,
        timing: dict[str, int | None],
    ) -> None:
        """Wspólny rdzeń tury: prompt → LLM → parser → linie/TTS → end → pamięć."""
        pack = self.packs[companion_id]
        eff = self.settings.effective(pack)
        store = self.memory.store(companion_id)
        state = store.get_state()
        retrieval = store.retrieve(text)
        history = store.get_history(12)
        ctx = {
            "time": current_time_context(),
            "active_app": self.context.get("activeApp") if self.autonomy.enabled else None,
        }
        messages = build_chat_messages(pack, eff, state, retrieval, history, text, ctx)
        # M2-04: nastrój ze stanu postaci ogranicza długość odpowiedzi i wpływa na wyraz twarzy.
        mood = derive_mood(state)
        max_lines = max(1, min(eff.llm_max_lines, int(mood["maxLines"])))
        parser = LineStreamParser(gloss_language=eff.bubble_language, max_lines=max_lines)
        lines_out: list[Line] = []
        spoke = False

        async def handle_line(line: Line) -> None:
            nonlocal spoke
            if len(lines_out) >= max_lines:
                return
            line = apply_mood_to_line(line, mood)
            if not spoke:
                await self._emit_state(companion_id, "speaking")
                spoke = True
            idx = len(lines_out)
            await self._emit_utterance_line(turn_id, companion_id, idx, line, eff.voice, timing, t0)
            lines_out.append(line)

        llm_error: LLMError | None = None
        try:
            async for chunk in self._stream_with_fallback(eff, messages, companion_id, pack):
                if timing["t_llm_first"] is None:
                    timing["t_llm_first"] = self._elapsed_ms(t0)
                for line in parser.feed(chunk):
                    await handle_line(line)
            for line in parser.finish():
                await handle_line(line)
            if not lines_out:
                raise LLMError(
                    "empty_response",
                    "Model nie zwrócił żadnej odpowiedzi.",
                    "Spróbuj ponownie lub wybierz inny model w ustawieniach postaci.",
                )
        except LLMError as exc:
            llm_error = exc
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.exception("Nieoczekiwany błąd generowania w turze %s", turn_id)
            llm_error = LLMError(
                "internal_error",
                "Wystąpił nieoczekiwany błąd podczas generowania odpowiedzi.",
                "Sprawdź logi core (data/logs/core.log).",
            )

        if llm_error is not None:
            self.logger.warning("Błąd LLM w turze %s: %s (%s)", turn_id, llm_error.code, llm_error.message)
            await self.hub.broadcast("error", llm_error.to_payload(turn_id))
            await self.hub.broadcast("utterance.end", {"turnId": turn_id, "companionId": companion_id})
            await self._emit_state(companion_id, "idle")
            self._record_latency(turn_id, companion_id, "user", eff.llm_provider, eff.llm_model, t0, timing, error=llm_error.code)
            return

        await self.hub.broadcast("utterance.end", {"turnId": turn_id, "companionId": companion_id})
        await self._emit_state(companion_id, "idle")
        self._record_latency(turn_id, companion_id, "user", eff.llm_provider, eff.llm_model, t0, timing)

        try:
            store.save_turn(turn_id, text, lang or detect_lang(text), [line.to_payload() for line in lines_out])
        except Exception:
            self.logger.exception("Nie udało się zapisać tury %s w pamięci", turn_id)
        self._schedule_extraction(companion_id, text, list(lines_out))

    def _schedule_extraction(self, companion_id: str, user_text: str, lines: list[Line]) -> None:
        if not self._started:
            return
        self._schedule_bg(self._extract_memories(companion_id, user_text, lines), f"extract-{companion_id}")

    async def _extract_memories(self, companion_id: str, user_text: str, lines: list[Line]) -> None:
        """Pomocnicza ekstrakcja pamięci po turze (timeout, ciche niepowodzenie)."""
        pack = self.packs.get(companion_id)
        if pack is None:
            return
        try:
            eff = self.settings.effective(pack)
            store = self.memory.store(companion_id)
            messages = build_extraction_messages(pack, user_text, lines, store.get_state())
            opts = ChatOptions(
                temperature=0.0,
                # zapas na ukryty reasoning modeli w rodzaju deepseek-v4.1-flash
                max_tokens=800,
                timeout=self.config.extraction_timeout_s,
                companion_id=companion_id,
                session_id="memory",
            )
            provider = self.llm.get(eff.llm_provider)
            raw = await asyncio.wait_for(
                provider.complete(messages, eff.llm_model, opts), timeout=self.config.extraction_timeout_s + 2.0
            )
            data = parse_json_loose(raw)
            extraction = MemoryExtraction.model_validate(data)
            changed = store.apply_extraction(extraction)
            if changed:
                await self.hub.broadcast("memory.snapshot", store.get_snapshot())
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # Brak ekstrakcji nie może psuć rozmowy ani logować treści użytkownika.
            self.logger.info("Ekstrakcja pamięci pominięta (%s): %s", companion_id, exc.__class__.__name__)

    # ================================================================ handlers
    async def handle_message(self, client: Client, msg_type: Any, payload: Any) -> None:
        """Dispatch wiadomości klient → Core (po autoryzacji)."""
        if not isinstance(payload, dict):
            await self._error(client, "invalid_payload", "Pole 'payload' musi być obiektem.")
            return
        if not isinstance(msg_type, str):
            await self._error(client, "invalid_message", "Brak pola 'type'.")
            return
        handlers = {
            "user.text": self.handle_user_text,
            "ptt.audio": self.handle_ptt_audio,
            "companion.activate": self.handle_activate,
            "settings.update": self.handle_settings_update,
            "apikey.set": self.handle_apikey_set,
            "interaction": self.handle_interaction,
            "stage.ready": self.handle_stage_ready,
            "llm.test": self.handle_llm_test,
            "llm.models": self.handle_llm_models,
            "tts.test": self.handle_tts_test,
            "memory.query": self.handle_memory_query,
            "memory.delete": self.handle_memory_delete,
            "memory.edit": self.handle_memory_edit,
            "memory.reset": self.handle_memory_reset,
            "memory.consolidate": self.handle_memory_consolidate,
            "diagnostics.get": self.handle_diagnostics_get,
            "diagnostics.exportLogs": self.handle_diagnostics_export_logs,
            "memory.backup": self.handle_memory_backup,
            "memory.import": self.handle_memory_import,
            "packs.list": self.handle_packs_list,
            "pack.export": self.handle_pack_export,
            "pack.inspect": self.handle_pack_inspect,
            "pack.import": self.handle_pack_import,
            "pack.create": self.handle_pack_create,
            "persona.get": self.handle_persona_get,
            "persona.preview": self.handle_persona_preview,
            "persona.test": self.handle_persona_test,
            "persona.save": self.handle_persona_save,
            "avatar.models": self.handle_avatar_models,
            "voice.prepare": self.handle_voice_prepare,
            "voice.test": self.handle_voice_test,
            "voice.save": self.handle_voice_save,
            "context.update": self.handle_context_update,
            "autonomy.dnd": self.handle_autonomy_dnd,
            "autonomy.mute": self.handle_autonomy_mute,
            "playback": self.handle_playback,
        }
        handler = handlers.get(msg_type)
        if handler is None:
            self.logger.debug("Nieznany typ wiadomości: %s", msg_type)
            await self._error(client, "unknown_message", f"Nieznany typ wiadomości: {msg_type}.")
            return
        try:
            await handler(client, payload)
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger.exception("Błąd obsługi wiadomości %s", msg_type)
            await self._error(client, "internal_error", "Wystąpił nieoczekiwany błąd podczas obsługi wiadomości.")

    async def _maybe_aizuchi(self, companion_id: str, turn_id: str, mode: str) -> None:
        """Wysyła natychmiastowy aizuchi z banku (M2-06), jeśli istnieje; błędy nie blokują tury."""
        if os.environ.get("CHARMY_AIZUCHI", "1").strip().lower() in {"0", "false", "no", "off"}:
            return
        pack = self.packs.get(companion_id)
        if pack is None:
            return
        try:
            eff = self.settings.effective(pack)
            profile = str(eff.voice.get("profile") or companion_id)
            clip = pick_aizuchi(
                self.config.data_dir,
                profile,
                mode=mode,
                last_id=self._aizuchi_last.get(companion_id),
                rng=self._aizuchi_rng,
            )
            if clip is None:
                return
            wav = clip["path"].read_bytes()
            self._aizuchi_last[companion_id] = clip["id"]
            await self.hub.broadcast(
                "aizuchi",
                {
                    "companionId": companion_id,
                    "turnId": turn_id,
                    "id": clip["id"],
                    "category": clip["category"],
                    "text": clip["text"],
                    "durationMs": int(round(clip["duration_s"] * 1000)),
                    "mime": "audio/wav",
                    "dataBase64": base64.b64encode(wav).decode("ascii"),
                },
            )
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Aizuchi pominięte: %s", exc.__class__.__name__)

    # ------------------------------------------------------------- user input
    async def handle_user_text(self, client: Client, payload: dict[str, Any]) -> None:
        raw_text = payload.get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            await self._error(client, "invalid_payload", "Pole 'text' musi być niepustym tekstem.")
            return
        text = raw_text.strip()[:8000]
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        await self.cancel_current_turn()
        turn_id = self._next_turn_id("turn")
        await self._maybe_aizuchi(cid, turn_id, "text")
        self._spawn_turn("user", turn_id, self._user_text_turn(turn_id, cid, text))

    async def handle_ptt_audio(self, client: Client, payload: dict[str, Any]) -> None:
        raw_audio = payload.get("audioBase64")
        if not isinstance(raw_audio, str) or not raw_audio.strip():
            await self._error(client, "invalid_payload", "Pole 'audioBase64' musi być niepustym tekstem.")
            return
        mime = payload.get("mime")
        if isinstance(mime, str) and mime and "wav" not in mime.lower():
            await self._error(client, "invalid_audio", "Obsługiwany format nagrania to audio/wav.")
            return
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        try:
            wav = base64.b64decode(raw_audio, validate=True)
        except Exception:
            await self._error(client, "invalid_audio", "Pole 'audioBase64' nie jest poprawnym base64.")
            return
        if not wav:
            await self._error(client, "invalid_audio", "Nagranie audio jest puste.")
            return
        await self.cancel_current_turn()
        turn_id = self._next_turn_id("turn")
        await self._maybe_aizuchi(cid, turn_id, "ptt")
        self._spawn_turn("user", turn_id, self._ptt_turn(turn_id, cid, wav))

    # ---------------------------------------------------------- companion/settings
    async def handle_activate(self, client: Client, payload: dict[str, Any]) -> None:
        cid = payload.get("companionId")
        if not isinstance(cid, str) or cid not in self.packs:
            await self._error(client, "unknown_companion", f"Nieznana postać: {cid}.")
            return
        await self.cancel_current_turn()
        self.active_companion_id = cid
        self.settings.set_active_companion_id(cid)
        self._greeted_for = None
        self.autonomy.on_companion_activated(cid)
        eff = self.settings.effective(self.packs[cid])
        try:
            await self.tts.switch_voice(eff.voice)
        except asyncio.CancelledError:
            raise
        except Exception:  # pragma: no cover
            self.logger.warning("Nie udało się przełączyć głosu TTS", exc_info=True)
        self.logger.info("Aktywowano companiona: %s", cid)
        await self.hub.broadcast("snapshot", self.build_snapshot())
        await self._emit_state(cid, "idle")
        self._refresh_health_bg()

    async def handle_settings_update(self, client: Client, payload: dict[str, Any]) -> None:
        scope = payload.get("scope")
        patch = payload.get("patch")
        if not isinstance(patch, dict):
            await self._error(client, "invalid_payload", "Pole 'patch' musi być obiektem.")
            return
        if scope == "global":
            try:
                self.settings.update_global(patch)
            except SettingsError as exc:
                await self._error(client, "invalid_settings", str(exc))
                return
        elif scope == "companion":
            cid, err = self._resolve_companion_id(payload)
            if err is not None:
                await self._error(client, err[0], err[1], err[2])
                return
            assert cid is not None
            try:
                self.settings.update_companion(cid, patch)
            except SettingsError as exc:
                await self._error(client, "invalid_settings", str(exc))
                return
        else:
            await self._error(client, "invalid_payload", "Pole 'scope' musi być 'global' albo 'companion'.")
            return
        await self.hub.broadcast("snapshot", self.build_snapshot())
        self._refresh_health_bg()

    async def handle_apikey_set(self, client: Client, payload: dict[str, Any]) -> None:
        provider = payload.get("provider", "opencode")
        if provider not in {"opencode", "opencode-go"}:
            await self._error(client, "invalid_provider", "Obsługiwany provider klucza to 'opencode'.")
            return
        key = payload.get("key")
        if not isinstance(key, str) or not key.strip():
            await self._error(client, "invalid_key", "Klucz API nie może być pusty.")
            return
        try:
            self.settings.set_opencode_key(key)
        except SettingsError as exc:
            await self._error(client, "invalid_key", str(exc))
            return
        except OSError:
            self.logger.exception("Nie udało się zapisać secrets.json")
            await self._error(client, "secrets_write_failed", "Nie udało się zapisać klucza API.", "Sprawdź uprawnienia katalogu data/.")
            return
        self.logger.info("Zapisano klucz API OpenCode Go (zamaskowany)")
        await self.hub.broadcast("snapshot", self.build_snapshot())
        await self.hub.broadcast("toast", {"level": "info", "message": "Zapisano klucz API OpenCode Go."})
        self._refresh_health_bg()

    # ------------------------------------------------------------- llm/tts test
    async def handle_llm_test(self, client: Client, payload: dict[str, Any]) -> None:
        _pack, eff = self._effective_for_active()
        provider_name = payload.get("provider") or (eff.llm_provider if eff else None)
        model = payload.get("model") or (eff.llm_model if eff else None)
        api_key = payload.get("apiKey")
        if not isinstance(provider_name, str) or not provider_name:
            await self._error(client, "invalid_payload", "Pole 'provider' jest wymagane.")
            return
        if not isinstance(model, str) or not model.strip():
            await self._error(client, "invalid_payload", "Pole 'model' jest wymagane.")
            return
        if api_key is not None and not isinstance(api_key, str):
            await self._error(client, "invalid_payload", "Pole 'apiKey' musi być tekstem.")
            return
        try:
            provider = self.llm.get(provider_name)
        except LLMError as exc:
            await self.hub.send_to(client, "llm.test.result", {"ok": False, "detail": exc.display})
            return
        timeout_s = min(float(eff.llm_timeout_s) if eff else 30.0, 30.0)
        opts = ChatOptions(
            temperature=0.0,
            max_tokens=12,
            timeout=timeout_s,
            companion_id=self.active_companion_id or "test",
            session_id="test",
        )
        try:
            result = await asyncio.wait_for(provider.test(model.strip(), opts, api_key), timeout=45.0)
        except asyncio.TimeoutError:
            result = TestResult(False, "Test połączenia przekroczył limit czasu (45 s).")
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("llm.test: nieoczekiwany błąd (%s)", exc.__class__.__name__)
            result = TestResult(False, f"Nieoczekiwany błąd testu połączenia ({exc.__class__.__name__}).")
        await self.hub.send_to(client, "llm.test.result", result.to_payload())
        if eff is not None and provider_name == eff.llm_provider and model.strip() == eff.llm_model:
            self.health["llm"] = {
                "ok": result.ok,
                "provider": provider_name,
                "model": model.strip(),
                "detail": result.detail,
            }

    async def handle_llm_models(self, client: Client, payload: dict[str, Any]) -> None:
        _pack, eff = self._effective_for_active()
        provider_name = payload.get("provider") or (eff.llm_provider if eff else None)
        if not isinstance(provider_name, str) or not provider_name:
            await self._error(client, "invalid_payload", "Pole 'provider' jest wymagane.")
            return
        try:
            provider = self.llm.get(provider_name)
        except LLMError as exc:
            await self.hub.send_to(
                client,
                "llm.models.result",
                {"provider": provider_name, "ok": False, "models": [], "detail": exc.display},
            )
            return
        try:
            raw_models = await asyncio.wait_for(provider.list_models(), timeout=15.0)
        except asyncio.TimeoutError:
            await self.hub.send_to(
                client,
                "llm.models.result",
                {
                    "provider": provider_name,
                    "ok": False,
                    "models": [],
                    "detail": "Pobieranie listy modeli przekroczyło limit czasu (15 s).",
                },
            )
            return
        except LLMError as exc:
            await self.hub.send_to(
                client,
                "llm.models.result",
                {"provider": provider_name, "ok": False, "models": [], "detail": exc.display},
            )
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("llm.models: nieoczekiwany błąd (%s)", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "llm.models.result",
                {
                    "provider": provider_name,
                    "ok": False,
                    "models": [],
                    "detail": f"Nieoczekiwany błąd pobierania listy modeli ({exc.__class__.__name__}).",
                },
            )
            return
        seen: set[str] = set()
        models: list[str] = []
        for name in raw_models:
            if isinstance(name, str) and name.strip() and name not in seen:
                seen.add(name)
                models.append(name)
        await self.hub.send_to(
            client,
            "llm.models.result",
            {"provider": provider_name, "ok": True, "models": models},
        )

    async def handle_tts_test(self, client: Client, payload: dict[str, Any]) -> None:
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        text = payload.get("text")
        if text is None or (isinstance(text, str) and not text.strip()):
            text = DEFAULT_TTS_TEST_TEXT
        if not isinstance(text, str) or len(text.strip()) > 500:
            await self._error(client, "invalid_payload", "Pole 'text' musi być tekstem (do 500 znaków).")
            return
        await self.cancel_current_turn()
        turn_id = self._next_turn_id("tts-test")
        self._spawn_turn("tts-test", turn_id, self._tts_test_turn(client, turn_id, cid, text.strip()))

    async def _tts_test_turn(self, client: Client, turn_id: str, companion_id: str, text: str) -> None:
        t0 = time.perf_counter()
        pack = self.packs.get(companion_id)
        if pack is None:
            return
        eff = self.settings.effective(pack)
        try:
            try:
                wav = await self.tts.synthesize(text, eff.voice)
            except TTSError as exc:
                latency = self._elapsed_ms(t0)
                detail = exc.message + (f" {exc.hint}" if exc.hint else "")
                self.logger.warning("tts.test nieudany (%s): %s", exc.reason, exc.message)
                await self.hub.send_to(client, "tts.test.result", {"ok": False, "detail": detail, "latencyMs": latency})
                return
            latency = self._elapsed_ms(t0)
            await self.hub.send_to(
                client,
                "tts.test.result",
                {"ok": True, "detail": f"Synteza zakończona powodzeniem ({len(wav)} B WAV).", "latencyMs": latency},
            )
            await self._emit_state(companion_id, "speaking")
            line = Line(ja=text, gloss=text, emotion="neutral", intensity=0.5, motion=None)
            line_id = f"{turn_id}-0"
            await self.hub.broadcast("utterance.line", self._line_payload(turn_id, companion_id, line_id, 0, line))
            await self.hub.broadcast(
                "audio.line",
                {
                    "turnId": turn_id,
                    "companionId": companion_id,
                    "lineId": line_id,
                    "format": "wav",
                    "dataBase64": base64.b64encode(wav).decode("ascii"),
                },
            )
            await self.hub.broadcast("utterance.end", {"turnId": turn_id, "companionId": companion_id})
            await self._emit_state(companion_id, "idle")
            timing = self._fresh_timing()
            timing["t_first_line"] = latency
            timing["t_tts_first"] = latency
            timing["t_audio_sent"] = self._elapsed_ms(t0)
            self._record_latency(turn_id, companion_id, "tts-test", eff.llm_provider, eff.llm_model, t0, timing)
        except asyncio.CancelledError:
            self.logger.info("Tura %s (tts-test) anulowana", turn_id)
            raise
        except Exception:
            self.logger.exception("Błąd tury tts-test %s", turn_id)
            await self.hub.send_to(client, "tts.test.result", {"ok": False, "detail": "Nieoczekiwany błąd testu TTS."})
            with contextlib.suppress(Exception):
                await self._emit_state(companion_id, "idle")

    # -------------------------------------------------------------- interactions
    @staticmethod
    def _reaction_key(kind: str, zone: Any) -> str:
        if kind == "poke":
            z = zone if zone in {"head", "cheek", "body"} else "body"
            return f"poke_{z}"
        return kind

    async def handle_interaction(self, client: Client, payload: dict[str, Any]) -> None:
        kind = payload.get("kind")
        if kind not in _REACTION_KINDS:
            await self._error(client, "invalid_payload", "Pole 'kind' musi być jednym z: poke, pat, drag_start, drag_end.")
            return
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        pack = self.packs[cid]
        key = self._reaction_key(kind, payload.get("zone"))
        reaction = pack.reaction(key)
        if reaction is None:
            await self._error(client, "unknown_reaction", f"Paczka nie definiuje reakcji '{key}'.")
            return
        # Nie przerywamy aktywnej tury użytkownika ani innej reakcji — z jednym
        # wyjątkiem: ``pat`` (3 szybkie kliknięcia w głowę) ma pierwszeństwo nad
        # trwającą reakcją na pierwszego ``poke``, żeby głaskanie nie ginęło,
        # gdy pierwszy klik zdążył już rozpocząć odpowiedź.
        pat_preempts_react = kind == "pat" and self._turn_kind == "react"
        if self.is_turn_active() and not pat_preempts_react:
            self.logger.debug("Interakcja %s zignorowana – trwa tura %s", key, self._turn_kind)
            return
        now = self.clock()
        cd_key = (cid, key)
        cooldown_s = float(reaction.get("cooldown_s", 0.0))
        last_at = self._reaction_cooldown_until.get(cd_key)
        if last_at is not None and (now - last_at) < cooldown_s:
            if kind == "pat":
                await self.hub.broadcast(
                    "expression",
                    {"companionId": cid, "emotion": "annoyed", "intensity": 0.5, "motion": "turn_away"},
                )
            return
        variants = reaction.get("variants") or []
        if not variants:
            return
        last_variant = self._reaction_last_variant.get(cd_key)
        candidates = [i for i in range(len(variants)) if i != last_variant] if len(variants) > 1 else [0]
        choice = candidates[self._reaction_random.randrange(len(candidates))]
        eff = self.settings.effective(pack)
        line = normalize_line_dict(variants[choice], gloss_language=eff.bubble_language)
        if line is None:
            return
        if self.is_turn_active():
            # pat nadpisuje trwającą reakcję na poke (cooldown sprawdzony wyżej)
            self.logger.debug("Pat anuluje trwającą reakcję %s", self._turn_id)
            await self.cancel_current_turn()
        self._reaction_cooldown_until[cd_key] = now
        self._reaction_last_variant[cd_key] = choice
        turn_id = self._next_turn_id("react")
        self._spawn_turn("react", turn_id, self._static_turn(turn_id, "react", cid, [line]))

    async def handle_stage_ready(self, client: Client, payload: dict[str, Any]) -> None:
        cid = payload.get("companionId") or self.active_companion_id
        if not cid or cid != self.active_companion_id:
            return
        pack = self.packs.get(cid)
        if pack is None or not pack.greeting:
            return
        if self._greeted_for == cid:
            return
        if self.is_turn_active():
            self.logger.debug("stage.ready: pomijam powitanie – trwa tura")
            return
        eff = self.settings.effective(pack)
        line = normalize_line_dict(pack.greeting, gloss_language=eff.bubble_language)
        if line is None:
            return
        self._greeted_for = cid
        self.autonomy.notify_greeting_handled(cid)
        turn_id = self._next_turn_id("greet")
        self._spawn_turn("greet", turn_id, self._static_turn(turn_id, "greet", cid, [line]))

    async def start_autonomy_turn(self, trigger: str, lines: list[Line]) -> bool:
        """Uruchamia turę autonomii (wywoływane przez :class:`AutonomyManager`)."""
        cid = self.active_companion_id
        if not cid or cid not in self.packs:
            return False
        if self.is_turn_active():
            return False
        if not lines:
            return False
        turn_id = self._next_turn_id("auto")
        self._spawn_turn("auto", turn_id, self._static_turn(turn_id, "auto", cid, list(lines)))
        return True

    # ------------------------------------------------------------------- memory
    async def handle_memory_query(self, client: Client, payload: dict[str, Any]) -> None:
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        await self.hub.send_to(client, "memory.snapshot", self.memory.store(cid).get_snapshot())

    @staticmethod
    def _parse_entry_id(raw: Any) -> int | None:
        if isinstance(raw, bool):
            return None
        if isinstance(raw, int):
            return raw
        if isinstance(raw, str) and raw.strip().isdigit():
            return int(raw.strip())
        return None

    async def handle_memory_delete(self, client: Client, payload: dict[str, Any]) -> None:
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        kind = payload.get("kind")
        entry_id = self._parse_entry_id(payload.get("id"))
        if kind not in {"fact", "episode", "loop"}:
            await self._error(client, "invalid_payload", "Pole 'kind' musi być jednym z: fact, episode, loop.")
            return
        if entry_id is None:
            await self._error(client, "invalid_payload", "Pole 'id' musi być liczbą całkowitą.")
            return
        store = self.memory.store(cid)
        if not store.delete(kind, entry_id):
            await self._error(client, "memory_not_found", f"Nie znaleziono wpisu {kind} o id {entry_id}.")
            return
        await self.hub.broadcast("memory.snapshot", store.get_snapshot())

    async def handle_memory_edit(self, client: Client, payload: dict[str, Any]) -> None:
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        kind = payload.get("kind")
        entry_id = self._parse_entry_id(payload.get("id"))
        patch = payload.get("patch")
        if kind not in {"fact", "episode", "loop"}:
            await self._error(client, "invalid_payload", "Pole 'kind' musi być jednym z: fact, episode, loop.")
            return
        if entry_id is None:
            await self._error(client, "invalid_payload", "Pole 'id' musi być liczbą całkowitą.")
            return
        if not isinstance(patch, dict) or not patch:
            await self._error(client, "invalid_payload", "Pole 'patch' musi być niepustym obiektem.")
            return
        store = self.memory.store(cid)
        try:
            store.edit(kind, entry_id, patch)
        except KeyError:
            await self._error(client, "memory_not_found", f"Nie znaleziono wpisu {kind} o id {entry_id}.")
            return
        except ValueError as exc:
            await self._error(client, "invalid_payload", str(exc))
            return
        await self.hub.broadcast("memory.snapshot", store.get_snapshot())

    async def handle_memory_reset(self, client: Client, payload: dict[str, Any]) -> None:
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        scope = payload.get("scope")
        if scope not in {"state", "all"}:
            await self._error(client, "invalid_payload", "Pole 'scope' musi być 'state' albo 'all'.")
            return
        store = self.memory.store(cid)
        store.reset(scope)
        await self.hub.broadcast("memory.snapshot", store.get_snapshot())

    # ------------------------------------------------ memory v2 (M2-07)
    async def _consolidation_loop(self) -> None:
        tick_s = max(0.01, float(self.config.consolidation_tick_s))
        while True:
            await asyncio.sleep(tick_s)
            try:
                await self.run_due_consolidation()
            except asyncio.CancelledError:
                raise
            except Exception:  # pragma: no cover - defensywnie
                self.logger.exception("Błąd nocnej konsolidacji pamięci")

    async def run_due_consolidation(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Nocna konsolidacja pamięci (M2-07): raz na dobę po ``consolidation_hour``, dla wszystkich postaci."""
        local_now = now if now is not None else utc_now().astimezone()
        if local_now.tzinfo is None:
            local_now = local_now.astimezone()
        if local_now.hour < int(self.config.consolidation_hour):
            return []
        today = local_now.date().isoformat()
        reports: list[dict[str, Any]] = []
        for cid in sorted(self.packs):
            store = self.memory.store(cid)
            last = store.get_meta().get("lastConsolidation")
            if isinstance(last, str) and last[:10] == today:
                continue
            report = await asyncio.to_thread(store.consolidate, local_now)
            entry = {"ts": utc_now_iso(), "companionId": cid, "source": "nightly", "report": report}
            append_jsonl(self.config.logs_dir / "consolidation.jsonl", entry)
            self.logger.info("Nocna konsolidacja pamięci %s: %s", cid, report["remaining"])
            await self.hub.broadcast(
                "memory.consolidated",
                {"companionId": cid, "source": "nightly", "report": report, "at": entry["ts"]},
            )
            await self.hub.broadcast("memory.snapshot", store.get_snapshot())
            reports.append({"companionId": cid, **report})
        return reports

    async def handle_memory_consolidate(self, client: Client, payload: dict[str, Any]) -> None:
        cid = await self._require_companion_id(client, payload)
        if cid is None:
            return
        store = self.memory.store(cid)
        try:
            report = await asyncio.to_thread(store.consolidate)
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Konsolidacja pamięci nieudana: %s", exc.__class__.__name__)
            await self._error(client, "memory_consolidate_failed", "Nie udało się skonsolidować pamięci.")
            return
        entry = {"ts": utc_now_iso(), "companionId": cid, "source": "manual", "report": report}
        append_jsonl(self.config.logs_dir / "consolidation.jsonl", entry)
        self.logger.info("Ręczna konsolidacja pamięci %s: %s", cid, report["remaining"])
        await self.hub.broadcast("memory.snapshot", store.get_snapshot())
        await self.hub.send_to(
            client,
            "memory.consolidated.result",
            {
                "ok": True,
                "kind": "memory.consolidated",
                "companionId": cid,
                "source": "manual",
                "report": report,
                "at": entry["ts"],
            },
        )

    # ------------------------------------------- diagnostics & backups (M3-07/08)
    def _companion_list(self) -> list[dict[str, str]]:
        return [{"id": cid, "name": pack.name} for cid, pack in sorted(self.packs.items())]

    def _build_diagnostics(self) -> dict[str, Any]:
        return collect_diagnostics(
            self.config,
            health=self.health,
            companions=self._companion_list(),
            memory_manager=self.memory,
            started_at=self._started_at,
        )

    async def handle_diagnostics_get(self, client: Client, payload: dict[str, Any]) -> None:
        try:
            data = self._build_diagnostics()
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("diagnostics.get nieudany: %s", exc.__class__.__name__)
            await self._error(client, "diagnostics_error", "Nie udało się zebrać diagnostyki.")
            return
        await self.hub.send_to(client, "diagnostics.result", data)

    async def handle_diagnostics_export_logs(self, client: Client, payload: dict[str, Any]) -> None:
        try:
            result = export_logs(self.config)
        except ValueError as exc:
            await self.hub.send_to(client, "diagnostics.export.result", {"ok": False, "kind": "logs", "detail": str(exc)})
            return
        except Exception as exc:
            self.logger.warning("Eksport logów nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "diagnostics.export.result",
                {"ok": False, "kind": "logs", "detail": "Nie udało się wyeksportować logów."},
            )
            return
        self.logger.info(
            "Wyeksportowano logi: %s (%d B, redakcje: %d)", result["file"], result["sizeBytes"], result["redactions"]
        )
        await self.hub.send_to(client, "diagnostics.export.result", result)

    async def handle_memory_backup(self, client: Client, payload: dict[str, Any]) -> None:
        ids = [cid for cid in sorted(self.packs) if cid]
        try:
            result = export_memory_backup(self.config, self.memory, ids)
        except ValueError as exc:
            await self.hub.send_to(client, "backup.result", {"ok": False, "kind": "backup", "detail": str(exc)})
            return
        except Exception as exc:
            self.logger.warning("Backup pamięci nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "backup.result",
                {"ok": False, "kind": "backup", "detail": "Nie udało się zapisać backupu pamięci."},
            )
            return
        self.logger.info("Backup pamięci: %s (%d B)", result["file"], result["sizeBytes"])
        await self.hub.send_to(client, "backup.result", result)

    async def handle_memory_import(self, client: Client, payload: dict[str, Any]) -> None:
        file = payload.get("file")
        if not isinstance(file, str) or not file.strip():
            await self.hub.send_to(
                client,
                "backup.import.result",
                {"ok": False, "kind": "import", "detail": "Podaj nazwę pliku backupu (pole 'file')."},
            )
            return
        try:
            result = import_memory_backup(self.config, self.memory, file, valid_ids=set(self.packs))
        except ValueError as exc:
            await self.hub.send_to(
                client, "backup.import.result", {"ok": False, "kind": "import", "file": file, "detail": str(exc)}
            )
            return
        except Exception as exc:
            self.logger.warning("Import pamięci nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "backup.import.result",
                {"ok": False, "kind": "import", "file": file, "detail": "Nie udało się zaimportować pamięci."},
            )
            return
        self.logger.info("Zaimportowano pamięć: %s (%s)", result["file"], ", ".join(sorted(result["imported"])))
        for cid in result["imported"]:
            await self.hub.broadcast("memory.snapshot", self.memory.store(cid).get_snapshot())
        await self.hub.send_to(client, "backup.import.result", result)

    # ------------------------------------------------- packs import/export (M3-01)
    def _existing_pack_ids(self) -> set[str]:
        packs_dir = self.config.packs_dir
        if not packs_dir.is_dir():
            return set()
        return {
            entry.name
            for entry in packs_dir.iterdir()
            if entry.is_dir() and not entry.name.startswith(".") and (entry / "pack.yaml").is_file()
        }

    async def handle_packs_list(self, client: Client, payload: dict[str, Any]) -> None:
        await self.hub.send_to(
            client,
            "packs.list.result",
            {"ok": True, "packs": pack_summary(self.config, self.packs), "exportsDir": "exports/packs"},
        )

    async def handle_pack_export(self, client: Client, payload: dict[str, Any]) -> None:
        cid = payload.get("companionId")
        if not isinstance(cid, str) or not cid.strip():
            cid = self.active_companion_id or ""
        try:
            result = export_pack(self.config, self.packs, cid)
        except PackTransferError as exc:
            await self.hub.send_to(
                client, "pack.export.result", {"ok": False, "companionId": cid, "detail": str(exc), "code": exc.code}
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Eksport paczki nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client, "pack.export.result", {"ok": False, "companionId": cid, "detail": "Nie udało się wyeksportować paczki."}
            )
            return
        self.logger.info(
            "Wyeksportowano paczkę %s: %s (%d B, prywatny głos usunięty: %s)",
            cid,
            result["file"],
            result["sizeBytes"],
            result["privateVoiceStripped"],
        )
        await self.hub.send_to(client, "pack.export.result", result)

    @staticmethod
    def _decode_pack_payload(payload: dict[str, Any]) -> tuple[bytes, str]:
        raw_b64 = payload.get("dataBase64")
        if not isinstance(raw_b64, str) or not raw_b64.strip():
            raise PackTransferError("Brak pliku paczki (pole 'dataBase64').", code="pack_empty")
        try:
            data = base64.b64decode(raw_b64, validate=True)
        except Exception as exc:
            raise PackTransferError("Plik paczki nie jest poprawnym base64.", code="pack_invalid") from exc
        name = payload.get("fileName")
        return data, (name.strip() if isinstance(name, str) else "")

    def _pack_existing_ids(self) -> set[str]:
        return self._existing_pack_ids() | set(self.packs)

    async def handle_pack_inspect(self, client: Client, payload: dict[str, Any]) -> None:
        try:
            data, filename = self._decode_pack_payload(payload)
            preview = inspect_pack_zip(
                self.config, data, filename=filename, existing_ids=self._pack_existing_ids()
            )
        except PackTransferError as exc:
            await self.hub.send_to(
                client,
                "pack.inspect.result",
                {"ok": False, "kind": "pack_inspect", "detail": str(exc), "code": exc.code, "problems": exc.problems},
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Podgląd paczki nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client, "pack.inspect.result", {"ok": False, "kind": "pack_inspect", "detail": "Nie udało się odczytać paczki."}
            )
            return
        await self.hub.send_to(client, "pack.inspect.result", preview)

    async def handle_pack_import(self, client: Client, payload: dict[str, Any]) -> None:
        overwrite = bool(payload.get("overwrite"))
        try:
            data, filename = self._decode_pack_payload(payload)
            result = install_pack_zip(
                self.config,
                data,
                filename=filename,
                overwrite=overwrite,
                existing_ids=self._pack_existing_ids(),
            )
        except PackTransferError as exc:
            await self.hub.send_to(
                client,
                "pack.import.result",
                {
                    "ok": False,
                    "kind": "pack_import",
                    "detail": str(exc),
                    "code": exc.code,
                    "needsOverwrite": exc.needs_overwrite,
                    "problems": exc.problems,
                },
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Import paczki nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client, "pack.import.result", {"ok": False, "kind": "pack_import", "detail": "Nie udało się zaimportować paczki."}
            )
            return
        self.packs, self.pack_problems = load_packs(self.config.packs_dir)
        if self.active_companion_id not in self.packs:
            self.active_companion_id = sorted(self.packs)[0] if self.packs else None
            self.settings.set_active_companion_id(self.active_companion_id)
        self.logger.info("Zaimportowano paczkę: %s (%s)", result["id"], result["name"])
        await self.hub.broadcast("snapshot", self.build_snapshot())
        await self.hub.send_to(client, "pack.import.result", result)

    async def handle_pack_create(self, client: Client, payload: dict[str, Any]) -> None:
        """Kreator postaci: generuje nową paczkę z pól formularza (M3-10)."""
        overwrite = bool(payload.get("overwrite"))
        try:
            result = create_pack(
                self.config,
                payload,
                overwrite=overwrite,
                existing_ids=self._pack_existing_ids(),
            )
        except PackTransferError as exc:
            await self.hub.send_to(
                client,
                "pack.create.result",
                {
                    "ok": False,
                    "kind": "pack_create",
                    "detail": str(exc),
                    "code": exc.code,
                    "needsOverwrite": exc.needs_overwrite,
                    "problems": exc.problems,
                },
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Kreator postaci: nieudany zapis (%s)", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "pack.create.result",
                {"ok": False, "kind": "pack_create", "detail": "Nie udało się utworzyć postaci."},
            )
            return
        self.packs, self.pack_problems = load_packs(self.config.packs_dir)
        if self.active_companion_id not in self.packs:
            self.active_companion_id = sorted(self.packs)[0] if self.packs else None
            self.settings.set_active_companion_id(self.active_companion_id)
        self.logger.info("Utworzono postać: %s (%s)", result["id"], result["name"])
        await self.hub.broadcast("snapshot", self.build_snapshot())
        await self.hub.send_to(client, "pack.create.result", result)

    # ------------------------------------------------- persona editor (M3-02)
    def _require_pack_payload(self, payload: dict[str, Any]) -> tuple[Pack | None, dict[str, Any] | None]:
        cid = payload.get("companionId") or self.active_companion_id
        if not isinstance(cid, str) or cid not in self.packs:
            return None, {"ok": False, "detail": f"Nieznana postać: {cid!r}.", "code": "persona_not_found"}
        return self.packs[cid], None

    async def handle_persona_get(self, client: Client, payload: dict[str, Any]) -> None:
        pack, err = self._require_pack_payload(payload)
        if pack is None:
            await self.hub.send_to(client, "persona.result", err)
            return
        await self.hub.send_to(client, "persona.result", read_persona_draft(pack))

    async def handle_persona_preview(self, client: Client, payload: dict[str, Any]) -> None:
        pack, err = self._require_pack_payload(payload)
        if pack is None:
            await self.hub.send_to(client, "persona.preview.result", err)
            return
        draft, problems = normalize_draft(payload, pack, strict_persona=False)
        if problems:
            await self.hub.send_to(
                client,
                "persona.preview.result",
                {"ok": False, "kind": "persona_preview", "detail": "Popraw błędy: " + problems[0], "problems": problems},
            )
            return
        eff = self.settings.effective(pack)
        test_raw = payload.get("testText")
        test_text = test_raw if isinstance(test_raw, str) and test_raw.strip() else DEFAULT_TEST_TEXT
        try:
            state = self.memory.store(pack.id).get_state()
            result = preview_prompt(pack, eff, draft, test_text=test_text.strip()[:500], state=state)
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Podgląd promptu nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client, "persona.preview.result", {"ok": False, "kind": "persona_preview", "detail": "Nie udało się zbudować promptu."}
            )
            return
        await self.hub.send_to(client, "persona.preview.result", result)

    async def handle_persona_test(self, client: Client, payload: dict[str, Any]) -> None:
        pack, err = self._require_pack_payload(payload)
        if pack is None:
            await self.hub.send_to(client, "persona.test.result", err)
            return
        draft, problems = normalize_draft(payload, pack, strict_persona=False)
        if problems:
            await self.hub.send_to(
                client,
                "persona.test.result",
                {"ok": False, "kind": "persona_test", "detail": "Popraw błędy: " + problems[0], "problems": problems},
            )
            return
        test_raw = payload.get("testText")
        test_text = (test_raw if isinstance(test_raw, str) and test_raw.strip() else DEFAULT_TEST_TEXT).strip()[:500]
        eff = self.settings.effective(pack)
        try:
            state = self.memory.store(pack.id).get_state()
        except Exception:
            state = {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}
        temp_pack = pack_with_draft(pack, draft)
        messages = build_chat_messages(
            temp_pack,
            eff,
            state,
            {"facts": [], "episodes": [], "loops": []},
            [],
            test_text,
            {"time": current_time_context(), "active_app": None},
        )
        parser = LineStreamParser(gloss_language=eff.bubble_language, max_lines=eff.llm_max_lines)
        provider = self.llm.get(eff.llm_provider)
        timeout_s = max(5.0, min(eff.llm_timeout_s, 45.0))
        opts = ChatOptions(
            temperature=eff.llm_temperature,
            max_tokens=_CHAT_MAX_TOKENS,
            timeout=timeout_s,
            companion_id=pack.id,
            session_id="persona-test",
        )
        t0 = time.perf_counter()
        raw = ""
        error_result: dict[str, Any] | None = None
        try:
            async def _consume() -> None:
                nonlocal raw
                async for chunk in provider.stream(messages, eff.llm_model, opts):
                    raw += chunk

            await asyncio.wait_for(_consume(), timeout=timeout_s)
        except asyncio.TimeoutError:
            error_result = {"ok": False, "kind": "persona_test", "detail": f"Test promptu przekroczył limit czasu ({timeout_s:.0f} s)."}
        except LLMError as exc:
            error_result = {"ok": False, "kind": "persona_test", "detail": exc.display, "code": exc.code}
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("persona.test nieudany: %s", exc.__class__.__name__)
            error_result = {"ok": False, "kind": "persona_test", "detail": "Nie udało się przetestować promptu."}
        if error_result is not None:
            await self.hub.send_to(client, "persona.test.result", error_result)
            return
        lines_out: list[Line] = []
        for line in parser.feed(raw):
            lines_out.append(line)
        for line in parser.finish():
            lines_out.append(line)
        latency = int((time.perf_counter() - t0) * 1000)
        await self.hub.send_to(
            client,
            "persona.test.result",
            {
                "ok": True,
                "kind": "persona_test",
                "companionId": pack.id,
                "provider": eff.llm_provider,
                "model": eff.llm_model,
                "userText": test_text,
                "lines": [line.to_payload() for line in lines_out],
                "jsonOk": is_strict_json_lines(raw),
                "raw": raw[:4000],
                "latencyMs": latency,
                "systemChars": len(messages[0]["content"]) if messages else 0,
            },
        )

    async def handle_persona_save(self, client: Client, payload: dict[str, Any]) -> None:
        pack, err = self._require_pack_payload(payload)
        if pack is None:
            await self.hub.send_to(client, "persona.save.result", err)
            return
        cid = pack.id
        try:
            result = save_persona(self.config, self.packs, cid, payload)
        except PersonaEditorError as exc:
            await self.hub.send_to(
                client,
                "persona.save.result",
                {"ok": False, "kind": "persona_save", "detail": str(exc), "code": exc.code, "problems": exc.problems},
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Zapis persony nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client, "persona.save.result", {"ok": False, "kind": "persona_save", "detail": "Nie udało się zapisać persony."}
            )
            return
        self.packs, self.pack_problems = load_packs(self.config.packs_dir)
        self.logger.info(
            "Zapisano personę %s: %d znaków, %d przykładów (backup: %s)",
            cid,
            result["personaChars"],
            result["examplesCount"],
            result["backup"],
        )
        await self.hub.broadcast("snapshot", self.build_snapshot())
        await self.hub.send_to(client, "persona.save.result", result)

    # ------------------------------------------------- avatar inspector (M3-03)
    async def handle_avatar_models(self, client: Client, payload: dict[str, Any]) -> None:
        try:
            result = load_avatar_catalog(self.config.repo_root)
        except AvatarCatalogError as exc:
            await self.hub.send_to(
                client,
                "avatar.models.result",
                {"ok": False, "kind": "avatar.models", "detail": str(exc), "code": "avatar_catalog_invalid"},
            )
            return
        await self.hub.send_to(client, "avatar.models.result", result)

    # ---------------------------------------------------- voice wizard (M3-04)
    DEFAULT_VOICE_TEST_TEXT = "こんにちは、ちゃんと聞こえてる？"

    async def handle_voice_prepare(self, client: Client, payload: dict[str, Any]) -> None:
        raw = payload.get("audioBase64")
        if not isinstance(raw, str) or not raw.strip():
            await self.hub.send_to(
                client,
                "voice.prepare.result",
                {"ok": False, "kind": "voice_prepare", "detail": "Brak pliku audio (pole 'audioBase64').", "code": "voice_empty"},
            )
            return
        try:
            audio = base64.b64decode(raw, validate=True)
        except Exception:
            await self.hub.send_to(
                client,
                "voice.prepare.result",
                {"ok": False, "kind": "voice_prepare", "detail": "Plik audio nie jest poprawnym base64.", "code": "voice_invalid"},
            )
            return
        filename = payload.get("fileName") if isinstance(payload.get("fileName"), str) else "clip"
        try:
            result = await asyncio.to_thread(prepare_clip, self.config, audio, filename=filename)
        except VoiceWizardError as exc:
            await self.hub.send_to(
                client,
                "voice.prepare.result",
                {"ok": False, "kind": "voice_prepare", "detail": str(exc), "code": exc.code, "hint": exc.hint},
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("voice.prepare nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "voice.prepare.result",
                {"ok": False, "kind": "voice_prepare", "detail": "Nie udało się przetworzyć klipu audio."},
            )
            return
        transcript = ""
        detected_lang = ""
        asr_error: str | None = None
        lang_pref = payload.get("language") if payload.get("language") in {"auto", "ja", "pl", "en"} else "auto"
        try:
            draft_wav = (self.config.data_dir / "voice-drafts" / result["draftId"] / "ref.wav").read_bytes()
            transcript, detected_lang = await self.asr.transcribe(draft_wav, lang_pref)
        except ASRError as exc:
            asr_error = exc.message
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("ASR w kreatorze głosu nieudany: %s", exc.__class__.__name__)
            asr_error = "Nie udało się rozpoznać mowy."
        if asr_error:
            result["warnings"] = list(result.get("warnings") or []) + [
                "Nie udało się automatycznie rozpoznać mowy — wpisz transkrypt ręcznie."
            ]
        result.update({"transcript": transcript.strip(), "transcriptLang": detected_lang, "asrError": asr_error})
        self.logger.info(
            "Kreator głosu: szkic %s (%.1f s, RMS %.1f dBFS, transkrypt %d znaków, ASR: %s)",
            result["draftId"],
            result["durationS"],
            result["rmsDb"],
            len(result["transcript"]),
            asr_error or "ok",
        )
        await self.hub.send_to(client, "voice.prepare.result", result)

    async def handle_voice_test(self, client: Client, payload: dict[str, Any]) -> None:
        cid, err = self._resolve_companion_id(payload)
        if err is not None:
            await self.hub.send_to(
                client, "voice.test.result", {"ok": False, "kind": "voice_test", "detail": err[1], "code": err[0]}
            )
            return
        assert cid is not None
        pack = self.packs[cid]
        draft_id = payload.get("draftId")
        try:
            draft = get_draft(self.config, draft_id)
            raw_transcript = payload.get("transcript")
            if not isinstance(raw_transcript, str) or not raw_transcript.strip():
                raw_transcript = draft["meta"].get("transcript") if isinstance(draft["meta"].get("transcript"), str) else ""
            transcript = validate_transcript(raw_transcript)
        except VoiceWizardError as exc:
            await self.hub.send_to(
                client,
                "voice.test.result",
                {"ok": False, "kind": "voice_test", "detail": str(exc), "code": exc.code},
            )
            return
        eff = self.settings.effective(pack)
        raw_engine = payload.get("engine")
        engine = raw_engine.strip().lower() if isinstance(raw_engine, str) and raw_engine.strip() else str(eff.voice.get("engine") or "qwen3-tts")
        if engine not in {"qwen3-tts", "voxcpm2"}:
            await self.hub.send_to(
                client,
                "voice.test.result",
                {"ok": False, "kind": "voice_test", "detail": f"Nieznany silnik głosu: {engine!r}.", "code": "voice_invalid_engine"},
            )
            return
        raw_text = payload.get("text")
        text = (raw_text.strip() if isinstance(raw_text, str) and raw_text.strip() else self.DEFAULT_VOICE_TEST_TEXT)[:200]
        voice = {
            **eff.voice,
            "profile": f"draft-{draft['draftId']}",
            "engine": engine,
            "mode": "clone",
            "refAudio": str(draft["wavPath"]),
            "refText": transcript,
        }
        t0 = time.perf_counter()
        error_result: dict[str, Any] | None = None
        wav: bytes | None = None
        try:
            wav = await self.tts.synthesize(text, voice)
        except TTSError as exc:
            error_result = {
                "ok": False,
                "kind": "voice_test",
                "detail": exc.message,
                "hint": exc.hint,
                "code": exc.reason,
            }
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("voice.test nieudany: %s", exc.__class__.__name__)
            error_result = {"ok": False, "kind": "voice_test", "detail": "Nie udało się zsyntetyzować próbki głosu."}
        if error_result is not None:
            await self.hub.send_to(client, "voice.test.result", error_result)
            return
        latency = int((time.perf_counter() - t0) * 1000)
        sample_rate, channels, pcm = parse_wav_pcm(wav or b"")
        audio_seconds = len(pcm) / float(sample_rate * channels * 2) if sample_rate else 0.0
        self.logger.info(
            "Kreator głosu: test syntezy %s (%s) — %d ms, %.2f s audio", draft["draftId"], engine, latency, audio_seconds
        )
        await self.hub.send_to(
            client,
            "voice.test.result",
            {
                "ok": True,
                "kind": "voice_test",
                "companionId": cid,
                "draftId": draft["draftId"],
                "engine": engine,
                "text": text,
                "latencyMs": latency,
                "sampleRate": sample_rate,
                "audioSeconds": round(audio_seconds, 2),
                "sizeBytes": len(wav or b""),
                "wavBase64": base64.b64encode(wav or b"").decode("ascii"),
            },
        )

    async def handle_voice_save(self, client: Client, payload: dict[str, Any]) -> None:
        cid, err = self._resolve_companion_id(payload)
        if err is not None:
            await self.hub.send_to(
                client, "voice.save.result", {"ok": False, "kind": "voice_save", "detail": err[1], "code": err[0]}
            )
            return
        assert cid is not None
        pack = self.packs[cid]
        try:
            saved = save_voice_profile(self.config, cid, payload)
        except VoiceWizardError as exc:
            await self.hub.send_to(
                client,
                "voice.save.result",
                {"ok": False, "kind": "voice_save", "companionId": cid, "detail": str(exc), "code": exc.code},
            )
            return
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("voice.save nieudany: %s", exc.__class__.__name__)
            await self.hub.send_to(
                client,
                "voice.save.result",
                {"ok": False, "kind": "voice_save", "companionId": cid, "detail": "Nie udało się zapisać profilu głosu."},
            )
            return
        eff = self.settings.effective(pack)
        applied = False
        warnings = list(saved.pop("warnings", []) or [])
        try:
            self.settings.update_companion(
                cid,
                {
                    "voice": {
                        "profile": saved["id"],
                        "engine": saved["engine"],
                        "mode": "clone",
                        "placeholderVoice": eff.voice.get("placeholderVoice") or "Ono_Anna",
                        "refAudio": saved["refAudio"],
                        "refText": saved["refText"],
                    }
                },
            )
            applied = True
        except SettingsError as exc:  # pragma: no cover - defensywnie
            warnings.append(f"Profil zapisany, ale nie udało się zastosować ustawień: {exc}")
        self.logger.info(
            "Zapisano profil głosu %s dla %s (silnik %s, %.1f s, zastosowany: %s)",
            saved["id"],
            cid,
            saved["engine"],
            float(saved.get("durationS") or 0.0),
            applied,
        )
        await self.hub.broadcast("snapshot", self.build_snapshot())
        await self.hub.send_to(
            client,
            "voice.save.result",
            {
                "ok": True,
                "kind": "voice_save",
                "companionId": cid,
                "profile": saved["profile"],
                "applied": applied,
                "warnings": warnings,
            },
        )

    # ----------------------------------------------------- context / autonomy
    async def handle_context_update(self, client: Client, payload: dict[str, Any]) -> None:
        idle_raw = payload.get("idleSeconds", 0)
        try:
            idle = max(0.0, float(idle_raw)) if not isinstance(idle_raw, bool) else 0.0
        except (TypeError, ValueError):
            idle = 0.0
        active_app = payload.get("activeApp")
        self.context["idleSeconds"] = idle
        self.context["activeApp"] = active_app if isinstance(active_app, str) and active_app.strip() else None
        title = payload.get("activeTitle")
        self.context["activeTitle"] = title if isinstance(title, str) else None
        self.context["music"] = payload.get("music") if isinstance(payload.get("music"), (str, dict)) else None
        self.context["updatedAt"] = utc_now_iso()
        self.autonomy.on_context(payload)

    async def handle_autonomy_dnd(self, client: Client, payload: dict[str, Any]) -> None:
        minutes = payload.get("minutes")
        if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or minutes < 0 or minutes > 10080:
            await self._error(client, "invalid_payload", "Pole 'minutes' musi być liczbą z zakresu 0..10080.")
            return
        self.autonomy.set_dnd(float(minutes))
        await self.hub.broadcast("snapshot", self.build_snapshot())

    async def handle_autonomy_mute(self, client: Client, payload: dict[str, Any]) -> None:
        muted = payload.get("muted")
        if not isinstance(muted, bool):
            await self._error(client, "invalid_payload", "Pole 'muted' musi być wartością true/false.")
            return
        self.autonomy.set_muted(muted)
        await self.hub.broadcast("snapshot", self.build_snapshot())

    async def handle_playback(self, client: Client, payload: dict[str, Any]) -> None:
        self.logger.debug("playback: %s", payload.get("event"))
