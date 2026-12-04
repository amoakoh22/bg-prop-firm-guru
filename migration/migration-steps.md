# Moving the live trader: droplet → Samuel's Windows PC (safe, ordered)

**Golden rule: the PC and the droplet must never both trade LIVE.** Two bots on the same account = double orders, double risk, and broken guards. At every moment exactly one of these is true: droplet `config.json` LIVE true + `mt5-bot.service` running, OR PC `config.json` LIVE true + "BG Bot" task running. Never both.

All times Africa/Accra (UTC+0). Grok Bot subscription ends **Nov 17, 2026** — the droplet bot keeps trading by itself after that; only the monitoring/alerts stop until the Antigravity routine is live.

## When positions can be open (avoid cutover then)
| Strategy | Possible open exposure (Accra) |
|---|---|
| london_orb | Mon–Fri ~08:00 (range) → entries 09:00–12:00 → time exit 20:00 |
| nas_overnight | Tue, Wed, Thu entry 23:15–00:15 → time exit 14:30 next day (i.e. Tue 23:15 → Fri 14:30 can be open) |
| Daily reset | 22:00 (bot has a ±2 min quiet window) |
**Best cutover window: weekend** — Friday after 20:00 (london_orb time exit) until Monday 07:30, while flat. Second best: a Monday 20:30–21:50 (no nas entry on Monday night) — still only if flat. Never cut over Tue–Thu 23:15 → next day 14:30 or 07:30–20:00 on weekdays.

## Phase 0 — Prepare the PC (no risk; droplet stays live)
1. **Separate MT5 install for Blue Guardian.** If Exness MT5 already lives in `C:\Program Files\MetaTrader 5`, install Blue Guardian's MT5 into its own folder, e.g. `C:\MT5\BlueGuardian`, and start it with `terminal64.exe /portable` (matches the droplet, which runs `/portable`). Log in to <BG_MT5_LOGIN> / BlueGuardian-Server with the Blue Guardian-provided password (type it in MT5 only; never store it in the project; never change it). Tick "Save password".
   - Logging in from the PC while the droplet is also logged in is allowed by MT5 (multiple sessions), but keep **Algo Trading OFF** on the PC terminal for now.
2. **Python:** install Python **3.12 64-bit** from python.org ("Add to PATH"). Then `py -3.12 -m pip install MetaTrader5 pywinauto`. (The droplet uses Wine `C:\Python312\python.exe` with the same package; numpy comes with MetaTrader5.)
3. **Bot folder:** create `C:\BG\bot`; copy `files/bot/*` (code + tests), then copy `files/windows/observer.py` over `observer.py`, plus `bg_status.py`, `autotrade_watchdog_win.py`, `run-bg-bot.ps1`. Create `C:\BG\bot\logs`.
4. **Port paths (Wine → native):**
   | Droplet | PC |
   |---|---|
   | `Z:\opt\mt5\bot\observer.py` via `wine C:\Python312\python.exe` | `C:\BG\bot\observer.py` via native `python.exe` |
   | hard-coded `C:\Program Files\MetaTrader 5\terminal64.exe` (inside Wine prefix `/opt/mt5/wineprefix`) | env `BG_MT5_PATH=C:\MT5\BlueGuardian\terminal64.exe` (patched observer) |
   | `/opt/mt5/bot/logs/*` | `C:\BG\bot\logs\*` (bot uses paths relative to its folder) |
   | `autotrade_watchdog.py` (xdotool, DISPLAY/XAUTHORITY) | `autotrade_watchdog_win.py` (pywinauto, window title contains <BG_MT5_LOGIN>) |
   | `mt5-bot.service` (Restart=on-failure 15 s) | Task Scheduler "BG Bot": trigger *At log on* of Samuel's user, action `powershell -ExecutionPolicy Bypass -File C:\BG\bot\run-bg-bot.ps1`, settings: *If the task fails, restart every 1 minute, up to 999 times*, *Do not stop if running longer than…* unticked, *Run only when user is logged on* (MT5 IPC needs the same desktop session) |
   | `mt5-autotrade-watchdog.timer` (every 2 min) | Task "BG AutoTrading Watchdog": every 2 minutes, `py -3.12 C:\BG\bot\autotrade_watchdog_win.py`, env `BG_BOT_DIR=C:\BG\bot` |
   | `/opt/mt5/bot/KILL` | `C:\BG\bot\KILL` (empty file blocks new entries) |
