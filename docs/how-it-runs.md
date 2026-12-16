# How It Runs Now (Dec 16, 2026 — Zero-MT5 Automated LLM 360° Trade Desk)

**Runtime:** GitHub Actions `ubuntu-latest` (`.github/workflows/bg-360-ai-desk.yml`) — **$0/month** on public repo `amoakoh22/bg-prop-firm-guru`, zero MT5 cloud login, zero US-IP compliance risk.

## Live Execution Flow
1. **Triggering (`cron-job.org` primary + GitHub `schedule:` backup):**
   - Primary: 2 `cron-job.org` jobs (`Africa/Accra`, UTC+0) send `POST https://api.github.com/repos/amoakoh22/bg-prop-firm-guru/dispatches` with `{"event_type":"scheduled-bg"}`:
     - `BG 360 - London Session`: Mon–Fri **`08:25 UTC`**
     - `BG 360 - NY Session`: Mon–Fri **`14:15 UTC`**
   - Weekend / off-hours guard inside `bg_360_desk.py` silently skips Saturday, Sunday, Friday `>= 18:30 UTC`, and `21:30–06:00 UTC` rollover windows (zero spam).
2. **360° Data Collection (`src/bot/bg_360_desk.py` + `src/bot/bg_360_scan.py`):**
   - Pulls live 1D, 1H, 15M OHLC, EMA20/50, RSI14, ATR14, candle-rejection signals, and 24h ranges across `DXY`, `US10Y`, `VIX`, `EURUSD`, `GBPUSD`, `USDJPY`, `USDCAD`, `AUDUSD`, `EURJPY`, `GBPJPY`, and `XAUUSD`.
   - Pulls live High/Medium economic calendar events (`nfs.faireconomy.media/ff_calendar_thisweek.json`) and Yahoo Finance RSS headlines.
   - Reads `journal/manual_trades.jsonl` for exact realized balance, trailing floor (`$4,837.70`), open trades, and losing streak.
3. **LLM 360° Synthesis + Hard Python Guardrails:**
   - Queries `gemini-3.8-flash` (fallback `gemini-3.5-flash-lite`, 3× retry backoff on `HTTP 429/503`) using `GEMINI_API_KEY`.
   - Outputs `ENTER_MARKET`, `PLACE_LIMIT`, or `NO_TRADE`.
   - Python deterministically recomputes `lots` and `risk_usd` (`$10` cap when trailing room `< $160` or loss streak `>= 2`; `$15` cap otherwise) and enforces `R:R >= 1.5`, single open trade limit, and `±45 min` High-impact news blackout.
4. **Phone Delivery & Manual Execution:**
   - Pushes formatted ticket to Samuel's Samsung S24 FE via `ntfy.sh` (`NTFY_TOPIC`, Instant delivery ON):
     - `BG 360 ENTER` (`Priority: urgent`) = execute at market on MT5 Mobile (Ghana IP)
     - `BG 360 LIMIT` (`Priority: high`) = place pending Buy/Sell Limit on MT5 Mobile
     - `BG 360 NO TRADE` (`Priority: default`) = stand aside
5. **Journal & Public KPI Terminal Sync:**
   - When Samuel sends an MT5 fill/close screenshot, the agent updates `journal/manual_trades.jsonl` + `journal/journal.md` (pushed to `amoakoh22/bg-prop-firm-guru`) and pushes recomputed `data/data.json` + `data/data.js` to `amoakoh22/bg-terminal` (`https://amoakoh22.github.io/bg-terminal/`).

## Retired / Disabled Architectures (Do Not Re-Enable)
- **GitHub Actions `windows-latest` MT5 runner (`.github/workflows/bg-windows-cloud-247.yml`):** Disabled permanently — Azure US IPs trigger Blue Guardian Read-only lock (`retcode=10017`).
- **Mechanical `EURUSD` London ORB Alerter (`.github/workflows/bg-signal-alerts.yml`):** Disabled — no macro/calendar/MTF intelligence.
- **Android Termux SOCKS5/Tailscale proxy (`src/android/`):** Abandoned — MT5 binary auth timed out over 4G mobile latency.
- **Legacy Windows PC Task Scheduler & DigitalOcean droplet:** Retired.
