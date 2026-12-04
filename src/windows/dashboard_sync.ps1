$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $root ".venv\Scripts\python.exe"
$env:BG_MT5_PATH = 'C:\MT5\BlueGuardian\terminal64.exe'
$env:BG_MT5_PORTABLE = '1'
# Read-only status snapshot (runs in the interactive session, so MT5 IPC works); used by the dashboard and the monitor
$ErrorActionPreference = "Continue"
& $py (Join-Path $root "bg_status.py") --bot-dir $root 2>$null | Out-File (Join-Path $root "logs\status_latest.json") -Encoding utf8
$ErrorActionPreference = "Stop"
& $py (Join-Path $root "dashboard_build.py")
& (Join-Path $root "dashboard_publish.ps1")
