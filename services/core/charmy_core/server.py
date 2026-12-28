"""Serwer FastAPI: ``GET /health`` i ``WS /ws`` z handshake ``hello`` → ``init``."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .config import VERSION, Config, load_config
from .llm import LLMProvider
from .orchestrator import Orchestrator
from .util import read_json

logger = logging.getLogger("charmy.server")

HELLO_TIMEOUT_S = 15.0


def cleanup_runtime_file(config: Config) -> None:
    """Usuwa ``runtime.json`` tylko jeśli należy do tego procesu (pid + token)."""
    try:
        data = read_json(config.runtime_path, default={})
        if (
            isinstance(data, dict)
            and data.get("pid") == os.getpid()
            and config.token
            and data.get("token") == config.token
        ):
            config.runtime_path.unlink(missing_ok=True)
    except OSError:  # pragma: no cover
        pass


def create_app(config: Config | None = None, providers: dict[str, LLMProvider] | None = None) -> FastAPI:
    """Tworzy aplikację FastAPI z orkiestratorem (testowalna przez ``TestClient``)."""
    cfg = config or load_config()
    orch = Orchestrator(cfg, providers=providers)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await orch.start()
        await orch.compute_health()
        try:
            yield
        finally:
            try:
                await orch.shutdown()
            finally:
                # Uvicorn po SIGTERM odtwarza sygnał i kończy proces bez powrotu do cli,
                # więc runtime.json usuwamy tutaj (w graceful shutdown lifespan).
                cleanup_runtime_file(cfg)

    app = FastAPI(
        lifespan=lifespan,
        title="charmy-core",
        version=VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.orchestrator = orch
    app.state.config = cfg

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "name": "charmy-core", "version": VERSION}

    async def _send_init(client: Any) -> None:
        await orch.hub.send_to(
            client,
            "init",
            {"version": VERSION, "snapshot": orch.build_snapshot(), "health": orch.health},
        )

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        try:
            try:
                raw = await asyncio.wait_for(ws.receive_text(), timeout=HELLO_TIMEOUT_S)
            except asyncio.TimeoutError:
                await ws.close(code=4401, reason="hello timeout")
                return
            except WebSocketDisconnect:
                return
            token: Any = None
            try:
                first = json.loads(raw)
            except ValueError:
                first = None
            if isinstance(first, dict) and first.get("type") == "hello" and isinstance(first.get("payload"), dict):
                token = first["payload"].get("token")
            if not cfg.token or not isinstance(token, str) or not hmac.compare_digest(token, cfg.token):
                await ws.close(code=4401, reason="unauthorized")
                return

            client = orch.hub.register(ws)
            try:
                await _send_init(client)
                while True:
                    try:
                        raw = await ws.receive_text()
                    except WebSocketDisconnect:
                        break
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        await orch._error(client, "invalid_json", "Wiadomość nie jest poprawnym JSON-em.")
                        continue
                    if not isinstance(msg, dict):
                        await orch._error(client, "invalid_message", "Wiadomość musi być obiektem JSON.")
                        continue
                    msg_type = msg.get("type")
                    payload = msg.get("payload")
                    if payload is None:
                        payload = {}
                    if msg_type == "ping":
                        await orch.hub.send_to(client, "pong", {})
                        continue
                    if msg_type == "hello":
                        # ponowne hello = ponowny init (idempotentne)
                        await _send_init(client)
                        continue
                    await orch.handle_message(client, msg_type, payload)
            finally:
                orch.hub.unregister(client)
                await client.close()
        except WebSocketDisconnect:
            return

    return app
