#!/usr/bin/env bash
# Instaluje środowiska Charmy (uv + Node/Electron) w repozytorium.
#
# Użycie:
#   scripts/install-envs.sh [--tts] [--voxcpm] [--desktop] [--all] [--print-plan]
#
#   (bez flag)     tylko rdzeń: uv sync --project services/core --extra asr
#   --tts          dodatkowo Qwen3-TTS: uv sync --project services/tts-qwen (~6 GB, torch CUDA)
#   --voxcpm       dodatkowo VoxCPM2:  uv sync --project services/tts-voxcpm (~6 GB, torch CUDA)
#   --desktop      zależności Electrona (npm install) + build (npm run build)
#   --all          --tts --voxcpm --desktop
#   --print-plan   tylko wypisz polecenia (nic nie instaluje) — do testów i podglądu
#
# Modele (Qwen3-TTS, VoxCPM2) pobierają się same przy pierwszej syntezie (HF cache);
# klucz OpenCode Go wpisujesz w panelu (Ustawienia globalne → Mózg i API).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
with_tts=0
with_voxcpm=0
with_desktop=0
plan_only=0

usage() {
  sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

for arg in "$@"; do
  case "$arg" in
    --tts) with_tts=1 ;;
    --voxcpm) with_voxcpm=1 ;;
    --desktop) with_desktop=1 ;;
    --all) with_tts=1; with_voxcpm=1; with_desktop=1 ;;
    --print-plan) plan_only=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "[install-envs] nieznany argument: $arg" >&2; usage >&2; exit 2 ;;
  esac
done

cd "$ROOT"

steps=()
steps+=("uv sync --project services/core --extra asr")
if [[ "$with_tts" == "1" ]]; then
  steps+=("uv sync --project services/tts-qwen")
fi
if [[ "$with_voxcpm" == "1" ]]; then
  if [[ -f "services/tts-voxcpm/pyproject.toml" ]]; then
    steps+=("uv sync --project services/tts-voxcpm")
  else
    echo "[install-envs] uwaga: brak services/tts-voxcpm — pomijam VoxCPM2" >&2
  fi
fi
if [[ "$with_desktop" == "1" ]]; then
  steps+=("(cd apps/desktop && npm install --no-audit --no-fund)")
  steps+=("(cd apps/desktop && npm run build)")
fi

if [[ "$plan_only" == "1" ]]; then
  echo "[install-envs] plan (bez wykonywania):"
  for step in "${steps[@]}"; do
    echo "  $step"
  done
  exit 0
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "[install-envs] brak uv w PATH — zainstaluj uv (https://docs.astral.sh/uv/) i spróbuj ponownie" >&2
  exit 1
fi

echo "[install-envs] katalog repo: $ROOT"
echo "[install-envs] rdzeń (Python 3.12 + FastAPI/ASR)"
uv sync --project services/core --extra asr

if [[ "$with_tts" == "1" ]]; then
  echo "[install-envs] Qwen3-TTS (~6 GB, pierwsza instalacja trwa kilka minut)"
  uv sync --project services/tts-qwen
fi
if [[ "$with_voxcpm" == "1" && -f "services/tts-voxcpm/pyproject.toml" ]]; then
  echo "[install-envs] VoxCPM2 (~6 GB)"
  uv sync --project services/tts-voxcpm
fi
if [[ "$with_desktop" == "1" ]]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "[install-envs] brak npm w PATH — zainstaluj Node.js 22+ i spróbuj ponownie" >&2
    exit 1
  fi
  echo "[install-envs] Electron + zależności desktop (npm install) i build"
  (cd apps/desktop && npm install --no-audit --no-fund && npm run build)
fi

echo
echo "[install-envs] gotowe. Kolejne kroki:"
echo "  1) scripts/install-desktop.sh --autostart   # wpis w menu + autostart (opcjonalnie)"
echo "  2) ./scripts/run.sh                         # uruchom Charmy"
echo "  3) w panelu: Ustawienia globalne → Mózg i API → wpisz klucz OpenCode Go (albo wybierz Ollamę)"
echo "  4) Ustawienia postaci → Głos → Kreator głosu (wgraj własny klip referencyjny)"
