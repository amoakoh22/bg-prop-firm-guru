# Profit-First Forensic Self-Reflection (Dec 7, 2026)

**KPI:** Realized Net Profit (after spread, commission, and swap). Uptime, green pipelines, and trade volume are **not** progress.

---

## 1. Net Equity Reality Check (Authoritative MT5 Broker Ledger, `f902c01`, n = 16)
- **Starting Balance:** \$5,000.00
- **Peak Closed Balance:** \$5,137.70 (+2.75%, reached Nov 11 after 5W / 1L)
- **Current Balance:** \$5,005.98 (**+\$5.98 net**, **+0.12%**)
- **Max Drawdown from Peak:** **−\$146.63 (−2.85%)** — trough \$4,991.07 on Nov 27
- **Verdict:** **We are NOT making money.** After 4 weeks, the account sits essentially flat (+\$5.98 total = \$0.37/trade) after giving back **106.5% of peak gains** in a **9-trade consecutive losing streak** (Nov 12–27). Furthermore, a duplicate exit bug in the legacy PC log inflated reported P&L to +\$20.89 when true broker net P&L was +\$5.98.

## 2. Where Is the Leak? (Forensic Breakdown)

| Bucket | Trades | W / L | Win Rate | Net P&L | Avg Win | Avg Loss | Expectancy |
|---|---:|---:|---:|---:|---:|---:|---:|
| **EURUSD** (`london_orb`) | 7 | 4 / 3 | 57.1% | **+\$45.07** | +\$25.60 | −\$19.11 | **+\$6.44/trade** |
| **US30** (`london_orb`) | 7 | 2 / 5 | 28.6% | **−\$22.85** | +\$34.45 | −\$18.35 | **−\$3.26/trade** |
| **NAS100** (`nas_overnight`) | 2 | 0 / 2 | 0.0% | **−\$16.24** | \$0.00 | −\$8.12 | **−\$8.12/trade** |
| **Longs (`buy`)** | 9 | 2 / 7 | 22.2% | **−\$53.70** | +\$27.21 | −\$15.44 | **−\$5.97/trade** |
| **Shorts (`sell`)** | 7 | 4 / 3 | 57.1% | **+\$59.68** | +\$29.23 | −\$19.07 | **+\$8.53/trade** |
| **London Exits (07–13 UTC)** | 3 | 0 / 3 | 0.0% | **−\$56.33** | \$0.00 | −\$18.78 | **−\$18.78/trade** |
| **NY Exits (13–21 UTC)** | 13 | 6 / 7 | 46.2% | **+\$62.31** | +\$28.55 | −\$15.57 | **+\$4.79/trade** |

- **Primary Leak (87% of EURUSD profits wiped out):** `US30` (−\$22.85, lost 5 straight after Nov 10) + `NAS100` `nas_overnight` (−\$16.24, 0% WR) = **−\$39.09** net drag (**\$108.00 / \$165.33 = 65.3%** of all gross losses).
- **Direction Leak:** Every single **Long** after Nov 9 lost (`0W / 7L = −\$108.11`). **EURUSD Shorts** alone generated **+\$63.68** (`3W / 1L`, 75% WR, +\$15.92/trade).

## 3. Expectancy & Edge Audit (Overall Portfolio)
- **Win Rate:** `37.5%` (`6W / 10L`)
- **Avg Win:** `+$28.55` (`+1.40R`) | **Avg Loss:** `-$16.53` (`-0.81R`) | **Payoff Ratio:** `1.73`
- **Mathematical Expectancy:** `(0.375 × $28.55) − (0.625 × $16.53) = +$0.37/trade` (Profit Factor **1.04**)
- **Plain Admission:** At the portfolio level, expectancy is **flat (no statistically meaningful edge)**. Only `EURUSD` (`+$6.44/trade`, 57.1% WR) has shown positive live expectancy so far.

## 4. Automation Bias Check
- **Guilty.** `london_orb` enters mechanically on the first M5 close outside the 08:00–09:00 London range with `buffer = 0.0` and zero losing-streak brake or profit-lock. During choppy sessions (Nov 12–27), it blindly fired **9 straight losses** without pausing or reducing risk.
- **Rule going forward:** Execution infrastructure (cloud runner, sizing, stops, profit-locks) is **never** a reason to trade. Taking **zero trades** on negative-expectancy instruments or during drawdown halts is a winning decision.

## 5. Profit-Lock & Risk Architecture (Enforced in Code Dec 7, 2026)
1. **Hard Daily Loss Cap:** \$100 internal daily stop (50% of Blue Guardian's \$200 limit).
2. **3-Loss Streak Risk Halving (`STREAK_HALF_RISK = 3`):** After 3 consecutive live losses, automatically halve risk (`\$20 → \$10`) until a live win resets the streak.
3. **Trailing Equity Profit-Lock (`PROFIT_LOCK_DD_USD = 100.0`):** Once closed high-water mark exceeds `\$5,000 + \$100`, if drawdown from peak reaches `\$100`, halt new live entries (`profit_lock_drawdown_halt`) so a bad streak can never erase 100%+ of gains again.
4. **Negative-Expectancy Kill-Switch:** Any symbol/strategy with negative net P&L after ≥ 5 live trades (or 0% WR after ≥ 2 trades) is demoted to **PAPER-ONLY** immediately until positive expectancy is proven in shadow.

## 6. Immediate Actions Executed (Dec 7, 2026)
- **Demoted `US30` and `NAS100` (`nas_overnight`) to PAPER-ONLY** in `src/bot/config.json` (`"LIVE_SYMBOLS": ["EURUSD"]`, `"LIVE_NAS": false`) and enforced in `src/bot/london_orb.py`.
- **Concentrated 100% of live capital on `EURUSD`** (`london_orb`), the sole positive-expectancy bucket (`+$45.07`, 57.1% WR, `+$6.44/trade`).
- **Enabled `STREAK_HALF_RISK=3` and `PROFIT_LOCK_DD_USD=100.0`** in `src/bot/london_orb.py`.
- **Saved permanently** to `docs/PROFIT_FIRST_AUDIT.md`, `migration/AGENTS.md`, and `migration/GEMINI.md`.
