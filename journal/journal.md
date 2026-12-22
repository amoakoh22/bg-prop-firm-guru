# Journal — Blue Guardian <BG_MT5_LOGIN> live results

Times are Africa/Accra (UTC+0). Source: droplet `logs/paper_trades.jsonl` live exits (broker SL/TP closes logged as `broker_close`) cross-checked with the account balance $5,084.21. Trading day = 22:00 Accra reset → 22:00 next day, labelled by the day it ends.

## Daily realized P&L (actual, per Accra trading day)

| Day | P&L | Trades |
|---|---|---|
| 2026-11-09 | +54.41 | 2 |
| 2026-11-10 | +64.05 | 2 |
| 2026-11-11 | +19.24 | 2 |
| 2026-11-12 | -26.14 | 2 |
| 2026-11-13 | -27.35 | 2 |
| **Total** | **+84.21** | 10 |

Best day Nov 10 +$64.05 = 76% of +$84.21 → consistency (< 50%) **not met**. To meet it at the $5,500 target the best day must stay < 50% of $500 = < $250, which it is; the problem is only the current small total. Each new day keeps the ratio honest only if total profit grows to > 2 × best day (> $128.10 total with today's best day).

The bot's own `actual_daily_net` buckets are WRONG (they use MT5 server time, UTC+2, as if it were UTC, and label by session start): on Nov 15 it showed 11-08 +35.15, 11-09 +83.31, 11-10 +19.24, 11-11 −26.14, 11-12 −27.35 and best_day_fraction 0.99. Totals match; day labels don't. Always recompute.

## Live trade history

| # | Strategy | Symbol | Side | Lots | Entry (Accra) | Exit (Accra, as logged) | Entry | Exit | Risk $ | P&L $ | R | Held |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | london_orb | US30 | buy | 0.05 | 2026-11-09 10:25 | 2026-11-09 18:01 | 51704.0 | 52413.0 | 18.8 | +35.45 | 1.886 | 7.6h |
| 2 | london_orb | EURUSD | buy | 0.06 | 2026-11-09 09:50 | 2026-11-09 20:00 | 1.11909 | 1.1223 | 18.21 | +18.96 | 1.041 | 10.2h |
| 3 | london_orb | EURUSD | sell | 0.07 | 2026-11-10 09:10 | 2026-11-10 13:30 | 1.12329 | 1.11887 | 17.92 | +30.59 | 1.707 | 4.3h |
| 4 | london_orb | US30 | sell | 0.14 | 2026-11-10 09:05 | 2026-11-10 13:41 | 52571.0 | 52332.0 | 19.95 | +33.46 | 1.677 | 4.6h |
| 5 | london_orb | US30 | sell | 0.17 | 2026-11-11 09:20 | 2026-11-11 13:13 | 52261.0 | 52371.0 | 19.04 | -18.70 | -0.982 | 3.9h |
| 6 | london_orb | EURUSD | sell | 0.07 | 2026-11-11 09:30 | 2026-11-11 14:57 | 1.1138 | 1.10833 | 19.85 | +37.94 | 1.912 | 5.5h |
| 7 | london_orb | EURUSD | buy | 0.13 | 2026-11-12 09:10 | 2026-11-12 12:40 | 1.10954 | 1.10814 | 18.79 | -18.85 | -1.003 | 3.5h |
| 8 | nas_overnight | NAS100 | buy | 0.01 | 2026-11-11 23:15 | 2026-11-12 14:30 | 28047.14 | 27974.27 | 74.79 | -7.29 | -0.097 | 15.3h |
| 9 | nas_overnight | NAS100 | buy | 0.01 | 2026-11-12 23:15 | 2026-11-13 14:30 | 28385.74 | 28296.27 | 73.77 | -8.95 | -0.121 | 15.3h |
| 10 | london_orb | US30 | buy | 0.1 | 2026-11-13 09:40 | 2026-11-13 15:10 | 52336.0 | 52152.0 | 19.15 | -18.40 | -0.961 | 5.5h |

london_orb: 8 trades, 5 wins, +100.45 USD, +5.28 R.
nas_overnight: 2 trades, -16.24 USD (both time exits at 14:30, small losses).
Rejected entries: 2 (Nov 12 US30 buy and Nov 13 EURUSD sell, reason `portfolio_risk_100` because a nas_overnight position (~$74 risk) was open — the $100 portfolio cap works as designed).

## Lessons so far
- 10 trades is far too few to call an edge; london_orb's +$84 could be luck (backtests of the same ORB family were marginal). Verdict: no strategy proven; no resets, no risk increases.
- nas_overnight's ~$74 risk blocks london_orb entries via the $100 portfolio cap on Tue–Fri mornings; consider whether that interaction is wanted.
- Broker SL/TP closes aren't in live_trades.jsonl — monitoring must read paper_trades.jsonl `broker_close` or MT5 deal history.
- Executor reports repeatedly got consistency and the trailing floor wrong; always recompute from deals (trailing floor moves with each new highest CLOSED balance).
- AutoTrading is a toggle; the once-per-incident watchdog has worked without flapping.
- Research history (bg-*.md): Fx TRADER technical port PF 0.79 (rejected), GBM PF1.29 lead did not survive walk-forward (rejected), LLM/NVIDIA backtests not deployable; ORB and NAS overnight were the only finalists.

## Manual Execution Log (`EURUSD`-Only Zero-MT5 Alert Phase)

Structured record in `journal/manual_trades.jsonl`.

| Ticket | Status | Symbol | Side | Lots | Entry (UTC/Accra) | Entry | SL | TP | Risk (incl. comm) | Exit (UTC) | Exit | Net P&L |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| (test) | CLOSED | EURUSD | buy | 0.01 | 2026-12-08 04:41 | 1.08640 | — | — | — | 2026-12-08 04:42:01 | 1.08611 | -$0.34 (-$0.29 / -$0.05 comm) |
| #40230008 | CLOSED (SL) | EURUSD | sell | 0.08 | 2026-12-08 10:56:52 | 1.08514 | 1.08743 | 1.08106 | $18.72 | 2026-12-08 15:58:40 | 1.08742 | -$18.64 (-$18.24 / -$0.40 comm) |
| #40882286 | CLOSED (WIN) | USDJPY | buy | 0.05 | 2026-12-14 08:27:41 | 161.696 | 161.400 | 162.300 | $9.40 | 2026-12-16 03:23:04 | 161.913 | +$6.91 (+$6.70 / +$0.46 swap / -$0.25 comm) |
| #41184656/#5211/#7234 | CLOSED (adj) | USDCAD/JPY | buy | 0.01–0.05 | 2026-12-16 06:59–08:29 | — | — | — | — | 2026-12-16 07:00–08:29 | — | -$0.19 net (lot adjustments) |
| #41207816 | CLOSED (SL) | USDJPY | buy | 0.06 | 2026-12-16 08:29:54 | 162.151 | 161.884 | 162.734 | $10.01 | 2026-12-16 14:45:02 | 161.889 | -$10.01 (-$9.71 / -$0.30 comm) |
| (USDCAD) | CLOSED (WIN) | USDCAD | buy | 0.05 | 2026-12-16 ~07:01 | 1.44437 | 1.44600 | — | — | 2026-12-16 18:02:22 | 1.44912 | +$16.14 (+$16.39 / -$0.25 comm) |
| (USDJPY) | CLOSED (SL) | USDJPY | buy | 0.09 | 2026-12-16 late | 162.262 | ~162.011 | — | ~$14.39 | 2026-12-17 00:54:09 | 162.011 | -$13.13 (-$13.94 / +$1.26 swap / -$0.45 comm) |
| (USDCAD) | CLOSED (SL) | USDCAD | buy | 0.04 | 2026-12-17 | 1.44616 | 1.44351 | — | ~$7.54 | 2026-12-17 21:21:15 | 1.44351 | -$7.54 (-$7.34 / -$0.20 comm) |
| (USDCAD) | CLOSED (SL) | USDCAD | buy | 0.05 | 2026-12-17 | 1.44505 | 1.44270 | — | ~$8.39 | 2026-12-18 01:00:32 | 1.44270 | -$8.39 (-$8.14 / -$0.25 comm) |
| (EURUSD) | CLOSED (adj) | EURUSD | sell | 0.08 | 2026-12-18 14:35 | 1.06856 | — | — | — | 2026-12-18 14:35:34 | 1.06855 | -$0.32 (+$0.08 / -$0.40 comm) |
| (EURUSD) | CLOSED (SL) | EURUSD | sell | 0.03 | 2026-12-18 15:08 | 1.06798 | 1.07050 | — | ~$7.71 | 2026-12-21 10:40:02 | 1.07050 | -$7.63 (-$7.56 / +$0.08 swap / -$0.15 comm) |
| (open A+B) | OPEN | EURUSD | sell | 0.02 + 0.02 | 2026-12-18 & 21 | 1.06857 / 1.06880 | — | — | — | — | — | -$1.11 floating @ 1.06897 |

*Account state Dec 22 02:13 UTC: Realized Balance **$4,962.64**, Live Equity **$4,961.53** (trailing floor $4,837.70 → **$124.94** room; hard $10 risk cap active).*

