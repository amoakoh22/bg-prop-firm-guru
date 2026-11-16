# Blue Guardian Nano — stronger-strategy search

Completed 2026-11-08 19:59 Africa/Accra (UTC+0). Offline research only; no recommended trading strategy.

## Verdict / headline results

**No candidate qualified: 0 of 43 configurations. Do not deploy or trade these results.**

* 34 fixed base configurations, including two monthly walk-forward logistic regressions, plus nine causal adaptive configurations. No additional symbol subsets were promoted.
* Best validation result, London ORB (buffer0, stop1.5 range widths): **PF 1.165, +12.69R, +$235.01, 149 trades**. Training: **PF 0.916, -16.06R, $-363.24**, 427 trades. It fails both train profitability and validation PF>1.2.
* With $10/lot plus one pip per side, the same London parameters fall to **PF 1.010, +0.83R**, 149 validation trades. That is effectively flat, not a robust edge.
* The learned-model variants both have validation **PF 0.830, -51.21R, 420 trades**. Their causal symbol filter improves PF only to **0.980**, still losing.
* **No final holdout P/L was evaluated and no Nano account simulation was run**, because no finalist passed the predeclared train/validation gates. “Not run” is not a 0% pass rate. The final20% remains sealed against strategy-return evaluation.

The headline PF values include the conservative financing proxy described below. They do not establish that these economic strategy families never work; they reject this small, specified grid on this tape at these executable lot/risk constraints.

## 1. What was fixed before returns were tested

Protocol: `/workspace/bg-strategy-search/preregister.md`; machine-readable grid: `grid.json`; frozen-selection record: `finalists-frozen.json`. A steering amendment added logistic regression before any candidate return test. A second pre-return clarification specified one first range/level signal per symbol/day and nine adaptive tests.

The original experiment plan was retained: tune on earliest60%, validate on next20%, evaluate final20% only for pre-qualified finalists. Selection was NOT based on challenge pass rates. At most one finalist per family, maximum three total; none qualified. After a fail, neither parameter grids nor acceptance thresholds were relaxed.

### Predeclared economic candidates and variant counts

| Family | Economic motivation / rule | Universe | Base variants |
|---|---|---|---|
| H4 momentum | 30/60-bar price change; ATR stop2/3; target3R; five-day maximum hold | 12-symbol trend basket | 4 |
| D1 momentum | 20/60-day price change; ATR stop2/3; target3R; ten-day maximum hold | Same basket | 4 |
| London ORB | 08:00–09:00 London local opening range; next3h M5-close breakout; buffer0/0.1 H1 ATR; stop1/1.5 ranges; target2R | EURUSD, GBPUSD, XAUUSD, US30, NAS100 | 4 |
| New York FX ORB | 08:00–09:00 New York local range, not the09:30 equity cash open; same small grid | Same five | 4 |
| Asian breakout | 00:00–06:00 UTC range; entry06:00–10:00 UTC; buffer0/0.1 ATR; stop1 range; target1.5/2R | EURUSD, GBPUSD, AUDUSD, NZDUSD, XAUUSD | 4 |
| Asian fade | Fade excursion0.1/0.2 ATR; stop1/1.5 ATR; target range midpoint; minimumRR1 | Same four FX pairs, excluding gold | 4 |
| Daily-level reversion | Fade prior daily high/low; D1 EMA20/60 gap <0.5/1 dailyATR; stop1/1.5 H1ATR; target prior close; minimumRR1 | EURCHF, AUDNZD | 4 |
| Fx TRADER fragment | Original H4 EMA50/200, H1 EMA20 and RSI30–70 agreement; stop1/1.5 ATR; target1.5/2R | AUDUSD, NZDUSD | 4 |
| Lightweight learned model | Pooled logistic regression; regularizationC0.1/1; probability0.55/0.45; ATR stop1; target1.5R; max24h | 12-symbol trend basket | 2 |
| Carry + trend | Not tested: absent historical swap/rate/dividend tape; current swap cannot be backfilled honestly | Ineligible | 0 |
| Volatility diversification | Equal-dollar ATR/range stop risk, two portfolio slots, one position per symbol; part of every family | Not another optimized signal | 0 |
| Adaptive layer | Monthly trailing90-day completed-paper-trade symbol filter, one train-selected base variant per family | Nine families | 9 |

