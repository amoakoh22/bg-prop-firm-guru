# Handover — BG Prop Firm Guru (100% Free Cloud MT5 Runner)

**Last updated:** 2026-12-07 (Africa/Accra, UTC+0)  
**Repository:** `amoakoh22/bg-prop-firm-guru` (public repo → unlimited \$0/month GitHub Actions minutes)  
**Live Dashboard:** `https://amoakoh22.github.io/bg-terminal/` (`amoakoh22/bg-terminal`)  
**Account:** Blue Guardian \$5K 1-Step Nano (`#…9761` on `BlueGuardian-Server`)  
**Status:** **LIVE & VERIFIED** (`mode=LIVE`, `trade_allowed=True`, 16 closed trades reconciled, \$5,005.98 balance/equity, +\$5.98 net P&L, 0 open positions as of `2026-12-07T04:00:28Z`).

---

## 1. Architecture Overview (Zero PC / Zero VPS / \$0/month)

BG Prop Firm Guru runs on the exact same proven cloud architecture as `amoakoh22/exness-bot`:

1. **Runner**: [`.github/workflows/bg-windows-cloud-247.yml`](.github/workflows/bg-windows-cloud-247.yml) on GitHub Actions `windows-latest` with concurrency lock (`bg-windows-cloud-247`, `cancel-in-progress: false`).
2. **Official Branded MT5 Terminal (Cached)**:
   - Silently installs Blue Guardian's official MQL5 CDN installer (`https://download.mql5.com/cdn/web/blue.guardian.limited/mt5/blueguardian5setup.exe`) into `C:\MT5-BlueGuardian` (`/auto /path:"C:\MT5-BlueGuardian"`).
   - Cached across runs under low-entropy key `mt5-bg-Windows-v2` (so `BlueGuardian-Server` is pre-loaded in `servers.dat` and future runs boot in ~45–60s).
3. **Algo Trading Enabled (`trade_allowed=True`, zero `retcode=10027`)**:
   - Before Python runs, the workflow writes a temporary ASCII (no-BOM) `C:\MT5-BlueGuardian\config\cloud_algo.ini` with runtime env credentials (`Login`, `Password`, `Server`) + `[Experts] Enabled=1, AllowLiveTrading=1, AllowDllImport=0, Account=0, Profile=0`.
   - Launches `terminal64.exe /portable /config:cloud_algo.ini`, waits 10s, **immediately deletes `cloud_algo.ini`**, and [`src/bot/bg_cloud_runner.py`](src/bot/bg_cloud_runner.py) attaches directly (`MT5_ATTACH`) with `trade_allowed=True`.
   - `BG_MT5_PASSWORD` is immediately wiped from `os.environ` inside `attach_mt5()`'s `finally:` block.
