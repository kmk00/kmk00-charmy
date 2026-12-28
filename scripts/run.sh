#!/usr/bin/env bash
# Uruchamia aplikację desktop Charmy. Działa z terminala i z dwukliku (.desktop),
# gdzie PATH bywa okrojony i nie ma terminala na komunikaty błędów.
# Electron sam wystartuje rdzeń (uv run charmyd), jeśli nie działa jeszcze żaden.
set -uo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
cd "$ROOT"
mkdir -p data/logs
LOG="$ROOT/data/logs/run.log"
INTERACTIVE=0
if [[ -t 1 ]]; then
  INTERACTIVE=1
else
  # Dwuklik (Terminal=false w .desktop): całe wyjście i błędy trafiają do logu.
  exec >>"$LOG" 2>&1
fi

log() {
  local line
  line="[$(date -Iseconds 2>/dev/null || date)] [run] $*"
  if [[ "$INTERACTIVE" == "1" ]]; then
    echo "[run] $*"
    echo "$line" >> "$LOG"
  else
    echo "$line"
  fi
}

fail() {
  log "BŁĄD: $*"
  if [[ "$INTERACTIVE" == "0" ]]; then
    if command -v zenity >/dev/null 2>&1; then
      zenity --error --title="Charmy" --no-markup \
        --text="Nie udało się uruchomić Charmy.\n\n$*\n\nSzczegóły w logu: $LOG" >/dev/null 2>&1 || true
    elif command -v notify-send >/dev/null 2>&1; then
      notify-send "Charmy — błąd uruchomienia" "$* (log: $LOG)" >/dev/null 2>&1 || true
    fi
  fi
  exit 1
}

# GUI na Cinnamon/Linux często ma minimalny PATH — dodaj typowe lokalizacje narzędzi.
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
for dir in "$HOME"/.local/share/pi-node/*/bin "$HOME"/.nvm/versions/node/*/bin "$HOME"/.local/share/fnm/aliases/default/bin; do
  [[ -d "$dir" ]] && PATH="$dir:$PATH"
done
export PATH

command -v npm >/dev/null 2>&1 || fail "Brak npm w PATH — zainstaluj Node.js 22+ (albo uruchom ./scripts/install-envs.sh --all)."
command -v npx >/dev/null 2>&1 || fail "Brak npx w PATH — zainstaluj Node.js 22+."
command -v uv >/dev/null 2>&1 || fail "Brak uv w PATH — zainstaluj uv (https://docs.astral.sh/uv/) albo uruchom ./scripts/install-envs.sh."

log "start: $ROOT (DISPLAY=${DISPLAY:-brak}, PATH ok)"

if [[ ! -d apps/desktop/node_modules ]]; then
  log "brak apps/desktop/node_modules — uruchamiam npm install (pierwszy start może potrwać)…"
  (cd apps/desktop && npm install --no-audit --no-fund) || fail "npm install nie powiódł się (sprawdź internet i log)."
fi

log "buduję aplikację (main + Vite)…"
(cd apps/desktop && npm run build:main && npx vite build) || fail "Build aplikacji nie powiódł się."

log "uruchamiam Electron…"
cd apps/desktop
exec npx electron .
