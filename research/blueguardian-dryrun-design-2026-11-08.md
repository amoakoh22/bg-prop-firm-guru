# Blue Guardian $5K Nano dry-run design — awaiting design approval

## Scope and safety
Build a read-only MT5 observer under /opt/mt5/bot. No order_send, order modification, position closing, EA attachment or enabling AutoTrading. LIVE=false; LIVE=true must cause a fail-closed exit in this first release, not enable execution. A later separately approved, tested execution adapter is required. Log blocked and qualifying signals; never imply signals are executed orders. No work in /opt/binance-bot, firewall edits, reboots, password changes, or credential reads. Reuse the running authenticated MT5 session.

## Verified official sources (read November 8, 2026)
1. https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules
2. https://help.blueguardian.com/en/articles/9661512-prohibited-trading-practices-account-policies
3. https://help.blueguardian.com/en/articles/9661525-platform-rules

Nano: 10% profit target; 4% initial-balance daily drawdown, using higher of balance/equity at 5pm EST; 6% trailing drawdown based on highest closed balance, locking at initial balance at 6% profit. A separate 1% withdrawal buffer applies after the lock. Sources do not describe that withdrawal buffer as an extra $50 equity breach floor. Nano has no Guardian Shield. Highest profit day must be STRICTLY BELOW 50% of total profit in challenge and funded phases. No minimum evaluation days; funded withdrawals require five profitable days of at least 0.5% each.

News allowed during evaluation; funded opening/closing prohibited within five minutes before/after affected high-impact news, including FOMC. Overnight/weekend holding allowed. EAs allowed when configured for the trader's own strategy/style. Third-party management/execution is explicitly prohibited. I did not find the exact 'off-the-shelf' phrase in the current fetched help pages; do not claim its absence proves permission. Original source code alone does not prove compliance with the management or strategy policy. Written firm clarification is needed before any agent-managed live operation.

Tick-scalping/HFT/arbitrage prohibited; minimum hold two minutes. Within-account hedging allowed, cross-account hedging prohibited. Margin usage exceeding 80% is gambling. At least one actual trade every 30 days; dry-run signals DO NOT count. Warn about inactivity, never force an order. The original provided password cannot be changed.

## Unresolved compliance questions
- Official pages say fixed 5pm EST; that is 22:00 Africa/Accra if EST is literal. Confirm whether they mean New York local time with DST in other seasons. For today (November 8) both agree. Conservative live readiness requires explicit timezone handling, never a naive UTC date boundary.
- Stops, TP, broker liquidation, gaps and emergency loss liquidation can close trades before 120 seconds. A bot cannot guarantee both a two-minute minimum hold and immediate hard protective exits. Do not delay protective stops to satisfy holding time; require the firm's written exception interpretation before live readiness.
- Neither $25 nominal stop risk nor $130/$100 safety buffers can guarantee loss limits under gaps/slippage/disconnection. State this in documentation.
- A new account state cannot assume a $5,000 reset anchor if earlier positions, profits or equity snapshots are unknown. Missing state or missed reset with unknown open equity must fail closed.

## Approaches considered
A. H1 EMA trend entry with ATR protection (recommended): few decisions, easy audit, hourly closed candles avoid tick scalping. Not assumed profitable.
B. London-session breakout: understandable but more sensitive to news, opening spreads and DST.
C. External/purchased EA: reject; not this task and creates ownership/compliance issues.

## Proposed first dry-run strategy
Only EURUSD and GBPUSD; exclude XAUUSD initially. On fully closed H1 bars, generate long when EMA20 crosses above EMA50, short on the reverse. ATR14-based proposed stop 2 ATR from a realistic bid/ask entry and target 3 ATR (1.5R). Default nominal risk 0.25% of conservative capital, capped at $25 including estimated commission/slippage reserve. Floor lots to volume_step; reject minimum lots above the risk budget. Do not optimize parameters against the backtest. One simulated position maximum account-wide to avoid correlated USD exposure. One signal per symbol per closed bar. Mon–Fri liquid session only; no stale quotes, missing bars, excessive spreads (initial EURUSD 1.5 pips, GBPUSD 2.0 pips), rollover entries or arbitrary symbols. The supplied strategy is a design proposal, not a claim to a proprietary market edge.

