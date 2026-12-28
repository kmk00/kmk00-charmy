#!/usr/bin/env bash
# Automatyczne zrzuty ekranu (patrz .docs/screenshots/README.md).
# Użycie: scripts/shoot.sh [katalog_wyjsciowy] [scenariusz: m1|interact|autonomy]
#   (domyślnie /tmp/charmy-shots i m1)
# Wymaga: X11, działającej Ollamy z modelem domyślnym paczek, GPU dla TTS
# (dla interact dodatkowo xdotool).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-/tmp/charmy-shots}"
SCENARIO="${2:-m1}"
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

if [[ "$SCENARIO" == "interact" ]]; then
  export CHARMY_SHOT_INTERACTIVE=1
fi

echo "[shoot] automatyzacja Electrona (scenariusz: $SCENARIO) → $OUT"
cd apps/desktop
CHARMY_NO_SPAWN=1 CHARMY_SHOT_DIR="$OUT" CHARMY_SHOT_SCENARIO="$SCENARIO" CHARMY_AUTO_QUIT=1 npx electron .
echo "[shoot] gotowe: $(ls "$OUT" | tr '\n' ' ')"