The 12-symbol trend basket is EURUSD, GBPUSD, USDJPY, AUDUSD, NZDUSD, USDCAD, EURJPY, GBPJPY, USDCHF, XAUUSD, US30 and NAS100. Read-only broker discovery also confirmed SPX500; it was deliberately not added to the grid. EURCHF/AUDNZD were exported for the reversion candidate; USDCHF additionally supplies CHF conversion.

Session/range/level models aim to close at20:00 UTC; execution waits for the next actual quote if a maintenance break or closure intervenes. They are not guaranteed to avoid every rollover. First qualifying daily signal only; no repeated daily attempts or optimizing which breakout to choose.

## 2. Data, clocks and leakage controls

| Segment | Start | End (exclusive) |
|---|---|---|
| Train | 2025-07-07 15:15 Africa/Accra (UTC+0) | 2026-04-26 21:00 Africa/Accra (UTC+0) |
| Validation | 2026-04-26 21:00 Africa/Accra (UTC+0) | 2026-08-02 21:00 Africa/Accra (UTC+0) |
| Holdout — no strategy-return evaluation | 2026-08-02 21:00 Africa/Accra (UTC+0) | 2026-11-06 22:00 Africa/Accra (UTC+0) |

All displayed times use Africa/Accra (UTC+0). Internal CSV timestamps remain the original broker-wall-clock encodings, NOT genuine UTC epochs. The ranges above are converted using the explicitly stated clock hypothesis.

* Broker H1/H4 history supplies warmup; original H1 history begins November2024, and newly exported symbols have roughly three years. The common executable M5 tape is only July2025–November2026 (about16months). It cannot establish multi-cycle or full-multiple-year robustness. Training spans two **partial** calendar years; validation is one partial2026 slice.
* Fourteen tested symbols × four timeframes =56 series audited: **0 invalid OHLC bars and 0 remaining duplicate timestamps**. Raw export files, series coverage, current specs, zero-spread shares and hashes are retained. Missing/gapped symbol quotes are not replaced with repeated old highs/lows: only the last close is carried for valuation; entries require actual symbol bars and positive recorded spread.
* FX closes repeatedly appear at Friday23:55 and reopen Monday00:00 in the raw timestamps. The new research infers the common MT5 **NY+7 server clock**, equivalent to UTC+2 winter/+3 US summer, and applies real London/New York DST via zoneinfo. This corrects treating broker-wall-time encodings as UTC, but the actual broker offset has not been independently confirmed; session findings remain conditional on that assumption. The prior backtest's simple UTC-clock interpretation is not silently carried forward.
* Signals use completed H1/H4/D1 or M5 bars; entry is the next M5 opening after the signal, never the signal's closing price. Entries must have a real quote at the signal-completion timestamp. Targets are determined from the completed signal, not a future fill. All trade paths stop at their own evaluation-segment boundary, and remaining positions are forced flat at the last observable segment price; no position crosses a split. Time exits inside market closures wait for the first subsequent tradable quote instead of assuming a fictitious earlier close.
* Protective SL/TP are never delayed to engineer a two-minute holding time. Same-M5-bar SL/TP ambiguity is resolved SL-first unless five complete M1 bars allow finer ordering. M1 is materially shorter than M5 history, so some durations remain ambiguous; e.g. seven possible sub-two-minute exits in the base learned-model validation diagnostic. These are not certified compliant.
* The earlier Fx TRADER research already examined some of this final-period market tape. Therefore this is a **sealed new-search holdout, not a genuinely virgin market sample**. Mechanical loading/audits and fixed causal indicator/label arrays cover the full files; holdout labels are not consumed by fitting, selection or P/L evaluation. No holdout candidate-return table was calculated. Genuine confirmation still needs fresh forward or independent data.

### Costs, executable risk and margin

