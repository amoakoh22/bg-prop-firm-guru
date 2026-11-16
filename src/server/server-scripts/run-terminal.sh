#!/bin/bash
set -uo pipefail
cd "/opt/mt5/wineprefix/drive_c/Program Files/MetaTrader 5"
export DISPLAY XAUTHORITY
printf '%s\n' "$DISPLAY" > /opt/mt5/logs/display
printf '%s\n' "$XAUTHORITY" > /opt/mt5/logs/xauthority-path
wine ./terminal64.exe /portable "$@" >> /opt/mt5/logs/terminal-wine.log 2>&1 &
terminal_pid=$!
stop() {
  trap '' TERM INT
  wine taskkill /im terminal64.exe >> /opt/mt5/logs/terminal-wine.log 2>&1 || true
  wait "$terminal_pid" || true
}
trap stop TERM INT
wait "$terminal_pid"
status=$?
wineserver -k
wineserver -w
exit "$status"
