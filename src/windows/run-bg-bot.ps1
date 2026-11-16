# Starts the Blue Guardian strategy bot on Windows (equivalent of mt5-bot.service + start-observer.sh).
# Run from Task Scheduler task "BG Bot": At log on + "Restart on failure every 1 minute", "Run only when user is logged on"
# (MT5 IPC needs the same interactive desktop session as the terminal).
$ErrorActionPreference = 'Stop'
$env:BG_BOT_DIR   = 'C:\BG\bot'                                   # adjust
$env:BG_MT5_PATH  = 'C:\MT5\BlueGuardian\terminal64.exe'          # the BLUE GUARDIAN terminal, not Exness
$env:BG_MT5_PORTABLE = '1'                                        # 1 if that terminal is started with /portable
Set-Location $env:BG_BOT_DIR
# single-instance lock (like flock in start-observer.sh)
$lock = Join-Path $env:BG_BOT_DIR 'logs\observer.lock'
New-Item -ItemType Directory -Force -Path (Join-Path $env:BG_BOT_DIR 'logs') | Out-Null
$fs = [System.IO.File]::Open($lock, 'OpenOrCreate', 'ReadWrite', 'None')   # throws if another instance holds it
try { & python.exe (Join-Path $env:BG_BOT_DIR 'observer.py') } finally { $fs.Close() }