## Risk engine requirements
- Lock account/server identity: <BG_MT5_LOGIN> / BlueGuardian-Server; USD, initial 5000.
- Firm daily floor = reset max(balance,equity) - 200. Persistent soft daily stop at reset anchor - 130; once reached, lock until the next verified reset even if equity recovers. Test both positive and negative overnight floating P&L.
- Reconstruct closed-balance high watermark from account history, including costs; compare broker/dashboard truth when available. Firm trailing floor = min(5000, highest closed balance - 300), starting 4700. Persistent total lock if equity <= floor + 100. Pending/proposed and existing worst-case SL risk must fit remaining daily and total buffers.
- Fail closed on external/manual orders or positions unless explicitly reconciled; do not close them in dry-run. Monitor missing SL/TP, margin and minimum hold as violations, not pretend to enforce them via read-only code.
- Margin/equity below 70% internally (buffer below the firm's 80% ceiling), with proposed margin via order_calc_margin and conservative equity. No simultaneous long/short hedging, martingale, grid, copying or execution bursts.
- Stop prospective entries at $500 realized net profit; flag target eligibility only when flat and best-day/total-profit < 0.5. Do not continue risk merely to force consistency compliance.
- Persistent daily reset snapshots and total latch; corrupt/missing state, stale ticks, disconnected terminal, clock anomalies, unexpected account, insufficient history => signal BLOCKED.
- Kill switch /opt/mt5/bot/KILL: existence stops prospective signals immediately; no orders/closures in dry-run. systemctl stop mt5-bot is the second kill switch.
- Inactivity alerts at 20, 25, 28 days, not automatic trades; initial deadline must come from purchase/account activation records if no completed trade exists.

## Runtime/integration design
Pure Python risk/strategy modules plus a minimal read-only MetaTrader5 adapter in the installed Wine Python. Separate systemd service User=mt5, Requires/After=mt5.service and joins the MT5 service mount namespace (JoinsNamespaceOf=mt5.service with matching PrivateTmp, or a verified equivalent) so Wine IPC and Xauthority remain reachable. Prove this with account_info, not just process existence. No new public ports. Use the dedicated prefix; startup scripts must not kill the shared MT5 wineserver when the observer stops. Single-instance lock and Restart=on-failure. Resource cap/CPU priority chosen after measuring, without disrupting MT5 or Binance.

Files: config.json, strategy.py, risk.py, state.py, mt5_readonly.py, main.py, backtest.py, tests/, README.md. Linux launcher and /etc/systemd/system/mt5-bot.service. Atomic state updates; JSONL rotation at /opt/mt5/bot/logs; date-labelled daily summary including observed account P&L, signal counts, blocked reasons, inactivity deadline and explicit DRY-RUN / zero execution status. Paper outcomes must be labelled simulated and kept separate from actual account P&L.

## Test-first acceptance criteria
Start with failing unit tests for daily reset anchoring, reset-time DST configuration, drawdown lock, trailing watermark, restart persistence, insufficient state, volume rounding, commission-inclusive sizing, correlated exposure, spread/stale data rejection, duplicate bar rejection, consistency strict inequality and inactivity warning without execution. Safety test imports a fake MT5 API whose order_send raises and proves no runtime path calls it; configuration LIVE=true must refuse startup. Integration smoke tests should read account and bars with AutoTrading off and leave both MT5 and Binance processes intact. Kill-switch and service stop/restart tests must not stop terminal64.exe or wineserver.

## Backtest requirements
Read-only MT5 history, chronological holdout and next-bar fills; use M1 bars for sequencing where possible, realistic spread and stated commission interpretation, slippage stress and conservative stop-first outcome if both stop/target hit within a bar. Report exact date range, sample size, trade count, return, drawdown, fees, profit factor, exposure and unfilled/ambiguous cases. H1-only data cannot validate the two-minute holding rule or intrabar drawdown; say so. Zero/insufficient market history is not a successful backtest. No guarantee of future profits or challenge passage.

## Go-live is not a single config flip
Requires owner approval of the design, verified written firm permission/clarifications, sufficient out-of-sample/paper results, account state reconciled to broker drawdown/reset figures, a separate execution adapter with hard SL/TP, robust order reconciliation and gaps/disconnection policy, tested risk kill switches, new explicit approval to place orders, and only then enabling AutoTrading for that approved release. The first release rejects LIVE=true by design.

## Current implementation blockers
The brainstorming workflow requires design approval before implementation. This executor cannot ask Samuel directly; parent should present the design for approval. The code-changes workflow requires Cursor CloudAgent for nontrivial greenfield implementation, but GetDynamicTools finds no CloudAgent/Subagent/WakeParent capability here. No bot code, bot service or backtest has been created or launched in this phase. This document is research/design only.
