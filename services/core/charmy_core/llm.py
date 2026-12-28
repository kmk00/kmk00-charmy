"""Providerzy LLM za jednym interfejsem: Ollama, OpenCode Go i Mock.

Wszyscy implementują strumieniowanie (SSE z OpenAI-compatible Chat Completions),
a także pomocnicze ``complete``, ``test`` (dla ``llm.test``) i ``check`` (health).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator, Callable

import httpx

from .config import Config
from .settings import SettingsManager

logger = logging.getLogger("charmy.llm")

USER_AGENT = "charmy-companion/0.1.0"
_MAX_ERROR_BODY = 300

#: Rodziny modeli OpenCode Go, które przyjmują ``thinking: {"type": "disabled"}``.
#: Wyłączenie ukrytego rozumowania skraca czas do pierwszego tokenu i pierwszej linii
#: (deepseek-v4.1-flash: TTFT ~1,3 s → ~0,9 s, pierwsza linia ~1,6 s → ~1,2 s).
#: Modele routowane do Gemini/OpenAI/Anthropic odrzucają to pole błędem 400
#: („cannot be represented by …”), więc wysyłamy je tylko dla znanych rodzin;
#: nieznane modele dostają automatyczny retry bez tego pola, gdy odpowiedzą takim błędem.
_THINKING_TOGGLE_PREFIXES = ("deepseek", "glm", "qwen", "mimo", "minimax", "kimi")


@dataclass
class ChatOptions:
    """Parametry pojedynczego wywołania modelu."""

    temperature: float = 0.9
    max_tokens: int = 400
    timeout: float = 60.0
    companion_id: str = "companion"
    session_id: str = "main"


@dataclass
class TestResult:
    """Wynik testu połączenia (``llm.test.result``)."""

    ok: bool
    detail: str
    latency_ms: int | None = None

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"ok": self.ok, "detail": self.detail}
        if self.latency_ms is not None:
            payload["latencyMs"] = self.latency_ms
        return payload


class LLMError(Exception):
    """Czytelny błąd providera LLM (mapowany na komunikat ``error``)."""

    def __init__(self, code: str, message: str, hint: str | None = None, status: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.status = status

    @property
    def display(self) -> str:
        return f"{self.message} {self.hint}" if self.hint else self.message

    def to_payload(self, turn_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.hint:
            payload["hint"] = self.hint
        if turn_id:
            payload["turnId"] = turn_id
        return payload


def _short_body(body: bytes | str) -> str:
    try:
        text = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    except Exception:  # pragma: no cover
        text = ""
    text = " ".join(text.split())
    return text[:_MAX_ERROR_BODY]


def _timeout() -> httpx.Timeout:
    return httpx.Timeout(connect=5.0, read=None, write=15.0, pool=5.0)


async def _iter_sse_content(response: httpx.Response) -> AsyncIterator[str]:
    """Parsuje odpowiedź OpenAI-compatible (SSE lub zwykły JSON) i zwraca kawałki treści."""
    content_type = response.headers.get("content-type", "")
    if "text/event-stream" not in content_type:
        body = await response.aread()
        try:
            obj = json.loads(body.decode("utf-8", "replace"))
        except ValueError:
            text = body.decode("utf-8", "replace").strip()
            if text:
                yield text
            return
        if isinstance(obj, dict) and obj.get("error"):
            raise LLMError("provider_error", f"Provider zwrócił błąd: {_short_body(str(obj['error']))}")
        choices = obj.get("choices") if isinstance(obj, dict) else None
        if choices:
            first = choices[0] or {}
            message = first.get("message") or first.get("delta") or {}
            content = message.get("content") if isinstance(message, dict) else None
            if content:
                yield str(content)
        return

    async for raw_line in response.aiter_lines():
        line = raw_line.strip()
        if not line or line.startswith(":"):
            continue
        if line.startswith("data:"):
            data = line[5:].strip()
        elif line.startswith("{"):
            data = line
        else:
            continue
        if data == "[DONE]":
            break
        try:
            obj = json.loads(data)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        if obj.get("error"):
            err = obj["error"]
            msg = err.get("message") if isinstance(err, dict) else str(err)
            raise LLMError("provider_error", f"Błąd strumienia odpowiedzi modelu: {_short_body(str(msg))}")
        choices = obj.get("choices")
        if not choices:
            continue
        choice = choices[0] or {}
        delta = choice.get("delta") or {}
        content = delta.get("content")
        if content is None:
            message = choice.get("message") or {}
            content = message.get("content")
        if content:
            yield str(content)


class LLMProvider(ABC):
    """Wspólny interfejs providera LLM (strumień tekstu)."""

    name: str = "base"

    @abstractmethod
    def stream(self, messages: list[dict[str, str]], model: str, options: ChatOptions) -> AsyncIterator[str]:
        """Zwraca asynchroniczny iterator kawałków tekstu odpowiedzi."""
        raise NotImplementedError

    async def complete(self, messages: list[dict[str, str]], model: str, options: ChatOptions) -> str:
        """Zbiera całą odpowiedź do jednego stringa."""
        parts: list[str] = []
        async for chunk in self.stream(messages, model, options):
            parts.append(chunk)
        return "".join(parts)

    @abstractmethod
    async def test(self, model: str, options: ChatOptions, api_key: str | None = None) -> TestResult:
        """Test połączenia dla ``llm.test`` (bez zapisywania klucza)."""
        raise NotImplementedError

    @abstractmethod
    async def check(self, model: str) -> tuple[bool, str]:
        """Szybki test zdrowia (health) – (ok, detail)."""
        raise NotImplementedError

    async def list_models(self) -> list[str]:
        return []

    async def aclose(self) -> None:
        return None


# --------------------------------------------------------------------------- Ollama
class OllamaProvider(LLMProvider):
    """Lokalna Ollama przez OpenAI-compatible ``/v1/chat/completions``."""

    name = "ollama"

    def __init__(self, base_url: str = "http://127.0.0.1:11434", transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self._transport = transport
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            # trust_env=False: lokalna Ollama nie powinna iść przez proxy z env
            self._client = httpx.AsyncClient(transport=self._transport, trust_env=False)
        return self._client

    def _unreachable(self, model: str, cause: str) -> LLMError:
        return LLMError(
            "ollama_unreachable",
            f"Nie można połączyć się z Ollama ({self.base_url}).",
            f"Uruchom Ollama (`ollama serve`) i sprawdź, czy model `{model}` jest pobrany (`ollama pull {model}`).",
        )

    def _map_status(self, status: int, body: str, model: str) -> LLMError:
        if status == 404:
            return LLMError(
                "model_not_found",
                f"Model `{model}` nie jest dostępny w Ollama.",
                f"Pobierz model: `ollama pull {model}` lub wybierz inny model w ustawieniach postaci.",
                status=status,
            )
        return LLMError(
            "llm_error",
            f"Ollama zwróciła błąd HTTP {status}: {_short_body(body) or 'brak szczegółów'}",
            "Sprawdź logi Ollama lub wybierz inny model.",
            status=status,
        )

    async def stream(self, messages: list[dict[str, str]], model: str, options: ChatOptions) -> AsyncIterator[str]:
        url = f"{self.base_url}/v1/chat/completions"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": True,
            "temperature": options.temperature,
            "max_tokens": options.max_tokens,
            # Modele „myślące” (np. gemma-4-abliterated) bez tego zużywają cały limit
            # tokenów na reasoning i zwracają puste content. Ollama rozumie tę opcję
            # w API OpenAI-compatible, a zwykłe modele (mistral) ją ignorują.
            "reasoning_effort": "none",
            "options": {"num_predict": options.max_tokens, "temperature": options.temperature},
        }
        client = self._get_client()
        timeout = httpx.Timeout(connect=5.0, read=options.timeout, write=15.0, pool=5.0)
        try:
            async with client.stream("POST", url, json=payload, timeout=timeout) as resp:
                if resp.status_code != 200:
                    body = await resp.aread()
                    raise self._map_status(resp.status_code, _short_body(body), model)
                async for chunk in _iter_sse_content(resp):
                    yield chunk
        except LLMError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMError(
                "llm_timeout",
                f"Ollama nie odpowiedziała w wyznaczonym czasie ({options.timeout:.0f} s, model `{model}`).",
                "Zwiększ timeout w ustawieniach lub wybierz szybszy model.",
            ) from exc
        except httpx.ConnectError as exc:
            raise self._unreachable(model, str(exc)) from exc
        except httpx.HTTPError as exc:
            raise LLMError(
                "llm_error",
                f"Błąd połączenia z Ollama: {exc.__class__.__name__}",
                "Sprawdź, czy Ollama działa, i spróbuj ponownie.",
            ) from exc

    async def _tags(self, timeout: float = 3.0) -> list[str]:
        client = self._get_client()
        resp = await client.get(f"{self.base_url}/api/tags", timeout=httpx.Timeout(timeout, connect=min(2.0, timeout)))
        resp.raise_for_status()
        data = resp.json()
        models = data.get("models") if isinstance(data, dict) else None
        names: list[str] = []
        if isinstance(models, list):
            for item in models:
                if isinstance(item, dict):
                    name = item.get("name") or item.get("model")
                    if isinstance(name, str):
                        names.append(name)
        return names

    @staticmethod
    def _model_in_list(model: str, names: list[str]) -> bool:
        target = model.strip()
        for name in names:
            if name == target or name == f"{target}:latest" or name.split(":")[0] == target:
                return True
        return False

    async def list_models(self) -> list[str]:
        try:
            return await self._tags(timeout=5.0)
        except Exception as exc:  # pragma: no cover - mapowane wyżej
            raise LLMError("ollama_unreachable", f"Nie można pobrać listy modeli Ollama: {exc.__class__.__name__}") from exc

    async def test(self, model: str, options: ChatOptions, api_key: str | None = None) -> TestResult:
        t0 = time.perf_counter()
        try:
            names = await self._tags(timeout=min(5.0, max(1.0, options.timeout)))
        except httpx.TimeoutException:
            return TestResult(False, self._unreachable(model, "timeout").display)
        except httpx.HTTPError:
            return TestResult(False, self._unreachable(model, "connect").display)
        except ValueError:
            names = []
        if names and not self._model_in_list(model, names):
            available = ", ".join(sorted(names)[:8]) or "brak"
            return TestResult(
                False,
                f"Ollama działa, ale brak modelu `{model}`. Dostępne: {available}. Pobierz: `ollama pull {model}`.",
            )
        test_opts = ChatOptions(
            temperature=0.0,
            max_tokens=8,
            timeout=min(options.timeout, 20.0),
            companion_id=options.companion_id,
            session_id="test",
        )
        try:
            text = await self.complete(
                [
                    {"role": "system", "content": "You are a connection test. Reply with a short greeting."},
                    {"role": "user", "content": "Say OK."},
                ],
                model,
                test_opts,
            )
        except LLMError as exc:
            return TestResult(False, exc.display)
        latency = int((time.perf_counter() - t0) * 1000)
        snippet = " ".join(text.split())[:60]
        detail = f"Połączono z Ollama; model `{model}` odpowiedział w {latency} ms."
        if snippet:
            detail += f' Odpowiedź: "{snippet}"'
        return TestResult(True, detail, latency)

    async def check(self, model: str) -> tuple[bool, str]:
        try:
            names = await self._tags(timeout=2.0)
        except httpx.TimeoutException:
            return False, f"Ollama nie odpowiada ({self.base_url})."
        except (httpx.HTTPError, ValueError):
            return False, f"Ollama niedostępna ({self.base_url}). Uruchom `ollama serve`."
        if names and not self._model_in_list(model, names):
            return False, f"Ollama dostępna, ale brak modelu `{model}`. Pobierz: `ollama pull {model}`."
        return True, f"Ollama dostępna; model `{model}` gotowy."

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


# --------------------------------------------------------------------- OpenCode Go
def map_opencode_status(status: int, body: str) -> LLMError:
    """Mapuje kody HTTP OpenCode Go na czytelne komunikaty (bez treści sekretów)."""
    if status == 401:
        message = "Klucz API OpenCode Go jest nieprawidłowy lub wygasł (401)."
        hint = "Sprawdź klucz w panelu: Ustawienia globalne → Mózg i API."
        try:
            err = (json.loads(body) or {}).get("error") or {}
            code = str(err.get("code") or "")
            if code == "api_key_expired":
                message = "Klucz API OpenCode Go wygasł (401, api_key_expired)."
                hint = (
                    "Wygeneruj nowy klucz w OpenCode Console → API keys i wklej go w "
                    "Ustawienia globalne → Mózg i API. Ponowne logowanie nie odnawia tego klucza."
                )
        except (ValueError, AttributeError, TypeError):
            pass
        return LLMError("unauthorized", message, hint, status=status)
    if status == 402:
        return LLMError(
            "payment_required",
            "Brak aktywnej subskrypcji OpenCode Go lub wyczerpany limit (402).",
            "Odnów subskrypcję lub przełącz postać na Ollama.",
            status=status,
        )
    if status == 403:
        return LLMError(
            "forbidden",
            "Brak dostępu do wybranego modelu w OpenCode Go (403).",
            "Wybierz inny model lub przełącz postać na Ollama.",
            status=status,
        )
    if status == 404:
        hint = (
            "Sprawdź nazwę modelu na liście OpenCode Go (np. deepseek-v4.1-flash, glm-5.3-flash, "
            "kimi-k3.2-flash, claude-haiku-5-5). Nazwy z dwukropkiem (np. huihui_ai/…:e4b) to modele Ollama."
        )
        return LLMError(
            "model_not_found",
            "Nie znaleziono modelu lub endpointu OpenCode Go (404).",
            hint,
            status=status,
        )
    if status == 429:
        return LLMError(
            "rate_limited",
            "Limit zapytań OpenCode Go został przekroczony (429).",
            "Odczekaj chwilę lub przełącz postać na Ollama.",
            status=status,
        )
    if status >= 500:
        return LLMError(
            "provider_error",
            f"Serwer OpenCode Go zwrócił błąd ({status}).",
            "Spróbuj ponownie za chwilę lub przełącz postać na Ollama.",
            status=status,
        )
    return LLMError(
        "llm_error",
        f"OpenCode Go zwrócił błąd HTTP {status}: {_short_body(body) or 'brak szczegółów'}",
        "Spróbuj ponownie lub wybierz inny model.",
        status=status,
    )


class OpenCodeGoProvider(LLMProvider):
    """OpenCode Go (OpenAI-compatible) z kluczem z ``data/secrets.json``."""

    name = "opencode-go"

    def __init__(
        self,
        base_url_getter: Callable[[], str],
        api_key_getter: Callable[[], str | None],
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._base_url_getter = base_url_getter
        self._api_key_getter = api_key_getter
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        #: Modele, które odrzuciły ``thinking`` (400) — nie wysyłamy im tego pola ponownie.
        self._no_thinking_models: set[str] = set()

    def _should_disable_thinking(self, model: str) -> bool:
        """Czy wysłać ``thinking: {"type": "disabled"}`` dla tego modelu (env może wyłączyć)."""
        if os.environ.get("CHARMY_THINKING_DISABLED", "1").strip().lower() in {"0", "false", "no", "off"}:
            return False
        low = model.lower()
        if low in self._no_thinking_models:
            return False
        return any(low.startswith(prefix) for prefix in _THINKING_TOGGLE_PREFIXES)

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(transport=self._transport, trust_env=False)
        return self._client

    def base_url(self) -> str:
        return (self._base_url_getter() or "").rstrip("/")

    def _headers(self, api_key: str, options: ChatOptions) -> dict[str, str]:
        companion = options.companion_id or "companion"
        session = options.session_id or "main"
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "x-opencode-session": f"charmy-{companion}-{session}",
            "User-Agent": USER_AGENT,
        }

    async def stream(self, messages: list[dict[str, str]], model: str, options: ChatOptions) -> AsyncIterator[str]:
        api_key = self._api_key_getter()
        if not api_key:
            raise LLMError(
                "missing_api_key",
                "Brak klucza API OpenCode Go.",
                "Dodaj klucz w panelu: Ustawienia → Konta i API (albo przełącz postać na Ollama).",
            )
        url = f"{self.base_url()}/openai/v1/chat/completions"
        headers = self._headers(api_key, options)
        timeout = httpx.Timeout(connect=10.0, read=options.timeout, write=20.0, pool=10.0)
        client = self._get_client()
        disable_thinking = self._should_disable_thinking(model)
        try:
            for attempt in range(2):
                payload: dict[str, Any] = {
                    "model": model,
                    "messages": messages,
                    "stream": True,
                    "temperature": options.temperature,
                    "max_tokens": options.max_tokens,
                }
                if disable_thinking:
                    payload["thinking"] = {"type": "disabled"}
                async with client.stream("POST", url, headers=headers, json=payload, timeout=timeout) as resp:
                    if (
                        resp.status_code == 400
                        and disable_thinking
                        and attempt == 0
                    ):
                        body = await resp.aread()
                        detail = body.decode("utf-8", "replace")
                        if "thinking" in detail.lower():
                            # Gateway nie umie przedstawić tego pola dla tego modelu — zapamiętaj
                            # i ponów bez niego (pierwsze wywołanie traci tylko jeden RTT).
                            disable_thinking = False
                            self._no_thinking_models.add(model)
                            logger.info("Model %s odrzucił thinking=disabled – ponawiam bez pola", model)
                            continue
                        raise map_opencode_status(400, detail)
                    if resp.status_code != 200:
                        body = await resp.aread()
                        raise map_opencode_status(resp.status_code, body.decode("utf-8", "replace"))
                    async for chunk in _iter_sse_content(resp):
                        yield chunk
                    return
        except LLMError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMError(
                "llm_timeout",
                f"OpenCode Go nie odpowiedziało w wyznaczonym czasie ({options.timeout:.0f} s).",
                "Zwiększ timeout, wybierz szybszy model lub przełącz na Ollama.",
            ) from exc
        except httpx.ConnectError as exc:
            raise LLMError(
                "provider_unreachable",
                "Nie można połączyć się z OpenCode Go.",
                "Sprawdź połączenie z internetem lub przełącz postać na Ollama.",
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMError(
                "provider_unreachable",
                f"Błąd połączenia z OpenCode Go: {exc.__class__.__name__}.",
                "Sprawdź połączenie z internetem lub przełącz postać na Ollama.",
            ) from exc

    async def list_models(self, api_key: str | None = None) -> list[str]:
        key = api_key or self._api_key_getter()
        if not key:
            raise LLMError(
                "missing_api_key",
                "Brak klucza API OpenCode Go.",
                "Dodaj klucz w panelu: Ustawienia → Konta i API.",
            )
        url = f"{self.base_url()}/v1/models"
        opts = ChatOptions(companion_id="companion", session_id="models")
        client = self._get_client()
        try:
            resp = await client.get(url, headers=self._headers(key, opts), timeout=httpx.Timeout(10.0, connect=5.0))
        except httpx.TimeoutException as exc:
            raise LLMError("llm_timeout", "OpenCode Go nie odpowiedziało przy pobieraniu listy modeli.") from exc
        except httpx.HTTPError as exc:
            raise LLMError("provider_unreachable", "Nie można połączyć się z OpenCode Go.") from exc
        if resp.status_code != 200:
            raise map_opencode_status(resp.status_code, resp.text)
        try:
            data = resp.json()
        except ValueError:
            return []
        items = data.get("data") if isinstance(data, dict) else None
        models: list[str] = []
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    models.append(item["id"])
        return models

    async def test(self, model: str, options: ChatOptions, api_key: str | None = None) -> TestResult:
        key = (api_key or "").strip() or self._api_key_getter()
        if not key:
            return TestResult(
                False,
                "Brak klucza API OpenCode Go. Dodaj klucz w panelu: Ustawienia → Konta i API.",
            )
        t0 = time.perf_counter()
        models: list[str] = []
        try:
            models = await self.list_models(api_key=key)
        except LLMError as exc:
            if exc.code in {"unauthorized", "payment_required", "forbidden", "missing_api_key"}:
                return TestResult(False, exc.display)
            # lista modeli jest best-effort – testujemy właściwe chat completions
            models = []
        test_opts = ChatOptions(
            temperature=0.0,
            max_tokens=12,
            timeout=min(options.timeout, 20.0),
            companion_id=options.companion_id,
            session_id="test",
        )
        # Osobny, tymczasowy klient z kluczem z override (nie zapisujemy go i nie ruszamy stanu).
        temp_provider = OpenCodeGoProvider(lambda: self.base_url(), lambda: key, transport=self._transport)
        try:
            text = await temp_provider.complete(
                [
                    {"role": "system", "content": "You are a connection test. Reply with a short greeting."},
                    {"role": "user", "content": "Say OK."},
                ],
                model,
                test_opts,
            )
        except LLMError as exc:
            return TestResult(False, exc.display)
        finally:
            await temp_provider.aclose()
        latency = int((time.perf_counter() - t0) * 1000)
        detail = f"Połączono z OpenCode Go; model `{model}` odpowiedział w {latency} ms."
        snippet = " ".join(text.split())[:60]
        if snippet:
            detail += f' Odpowiedź: "{snippet}"'
        if models and model not in models:
            detail += " Uwaga: modelu nie ma na liście dostępnych modeli."
        return TestResult(True, detail, latency)

    async def check(self, model: str) -> tuple[bool, str]:
        try:
            models = await self.list_models()
        except LLMError as exc:
            return False, exc.display
        if models and model not in models:
            return True, f"OpenCode Go dostępne; model `{model}` spoza listy ({len(models)} modeli)."
        return True, f"OpenCode Go dostępne; model `{model}` gotowy."

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


# --------------------------------------------------------------------------- Mock
_MOCK_CHAT_LINES = [
    {"ja": "ふうん、そういうことね。", "gloss": "Hmm, I see.", "emotion": "thinking", "intensity": 0.4, "motion": "think"},
    {"ja": "まあ、悪くないんじゃない？", "gloss": "Well, not bad, I guess.", "emotion": "teasing", "intensity": 0.6, "motion": "nod"},
]


class MockProvider(LLMProvider):
    """Deterministyczny provider lokalny do testów i developmentu (bez sieci)."""

    name = "mock"

    def __init__(
        self,
        *,
        delay: float = 0.0,
        autonomy_speak: bool | None = None,
        responder: Callable[[list[dict[str, str]]], str] | None = None,
    ):
        self.delay = delay
        self.autonomy_speak = autonomy_speak
        self.responder = responder
        self.calls: list[list[dict[str, str]]] = []
        self.last_messages: list[dict[str, str]] = []
        self.last_model: str | None = None

    # -- helpers
    def _mode(self, messages: list[dict[str, str]]) -> str:
        system = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
        if "MEMORY_EXTRACTOR" in system:
            return "extract"
        if "AUTONOMY_DIRECTOR" in system:
            return "director"
        return "chat"

    def _build_reply(self, messages: list[dict[str, str]]) -> str:
        if self.responder is not None:
            return self.responder(messages)
        mode = self._mode(messages)
        if mode == "extract":
            return self._extract_reply(messages)
        if mode == "director":
            speak = self.autonomy_speak
            if speak is None:
                speak = os.environ.get("CHARMY_MOCK_AUTONOMY_SPEAK", "").strip().lower() in {"1", "true", "yes"}
            if speak:
                return json.dumps(
                    {
                        "speak": True,
                        "reason": "mock: feels like a good moment",
                        "lines": [
                            {
                                "ja": "……まだ起きてたの？",
                                "gloss": "...You're still awake?",
                                "emotion": "soft",
                                "intensity": 0.5,
                                "motion": "think",
                            }
                        ],
                    },
                    ensure_ascii=False,
                )
            return json.dumps({"speak": False, "reason": "mock: staying quiet"}, ensure_ascii=False)
        return "\n".join(json.dumps(line, ensure_ascii=False) for line in _MOCK_CHAT_LINES)

    @staticmethod
    def _extract_reply(messages: list[dict[str, str]]) -> str:
        user_content = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                user_content = msg.get("content", "")
                break
        match = re.search(r"^USER:\s*(.*)$", user_content, re.MULTILINE)
        user_text = match.group(1).strip() if match else ""
        facts: list[dict[str, Any]] = []
        m = re.search(
            r"(?:mam na imię|nazywam się|my name is|i am|jestem)\s+([A-ZĄĆĘŁŃÓŚŹŻ][\wąćęłńóśźż-]+)",
            user_text,
            re.IGNORECASE,
        )
        if m:
            facts.append({"subject": "user", "predicate": "name", "value": m.group(1), "importance": 0.9, "confidence": 0.9})
        m = re.search(r"(?:nie lubię|i don'?t like|i do not like)\s+([^.,!?;]+)", user_text, re.IGNORECASE)
        if m:
            facts.append({"subject": "user", "predicate": "dislikes", "value": m.group(1).strip(), "importance": 0.7})
        else:
            m = re.search(r"(?:lubię|i like|i love)\s+([^.,!?;]+)", user_text, re.IGNORECASE)
            if m:
                facts.append({"subject": "user", "predicate": "likes", "value": m.group(1).strip(), "importance": 0.7})
        payload: dict[str, Any] = {
            "facts": facts,
            "episodes": ([{"summary": user_text[:160], "valence": 0.0, "importance": 0.3}] if user_text else []),
            "state_delta": {"affinity": 0.01},
            "open_loops": [],
        }
        return json.dumps(payload, ensure_ascii=False)

    # -- interface
    async def stream(self, messages: list[dict[str, str]], model: str, options: ChatOptions) -> AsyncIterator[str]:
        self.calls.append([dict(m) for m in messages])
        self.last_messages = [dict(m) for m in messages]
        self.last_model = model
        reply = self._build_reply(messages)
        mode = self._mode(messages)
        chunks = reply.splitlines(keepends=True) if mode == "chat" else [reply]
        for chunk in chunks:
            if self.delay:
                await asyncio.sleep(self.delay)
            yield chunk

    async def test(self, model: str, options: ChatOptions, api_key: str | None = None) -> TestResult:
        return TestResult(True, "Mock provider gotowy (bez połączenia sieciowego).", 1)

    async def check(self, model: str) -> tuple[bool, str]:
        return True, "Mock provider gotowy (bez połączenia sieciowego)."

    async def list_models(self) -> list[str]:
        return ["mock-charmy-1", "mock-charmy-2"]


# --------------------------------------------------------------------------- service
PROVIDER_DISPLAY = {"ollama": "Ollama", "opencode-go": "OpenCode Go", "mock": "Mock"}


class LLMService:
    """Rejestr providerów i wspólne zamykanie klientów HTTP."""

    def __init__(
        self,
        config: Config,
        settings: SettingsManager,
        providers: dict[str, LLMProvider] | None = None,
    ):
        self.config = config
        self.settings = settings
        self._providers: dict[str, LLMProvider] = {
            "ollama": OllamaProvider(config.ollama_base_url),
            "opencode-go": OpenCodeGoProvider(
                base_url_getter=lambda: self.settings.global_values["opencode"]["baseUrl"],
                api_key_getter=self.settings.get_opencode_key,
            ),
            "mock": MockProvider(),
        }
        if providers:
            self._providers.update(providers)

    def get(self, name: str) -> LLMProvider:
        provider = self._providers.get(name)
        if provider is None:
            raise LLMError(
                "unknown_provider",
                f"Nieznany provider LLM: `{name}`.",
                "Dozwolone: ollama, opencode-go, mock.",
            )
        return provider

    async def aclose(self) -> None:
        for provider in self._providers.values():
            try:
                await provider.aclose()
            except Exception:  # pragma: no cover
                logger.debug("Błąd zamykania providera %s", provider.name, exc_info=True)
