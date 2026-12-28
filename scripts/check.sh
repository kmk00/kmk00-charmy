#!/usr/bin/env bash
# Testy i typecheck całego repozytorium.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "== Core: pytest =="
uv run --project services/core pytest -q

echo "== Desktop: typecheck + build =="
cd apps/desktop
npx tsc --noEmit -p tsconfig.json
npm run build:main >/dev/null
npx vite build >/dev/null
echo "== OK =="
