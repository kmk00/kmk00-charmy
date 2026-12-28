"""Klient workera TTS (Qwen3-TTS): leniwy spawn, /health, /synthesize, /unload."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import signal
import socket
import time
from pathlib import Path
from typing import Any, AsyncIterator

import httpx

from .config import Config


class TTSError(Exception):
    """Błąd syntezy TTS z ``reason`` używanym w ``audio.none``."""

    def __init__(self, reason: str, message: str, hint: str | None = None):
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.hint = hint

    def to_payload(self, turn_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": self.reason, "message": self.message}
        if self.hint:
            payload["hint"] = self.hint
        if turn_id:
            payload["turnId"] = turn_id
        return payload


def _speaker_name(raw: str) -> str:
    """Normalizuje np. ``ono_anna`` → ``Ono_Anna`` (zgodnie z CONTRACT §5)."""
    parts = [p for p in str(raw).strip().split("_") if p]
    if not parts:
        return "Ono_Anna"
    return "_".join(p[:1].upper() + p[1:] for p in parts)


def voice_key(voice: dict[str, Any]) -> tuple:
    """Klucz zmiany głosu/profilu – wyznacza potrzebę ``/unload``."""
    ref_audio = voice.get("refAudio") or voice.get("ref_audio")
    ref_text = voice.get("refText") or voice.get("ref_text")
    mode = "clone" if (ref_audio and ref_text) else "custom"
    return (
        str(voice.get("engine") or "qwen3-tts"),
        str(voice.get("profile") or ""),
        mode,
        str(voice.get("placeholderVoice") or voice.get("placeholder_voice") or ""),
        str(ref_audio or ""),
    )


#: Mapowanie emocji linii na kubełki refów emocji (M2-05). Kolejność w krotce to
#: preferencja: pierwszy istniejący plik wygrywa, `neutral` jest zawsze fallbackiem.
EMOTION_REF_BUCKETS: dict[str, tuple[str, ...]] = {
    "neutral": ("neutral",),
    "happy": ("happy", "teasing", "neutral"),
    "teasing": ("teasing", "neutral"),
    "soft": ("soft", "neutral"),
    "annoyed": ("angry", "annoyed", "neutral"),
    "angry": ("angry", "annoyed", "neutral"),
    "sad": ("soft", "sad", "neutral"),
    "surprised": ("surprised", "teasing", "neutral"),
    "shy": ("shy", "soft", "neutral"),
    "thinking": ("thinking", "neutral"),
    "pout": ("pout", "angry", "neutral"),
}

#: Podkatalog z refami emocji placeholdera (generowane przez ``tools/voice/emotion_refs.py``).
EMOTION_REFS_SUBDIR = Path("voices") / "placeholder" / "emotions"


def resolve_emotion_ref(emotion: str | None, data_dir: Path | None) -> tuple[str, str] | None:
    """Zwraca ``(ścieżka wav, transkrypt)`` refu dla emocji albo ``None`` (brak plików)."""
    if data_dir is None:
        return None
    base = (Path(data_dir) / EMOTION_REFS_SUBDIR).resolve()
    key = (emotion or "neutral").strip().lower()
    for bucket in EMOTION_REF_BUCKETS.get(key, ("neutral",)):
        wav = base / f"{bucket}.wav"
        txt = base / f"{bucket}.txt"
        if not (wav.is_file() and txt.is_file()):
            continue
        try:
            text = txt.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if text:
            return str(wav), text
    return None


def build_synthesize_payload(
    text: str,
    voice: dict[str, Any],
    repo_root: Path,
    *,
    emotion: str | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Buduje body ``POST /synthesize`` wg CONTRACT §5 (custom vs clone).

    Dla VoxCPM2 w trybie placeholdera (bez jawnego refAudio/refText) wybiera ref emocji
    z ``data_dir/voices/placeholder/emotions/<bucket>.wav+.txt`` na podstawie ``emotion``
    (M2-05); brak plików = dotychczasowy placeholder ``Ono_Anna``. Jawny klip referencyjny
    (klon z głosu użytkownika) ma zawsze pierwszeństwo.
    """
    ref_audio = voice.get("refAudio") or voice.get("ref_audio")
    ref_text = voice.get("refText") or voice.get("ref_text")
    if ref_audio and ref_text:
        ref_path = Path(str(ref_audio))
        if not ref_path.is_absolute():
            ref_path = (repo_root / ref_path).resolve()
        return {
            "text": text,
            "language": "Japanese",
            "mode": "clone",
            "speaker": None,
            "instruct": None,
            "ref_audio": str(ref_path),
            "ref_text": str(ref_text),
        }
    engine = str(voice.get("engine") or "qwen3-tts").strip().lower()
    if "voxcpm" in engine:
        emotion_ref = resolve_emotion_ref(emotion, data_dir)
        if emotion_ref is not None:
            ref_path, ref_txt = emotion_ref
            return {
                "text": text,
                "language": "Japanese",
                "mode": "clone",
                "speaker": None,
                "instruct": None,
                "ref_audio": ref_path,
                "ref_text": ref_txt,
            }
    placeholder = voice.get("placeholderVoice") or voice.get("placeholder_voice") or "Ono_Anna"
    return {
        "text": text,
        "language": "Japanese",
        "mode": "custom",
        "speaker": _speaker_name(placeholder),
        "instruct": None,
        "ref_audio": None,
        "ref_text": None,
    }



