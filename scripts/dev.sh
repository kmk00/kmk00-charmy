#!/usr/bin/env bash
# Tryb deweloperski: rdzeń + Vite dev server (HMR) + Electron.
# Rdzeń wystartuje ręcznie tutaj (CHARMY_NO_SPAWN=1 dla Electrona).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p data/logs

cleanup() {
  [[ -n "${CORE_PID:-}" ]] && kill "$CORE_PID" 2>/dev/null || true
  [[ -n "${VITE_PID:-}" ]] && kill "$VITE_PID" 2>/dev/null || true
  [[ -n "${VITE_WRAP:-}" ]] && kill "$VITE_WRAP" 2>/dev/null || true
}
trap cleanup EXIT

if [[ ! -d apps/desktop/node_modules ]]; then
  echo "[dev] npm install…"
  (cd apps/desktop && npm install --no-audit --no-fund)
fi

echo "[dev] startuję rdzeń (log: data/logs/core.dev.log)…"
CHARMY_AUTONOMY_DISABLE="${CHARMY_AUTONOMY_DISABLE:-1}" uv run --project services/core charmyd > data/logs/core.dev.log 2>&1 &
CORE_PID=$!
for _ in $(seq 1 60); do [[ -f data/runtime.json ]] && break; sleep 0.5; done

echo "[dev] startuję Vite dev server (log: data/logs/vite.dev.log)…"
(cd apps/desktop && npm run build:main >/dev/null && exec npx vite --port 5273 --strictPort > ../../data/logs/vite.dev.log 2>&1) &
VITE_WRAP=$!

cd apps/desktop
npx wait-on tcp:5273
echo "[dev] startuję Electron…"
CHARMY_DEV=1 CHARMY_NO_SPAWN=1 npx electron .
