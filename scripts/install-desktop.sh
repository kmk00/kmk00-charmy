#!/usr/bin/env bash
# Instaluje integrację z pulpitem dla Charmy (XDG, bez roota):
#   * wpis w menu aplikacji (~/.local/share/applications/charmy.desktop),
#   * ikonę (~/.local/share/icons/hicolor/256x256/apps/charmy.png),
#   * opcjonalnie autostart przy logowaniu (~/.config/autostart/charmy.desktop).
#
# Użycie:
#   scripts/install-desktop.sh                  # wpis w menu + ikona (bez autostartu)
#   scripts/install-desktop.sh --autostart      # jw. + włącz autostart
#   scripts/install-desktop.sh --no-autostart   # jw. + wyłącz autostart (jeśli był)
#   scripts/install-desktop.sh --uninstall      # usuń wpis, ikonę i autostart
#   scripts/install-desktop.sh --status         # pokaż stan bez zmian
#
# Szanuje XDG_DATA_HOME i XDG_CONFIG_HOME (łatwe testowanie w izolowanym katalogu).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XDG_DATA_HOME="${XDG_DATA_HOME:-${HOME:-/tmp}/.local/share}"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME:-/tmp}/.config}"
APP_DIR="$XDG_DATA_HOME/applications"
ICON_DIR="$XDG_DATA_HOME/icons/hicolor/256x256/apps"
AUTOSTART_DIR="$XDG_CONFIG_HOME/autostart"
DESKTOP_FILE="$APP_DIR/charmy.desktop"
ICON_FILE="$ICON_DIR/charmy.png"
AUTOSTART_FILE="$AUTOSTART_DIR/charmy.desktop"
SRC_ICON="$ROOT/apps/desktop/build/icon.png"
RUN_SH="$ROOT/scripts/run.sh"

usage() {
  sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

desktop_entry() {
  local autostart="${1:-0}"
  cat <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Charmy
Comment=Desktop anime companion (Live2D/VRM, japanski glos TTS, pamiec)
Exec="$RUN_SH"
Path=$ROOT
Icon=charmy
Terminal=false
Categories=AudioVideo;Utility;
StartupNotify=false
StartupWMClass=charmy
EOF
  if [[ "$autostart" == "1" ]]; then
    printf 'X-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=8\n'
  fi
}

install_menu() {
  if [[ ! -f "$SRC_ICON" ]]; then
    echo "[install-desktop] brak ikony: $SRC_ICON" >&2
    exit 1
  fi
  if [[ ! -f "$RUN_SH" ]]; then
    echo "[install-desktop] brak skryptu uruchamiającego: $RUN_SH" >&2
    exit 1
  fi
  chmod +x "$RUN_SH"
  mkdir -p "$APP_DIR" "$ICON_DIR"
  install -m 0644 "$SRC_ICON" "$ICON_FILE"
  desktop_entry 0 > "$DESKTOP_FILE"
  chmod 0644 "$DESKTOP_FILE"
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
  fi
  echo "[install-desktop] menu:  $DESKTOP_FILE"
  echo "[install-desktop] ikona: $ICON_FILE"
  echo "[install-desktop] Exec:  \"$RUN_SH\" (Path: $ROOT)"
}

enable_autostart() {
  mkdir -p "$AUTOSTART_DIR"
  desktop_entry 1 > "$AUTOSTART_FILE"
  chmod 0644 "$AUTOSTART_FILE"
  echo "[install-desktop] autostart WŁĄCZONY: $AUTOSTART_FILE"
}

disable_autostart() {
  rm -f "$AUTOSTART_FILE"
  echo "[install-desktop] autostart wyłączony (usunięto $AUTOSTART_FILE)"
}

uninstall_all() {
  rm -f "$DESKTOP_FILE" "$ICON_FILE" "$AUTOSTART_FILE"
  rmdir --ignore-fail-on-non-empty "$APP_DIR" "$ICON_DIR" "$AUTOSTART_DIR" 2>/dev/null || true
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
  fi
  echo "[install-desktop] usunięto wpis w menu, ikonę i autostart (jeśli istniały)"
}

status() {
  local missing=0
  for pair in "menu:$DESKTOP_FILE" "ikona:$ICON_FILE" "autostart:$AUTOSTART_FILE"; do
    local label="${pair%%:*}" file="${pair#*:}"
    if [[ -f "$file" ]]; then
      echo "$label: zainstalowany ($file)"
    else
      echo "$label: brak ($file)"
      [[ "$label" == "autostart" ]] || missing=1
    fi
  done
  return 0
}

action="install"
autostart="keep"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --autostart) autostart="on"; shift ;;
    --no-autostart) autostart="off"; shift ;;
    --uninstall) action="uninstall"; shift ;;
    --status) action="status"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "[install-desktop] nieznany argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ "$action" == "uninstall" ]]; then
  uninstall_all
  exit 0
fi
if [[ "$action" == "status" ]]; then
  status
  exit 0
fi

install_menu
if [[ "$autostart" == "on" ]]; then
  enable_autostart
elif [[ "$autostart" == "off" ]]; then
  disable_autostart
fi