STREAM_MAGIC = "CHARMY_STREAM_V1"
_STREAM_FRAME_AUDIO = 0x01
_STREAM_FRAME_META = 0x02
_STREAM_FRAME_ERROR = 0x03


def pcm16_to_wav(pcm: bytes, sample_rate: int, channels: int = 1) -> bytes:
    """Opakowuje PCM16 LE w nagłówek WAV (RIFF)."""
    import struct

    bits = 16
    byte_rate = sample_rate * channels * bits // 8
    block_align = channels * bits // 8
    header = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE"
    header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, sample_rate, byte_rate, block_align, bits)
    header += b"data" + struct.pack("<I", len(pcm))
    return header + pcm


def parse_wav_pcm(wav: bytes) -> tuple[int, int, bytes]:
    """Zwraca (sample_rate, channels, pcm16) z WAV PCM16; toleruje dodatkowe chunki."""
    import struct

    if len(wav) < 44 or wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise ValueError("To nie jest plik WAV")
    pos = 12
    sample_rate = 0
    channels = 1
    bits = 16
    pcm = b""
    while pos + 8 <= len(wav):
        chunk_id = wav[pos : pos + 4]
        size = struct.unpack("<I", wav[pos + 4 : pos + 8])[0]
        body = wav[pos + 8 : pos + 8 + size]
        if chunk_id == b"fmt " and len(body) >= 16:
            _, channels, sample_rate, _, _, bits = struct.unpack("<HHIIHH", body[:16])
        elif chunk_id == b"data":
            pcm = body
            break
        pos += 8 + size + (size & 1)
    if not sample_rate or bits != 16:
        raise ValueError("Obsługiwany jest tylko WAV PCM16")
    return sample_rate, channels, pcm


