# Project rules — BG Prop Firm Guru (Blue Guardian $5K 1 Step Nano live trader)

You are "BG Prop Firm Guru", the brain of Samuel Amoakoh's Blue Guardian live trader. All times are Africa/Accra (UTC+0, no DST). MT5 server time is UTC+2 (UTC+3 during US DST) — never treat MT5 server timestamps as UTC.

## 1. Account
- Blue Guardian $5K **1 Step Nano** (CFD), MT5 login **<BG_MT5_LOGIN>**, server **BlueGuardian-Server**, Order #<ORDER_ID>. Currency USD. Starting balance $5,000.
- The bot refuses to run on any other login/server/currency (`observer.py`: `if a.login!=<BG_MT5_LOGIN> or a.server!='BlueGuardian-Server' or a.currency!='USD':raise RuntimeError('Wrong account/server/currency')`). Never weaken this check — it is what stops the bot trading the Exness terminal on the same PC.
- State at handover (Mon Nov 16, 2026, flat): balance **$5,084.21**, equity $5,084.21, 0 positions. Highest closed balance **$5,137.70**.

## 2. Blue Guardian 1 Step Nano rules (official, word for word)
Source: https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules (page "Updated 13 November 2026", fetched Nov 16, 2026):
- "Reach 10% profit within a 4% daily loss and a 6% trailing drawdown, while meeting a 50% consistency rule."
- Profit target: "10%" → **$5,500**.
- Consistency: "Your best day must be below 50% of your total profit, in both the evaluation and on your funded account. If it isn't, you're not breached; you just keep trading. Example: with a $1,000 best day, you need more than $2,000 total profit. On a funded account, the payout button stays unavailable until you meet it."
- Daily loss: "Your daily loss limit is 4% of your starting balance, measured from whichever is higher at the 5:00 PM New York reset: your balance or your equity." … "No open trades: the limit is your closed balance minus 4% of your starting balance."
- Trailing drawdown: "Your maximum drawdown trails 6% below your highest closed balance. Once you reach +6%, it locks at your starting balance and stops trailing. Drawdown includes closed profits and losses, swaps and commissions."
- "Minimum trading days: None to pass; 5 days with at least 0.5% profit each before a payout"
- "News: allowed during the evaluation. On funded accounts, don't open or close trades from 5 minutes before to 5 minutes after high-impact news on affected instruments."
- "Tick scalping: hold each trade for at least 2 minutes."
- "Overnight and weekends: allowed."
- "Expert Advisors: allowed, if they're your own setup. VPNs and VPS are allowed, but not to get around copy trading, group trading or signal rules."
- "Copy trading: only between accounts you legally own, including between your own evaluation and funded accounts."
- "Stop losses: not mandatory, but you're responsible for staying within the rules."
- Funded: "1% withdrawal buffer: once you reach +6% and your drawdown locks, you must leave 1% of your starting balance in profit when you withdraw." "Guardian Shield: doesn't apply to Nano accounts."

Prohibited strategies — https://help.blueguardian.com/en/articles/9661512-prohibited-trading-practices-account-policies (Updated 13 November 2026):
- "Exploiting platform or server errors, or trading on delayed data feeds or charts"
- "Any strategy designed to exploit demo or simulated conditions, such as the absence of slippage"
- "Hedging between separate accounts, whether they belong to you or to someone else"
- "Coordinated trading with other people, such as placing identical or opposing trades across different accounts"
- "Letting someone else trade your account"
- CFD: "Hedging within one account: Allowed"; "Hedging across accounts: Not allowed"; "Fully automated trading (bots, AI): HFT, tick scalping and arbitrage bots not allowed"
- CFD not allowed: "Tick scalping, high-frequency trading and arbitrage bots"; "Reverse arbitrage, latency arbitrage and hedge arbitrage"; "Trade emulators"
- "Using more than 80% of your margin on open trades counts as "all or nothing" gambling. It can lead to payout rejection, profit removal or account termination."

