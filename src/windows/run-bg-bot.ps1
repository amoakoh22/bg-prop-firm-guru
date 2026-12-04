# Starts the Blue Guardian strategy bot on Windows (equivalent of mt5-bot.service: Restart=always, RestartSec=15).
# Run (hidden) from Task Scheduler task "BG Bot" with LogonType Interactive (MT5 IPC needs the user's desktop session).
# The loop restarts observer.py whenever it exits for any reason; bg_keepalive.ps1 restarts this script if it dies.
$ErrorActionPreference = 'Stop'
$env:BG_BOT_DIR      = 'C:\BG\bot'
$env:BG_MT5_PATH     = 'C:\MT5\BlueGuardian\terminal64.exe'   # the BLUE GUARDIAN terminal, never Exness
$env:BG_MT5_PORTABLE = '1'
Set-Location $env:BG_BOT_DIR
New-Item -ItemType Directory -Force -Path (Join-Path $env:BG_BOT_DIR 'logs') | Out-Null
$runlog = Join-Path $env:BG_BOT_DIR 'logs\runner.log'
$py     = Join-Path $env:BG_BOT_DIR '.venv\Scripts\python.exe'
$obs    = Join-Path $env:BG_BOT_DIR 'observer.py'

# single-instance lock (like flock in start-observer.sh); throws if another runner holds it
$lock = Join-Path $env:BG_BOT_DIR 'logs\observer.lock'
$fs = [System.IO.File]::Open($lock, 'OpenOrCreate', 'ReadWrite', 'None')
try {
    while ($true) {
        $ts = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        Add-Content -Path $runlog -Value "[$ts] starting observer.py"
        & $py $obs 2>> (Join-Path $env:BG_BOT_DIR 'logs\observer_stderr.log')
        $rc = $LASTEXITCODE
        $ts = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        Add-Content -Path $runlog -Value "[$ts] observer.py exited rc=$rc; restarting in 15s"
        Start-Sleep -Seconds 15
    }
} finally { $fs.Close() }
