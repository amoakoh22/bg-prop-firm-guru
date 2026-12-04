# Blue Guardian / Fx TRADER broker-history backtest

Research completed 2026-11-08 19:40 Africa/Accra.

## Verdict

**Do not risk the challenge on this evidence yet.** These are completed broker-data **technical-only counterfactuals**, not a validated reproduction of all three Fx TRADER decision legs or a guaranteed firm-compliant pass probability. Historical ForexFactory news and point-in-time sentiment were not available/reconstructed. Commission side convention, historical swaps and server timezone require verification. The engine preserves four technical playbooks and current learning formula; this is not a new strategy.

Headline baseline: **3982 closed trades, 35.18% wins, PF 0.79, -576.42R / $-588.17 net**, with $609.21 five-minute equity/adverse-bound drawdown. Held-out fixed baseline: **PF 0.73, -169.83R**. Held-out adaptive learning: **PF 0.75, -155.63R**.

## What was actually retrieved

Read-only MT5 API access reused account <BG_MT5_LOGIN> @ BlueGuardian-Server on the droplet. No order/order modification, symbol-selection, AutoTrading, account, firewall, service or Binance changes. Scripts/data and computations are on the box. The first export stopped when an unselected cross lacked a current tick; the supplemental export safely omitted that unnecessary tick-based margin call and completed all nine symbols. No trading access was enabled.

H1/H4: approximately two years of broker bars. M5: capped at100,000 bars per instrument, giving a common executable-price window **2025-07-07 18:15 Africa/Accra to 2026-11-07 00:00 Africa/Accra**. M1:100,000 bars per symbol, mostly late July/early August2026 onward. The terminal returned invalid-parameter errors for oversized90-day M1 requests; smaller14-day requests succeeded without changing terminal configuration. No missing early M1 history was fabricated.

Chronological split: first75% training; held-out final25% begins **2026-07-08 04:30 Africa/Accra**. No training position is carried into the test and only closes strictly before split seed its weights.

|Symbol|H1 bars|H4 bars|M5 start|M1 start|
|---|---:|---:|---|---|
|EURUSD|12390|3099|2025-07-07 18:15 Africa/Accra|2026-08-03 12:14 Africa/Accra|
|GBPUSD|12390|3099|2025-07-07 10:20 Africa/Accra|2026-07-31 21:00 Africa/Accra|
|USDJPY|12390|3099|2025-07-07 12:20 Africa/Accra|2026-07-31 20:34 Africa/Accra|
|AUDUSD|12390|3099|2025-07-07 12:15 Africa/Accra|2026-07-31 19:49 Africa/Accra|
|NZDUSD|12389|3098|2025-07-07 08:10 Africa/Accra|2026-07-31 18:21 Africa/Accra|
|USDCAD|12390|3099|2025-07-07 11:30 Africa/Accra|2026-07-31 18:36 Africa/Accra|
|EURJPY|12390|3099|2025-07-07 17:50 Africa/Accra|2026-08-03 05:48 Africa/Accra|
|GBPJPY|12389|3098|2025-07-07 17:05 Africa/Accra|2026-08-03 09:48 Africa/Accra|
|XAUUSD|11784|3082|2025-06-12 07:10 Africa/Accra|2026-07-29 10:37 Africa/Accra|

CSV dates use MT5 integer timestamps interpreted as UTC/Africa/Accra, per API convention. An independent broker-server-clock/DST validation was not obtained; Friday last bars stamped23:xx warrant checking the possibility of server-local historical timestamps. The requested daily model uses22:00 in this assumed timeline; this is an uncertainty, not hidden evidence of the actual reset clock.

## Replay protocol and important fidelity limits

