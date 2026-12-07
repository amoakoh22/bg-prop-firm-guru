# How It Runs Now (Dec 7, 2026 — 100% Free Cloud Architecture)

**Runtime:** GitHub Actions `windows-latest` (`.github/workflows/bg-windows-cloud-247.yml`) — \$0/month on public repo `amoakoh22/bg-prop-firm-guru`, zero local PC or VPS dependency.

## Live Cloud Execution Flow
1. **Triggering (`cron-job.org` + GitHub `schedule:` backup)**:
   - Primary: 4 `cron-job.org` jobs (`Africa/Accra`, UTC+0) send `POST https://api.github.com/repos/amoakoh22/bg-prop-firm-guru/dispatches` with `{"event_type":"scheduled-bg"}`:
     - `07:53` Mon–Fri → `250 min` (`london_orb` window, covers GMT & BST)
     - `13:23` Mon–Fri → `70 min` (`nas_overnight` 09:30 NY exit, covers EDT & EST)
     - `19:53` Mon–Fri → `15 min` (`london_orb` 20:00 UTC time exit)
     - `21:53` Sun–Thu → `145 min` (`22:00 UTC` Accra daily reset + `nas_overnight` entry)
   - Secondary: off-peak GitHub Actions `schedule:` crons (`53 7`, `23 13`, `53 19`, `53 21` UTC).
   - Manual: `workflow_dispatch` supports `dry_run` (forces `PAPER`, no dashboard push) and `sync_only` (MT5 history sync + live `bg-terminal` publish, zero orders placed).
2. **MT5 Terminal Boot & Algo Trading (`trade_allowed=True`)**:
   - Restores cached official Blue Guardian MT5 (`C:\MT5-BlueGuardian`, installed from `blueguardian5setup.exe`, cache key `mt5-bg-Windows-v2`).
   - Writes temporary ASCII `C:\MT5-BlueGuardian\config\cloud_algo.ini` with runtime env `Login`, `Password`, `Server` + `[Experts] Enabled=1, AllowLiveTrading=1, AllowDllImport=0, Account=0, Profile=0`.
   - Pre-starts `terminal64.exe /portable /config:cloud_algo.ini` for 10s, immediately deletes `cloud_algo.ini`, and attaches via `src/bot/bg_cloud_runner.py` (wiping `BG_MT5_PASSWORD` from `os.environ` in `finally:`).
3. **Trading Cycle (`src/bot/bg_cloud_runner.py` → `observer.py` → `london_orb.py`)**:
   - Warms up broker deal history via `history_deals_get` (`4 × 3s` retry + `+1 day` server-TZ buffer) and exports scrubbed closed trades to `src/bot/logs/broker_trades.jsonl`.
   - Runs 15-second `observer.cycle()` loops for the session duration: verifies identity `<BG_MT5_LOGIN>@BlueGuardian-Server/USD`, updates balance high-water mark & Accra daily anchor, enforces all Blue Guardian prop-firm guards (`migration/AGENTS.md` §4), and executes `london_orb` (`EURUSD`, `US30`, magic `619001`) + `nas_overnight` (`NAS100`, magic `619002`) when `config.json` `LIVE=true` and `trade_allowed=True`.
   - Stops `terminal64.exe` cleanly on exit.
4. **State & Live Dashboard (`amoakoh22/bg-terminal`)**:
   - Persists `src/bot/state.json`, `src/bot/orb_state.json`, and `src/bot/logs` in **private GitHub Actions cache** (`bg-state-*`) — never committed to public git.
   - Runs `src/windows/dashboard_build.py` and pushes scrubbed `data.json`/`data.js` + UI to `amoakoh22/bg-terminal` (`https://amoakoh22.github.io/bg-terminal/`) using `BG_TERMINAL_TOKEN`.

**Guards:** see `migration/AGENTS.md` §4 (daily stop \$100 internal vs \$200 firm, trailing floor + \$100 buffer, 50% margin cap, \$100 portfolio risk, worst case anchor − \$150, max 3 open / 3 new per day, one per symbol, 40% internal consistency, reset quiet window, profit target pause, `KILL` file).

**Retired legacy hosts (must remain stopped while cloud runner is live):**
- Windows PC Task Scheduler (`src/windows/run-bg-bot.ps1`, `dashboard_sync.ps1`)
- DigitalOcean droplet (`src/server/systemd/mt5-bot.service`, Wine/Xvfb)
