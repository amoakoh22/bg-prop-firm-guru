# Blue Guardian: fundamental + technical + sentiment LLM backtest

Completed 2026-11-08 20:59 Africa/Accra (UTC+0). Box-only: no droplet access, service changes, orders, email or other external writes.
Code, raw sources, decisions and results: `/workspace/bg-llm/`. Frozen protocol: `protocol.md`; outputs: `results.json`, `decisions.csv`, `cache/`, `all_trades.pkl`.

## Verdict

**No credible evidence that this LLM adds trading value; do not deploy it.** A real local LLM was run, not simulated, with actual economic releases, technical features and sentiment proxies. However, the requested dataset is incomplete (no usable evaluation headlines, PMIs or yield differentials), and the small model essentially answered **long on everything**.

- Final hold-out: **270 decisions on 45 prespecified dates**, six assets, all after the checkpoint existed. Of these, **265 were long; five invalid/truncated responses became flat; none were short**. Four long signals had no timely market quote, leaving **261 trades**.
- Equal-initial-risk signal PF **1.003**, stress **0.963**: essentially no edge. 2025 +9.14R; 2026 **−8.98R**. Cluster-by-date bootstrap PF interval: **0.755–1.380** (95%, descriptive, not a proof of independence).
- At a $40 risk ceiling, realistic minimum-lot and portfolio filters leave **154 trades**, dollar-weighted PF **1.161**, stress **1.109**, net **+$186.00**. This **does meet the three literal PF/stress/count thresholds**. It is not a robust success: **2026 loses $143.33**, the date-clustered PF interval is **0.712–1.933**, and no six-month Nano replay passes. The full signal fails, $20 and $80 implementations fail, and there is no identified LLM-specific contribution.
- A deliberately simple always-long diagnostic has raw PF **1.045**, better than the LLM's raw PF. With the same $40 execution filters it gives PF **1.145**, stress **1.094**, +$169.92. The LLM's tiny executable improvement is **$16.08 over almost two years**, not evidence of useful three-dimensional reasoning.
- The non-LLM gradient-boosting baseline is the stronger **research lead**: raw hold-out PF **1.290**, stress **1.239**, 167 trades. At $40: PF1.302, stress1.241, 114 executable trades; +$97.59 in2025 and +$122.28 in2026. But its PF interval also includes1, and the sparse schedule produces no pass at $40. At $80 only one of16 overlapping six-month starts passes. This is not ready for live use either.

## 1. Model, access checks, cutoff and contamination controls

- Environment inspection printed variable **names only**, never values: no usable inference key was available. No credential files were opened.
- Vercel connector discovery exposed no inference tool. Neon's discovered `get_ai_gateway` only returns an endpoint; no authenticated inference capability/key was exposed, and no project or paid service was created. Hugging Face's connected inference offerings were image/audio tools, not text generation. Therefore a public small local model was used, without attempting to extract connector credentials.
- Model: **HuggingFaceTB/SmolLM2-360M-Instruct**, public Apache2 checkpoint, quantized by bartowski, **Q8_0**, llama-cpp-python0.3.36, CPU, four threads, temperature0, seed42, maximum100 output tokens, 2,048-token context. This is a capability-limited 360-million-parameter model, not a frontier financial reasoning model. Its failure does not establish that every LLM must fail.
- File: `SmolLM2-360M-Instruct-Q8_0.gguf`; SHA256 `c004ac34cce45e03e4452bca472535bc371fcb0d07ae560bba2c57ce4a284b7b` verified against the Hub LFS hash.
- **Exact training cutoff is not specified in the primary model card.** A third-party Docker model card claims June2024; I do not treat that as verified. The exact downloaded artifact's last file commit is **2024-10-31 19:34:17 Africa/Accra (UTC+0)**, commit448ef1ae6fdaba1b1a8326caebdbd3f00cbd716e. That gives a conservative verifiable upper bound on when this fixed artifact could have learned information.
- **All270 hold-out decisions (100%) fall after2024-10-31**, covering2025-01-01 to2026-11-04. Forty-eight2023/24 validation decisions are not post-cutoff and are not primary evidence. A post-checkpoint period reduces memorization risk; it does not repair data-vintage errors.
- Prompts contain no dates, ticker names or absolute traded prices. Technical prices are scaled by ATR. Headline scrubber removes dates, numbers and common identifying names; no evaluation headlines were ultimately available. Inputs retain generic FX/metal/equity type and whether the reference currency is numerator/denominator. Rates/regimes can still fingerprint periods; anonymization is not perfect.
- The2025/26 **price tape has been inspected in earlier strategy searches**. This is a new model/P&L hold-out, NOT a genuinely untouched market sample. All future deployment claims need new forward data.