- Current scan_multi.py playbook geometry and decide.py technical scoring: H1 RSI14/ATR14/EMA20, native completed H4 EMA50/EMA200; prior20-hour extremes,126-hour momentum, all original pip floors and1.2R minimum TP. Stops/targets round in the same order. Native H4 history provides warm-up; no current candle is used. Original live Yahoo polling could use unfinished H1/H4, so this requested closed-only variant is explicitly a change.
- Entry at next scheduled hourly :10 using observed M5 bid open/recorded spread; SL/TP remain absolute signal-price levels, not shifted to fit the later fill. Invalid fill geometry and snapshot broker minimum stop distances (bid-side for buys, ask-side for sells) are skipped without backfilling a third TAKE. Historical changes to these minimum distances are unavailable. One position per symbol, two positions maximum. Ranking preserves source symbol/playbook order for ties. A lower-ranked third signal does not backfill an invalid first/second TAKE.
- Original fixed0.01 lot / $2 estimated-risk and spread gates retained for baseline; signals whose actual stop-plus-assumed-cost risk exceeds$2 are skipped. Nano variants preserve technical levels but replace fixed0.01/$2 admission with fixed-dollar sizing, floored to broker lot step/min/max. This necessarily admits a different signal mix and is reported as an adaptation, not simple linear scaling of baseline results.
- Fx TRADER news avoidance and sentiment veto/ranking were not reconstructed. Scores here are TECHNICAL ONLY plus optional causal learned weights. These tables must not be presented as actual historical Fx TRADER trading results.
- Recorded historical spread column is nonzero on all exported bars. Reconstructed ask=bid+bar spread; this is broker-recorded bar spread, NOT true historical tick-by-tick ask. Quotes during missing per-symbol bars carry forward for marking; new entries require an actual symbol bar.
- FX/gold assumed commission $5 per lot round-trip (published fee); $10 round-trip plus1 pip slippage EACH WAY is separately stressed. The new account has ONLY the$5,000 creation credit and no executed deals: there is no actual commission transaction to verify the side convention. Swaps/financing and historical dynamic commission/leverage changes are NOT included. All reported net figures are conditional on this cost model, not exact all-in broker returns.
- Contract sizes, volume minimum/step/max come from broker symbol_info. FX quote P/L converted using contemporaneous USDJPY/USDCAD; cross conversion uses latest completed H1 USDJPY. IMPORTANT: actual account_info and order_calc_margin show FX leverage1:20, not the website1:50. The final simulations use the actual1:20 calibration, including gold and bid/ask conversion for JPY crosses. For example1lot USDJPY requires$5,000 margin;1lot EURUSD at1.11419 requires$5,570.95. Margin is reconstructed historically from those verified formulas, not assumed unchanged historical broker internals; caps use projected/marked equity conservatively.
- Fixed native stop/target model, no trailing, breakeven, TP extension, time-out, martingale, averaging or artificial inactivity trades. No forced72-hour research exit. Open/censored trades remain open; their end-period equity is reported separately rather than counted as a profitable close.
- M5 SL/TP conflicts use M1 where complete. Remaining ambiguous bars use SL-first. Gap stops fill at observed opening bid/ask, not guaranteed stop price. Without ticks, intrabar path/order and individual-case exact risk remain uncertain.
- Five-minute equity drawdown uses bar adverse bounds with previous observed equity peak. For overlapping positions, adverse extremes can be non-simultaneous, so this is a conservative bound, not audited tick maximum. Per-play/per-symbol DD columns are chronological CLOSED-trade cumulative P/L/R, not each group's standalone marked portfolio equity drawdown.
- Initial R = actual executable entry-to-fixed-stop risk plus assumed round-trip commission and configured slippage. Net R includes those modeled costs. Source journal learning remains on raw net dollar P/L, exactly its legacy rule, not silently normalized.

## Baseline: all playbooks, two-slot portfolio

|Group|Trades|Win %|PF|Net R|Closed DD R|Net USD|Closed DD USD|
|---|---:|---:|---:|---:|---:|---:|---:|
|trend_pullback|1839|37.25|0.82|-205.78|234.94|-238.88|258.40|
|breakout|1775|33.35|0.75|-318.11|332.58|-294.97|306.28|
|mean_revert|36|36.11|1.70|12.42|7.06|19.40|9.94|
|impulse|332|33.43|0.69|-64.94|74.37|-73.71|75.69|

