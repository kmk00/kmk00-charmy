#!/usr/bin/env bash
# Automatyczne zrzuty ekranu M1 (patrz .docs/screenshots/README.md).
# Użycie: scripts/shoot.sh [katalog_wyjsciowy]   (domyślnie /tmp/charmy-shots)
# Wymaga: X11, działającej Ollamy z modelem domyślnym paczek, GPU dla TTS.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-/tmp/charmy-shots}"
cd "$ROOT"
mkdir -p data/logs

if [[ ! -f data/runtime.json ]]; then
  echo "[shoot] startuję rdzeń (autonomia wyłączona, log: /tmp/charmy-core-shoot.log)…"
  (CHARMY_AUTONOMY_DISABLE=1 uv run --project services/core charmyd > /tmp/charmy-core-shoot.log 2>&1 &)
  for _ in $(seq 1 80); do [[ -f data/runtime.json ]] && break; sleep 0.5; done
fi

if [[ ! -d apps/desktop/dist ]]; then
  echo "[shoot] buduję desktop…"
  (cd apps/desktop && npm run build:main >/dev/null && npx vite build >/dev/null)
fi

echo "[shoot] automatyzacja Electrona → $OUT"
cd apps/desktop
CHARMY_NO_SPAWN=1 CHARMY_SHOT_DIR="$OUT" CHARMY_SHOT_SCENARIO=m1 CHARMY_AUTO_QUIT=1 npx electron .
echo "[shoot] gotowe: $(ls "$OUT" | tr '\n' ' ')"
