# Blue Guardian GBM: expanded walk-forward validation

Completed 2026-11-08 21:07 Africa/Accra (UTC+0). **Box-only: no droplet access, service changes or trading.**
Code/data/results: `/workspace/bg-gbm/`. Protocol fixed before expanded returns were scored: `protocol.md`. Primary outputs: `results.json`, `predictions.pkl`, `models.json`, `primary_trades.pkl`, `leakage_audit.json`, `cot_audit.json`.

## Verdict

**REJECT. The earlier PF1.29 research lead did not survive denser sampling and annual walk-forward retraining. No deployable spec is justified.**

|Gate|Required|Expanded primary result|Outcome|
|---|---:|---:|---|
|Walk-forwardPF|≥1.15|**0.903**|Fail|
|1.5x cost-stressPF|≥1.05|**0.862**|Fail|
|95%PF confidence lower bound|>1.0|**0.805** (interval0.805–1.017)|Fail|
|Positive in most years|≥4 of6|**3 of6**, including2026 almost flat before stress|Fail|

- **2,508 trades**,2021–2026 OOS, **−62.42R** after costs. Gross-before-cost PF0.991: even removing costs does not establish an edge.
- Every prespecified hyperparameter/threshold variant fails. The largest sample, threshold0.50, has16,205trades and PF0.974 (stress0.930).
- Actual-lot $20 portfolio:1,199trades, PF0.977, stress0.928, **−$112.12** over the full six-year period. $40:1,449trades, PF0.985, stress0.938, **−$171.19**. Whole-period P/L is not the return of a single challenge that survived throughout.
- Nano180-day replays: **0%pass at both risk levels**. $20:0%bust,100%unresolved. $40:31.25%bust,68.75%unresolved; cost stress raises busts to39.06%. No median time-to-pass exists because none pass.
- This rejects this defined model/data/execution setup, not every possible fundamental/technical/sentiment strategy. More history and previously unseen dates would still be required for a positive deployment claim.

## 1. Sample expansion and chronology

Universe: EURUSD,GBPUSD,USDJPY,XAUUSD,NAS100 (`usatechidxusd`),US30 (`usa30idxusd`). Every weekday2018–2026-11-06, **both07:30London and18:15NewYork for every symbol**, rather than the earlier two Wednesdays/month and symbol-specific session.

-25,662feature rows after SMA200warm-up.
-22,676valid quote-aligned long/short outcome pairs. Remaining decisions are skipped because an actual entry/exit quote is unavailable within15minutes (holidays, closures, Friday overnight exits). **No rolling a Saturday exit into Sunday.**
-16,205OOS candidate decisions2021–2026; the fixed0.55probability filter selects2,508trades.
-Expanding yearly retraining: fit on all available2018through prior-year-end; scalers/imputers and classifier fit on training rows only. A label must finish **strictly before** the new fold starts. No fitting on that year's outcomes.

|Test year|Train examples|Candidate OOS decisions|Latest training-label exit (Africa/Accra,UTC+0)|
|---|---:|---:|---|
|2021|6471|2775|2020-12-31 20:00:00+00:00|
|2022|9246|2775|2021-12-31 20:00:00+00:00|
|2023|12021|2765|2022-12-30 20:00:00+00:00|
|2024|14786|2771|2023-12-29 20:00:00+00:00|
|2025|17557|2755|2024-12-31 20:00:00+00:00|
|2026|20312|2364|2025-12-31 20:00:00+00:00|

The2025/26tape has already been examined in previous searches; **it is not an independent untouched market holdout**. The fold fits are out-of-sample in time, but research-level multiple-testing/selection still exists. No winner was promoted from the sensitivity table.

## 2. Data additions, availability and remaining gaps

Existing inputs reused: completed Dukascopy M15/H1/D1technical features; official NYFedEFFR and target range; CFTC noncommercial COT/OI z-score; officialCBOEVIX; CPI/NFP actual-minus-consensus from the previously acquired FRED/Investing snapshot. No headlines were invented; no usable historical headline feature was available.

### Added successfully

**Official BIS daily central-bank policy rates** for euro area(XM),UK(GB),Japan(JP),US:
`https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+XM+GB+JP/all?format=csv&startPeriod=2017-01-01&endPeriod=2026-11-08`