## 2. Sources actually obtained, and what was missing

| Dimension | Source and actual use | Point-in-time precautions / gaps |
|---|---|---|
| Technical | Existing Dukascopy2018–2026 M15 bid OHLC for EURUSD,GBPUSD,USDJPY,XAUUSD,NAS100,US30 | Completed bars only; no historical Blue Guardian ask tape |
| Fundamental: US policy | New York Fed EFFR historical endpoint, including target-range upper bound,2017–2026 | Effective-date values lagged48h; official data, not a forecast |
| Fundamental: surprises | Public `superpilot69/fred-us-macro-open-data`, `data/fred-us-macro-events.json`, snapshot2026-04-25; FRED release records matched to Investing calendar occurrences | **CPI and NFP only**; actual minus consensus forecast, not latest FRED observation differences. Reject approximate release dates; timestamp=max(release,consensus match)+24h; stale after45days. No rate-decision surprise used because those timestamps were marked approximate. Current snapshot is not a certified first-vintage consensus archive. |
| Sentiment/positioning | Official CFTC annual legacy futures-only COT files2017–2026: noncommercial long−short / open interest; 52-report z-score; currency futures, gold, NAS mini, DJIAx$5 | Report-date+10days22:00UTC availability approximation; USDJPY sign inverted. Explicitly null during known shutdown/cyber reporting disruptions. Revisions and exact historical publication timestamps remain unverified. |
| Sentiment/risk appetite | Official CBOE daily VIX history | Prior session data lagged to following day22:00UTC, conservative; same global risk proxy across assets, not asset-specific retail sentiment |
| News | GDELT timestamped DOC API | One2018 historical sample and a generic2025 query were obtained, but **zero usable headlines at the evaluated decision dates**. Evaluation-date requests repeatedly returned429 even after pacing; downloader stopped. Missing headlines stayed empty/null; no synthetic headlines or LLM-invented sentiment. |
| FRED2y yields / foreign policy rates | FRED public CSV exports returned404; Treasury alternative exports also returned404/timeouts | **Not obtained or used**. No US/UK/EU/JPY2y differential or fabricated foreign policy rate. |
| Economic calendar | Forex Factory/Fair Economy current-week JSON obtained | It is not a historical actual/consensus archive; **not used** in historical features. PMIs not obtained. |
| Retail positioning | None verified | Not used; COT is futures positioning, not retail CFD positioning. |

Hold-out coverage, out of270 decisions: EFFR270,VIX270,COT222,CPI surprise198,NFP surprise186,headlines0. Surprise availability ends after the April2026 archive goes stale. **This is an incomplete-3D pilot, not the fully requested fundamental/news experiment.** Missing data are explicitlynull to the LLM and median-imputed with missing indicators for the non-LLM model, using train-only medians.

Public source URLs:
- https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate=2017-01-01&endDate=2026-11-08
- https://www.cftc.gov/files/dea/history/deacot2025.zip (analogous annual files2017–2026)
- https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv
- https://github.com/superpilot69/fred-us-macro-open-data/blob/main/data/fred-us-macro-events.json
- https://api.gdeltproject.org/api/v2/doc/doc
- https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct
- https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF

Source/status manifests and hashes: `sources.json`, `sources_more.json`, `data_hashes.json`; raw failures are retained and are never parsed as observations.

## 3. Fixed design and exact trade rules

