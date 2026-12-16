# Handover — BG Prop Firm Guru (Zero-MT5 Automated LLM 360° Trade Desk)

**Last updated:** 2026-12-16 22:46 UTC (Africa/Accra, UTC+0)  
**Primary Repository:** `amoakoh22/bg-prop-firm-guru` (public repo → unlimited $0/month GitHub Actions minutes)  
**Live KPI Dashboard:** `https://amoakoh22.github.io/bg-terminal/` (`amoakoh22/bg-terminal`)  
**Account:** Blue Guardian $5K 1-Step Nano (`#…9761` on `BlueGuardian-Server`)  
**Current Mode:** **LIVE — Zero-MT5 Automated LLM 360° Trade Desk (`gemini-3.8-flash` → `ntfy.sh` → Manual MT5 Mobile in Ghana)**  
**Current Account State (verified Dec 16, 2026):**
- **Balance / Equity:** **$4,999.85** (-$0.15 all-time net | **$500.15** to $5,500.00 target)
- **Trailing Drawdown Floor:** **$4,837.70** → **$162.15 room remaining** (back above $160, automatically unlocking **$15/trade** risk sizing)
- **Daily Drawdown Floor (4%):** **$4,799.86** → **$199.99 room**
- **Open Positions:** **0**
- **All-Time Record (24 trades):** 9W / 15L (37.5% WR), PF **1.00**
- **Upgraded BG 360° AI Desk Live Record (Dec 14–16, 2026):** **+$12.85 net** ($4,987.00 → $4,999.85; core desk trades: `USDJPY BUY +$6.91`, `USDJPY BUY -$10.01`, `USDCAD BUY +$16.14`)

---

## 1. CRITICAL WARNING FOR ANY FUTURE AGENT (DO NOT BREAK THIS!)