XAUUSD has complete broker history but no baseline fills under the original0.01-lot/$2-risk admission cap; this is not missing gold data. Nano fixed-dollar sizing is a distinct broader admission experiment.

### By instrument (same portfolio; not nine independent portfolios)

|Group|Trades|Win %|PF|Net R|Closed DD R|Net USD|Closed DD USD|
|---|---:|---:|---:|---:|---:|---:|---:|
|EURUSD|770|35.06|0.81|-101.64|117.87|-97.96|111.59|
|GBPUSD|552|33.33|0.81|-77.64|87.59|-85.35|95.75|
|USDJPY|632|35.92|0.80|-92.46|105.80|-83.26|94.53|
|AUDUSD|549|37.16|0.80|-65.54|81.36|-71.74|79.23|
|NZDUSD|400|37.50|0.83|-48.34|57.47|-41.58|49.05|
|USDCAD|429|33.33|0.60|-126.35|128.31|-93.81|96.19|
|EURJPY|416|34.13|0.75|-46.05|53.79|-81.67|91.90|
|GBPJPY|234|34.62|0.84|-18.39|26.77|-32.80|39.25|
|XAUUSD|0|N/A|N/A|0.00|0.00|0.00|0.00|

Aggregate closed DD 604.09R / $607.72; marked/adverse-bound DD $609.21. End open positions: 2; balance $4,411.78, equity $4,414.51. Definite<2-minute closes: 8; additional early-M5 closes potentially<2 minutes: 101.

## Anchored walk-forward learning and held-out test

Training updates learning after observed closes. At the split, learned weights are seeded ONLY with actual in-sample closes. Frozen-training-weights and continuously updating holdout variants are separate. The live formula is retained: n>=3/winrate>=60% ⇒+1; n>=3/winrate<=35% ⇒−1.5; otherwise n>=5/negative average ⇒−1; score adds play weight +0.5×symbol weight. This is a causal anchored walk-forward, not retrospective use of final weights.

|Group|Trades|Win %|PF|Net R|Closed DD R|Net USD|Closed DD USD|
|---|---:|---:|---:|---:|---:|---:|---:|
|training_adaptive|2888|36.29|0.81|-363.89|364.96|-388.04|392.37|
|holdout_zero_weights|975|34.97|0.73|-169.83|197.50|-172.22|189.51|
|holdout_frozen_IS_weights|970|35.15|0.74|-167.95|181.38|-168.23|182.29|
|holdout_adaptive_weights|958|35.39|0.75|-155.63|179.08|-157.64|175.28|
|holdout_high_cost_slippage|959|33.99|0.49|-327.32|331.81|-387.62|388.01|

## Nano rolling-start experiments

Fresh$5K account for each historical start. Floor=max(balance,equity at22:00)−$200; closed-balance high watermark−$300, locked at$5K after+$300; costs included. Passing requires flat account, balance>=$5,500, best net day strictly<50% of total net profit. No evaluation minimum days imposed. Margin cap80% of marked equity, projected before admission and conservatively monitored; no betting to satisfy consistency.

Rolling starts overlap strongly and are NOT independent probability trials. Main cohort: every observed trading date with90 calendar days of follow-up. Separate holdout cohort: every held-out trading date with30 days follow-up. Incomplete means neither pass nor breach within horizon; it is NOT counted as a failure. Different horizons cannot be compared as identical pass probabilities.

**Duration columns:** “strict” treats any definite<120-second protective exit or unresolved early-M5 exit that COULD be<120s as breach. “off” waives only duration as a diagnostic optimistic ceiling, NOT a valid firm-compliant pass result. Protective stops are never withheld to manufacture a2-minute hold. There is no confirmed firm exception for rapid SL/TP exits. M1 narrows but does not eliminate tick-level uncertainty.

