#!/usr/bin/env bash
# Buduje paczki dystrybucyjne Charmy przez electron-builder: AppImage + .deb (domyślnie)
# albo katalog z binarką (--dir). Wyniki trafiają do release/.
#
# Użycie:
#   scripts/package.sh [--appimage] [--deb] [--dir] [--print-plan]
#
# Co wchodzi do paczki:
#   * aplikacja Electrona (dist/ + dist-electron/ + ikona + uiohook-napi),
#   * runtime w resources/root: services/{core,tts-qwen,tts-voxcpm} (bez .venv), packs/companions,
#     tools/, scripts/,
#   * seed danych w resources/seed-data: data/voices/placeholder (jeśli istnieje w repo).
# Przy pierwszym uruchomieniu spakowana aplikacja kopiuje runtime do ~/.local/share/charmy/runtime
# i dane do ~/.local/share/charmy/data; `uv` (systemowy, w PATH) tworzy środowisko rdzenia przy
# pierwszym starcie (potrzebny internet), a modele TTS pobierają się przy pierwszej syntezie.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
targets=()
plan_only=0

usage() {
  sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

for arg in "$@"; do
  case "$arg" in
    --appimage) targets+=("AppImage") ;;
    --deb) targets+=("deb") ;;
    --dir) targets+=("dir") ;;
    --print-plan) plan_only=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "[package] nieznany argument: $arg" >&2; usage >&2; exit 2 ;;
  esac
done
if [[ ${#targets[@]} -eq 0 ]]; then
  targets=("AppImage" "deb")
fi

cd "$ROOT/apps/desktop"

if [[ "$plan_only" == "1" ]]; then
  echo "[package] plan (bez wykonywania):"
  echo "  (cd apps/desktop && npm install --no-audit --no-fund)   # jeśli brak node_modules/electron-builder"
  echo "  (cd apps/desktop && npm run build)"
  echo "  (cd apps/desktop && npx electron-builder --linux ${targets[*]} --publish never)"
  echo "  wyniki: release/"
  exit 0
fi

for tool in node npm npx uv; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "[package] brak $tool w PATH" >&2
    exit 1
  fi
done

if [[ ! -d node_modules ]]; then
  echo "[package] npm install…"
  npm install --no-audit --no-fund
fi
if [[ ! -x node_modules/.bin/electron-builder ]]; then
  echo "[package] doinstalowuję electron-builder…"
  npm install --save-dev --no-audit --no-fund electron-builder
fi

if [[ ! -d "$ROOT/data/voices/placeholder" ]]; then
  echo "[package] uwaga: brak data/voices/placeholder — paczka nie będzie miała seeda głosu referencyjnego" >&2
fi

echo "[package] build aplikacji (Vite + esbuild)"
npm run build

echo "[package] electron-builder: ${targets[*]}"
npx electron-builder --linux "${targets[@]}" --publish never

echo
echo "[package] gotowe — wyniki w release/:"
ls -lh "$ROOT/release" 2>/dev/null | sed -n '2,12p' || true
if command -v sha256sum >/dev/null 2>&1; then
  for f in "$ROOT"/release/*.AppImage "$ROOT"/release/*.deb; do
    [[ -f "$f" ]] && sha256sum "$f"
  done
fi
