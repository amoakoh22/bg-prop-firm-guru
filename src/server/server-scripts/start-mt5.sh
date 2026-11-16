#!/bin/bash
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then
  exec runuser -u mt5 -- /opt/mt5/start-mt5.sh "$@"
fi
export HOME=/opt/mt5 WINEPREFIX=/opt/mt5/wineprefix WINEARCH=win64
export WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
exec 9>/opt/mt5/logs/mt5.lock
flock -n 9 || { echo "MT5 launcher is already running" >&2; exit 1; }
exec xvfb-run -a -e /opt/mt5/logs/xvfb.log -s "-screen 0 1280x800x24 -nolisten tcp" /opt/mt5/run-terminal.sh "$@"