- Train2018–2022; validation2023–2024; hold-out2025–2026-11. SMA200 warm-up means some early2018 decisions are unavailable. Gradient boosting has618 matured training examples, not an enormous ML sample.
- Sample **first and third Wednesday each month**, fixed before returns. LLM budget: all45 hold-out dates plus the first Wednesday of each quarter in validation (eight dates). No extrapolation to unsampled trading days. Preselection is calendar-only, not based on profitable days.
- FX/gold decision **07:30 London local**, flat20:00 London same day. Indices decision **18:15 New York local**, flat09:30 New York following day. All clocks use DST. These avoid carrying through17:00NY rollover; no positive carry is assumed.
- Features: completed UTC daily SMA50/SMA200 gaps divided by ATR14; ATR14 /60-day mean ATR; RSI14(simple average gain/loss); distances from20-day range high/low; daily return normalized by ATR; completed H1 EMA20−EMA50 divided by dailyATR. Daily intervals are timestamped at completion, not at their open.
- Each structured brief supplies those technicals, reference effective/target rates, latest normalized CPI/NFP surprises, VIX, COTz, missing-field flags and any eligible scrubbed news.
- LLM JSON schema: direction enumlong/short/flat, confidence0–1, one-line reason. Invalid/truncated output=>flat, no retries. Take only confidence>=0.60. **Confidence is self-reported, not calibrated probability** (hold-out mean0.882, despite essentially zero raw edge).
- Trade at the actual M15 open at/after decision, skip if more than15minutes late. Stop **1.0×dailyATR**, target **1.5×dailyATR**; stop-first if both touched in a bar; unfavorable opening gaps retained. Time exits use an actual opening quote, not a future close. No first-entry-bar SL/TP hits occurred in evaluated trades; tick-level live holding-time assurance still needs broker quotes.
- Technical baseline: long if SMA200gap,SMA50gap,H1gap allpositive; short if allnegative; otherwise flat.
- Non-LLM: gradient boosting classifier,100trees,depth2,learning_rate0.05,seed42, trained2018–2022 only. Same numeric3D inputs plus asset indicators; train-only median imputation and missing flags. Label: which of long/short earns more under the same fixed exit rules. p>.55=>long,p<.45=>short,elseflat. No hold-out fitting or parameter search.
- NAS baseline: long at18:15NY if the latest completed16:00NY close exceeds its200-sessionSMA; ATR14 from those16:00 sessions; same1ATR/1.5R/time-exit engine. Proper16:00NY resampling is asserted. It is a reference on the **same sparse sampled dates**, not a restatement of the earlier daily NAS study.
- Initial example-schema prompts caused template echo;37 validation-only calls were abandoned. A second schema-correct pilot produced169 calls before a verified surprise archive was discovered. It was abandoned **without evaluating P/L**. Finalv3 prompt/data/rules were then frozen and scored once. Old raw caches remain for audit; they were not selected by returns. This data amendment weakens claims of an entirely virgin research process and is disclosed.

## 4. Costs and executable Blue Guardian constraints

Saved broker metadata (offline) confirms minimum/step0.01; FXcontract100,000; gold100oz/lot; NAS$10/point/lot; US30$1/point/lot. Margin snapshots support1:20 for indices as well; FX uses actual1:20. No broker connection was made.

Broker-spread calibration uses saved M5 spread fields, not return outcomes. P75 spreads: EUR/GBP0.3pip,JPY0.3pip,gold$0.36,NAS1.87points,US303points. Final conservative round-trip total costs, including commission and slippage:

| EURUSD | GBPUSD | USDJPY | XAUUSD | NAS100 | US30 |
|---|---|---|---|---|---|
|1.4pips|1.9pips|1.8pips|$0.65|3.5points|9points|

Index costs include a $5/lot round-trip commission proxy (5points on US30,0.5point on NAS) plus slippage. Stress multiplies total cost by1.5. Historical broker commission schedules/instantaneous spreads are not verified; these are calibrated conservative estimates, not exact2018–2026 executable asks. CFD ex-dividend adjustments are missing, so no live certification follows.

Lot sizing rounds **down** to0.01 steps and reserves stop risk **plus costs**; below0.01=>skip, never round up. Maximumtwo simultaneous positions, aggregate planned stop risk$130, margin cap$3,200 (below70% even near$4,700equity). Concurrent same-time admission uses fixed alphabetical symbol order, not historical performance. Lot filters explain why the executable PF differs materially from the raw signal PF; **do not hide the raw failure behind that filter**. $40 LLM rejects56trades for minimumlot and51 for portfolio exposure.

## 5. Results versus baselines

Raw hypothetical equal-initial-stop-risk trades, all costs included. Validation column uses the same eight decision dates actually sampled by the LLM:

| Model | Hold trades | PF | StressPF | TotalR | Matched validation trades / PF |
|---|---:|---:|---:|---:|---:|
| Local LLM | 261 | 1.003 | 0.963 | 0.16 | 47 / 1.217 |
| Technical rules | 125 | 1.054 | 1.004 | 1.18 | 21 / 0.379 |
| Gradient boosting (same numeric 3D features) | 167 | 1.290 | 1.239 | 9.01 | 36 / 0.704 |
| NAS overnight SMA200 | 40 | 1.032 | 1.006 | 0.22 | 7 / 0.408 |

For context, all48 validation-date baseline results are technical121trades/PF1.485,gradientboosting174/PF1.190,NAS46/PF1.528. The eight-date matched validation sample is very noisy. There is no claim that its winner is statistically superior.

**Executable, rounded-lot results and Nano replays:**

