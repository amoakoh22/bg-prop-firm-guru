# Blue Guardian Nano: stronger-strategy search, round 2

Completed 2026-11-08 at about 20:20 Africa/Accra (UTC+0). This was box-only research. No trading was done and the droplet was not touched.
Code and data: /workspace/bg2/ (eng.py, strats.py, nano.py, run1.py, hold.py; logs in run1.log, res1.json and hold.log; trades in trades1.pkl).

## Verdict
**No candidate passed the gates (hold-out PF of at least 1.15, cost-stress PF above 1.05, at least 100 hold-out trades, Nano pass rate meaningfully above the bust rate). Do not treat any of these as a proven edge.**
- Best candidate: the **NAS100 overnight drift with a 200-day trend filter**. Hold-out PF was **1.097** over 250 trades and stayed at 1.078 under 1.5x cost stress, so it was positive but below the 1.15 gate. Its average was only +0.016R per trade, so passing Nano requires about $100 risk per trade. At that size the hold-out gave a **40% pass rate against a 58% bust rate**. This is the most robust signal found: it was positive in train, validation and hold-out.
- Month-end USD flow had a hold-out PF of 1.21 (1.13 under stress), but on only 66 trades. That fails the trade-count gate, and the Nano bust rate was higher than the pass rate.
- The EUR/GBP pairs stat-arb was good in train and validation (1.27 and 1.53) but **collapsed in the hold-out (PF 0.58)**. That is classic regime decay.
- An equal-weight ensemble of the three finalists had a hold-out PF of 0.97 and failed.
- Index NY-open fade, the Asian-range ORB and fade, and gold overnight all failed in train, so none were promoted.

## Data and protocol
- Dukascopy free M15 bid data, 2018-01-01 to 2026-11-06, flat bars removed. Symbols: EURUSD, GBPUSD, AUDUSD, NZDUSD, USDCAD, USDJPY, XAUUSD, US30, US500 and NAS100. USDCHF and EURGBP failed to download and were not needed. Time zones use real New York and London clocks with DST.
- Splits: **train 2018–2022, validation 2023–2024, hold-out 2025-01-01 to 2026-11-06**. Hold-out results were computed only once, for the finalists that had train PF above 1.05 and validation PF above 1.15 (one per family). No parameters were changed afterwards.
- Entry is at the next bar's open after the signal. Stops are checked before targets within a bar (stop-first).
- Round-trip costs include spread plus $7/lot commission for FX: EURUSD 1.4 pips, GBPUSD 1.9, AUDUSD 1.8, NZDUSD 2.2, USDCAD 2.2, USDJPY 1.6, XAU $0.35, US30 3.0 pts, US500 0.6, NAS100 2.0. The stress test uses 1.5x those costs.
- Nano simulator: a fresh $5,000 start on every trading day of the period, fixed $ risk per R, and 180 trading days maximum. Rules modelled: target +$500; daily loss limit -$200, using the worst intraday cumulative closed P&L (17:00 NY reset); trailing floor at the highest closed balance minus $300, locked at $5,000; best day must be below 50% of total profit. All strategies hold far longer than 120 seconds. Notional at these risk sizes stays far below 80% margin at 1:20.
- Caveats:
  - Dukascopy CFD prices are not Blue Guardian's feed.
  - News filtering covers NFP days only, since no FOMC/CPI calendar was available.
  - Intraday open-equity drawdown is approximated from closed trades, which is slightly optimistic.

