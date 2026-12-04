# How it runs now (Nov 16, 2026)

**Host:** DigitalOcean droplet <DROPLET_IP> (also hosts an unrelated Binance bot in /opt/binance-bot — never touch). User `mt5`.

**Processes**
1. `mt5.service` → `/opt/mt5/start-mt5.sh` → `xvfb-run` → `run-terminal.sh` → `wine terminal64.exe /portable /config:Z:\opt\mt5\safe-start.ini` (login <BG_MT5_LOGIN>, BlueGuardian-Server; password saved by the terminal, never read by code).
2. `mt5-bot.service` → `start-observer.sh` → Wine `C:\Python312\python.exe Z:\opt\mt5\bot\observer.py`. One 15-second cycle: connect via `MetaTrader5.initialize`, verify identity <BG_MT5_LOGIN>@BlueGuardian-Server/USD, rebuild balance history and the highest closed balance from deals, advance the Accra trading day (22:00 reset, anchor = max(balance, equity), flat-startup init), run `risk_guard`, then `london_orb.Engine.step` (ORB + nas_overnight, paper shadows, live execution only when `config.json` LIVE is true AND terminal `trade_allowed`). Writes `state.json`, `orb_state.json`, `logs/signals.jsonl` (rotating 5 MB × 5), `logs/summary-<day>.json`, `logs/paper_summary-<date>.json`, `logs/paper_trades.jsonl` (entries/exits incl. broker_close), `logs/live_trades.jsonl` (order_check/order_send results, time exits).
3. `mt5-autotrade-watchdog.timer` every 2 min → `autotrade_watchdog.py`: if LIVE and fresh summary says `trade_allowed` False → one xdotool Ctrl+E per incident, recheck after 45 s.

**Order path:** `send_live` → `order_check` → `order_send` (IOC/FOK filling per symbol, deviation 20, magic 619001/619002, SL+TP attached), up to 2 attempts on requote/price-changed/off-quotes/rejected. Positions with our magics are adopted from the broker every cycle (no duplicates after restart). Time exits: london_orb 20:00 UTC, nas_overnight 09:30 New York.

**Guards:** see `migration/AGENTS.md` §4 (daily stop $100 internal vs $200 firm, trailing floor + $100 buffer, 50% margin cap, $100 portfolio risk, worst case anchor − $150, max 3 open / 3 new per day, one per symbol, 40% internal consistency, reset quiet window, profit target pause, KILL file).

**Monitoring:** Grok Bot routine "Blue Guardian live trading monitor", `CRON_TZ=Africa/Accra 30 9,12,15,22 * * 1-5`, read-only, QUIET unless new; ends with the Grok Bot subscription on Nov 17, 2026 → replaced by the Antigravity automation (`migration/automations/`).

**Known quirks:** bot's `actual_daily_net` uses MT5 server time (UTC+2) as UTC → wrong day labels; `last_check_reasons` legacy tags (AUTOTRADING_UNEXPECTEDLY_ON, stale_tick, london_orb_engine_separate) are harmless; the bot's `README.md` still describes the original read-only release.
