# NVIDIA LLM three-dimensional Nano research

Completed 2026-11-08 21:56 Africa/Accra (UTC+0). Research only; no droplet access, orders, deployment, or live configuration changes.

## Verdict: NOT a deploy candidate

Primary: LLM19trades, PF0.661 (stress0.641), −2.40R; always-long PF0.842, technical PF1.782, earlier gradient boosting PF2.543. Historical LLM81trades PF0.559; $40 execution lost$304.12. NAS filtering worsened results; nine-trade London proxy improvement is inconclusive. Placebo p0.721: no evidence of LLM advantage.

This is a sparse retrospective research check, not proof of sustainable profit. The main post-cutoff sample is far too small for deployment and cannot provide a fully observed 180-day Nano replay. Technical/session and broker-data limitations below prevent certification regardless of headline PF.

## Model and frozen design

- Model: **nvidia/nemotron-3-ultra-550b-a55b**, NVIDIA OpenAI-compatible cloud endpoint, temperature0, reasoning disabled, max400 output tokens, confidence gate0.60. No model/prompt/threshold selection by evaluation P&L. Invalid/truncated responses become flat. Responses cached by model+complete request hash; four globally paced workers, >=1.6 seconds between requests and exponential backoff. No paid service was provisioned. API billing is not independently audited.
- NVIDIA model card: https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/modelcard states pretraining September2025 and **post-training May2026**. We conservatively assume **2026-05-31**. Primary evaluation June3–November4,2026; historical2025–May2026 is explicitly contamination-prone context. Endpoint alias/version can change.
- Schedule inherited before this experiment: first and third Wednesday monthly; three symbols EURUSD, US30, NAS100. 135 standalone decisions across45dates, including33 on11 post-cutoff dates. Not a fresh untouched price holdout: earlier agents already examined this tape.
- Prompts remove symbol/date/absolute traded price; retain generic equity/FX role, normalized technicals, numeric rates and positioning. Macro regimes can still fingerprint history; no guarantee against memorization. Only supplied known observations are requested.
- Standalone entries: EURUSD07:30 London, indices18:15 New York; 1ATR14 stop/1.5R target, EURUSD exit20:00 London and indices09:30NY next day, all DST-aware. Stop-first on ambiguous bars, adverse opening gaps retained. This is not the production ORB entry.

- Successful response cache files including abandoned data pilots: **157**; final uninterrupted run HTTP attempts **153**. First no-yield pilot was stopped before scoring; another yield-complete sequential worker was restarted with caching to enable paced concurrency. Unfinished requests can make total HTTP attempts slightly higher than saved responses. No API key appears in reports/caches/logs.

## Actual data and timing

| Dimension | Real inputs and sources | Availability safeguards / missing data |
|---|---|---|
|Technical|Existing Dukascopy M15 OHLC, /workspace/bg2/data; SMA50/200 ATR-scaled gaps, daily RSI, ATR regime, range distances, H1 EMA gap|Completed daily/H1 bars only; inherited features.pkl and build.py|
|Fundamental policy|Official New York Fed EFFR/target upper, https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json|Effective date +48h; inherited source snapshot|
|Fundamental yield curve|Official Treasury annual2024–26 daily CSVs, https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?_format=csv&type=daily_treasury_yield_curve (change year)|2Yr and10Yr actual yields, observation date +48h. These are Treasury proxies, **not successfully downloaded FRED DGS2/DGS10**; feature names retained for compatibility. FRED and DBnomics404 failures preserved. No foreign-rate differential.|
|Fundamental releases|Inherited superpilot69/fred-us-macro-open-data CPI and NFP actual-minus-consensus archive|Matched exact-date events +24h;45-day stale limit; snapshot is not certified first-vintage. Primary June-Nov surprise fields missing because archive endsApril. PMI unavailable, never invented.|
|Sentiment positioning|Official CFTC annual legacy futures-only COT, https://www.cftc.gov/files/dea/history/deacot2026.zip|Net speculative positioning52-report z-score, report date +10days22UTC; known disruption periods null. Publication timestamps/revisions not fully certified.|
|Sentiment risk appetite|Official CBOE VIX history, https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv|Prior session +following day22UTC. Not asset-specific news sentiment.|
|News/PMI|No verified point-in-time archive obtained|Explicit null/empty; this is real three-dimensional numeric data, **not a complete news-and-PMI experiment**.|