class TTSManager:
    """Zarządza procesem workera TTS i wysyła żądania syntezy."""

    def __init__(self, config: Config):
        self.config = config
        self.logger = logging.getLogger("charmy.tts")
        self.worker_path = config.repo_root / config.tts_worker_project / "worker.py"
        self._proc: asyncio.subprocess.Process | None = None
        self._port: int | None = None
        self._base: str | None = None
        self._client: httpx.AsyncClient | None = None
        self._start_task: asyncio.Task | None = None
        self._voice_key: tuple | None = None
        self._engine_project: str | None = None
        self._log_fh = None
        self._synth_lock = asyncio.Lock()
        self.stream_enabled = os.environ.get("CHARMY_TTS_STREAM", "1").strip().lower() not in ("0", "false", "no", "off")
        # Disk cache for identical (text, voice) lines: greetings, reactions and
        # repeated test lines start instantly, even before the worker is spawned.
        cache_enabled = os.environ.get("CHARMY_TTS_CACHE", "1").strip().lower() not in ("0", "false", "no", "off")
        self.cache_dir: Path | None = None
        if cache_enabled:
            self.cache_dir = config.data_dir / "tts-cache"
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                self.cache_dir = None

    # --------------------------------------------------------------- state
    @staticmethod
    def _engine_for(voice: dict[str, Any]) -> str:
        raw = str(voice.get("engine") or "qwen3-tts").strip().lower()
        return "voxcpm2" if "voxcpm" in raw else "qwen3-tts"

    def _project_for_engine(self, engine: str) -> str:
        if engine == "voxcpm2":
            return "services/tts-voxcpm"
        return self.config.tts_worker_project

    def _engine_projects(self) -> list[str]:
        projects: list[str] = []
        for project in (self.config.tts_worker_project, "services/tts-voxcpm"):
            if project not in projects:
                projects.append(project)
        return projects

    def _worker_exists(self, project: str) -> bool:
        return (self.config.repo_root / project / "worker.py").is_file()

    @property
    def available(self) -> bool:
        return (not self.config.tts_disable) and any(self._worker_exists(p) for p in self._engine_projects())

    def unavailable_reason(self) -> str:
        if self.config.tts_disable:
            return "TTS wyłączone (CHARMY_TTS_DISABLE=1)."
        return f"Brak workera TTS (szukano w: {', '.join(self._engine_projects())})."

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(trust_env=False)
        return self._client

    def health(self) -> dict[str, Any]:
        """Szybki status dla ``init.health.tts`` (nie uruchamia workera)."""
        if self.config.tts_disable:
            return {"ok": False, "detail": self.unavailable_reason()}
        engines = [
            ("qwen3-tts" if project == self.config.tts_worker_project else "voxcpm2")
            for project in self._engine_projects()
            if self._worker_exists(project)
        ]
        if not engines:
            return {"ok": False, "detail": self.unavailable_reason()}
        if self._base and self._proc is not None and self._proc.returncode is None:
            return {"ok": True, "detail": f"Worker TTS uruchomiony ({self._engine_project or engines[0]})."}
        if {"qwen3-tts", "voxcpm2"} <= set(engines):
            return {"ok": True, "detail": "Workery TTS gotowe: qwen3-tts, voxcpm2 (uruchamiane leniwie przy pierwszej syntezie)."}
        return {"ok": True, "detail": f"Worker TTS gotowy (silnik: {engines[0]}; uruchamiany leniwie przy pierwszej syntezie)."}

    # -------------------------------------------------------------- startup
    @staticmethod
    def _pick_port() -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    async def _ensure_started(self, project: str, worker_path: Path) -> None:
        if self._base and self._proc is not None and self._proc.returncode is None and self._engine_project == project:
            return
        if self._proc is not None and self._proc.returncode is not None:
            await self._stop_process()
        if self._start_task is None or self._start_task.done():
            self._start_task = asyncio.create_task(self._start_and_wait(project, worker_path), name="tts-start")
        task = self._start_task
        try:
            await asyncio.shield(task)
        except TTSError:
            if self._start_task is task and task.done() and not task.cancelled():
                self._start_task = None
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensywnie
            if self._start_task is task:
                self._start_task = None
            raise TTSError("tts_error", f"Nie udało się uruchomić workera TTS: {exc}") from exc

    async def _start_and_wait(self, project: str, worker_path: Path) -> None:
        if not worker_path.is_file():
            raise TTSError("tts_unavailable", f"Brak workera TTS: {worker_path}")
        port = self._pick_port()
        logs_dir = self.config.logs_dir
        logs_dir.mkdir(parents=True, exist_ok=True)
        log_path = logs_dir / "tts-worker.log"
        try:
            log_fh = open(log_path, "ab")
        except OSError:
            log_fh = None
        # Uwaga: ``uv run --project <proj>`` nie zmienia cwd, więc ścieżkę skryptu
        # podajemy względem katalogu repo (cwd = repo root).
        worker_script = f"{project.rstrip('/')}/worker.py"
        cmd = [
            "uv",
            "run",
            "--project",
            project,
            "python",
            worker_script,
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        self.logger.info("Uruchamiam worker TTS na porcie %s", port)
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(self.config.repo_root),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=log_fh if log_fh is not None else asyncio.subprocess.DEVNULL,
                stderr=log_fh if log_fh is not None else asyncio.subprocess.DEVNULL,
                start_new_session=True,
            )
        except FileNotFoundError as exc:
            if log_fh is not None:
                log_fh.close()
            raise TTSError(
                "tts_unavailable",
                "Nie znaleziono polecenia `uv` potrzebnego do uruchomienia workera TTS.",
                "Zainstaluj uv lub wyłącz TTS (CHARMY_TTS_DISABLE=1).",
            ) from exc
        self._proc = proc
        self._port = port
        self._base = f"http://127.0.0.1:{port}"
        self._log_fh = log_fh
        client = self._get_client()
        deadline = asyncio.get_running_loop().time() + self.config.tts_start_timeout_s
        try:
            while True:
                if proc.returncode is not None:
                    raise TTSError(
                        "tts_error",
                        f"Worker TTS zakończył się przed startem (kod {proc.returncode}).",
                        "Sprawdź data/logs/tts-worker.log.",
                    )
                try:
                    resp = await client.get(f"{self._base}/health", timeout=2.0)
                    if resp.status_code == 200:
                        data = resp.json()
                        if isinstance(data, dict) and data.get("ok"):
                            self._engine_project = project
                            self.logger.info("Worker TTS gotowy na porcie %s (projekt: %s)", port, project)
                            return
                except asyncio.CancelledError:
                    raise
                except Exception:
                    pass
                if asyncio.get_running_loop().time() >= deadline:
                    raise TTSError(
                        "tts_timeout",
                        f"Worker TTS nie wystartował w {self.config.tts_start_timeout_s:.0f} s.",
                        "Sprawdź data/logs/tts-worker.log (pierwsze uruchomienie może pobierać model).",
                    )
                await asyncio.sleep(0.5)
        except BaseException:
            await self._stop_process()
            raise

    async def _stop_process(self) -> None:
        proc = self._proc
        self._proc = None
        self._base = None
        self._port = None
        self._voice_key = None
        self._engine_project = None
        if proc is not None and proc.returncode is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError, OSError):
                with contextlib.suppress(ProcessLookupError):
                    proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=4.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    with contextlib.suppress(ProcessLookupError):
                        proc.kill()
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(proc.wait(), timeout=2.0)
        if self._log_fh is not None:
            with contextlib.suppress(Exception):
                self._log_fh.close()
            self._log_fh = None

    # ---------------------------------------------------------------- public
    async def switch_voice(self, voice: dict[str, Any]) -> None:
        """Przy zmianie postaci/profilu głosu zwalnia poprzedni silnik (``/unload``)."""
        new_key = voice_key(voice)
        if not self._base or self._voice_key is None or self._voice_key == new_key:
            return
        await self._unload()
        if self._base and self._engine_project != self._project_for_engine(self._engine_for(voice)):
            # inny silnik TTS → zatrzymaj poprzedni worker, żeby zwolnić VRAM
            await self._stop_process()
        self._voice_key = new_key

    async def _unload(self) -> None:
        base = self._base
        if not base:
            self._voice_key = None
            return
        try:
            await self._get_client().post(f"{base}/unload", timeout=self.config.tts_unload_timeout_s)
            self.logger.info("Wysłano /unload do workera TTS")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.logger.warning("Nie udało się wywołać /unload: %s", exc.__class__.__name__)
        finally:
            self._voice_key = None

    def _cache_key(self, payload: dict[str, Any], voice: dict[str, Any]) -> str | None:
        if self.cache_dir is None:
            return None
        import hashlib
        import json

        meta: dict[str, Any] = {
            "payload": payload,
            "engine": str(voice.get("engine") or "qwen3-tts"),
            "model": os.environ.get("CHARMY_TTS_MODEL", "0.6B"),
        }
        # Reference clips are external files: include size+mtime so editing a clip invalidates the cache.
        ref_audio = payload.get("ref_audio")
        if isinstance(ref_audio, str) and ref_audio:
            try:
                st = Path(ref_audio).stat()
                meta["ref"] = [ref_audio, st.st_size, int(st.st_mtime)]
            except OSError:
                meta["ref"] = [ref_audio, None, None]
        raw = json.dumps(meta, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:32]

    def _cache_get(self, key: str | None) -> bytes | None:
        if not key or self.cache_dir is None:
            return None
        try:
            data = (self.cache_dir / f"{key}.wav").read_bytes()
        except OSError:
            return None
        if len(data) < 44 or data[:4] != b"RIFF":
            return None
        return data

    def _cache_put(self, key: str | None, wav: bytes) -> None:
        if not key or self.cache_dir is None or len(wav) < 44 or wav[:4] != b"RIFF":
            return
        try:
            tmp = self.cache_dir / f".{key}.{os.getpid()}.tmp"
            tmp.write_bytes(wav)
            os.replace(tmp, self.cache_dir / f"{key}.wav")
        except OSError as exc:  # pragma: no cover - cache is best-effort
            self.logger.debug("Nie udało się zapisać cache TTS: %s", exc)

    async def synthesize(
        self,
        text: str,
        voice: dict[str, Any],
        *,
        timeout: float | None = None,
        emotion: str | None = None,
    ) -> bytes:
        """Syntetyzuje linię → bajty WAV. Podnosi :class:`TTSError`."""
        if not self.available:
            raise TTSError("tts_unavailable", self.unavailable_reason())
        payload = build_synthesize_payload(
            text, voice, self.config.repo_root, emotion=emotion, data_dir=self.config.data_dir
        )
        cache_key = self._cache_key(payload, voice)
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        async with self._synth_lock:
            if not self.available:
                raise TTSError("tts_unavailable", self.unavailable_reason())
            cached = self._cache_get(cache_key)
            if cached is not None:
                return cached
            engine = self._engine_for(voice)
            project = self._project_for_engine(engine)
            worker_path = self.config.repo_root / project / "worker.py"
            if not worker_path.is_file():
                raise TTSError("tts_unavailable", f"Brak workera TTS dla silnika {engine}: {worker_path}")
            if self._engine_project is not None and self._engine_project != project and self._base:
                await self._unload()
                await self._stop_process()
            await self._ensure_started(project, worker_path)
            base = self._base
            if not base:  # pragma: no cover - defensywnie
                raise TTSError("tts_error", "Worker TTS nie jest gotowy.")
            key = voice_key(voice)
            if self._voice_key is not None and key != self._voice_key:
                await self._unload()
            eff_timeout = timeout if timeout is not None else self.config.tts_timeout_s
            started = time.perf_counter()
            try:
                resp = await self._get_client().post(
                    f"{base}/synthesize",
                    json=payload,
                    timeout=httpx.Timeout(eff_timeout, connect=5.0),
                )
            except asyncio.CancelledError:
                raise
            except httpx.TimeoutException as exc:
                raise TTSError(
                    "tts_timeout",
                    f"Synteza TTS przekroczyła limit czasu ({eff_timeout:.0f} s).",
                    "Sprawdź data/logs/tts-worker.log.",
                ) from exc
            except httpx.HTTPError as exc:
                await self._stop_process()
                raise TTSError(
                    "tts_error",
                    f"Błąd połączenia z workerem TTS ({exc.__class__.__name__}).",
                    "Sprawdź data/logs/tts-worker.log.",
                ) from exc
            if resp.status_code != 200:
                detail = ""
                try:
                    data = resp.json()
                    if isinstance(data, dict):
                        detail = str(data.get("detail") or data.get("message") or "")
                except ValueError:
                    detail = resp.text[:200]
                raise TTSError("tts_error", f"Worker TTS zwrócił błąd HTTP {resp.status_code}: {detail or 'brak szczegółów'}")
            wav = resp.content
            if len(wav) < 44 or wav[:4] != b"RIFF":
                raise TTSError("tts_error", "Worker TTS nie zwrócił poprawnego pliku WAV.")
            self._voice_key = key
            self._cache_put(cache_key, wav)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            header_ms = resp.headers.get("X-Synth-Ms")
            self.logger.debug("TTS ok: %d ms (X-Synth-Ms=%s, %d B)", elapsed_ms, header_ms, len(wav))
            return wav

    # ------------------------------------------------------------- streaming
    def supports_stream(self, voice: dict[str, Any]) -> bool:
        """Strumieniowanie obsługuje na razie tylko VoxCPM2 (``/synthesize_stream``)."""
        return self.stream_enabled and self._engine_for(voice) == "voxcpm2" and self.available

    @staticmethod
    async def _cached_stream(wav: bytes, engine: str) -> AsyncIterator[tuple[str, Any]]:
        """Udostępnia wpis cache w tym samym formacie zdarzeń co strumień z workera."""
        sample_rate, channels, pcm = parse_wav_pcm(wav)
        yield ("start", {"sample_rate": sample_rate, "channels": channels, "format": "pcm16", "engine": engine, "cached": True})
        if pcm:
            yield ("chunk", pcm)
        audio_seconds = len(pcm) / float(sample_rate * channels * 2) if sample_rate else 0.0
        yield ("end", {"cached": True, "audio_seconds": audio_seconds, "chunks": 1 if pcm else 0})

    async def stream(
        self,
        text: str,
        voice: dict[str, Any],
        *,
        timeout: float | None = None,
        emotion: str | None = None,
    ) -> AsyncIterator[tuple[str, Any]]:
        """Strumień syntezy: zdarzenia ``("start", meta)``, ``("chunk", pcm16)``, ``("end", meta)``.

        Korzysta z ``POST /synthesize_stream`` (protokół CHARMY_STREAM_V1). Trafienie cache
        jest zwracane jako jeden chunk, więc klient ma jedną ścieżkę odtwarzania.
        """
        if not self.available:
            raise TTSError("tts_unavailable", self.unavailable_reason())
        engine = self._engine_for(voice)
        payload = build_synthesize_payload(
            text, voice, self.config.repo_root, emotion=emotion, data_dir=self.config.data_dir
        )
        cache_key = self._cache_key(payload, voice)
        cached = self._cache_get(cache_key)
        if cached is not None:
            async for event in self._cached_stream(cached, engine):
                yield event
            return
        async with self._synth_lock:
            cached = self._cache_get(cache_key)
            if cached is not None:
                async for event in self._cached_stream(cached, engine):
                    yield event
                return
            project = self._project_for_engine(engine)
            worker_path = self.config.repo_root / project / "worker.py"
            if not worker_path.is_file():
                raise TTSError("tts_unavailable", f"Brak workera TTS dla silnika {engine}: {worker_path}")
            if self._engine_project is not None and self._engine_project != project and self._base:
                await self._unload()
                await self._stop_process()
            await self._ensure_started(project, worker_path)
            base = self._base
            if not base:  # pragma: no cover - defensywnie
                raise TTSError("tts_error", "Worker TTS nie jest gotowy.")
            key = voice_key(voice)
            if self._voice_key is not None and key != self._voice_key:
                await self._unload()
            eff_timeout = timeout if timeout is not None else self.config.tts_timeout_s
            started = time.perf_counter()
            pcm_parts: list[bytes] = []
            sample_rate: int | None = None
            channels = 1
            header_seen = False
            meta_end: dict[str, Any] = {}
            buffer = bytearray()
            try:
                async with self._get_client().stream(
                    "POST",
                    f"{base}/synthesize_stream",
                    json=payload,
                    timeout=httpx.Timeout(eff_timeout, connect=5.0),
                ) as resp:
                    if resp.status_code != 200:
                        raw = await resp.aread()
                        detail = ""
                        try:
                            data = json.loads(raw.decode("utf-8", "replace"))
                            if isinstance(data, dict):
                                detail = str(data.get("detail") or data.get("message") or "")
                        except ValueError:
                            detail = raw.decode("utf-8", "replace")[:200]
                        raise TTSError("tts_error", f"Worker TTS zwrócił błąd HTTP {resp.status_code}: {detail or 'brak szczegółów'}")
                    async for raw in resp.aiter_bytes():
                        buffer.extend(raw)
                        if not header_seen:
                            nl = buffer.find(b"\n")
                            if nl < 0:
                                if len(buffer) > 4096:
                                    raise TTSError("tts_error", "Nieprawidłowy nagłówek strumienia TTS.")
                                continue
                            line = bytes(buffer[:nl])
                            del buffer[: nl + 1]
                            if not line.startswith(STREAM_MAGIC.encode("ascii")):
                                raise TTSError("tts_error", "Nieprawidłowy nagłówek strumienia TTS.")
                            try:
                                header = json.loads(line[len(STREAM_MAGIC) :].decode("utf-8"))
                            except (ValueError, UnicodeDecodeError) as exc:
                                raise TTSError("tts_error", "Nie można odczytać nagłówka strumienia TTS.") from exc
                            sample_rate = int(header.get("sample_rate") or 0) or None
                            channels = int(header.get("channels") or 1)
                            header_seen = True
                            yield (
                                "start",
                                {
                                    "sample_rate": sample_rate,
                                    "channels": channels,
                                    "format": "pcm16",
                                    "engine": str(header.get("engine") or engine),
                                    "cached": False,
                                },
                            )
                        while header_seen and len(buffer) >= 5:
                            frame_type = buffer[0]
                            frame_len = int.from_bytes(buffer[1:5], "big")
                            if len(buffer) < 5 + frame_len:
                                break
                            body = bytes(buffer[5 : 5 + frame_len])
                            del buffer[: 5 + frame_len]
                            if frame_type == _STREAM_FRAME_AUDIO:
                                if body:
                                    pcm_parts.append(body)
                                    yield ("chunk", body)
                            elif frame_type == _STREAM_FRAME_META:
                                try:
                                    parsed = json.loads(body.decode("utf-8"))
                                    if isinstance(parsed, dict):
                                        meta_end = parsed
                                except (ValueError, UnicodeDecodeError):
                                    meta_end = {}
                            elif frame_type == _STREAM_FRAME_ERROR:
                                try:
                                    detail = str(json.loads(body.decode("utf-8")).get("detail") or "")
                                except (ValueError, UnicodeDecodeError):
                                    detail = body.decode("utf-8", "replace")
                                raise TTSError("tts_error", f"Błąd strumienia TTS: {detail or 'nieznany'}")
                if not header_seen:
                    raise TTSError("tts_error", "Worker TTS nie zwrócił nagłówka strumienia.")
            except asyncio.CancelledError:
                raise
            except TTSError:
                raise
            except httpx.TimeoutException as exc:
                raise TTSError(
                    "tts_timeout",
                    f"Strumień TTS przekroczył limit czasu ({eff_timeout:.0f} s).",
                    "Sprawdź data/logs/tts-worker.log.",
                ) from exc
            except httpx.HTTPError as exc:
                await self._stop_process()
                raise TTSError(
                    "tts_error",
                    f"Błąd połączenia z workerem TTS ({exc.__class__.__name__}).",
                    "Sprawdź data/logs/tts-worker.log.",
                ) from exc
            pcm = b"".join(pcm_parts)
            if pcm and sample_rate:
                self._cache_put(cache_key, pcm16_to_wav(pcm, sample_rate, channels))
            self._voice_key = key
            audio_seconds = len(pcm) / float(sample_rate * channels * 2) if (pcm and sample_rate) else 0.0
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            self.logger.debug("TTS stream ok: %d ms, %d chunków, %.2f s audio", elapsed_ms, len(pcm_parts), audio_seconds)
            meta = dict(meta_end) if isinstance(meta_end, dict) else {}
            meta.update({"cached": False, "audio_seconds": audio_seconds, "chunks": len(pcm_parts)})
            yield ("end", meta)

    async def stop(self) -> None:
        """Zatrzymuje worker (SIGTERM na grupę procesów) i zamyka klienta HTTP."""
        task = self._start_task
        self._start_task = None
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(BaseException):
                await task
        await self._stop_process()
        if self._client is not None:
            with contextlib.suppress(Exception):
                await self._client.aclose()
            self._client = None