* $20 search risk ceiling per trade includes actual bid/ask stop distance plus $5 round-trip commission per lot. Volume minimum/step rounding is obeyed; therefore actual risk is often below$20 and gold can be untradeable at minimum lot. Equal dollar risk is not equal fixed lots. R is summed per actual trade's initial stop-plus-execution-cost risk; it need not equal dollar P/L divided by20.
* Entry/exit use broker-recorded M5 spreads, not an assumed universal tight spread. Bar spread fields are not a tick-perfect opening bid/ask reconstruction and may understate instantaneous spreads. FX/JPY pip conventions and gold0.1/index1.0 price-unit slippage are explicit. Existing spread limits are retained for FX/gold; indices are treated in price points, not FX pips.
* Additional negative financing proxy: $20/lot per calendar night for FX/indices, $100/lot for gold, triple at Wednesday rollover. No positive carry credit. **This is a conservative sensitivity assumption, not the broker's historical swap tape.** It is included in selection to avoid manufacturing a long-hold edge from missing overnight costs. Initial stop-risk sizing does not reserve all future financing or gap losses; these can increase ultimate loss beyond the initial ceiling.
* Stress: $10/lot plus one pip each way, with size rounded again to the same$20 risk ceiling. $5 is applied to every tested instrument, including CFDs; instrument-specific historical commission schedules are unavailable. Same-admission zero-financing counterfactuals are shown separately, never used to promote a candidate.
* $5K initial balance, max two open positions, one per symbol, projected margin <80% equity. Actual read-only MT5 margin calls reconfirmed20:1: US30 one lot=$2,565.30 at51,306; NAS100 one lot=$13,499.84 at26,999.67 (contract10). FX/cross base-currency conversion and actual volume constraints are included. Conversion quotes use contemporaneous M5 opens, not future bar closes; within-bar currency conversion remains approximate.
* The search portfolio is an expectancy screen, **not a Nano account with daily/trailing stop-out**. Drawdown columns below are closed-trade P/L drawdown, not tick/equity drawdown, and must not be mistaken for firm-rule certification.

## 3. Selection criteria and multiple-testing awareness

All43 fixed configurations were evaluated on train/validation. Train: PF>1.05, positive net dollars/R, ≥100 portfolio closes. Validation: PF>1.2, positive net dollars/R, ≥30 closes. Both splits additionally require ≥60% positive eligible standalone symbols (eligible means≥15 closes per symbol), with ≥3 eligible symbols in broad baskets or both symbols in the two-instrument baskets; positive portfolio dollars in a strict majority of calendar-year slices. At least one one-coordinate parameter neighbour must have validation PF>1.1 and positive dollars. Full results and neighbour records are retained even for rejects.

The best-looking validation result is a **winner among43 tests**, not independent evidence. No p-value corrected for this model search is claimed. Nine extra cost-stress replays are diagnostics of the nine train-chosen base configurations, not new optimized strategies; the weekly bootstrap also does not create new candidate variants. A discarded pre-completion debug replay found timestamp-resolution/time-exit bugs; it was corrected and all43 configurations rerun unchanged, without opening the holdout. Debug artifacts are retained; no thresholds or economic parameters were adjusted to its returns.

### Training-selected base representative from each family

Each representative below was selected by training netR only; it is not a recommendation.

| Variant | IS N | IS PF | IS netR | VAL N | VAL PF | VAL netR | VAL positive/eligible symbols | Holdout |
|---|---|---|---|---|---|---|---|---|
| asia_break_0.1_2.0 | 422 | 0.975 | -5.05 | 148 | 0.861 | -10.56 | 2/4 | Sealed |
| asia_fade_0.1_1.0 | 488 | 1.096 | 24.93 | 174 | 0.781 | -22.83 | 0/4 | Sealed |
| d1_mom_20_3.0 | 23 | 0.326 | -7.44 | 18 | 0.570 | -1.93 | 0/0 | Sealed |
| daily_mr_0.5_1.5 | 67 | 0.978 | -0.30 | 43 | 0.574 | -10.28 | 0/1 | Sealed |
| h4_mom_30_3.0 | 125 | 0.301 | -50.55 | 44 | 0.268 | -16.86 | 1/10 | Sealed |
| legacy_pullback_1.5_2.0 | 517 | 0.656 | -141.58 | 174 | 0.734 | -34.68 | 0/2 | Sealed |
| logistic_1.0_1.5 | 1189 | 0.850 | -110.15 | 420 | 0.830 | -51.21 | 3/12 | Sealed |
| london_orb_0.0_1.5 | 427 | 0.916 | -16.06 | 149 | 1.165 | 12.69 | 3/5 | Sealed |
| ny_orb_0.0_1.5 | 474 | 0.966 | -2.91 | 159 | 1.030 | 1.10 | 2/4 | Sealed |

### Cost sensitivity of those same representatives (validation)

