"""Testy providerów LLM (httpx.MockTransport, bez sieci)."""

from __future__ import annotations

import json

import httpx
import pytest

from charmy_core.config import Config
from charmy_core.llm import (
    ChatOptions,
    LLMError,
    LLMService,
    MockProvider,
    OllamaProvider,
    OpenCodeGoProvider,
    map_opencode_status,
)
from charmy_core.parser import parse_lines
from charmy_core.settings import SettingsManager


def _sse(chunks: list[str]) -> bytes:
    parts = []
    for chunk in chunks:
        parts.append("data: " + json.dumps({"choices": [{"delta": {"content": chunk}}]}, ensure_ascii=False) + "\n\n")
    parts.append("data: [DONE]\n\n")
    return "".join(parts).encode("utf-8")


@pytest.mark.asyncio
async def test_ollama_stream_payload_and_parse() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(['{"ja":"やあ"', ',"gloss":"Hi","emotion":"happy","intensity":0.5}\n']))

    provider = OllamaProvider("http://ollama.test:11434", transport=httpx.MockTransport(handler))
    opts = ChatOptions(temperature=0.4, max_tokens=123)
    text = await provider.complete([{"role": "user", "content": "hej"}], "mistral:latest", opts)
    await provider.aclose()
    assert text == '{"ja":"やあ","gloss":"Hi","emotion":"happy","intensity":0.5}\n'
    assert len(seen) == 1
    req = seen[0]
    assert str(req.url) == "http://ollama.test:11434/v1/chat/completions"
    body = json.loads(req.content)
    assert body["model"] == "mistral:latest"
    assert body["stream"] is True
    assert body["max_tokens"] == 123
    assert body["options"]["num_predict"] == 123
    assert body["temperature"] == 0.4
    assert body["reasoning_effort"] == "none"
    lines = parse_lines(text)
    assert lines[0].gloss == "Hi"


@pytest.mark.asyncio
async def test_ollama_connection_error_maps_to_readable_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    provider = OllamaProvider("http://127.0.0.1:11434", transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError) as exc:
        await provider.complete([{"role": "user", "content": "x"}], "mistral:latest", ChatOptions())
    await provider.aclose()
    err = exc.value
    assert err.code == "ollama_unreachable"
    assert "Ollama" in err.message
    assert "Uruchom Ollama" in (err.hint or "")


@pytest.mark.asyncio
async def test_ollama_404_and_timeout() -> None:
    def handler_404(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": {"message": "model 'nope' not found"}})

    provider = OllamaProvider("http://ollama.test:11434", transport=httpx.MockTransport(handler_404))
    with pytest.raises(LLMError) as exc:
        await provider.complete([{"role": "user", "content": "x"}], "nope", ChatOptions())
    assert exc.value.code == "model_not_found"
    assert "ollama pull nope" in (exc.value.hint or "")
    await provider.aclose()

    def handler_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    provider2 = OllamaProvider("http://ollama.test:11434", transport=httpx.MockTransport(handler_timeout))
    with pytest.raises(LLMError) as exc2:
        await provider2.complete([{"role": "user", "content": "x"}], "mistral", ChatOptions(timeout=7))
    assert exc2.value.code == "llm_timeout"
    assert "7" in exc2.value.message
    await provider2.aclose()


@pytest.mark.asyncio
async def test_ollama_non_stream_json_fallback_and_tags() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "mistral:latest"}, {"name": "qwen3.8:27b"}]})
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"choices": [{"message": {"content": "OK"}}]},
        )

    provider = OllamaProvider("http://ollama.test:11434", transport=httpx.MockTransport(handler))
    assert await provider.complete([{"role": "user", "content": "x"}], "mistral:latest", ChatOptions()) == "OK"
    result = await provider.test("mistral:latest", ChatOptions(timeout=5))
    assert result.ok is True
    assert result.latency_ms is not None
    assert "mistral:latest" in result.detail
    missing = await provider.test("nonexistent:1b", ChatOptions(timeout=5))
    assert missing.ok is False
    assert "brak modelu" in missing.detail.lower()
    ok, detail = await provider.check("mistral")
    assert ok is True
    ok2, detail2 = await provider.check("nonexistent")
    assert ok2 is False
    await provider.aclose()