## Families tested (40 configs; train/validation PF are in res1.json)
| Family | Rules | Train PF | Val PF | Promoted? |
|---|---|---|---|---|
| Index overnight drift | Long at 18:15 NY on Mon–Thu, exit 09:30 NY next day. Stop k×ATR14(daily). Optional filter: 16:00 close above SMA200. k∈{1,2}; NAS/US500/US30 | NAS k1 trend: 1.12; others 0.93–1.04 | 1.31–1.53 | NAS k1 trend |
| Gold overnight | Long XAU at 18:15 NY, exit 03:00 or 08:00 NY. k∈{1,2}; trend on/off | 0.92–1.02 | 1.53–1.65 | No (train) |
| NY-open index fade | If the 09:30–09:45 move is at least k×ATR, fade at 10:00. Target the 09:30 open, stop s×ATR, exit 15:45. Skip NFP | 0.67–0.96 | 0.63–1.02 | No |
| Asian-range regime switch | Range 19:00–02:00 NY. ORB if range/ATR<q (stop at the other side, 1.5R target); fade if range/ATR>q (target the midpoint). Window 02:00–05:00 NY | 0.74–0.84 (ORB); fade had too few trades | ≤1.05 | No |
| Month-end USD flow | Last trading day of the month, 10:00–16:00 London. Buy EURUSD/GBPUSD/AUDUSD if S&P is up month-to-date, else sell. Stop s×ATR | 1.19–1.21 | 1.31–1.90 | s=0.6 |
| EUR/GBP stat-arb | H1 log(EURUSD/GBPUSD) z-score over lookback L. Enter when |z| is between z and z+1.5, exit at z=0, stop 1.5σ, 48h max. Both legs costed | 0.92–1.31 | 0.77–1.53 | z2, L480 |
| Ensemble | Equal-R union of the three finalists | n/a | n/a | Tested in hold-out only |

## Hold-out results (2025-01 to 2026-11) and Nano outcomes
| Candidate | n | PF | PF at 1.5x cost | avgR | Nano @$50 pass/bust | Nano @$100 pass/bust (stress) |
|---|---|---|---|---|---|---|
| NAS100 overnight, k=1, SMA200 | 250 | **1.097** | 1.078 | 0.016 | 0% / 66% | **40% / 58%** (35%/62%) |
| Month-end flow, s=0.6 | 66 | 1.208 | 1.132 | 0.058 | 0% / 45% | 9% / 77% |
| EURGBP pairs z2 L480 | 76 | 0.584 | 0.521 | -0.144 | 0% / 16% | 0% / 93% |
| Ensemble | 392 | 0.965 | 0.916 | -0.008 | 3% / 92% | 21% / 75% |
At $25 risk, no candidate passes within 180 days because the edge per trade is too small. The ensemble busts 39% of the time at 1.5x costs.

### Exact rules for the closest candidate: NAS100 overnight drift
- Signal: on Mon–Thu, if NAS100's 16:00 New York close is above the 200-day SMA of 16:00 closes, buy at 18:15 NY. That is after the 17:00 rollover, so no swap is charged.
- Exit: market close at 09:30 NY the next day. Protective stop at entry minus 1.0×ATR14(daily). No take-profit, and no trades on Fridays or weekends.
- Hold-out: 250 trades, 56.8% wins, PF 1.10. It was positive in all three periods, but the edge is thin (about 0.02R per trade with the wide stop).

## Public research (web, Nov 2026)
- Parmeshwar, "Three textbook edges meet the spread" (rahulsp.com): on index CFDs, gap-fade and IBS fail after spread. RSI(2) is weakly positive but trades too rarely.
- Makeph/honest-backtest (GitHub): session mean-reversion on MES/MNQ looked good on short data and died on a full year. Prop Monte Carlo found that a thin edge cannot both hit the target and survive the trailing drawdown.
- trading.geo.bg: the most robust prop-passing pattern was **overnight long NQ above the 200-day average** (6pm NY to 9:30 open). It passed 81% on a large, no-deadline account, but this varied from 35% to 100% by start year. Mined rule mixes dropped from 70–85% to 15–32% out of sample. Our replication on the $5K Nano agrees: the direction is real, but the $200 daily and $300 trailing limits are too tight for the size needed.
- The common conclusion is the same: almost nothing survives costs plus out-of-sample, and tight trailing drawdowns are the binding constraint.

## Honest bottom line
With about 9 years of data, no strategy cleared the gates. The only signal that persisted across all periods (NAS overnight drift) is too weak to pass Nano reliably. At the risk needed to reach +$500, it busts more often than it passes (hold-out 40% pass, 58% bust).
Options:
- (a) Forward-test NAS overnight in dry-run alongside London ORB.
- (b) Keep live risk at about $15–25 per trade, accepting that passing will be slow or may not happen.
- (c) Do not scale risk up to "force" a pass before Nov 17.
London ORB was not re-run on this longer data; that is a sensible next test.
