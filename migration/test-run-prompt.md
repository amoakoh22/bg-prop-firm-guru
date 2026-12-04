# Test-run prompt (paste into the project to test the monitor once, safely)

Do a TEST run of the "blue-guardian-live-monitor" automation now, read-only, and show me the full message you WOULD send even if nothing is new (mark it "TEST"). Steps:
1. Decide which version applies: if the droplet bot is still the live trader, use the ORIGINAL droplet prompt (SSH, read-only commands only); if cutover is done, use the Windows-local prompt.
2. Run `python C:\BG\bot\bg_status.py --bot-dir C:\BG\bot` (or `--no-mt5` against a copy of the droplet logs if the PC terminal isn't set up yet). Do not restart anything during a test.
3. Check and print: services/tasks status, identity <BG_MT5_LOGIN>@BlueGuardian-Server, LIVE, trade_allowed, balance, equity, open positions, last live trade, rejections/errors, distance to $5,500, daily floor (anchor − $200), trailing floor (high − $300, locked at $5,000), and consistency from actual daily realized P&L per Accra day.
4. Cross-check against these known values (as of Nov 16, 2026, flat): balance $5,084.21; daily floor $4,884.21; trailing floor $4,837.70 (high $5,137.70); target gap $415.79; daily P&L Nov 9 +54.41, Nov 10 +64.05, Nov 11 +19.24, Nov 12 −26.14, Nov 13 −27.35; total +84.21; best day 76% → consistency NOT met. If any of your numbers differ and no new trade explains it, say so explicitly.
5. Confirm the QUIET logic: state whether a REAL (non-test) run at this time would have messaged me, and why.
6. Confirm only ONE machine has LIVE=true and its bot running (droplet `systemctl is-active mt5-bot.service` vs PC "BG Bot" task + config.json LIVE).