| Variant | Base PF | Stress PF | Stress netR | No-financing PF¹ | Base financing $ |
|---|---|---|---|---|---|
| asia_break_0.1_2.0 | 0.861 | 0.670 | -25.95 | 0.861 | 0.00 |
| asia_fade_0.1_1.0 | 0.781 | 0.508 | -51.42 | 0.781 | 0.00 |
| d1_mom_20_3.0 | 0.570 | 0.533 | -2.14 | 1.302 | 45.20 |
| daily_mr_0.5_1.5 | 0.574 | 0.362 | -16.09 | 0.574 | 0.00 |
| h4_mom_30_3.0 | 0.268 | 0.233 | -17.69 | 0.518 | 125.00 |
| legacy_pullback_1.5_2.0 | 0.734 | 0.576 | -54.57 | 0.850 | 332.00 |
| logistic_1.0_1.5 | 0.830 | 0.644 | -96.52 | 0.861 | 160.20 |
| london_orb_0.0_1.5 | 1.165 | 1.010 | 0.83 | 1.170 | 6.00 |
| ny_orb_0.0_1.5 | 1.030 | 0.839 | -11.41 | 1.035 | 6.40 |

¹ Same admission/size counterfactual; not a new zero-financing rerun or an exploitable carry result. The D1 no-financing PF above1.2 comes from only18 validation trades and fails the sample-size/breadth gates regardless. Most of the poor results are not rescued by removing this proxy.

## 4. Learned model and adaptive results

Logistic regression features: completed-H1 returns over1/6/24bars normalized by ATR; price-to-EMA20/ATR; completed-H4 EMA50/200 direction; ATR/price; trailing100-bar ATR percentile regime; sine/cosine UTC session hour. Features are standardized **inside each monthly fit**. Labels are subsequent four-H1-bar price-return signs. Each fit uses only the preceding180 calendar days, only label-end timestamps strictly before the month starts, and at least1,000 matured pooled samples. No future month can enter its scaler or coefficients. C0.1/1 are the only learned-model hyperparameters tested. No LLM, feature-subset search or threshold tuning was used. The direction objective ignores costs; cost-paid P/L gates reject it nonetheless.

The additional adaptive layer does not learn from future trade exits: monthly, it checks the preceding90 calendar days of completed standalone paper closes; at least10 observations and net positive/PF>1.05 allow a symbol; sufficient negative evidence blocks it; insufficient history stays neutral. Reference paper outcomes update causally even if the live-style two-slot portfolio would have skipped them. These are paper-observable counterfactual fills, not claims of actual account profits.

| Family / base chosen on train | Base train PF | Adaptive train PF | Base validation PF | Adaptive validation PF | Adaptive validation N | Adaptive validation netR |
|---|---|---|---|---|---|---|
| asia_break | 0.975 | 1.013 | 0.861 | 0.765 | 140 | -17.42 |
| asia_fade | 1.096 | 1.120 | 0.781 | 0.530 | 55 | -17.76 |
| d1_mom | 0.326 | 0.326 | 0.570 | 0.570 | 18 | -1.93 |
| daily_mr | 0.978 | 0.923 | 0.574 | 0.538 | 38 | -9.78 |
| h4_mom | 0.301 | 0.233 | 0.268 | 0.540 | 25 | -6.33 |
| legacy_pullback | 0.656 | 0.613 | 0.734 | — | 0 | 0.00 |
| logistic | 0.850 | 0.832 | 0.830 | 0.980 | 216 | -2.61 |
| london_orb | 0.916 | 0.892 | 1.165 | 0.982 | 137 | -1.80 |
| ny_orb | 0.966 | 1.247 | 1.030 | 0.939 | 76 | -4.53 |

The filter sometimes improves in-sample figures but does not generalize: NY ORB adaptive training PF1.247 falls to0.939 in validation; Asian fade adaptive training PF1.120 falls to0.530. Legacy pullback eventually blocks everything in validation (zero trades), which is abstention, not profitability. Learning is retained as a tested risk-selection idea, not treated as a magic edge generator.

## 5. Holdout and Nano simulations — intentionally not run

| Stage | Eligible candidates | Result |
|---|---|---|
| Train/validation acceptance | 0 | All43 rejected |
| Final20% holdout | 0 | No strategy P/L evaluated; still sealed |
| Recommended strategy | 0 | None |

