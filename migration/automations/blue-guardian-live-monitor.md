# Automation: Blue Guardian live trading monitor

```yaml
name: blue-guardian-live-monitor
schedule: "CRON_TZ=Africa/Accra 30 9,12,15,22 * * 1-5"   # 09:30, 12:30, 15:30, 22:30 Accra, Mon–Fri (old routine ran with ±15 min flex)
notify: QUIET            # message Samuel ONLY if: a trade opened or closed since last run, something broke, or it is the 22:30 summary
memory_file: logs/monitor-last.json   # last-check snapshot used to detect "new" (replaces bg-live-monitor-last.json in the Grok Bot store)
permissions: read-only; may restart only the bot task "BG Bot" (or mt5-bot.service on the droplet) and run the AutoTrading watchdog once
```

## Prompt — Windows-local version (use this after cutover)
Check the live Blue Guardian $5K Nano account (MT5 login <BG_MT5_LOGIN>, BlueGuardian-Server) run by the strategy bot on this Windows PC. The bot folder is `C:\BG\bot` (Task Scheduler task "BG Bot", strategies london_orb at $20 risk and nas_overnight at about $74 risk), and `logs\live_trades.jsonl` is the order log; broker SL/TP closes appear in `logs\paper_trades.jsonl` as `"mode": "live"`, `"reason": "broker_close"`. Read-only check: never touch the Exness terminal or its bot, and don't place or close trades yourself.
Each run:
- Run `python C:\BG\bot\bg_status.py --bot-dir C:\BG\bot` (read-only). Confirm the Blue Guardian MT5 terminal process is running, the "BG Bot" scheduled task is Running, the "BG AutoTrading Watchdog" task ran in the last 5 minutes, `identity` is <BG_MT5_LOGIN>@BlueGuardian-Server, and `trade_allowed`/`terminal_trade_allowed` and `LIVE` are true. Also confirm the droplet bot is NOT also live (after cutover `mt5-bot.service` must be stopped/disabled — check once a day at 22:30 if the droplet still exists).
- Read balance, equity, open positions, new fills or closes since the last check (compare with `logs\monitor-last.json`), and order rejections or errors.
- Check the distance to the +$500 target ($5,500), the daily loss limit (anchor minus $200), and the trailing floor (highest balance minus $300, locked at $5,000), plus the consistency rule (best day under 50% of total profit; compute it from actual daily realized P&L per Accra trading day — `daily_realized_accra` in bg_status — not the bot's own `actual_daily_net`/`best_day_fraction`).
If something is broken (bot task stopped, terminal closed, AutoTrading off despite the watchdog, repeated order rejections, or a guard tripping unexpectedly), fix it safely by restarting only the "BG Bot" task (`schtasks /End /TN "BG Bot"` then `schtasks /Run /TN "BG Bot"`), or by running the watchdog once (`python C:\BG\bot\autotrade_watchdog_win.py`). Never restart while a position is being opened. Then report.
If no live trade has happened by Dec 4, 2026, flag that the 30-day inactivity deadline (about Dec 8) is approaching.
Do not check email for Blue Guardian support replies; Samuel said on Nov 12, 2026 that it is no longer needed.
On the 22:30 run, send a short daily summary: trades today, P&L, balance, and room left to each limit.
Message Samuel (project chat / Remote Control notification) whenever a trade opened or closed, something broke, or it's the 22:30 summary. Otherwise, when nothing changed, send nothing. Save the new snapshot to `logs\monitor-last.json` every run.

## Prompt — ORIGINAL droplet version (verbatim; use while the droplet is still the live trader, and for rollback)
Check the live Blue Guardian $5K Nano account (MT5 login <BG_MT5_LOGIN>) run by the strategy bot on Samuel's droplet: ssh -i <SSH_KEY_PATH> root@<DROPLET_IP>. The bot is /opt/mt5/bot (mt5-bot.service, strategies london_orb at $20 risk and nas_overnight at about $74 risk), and logs/live_trades.jsonl is the order log. Read-only check: never touch /opt/binance-bot or ufw, never reboot, and don't place or close trades yourself.
Each run:
- Confirm that mt5.service, mt5-bot.service and the AutoTrading watchdog timer are active, and that trade_allowed and LIVE are true.
- Read balance, equity, open positions, new fills or closes since the last check, and order rejections or errors.
- Check the distance to the +$500 target ($5,500), the daily loss limit (anchor minus $200), and the trailing floor (highest balance minus $300, locked at $5,000), plus the consistency rule (best day under 50% of total profit; compute it from actual daily realized P&L per Accra trading day, not the bot's own figure).
If something is broken (a service down, AutoTrading off despite the watchdog, repeated order rejections, or a guard tripping unexpectedly), fix it safely by restarting only mt5-bot.service, or by re-checking AutoTrading via the watchdog. Then report.
If no live trade has happened by Dec 4, 2026, flag that the 30-day inactivity deadline (about Dec 8) is approaching.
Do not check email for Blue Guardian support replies; Samuel said on Nov 12, 2026 that it is no longer needed.
On the 22:30 run, send a short daily summary: trades today, P&L, balance, and room left to each limit.
Message Samuel in this Grok Bot chat whenever a trade opened or closed, something broke, or it's the 22:30 summary. Otherwise, when nothing changed, send nothing.

Droplet notes: the SSH key path above is the Grok Bot box path; on the PC use Samuel's own key via env `DO_SSH_KEY_PATH` (`ssh -i %DO_SSH_KEY_PATH% root@<DROPLET_IP>`). Useful read-only commands: `systemctl is-active mt5.service mt5-bot.service mt5-autotrade-watchdog.timer`; `cat /opt/mt5/bot/state.json`; `ls -t /opt/mt5/bot/logs/summary-*.json | head -1 | xargs cat`; `tail -n 20 /opt/mt5/bot/logs/live_trades.jsonl /opt/mt5/bot/logs/paper_trades.jsonl`. Copy `files/windows/bg_status.py` to the droplet bot folder only with Samuel's OK (it's a new file on a live server); otherwise compute daily P&L from `paper_trades.jsonl` live exits by Accra day ending 22:00.