BIS collaborates with national central banks and disseminates daily policy series around mid-week. Use **14-calendar-day observation lag**, not same-day assumption. Joined FX foreign rates and signed policy differential: EUR/GBP foreign−US; USDJPY US−Japan. US reference is NYFedEFFR with its48hlag. These are **policy-rate differentials, not2-year bond-yield differentials**. Instruments differ across central banks (e.g.BOJ policy convention vsUS effective funding); do not equate them mechanically.

### Still missing / not silently substituted

- **2-year yield differentials:** previous direct FRED CSV attempts failed. This round tried FRED DGS2,DGS10 and monthly US/DE/UK/JP long-yield proxies through DBnomics; all returned404 with “Could not find storage directory for providerFRED.” Failed payloads are retained in `data/`, status in `sources.json`; none are economic observations. `yield_proxy_diff` is missing, not a manufactured0yield. A10-year proxy would have been explicitly labelled, not called2-year.
- Official Bundesbank2-year and JapanMOFfree history endpoints were identified in public research, but not incorporated/validated in this frozen run. This is **not a claim that free2-year data do not exist**. A complete US/DE/UK/JP2-year panel remains an unfulfilled data task.
- **PMI surprises:** not used. A public ForexFactory archive was found late (`karenholzkopf/Forex_Factory_Calendar`,HF,83.4Krows,2007–2025-04,Asia/Tehran timestamps). Connector metadata was available but row/schema preview returned502; publication/first-vintage validity was not established. It lacks the later2025/26period in any event. Other keyless offerings expose only recent days, not a verified multi-year archive. No source was purchased and no missing PMI was synthesized.
- Historical COT release timestamps/revisions and consensus first vintages are still imperfect. Economic-archive coverage becomes stale during2026. No fully verified3Ddataset claim is made.

## 3. Fixed model and execution rules

Primary classifier: GradientBoostingClassifier,100trees,max_depth2,learning_rate0.05,random_state42, no hyperparameter optimization. Predict whether the fixed long trade pays more than its fixed short counterpart. p>0.55long,p<0.45short,otherwiseflat. Probabilities are **not calibrated certainty**.

Features: daily SMA200/SMA50gaps/ATR14; ATR/60-dayATR; simpleRSI14;20-day range-high/low distances; normalized prior daily return; completedH1EMA20−EMA50/ATR; US effective/target rates; CPI/NFP surprisez; COTz; VIX; new foreign policy rate/differential; fixed asset/session indicators. Missing values: train-only median plus missing flags. Completely unavailable optional yield columns cannot supply predictive information.

- AMentries07:30London,flat20:00London same day.
- PMentries18:15NY,flat09:30NY next day; closures/time-exit quote gap>15minutes=>skip.
- SL1dailyATR,TP1.5dailyATR; next actual M15open; stop-first for same-bar ambiguity; unfavorable opening gaps retained. No delay of a protective stop to manufacture120seconds. **Primary selected trades have zero entry-bar SL/TP hits**; this is bar-level evidence, not a tick-execution guarantee.
- Costs unchanged, round-trip all-in: EUR1.4pips,GBP1.9pips,JPY1.8pips,gold$0.65,NAS3.5points,US309points;1.5x stress. Calibrated from saved broker spread distributions with commission/slippage allowances, **not exact historical ask quotes**. No swap when flat through17NYreset; unverified historical CFD ex-dividend adjustments remain a limitation.

## 4. Per-year and per-symbol OOS results

Equal-initial-stop-risk signal results (costs included):

|Year|Trades|PF|StressPF|NetR|
|---|---:|---:|---:|---:|
|2021|927|0.919|0.866|-18.88R|
|2022|891|0.793|0.767|-51.48R|
|2023|267|1.059|1.005|+3.85R|
|2024|210|0.964|0.922|-1.93R|
|2025|127|1.219|1.174|+5.56R|
|2026|86|1.023|0.982|+0.46R|

2021/22produce most high-confidence signals. As the expanding training pool grows, fixed-size boosting probabilities cluster closer to0.5 and fewer clear0.55; that decline is visible and **was not “fixed” by tuning on the test years**.2025looks better, but2026's stress result loses. Three positive years out ofsix is not “most.”