4. **Strategy & Risk Guards (Unchanged)**:
   - `bg_cloud_runner.py` reuses [`src/bot/observer.py`](src/bot/observer.py) and [`src/bot/london_orb.py`](src/bot/london_orb.py) (`london_orb` on `EURUSD`/`US30` + `nas_overnight` on `NAS100`) with all hard Blue Guardian prop-firm guards intact.
   - Wraps `mt5.history_deals_get(...)` in a `4 × 3s` retry loop with a `+1 day` server-TZ buffer (`now + 86400s`, covering Blue Guardian's NY+7 UTC+2/UTC+3 server clock) and exports scrubbed closed trades to `src/bot/logs/broker_trades.jsonl`.
5. **Private State Persistence & Public Dashboard Sync**:
   - Runtime state (`src/bot/state.json`, `src/bot/orb_state.json`, `src/bot/logs`) is persisted in **private GitHub Actions cache** (`bg-state-<run_id>`, restore-key `bg-state-`) — never committed to public git.
   - Public logs mask account IDs (`#…XXXX`) and balances (`bal=hidden eq=hidden`).
   - After each live or `--sync-only` run, [`src/windows/dashboard_build.py`](src/windows/dashboard_build.py) builds scrubbed `data.json`/`data.js` and publishes to `amoakoh22/bg-terminal` via `BG_TERMINAL_TOKEN` (preserving any `runs.json`).

---

## 2. Reliable 24/7 Scheduling (`cron-job.org` + GitHub `schedule:` Backup)

GitHub Actions' built-in `schedule:` cron can drop or delay jobs by hours on free tiers, so **4 `cron-job.org` jobs** (`Africa/Accra`, UTC+0) trigger `repository_dispatch` (`POST https://api.github.com/repos/amoakoh22/bg-prop-firm-guru/dispatches` with `{"event_type":"scheduled-bg"}`), while off-peak `schedule:` crons remain as secondary backup:

| `cron-job.org` Job | Schedule (Africa/Accra / UTC) | Auto-Selected Duration | Purpose |
|---|---|---|---|
| `BG 1 - London ORB` | Mon–Fri `07:53` | `250 min` (`07:53–12:03`) | London ORB (`EURUSD`, `US30`) — covers GMT & BST |
| `BG 2 - NAS Exit` | Mon–Fri `13:23` | `70 min` (`13:23–14:33`) | `nas_overnight` 09:30 NY time exit — covers EDT & EST |
| `BG 3 - ORB Time Exit` | Mon–Fri `19:53` | `15 min` (`19:53–20:08`) | `london_orb` 20:00 UTC time exit |
| `BG 4 - Reset + NAS Entry` | Sun–Thu `21:53` | `145 min` (`21:53–00:18`) | 22:00 UTC Accra daily reset + `nas_overnight` entry (18:15–19:15 NY) |

*(If triggered outside those 4 UTC hours — e.g. via `TEST RUN` — the workflow safely runs 1 single cycle and syncs `bg-terminal`.)*

---

## 3. Secrets & Variables (Names Only — Values Live in GitHub Secrets)

Configured in `amoakoh22/bg-prop-firm-guru → Settings → Secrets and variables → Actions`:

- **Required Secrets**:
  - `BG_MT5_LOGIN` — Blue Guardian MT5 login ID
  - `BG_MT5_PASSWORD` — Blue Guardian MT5 password
- **Optional Secrets**:
  - `BG_TERMINAL_TOKEN` — Fine-grained PAT scoped only to `amoakoh22/bg-terminal` (`Contents: Read and write`) for live dashboard publishing
  - `NTFY_TOPIC` — ntfy.sh topic for trade/error push notifications
  - `HC_PING_URL` — Healthchecks.io ping URL
- **Optional Repository Variables**:
  - `BG_MT5_SERVER` — defaults to `BlueGuardian-Server`
  - `BG_MT5_INSTALLER_URL` — defaults to `https://download.mql5.com/cdn/web/blue.guardian.limited/mt5/blueguardian5setup.exe`
- **External `cron-job.org` Token**:
  - Fine-grained PAT `cronjob-dispatch-trigger` (`Contents: Read and write` on `amoakoh22/exness-bot` and `amoakoh22/bg-prop-firm-guru`).
  - **Renewal reminder:** expires **`2027-03-07`** — rotate before expiry and update the `Authorization: Bearer ...` header in `cron-job.org`.

---

## 4. Manual Operations & Quick Commands

- **Refresh live dashboard without placing orders**:  
  Run **Actions → `BG Prop Firm Guru Free Cloud 24/7` → Run workflow** with `dry_run: false`, `sync_only: true`, `duration_minutes: 0` (or via CLI: `gh workflow run bg-windows-cloud-247.yml -R amoakoh22/bg-prop-firm-guru -f dry_run=false -f sync_only=true -f duration_minutes=0`).
- **Safe dry-run (forces `PAPER` mode, no orders, no dashboard push)**:  
  `gh workflow run bg-windows-cloud-247.yml -R amoakoh22/bg-prop-firm-guru -f dry_run=true -f sync_only=false -f duration_minutes=0`
- **Emergency stop (no new entries)**:  
  Set `"LIVE": false` in `src/bot/config.json` and push to `main` (or disable the 4 `BG` jobs in `cron-job.org` + disable the workflow in GitHub Actions).
- **Local tests & security checks**:  
  `python -m pytest src/bot/tests -v` (63 tests) and `bandit -r src/bot src/windows research/btc_nn -x "*/tests/*" -ll -ii`

---

## 5. Safety & Operational Rules

- **Single-instance rule**: Never run the legacy Windows PC Task Scheduler tasks or DigitalOcean droplet `mt5-bot.service` while the cloud runner is active (double-order risk on `#…9761`).
- **Secret hygiene**: Never commit `.env`, `accounts.dat`, `state.json`, or plaintext passwords/tokens. Pre-commit hook (`.githooks/pre-commit`), Gitleaks CI, and Bandit SAST guard `main`.
- **Prop-firm guards**: All hard Blue Guardian evaluation limits (daily stop \$100 internal / \$200 firm, trailing floor + \$100 buffer, 50% margin cap, \$100 portfolio risk, max 3 open / 3 new per day, 40% internal consistency, 22:00 UTC reset quiet window) remain enforced in `src/bot/core.py` and `src/bot/london_orb.py`.
