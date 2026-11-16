# Windows adapters
- `observer.py` — the bot's observer with ONE change: the terminal path/portable flag come from env `BG_MT5_PATH` / `BG_MT5_PORTABLE` (see `observer-windows.patch`). Replace `bot/observer.py` with it on the PC. Everything else in `bot/` runs unchanged on native Windows Python (paths are relative to the bot folder).
- `run-bg-bot.ps1` — start script for Task Scheduler (replaces `mt5-bot.service` / `start-observer.sh`).
- `autotrade_watchdog_win.py` — replaces the xdotool watchdog (needs `pip install pywinauto`); schedule every 2 min.
- `bg_status.py` — read-only status check used by the monitor routine (local; also runs on the droplet with `--no-mt5` against log files).
Not needed on Windows: Wine, Xvfb, `start-mt5.sh`, `stop-mt5.sh`, `run-terminal.sh`, systemd units (kept in `files/systemd` and `files/server-scripts` for reference/rollback).
