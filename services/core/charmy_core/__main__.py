"""Pozwala uruchomić rdzeń przez ``python -m charmy_core``."""

from .cli import main

if __name__ == "__main__":  # pragma: no cover - entrypoint
    raise SystemExit(main())