| Risk/trade | Finalist accounts simulated | Pass share | Breach share | Incomplete share | Expected/median days to pass |
|---|---|---|---|---|---|
| $15 | 0 | N/A | N/A | N/A | Not estimable |
| $25 | 0 | N/A | N/A | N/A | Not estimable |
| $40 | 0 | N/A | N/A | N/A | Not estimable |

Running Nano optimization on a rejected strategy would add selection bias and manufacture attractive pass anecdotes. In particular, no overall pass rate is borrowed from the old Fx TRADER experiment.

The predeclared next-stage design, if a future candidate qualifies, is weekly fresh-account starts with60 full calendar days follow-up; $15/$25/$40 fixed stop/execution-risk levels; $500 target; $200 daily floor from the greater reset balance/equity; $300 balance-trailing floor capped at initial$5,000; max two positions and80% margin; strict possible/definite sub-two-minute breaches plus a relaxed diagnostic; highest day strictly <50% of realized total. Admission would reserve a$200 daily profit budget including outstanding TP potential, rather than silently clipping profitable bars or deleting losing days. Reset sensitivity must compare NY17:00 versus literal fixed-EST. The new index/session adapter, full profit-budget implementation and those challenge-rule sensitivities remain **unexecuted** because there is no finalist; the existing Nano engine was regression-tested, not represented as a new CFD certification.

Pass-time reporting must distinguish conditional median/mean among passes from incomplete/breached accounts. An unconditional expected pass time cannot be inferred by dropping failed/censored paths. Weekly starts overlap and would not be independent trials. No order, EA attachment, execution adapter, AutoTrading or service setting was changed.

## 6. Best alternative for further research — not a trading recommendation

**Focus a fresh, preregistered study on London-session EURUSD and possibly US30; do not launch either on this challenge.** They show the strongest validation-only hints in the best London family, but neither is training-profitable. Picking just the winning symbols now would be post-selection overfitting and is deliberately not promoted or backtested as another portfolio.

| London ORB buffer0 / stop1.5 ranges | Train N | Train PF | Train netR | Validation N | Validation PF | Validation netR |
|---|---|---|---|---|---|---|
| EURUSD | 189 | 0.957 | -3.92 | 70 | 1.295 | 9.52 |
| GBPUSD | 187 | 1.088 | 7.55 | 67 | 0.960 | -1.01 |
| XAUUSD | 85 | 1.026 | 2.07 | 25 | 1.153 | 1.92 |
| US30 | 189 | 0.966 | -3.73 | 67 | 1.275 | 10.23 |
| NAS100 | 184 | 1.047 | 6.48 | 61 | 0.718 | -9.61 |

The basket itself lost$220.78 in its partial2025 training slice and$142.46 in partial2026 training, then gained$235.01 in validation. Its validation closed-trade drawdown was$322.95; that is not a Nano breach calculation, but is material relative to a$300 allowance. The one-coordinate London neighbour with buffer0.1/stop1.5 has validation PF1.154: some neighbour stability exists, yet at a level below the required edge and absent in training.

The best basket's descriptive weekly-block bootstrap (15 blocks,5,000 resamples) gives a95% interval of **−0.126 to+0.329R/trade**, with PF interval0.796–1.759. These intervals include no edge, are selected-sample descriptive intervals, and do not correct for searching43 configurations.

Useful next work, without trading: obtain several years of broker-grade M1/ticks and historical swaps/dividends/commissions; confirm actual server offset and written Nano rule interpretation; then preregister a new small London-session test against genuinely new dates or independent feeds, followed by forward shadow trading. If a future family passes, only then run the complete Nano-rule replay and consider deployment permission. More history is especially necessary for sparse D1 systems. No evidence here supports replacing a failed system with a fine-tuned LLM or simply raising risk.

## 7. Full train / validation table (all43)

All holdout cells are “not evaluated”; none was inspected to choose the alternative above. Parameter meanings are defined in section1 and the frozen protocol.

