"""ASR dla ``ptt.audio`` – opcjonalny ``faster-whisper`` z graceful degradation.

Gdy pakiet ``faster-whisper`` nie jest zainstalowany, rdzeń nie crashuje:
zwraca czytelny błąd ``asr_unavailable`` z podpowiedzią, a rozmowa tekstem działa dalej.
"""

from __future__ import annotations

import asyncio
import importlib.util
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger("charmy.asr")


class ASRError(Exception):
    """Błąd rozpoznawania mowy z kodem i podpowiedzią dla użytkownika."""

    def __init__(self, code: str, message: str, hint: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint

    def to_payload(self, turn_id: str | None = None) -> dict:
        payload: dict = {"code": self.code, "message": self.message}
        if self.hint:
            payload["hint"] = self.hint
        if turn_id:
            payload["turnId"] = turn_id
        return payload


class ASRService:
    """Leniwe, opcjonalne rozpoznawanie mowy (WAV PCM16 → tekst)."""

    def __init__(self, model_name: str = "small"):
        self.model_name = model_name
        self._model = None
        self._lock = asyncio.Lock()

    @staticmethod
    def is_available() -> bool:
        """Czy ``faster_whisper`` jest importowalny w tym środowisku."""
        try:
            return importlib.util.find_spec("faster_whisper") is not None
        except (ImportError, ValueError):  # pragma: no cover
            return False

    def health(self) -> dict:
        if self.is_available():
            return {"ok": True, "detail": f"faster-whisper dostępny (model: {self.model_name})."}
        return {
            "ok": False,
            "detail": "faster-whisper nie jest zainstalowany – PTT/ASR niedostępne (rozmowa tekstem działa).",
        }

    async def transcribe(self, wav_bytes: bytes, language: str = "auto") -> tuple[str, str]:
        """Transkrybuje WAV; zwraca ``(tekst, wykryty_język)``.

        Podnosi :class:`ASRError` z kodem ``asr_unavailable`` gdy brak faster-whisper.
        """
        if not self.is_available():
            raise ASRError(
                "asr_unavailable",
                "Rozpoznawanie mowy (ASR) jest niedostępne: brak pakietu faster-whisper.",
                "Zainstaluj opcjonalną zależność ASR (faster-whisper, np. `uv sync --extra asr` w services/core) "
                "albo pisz tekstem. Rozmowa tekstem działa bez zmian.",
            )
        if not wav_bytes or len(wav_bytes) < 44 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
            raise ASRError(
                "asr_invalid_audio",
                "Nagranie PTT nie jest poprawnym plikiem WAV.",
                "Spróbuj nagrać jeszcze raz (WAV PCM16 mono 16 kHz).",
            )
        lang = language if language in {"pl", "en", "ja"} else "auto"
        async with self._lock:
            return await asyncio.to_thread(self._transcribe_sync, wav_bytes, lang)

    # ------------------------------------------------------------------ sync
    def _load_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]

            # CPU by default: ctranslate2's CUDA build needs system cuBLAS/cuDNN
            # libraries that are not guaranteed on a desktop (and ASR is fast
            # enough on CPU for push-to-talk). Override with CHARMY_ASR_DEVICE=cuda.
            device = os.environ.get("CHARMY_ASR_DEVICE", "cpu")
            compute_type = os.environ.get("CHARMY_ASR_COMPUTE_TYPE", "int8")
            self._model = WhisperModel(self.model_name, device=device, compute_type=compute_type)
        return self._model

    @staticmethod
    def _decode_wav(wav_bytes: bytes) -> "Any":
        """Dekoduje WAV PCM16 do float32 mono 16 kHz (bez PyAV — omija zależność od av).

        faster-whisper 1.2.x potrafi przekazać tablicę numpy bezpośrednio do
        ``transcribe``, dzięki czemu nie zależy od wersji PyAV.
        """
        import io
        import wave

        import numpy as np  # type: ignore[import-not-found]

        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            channels = wf.getnchannels()
            width = wf.getsampwidth()
            rate = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
        if width != 2:
            raise ValueError("obsługiwany jest tylko WAV PCM16")
        data = np.frombuffer(frames, dtype="<i2").astype("float32") / 32768.0
        if channels > 1:
            data = data.reshape(-1, channels).mean(axis=1)
        if rate != 16000 and len(data) > 1:
            n = int(round(len(data) * 16000 / rate))
            old_x = np.linspace(0.0, 1.0, len(data), endpoint=False)
            new_x = np.linspace(0.0, 1.0, n, endpoint=False)
            data = np.interp(new_x, old_x, data).astype("float32")
        return np.ascontiguousarray(data, dtype="float32")

    def _transcribe_sync(self, wav_bytes: bytes, language: str) -> tuple[str, str]:
        try:
            audio = self._decode_wav(wav_bytes)
            model = self._load_model()
            lang_arg = None if language == "auto" else language
            segments, info = model.transcribe(audio, language=lang_arg, vad_filter=True)
            text = "".join(getattr(seg, "text", "") for seg in segments).strip()
            detected = language if language != "auto" else getattr(info, "language", None) or "auto"
            return text, str(detected)
        except ASRError:
            raise
        except Exception as exc:  # pragma: no cover - zależne od modelu/sprzętu
            logger.warning("ASR transcribe failed: %s: %s", exc.__class__.__name__, exc)
            raise ASRError(
                "asr_error",
                f"Nie udało się rozpoznać mowy ({exc.__class__.__name__}).",
                "Sprawdź instalację faster-whisper i model ASR, albo wpisz wiadomość tekstem.",
            ) from exc