|Symbol|Trades|PF|StressPF|NetR|
|---|---:|---:|---:|---:|
|eurusd|380|0.881|0.841|-12.14R|
|gbpusd|292|0.905|0.868|-8.00R|
|usdjpy|321|1.102|1.058|+8.23R|
|xauusd|453|0.773|0.721|-26.54R|
|usa30idxusd|366|0.907|0.857|-8.41R|
|usatechidxusd|696|0.910|0.881|-15.55R|

USDJPY is the lone profitable symbol overall, PF1.102, but still below1.15. Selecting it after seeing this table would be a **new data-mined hypothesis**, not validation of a deployable subset.

AM:1,347trades,PF0.893,stress0.857. PM:1,161trades,PF0.920,stress0.871. Neither session rescues the model.

## 5. Cluster confidence intervals and sensitivities

1,000bootstrap repetitions with **ISO-week clusters**, preserving same-day asset/session dependence and some short serial dependence.95%percentile intervals. Longer regime dependence and prior research-selection are not removed by this bootstrap; it is not a multiple-testing correction or proof of a true edge.

|Variant|Trades|PF|StressPF|95%PF interval|
|---|---:|---:|---:|---:|
|primary_th0.5|16205|0.974|0.930|0.925–1.019|
|primary|2508|0.903|0.862|0.805–1.017|
|primary_th0.6|309|0.948|0.910|0.707–1.303|
|primary_th0.65|55|0.512|0.494|0.258–0.892|
|depth1|1521|0.917|0.875|0.782–1.066|
|depth3|4611|0.934|0.892|0.854–1.033|
|trees50|1665|0.908|0.866|0.790–1.043|
|trees200|4542|0.948|0.907|0.865–1.052|
|lr025|1619|0.901|0.860|0.780–1.044|
|lr10|4535|0.934|0.893|0.846–1.029|

Sensitivity definitions: depth1/3;50/200trees;LR0.025/0.10; probabilitythreshold0.50/0.60/0.65, other settings fixed. All were fixed before this expanded return evaluation. **None qualifies; do not pick the least bad one.**

### Random-label controls

For seeds11/22/33, independently permute training labels **within each asset/session and each fold's training set**, preserving class prevalence but destroying conditional feature-label relationships. Refit the same model, never shuffle test labels.

|Control|Trades|GrossPF(before costs)|NetPF|StressPF|
|---|---:|---:|---:|---:|
|shuffle11|2735|1.022|0.929|0.886|
|shuffle22|2953|0.952|0.871|0.833|
|shuffle33|2275|1.084|0.996|0.955|

Gross controls span0.952–1.084 (mean≈1.019), aroundchance; after costs they fall0.871–0.996. **It would be incorrect to force after-cost random PF to equal1.000.** Fair independent long/short coin controls over16,205decisions give after-cost PF0.881,0.931,0.907. The primary grossPF0.991 and netPF0.903 do not convincingly outperform chance; its real-label score is inside the shuffled-control range. No suspicious persistent strong control edge appears.

## 6. Feature importance

Mean training impurity importance across six annual fits. These are biased/descriptive in-sample importances, **not causal effects or demonstrated out-of-sample value**; rates can proxy regimes rather than predict returns.

|Feature|Mean importance|
|---|---:|
|policy_diff|12.5%|
|d_return|10.5%|
|sma50gap|9.1%|
|sma200gap|9.0%|
|h1gap|8.1%|
|vix|7.8%|
|atr_regime|6.7%|
|range_high_dist|6.4%|
|range_low_dist|5.7%|
|rsi|5.6%|
|cpi_surprise_z|5.1%|
|cotz|4.0%|

Policy differential ranks first at12.5%, yet the complete model loses. Importance is not evidence of profitability. COT ranks below many technical/regime inputs.

## 7. Leakage and timestamp audit

