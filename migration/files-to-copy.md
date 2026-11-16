# Files to copy

## Included in this package (`files/`) — secrets: none (checked, see bottom)
| Path in package | Origin | Purpose on the PC |
|---|---|---|
| `files/bot/*.py`, `start-observer.sh`, `config.json`, `README.md` | droplet `/opt/mt5/bot/` (copied read-only Nov 16, 2026) | The bot. `config.json` has no secrets (LIVE, PHASE, account-created date, reset, risk). Set LIVE false on the PC until cutover. `README.md` is the bot's original (outdated "read-only release" text) — keep for history. |
| `files/bot/tests/*.py` | `/opt/mt5/bot/tests/` | 58 unit tests (all pass with the Windows observer, run on the box) |
| `files/windows/observer.py` (+ `observer-windows.patch`) | new | Replaces `bot/observer.py` on Windows: terminal path from `BG_MT5_PATH` |
| `files/windows/bg_status.py` | new | Read-only status + correct Accra-day P&L/consistency (used by the routine) |
| `files/windows/autotrade_watchdog_win.py`, `run-bg-bot.ps1` | new | Windows replacements for the watchdog timer and mt5-bot.service |
| `files/state/state.json`, `orb_state.json` | `/opt/mt5/bot/` Nov 16 08:11 Accra | Snapshot only — **re-copy fresh at cutover** (anchor, high, handled days, open positions) |
| `files/bot/logs-sample/` | `/opt/mt5/bot/logs/` | live_trades.jsonl, paper_trades.jsonl (incl. broker_close), watchdog log, latest summaries — history for journal/monitoring |
| `files/systemd/*` | `/etc/systemd/system/` | Reference + rollback (mt5.service, mt5-bot.service, watchdog .service/.timer, drop-in) |
| `files/server-scripts/*` | `/opt/mt5/` | start/stop/run-terminal.sh, safe-start.ini (login number + server only, no password), smoke-test.py — reference/rollback |

## Copy at cutover from the droplet (fresh, read-only `scp`, after the droplet bot is stopped)
- `/opt/mt5/bot/state.json`, `/opt/mt5/bot/orb_state.json`
- `/opt/mt5/bot/logs/live_trades.jsonl`, `paper_trades.jsonl`, `summary-*.json`, `paper_summary-*.json`, `autotrade_watchdog.jsonl`
- Optional: `signals.jsonl*` (~26 MB rotating debug log; not needed)

## Research (Grok Bot box, `/workspace`) — copy for strategy work, not needed to trade
- `/workspace/bg-*.md` (9 reports: backtest results, GBM validation, LLM backtest, LLM-NVIDIA, port plan, round 4, strategy search 1–3) and `/workspace/blueguardian-dryrun-design-2026-11-08.md`
- `/workspace/bg2/` (205 MB: ORB/NAS research code `strats.py`, `eng.py`, `nano.py`, `hold*.py`, M15 data CSVs/pickles)
- Large research dirs (copy only if needed): `bg-backtest/` 263 MB, `bg-strategy-search/` 328 MB, `bg-llm/` 1.1 GB, `bg-gbm/` 34 MB, `bg-round4/` 20 MB, `bg-llm-nvidia/` 2.4 MB, `bg-observer-build/`.
- The planned GitHub repo staging at `/workspace/bg-github-repo/` bundles code + research (size-filtered) + this package.

## NEVER copy
- `/opt/mt5/wineprefix/` (Wine prefix; contains the terminal's saved credentials `accounts.dat` and broker data) — install MT5 fresh on Windows and log in by hand.
- `/opt/mt5/secrets/`, any `accounts.dat`, `common.ini.bak`, the Blue Guardian credentials email.
- `/workspace/secrets/nvidia_api_key.txt` → set env var `NVIDIA_API_KEY` yourself on the PC.
- `/home/box/.ssh/binance_droplet` (SSH private key) — use your own key.
- Anything under `/opt/binance-bot`.
- `bot-backup-*` folders and `london_orb.py.pre80` on the droplet (older versions).