| Configuration | IS N | IS PF | IS netR | VAL N | VAL PF | VAL netR | Neighbour stable? | Holdout |
|---|---|---|---|---|---|---|---|---|
| h4_mom_30_2.0 | 158 | 0.479 | -57.50 | 52 | 0.457 | -18.49 | No | Not evaluated |
| h4_mom_30_3.0 | 125 | 0.301 | -50.55 | 44 | 0.268 | -16.86 | No | Not evaluated |
| h4_mom_60_2.0 | 165 | 0.367 | -73.95 | 55 | 0.509 | -16.07 | No | Not evaluated |
| h4_mom_60_3.0 | 128 | 0.239 | -56.28 | 41 | 0.421 | -11.52 | No | Not evaluated |
| d1_mom_20_2.0 | 41 | 0.152 | -20.26 | 19 | 0.472 | -4.12 | No | Not evaluated |
| d1_mom_20_3.0 | 23 | 0.326 | -7.44 | 18 | 0.570 | -1.93 | No | Not evaluated |
| d1_mom_60_2.0 | 42 | 0.164 | -20.47 | 20 | 0.195 | -6.51 | No | Not evaluated |
| d1_mom_60_3.0 | 23 | 0.098 | -11.99 | 19 | 0.147 | -6.11 | No | Not evaluated |
| london_orb_0.0_1.0 | 471 | 0.913 | -20.53 | 165 | 0.971 | -2.68 | Yes | Not evaluated |
| london_orb_0.0_1.5 | 427 | 0.916 | -16.06 | 149 | 1.165 | 12.69 | Yes | Not evaluated |
| london_orb_0.1_1.0 | 469 | 0.882 | -31.78 | 170 | 0.970 | -4.74 | Yes | Not evaluated |
| london_orb_0.1_1.5 | 428 | 0.902 | -19.83 | 151 | 1.154 | 9.84 | Yes | Not evaluated |
| ny_orb_0.0_1.0 | 532 | 0.886 | -29.01 | 188 | 0.749 | -28.95 | No | Not evaluated |
| ny_orb_0.0_1.5 | 474 | 0.966 | -2.91 | 159 | 1.030 | 1.10 | No | Not evaluated |
| ny_orb_0.1_1.0 | 561 | 0.794 | -64.31 | 193 | 0.790 | -24.02 | No | Not evaluated |
| ny_orb_0.1_1.5 | 490 | 0.921 | -16.63 | 166 | 1.028 | 1.82 | No | Not evaluated |
| asia_break_0.0_1.5 | 438 | 0.897 | -22.68 | 153 | 0.861 | -10.17 | No | Not evaluated |
| asia_break_0.0_2.0 | 433 | 0.956 | -9.53 | 153 | 0.896 | -7.42 | No | Not evaluated |
| asia_break_0.1_1.5 | 426 | 0.909 | -19.64 | 150 | 0.845 | -11.78 | No | Not evaluated |
| asia_break_0.1_2.0 | 422 | 0.975 | -5.05 | 148 | 0.861 | -10.56 | No | Not evaluated |
| asia_fade_0.1_1.0 | 488 | 1.096 | 24.93 | 174 | 0.781 | -22.83 | No | Not evaluated |
| asia_fade_0.1_1.5 | 376 | 1.059 | 10.68 | 130 | 0.745 | -17.94 | No | Not evaluated |
| asia_fade_0.2_1.0 | 469 | 1.093 | 24.26 | 168 | 0.944 | -5.31 | No | Not evaluated |
| asia_fade_0.2_1.5 | 370 | 1.072 | 12.68 | 129 | 0.788 | -14.33 | No | Not evaluated |
| daily_mr_0.5_1.0 | 71 | 0.826 | -6.79 | 44 | 0.509 | -15.10 | No | Not evaluated |
| daily_mr_0.5_1.5 | 67 | 0.978 | -0.30 | 43 | 0.574 | -10.28 | No | Not evaluated |
| daily_mr_1.0_1.0 | 110 | 0.828 | -10.60 | 72 | 0.481 | -25.85 | No | Not evaluated |
| daily_mr_1.0_1.5 | 102 | 0.982 | -0.61 | 70 | 0.592 | -15.59 | No | Not evaluated |
| legacy_pullback_1.0_1.5 | 1104 | 0.717 | -211.64 | 369 | 0.718 | -70.04 | No | Not evaluated |
| legacy_pullback_1.0_2.0 | 866 | 0.662 | -227.12 | 287 | 0.727 | -59.13 | No | Not evaluated |
| legacy_pullback_1.5_1.5 | 643 | 0.688 | -141.60 | 204 | 0.727 | -38.19 | No | Not evaluated |
| legacy_pullback_1.5_2.0 | 517 | 0.656 | -141.58 | 174 | 0.734 | -34.68 | No | Not evaluated |
| logistic_0.1_1.5 | 1180 | 0.850 | -110.69 | 420 | 0.830 | -51.21 | No | Not evaluated |
| logistic_1.0_1.5 | 1189 | 0.850 | -110.15 | 420 | 0.830 | -51.21 | No | Not evaluated |
| asia_break_0.1_2.0_adaptive | 187 | 1.013 | 1.10 | 140 | 0.765 | -17.42 | No | Not evaluated |
| asia_fade_0.1_1.0_adaptive | 404 | 1.120 | 25.58 | 55 | 0.530 | -17.76 | No | Not evaluated |
| d1_mom_20_3.0_adaptive | 23 | 0.326 | -7.44 | 18 | 0.570 | -1.93 | No | Not evaluated |
| daily_mr_0.5_1.5_adaptive | 57 | 0.923 | -1.64 | 38 | 0.538 | -9.78 | No | Not evaluated |
| h4_mom_30_3.0_adaptive | 50 | 0.233 | -22.99 | 25 | 0.540 | -6.33 | No | Not evaluated |
| legacy_pullback_1.5_2.0_adaptive | 44 | 0.613 | -13.44 | 0 | — | 0.00 | No | Not evaluated |
| logistic_1.0_1.5_adaptive | 577 | 0.832 | -57.89 | 216 | 0.980 | -2.61 | No | Not evaluated |
| london_orb_0.0_1.5_adaptive | 296 | 0.892 | -19.93 | 137 | 0.982 | -1.80 | Yes | Not evaluated |
| ny_orb_0.0_1.5_adaptive | 259 | 1.247 | 30.14 | 76 | 0.939 | -4.53 | No | Not evaluated |

