# BG keepalive (Task Scheduler "BG-Keepalive", every 2 min, hidden, LogonType Interactive).
# Self-heals the always-on engine: Blue Guardian MT5 terminal + "BG Bot" runner + hung observer.
# Never touches the Exness terminal (exact executable-path match), never places/closes trades.
# Respects an intentional stop: if the "BG Bot" task is Disabled, it does nothing for the bot.
$ErrorActionPreference = 'SilentlyContinue'
$B    = 'C:\BG\bot'
$term = 'C:\MT5\BlueGuardian\terminal64.exe'
$log  = Join-Path $B 'logs\keepalive.jsonl'
$STALE_S = 300

function Log($ev, $extra) {
    $o = [ordered]@{ utc = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'); event = $ev }
    if ($extra) { foreach ($k in $extra.Keys) { $o[$k] = $extra[$k] } }
    Add-Content -Path $log -Value ($o | ConvertTo-Json -Compress)
}
function Get-Terminal { Get-CimInstance Win32_Process -Filter "Name='terminal64.exe'" | Where-Object { $_.ExecutablePath -and ($_.ExecutablePath -ieq $term) } }
function Get-Observer { Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'BG\\bot\\observer\.py' } }
function Get-SummaryAge {
    $s = Get-ChildItem (Join-Path $B 'logs\summary-*.json') | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($s) { [int]((Get-Date) - $s.LastWriteTime).TotalSeconds } else { 999999 }
}

# 1. Blue Guardian terminal
if (-not (Get-Terminal)) {
    Start-ScheduledTask -TaskName 'BG-MT5-Autostart'
    Start-Sleep -Seconds 20
    if (-not (Get-Terminal)) { Start-Process -FilePath $term -ArgumentList '/portable' -WorkingDirectory (Split-Path $term) ; Start-Sleep -Seconds 20 }
    Log 'terminal_restarted' @{ ok = [bool](Get-Terminal) }
}

# 2. Bot runner / observer
$task = Get-ScheduledTask -TaskName 'BG Bot'
if (-not $task -or $task.State -eq 'Disabled') { exit 0 }

$obs = Get-Observer
$age = Get-SummaryAge
if (-not $obs) {
    if ($task.State -eq 'Running' -and $age -lt $STALE_S) { exit 0 }   # runner loop is inside its 15 s restart pause
    if ($task.State -eq 'Running') { Stop-ScheduledTask -TaskName 'BG Bot'; Start-Sleep -Seconds 3 }
    Start-ScheduledTask -TaskName 'BG Bot'
    Log 'bot_restarted' @{ reason = 'observer_not_running'; summary_age_s = $age }
} elseif ($age -gt $STALE_S) {
    # observer process alive but no heartbeat for 5+ minutes => hung; restart it cleanly
    Stop-ScheduledTask -TaskName 'BG Bot'
    $obs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Start-Sleep -Seconds 3
    Start-ScheduledTask -TaskName 'BG Bot'
    Log 'bot_restarted' @{ reason = 'heartbeat_stale'; summary_age_s = $age }
}