|Cohort/horizon|Risk ceiling|Duration|Starts|Pass %|Breach %|Incomplete %|Median days to pass|
|---|---:|---|---:|---:|---:|---:|---:|
|all|$10|off|285|0.00|100.00|0.00|N/A|
|all|$10|strict|285|0.00|100.00|0.00|N/A|
|all|$15|off|285|0.00|100.00|0.00|N/A|
|all|$15|strict|285|0.00|100.00|0.00|N/A|
|all|$25|off|285|2.11|97.89|0.00|6.87|
|all|$25|strict|285|0.70|99.30|0.00|4.59|
|holdout30|$10|off|65|0.00|100.00|0.00|N/A|
|holdout30|$10|strict|65|0.00|100.00|0.00|N/A|
|holdout30|$15|off|65|0.00|100.00|0.00|N/A|
|holdout30|$15|strict|65|0.00|100.00|0.00|N/A|
|holdout30|$25|off|65|0.00|100.00|0.00|N/A|
|holdout30|$25|strict|65|0.00|100.00|0.00|N/A|

### Fresh-journal causal-learning Nano sensitivity

Same scenarios, but weights start neutral on each new account and update only after that account's observed closes (no future seeding). These are still technical-only, not historical news/sentiment reproductions.

|Cohort/horizon|Risk ceiling|Duration|Starts|Pass %|Breach %|Incomplete %|Median days to pass|
|---|---:|---|---:|---:|---:|---:|---:|
|all|$10|off|285|0.35|99.65|0.00|23.39|
|all|$10|strict|285|0.00|100.00|0.00|N/A|
|all|$15|off|285|0.00|100.00|0.00|N/A|
|all|$15|strict|285|0.00|100.00|0.00|N/A|
|all|$25|off|285|2.46|97.54|0.00|8.39|
|all|$25|strict|285|0.70|99.30|0.00|3.52|
|holdout30|$10|off|65|0.00|90.77|9.23|N/A|
|holdout30|$10|strict|65|0.00|100.00|0.00|N/A|
|holdout30|$15|off|65|0.00|100.00|0.00|N/A|
|holdout30|$15|strict|65|0.00|100.00|0.00|N/A|
|holdout30|$25|off|65|0.00|100.00|0.00|N/A|
|holdout30|$25|strict|65|0.00|100.00|0.00|N/A|

Breach reasons by cohort:

- all, $10, off: {'trailing': 284, 'margin': 1}
- all, $10, strict: {'minimum_hold': 282, 'trailing': 3}
- all, $15, off: {'trailing': 277, 'margin': 4, 'daily': 4}
- all, $15, strict: {'minimum_hold': 261, 'trailing': 23, 'daily': 1}
- all, $25, off: {'trailing': 172, 'daily': 86, 'margin': 21}
- all, $25, strict: {'minimum_hold': 153, 'trailing': 77, 'daily': 36, 'margin': 17}
- holdout30, $10, off: {'trailing': 65}
- holdout30, $10, strict: {'minimum_hold': 64, 'trailing': 1}
- holdout30, $15, off: {'trailing': 64, 'margin': 1}
- holdout30, $15, strict: {'trailing': 36, 'minimum_hold': 29}
- holdout30, $25, off: {'trailing': 45, 'daily': 16, 'margin': 4}
- holdout30, $25, strict: {'trailing': 34, 'minimum_hold': 18, 'daily': 9, 'margin': 4}

The first Nano table uses zero learned score adjustment; the separate fresh-journal learning table enables causal updates. Held-out in-sample-seeded learning evidence is reported above. No honest inference of the full news/sentiment/learning system's pass probability is possible from these data. The$10/$15/$25 values are maximum intended stop risks, not promises of exact realized losses or guaranteed risk control through gaps. No additional internal risk soft-stop was imposed, so these are not simulations of the earlier proposed conservative$5/$25day port configuration.

## Improvements: predeclared/train-selected, not holdout-tuned

