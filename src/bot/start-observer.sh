#!/bin/bash
set -euo pipefail
export HOME=/opt/mt5 WINEPREFIX=/opt/mt5/wineprefix WINEDEBUG=-all
export DISPLAY="$(</opt/mt5/logs/display)"
export XAUTHORITY="$(</opt/mt5/logs/xauthority-path)"
exec 9>/opt/mt5/bot/logs/observer.lock
flock -n 9 || exit 1
exec wine 'C:\Python312\python.exe' 'Z:\opt\mt5\bot\observer.py'
