#!/usr/bin/env bash
# Uruchamia aplikację desktop. Electron sam wystartuje rdzeń (uv run charmyd),
# jeśli nie działa jeszcze żaden.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p data/logs
cd apps/desktop
if [[ ! -d node_modules ]]; then
  echo "[run] npm install…"
  npm install --no-audit --no-fund
fi
npm run build:main
npx vite build
exec npx electron .