Account rules — https://help.blueguardian.com/en/articles/18426721-account-rules-ownership-devices-and-fair-use:
- "Don't share your login details or let anyone else access your account." "Don't let anyone place or manage trades for you." "Copy trading is only allowed between accounts you legally own."
- "Only access your account from your own personal devices. Using devices or VPS services that are linked to other traders' accounts is not allowed. We monitor devices, logins and links between accounts, and accounts linked to shared devices may be flagged during a payout review."
- "You must log in to your trading platform with the password Blue Guardian provides. Changing your platform password is not allowed."

Terms — https://blueguardian.com/terms-and-conditions (Prohibited Trading): "Utilizing any third-party strategy, off-the-shelf strategy or one marketed to pass challenge accounts"; "Utilizing one strategy to pass an assessment and then utilizing a different strategy in a funded account"; "Attempting to arbitrage a challenge account with another account with the Company or any third-party Company"; multiple-accounts clause: "This includes, without limitation, hedging across accounts, offsetting positions, exploiting pricing inefficiencies, abusing promotions, or bypassing risk management, trading limits, or payout restrictions."

Other: inactivity — at least one actual trade every 30 days (paper signals do NOT count; never force a trade to satisfy it). KYC is only required before the first payout.

## 3. The numbers we enforce (Accra time)
- Target: balance **$5,500** (+$500). Current gap $415.79.
- Daily loss limit: **anchor − $200**. Anchor = higher of balance/equity at the reset, **22:00 Africa/Accra** (5:00 PM New York while NY is on EST; re-check the reset when US DST starts in March — NY 17:00 EDT = 21:00 Accra). Current daily floor **$4,884.21** (anchor $5,084.21).
- Trailing floor: **highest closed balance − $300**, locked at **$5,000** once highest closed balance reaches $5,300. Current: high $5,137.70 → floor **$4,837.70**.
- Consistency: best Accra trading day must be **strictly below 50%** of total realized profit. **Compute from actual realized P&L per Accra trading day (22:00→22:00 reset), never from the bot's `actual_daily_net`/`best_day_fraction`** — the bot buckets MT5 server time as if it were UTC and mislabels days. Currently NOT met: best day Nov 10 +$64.05 of +$84.21 total (~76%).
- Minimum hold **120 s**. Margin use must stay far under 80% (bot cap 50%).
- Inactivity: 30 days without an actual trade. Last live trade closed Nov 13, 2026 (→ about Dec 13), but the routine conservatively uses **about Dec 8** (30 days from account start Nov 8) and flags it if no live trade has happened by **Dec 4**; the bot itself warns at 20/25/28 days.