Training-only positive-expectancy playbooks with >=30 training closes: []. Training-only positive-expectancy symbols with >=30 closes: []. The07:00–17:00 session is a predeclared diagnostic (on unvalidated API clock), not an optimized winning session. Candidates are filtered before ranking for these alternative portfolios.

|Group|Trades|Win %|PF|Net R|Closed DD R|Net USD|Closed DD USD|
|---|---:|---:|---:|---:|---:|---:|---:|
|train_positive_playbooks|0|N/A|N/A|0.00|0.00|0.00|0.00|
|train_positive_symbols|0|N/A|N/A|0.00|0.00|0.00|0.00|
|prespecified_session_07_17|625|38.72|0.87|-44.99|65.73|-47.47|55.48|

Empty training-selected sets mean **do not trade**. Their positive difference versus a losing baseline merely avoids losses; it is not a profitable trading strategy. The predeclared session filter reduces this holdout loss but remains negative, so it is not a demonstrated profitable edge.

Improvement uncertainty: daily block bootstrap of held-out mean daily R difference versus fixed baseline (1,000 draws, fixed seed; does not account for every serial dependence or multiple comparison). Positive point estimates alone are not robust evidence:

- train_positive_playbooks: +1.381 R/calendar day,95% interval [+0.597, +2.243].
- train_positive_symbols: +1.381 R/calendar day,95% interval [+0.586, +2.184].
- prespecified_session_07_17: +1.015 R/calendar day,95% interval [+0.363, +1.647].

**No change is approved as clearly robust from this one holdout.** Require independent next-period shadow data, verified all-in costs, historical/news/sentiment reconstruction or a clearly specified technical-only strategy, stable performance across regimes, and correction/confirmation of clock/duration assumptions. Do not choose individual winners after inspecting this heldout table. A negative heldout result cannot be repaired by increasing dollar risk.

## Reproducibility and safety evidence

- Directory: `/workspace/bg-backtest/`.
- `export_readonly.py`, `export_supplement.py`, `margin_readonly.py`: exact read-only extraction requests; raw output/error JSONL retained under data/.
- `data/*_H1.csv.gz`, `*_H4.csv.gz`, `*_M5.csv.gz`, `*_M1.csv.gz`; `data/manifest.json`: symbol specs, coverage, request errors and SHA256 hashes. `data/paths.pkl`: local research cache, generated here; never load untrusted pickle.
- `engine.py`, `calibration.py`, `run.py`, `nano_learning.py`: deterministic signal/portfolio/accounting engine. `signals.json`, per-variant trade CSVs, `rolling_starts.csv`, `rolling_learning.csv`, `summary.json`, `run.log`: auditable intermediate results.
- Reproduce: `cd /workspace/bg-backtest && python3 -m unittest discover -s tests -v && python3 -u run.py && python3 -u nano_learning.py && python3 report.py`.
- Source parity fixtures compare current `/workspace/scan_multi.py` outputs across all9 symbols at completed-H4 boundaries; separate tests cover bid/ask, SL-first, gaps, commission once, causal peaks, floor/consistency, learning and early protective exits. No claim of exhaustive trading-engine certification.

### Current rule sources
- Nano, drawdown, consistency, duration/news: https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules
- Margin/gambling/device/retrospective review: https://help.blueguardian.com/en/articles/9661512-prohibited-trading-practices-account-policies
- Commission/leverage/reset: https://help.blueguardian.com/en/articles/9661525-platform-rules
- Third-party strategy/operator and strategy-switch restrictions remain unresolved: https://blueguardian.com/terms-and-conditions

This is research, not authorization to trade. No account orders were placed.

Fixed executed-cohort zero-commission diagnostic, baseline: $-389.07, PF 0.85 (recorded spread still paid; swaps still omitted). This is a cost-sensitivity calculation on the same selected trades, not a new zero-fee admission replay.

Fixed executed-cohort zero-commission diagnostic, held-out: $-123.47, PF 0.80 (recorded spread still paid; swaps still omitted). This is a cost-sensitivity calculation on the same selected trades, not a new zero-fee admission replay.
