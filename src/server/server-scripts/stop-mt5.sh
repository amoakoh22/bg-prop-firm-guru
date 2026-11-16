#!/bin/bash
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then
  exec runuser -u mt5 -- /opt/mt5/stop-mt5.sh
fi
export HOME=/opt/mt5 WINEPREFIX=/opt/mt5/wineprefix WINEDEBUG=-all
export DISPLAY="$(</opt/mt5/logs/display)"
export XAUTHORITY="$(</opt/mt5/logs/xauthority-path)"
wine taskkill /im terminal64.exe
wineserver -w
