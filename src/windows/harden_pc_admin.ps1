# Run ONCE in an elevated (Run as Administrator) PowerShell:
#   powershell -ExecutionPolicy Bypass -File C:\BG\bot\harden_pc_admin.ps1
# Applies the Windows-level always-on settings that need Administrator rights.
$ErrorActionPreference = "Continue"

Write-Host "1. Clock sync (Windows Time service)..."
Set-Service w32time -StartupType Automatic
Start-Service w32time
w32tm /resync /force

Write-Host "2. Power: never sleep/hibernate on AC, lid close does nothing on AC..."
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /h off
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg /setactive SCHEME_CURRENT

Write-Host "3. Network adapters: don't power them off to save energy..."
Get-NetAdapter -Physical | ForEach-Object { Disable-NetAdapterPowerManagement -Name $_.Name -NoRestart -ErrorAction SilentlyContinue }

Write-Host "4. Windows Update: no automatic restart while you are logged on..."
$au = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
New-Item -Path $au -Force | Out-Null
Set-ItemProperty -Path $au -Name "NoAutoRebootWithLoggedOnUsers" -Type DWord -Value 1

Write-Host "5. Auto-logon after any reboot (so the bot tasks start without you)..."
$al = Join-Path $env:TEMP "Autologon64.exe"
try {
    Invoke-WebRequest -Uri "https://live.sysinternals.com/Autologon64.exe" -OutFile $al -UseBasicParsing
    $sig = Get-AuthenticodeSignature -FilePath $al
    if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "CN=Microsoft Corporation") {
        Remove-Item -Path $al -Force -ErrorAction SilentlyContinue
        throw "Authenticode signature check failed (Status=$($sig.Status), Signer=$($sig.SignerCertificate.Subject))"
    }
    Write-Host "   Microsoft Sysinternals Autologon verified. Type your Windows password and click Enable (stored encrypted by Windows)."
    Start-Process -FilePath $al -ArgumentList "/accepteula" -Wait
} catch { Write-Host "   Could not download/verify Autologon: $($_.Exception.Message)" }

Write-Host "Done. Optional: in BIOS set 'Restore on AC Power Loss' = Power On."