## 8. Artifacts, reproduction and verification

* `/workspace/bg-strategy-search/preregister.md`: frozen families, count amendments, costs and gates.
* `research.py`: offline signals, conservative bid/ask paths, sizing, portfolio screen and causal monthly layer; imports the existing broker exit/stop/accounting primitives. No trading API imports in research code.
* `grid.json`, `stage-results.json`, `finalists-frozen.json`: exact parameters, symbol/year detail, neighbours and immutable-to-this-completed-run empty finalist list.
* `*_train.csv`, `*_validation.csv`: closed-trade ledgers. Times are documented broker-wall-clock encodings.
* `diagnostics.py`, `diagnostics.json`: nine cost replays and selected-sample bootstrap; no final-period P/L.
* `data/new-symbols.jsonl`, `catalog.jsonl`, `new-margin.jsonl`, `search-manifest.json`, `quality-audit.json`: read-only data/spec/margin evidence. Original `/workspace/bg-backtest` tapes remain in use.
* `ledger-audit.json`: all21,347 closed-trade rows across86 split ledgers reconcile to reported costs, the$20 initial risk ceiling and split boundaries.
* `tests/test_research.py`: ten tests for clock conversion, completed-trade and supervised-label causality, financing, risk-budget helper, epoch units and market-closure exits; existing harness regression suite has38 passing tests. These tests support research integrity; they do not prove profitability or full CFD/Nano execution readiness.
* Debug replay was stopped locally after tests exposed seconds-vs-nanoseconds timestamp conversion and timeout-in-closure execution errors; fixes were regression-tested, and the full fixed grid was rerun. A contemporaneous conversion-price look-ahead was separately caught and fixed before the completed run. `discarded-debug-run.log` is not an alternative parameter search.

Reproduce offline from the frozen files:
```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 /workspace/bg-strategy-search/research.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 /workspace/bg-strategy-search/diagnostics.py
python3 -m unittest discover -s /workspace/bg-strategy-search/tests -v
python3 -m unittest discover -s /workspace/bg-backtest/tests -v
```
Reproduction rewrites local research artifacts; it sends no orders. The local scikit-learn dependency is isolated under `vendor/`. Read-only exporter scripts are separate from the offline runner and are not needed to reproduce against this frozen tape. No files under `/opt/binance-bot`, firewall rules or running services were touched.

**Bottom line: abstain. No robust strategy was found under the declared gates. Holdout and challenge pass-rate testing were correctly withheld, not optimized into a recommendation.**