5. **PC hygiene:** Power plan → never sleep/hibernate, screen off is fine; disable "Turn off this device to save power" on the network adapter; set Windows Update active hours and pause updates during weekdays or schedule restarts for Saturday; enable auto-login or keep the user logged in (tasks run at logon); timezone **(UTC+00:00) Monrovia, Reykjavik / Accra**, "Set time automatically" ON (the bot uses UTC epoch internally, so only clock accuracy matters, but logs/reports are read in Accra time); stable power (UPS strongly recommended) and internet. An unattended PC that reboots or sleeps leaves SL/TP at the broker (safe) but misses time exits and new entries.
6. Run the unit tests: `cd C:\BG\bot && py -3.12 -m pytest tests -q` (pip install pytest).

## Phase 1 — Paper shadow on the PC while the droplet is LIVE (1–3 days)
7. Copy a fresh `state.json` and `orb_state.json` from the droplet (read-only `scp`) into `C:\BG\bot`. Set PC `config.json` → `"LIVE": false`. Keep PC terminal Algo Trading OFF.
8. Start "BG Bot" manually. Check `logs\signals.jsonl` and `logs\summary-*.json`: mode PAPER, identity <BG_MT5_LOGIN>@BlueGuardian-Server, ticks fresh, the same signals/rejections as the droplet's logs for the same London window. The paper engine never sends orders when LIVE is false (Engine is created with `mt5=None`).
   - Note: in PAPER mode the PC's orb_state will mark days as handled; that's why step 11 re-copies orb_state from the droplet at cutover.
9. Run test-run-prompt.md in Antigravity (droplet version) to prove the routine.

## Phase 2 — Cutover (weekend, flat) — Samuel performs the droplet step
10. Confirm flat: droplet summary shows `positions: 0`, `orders: 0`; MT5 shows no open trades. If anything is open, wait.
11. **Samuel stops the droplet bot:** `ssh root@<DROPLET_IP>` then `systemctl stop mt5-bot.service mt5-autotrade-watchdog.timer` and `systemctl disable mt5-bot.service mt5-autotrade-watchdog.timer` (keeps the code; does not touch /opt/binance-bot or ufw; no reboot). Optionally also set droplet `config.json` LIVE false so an accidental restart cannot trade: edit `/opt/mt5/bot/config.json` → `"LIVE": false`. Verify `systemctl is-active mt5-bot.service` → `inactive`.
12. Stop "BG Bot" on the PC. Copy the droplet's final `state.json` + `orb_state.json` (anchor $5,084.21, high $5,137.70 carry over) and, for history, `logs/paper_trades.jsonl`, `logs/live_trades.jsonl`, `logs/summary-*.json` into `C:\BG\bot` (overwrite the paper-shadow copies).
13. PC `config.json` → `"LIVE": true`. In the Blue Guardian MT5 terminal: Tools → Options → Expert Advisors → tick "Allow algorithmic trading", untick "Disable algorithmic trading when the account has been changed" and "…when the profile has been changed"; press **Algo Trading** (Ctrl+E) so it is green. Never press it in the Exness terminal by accident — check the window title shows <BG_MT5_LOGIN>.
14. Start "BG Bot", then enable "BG AutoTrading Watchdog".

## Phase 3 — Verify (same day, before Monday 08:00)
15. `py -3.12 C:\BG\bot\bg_status.py --bot-dir C:\BG\bot` shows: LIVE true, mode LIVE, identity correct, trade_allowed true, balance $5,084.21 (or current), anchor/high carried, daily_floor and trailing_floor as expected, no `orb_error`. `logs\signals.jsonl` events `started` with `LIVE: true`.
16. Droplet: `mt5-bot.service` inactive and disabled. Only one LIVE bot.
17. Switch the Antigravity automation to the Windows-local prompt. Watch the first Monday London window (08:00–12:00) and the first Tue night nas entry closely.

## Rollback (keep for at least 2 weeks before dropping the droplet)
- Trigger: PC bot crashes repeatedly, IPC fails, AutoTrading won't stay on, or the PC can't stay up.
- Only while flat (or let SL/TP handle open trades and accept the bot won't time-exit): stop "BG Bot" and disable both tasks, set PC `config.json` LIVE false, turn PC Algo Trading OFF; copy PC `state.json`/`orb_state.json`/logs back to `/opt/mt5/bot/` (owner `mt5:mt5`, mode 600); set droplet LIVE true; `systemctl enable --now mt5-bot.service mt5-autotrade-watchdog.timer`.
- Before deleting the droplet, back up `/opt/mt5/bot` (code, state, logs) to the PC. The droplet also hosts /opt/binance-bot — dropping the droplet affects that bot too; decide separately.

## If an open position exists at a forced cutover
Do not close it to migrate. Prefer to wait. If you must: positions carry broker-side SL/TP (london_orb has SL+TP; nas_overnight has SL only and relies on the 14:30 time exit). The PC bot adopts positions with magic 619001/619002 on startup (`adopt_live`) and will manage the time exit, as long as orb_state.json was copied after the droplet bot was stopped.