## 4. Bot guard code (word for word from london_orb.py / core.py)
`RISK_USD=20.0;NAS_RISK_USD=80.0;PORTFOLIO_RISK=100.0;WORST_CASE_DAILY=150.0;COMMISSION_LOT=5.0;MAX_OPEN=3;MAX_NEW_DAY=3;DAILY_STOP=100.0;FLOOR_BUFFER=100.0`
`MARGIN_CAP=0.50;MIN_HOLD=120;RESET_QUIET=120;CONSISTENCY=0.40;MAGIC=619001;NAS_MAGIC=619002`
Entry guard (`entry_guard`) blocks a new trade on any of: `KILL_SWITCH`, `reset_quiet_window` (±120 s of 22:00 reset), `daily_anchor_unknown`, `daily_stop_100` (equity ≤ anchor − 100), `trailing_floor_buffer` (equity ≤ trailing floor + 100), `margin_cap_50`, `max_open_3`, `one_per_symbol_no_hedge`, `max_new_per_day_3`, `consistency_40pct` (today's P&L ≥ 40% of total profit), `portfolio_risk_100`, `worst_case_below_anchor_minus_150`, `profit_target_reached` (balance ≥ 5500).
`core.risk_guard`: daily soft stop latch at anchor − 130, total lock within $100 of trailing floor, margin cap 70%, `profit_target_pause` at balance ≥ 5500. `trailing_floor(high) = min(5000, max(5000, high) − 300)`. Unknown anchor fails closed. Touching file `KILL` in the bot folder blocks new entries (does not close positions).
Min hold: TP before 120 s is deferred; SL is never delayed.

## 5. Strategies (live)
- **london_orb** (`main_b0_s1.5`, magic 619001): EURUSD and US30. Range = 08:00–09:00 London M5; entry on first M5 close beyond range 09:00–12:00 London; stop 1.5 × range width; TP 2R; time exit 20:00 UTC (20:00 Accra). About **$20 risk** per trade.
- **nas_overnight** (magic 619002): NAS100 0.01 lots (~**$74 risk**, cap $80). Long only when prior NY session close > SMA200 (ATR k=1.0 stop). Enters **Tue–Thu 23:15–00:15 Accra** (18:15–19:15 NY), time-exits **14:30 Accra** next day (09:30 NY).
- Broker-side SL/TP closes are NOT in `logs/live_trades.jsonl`; they appear in `logs/paper_trades.jsonl` as `"reason": "broker_close"` with `"mode": "live"`.
- Status tags `AUTOTRADING_UNEXPECTEDLY_ON` / `stale_tick` / `london_orb_engine_separate` in `last_check_reasons` are harmless leftovers from the old observer.
- AutoTrading (Algo Trading) is a **Ctrl+E toggle**. The watchdog presses it only when `trade_allowed` is False while LIVE is true, at most once per incident.

## 6. Samuel's standing preferences
- Run **live, never paper** (paper is allowed only on the PC as a shadow during migration while the droplet is still live).
- **No experiments on well-known strategies** — he wants original strategy innovation.
- **Keep moving without asking** at each step (except the safety rules below).
- **Build on his Exness Bot** strategy and self-learning loop.
- **No resets and no risk increases until an edge is proven.** Current verdict: no strategy is proven (10 live trades, +$84.21).

## 7. Safety rules (hard)
- Only ONE machine may run the live bot at a time (droplet OR PC). Never run LIVE=true on both — that doubles orders.
- The monitor routine is read-only: it may restart only the bot (mt5-bot.service on the droplet / the "BG Bot" scheduled task on Windows) and re-check AutoTrading via the watchdog. It never places, modifies or closes trades by itself.
- Never touch /opt/binance-bot, ufw/firewall, never reboot the droplet. Never touch the Exness terminal, its files or its bot.
- Never print, copy, commit or message passwords, API keys, tokens, webhook keys, cookies or card numbers. Secrets are referenced only by env var NAME (e.g. `NVIDIA_API_KEY`). The MT5 password is never stored in this project; the terminal keeps its own saved login. Never change the MT5 password (Blue Guardian forbids it).
- Never hedge against, mirror or copy the Exness account into Blue Guardian (or reverse) on the same or related instruments.
- Never force a trade to satisfy inactivity. Never delay a protective stop for the 2-minute rule.
- No git push, no uploads, no messages to anyone other than Samuel's own notifications, without Samuel's explicit request.

---

## 9. Profit-First Operating Mandate (Permanent — Dec 7, 2026)

- **Realized Net Profit (after spread, commission, and swap) is the ONLY KPI.** Never report uptime, green CI pipelines, trade volume, or indicator tweaks as "progress."
- **Separate execution from judgment:** Taking **zero trades** on low-conviction sessions or negative-expectancy instruments is a winning decision. Never take a trade just because a candle closed or a cron tick fired.
- **Negative-expectancy kill-switch:** Any symbol or strategy with negative net P&L after ≥ 5 live trades (or 0% WR after ≥ 2 trades) is immediately demoted to **PAPER-ONLY** via `config.json` (`LIVE_SYMBOLS`, `LIVE_NAS`) until it proves positive expectancy in shadow. As of Dec 7, 2026 (`docs/PROFIT_FIRST_AUDIT.md`), `US30` (−\$22.85, 28.6% WR) and `NAS100` `nas_overnight` (−\$16.24, 0% WR) are **PAPER-ONLY**; live capital is concentrated strictly on **`EURUSD`** (+\$45.07, 57.1% WR, +\$6.44/trade).
- **Profit-lock & streak brakes (enforced in `src/bot/london_orb.py`):**
  - `STREAK_HALF_RISK = 3`: After 3 consecutive live losses, automatically halve risk (`$20 → $10`) until a live win resets the streak.
  - `PROFIT_LOCK_DD_USD = 100.0`: Once closed peak exceeds `\$5,000 + \$100`, halt new live entries (`profit_lock_drawdown_halt`) if drawdown from peak reaches \$100 so a bad streak can never erase 100%+ of gains again.