`leakage_audit.json`, `cot_audit.json`, `audit.py`, `cot_audit.py`:
- **162technical prefix assertions passed:** delete every future bar, recompute all nine technical measures for6symbols×3different years, and compare to saved features.
- **128,472availability/value checks passed:** daily-bar completion, official Fed48hlag, supplemental source availability<=decision.
- **48,048surprise release checks passed:** non-approximate timestamps only; max(release,consensus match)+24h;45daystaleness; previous-event-only normalization.
- **17,497COT lagged value checks passed:** actual joined z-score agrees with reports available under reportdate+10days22UTC rule; report-disruption periods nulled.
- All six training-label-end cutoffs precede fold start; median imputation trained inside each fold; no future test normalization/fitting.

**Limit of the claim:** these prove implemented timestamp/prefix logic, not that retrospective public datasets perfectly preserve what was published historically. COTrelease+10days is a conservative heuristic, not an exact release archive; consensus snapshots can contain retrospective changes; BIS14daylag approximates dissemination. Therefore I cannot certify “no possible leakage anywhere.” These unresolved data-quality issues are a further reason not to deploy, not an excuse to overlook the negative result.

## 8. Blue Guardian lot sizing and Nano outcomes

Saved broker specs: min/step0.01,FXcontract100k,gold100oz/lot,NAS$10/point/lot,US30$1/point/lot. **RealFXleverage1:20**, conservative20xalso used forCFDs. Risk reserves SL+cost, rounds volume**down**, skips belowminimum. Maximumtwo concurrent positions,$130aggregate planned risk,$3,200margincap, fixed alphabetic admission for simultaneous signals.

|Risk ceiling|Eligible trades|DollarPF|StressPF|95%PF interval|Full-periodP/L|Nano pass/bust/unresolved|Stress pass/bust|
|---|---:|---:|---:|---:|---:|---:|---:|
|$20|1199|0.977|0.928|0.842–1.131|$-112.12|0.0%/0.0%/100.0%|0.0%/0.0%|
|$40|1449|0.985|0.938|0.852–1.128|$-171.19|0.0%/31.2%/68.8%|0.0%/39.1%|

$20rejects735trades for minimumlot and574for exposure; $40rejects101/958. No margin rejections. Actual realized risk varies below the ceiling and gaps may exceed planned loss.

Nano replay:64fully observed **180-calendar-day monthly-start windows**; mark adverse M15extremes, trail highest closedbalance−$300 cappedat$5,000; dailyfloor=max(balance,equity at17NY)−$200; target+$500 and bestdaystrictly<50%. Positions are flat at17NYunder the specified sessions. No invented trades on closures. Starts overlap, so64is **not64independent trials**.

**Median calendar days to pass: not available at either size or stress, because no replay passes.** $20zero busts over180days does not imply eventual safety or eventual profit. At$40busts31.25%(stress39.06%). Inactivity and funded-payout rules, tick ordering, exact historical broker costs and account permission remain uncertified. The real Nano has no180daydeadline; that is an explicit evaluation horizon.

## 9. Correlation with other strategies

Daily aggregated net-R returns on the union of active business dates, inactive strategy=zero:
- NASovernight drift: **+0.134**; on days both active,+0.260.
- LondonORB: **−0.046**; on days both active,−0.060.

NASreference: buy18:15NY when completed16NYclose>SMA200,1ATRstop,noTP,exit09:30NY.948OOStrades,PF0.980 under this denser/costed2021–2026reference.
LondonORB:08–09Londonrange,first completedM15close break09–12,entrynextopen,stop1.5rangewidths,target2R,flat20London,all6symbols.7,695trades,PF0.939;18entry-bar-stop/target ambiguities mean it is not independently certified120scompliant.

Low correlation **does not make a negative-edge strategy useful**. These are correlations of raw strategy signals, not proof that a jointly optimized live portfolio passes Nano. No portfolio optimization was conducted.

## 10. Deployment decision

**No deployable `/workspace/bg-gbm-spec.md` was produced because the gates fail.** No scheduled retraining, featurefeed or account setting was installed. The existing droplet was not contacted.

A later genuinely new experiment could examine a predetermined rolling training window or a newly verified2-year/PMIpanel, but neither is a validated fix. Do not salvage this by selecting USDJPY,2025or a threshold after inspecting these results. Obtain audited source vintages, preregister one new hypothesis, and use genuinely new forward data before any live integration claim.