Coverage out of135 standalone briefs: `{'effr': 135, 'DGS2': 135, 'DGS10': 135, 'cpi_surprise_z': 99, 'nfp_surprise_z': 93, 'cotz': 111, 'vix': 135}`. Decisions: `{'flat': 53, 'long': 45, 'short': 37}`. Raw Treasury files and SHA256 hashes in data/ and data_hashes.json; inherited manifests in /workspace/bg-llm/.

## Baselines and costs

Always-long and technical-only use identical standalone decisions/exits/costs. Technical rule: long if SMA50,200,H1 gaps allpositive, short if allnegative. Earlier gradient boosting predictions are reused unchanged:100 depth2trees, learning rate0.05, seed42, train2018–22, numeric3D features and asset indicators, train-only imputation; long p>.55, short p<.45. Its original training spans six assets and does **not** include the newly acquired Treasury yield features: a fixed earlier baseline, not a new tuned yield model.

Round-trip EURUSD1.4pips, US30 **9points**, NAS1003.5points, inclusive conservative spread/slippage/commission estimates from prior broker metadata. Stress total costs x1.5. CFD dividend adjustments and exact historical broker ask/financing tape are missing.

## Results: raw equal-stop-risk signals

Max drawdown here is closed-trade cumulative R drawdown, not open-equity account drawdown. Nano replay separately marks intrabar adverse equity. R normalization does not account for lot rounding.

### Primary post-cutoff

|Method|Trades|PF|Stress PF|Win rate|Closed maxDD R|Net R|120s-ambiguous|
|---|---:|---:|---:|---:|---:|---:|---:|
|LLM|19|0.661|0.641|0.474|3.603|-2.401|0|
|always_long|33|0.842|0.816|0.515|4.259|-1.661|0|
|technical|11|1.782|1.721|0.636|0.811|1.276|0|
|gradient_boosting|18|2.543|2.467|0.778|1.676|3.950|0|
|NAS_live_rule|11|0.534|0.526|0.364|1.759|-1.621|0|
|NAS_LLM_filter|4|0.018|0.017|0.250|1.507|-1.479|0|
|London_ORB_M15_proxy|20|1.107|1.036|0.450|3.301|1.269|0|
|ORB_LLM_filter|9|1.868|1.761|0.556|3.216|3.713|0|

Executable $40 ceiling, minimum lot0.01 rounded down;1:20 leverage; two slots, aggregate risk$130, margin cap$3200. **These are inherited research guards, not exact live-bot$100/50% guards.**

|Method|Trades|Dollar PF|Stress PF|Net $|Closed maxDD $|Nano starts|Pass/bust/unresolved|Stress pass/bust|
|---|---:|---:|---:|---:|---:|---:|---|---|
|LLM|14|0.772|0.747|-44.797|99.926|0|n/a/n/a/n/a|n/a/n/a|
|always_long|24|1.230|1.186|55.062|94.502|0|n/a/n/a/n/a|n/a/n/a|
|technical|7|8.471|8.079|93.870|12.564|0|n/a/n/a/n/a|n/a/n/a|
|gradient_boosting|13|3.572|3.441|136.810|37.835|0|n/a/n/a/n/a|n/a/n/a|
|NAS_live_rule|2|n/a|n/a|49.357|0.000|0|n/a/n/a/n/a|n/a/n/a|
|NAS_LLM_filter|0|n/a|n/a|0.000|0.000|0|n/a/n/a/n/a|n/a/n/a|
|London_ORB_M15_proxy|19|1.210|1.135|81.970|157.196|0|n/a/n/a/n/a|n/a/n/a|
|ORB_LLM_filter|9|1.818|1.714|129.019|118.013|0|n/a/n/a/n/a|n/a/n/a|

### Historical context (not contamination-free)

|Method|Trades|PF|Stress PF|Win rate|Closed maxDD R|Net R|120s-ambiguous|
|---|---:|---:|---:|---:|---:|---:|---:|
|LLM|81|0.559|0.538|0.383|12.742|-10.431|0|
|always_long|134|0.966|0.929|0.507|7.780|-0.995|0|
|technical|56|1.312|1.238|0.571|2.714|2.153|0|
|gradient_boosting|91|2.404|2.301|0.615|1.676|15.043|0|
|NAS_live_rule|40|1.032|1.006|0.575|2.865|0.220|0|
|NAS_LLM_filter|13|0.587|0.565|0.538|2.014|-0.891|0|
|London_ORB_M15_proxy|20|1.107|1.036|0.450|3.301|1.269|0|
|ORB_LLM_filter|9|1.868|1.761|0.556|3.216|3.713|0|