> **NEVER re-enable `.github/workflows/bg-windows-cloud-247.yml` or log into `BlueGuardian-Server` from a GitHub-hosted runner or ANY US IP.**
>
> Blue Guardian Support (Usman, Dec 8, 2026) confirmed that **any MT5 connection from a US IP or US VPN immediately flags and locks account `#…9761` to Read-only (`retcode=10017`)** under MetaQuotes/CFTC rules and risks permanent breach. GitHub Actions `windows-latest` runners run on Azure US IPs. Account `#…9761` was unlocked twice by support and is **healthy & live** on Samuel's MT5 Mobile app in Ghana (Ghana IP).
>
> Full hands-off MT5 auto-execution for Blue Guardian is **only** safe on a native **non-US host** (Samuel's Ghana Windows PC or a European London/Frankfurt VPS) — NEVER GitHub-hosted US runners and NEVER mobile SOCKS5 proxies.

---

## 2. Honest Edge & Strategy Audit (What Works vs. What Failed)

**Profit-First Mandate (Permanent):** Realized Net Profit after spread, commission, and swap is the **ONLY KPI**. Never present uptime, green pipelines, or trade volume as progress.

### What DOES NOT Have an Edge (RETIRED / DO NOT RE-ENABLE)
1. **`US30` London ORB (`london_orb.py`):** 7 trades, 2W/5L (28.6% WR), **-$22.85** net. Demoted to paper-only (`config.json`: `"LIVE_SYMBOLS": ["EURUSD"]`).
2. **`NAS100` `nas_overnight`:** 2 trades, 0W/2L (0% WR), **-$16.24** net, ~$74 risk blocking other entries. Demoted to paper-only (`"LIVE_NAS": false`).
3. **Blind Mechanical `EURUSD` London ORB (`bg_signal_alerter.py` / `bg-signal-alerts.yml`):** Tested live on Dec 8 (`#40230008`, `EURUSD SELL 0.08`, **-$18.64** net). Zero macro/calendar/multi-timeframe awareness — sold straight into multi-year `1.0809` support ahead of FOMC and got squeezed. Workflow is **`disabled_manually`**.
4. **GitHub Actions Windows MT5 + Android Termux SOCKS5/Tailscale Proxy:** Verified zero US-IP leaks (`country=GH`, kernel Windows Firewall loopback lock), **but abandoned** because MT5's `BlueGuardian-Server` binary authorization hung with `IPC timeout` over high-latency 4G mobile SOCKS5 and tried to pull 150 MB LiveUpdates over cellular. **Do not retry mobile SOCKS5 proxying for MT5.**
5. **GitHub Models (`models.github.ai`) & Antigravity `create_trigger`:** GitHub permanently retired GitHub Models on July 30, 2026. Antigravity's built-in `create_trigger` failed on this account with `OAuth2ServiceException` (no offline grant).

### What IS WORKING Today (Live Production — Dec 14, 2026+)
- **Zero-MT5 Automated LLM 360° Trade Desk (`src/bot/bg_360_desk.py` + `.github/workflows/bg-360-ai-desk.yml`):**
  - **Cost:** **$0/month** (GitHub Actions `ubuntu-latest` + free Google AI Studio `GEMINI_API_KEY`).
  - **Live Data Ingested Every Run:**
    1. **Multi-Timeframe Technicals & VPA (`src/bot/bg_360_scan.py`):** Live 1D, 1H, 15M OHLC, EMA20/50, RSI14, ATR14, candle-rejection patterns (`BULL_PIN`, `BEAR_PIN`, `BULL_IMP`, `BEAR_IMP`), and 24h ranges across `DXY`, `US10Y`, `VIX`, `EURUSD`, `GBPUSD`, `USDJPY`, `USDCAD`, `AUDUSD`, `EURJPY`, `GBPJPY`, `XAUUSD`.
    2. **Live Economic Calendar:** Forex Factory JSON (`https://nfs.faireconomy.media/ff_calendar_thisweek.json`, `-2h` to `+24h` High/Medium events in UTC).
    3. **Live Macro Headlines:** Yahoo Finance RSS (`EURUSD`, `DXY`, `GC=F`, `JPY=X`).
    4. **Live Account & Risk State:** Reads `journal/manual_trades.jsonl` for exact realized balance, trailing drawdown room (`$4,837.70` floor), open positions, and losing streak.
  - **LLM Reasoning Engine:** Calls **`gemini-3.8-flash`** (with **`gemini-3.5-flash-lite`** fallback + **3× retry backoff** on transient `HTTP 429/503`, plus optional OpenAI-compatible fallbacks for `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`).
  - **Key Anti-Paralysis Fixes Shipped (`6a2ec26`, Dec 12):**
    - Supports both **`ENTER_MARKET`** (`BG 360 ENTER`, `Priority: urgent`) and **`PLACE_LIMIT`** (`BG 360 LIMIT`, `Priority: high`) pending order tickets.
    - Distinguishes **Risk-Off USD Strength** (`VIX` up + `US10Y` down + `DXY` up = valid USD-bullish regime, not "divergence").
    - Distinguishes **1D RSI** (trend strength) from **1H RSI** (`30–70` entry timing).
    - Silently skips weekends (`Sat/Sun`), late Friday (`>= 18:30 UTC`), and off-hours rollover (`21:30–06:00 UTC`) with zero `ntfy` spam.
  - **Deterministic Python Guardrails (Zero LLM Hallucination):**
    - Recomputes exact `lots` deterministically from `entry`, `sl`, pip value, and `max_risk_usd` (`$10` when streak ≥ 2 or trailing room `< $160`; `$15` when healthy).
    - Rejects/downgrades to `NO_TRADE` if `R:R < 1.5`, stop exceeds risk cap, open trade already exists, or High-impact news for that pair's currency is within `±45 min`.
  - **Phone Delivery (`ntfy.sh`):** Pushes directly to Samuel's Samsung S24 FE (`ntfy` app with **Instant delivery: ON**) for 10-second manual execution on MT5 Mobile (Ghana IP).
- **Honest Edge Verdict as of Dec 16, 2026:**
  - Early live results are positive (**+$12.85 net** in 3 days, 2W/1L on core desk trades, zero prop-firm rule violations).
  - **However, 3 trades is NOT a statistically proven edge yet.** Do not raise risk above `$15/trade` until **≥ 30 live trades** confirm positive net expectancy after spread/commission/swap.

---

## 3. Active Workflows & Exact `cron-job.org` Schedule

### GitHub Actions Workflows (`amoakoh22/bg-prop-firm-guru`)
| Workflow | File | State | Purpose |
|---|---|---|---|
| **BG 360 AI Trade Desk (LLM -> ntfy)** | `.github/workflows/bg-360-ai-desk.yml` | **ACTIVE** | Main production 360° LLM trade desk (`ubuntu-latest`, Zero-MT5) |
| **BG 360 AI Desk Push Relay** | `.github/workflows/bg-ntfy-relay.yml` | **ACTIVE** | On-demand `workflow_dispatch` relay to push manual/agent briefs to `ntfy` |
| **CI** | `.github/workflows/ci.yml` | **ACTIVE** | `pytest` (70 tests), `bandit` SAST, `gitleaks` secret scan |
| **BG Prop Firm Guru Signal Alerts (Zero-MT5)** | `.github/workflows/bg-signal-alerts.yml` | **DISABLED** | Retired dummy mechanical `EURUSD` London ORB |
| **BG Prop Firm Guru Free Cloud 24/7** | `.github/workflows/bg-windows-cloud-247.yml` | **DISABLED** | **DO NOT ENABLE** — Windows MT5 US-IP runner (violates Blue Guardian IP policy) |

### External `cron-job.org` Triggers (Timezone: `Africa/Accra`, UTC+0)
GitHub's built-in `schedule:` crons frequently drop or delay by hours, so **`cron-job.org`** triggers `repository_dispatch` (`POST https://api.github.com/repos/amoakoh22/bg-prop-firm-guru/dispatches` with `{"event_type":"scheduled-bg"}`):

| `cron-job.org` Job | Schedule (Mon–Fri, UTC/Accra) | State | Purpose |
|---|---|---|---|
| **`BG 360 - London Session`** | **`08:25`** | **ENABLED** | Prime London liquidity 360° LLM scan |
| **`BG 360 - NY Session`** | **`14:15`** | **ENABLED** | Post-US-data NY session 360° LLM scan |
| `BG 2 - NAS Exit` | — | Disabled | Legacy (retired) |
| `BG 4 - Reset + NAS Entry` | — | Disabled | Legacy (retired) |

- **External PAT Renewal Reminder:** `cronjob-dispatch-trigger` expires **`2027-03-07`**.

---

## 4. Secrets & Credentials (Names Only — Never Commit Values)

Configured in `amoakoh22/bg-prop-firm-guru → Settings → Secrets and variables → Actions`:
- **Actively Used by BG 360 AI Desk:**
  - `GEMINI_API_KEY` — Free Google AI Studio API key (`gemini-3.8-flash` / `gemini-3.5-flash-lite`)
  - `NTFY_TOPIC` — Samuel's `ntfy.sh` push topic
- **Optional LLM Fallbacks (not currently set, supported in `bg_360_desk.py`):**
  - `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`
- **Legacy / Unused Secrets (from disabled Windows MT5 / Tailscale experiments; safe to leave unused or delete):**
  - `BG_MT5_LOGIN`, `BG_MT5_PASSWORD`, `BG_TERMINAL_TOKEN`, `TS_AUTHKEY`, `BG_PROXY_ADDRESS`

---

## 5. Operating Protocol for the Next Agent

1. **Stay 100% focused on BG Prop Firm Guru (`#…9761` / `bg-terminal`):** Never mix in or mention unrelated repositories/bots unless Samuel explicitly asks.
2. **Be autonomous — do not ask trivial permission:** Whenever Samuel drops an MT5 Mobile fill or History screenshot:
   - Immediately update `journal/manual_trades.jsonl` and `journal/journal.md` in `amoakoh22/bg-prop-firm-guru` and push to `main` (critical: `bg_360_desk.py` reads `journal/manual_trades.jsonl` on every run to know live balance, risk cap, and whether an open trade blocks new entries!).
   - Immediately recompute KPIs and push `data/data.json` + `data/data.js` to `amoakoh22/bg-terminal` (`https://amoakoh22.github.io/bg-terminal/`).
3. **Verify before claiming done:** Run `python3 -m pytest src/bot/tests -q` (currently **70 passed**) and `bandit -r src/bot src/windows src/android research/btc_nn -x "*/tests/*" -ll -ii` (**0 Medium/High issues**) after any code edit.
4. **On-demand manual scan:**
   ```bash
   gh workflow run "BG 360 AI Trade Desk (LLM -> ntfy)" -R amoakoh22/bg-prop-firm-guru \
     -f session_label="On-Demand 360 Scan" -f dry_run=false -f force_run=false
   ```
5. **Key files to inspect first on a fresh VM:**
   - `HANDOVER.md` (this file)
   - `src/bot/bg_360_desk.py` & `src/bot/bg_360_scan.py`
   - `journal/manual_trades.jsonl` & `journal/journal.md`
   - `docs/PROFIT_FIRST_AUDIT.md`
   - `migration/AGENTS.md` (Blue Guardian rules + Profit-First Mandate)
