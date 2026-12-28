"""Entrypoint konsolowy ``charmyd``: port, token, runtime.json i serwer uvicorn."""

from __future__ import annotations

import contextlib
import dataclasses
import os
import secrets
import socket
import sys

import uvicorn

from .config import load_config
from .server import cleanup_runtime_file, create_app
from .util import atomic_write_json


def run(argv: list[str] | None = None) -> int:
    """Uruchamia rdzeń na ``127.0.0.1`` (port losowy lub ``CHARMY_CORE_PORT``)."""
    config = load_config()
    if config.port:
        port = config.port
    else:
        port = 0
    token = secrets.token_hex(24)
    config = dataclasses.replace(config, token=token, host="127.0.0.1", port=port)

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError as exc:
        sock.close()
        print(f"charmy-core: nie można zająć portu 127.0.0.1:{port}: {exc}", file=sys.stderr)
        return 1
    actual_port = int(sock.getsockname()[1])
    sock.setblocking(False)

    config.data_dir.mkdir(parents=True, exist_ok=True)
    runtime_path = config.runtime_path
    atomic_write_json(
        runtime_path,
        {"port": actual_port, "token": token, "pid": os.getpid()},
        mode=0o600,
    )

    app = create_app(config)
    uv_config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=actual_port,
        log_level="info",
        access_log=False,
        lifespan="on",
        # Kreator głosu (M3-04) wysyła klip audio jako base64 (limit 15 MB → ~20 MB base64).
        ws_max_size=32 * 1024 * 1024,
    )
    server = uvicorn.Server(uv_config)
    print(f"charmy-core: listening on http://127.0.0.1:{actual_port} (runtime: {runtime_path})", file=sys.stderr)
    exit_code = 0
    try:
        server.run(sockets=[sock])
    except KeyboardInterrupt:  # pragma: no cover
        exit_code = 0
    finally:
        with contextlib.suppress(OSError):
            sock.close()
        cleanup_runtime_file(config)
        if not server.started:
            exit_code = exit_code or 1
    return exit_code


def main(argv: list[str] | None = None) -> int:
    """Funkcja konsolowa dla skryptu ``charmyd``."""
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
