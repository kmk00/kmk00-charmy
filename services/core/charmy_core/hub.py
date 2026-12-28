"""Hub klientów WebSocket: kolejka per klient i broadcast do wszystkich."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any

logger = logging.getLogger("charmy.hub")


class Client:
    """Autoryzowany klient WS z własną kolejką wysyłania (zachowuje kolejność)."""

    def __init__(self, ws: Any, client_id: int):
        self.ws = ws
        self.id = client_id
        self.active = True
        self._queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=4000)
        self._writer = asyncio.create_task(self._write_loop(), name=f"ws-writer-{client_id}")

    def send(self, msg_type: str, payload: dict[str, Any]) -> None:
        """Kolejkuje wiadomość (nieblokujące)."""
        if not self.active:
            return
        try:
            self._queue.put_nowait({"type": msg_type, "payload": payload})
        except asyncio.QueueFull:  # pragma: no cover - wolny klient
            logger.warning("Kolejka klienta %s pełna – pomijam wiadomość %s", self.id, msg_type)

    async def _write_loop(self) -> None:
        try:
            while True:
                msg = await self._queue.get()
                if msg is None:
                    break
                await self.ws.send_json(msg)
        except asyncio.CancelledError:
            raise
        except Exception:
            # klient rozłączony – kończymy cicho
            self.active = False

    async def close(self) -> None:
        """Zamyka kolejkę i task zapisujący."""
        self.active = False
        with contextlib.suppress(asyncio.QueueFull):
            self._queue.put_nowait(None)
        if not self._writer.done():
            try:
                await asyncio.wait_for(self._writer, timeout=1.0)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                self._writer.cancel()
                with contextlib.suppress(BaseException):
                    await self._writer


class Hub:
    """Rejestr podłączonych klientów i broadcast."""

    def __init__(self) -> None:
        self._clients: dict[int, Client] = {}
        self._seq = 0

    def register(self, ws: Any) -> Client:
        self._seq += 1
        client = Client(ws, self._seq)
        self._clients[client.id] = client
        return client

    def unregister(self, client: Client) -> None:
        self._clients.pop(client.id, None)

    @property
    def clients(self) -> list[Client]:
        return list(self._clients.values())

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def broadcast(self, msg_type: str, payload: dict[str, Any]) -> None:
        """Wysyła wiadomość do wszystkich autoryzowanych klientów."""
        for client in list(self._clients.values()):
            client.send(msg_type, payload)

    async def send_to(self, client: Client | None, msg_type: str, payload: dict[str, Any]) -> None:
        """Wysyła wiadomość tylko do jednego klienta."""
        if client is not None:
            client.send(msg_type, payload)

    async def close_all(self) -> None:
        for client in list(self._clients.values()):
            await client.close()
        self._clients.clear()