@pytest.mark.asyncio
async def test_opencode_headers_url_and_stream() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/v1/models"):
            return httpx.Response(200, json={"data": [{"id": "gpt-5-mini"}, {"id": "claude-x"}]})
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(["Hello", " world"]))

    provider = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go/",
        api_key_getter=lambda: "sk-secret-key-abcdef123456",
        transport=httpx.MockTransport(handler),
    )
    opts = ChatOptions(temperature=0.2, max_tokens=50, timeout=15, companion_id="kana", session_id="sess42")
    text = await provider.complete([{"role": "user", "content": "hi"}], "gpt-5-mini", opts)
    assert text == "Hello world"
    req = seen[0]
    assert str(req.url) == "https://opencode.test/inference/go/openai/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-secret-key-abcdef123456"
    assert req.headers["x-opencode-session"] == "charmy-kana-sess42"
    assert req.headers["user-agent"] == "charmy-companion/0.1.0"
    body = json.loads(req.content)
    assert body["model"] == "gpt-5-mini"
    assert body["max_tokens"] == 50
    assert body["temperature"] == 0.2

    models = await provider.list_models()
    assert models == ["gpt-5-mini", "claude-x"]
    models_req = seen[1]
    assert str(models_req.url) == "https://opencode.test/inference/go/v1/models"
    assert models_req.headers["authorization"].startswith("Bearer sk-secret")
    assert models_req.headers["user-agent"] == "charmy-companion/0.1.0"
    await provider.aclose()


@pytest.mark.asyncio
async def test_opencode_disables_thinking_for_supported_models(monkeypatch) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(["OK"]))

    provider = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go",
        api_key_getter=lambda: "sk-secret-key-abcdef123456",
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.delenv("CHARMY_THINKING_DISABLED", raising=False)
    for model in ("deepseek-v4.1-flash", "qwen3.8-flash", "glm-5.3-flash", "kimi-k3.2-flash"):
        assert await provider.complete([{"role": "user", "content": "hi"}], model, ChatOptions()) == "OK"
    for req in seen:
        assert json.loads(req.content)["thinking"] == {"type": "disabled"}
    # modele z innych rodzin (Gemini/OpenAI/Anthropic przez gateway) nie dostają tego pola
    seen.clear()
    for model in ("claude-haiku-5-5", "gemini-4-argon", "gpt-5.6-luna", "grok-4.7"):
        assert await provider.complete([{"role": "user", "content": "hi"}], model, ChatOptions()) == "OK"
    for req in seen:
        assert "thinking" not in json.loads(req.content)
    # env wyłącza cały mechanizm
    seen.clear()
    monkeypatch.setenv("CHARMY_THINKING_DISABLED", "0")
    assert await provider.complete([{"role": "user", "content": "hi"}], "deepseek-v4.1-flash", ChatOptions()) == "OK"
    assert "thinking" not in json.loads(seen[0].content)
    await provider.aclose()


@pytest.mark.asyncio
async def test_opencode_retries_without_thinking_when_gateway_rejects(monkeypatch) -> None:
    seen: list[dict] = []
    reject = {"done": False}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if "thinking" in body and not reject["done"]:
            return httpx.Response(
                400,
                json={
                    "type": "error",
                    "error": {
                        "type": "invalid_request_error",
                        "message": "thinking: cannot be represented by google; use scoped provider_options when the destination has an equivalent option",
                    },
                },
            )
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(["Fallback ", "OK"]))

    provider = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go",
        api_key_getter=lambda: "sk-secret-key-abcdef123456",
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.delenv("CHARMY_THINKING_DISABLED", raising=False)
    text = await provider.complete([{"role": "user", "content": "hi"}], "qwen-special-via-google", ChatOptions())
    assert text == "Fallback OK"
    assert len(seen) == 2
    assert seen[0]["thinking"] == {"type": "disabled"} and "thinking" not in seen[1]
    # model został zapamiętany: kolejne wywołanie nie wysyła już thinking (1 request)
    seen.clear()
    reject["done"] = True
    assert await provider.complete([{"role": "user", "content": "hi"}], "qwen-special-via-google", ChatOptions()) == "Fallback OK"
    assert len(seen) == 1 and "thinking" not in seen[0]
    # błąd 400 bez wzmianki o thinking nadal mapuje się na llm_error
    def bad_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"message": "bad temperature"}})

    bad = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go",
        api_key_getter=lambda: "sk-secret-key-abcdef123456",
        transport=httpx.MockTransport(bad_handler),
    )
    with pytest.raises(LLMError) as exc:
        await bad.complete([{"role": "user", "content": "hi"}], "deepseek-v4.1-flash", ChatOptions())
    assert exc.value.code == "llm_error" and exc.value.status == 400
    await provider.aclose()
    await bad.aclose()


