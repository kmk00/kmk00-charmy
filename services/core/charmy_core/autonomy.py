"""Autonomia: pętla w tle, triggery, budżety, DND/mute i dyrektor LLM.

Domyślna cisza: dyrektor (LLM) dostaje krótki kontekst i zwraca
``{"speak": false, "reason": "..."}`` albo ``{"speak": true, "lines": [...]}``.
Każda decyzja trafia do ``data/logs/autonomy.jsonl`` i jest broadcastowana jako
``autonomy.decision``.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, TYPE_CHECKING

from .character_state import mood_for_lines
from .config import Config
from .llm import ChatOptions, LLMError
from .parser import Line, normalize_line_dict, parse_json_loose, parse_line_dicts
from .prompts import build_director_messages
from .util import append_jsonl, utc_now_iso

if TYPE_CHECKING:  # pragma: no cover
    from .orchestrator import Orchestrator

logger = logging.getLogger("charmy.autonomy")

#: Cooldowny triggerów (sekundy) – zgodnie z PROJECT §12.1.
COOLDOWN_RETURN_S = 2700.0
COOLDOWN_IDLE_S = 1500.0
COOLDOWN_ACTIVE_APP_S = 900.0
LATE_NIGHT_START_MIN = 30  # 00:30
LATE_NIGHT_END_MIN = 5 * 60  # 05:00

#: M2-08: tryby skupienia (globalne ustawienie ``autonomy.focusMode``).
FOCUS_MODES = ("off", "work", "study", "relax")
#: Dozwolone triggery w trybie skupienia (None = bez zmian).
FOCUS_TRIGGERS: dict[str, set[str] | None] = {
    "work": {"open_loop", "return"},
    "study": {"open_loop", "return", "late_night"},
    "relax": None,
}
#: Instrukcja trybu skupienia dokładana do promptu dyrektora.
FOCUS_PROMPTS: dict[str, str] = {
    "work": "Focus mode WORK — the user is working: be very brief (1 short line), no small talk, no nagging; speak only if it is truly helpful or a due loop really matters.",
    "study": "Focus mode STUDY — the user is studying: keep it short and encouraging, no distractions.",
    "relax": "Focus mode RELAX — the user is relaxing: warm, playful tone is welcome and you may be a bit more talkative.",
}
RELAX_IDLE_BONUS = 0.15
#: Nie odzywaj się z triggera ``idle``, jeśli użytkownik pisał w ciągu ostatnich 7 minut.
IDLE_AFTER_TURN_S = 420.0
HISTORY_LIMIT = 12
HISTORY_PROMPT_LIMIT = 6
HISTORY_SNAPSHOT_LIMIT = 8


@dataclass
class DirectorDecision:
    """Wynik decyzji dyrektora autonomii."""

    speak: bool
    reason: str
    lines: list[Line] = field(default_factory=list)


def _parse_decision(text: str, gloss_language: str) -> DirectorDecision:
    try:
        data = parse_json_loose(text)
    except ValueError:
        return DirectorDecision(False, "parse_error", [])
    if not isinstance(data, dict):
        return DirectorDecision(False, "parse_error", [])
    speak = data.get("speak") is True or data.get("speak") == "true"
    reason = str(data.get("reason") or "").strip()[:240]
    lines: list[Line] = []
    if speak:
        raw_lines = data.get("lines")
        if isinstance(raw_lines, list):
            lines = parse_line_dicts(raw_lines, gloss_language=gloss_language, max_lines=2)
        elif "ja" in data:
            single = normalize_line_dict(data, gloss_language=gloss_language)
            if single is not None:
                lines = [single]
    if speak and not lines:
        return DirectorDecision(False, reason or "no_lines", [])
    if not speak:
        return DirectorDecision(False, reason or "silent", [])
    return DirectorDecision(True, reason or "speak", lines)


class AutonomyManager:
    """Pętla autonomii z wstrzykiwanym zegarem/losowością (testowalna)."""

    def __init__(
        self,
        orchestrator: "Orchestrator",
        config: Config,
        *,
        clock: Callable[[], float] | None = None,
        random_fn: Callable[[], float] | None = None,
    ):
        self.orch = orchestrator
        self.config = config
        self.enabled = not config.autonomy_disable
        self.clock: Callable[[], float] = clock or time.time
        self.random: Callable[[], float] = random_fn or random.random
        self.logger = logger
        self.log_path = config.logs_dir / "autonomy.jsonl"

        self.muted = False
        self.dnd_until: float | None = None
        self.context: dict[str, Any] = {
            "idleSeconds": 0.0,
            "activeApp": None,
            "activeTitle": None,
            "music": None,
        }
        self._was_long_idle = False
        self._pending_return = False
        self._pending_app: str | None = None
        self._startup_done = False
        self._start_clock = self.clock()
        self._late_night_done: str | None = None
        self._open_loop_done: str | None = None
        self._greeting_handled: set[str] = set()
        self._last_trigger_at: dict[str, float] = {}
        self._speak_times: list[float] = []
        self._recent_lines: list[str] = []
        self._task: asyncio.Task | None = None
        self._history: list[dict[str, Any]] = []
        self._load_history()

    # ------------------------------------------------------------- lifecycle
    async def start(self) -> None:
        if not self.enabled:
            self.logger.info("Autonomia wyłączona (CHARMY_AUTONOMY_DISABLE)")
            return
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="autonomy-loop")

    async def stop(self) -> None:
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(BaseException):
                await task

    async def _run(self) -> None:
        tick_s = self.config.autonomy_tick_s
        while True:
            await asyncio.sleep(tick_s)
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                self.logger.exception("Błąd w pętli autonomii")

    # --------------------------------------------------------------- control
    def notify_greeting_handled(self, companion_id: str) -> None:
        """Powitanie z ``stage.ready`` wygrywa ze startup triggerem (bez dubli)."""
        self._greeting_handled.add(companion_id)

    def on_companion_activated(self, companion_id: str) -> None:
        """Nowa aktywacja – powitanie może znowu zadziałać, startup zostaje raz na proces."""
        self._greeting_handled.discard(companion_id)
        self._pending_return = False
        self._pending_app = None

    def set_dnd(self, minutes: float) -> None:
        if minutes <= 0:
            self.dnd_until = None
            return
        self.dnd_until = self.clock() + float(minutes) * 60.0

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)

    # ------------------------------------------------- historia decyzji (M2-08)
    def _load_history(self) -> None:
        """Wczytuje ostatnie decyzje z ``autonomy.jsonl`` (dyrektor z historią decyzji)."""
        try:
            if not self.log_path.is_file():
                self._history = []
                return
            entries: list[dict[str, Any]] = []
            for line in self.log_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                except ValueError:
                    continue
                if isinstance(raw, dict) and raw.get("trigger"):
                    entries.append(
                        {
                            "ts": str(raw.get("ts") or ""),
                            "companionId": str(raw.get("companionId") or ""),
                            "trigger": str(raw.get("trigger")),
                            "speak": bool(raw.get("speak")),
                            "reason": str(raw.get("reason") or ""),
                        }
                    )
            self._history = entries[-HISTORY_LIMIT:]
        except Exception:  # pragma: no cover - uszkodzony plik logu nie może psuć autonomii
            self._history = []

    def focus_mode(self) -> str:
        """Aktualny tryb skupienia z ustawień globalnych (``off``/``work``/``study``/``relax``)."""
        try:
            raw = str((self.orch.settings.global_values.get("autonomy") or {}).get("focusMode") or "off")
        except Exception:
            return "off"
        return raw if raw in FOCUS_MODES else "off"

    def _prompt_history(self, now: float) -> list[dict[str, Any]]:
        """Ostatnie decyzje w formacie dla promptu dyrektora (z wiekiem w minutach)."""
        out: list[dict[str, Any]] = []
        for entry in self._history[-HISTORY_PROMPT_LIMIT:]:
            minutes_ago: float | None = None
            try:
                dt = datetime.fromisoformat(str(entry.get("ts") or "").replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                minutes_ago = max(0.0, round((now - dt.timestamp()) / 60.0, 1))
            except ValueError:
                minutes_ago = None
            out.append(
                {
                    "minutesAgo": minutes_ago,
                    "trigger": entry.get("trigger", ""),
                    "speak": bool(entry.get("speak")),
                    "reason": entry.get("reason", ""),
                }
            )
        return out

    def snapshot(self) -> dict[str, Any]:
        dnd_iso: str | None = None
        if self.dnd_until is not None and self.clock() < self.dnd_until:
            dnd_iso = datetime.fromtimestamp(self.dnd_until, tz=timezone.utc).isoformat(timespec="seconds")
        return {
            "dndUntil": dnd_iso,
            "muted": self.muted,
            "focusMode": self.focus_mode(),
            "history": [
                {
                    "at": entry.get("ts"),
                    "companionId": entry.get("companionId"),
                    "trigger": entry.get("trigger"),
                    "speak": bool(entry.get("speak")),
                    "reason": entry.get("reason"),
                }
                for entry in reversed(self._history[-HISTORY_SNAPSHOT_LIMIT:])
            ],
        }

    def on_context(self, payload: dict[str, Any]) -> None:
        """Aktualizuje kontekst z ``context.update`` i uzbraja triggery return/active_app."""
        try:
            idle = max(0.0, float(payload.get("idleSeconds", 0) or 0))
        except (TypeError, ValueError):
            idle = 0.0
        return_threshold = float(self.orch.settings.global_values["autonomy"].get("returnThresholdS", 1800))
        prev_idle = float(self.context.get("idleSeconds") or 0.0)
        if idle > return_threshold:
            self._was_long_idle = True
        if idle <= 120.0:
            if prev_idle >= return_threshold or self._was_long_idle:
                self._pending_return = True
            self._was_long_idle = False
        elif idle <= return_threshold:
            # użytkownik wrócił, ale jeszcze nie ma pełnego resetu – nie uzbrajaj
            pass
        self.context["idleSeconds"] = idle

        prev_app = self.context.get("activeApp")
        new_app = payload.get("activeApp")
        if new_app is not None and not isinstance(new_app, str):
            new_app = str(new_app)
        if isinstance(new_app, str) and not new_app.strip():
            new_app = None
        self.context["activeApp"] = new_app
        if new_app and (prev_app or "").lower() != new_app.lower():
            self._pending_app = new_app
        title = payload.get("activeTitle")
        self.context["activeTitle"] = title if isinstance(title, str) else None
        music = payload.get("music")
        self.context["music"] = music if isinstance(music, (str, dict)) else None

    # ---------------------------------------------------------------- helpers
    def _cooldown_ok(self, key: str, cooldown_s: float, now: float) -> bool:
        last = self._last_trigger_at.get(key)
        return last is None or (now - last) >= cooldown_s

    def _mark(self, key: str, now: float) -> None:
        self._last_trigger_at[key] = now

    def _prune_budgets(self, now: float) -> None:
        self._speak_times = [t for t in self._speak_times if now - t < 86400.0]

    def _hour_count(self, now: float) -> int:
        return sum(1 for t in self._speak_times if now - t < 3600.0)

    @staticmethod
    def _app_matches(app: str, apps: list[str]) -> bool:
        low = app.lower()
        for entry in apps:
            if not isinstance(entry, str) or not entry.strip():
                continue
            entry_low = entry.strip().lower()
            if low == entry_low or entry_low in low:
                return True
        return False

    @staticmethod
    def _late_night_key(now: float) -> str | None:
        dt = datetime.fromtimestamp(now)
        minutes = dt.hour * 60 + dt.minute
        if LATE_NIGHT_START_MIN <= minutes < LATE_NIGHT_END_MIN:
            return dt.date().isoformat()
        return None

    def _startup_consumed(self, companion_id: str, triggers: set[str]) -> None:
        if not self._startup_done:
            if "startup" not in triggers or companion_id in self._greeting_handled:
                self._startup_done = True

    # ------------------------------------------------------------------- tick
    async def tick(self) -> None:
        """Jedna iteracja autonomii: filtry → wybór triggera → dyrektor → decyzja."""
        if not self.enabled or self.muted:
            return
        now = self.clock()
        if self.dnd_until is not None:
            if now < self.dnd_until:
                return
            self.dnd_until = None
        cid = self.orch.active_companion_id
        if not cid:
            return
        pack = self.orch.packs.get(cid)
        if pack is None:
            return
        if self.orch.is_turn_active():
            return
        eff = self.orch.settings.effective(pack)
        glob = self.orch.settings.global_values
        auto_conf = glob.get("autonomy", {})
        if not auto_conf.get("master", True):
            return
        auto = eff.autonomy or {}
        level = auto.get("level", "gentle")
        if level == "off":
            return
        triggers = set(auto.get("triggers") or [])
        self._prune_budgets(now)
        hourly_budget = int(auto_conf.get("hourlyBudget", 3))
        daily_budget = int(auto_conf.get("dailyBudget", 12))
        if self._hour_count(now) >= hourly_budget or len(self._speak_times) >= daily_budget:
            return
        # M2-08: minimalny odstęp między dowolnymi odzywkami autonomicznymi (minGapS, dom. 15 min).
        min_gap = max(0.0, float(auto_conf.get("minGapS", 900)))
        if self._speak_times and (now - self._speak_times[-1]) < min_gap:
            return
        # M2-08: tryb skupienia zawęża listę triggerów (work/study) albo wzmacnia skłonność do idle (relax).
        focus = self.focus_mode()
        focus_allowed = FOCUS_TRIGGERS.get(focus)
        if focus_allowed is not None:
            triggers = triggers & focus_allowed
        self._startup_consumed(cid, triggers)
        ctx = self.context
        chosen: tuple[str, dict[str, Any]] | None = None

        # 1. startup (raz na proces; pomijany, gdy greeting już obsłużony)
        if not self._startup_done and "startup" in triggers:
            if now - self._start_clock >= self.config.autonomy_startup_delay_s:
                self._startup_done = True
                chosen = ("startup", {})

        # 2. return po długiej nieobecności
        if chosen is None and self._pending_return:
            self._pending_return = False
            if "return" in triggers and self._cooldown_ok("return", COOLDOWN_RETURN_S, now):
                self._mark("return", now)
                chosen = ("return", {})

        # 3. powrót do wybranej aplikacji
        if chosen is None and self._pending_app:
            pending_app = self._pending_app
            self._pending_app = None
            current_app = ctx.get("activeApp")
            apps = auto.get("apps") or []
            if (
                "active_app" in triggers
                and isinstance(current_app, str)
                and self._app_matches(current_app, apps)
                and self._cooldown_ok(f"app:{current_app.lower()}", COOLDOWN_ACTIVE_APP_S, now)
            ):
                self._mark(f"app:{current_app.lower()}", now)
                chosen = ("active_app", {"app": current_app})

        # 4. późna noc (00:30–05:00, raz na noc)
        if chosen is None and "late_night" in triggers:
            key = self._late_night_key(now)
            if key is not None and self._late_night_done != key:
                self._late_night_done = key
                chosen = ("late_night", {})

        # 5. zaległy lub nadchodzący otwarty wątek (raz dziennie; per-wątek cooldown 20 h — M2-07)
        if chosen is None and "open_loop" in triggers:
            today = datetime.fromtimestamp(now).date().isoformat()
            if self._open_loop_done != today:
                try:
                    due_loops = self.orch.memory.store(cid).get_due_loops(
                        today, now=datetime.fromtimestamp(now, tz=timezone.utc)
                    )
                except Exception:
                    due_loops = []
                if due_loops:
                    self._open_loop_done = today
                    chosen = ("open_loop", {"loops": due_loops[:3]})

        # 6. bezczynność (próg + cooldown + prawdopodobieństwo)
        idle_evaluated_false = False
        if chosen is None and "idle" in triggers:
            threshold = float(auto_conf.get("idleThresholdS", 900))
            idle_seconds = float(ctx.get("idleSeconds") or 0.0)
            recent_chat = False
            try:
                last_ts = self.orch.memory.store(cid).last_user_turn_at()
                if last_ts:
                    last_dt = datetime.fromisoformat(last_ts.replace("Z", "+00:00"))
                    if last_dt.tzinfo is None:
                        last_dt = last_dt.replace(tzinfo=timezone.utc)
                    recent_chat = (now - last_dt.timestamp()) < IDLE_AFTER_TURN_S
            except Exception:
                recent_chat = False
            if idle_seconds >= threshold and not recent_chat and self._cooldown_ok("idle", COOLDOWN_IDLE_S, now):
                self._mark("idle", now)
                probability = float(auto_conf.get("idleProbability", 0.35))
                if focus == "relax":
                    probability = min(1.0, probability + RELAX_IDLE_BONUS)
                roll = self.random() if callable(self.random) else random.random()
                if roll <= probability:
                    chosen = ("idle", {"idleSeconds": idle_seconds})
                else:
                    idle_evaluated_false = True

        if chosen is None:
            if idle_evaluated_false:
                await self._publish(cid, "idle", DirectorDecision(False, "idle_probability", []))
            return

        trigger, meta = chosen
        now_dt = datetime.fromtimestamp(now)
        now_text = f"{now_dt.strftime('%Y-%m-%d %H:%M')} ({now_dt.strftime('%A')})"

        try:
            store = self.orch.memory.store(cid)
            state = store.get_state()
            memory_retrieval = store.retrieve(
                f"{pack.name} {trigger} {meta.get('app', '')} open loops", limit_facts=5, limit_episodes=3, limit_loops=5
            )
            if meta.get("loops"):
                # zaległe wątki zawsze trafiają do dyrektora
                known = {l.get("id") for l in memory_retrieval.get("loops", [])}
                memory_retrieval["loops"] = list(meta["loops"]) + [l for l in memory_retrieval.get("loops", []) if l.get("id") not in known]
        except Exception:
            state = {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}
            memory_retrieval = {"facts": [], "episodes": [], "loops": meta.get("loops", [])}

        messages = build_director_messages(
            pack,
            eff,
            trigger,
            state,
            ctx,
            memory_retrieval,
            self._recent_lines,
            now_text,
            history=self._prompt_history(now),
            focus_instruction=FOCUS_PROMPTS.get(focus),
        )
        opts = ChatOptions(
            temperature=0.6,
            # Modele z ukrytym reasoningiem (np. deepseek-v4.1-flash) potrzebują zapasu
            # tokenów na myślenie + JSON; przy 260 tokenach zdarzały się puste odpowiedzi.
            max_tokens=900,
            timeout=min(eff.llm_timeout_s, 30.0),
            companion_id=cid,
            session_id="auto",
        )
        try:
            provider = self.orch.llm.get(eff.llm_provider)
            text = await provider.complete(messages, eff.llm_model, opts)
            decision = _parse_decision(text, eff.bubble_language)
        except asyncio.CancelledError:
            raise
        except LLMError as exc:
            decision = DirectorDecision(False, f"llm_error: {exc.code}", [])
        except Exception as exc:  # pragma: no cover - defensywnie
            self.logger.warning("Błąd dyrektora autonomii: %s", exc.__class__.__name__)
            decision = DirectorDecision(False, "director_error", [])

        # Nigdy nie odzywamy się w trakcie tury użytkownika (także gdy dyrektor myślał długo)
        if self.orch.is_turn_active():
            decision = DirectorDecision(False, "user_turn_active", [])

        if decision.speak and decision.lines:
            # M2-04: nastrój ogranicza długość i wpływa na wyraz twarzy także w autonomii.
            decision = DirectorDecision(True, decision.reason, mood_for_lines(state, decision.lines, max_lines=2))
            if trigger == "open_loop":
                # M2-07: wątek wspomniany — cooldown 20 h i licznik wspomnień (bez nagabywania).
                try:
                    self.orch.memory.store(cid).mark_loops_mentioned(
                        [loop.get("id") for loop in (meta.get("loops") or [])],
                        now=datetime.fromtimestamp(now, tz=timezone.utc),
                    )
                except Exception:
                    self.logger.info("Autonomia: nie udało się oznaczyć wątków jako wspomniane")
            # Rezerwujemy budżet i publikujemy decyzję PRZED utterance (kolejność WS).
            await self._publish(cid, trigger, decision)
            self._speak_times.append(now)
            self._recent_lines.extend(line.ja for line in decision.lines)
            self._recent_lines = self._recent_lines[-8:]
            started = await self.orch.start_autonomy_turn(trigger, decision.lines)
            if not started:
                self._speak_times.pop()
                self.logger.info("Autonomia: tura przerwana przed startem (%s)", trigger)
        else:
            await self._publish(cid, trigger, decision)

    async def _publish(self, companion_id: str, trigger: str, decision: DirectorDecision) -> None:
        at = utc_now_iso()
        speak = bool(decision.speak)
        entry = {
            "ts": at,
            "companionId": companion_id,
            "trigger": trigger,
            "speak": speak,
            "reason": decision.reason,
        }
        append_jsonl(self.log_path, entry)
        self._history.append(
            {
                "ts": at,
                "companionId": companion_id,
                "trigger": trigger,
                "speak": speak,
                "reason": decision.reason,
            }
        )
        self._history = self._history[-HISTORY_LIMIT:]
        await self.orch.hub.broadcast(
            "autonomy.decision",
            {"companionId": companion_id, "trigger": trigger, "speak": speak, "reason": decision.reason, "at": at},
        )