Executable $40 ceiling, minimum lot0.01 rounded down;1:20 leverage; two slots, aggregate risk$130, margin cap$3200. **These are inherited research guards, not exact live-bot$100/50% guards.**

|Method|Trades|Dollar PF|Stress PF|Net $|Closed maxDD $|Nano starts|Pass/bust/unresolved|Stress pass/bust|
|---|---:|---:|---:|---:|---:|---:|---|---|
|LLM|66|0.565|0.542|-304.116|372.017|15|0.000/0.000/1.000|0.000/0.000|
|always_long|111|1.179|1.128|138.282|185.125|16|0.000/0.000/1.000|0.000/0.000|
|technical|46|1.425|1.336|83.587|95.227|14|0.000/0.000/1.000|0.000/0.000|
|gradient_boosting|75|2.455|2.334|438.111|48.594|16|0.000/0.000/1.000|0.000/0.000|
|NAS_live_rule|19|6.676|6.430|164.426|14.880|14|0.000/0.000/1.000|0.000/0.000|
|NAS_LLM_filter|5|6.620|6.237|26.272|4.674|1|0.000/0.000/1.000|0.000/0.000|
|London_ORB_M15_proxy|19|1.210|1.135|81.970|157.196|0|n/a/n/a/n/a|n/a/n/a|
|ORB_LLM_filter|9|1.818|1.714|129.019|118.013|0|n/a/n/a/n/a|n/a/n/a|

## Strategy filters and compliance limitations

- NAS_live_rule uses completed16:00NY daily SMA200, Tue–Thu18:15NY long, 1session ATR stop, **no target**,09:30NY next-day exit. NAS_LLM_filter accepts only matching long decisions at confidence>=.60; same entry/exit and sampled dates. The standalone model has the same overnight horizon but a1.5R target, so this filter is a hypothesis, not a separately optimized policy.
- London_ORB_M15_proxy:08–09London range, first completed **M15** breakout by12London,1.5range stop,2R target,20UTC exit, only June onward on scheduled dates. ORB_LLM_filter accepts matching direction. Production uses **M5** breakout, so this is **not an exact production replay**. The filter uses conservative latest prior scheduled features (EURUSD same-morning, US30 may be two weeks stale) with H1 gap setnull. This avoids look-ahead but materially weakens the test. These proxy results must not be deployed as live-strategy validation.
- $40 unified comparison is below NAS live$80 cap and above ORB live$20; minimum lot may eliminate many NAS trades. No winning risk level selected afterwards.
- Nano replay reuses prior open-equity/adverse-M15 simulator: starting5000, target+500, daily floor higher reset balance/equity minus200, trailing floor min(highestclosedbalance−300,5000), bestday strictly<50%totalprofit. 180-day monthly-start windows overlap; unresolved does not mean eventualpass. Post-cutoff sample is under180days, so **no eligible primary Nano windows; pass/fail not established**. Inherited reset implementation uses DST-aware NY day grouping; positions flat before17NY.
- Minimum holding120seconds cannot be certified from M15 bars. First-bar exit ambiguity is explicitly counted; protective stops are never delayed to manufacture compliance. Any such occurrence is a compliance blocker, not a passed120s test. Broker tick ordering, exact margin changes, inactivity, account permissions, and funded payout rules are not certified.

## Placebo check

200 deterministic seed42 direction permutations **within instrument within primary window**, preserving primary activity and directional bias, fixed underlying trade outcomes. One-sided p is descriptive, not a corrected strategy-discovery test. Zero/low trade counts make it weak.

`{'runs': 200, 'observed_primary_sumR': -2.400921378592485, 'null_median_sumR': -0.443639394559906, 'null_95pct': [-6.468849624937935, 5.027972608590532], 'one_sided_p': 0.7213930348258707}`

## Final conclusion

No deployment. Even attractive historical/PF numbers do not overcome a33-decision primary sample, sparse strategy filters, missing first-vintage headlines/PMI, stale ORB inputs, M15/M5 mismatch and unverified tick-level Nano compliance. Use a fresh forward research sample and point-in-time broker/news data before revisiting. No claim of imminent payout or sustainable income is supported. Code/artifacts: /workspace/bg-llm-nvidia/.
