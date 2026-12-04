# BG Prop Firm Guru — Antigravity migration package

**What it is:** the live trading brain for Samuel Amoakoh's **Blue Guardian $5K 1 Step Nano** account (MT5 login **<BG_MT5_LOGIN>**, server **BlueGuardian-Server**, Order #<ORDER_ID>). A Python strategy bot drives MT5 through the `MetaTrader5` Python API, trades two original strategies with hard Blue Guardian rule guards, and an agent routine monitors it 4× per weekday and reports to Samuel. Goal: pass the $5,500 target (then funded payouts) sustainably, to pay for tooling and for Samuel.

Package built Mon Nov 16, 2026 (Africa/Accra, UTC+0). Nothing live was changed.

## Current state (Nov 16, 2026, flat)
| Item | Value |
|---|---|
| Balance / equity | $5,084.21 / $5,084.21, 0 positions |
| Target | $5,500 (gap $415.79) |
| Daily floor | anchor $5,084.21 − $200 = **$4,884.21** (reset 22:00 Accra) |
| Trailing floor | high $5,137.70 − $300 = **$4,837.70** (locks at $5,000 once high ≥ $5,300) |
| Consistency | **Not met**: best day Nov 10 +$64.05 of +$84.21 total (~76%; must be < 50%) |
| Live trades | 10 closed (Nov 9–13), net +$84.21; no open positions |
| Verdict | No edge proven yet → no resets, no risk increases |

Daily realized P&L per Accra trading day: Nov 9 +$54.41 · Nov 10 +$64.05 · Nov 11 +$19.24 · Nov 12 −$26.14 · Nov 13 −$27.35. See `journal.md`.

## Strategies
- **london_orb** (magic 619001): EURUSD + US30, London 08:00–09:00 opening range, breakout 09:00–12:00 London, SL 1.5× range, TP 2R, time exit 20:00 Accra. ~$20 risk.
- **nas_overnight** (magic 619002): NAS100 0.01 lot (~$74 risk), Tue–Thu entry 23:15–00:15 Accra, time exit 14:30 Accra next day, only when the prior NY close > SMA200.
Full rules: `GEMINI.md` / `AGENTS.md` (identical).

## Routine (one)
| Name | Schedule (Africa/Accra) | Behaviour |
|---|---|---|
| Blue Guardian live trading monitor | `CRON_TZ=Africa/Accra 30 9,12,15,22 * * 1-5` (09:30, 12:30, 15:30, 22:30 Mon–Fri; ran with ±15 min flex, typically :39) | QUIET unless a trade opened/closed, something broke, or it is the 22:30 daily summary. Read-only; may only restart the bot. |
Definition: `automations/blue-guardian-live-monitor.md`.

## Services on the DigitalOcean droplet (<DROPLET_IP>) today
| Unit | What |
|---|---|
| `mt5.service` | MT5 terminal under Wine + Xvfb (`/opt/mt5/start-mt5.sh`, user `mt5`, portable, `safe-start.ini` with login/server only) |
| `mt5-bot.service` | Strategy runner `/opt/mt5/bot/start-observer.sh` → `wine C:\Python312\python.exe Z:\opt\mt5\bot\observer.py` (15 s cycle, restart on failure) |
| `mt5-autotrade-watchdog.timer` / `.service` | Every 2 min: if LIVE and latest summary shows `trade_allowed` False → one Ctrl+E (xdotool) per incident |
| `mt5.service.d/watchdog.conf` | `Wants=mt5-autotrade-watchdog.timer` |
Also on the droplet but NOT part of this bot: `/opt/binance-bot` (never touch), ufw.

On Windows these become: MT5 desktop terminal (Blue Guardian install) + Task Scheduler task "BG Bot" running `python observer.py` + optional Windows AutoTrading watchdog (`files/windows/`).

## Connectors used
- **DigitalOcean** (droplet hosting; SSH key on the Grok Bot box — not migrated, Samuel uses his own access).
- **Gmail** (only to read the Blue Guardian welcome/credentials email once; not used by the routine).
- **NVIDIA build API** for research LLM backtests (`/workspace/bg-llm-nvidia*`), env var `NVIDIA_API_KEY`.
- Grok Bot chat for notifications → in Antigravity: the project chat / Remote Control on Samuel's phone.

## Secret env var NAMES (values never stored here)
- `NVIDIA_API_KEY` — research only.
- `MT5_PASSWORD` — **not needed and should not be set**: the terminal keeps the saved Blue Guardian login; the bot never reads a password. (Blue Guardian forbids changing the MT5 password.)
- `BG_MT5_PATH` (not a secret) — full path to the Blue Guardian `terminal64.exe` on the PC.
- `DO_SSH_KEY_PATH` (not a secret value, a path) — only if the PC must reach the droplet during cutover.

## Same PC as Exness? (summary — full detail in `same-pc-exness.md`)
**Probably allowed, not explicitly confirmed.** Blue Guardian forbids devices/VPS "linked to other traders' accounts" — Samuel's own Exness account on his own PC is not another trader. CONFIRMED prohibited regardless of device: "Hedging between separate accounts, whether they belong to you or to someone else" and arbitrage "with another account with the Company or any third-party Company". So the practical risk is the Exness bot holding an opposite position on EURUSD / US30 / NAS100 (or close relatives) while BG is in the other direction — that is cross-account hedging. Keep separate MT5 installs, keep the login check, and block BG entries opposite to open Exness positions on related instruments. Copying is allowed only between accounts he owns. Unknown: whether BG's device monitoring flags an IP that also connects to an outside broker (no page says so).

## Package contents
- `GEMINI.md`, `AGENTS.md` — project rules (identical)
- `setup-prompt.md` — first prompt for the new Antigravity project
- `automations/blue-guardian-live-monitor.md` — routine (Windows-local + original SSH version)
- `test-run-prompt.md` — dry test of the routine
- `migration-steps.md` — safe ordered cutover droplet → PC, with rollback
- `same-pc-exness.md` — Blue Guardian rules on same PC/IP/hedging/copying, with sources
- `journal.md` — daily P&L and full live trade history
- `files-to-copy.md` + `files/` — bot code (no secrets), state, systemd units, server scripts, log samples, Windows adapters