| Model | Risk ceiling | Trades | DollarPF | StressPF | Whole-period net | Nano starts | Pass / bust / unresolved | Stress pass / bust |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LLM | $20 | 133 | 0.984 | 0.939 | $-8.52 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |
| LLM | $40 | 154 | 1.161 | 1.109 | $186.00 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 18.8% |
| LLM | $80 | 111 | 0.858 | 0.821 | $-255.73 | 16 | 0.0% / 31.2% / 68.8% | 0.0% / 43.8% |
| Technical | $20 | 70 | 0.951 | 0.902 | $-12.12 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |
| Technical | $40 | 82 | 1.176 | 1.115 | $93.19 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |
| Technical | $80 | 72 | 1.352 | 1.277 | $260.27 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 25.0% |
| Gradient boosting | $20 | 98 | 1.129 | 1.075 | $40.69 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |
| Gradient boosting | $40 | 114 | 1.302 | 1.241 | $219.88 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |
| Gradient boosting | $80 | 91 | 1.962 | 1.868 | $862.02 | 16 | 6.2% / 0.0% / 93.8% | 0.0% / 0.0% |
| NAS overnight | $20 | 0 | not available | not available | $0.00 | 0 | n/a / n/a / n/a | n/a / n/a |
| NAS overnight | $40 | 19 | 6.676 | 6.430 | $164.43 | 14 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |
| NAS overnight | $80 | 40 | 1.291 | 1.260 | $110.19 | 16 | 0.0% / 0.0% / 100.0% | 0.0% / 0.0% |

Important: whole-period P/L is not a prediction or a single passed challenge. NAS's$40PF6.676 comes from only19lot-eligible observations, **fails the80-trade gate**, and cannot be promoted by that impressive-looking number. $20 has no executable NAS trades at a1ATR stop.

### Nano simulator interpretation

The old `/workspace/bg2/nano.py` is a closed-trade-only diagnostic that omits open-equity drawdown and sometimes includes truncated start windows. It was **not silently treated as a full compliance simulator**. This round retains its rule definitions but implements explicit adverse M15 equity marks in `execution.py`:
- Initialbalance$5,000; +$500 target.
- Dailyfloor=max(balance,equity at17:00NY reset)−$200; no positions cross that reset under these exit windows.
- Trailingfloor=min(highest closedbalance−$300,$5,000); breaches test equity, not just eventual exits.
- Bestday must be strictly below50% of accumulated profit.
- Protective stops are not delayed to manufacture a120-second hold.

Replay uses **fully observed180-calendar-day windows with monthly starts**, no invented trades on unsampled dates. Most strategies have16windows; they overlap and **are not16independent trials**. “Unresolved” means neither target nor floor was hit before the fixed replay horizon, not eventual safety or an account that would pass. Inactivity, written EA permission, tick ordering, historical dividends and all funded-payout requirements are not certified. The Nano has no180-day deadline; this horizon is an explicit research choice.

At$40 the LLM: **0%pass,0%bust,100%unresolved**; stress0%pass,18.75%bust. At$80: **0%pass,31.25%bust**; stress43.75%bust. The account economics still do not support relying on it for an imminent payout.

## 6. Call cost and integration decision

- Final model calls: **318**, including270 post-checkpoint hold-out calls. Mean inference **1.02s/decision**, final inference sum **325.6s**; full raw responses and token counts cached. Including aborted formatting/data pilots:524calls, plus one smoke call.
- **API charge:$0 per decision** because inference ran locally. CPU,RAM,hosting and electricity are not free and are not priced here; no paid inference credits, API keys or new cloud resources were used. Current box runtime is not proof that the1vCPU/2GB production droplet can run it safely alongside existing bots.
- **No live integration spec is recommended.** A marginal three-number pass from one lot-filtered configuration is not enough when the raw signal is flat, the model almost always sayslong,2026loses, headlines/differentials are missing, and Nano has zero passes.
- A future **shadow-only** adapter would use the exact frozen feature timings/schema, model hash, confidence0.60, same1ATRSL/1.5RTP/time exits, fail-closed invalid/missing-data policy, local response cache,0.01lot/cost-inclusive sizing, and the existing read-only bot interface. It must contain **no order-send path** until fresh forward evidence and account-policy permissions justify a separate deployment decision.

### Honest next step

Obtain a point-in-time headline/release/foreign-rate dataset, certify historical availability and broker costs, then test a materially more capable dated model on **new future sessions** against the same fixed numeric model and always-long baseline. Do not simply prompt-tune this model until2025/26looks good. The present result is a reproducible negative/inconclusive LLM pilot, with a potentially better **non-LLM** research lead—not a sustainable-profit system.