@pytest.mark.asyncio
async def test_opencode_missing_key_and_api_key_override_no_save() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/v1/models"):
            return httpx.Response(200, json={"data": [{"id": "gpt-5-mini"}]})
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(["OK"]))

    stored = {"key": None}
    provider = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go",
        api_key_getter=lambda: stored["key"],
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LLMError) as exc:
        await provider.complete([{"role": "user", "content": "x"}], "gpt-5-mini", ChatOptions())
    assert exc.value.code == "missing_api_key"
    ok, detail = await provider.check("gpt-5-mini")
    assert ok is False and "Brak klucza" in detail

    result = await provider.test("gpt-5-mini", ChatOptions(timeout=10), api_key="sk-override-key-123456")
    assert result.ok is True
    assert result.latency_ms is not None
    assert stored["key"] is None  # override nie zapisuje klucza
    chat_reqs = [r for r in seen if r.url.path.endswith("/chat/completions")]
    assert chat_reqs and chat_reqs[0].headers["authorization"] == "Bearer sk-override-key-123456"
    await provider.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,code",
    [
        (401, "unauthorized"),
        (402, "payment_required"),
        (403, "forbidden"),
        (404, "model_not_found"),
        (429, "rate_limited"),
        (500, "provider_error"),
        (503, "provider_error"),
        (418, "llm_error"),
    ],
)
async def test_opencode_status_mapping(status: int, code: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": {"message": "nope"}})

    provider = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go",
        api_key_getter=lambda: "sk-secret-key-abcdef123456",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LLMError) as exc:
        await provider.complete([{"role": "user", "content": "x"}], "gpt-5-mini", ChatOptions())
    await provider.aclose()
    assert exc.value.code == code
    assert exc.value.status == status
    assert "sk-secret" not in exc.value.message
    assert map_opencode_status(status, "x").code == code


@pytest.mark.asyncio
async def test_opencode_connect_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    provider = OpenCodeGoProvider(
        base_url_getter=lambda: "https://opencode.test/inference/go",
        api_key_getter=lambda: "sk-key-1234567890",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LLMError) as exc:
        await provider.complete([{"role": "user", "content": "x"}], "gpt-5-mini", ChatOptions())
    assert exc.value.code == "provider_unreachable"
    result = await provider.test("gpt-5-mini", ChatOptions())
    assert result.ok is False
    await provider.aclose()


@pytest.mark.asyncio
async def test_mock_provider_modes_and_valid_json() -> None:
    provider = MockProvider(autonomy_speak=True)
    chat = await provider.complete([{"role": "system", "content": "normal"}, {"role": "user", "content": "hej"}], "mock", ChatOptions())
    lines = parse_lines(chat)
    assert len(lines) == 2
    assert all(line.ja and line.gloss for line in lines)

    extraction = await provider.complete(
        [
            {"role": "system", "content": "MEMORY_EXTRACTOR ..."},
            {"role": "user", "content": "USER: Mam na imię Łukasz i lubię herbatę.\nASSISTANT (ja): へえ。\n"},
        ],
        "mock",
        ChatOptions(),
    )
    data = json.loads(extraction)
    assert {"predicate": "name", "value": "Łukasz"}.items() <= data["facts"][0].items()
    assert any(f["predicate"] == "likes" and "herbat" in f["value"] for f in data["facts"])

    director = await provider.complete(
        [{"role": "system", "content": "AUTONOMY_DIRECTOR ..."}, {"role": "user", "content": "TRIGGER: return"}],
        "mock",
        ChatOptions(),
    )
    decision = json.loads(director)
    assert decision["speak"] is True
    assert parse_lines(json.dumps(decision["lines"][0], ensure_ascii=False))

    silent = MockProvider(autonomy_speak=False)
    decision2 = json.loads(
        await silent.complete([{"role": "system", "content": "AUTONOMY_DIRECTOR"}, {"role": "user", "content": "x"}], "mock", ChatOptions())
    )
    assert decision2 == {"speak": False, "reason": "mock: staying quiet"}
    result = await provider.test("mock", ChatOptions())
    assert result.ok is True and result.latency_ms == 1


def test_llm_service_registry_and_injection(tmp_path) -> None:
    cfg = Config(repo_root=tmp_path, data_dir=tmp_path / "data", packs_dir=tmp_path / "packs")
    settings = SettingsManager(cfg)
    custom = MockProvider(autonomy_speak=True)
    service = LLMService(cfg, settings, providers={"mock": custom})
    assert service.get("mock") is custom
    assert service.get("ollama").name == "ollama"
    assert service.get("opencode-go").name == "opencode-go"
    with pytest.raises(LLMError) as exc:
        service.get("nope")
    assert exc.value.code == "unknown_provider"


def test_map_opencode_expired_key_gives_actionable_hint():
    body = '{"error":{"type":"authentication_error","code":"api_key_expired","message":"This API key has expired."}}'
    err = map_opencode_status(401, body)
    assert err.code == "unauthorized"
    assert "api_key_expired" in err.message
    assert "API keys" in (err.hint or "")


def test_map_opencode_404_hints_valid_model_ids():
    err = map_opencode_status(404, '{"error":{"message":"model not found"}}')
    assert err.code == "model_not_found"
    assert "deepseek-v4.1-flash" in (err.hint or "")
    assert "Ollama" in (err.hint or "")
