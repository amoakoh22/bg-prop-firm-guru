# Blue Guardian generic dry-run infrastructure — strategy unset
Samuel changed the plan: the EMA strategy and its backtest have been removed. The future strategy must be ported from his existing Fx TRADER bot. This release is ONLY an account-bound read-only risk monitor/service skeleton, not a trading bot and not a functioning strategy.

Account <BG_MT5_LOGIN> / BlueGuardian-Server only. LIVE must be boolean false; true refuses startup. No execution adapter, orders, position modifications, EA attachment or AutoTrading changes. The MT5 API is wrapped in a read-only function allowlist. Each 15-second check records strategy_pending_fx_trader_port and signal=null. Symbols and conservative quote/session guards remain defaults for later review; they are not a new trading strategy.

Kept generic infrastructure:
- higher balance/equity daily reset baseline at fixed 22:00 Africa/Accra; unknown anchor fails closed. A continuously observed flat unchanged account across reset establishes the anchor (otherwise it remains unknown). Daily stop latch at minus $130, firm floor minus $200.
- Closed-balance high watermark from reconciled full deal history, trailing floor high minus $300 capped at starting $5000, permanent lock within $100 of that floor.
- 70% margin gate; shared conservative lot/risk sizing helper, strict <50% best-day consistency tracking, account identity checks, external exposure rejection, missing protection warnings, inactivity alerts at 20/25/28 days. No forced inactivity trades.
- Atomic persistent state.json, rotated logs/signals.jsonl, reset-day summary-YYYY-MM-DD.json, KILL file, separate systemd service mt5-bot.service (user mt5; shares terminal private /tmp for Wine IPC).

Touch /opt/mt5/bot/KILL to block monitoring eligibility, or systemctl stop mt5-bot.service. Removing KILL releases only that manual switch, not risk latches. No risk/kill switch can close actual positions in this read-only release. Logs and summaries show actual account balances, not simulated strategy returns. All signal fields remain null until an approved Fx TRADER port is supplied. No bot can guarantee loss limits through gaps/slippage; protective stops may close trades in under two minutes, requiring firm clarification.

Rules references checked November 8, 2026:
https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules
https://help.blueguardian.com/en/articles/9661512-prohibited-trading-practices-account-policies
https://help.blueguardian.com/en/articles/9661525-platform-rules
Nano target 10%, daily 4%, closed-balance trailing 6%, separate withdrawal buffer 1%, no Nano Guardian Shield. Challenge and funded consistency strictly below50%. News allowed during challenge; funded ±5min affected high-impact/FOMC restriction. Funded mode is blocked because no validated news calendar is installed. Two-minute rule, no HFT/arbitrage/cross-account hedging. Margin exceeding80% prohibited. One actual trade per30days; monitoring is not a trade. Third-party management/execution explicitly prohibited; original code is not proof of permission. Literal off-the-shelf wording not confirmed in current fetched help pages. Resolve firm permission, reset DST and protective-exit interpretation before any live code.

Going live is deliberately impossible via config flip. First supply the existing Fx TRADER source/settings and port only after review and testing. Separately requires explicit trading approval, firm permission/clarifications, credible out-of-sample and dry-run validation, a reviewed execution adapter with SL/TP, order reconciliation, tested failure/kill handling, and owner-approved terminal AutoTrading changes. This release remains read-only regardless of future strategy plans.

No password or credentials are read. The existing authenticated MT5 session is reused. No Binance files/processes, firewall rules or reboot operations are involved.
