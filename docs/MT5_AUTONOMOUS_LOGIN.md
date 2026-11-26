# Autonomous MT5 Terminal Login & Setup (Windows)

Reusable playbook for setting up any MetaTrader 5 bot (Exness, Blue Guardian, etc.) on Windows without manual GUI clicks or plaintext passwords on disk.

## 1. Store Credentials in a Windows DPAPI Vault
Store secrets outside any git repo at `$env:USERPROFILE\.agents-secrets\<bot>_vault.clixml` using `ConvertTo-SecureString` + `Export-Clixml` (encrypted per Windows user via DPAPI):

```powershell
$vaultDir  = Join-Path $env:USERPROFILE ".agents-secrets"
$vaultPath = Join-Path $vaultDir "<bot>_vault.clixml"
New-Item -ItemType Directory -Force -Path $vaultDir | Out-Null

$pwSec = ConvertTo-SecureString '<PASSWORD>' -AsPlainText -Force
[PSCustomObject]@{
    MT5_LOGIN         = "<LOGIN>"
    MT5_PASSWORD_SEC  = $pwSec
    MT5_SERVER        = "<SERVER>"
    MT5_TERMINAL_PATH = "C:\MT5\<Broker>\terminal64.exe"
    MT5_PORTABLE      = "1"
} | Export-Clixml -Path $vaultPath
```

Load at runtime in memory only via `vault_load.ps1` (`Marshal.SecureStringToBSTR` → process env var, never echoed or committed).

## 2. Isolated Portable MT5 Install
Never share a terminal folder between brokers/accounts:
- Copy `terminal64.exe`, `MetaEditor64.exe`, `metatester64.exe`, `Terminal.ico`, and `Sounds\` into a dedicated folder (e.g. `C:\MT5\BlueGuardian`).
- **Never** copy `Config\`, `Bases\`, `Profiles\`, or `accounts.dat` from another broker's install.
- Always launch with `/portable` so all config and `accounts.dat` stay self-contained in that folder.

## 3. Why Task Scheduler (`LogonType Interactive`) Is Required
- Processes spawned directly from a non-interactive agent shell are killed when that shell exits, and MT5's IPC named pipe (`MetaTrader5.initialize()`) fails with `(-10005, 'IPC timeout')` across different desktop sessions/integrity levels.
- Always launch MT5 and the bot via Task Scheduler with **`LogonType Interactive`** ("Run only when user is logged on").

## 4. Autonomous Login Flow
1. **If the broker server is already in `config\servers.dat`:**
   - Write a temporary `%TEMP%\init.ini` with `[Common] Login=...`, `Password=...`, `Server=...`, `KeepPrivate=0` and `[Experts] Enabled=0`.
   - Launch `terminal64.exe /portable /config:"%TEMP%\init.ini"` via an interactive Scheduled Task, wait ~10s for MT5 to encrypt and save `accounts.dat`, then immediately delete `%TEMP%\init.ini`.
2. **If the broker server is NOT in `config\servers.dat` yet (e.g. fresh install):**
   - MT5 will not connect until the broker is looked up in MetaQuotes' directory.
   - Use `pywinauto` (inside an interactive Scheduled Task):
     - Open **File → Open an Account** (`UIA` backend on `File` → `Open an Account` avoids `ReadProcessMemory` errors on MT5's owner-drawn menu).
     - Enter the broker name in `Edit` (`id=10814`), click **Find your company** (`id=10815`), select the result in `SysListView32` (`id=10729`), click **Next >** (`id=12324`).
     - Select **Connect with an existing trade account** (`id=10469`), fill Login (`id=10137`) and Password (`id=10138`) from the DPAPI vault, verify Server (`id=10139`), and click **Finish** (`id=12325`).
3. **Verify:** Run `mt5.initialize(path=..., portable=True)` inside an interactive Scheduled Task and confirm `account_info().login` and `account_info().server` match.
