# Blue Guardian Nano — round 4: optimise the cash cycle, not the chart

Completed 2026-11-08 22:30 Africa/Accra (UTC+0). Research only. No droplet access, live-bot changes, orders, account changes, purchases, or external messages.

## Bottom line and best plan
**The structural idea is worth investigating, but it did not produce a deployable positive-expectancy plan. Do not buy resets or raise live risk on this evidence.** The useful innovation is a two-stage cash-cycle controller: evaluation success is only an intermediate state; funded withdrawal eligibility, fees, consistency and inactivity must all be priced. A cheap challenge is not a cheap $500 cash option.

The validation-selected research policy was NAS overnight Tue–Thu with a **$120 risk ceiling**, actual minimum-lot rounding, floor-distance admission and daily-risk reservations. Its stressed pass probability fell from **41.7% in validation to 11.60% in the historical hold-out**; training was only 1.27%. At that hold-out rate, a one-year-attempt planning model needs **8.62 attempts / $185.00 fees per evaluation pass**. Even pretending every pass instantly produces a guaranteed $100 withdrawal ($97 after the published processing fee), first-withdrawal-cycle net is **$-88.00**. Real funded trading makes that assumption much too generous. This is a failed robustness test, not a recommendation to risk $120.

**Recommended exact production config diff: `{}` — no changes from this research.** In particular, no $80→$120 NAS increase, no new signal ensemble, no dynamic staking, no automated resets, and no inferred permission for third-party account management. This does not certify the existing London/NAS live configuration as profitable; London was not revalidated as an exact M5 production portfolio here. Preserve the no-change boundary and obtain a separate live decision after reviewing these findings.

## 1. The payoff correction that changes the answer
The official current Nano rules say that +10% completes an **evaluation**, followed by review and transition to funded trading. The evaluation’s +$500 is not a withdrawable reward. Therefore `P(pass)*500 - fee` is the wrong cash model unless $500 is an independently justified *conditional future funded-account value*, not challenge profit.

Published funded conditions checked on 2026-11-08:
- Five profitable days, each at least 0.5% of initial balance: **five $25 days** on this account. No minimum day count in evaluation.
- 100% split is an optional checkout add-on, assumed as instructed; Nano defaults to a seven-day payout cycle. Minimum withdrawal $100 crypto or $500 Rise. The linked payout page states a **3% processing fee**, so a $100 withdrawal is conservatively valued at $97 cash, not $100.
- Best day must remain **strictly below 50%** of total profit. Once profit reaches $300 and trailing drawdown locks at initial balance, a **$50 withdrawal buffer** must remain. It is not necessary to reach $300 before withdrawing.
- Funded opening/closing around high-impact news is restricted ±5 minutes, including FOMC. Our market tape does not certify those profits as payable.
- Generic EAs are allowed, but the same page prohibits third parties managing or executing trades on the trader’s behalf. This does **not** settle whether this autonomous-bot arrangement is permitted. Written account-specific clarification remains important. Published current terms are not proof of the contract version attached to Order #<ORDER_ID>.

**Correct equations**, with F=$21.46 and V=net present cash value conditional on passing:
```text
EV per purchased evaluation attempt = p_eval * V - F
If each defined attempt is restarted independently: attempts/pass = 1/p_eval
Net per completed pass cycle = V - F/p_eval
For one first withdrawal, under an explicit independence approximation:
  p_cash = p_eval * q_funded
  attempts/cash cycle = 1/p_cash
  first-cash cycle net = 97 - F/p_cash
```
The $21.46 is the supplied purchase price, not a verified current reset quote; future add-on pricing, taxes, fee refunds and infrastructure costs are not assumed away as profits. No purchase is recommended. The fee is the real cash at risk, not the simulated $5,000 balance.

## 2. Data audit: the old NAS PF1.10 is not a sound sizing foundation
Read all five requested reports and the relevant engines/data. Rebuilt NAS signals from existing Dukascopy M15 prices using **completed wall-clock 16:00 New York sessions**, SMA200 and ATR14. Entry 18:15 NY, exit 09:30 NY next day, 1 ATR protective stop, no target. Tested both Mon–Thu and actual production Tue–Thu schedules. The technical AM extension is the frozen three-sign rule: SMA50 gap, SMA200 gap and completed-H1 EMA gap all positive => long, all negative => short, otherwise flat. No LLM or new ML fit.

The round-2 daily builder labels sessions by their shifted starting date, filters weekdays on that label, and shifts ATR one group. That omits the completed Monday session (Sunday label) while retaining a Friday-labelled stub ending Saturday. On 249 matching hold-out entry dates, old stop ATR / corrected ATR had median **0.855**. Costs also rose from the old NAS 2 points to the later calibrated all-in 3.5 points. Corrected Tue–Thu hold-out PF at the old 2-point cost is 1.049, so this is not only a cost change. Reused older claims of PF1.10 must be qualified, not promoted unchanged.

| Signal | Train PF | Validation PF | Hold-out n | Hold-out PF | 1.5× cost PF |
|---|---:|---:|---:|---:|---:|
| NAS Tue–Thu, corrected | 1.027 | 1.326 | 250 | 1.023 | 0.993 |
| NAS Mon–Thu, corrected | 1.040 | 1.088 | 332 | 0.888 | 0.861 |
| Technical FX AM, dense | 0.827 | 0.962 | 660 | 0.795 | 0.756 |
| Technical all assets AM, first/third Wednesday | 0.686 | 1.437 | 120 | 0.980 | 0.942 |

Corrected Tue–Thu NAS weekly-bootstrap PF interval: **0.702–1.445**. The sparse AM extension changes index clock from the earlier sparse baseline; it is explicitly a session-diversification variant, not that baseline’s exact replay. The exact earlier technical rule/clock/schedule was also preserved separately (533 historical trades; original report hold-out PF1.054/stress1.004) in the supplementary joint tests below. Neither evidence base establishes strong alpha.

## 3. Research design and exact rule simulator
- Primary split: train 2018–2022 (available feature warm-up starts late August 2018), validation 2023–2024 selects sizing/mix on stressed pass probability, final 2025–2026-11-06 evaluates the frozen selection. **The price tape was inspected in earlier rounds: this is not a virgin discovery hold-out.**
- Nine predeclared sizing rules × five predeclared portfolios: 45 validation comparisons. Train 1,500 paths/config; validation 3,000. Selected/base comparisons use 10,000 hold-out paths. Sensitivities/supplements use 5,000. No hold-out re-selection of the main winner. Additional exact-clock and inactivity-insurance tests are explicitly secondary, not an untouched confirmation.
- Joint **20-business-day moving-block bootstrap**, Monday-aligned; all symbols and their full intraday event ordering copied together, including inactive days and overlapping sessions. No train/test block crosses a split boundary. Primary horizon 252 business days (~352–354 calendar days); 5/60-day block and 504-business-day sensitivities. Resampling is with replacement and can stitch unrelated regimes: it is not 10,000 independent real years.
- Nano rules: start5000, target5500, trailing equity floor `min(highest closed balance - 300, 5000)`, daily equity floor reset balance minus200 because strategies are flat at17NY, strict best-day rule. Success requires no open positions. Losses use adverse M15 marks; opening gaps retained; stop-first ties. Not the old closed-trade-only `bg2/nano.py`: its Nano definitions are retained, but its optimistic omission of open equity is not.
- Admission: minimum/step0.01 lots, round **down**, reserve stop plus costs, no rounding up; 1:20 leverage, entry margin ≤50% equity, max3 concurrent/3 new trades/day. Reserve $50 of daily loss capacity: aggregate planned losses cannot put balance below day reference−150. Keep $20 above trailing floor in planned-loss budget and block ordinary new entries within $100 of floor. These can freeze activity; a frozen account is not silently treated as safe forever.
- At least one actual entry every30 calendar days; absent qualifying executable signals is an **inactivity failure**, not invented maintenance P&L. Source holiday/no-quote gaps are retained. Calendar counting uses a Monday-start business calendar with weekends; no holiday-calendar certification. First-M15-bar stop/target ambiguity is counted, never “fixed” by delaying protective stops.
- Costs: EURUSD1.4pips, GBPUSD1.9pips, USDJPY1.8pips, gold$0.65, NAS3.5points, US309points, including spread/commission/slippage assumptions. Stress multiplies all by1.5. Actual historical broker ask, financing/dividend adjustments and tick order remain unverified. NY DST is used; the firm’s “5pm EST” wording versus DST needs account-specific confirmation.
- The $120 study policy uses a research admission budget, **not the exact current live $100 daily-stop logic**, and the NAS-only proxy excludes live London ORB. These are not certified predictions of the current full live account.

### Sizing rules searched, not deployed
Let C = current equity−trailing floor, P = balance−5000, and T = max(base target,5000+2×largest profitable day+1), so a large day raises the effective consistency target.
```text
fixed: ceilings40,80,100,120 dollars
cushion30: min(120,0.30*C)
target25: min(120,max(25,0.25*(T-balance)))
ratchet20: clamp(40+0.20*P,25,120)
frontload: 120 below5150 balance, else60
barrier_bridge: max(25,min(100,0.35*C,0.50*(T-balance)))
All: clip by daily/floor/aggregate budget, then round lots down.
```
No doubling after losses, no opposing-account hedges, no cross-account coordinated pass scheme, no news loophole, no minimum-hold bypass. This is a bounded grid search, **not a proof of a global optimal stochastic-control solution**.

## 4. Primary Monte Carlo results
Validation selected **fixed120 / NAS_TueThu**. Selected stressed pass rates: training1.27%, validation41.70%, final hold-out11.60%. A $120 ceiling does not mean every trade risks$120; broker-lot granularity often makes exposure much smaller or untradeable.

| Hold-out policy | Base pass | Stress pass | Stress inactivity failure | Stress unresolved | Attempts/pass proxy | Fees/pass proxy |
|---|---:|---:|---:|---:|---:|---:|
| Selected: NAS Tue–Thu, cap120 | 12.92% | 11.60% | 87.25% | 1.15% | 8.62 | $185.00 |
| NAS Tue–Thu cap80, component proxy | 6.38% | 5.66% | 79.06% | 15.28% | 17.67 | $379.15 |
| NAS Mon–Thu cap80 | 4.09% | 3.17% | 90.95% | 5.88% | 31.55 | $676.97 |
| NAS Mon–Thu cap40 | 0.00% | 0.00% | 99.84% | 0.16% | not estimated | not estimated |
| NAS Mon–Thu cap100 | 3.29% | 2.39% | 97.12% | 0.49% | 41.84 | $897.91 |
| NAS Mon–Thu+FX AM, cap80 | 6.98% | 5.64% | 94.36% | 0.00% | 17.73 | $380.50 |
| Selected without $100 floor-distance entry guard | 16.00% | 14.26% | 81.32% | 4.42% | 7.01 | $150.49 |

Selected median time **among successful** stressed paths: **154 calendar days**. MC binomial sampling interval is roughly10.97–12.23%; that is only simulation precision, **not** a future pass-probability confidence interval. Selected maximum recorded entry margin12.1%. Zero sampled selected first-bar-exit ambiguities, but M15 cannot certify every actual hold exceeds120seconds.

No drawdown-floor breaches occurred in these guarded samples; this is **not zero real-world breach risk**. Risk clipping plus minimum lots often stopped trading long before a floor breach; most failures were therefore inactivity, not busts. Maximum peak-to-equity drawdown was$462.66 in selected stress paths. That can exceed$300 after profits lock the floor at$5000: the rule then no longer trails the higher watermark dollar for dollar. It is not by itself a simulator rule violation.

**Censoring matters:** 252-business-day unresolved accounts are not genuine failures and Nano has no corresponding deadline. The `1/p` fee columns are explicitly an independent, fixed-horizon restart planning convention, not estimated eventual attempts under “keep trading indefinitely.” Even if **every** selected unresolved path eventually passes, eventual success is at most11.60%+1.15%=12.75% under that sampled cohort, implying at least$168.31 fees/pass and at most−$71.31 first-$97-cash-cycle net if every pass surely paid. This bound still assumes inactivity is terminal under the stated rule. For maintenance variants with many unresolved paths, eventual economics cannot be inferred this way.

### Regime and block sensitivities — selected policy, 1.5× costs
| Source/horizon | Pass | Inactivity failure | Unresolved |
|---|---:|---:|---:|
| block5_horizon252 | 16.92% | 81.82% | 1.26% |
| block60_horizon252 | 10.06% | 87.50% | 2.44% |
| block20_horizon504 | 12.28% | 87.70% | 0.02% |
| block60_horizon504 | 10.26% | 89.72% | 0.02% |
| 2025 | 9.78% | 88.62% | 1.60% |
| 2026 | 7.66% | 91.48% | 0.86% |

Yearly expanding walk-forward on the NAS Tue–Thu family selected fixed120 using only previous years. Its stressed sampled pass probability was23.3% in2023 and63.7% in2024, then the final policy’s single-year source sensitivities fell to9.78% in2025 and7.66% in2026. This is regime dependence, not reliable innovation. Seventeen actual, overlapping126-business-day monthly-start hold-out replays of the NAS$80 component had **zero passes**, four inactivity failures and13unresolved; these are not17independent trials.

## 5. Diversification and original structural ideas
### A. Session/asset relay: diversify risks, not negative expectancy
The actual old technical baseline’s daily correlation with NAS in the hold-out was only **+0.046**. Dense technical USDJPY correlation with NAS was−0.014 in train,−0.011 validation,−0.034 hold-out; gold became−0.104 only in hold-out after being roughly flat/slightly positive before. There is no stable strongly negative-correlation positive-alpha hedge here. EUR/GBP technical strategies correlate+0.516 with each other in the hold-out; calling them separate instruments does not create independent bets.

Preserving the **exact old technical clock and sparse calendar**, NAS Mon–Thu + technical cap80 gave stressed pass26.4% validation and15.1% hold-out (76.7% inactivity,8.2% unresolved); the frontloaded variant gave25.28% then4.94%. These are supplementary mixtures, not the validation-selected winner. The cap80 basket’s fixed-horizon fees/pass proxy$142.12 already exceeds a $97 first withdrawal even with funded success assumed certain; eventual economics remain censored. Merely adding dense FX raised turnover/costs and still failed. No inverse-correlation asset was selected after seeing its profitable dates.

### B. Consistency escrow and session/calendar diversification
The implementable insight is to treat consistency as an endogenous target: **T=max(500,2×best day+epsilon)** in profit dollars, then taper position ceilings against T and remaining floor capacity. Split opportunities over independently justified sessions/dates; do not deliberately slice one trade into fake days. The first/third-Wednesday AM variant was preregistered, not a mined winning day. The $180 daily-profit admission cap only blocks new entries; it does not pretend an unbounded winner fills at exactly$180. It made **no difference** to the selected NAS result,11.60% with or without the cap. A direct attribution run removing the consistency condition still gave **11.60%** pass: consistency was not the binding constraint for this selected policy. Illegally ignoring the 30-day inactivity rule raised finite-horizon pass to17.49% but left82.51% unresolved; that is a diagnostic, not a tradable improvement. The calendar/consistency wrapper did not rescue the weak signal. Prior month-end and turn-of-month failures were not rebranded as fresh alpha.

### C. Activity insurance: small valid signals buy survival time, not profits
A secondary novel overlay keeps the $80 Tue–Thu NAS rule but, after20calendar days without an entry, admits the next **real existing** EURUSD/GBPUSD/USDJPY technical AM signal with a $10 stop-plus-cost ceiling and minimum-lot rounding. Maintenance alone bypasses the $100 distance guard but still reserves$20 above the actual floor and obeys margin/daily limits. It never fabricates a trade or a zero-cost round trip.

| Hold-out, matched 5,000 paths | Stress pass | Inactivity failure | Unresolved |
|---|---:|---:|---:|
| NAS cap80 only | 5.44% | 79.08% | 15.48% |
| NAS + activity insurance | 7.84% | 21.12% | 71.04% |
This meaningfully improves **account longevity**, not demonstrated cash expectancy:71.04% remain unresolved after a year; median successful path266calendar days. Training stressed pass was0.62%, versus36.04% validation and7.84% hold-out. It is a research lead for a survival controller, not a profitable new strategy or a guarantee that an executable <$10 signal appears before day30. No live implementation is recommended from this retrospective secondary test.

### D. A fair-market benchmark explains why cheap fees are not enough
In an idealized continuous zero-drift model with a $300 trailing floor monitored continuously until it locks at0 profit, reaching+300 before a300drawdown has probabilityexp(−1). After lock, hitting+500 before0 from+300 has probability300/500. Product≈**22.07%**, implying$97.22 fees per pass at$21.46/attempt. A sure$97 cash reward would already be roughly break-even **before** costs, funded risk, consistency, news and time. This is an illustrative continuous-close model, not a universal bound for discrete trade-closing rules. It does explain why valuing evaluation profit as cash can manufacture an apparent edge.

## 6. Cash numbers and worst case
### Conditional funded-account value sensitivity
| Assumed net lifetime cash value V after a pass | EV/purchased attempt at p=11.6% | Net/completed pass cycle |
|---|---:|---:|
| $97 | $-10.21 | $-88.00 |
| $250 | $7.54 | $65.00 |
| $500 | $36.54 | $315.00 |
Only the first row is the deliberately generous “every pass instantly pays one minimum withdrawal” comparison. **$250/$500 are hypothetical conditional lifetime cash values, not predicted payouts and not evaluation profits.** Break-even V is$185 under the fixed-horizon model ($168.31 if every unresolved selected path later succeeds). Repeated funded payouts could in principle justify a higher V; this research has not established it. Therefore do not claim the entire lifetime business model is mathematically impossible, or positive, from this table.

### Funded first-withdrawal diagnostic, explicitly not certified payout probability
Using the same stressed NAS tape, reset funded balance5000, require ≥5 days each net+$25, totalprofit≥$150, strict50% consistency and ≥7calendar days; withdraw$100 leaving a voluntary$50 cushion even if the formal buffer has not activated. The $80 ceiling reached that condition in39.30% of sampled funded paths; $120 in36.19%, $40 in1.01%. This suggests **different sizing objectives in evaluation and funded stages**, rather than blindly carrying an aggressive evaluation policy into funded trading. It excludes funded news exclusions, review rejection, actual transition timing and certified payout eligibility, so it is only a generous market-tape diagnostic.

If, purely illustratively, evaluation success and this funded diagnostic were independent and funded risk switched120→80, combined first-cash probability would be **4.56%**, attempts/cash cycle **21.94**, fees **$470.74**, and net per $97 first-cash cycle **$-373.74**. This multiplication is **not** a joint sequential backtest or a validated financial forecast. News restrictions and regime persistence can materially change it; no defensible unconditional expected real payout can be reported.

### Worst case and finite-budget interpretation
- One purchased attempt can lose its entire$21.46 fee with **no payout**; accumulated virtual profit can disappear on a breach. Existing purchase cost is sunk; incremental fees recommended by this report:$0.
- Repeated resetting without a hard budget has **no finite worst-case total fee loss**. At the constant11.6% planning probability,25independent attempts are needed for95% chance of at least one evaluation pass, costing up to$536.50; that is still not95% chance of cash, and there remains a nonzero chance of no pass.
- An illustrative three-attempt budget caps extra challenge fees at$64.38. Under the same fixed-horizon/independence convention, chance of an evaluation pass is30.92%; expected fees$57.20. Even guaranteeing$97 for each achieved pass gives bounded-cycle expected net **−$27.21**. This is a risk illustration, not authorization or a recommendation to buy three attempts.
- Add-on/reset repricing, processing/network charges, platform/hosting/subscription costs, firm counterparty risk, execution gaps and contract review can worsen these figures. The actual worst financial loss is bounded only by a user-set external budget; a trading simulator cannot guarantee that budget or future fills.

## 7. Exact production recommendation and reproducibility
```json
{}
```
That is the entire recommended applied config change set: **none**. Leave `LIVE`, `RISK_USD`, the current NAS$80 ceiling, strategy enablement, services and account settings untouched under this research-only mandate. Do not interpret “unchanged” as endorsement of the live strategies or permission to continue discretionary account management. No resets, funded-phase switch or maintenance orders are authorized by these simulations. If later approved after fresh evidence, the stage-aware controller would need explicit new implementation/tests rather than invented current config keys.

Artifacts in `/workspace/bg-round4/`: frozen `protocol.md`; market builders `build.py`, `supplement_build.py`; simulator `sim.py`; eight synthetic tests `tests.py`; `templates.npz`, `templates_exact_technical.npz`; `selection.json`, `selected.json`, `results.json`; yearly/exact-clock `supplement.json`; longevity `maintenance.json`; audit `audit.json`, correlation CSVs, raw outcomes and logs. Run with `/workspace/bg-llm/venv/bin/python`. Source prices remain in `/workspace/bg2/data/`; inherited features/labels in `/workspace/bg-gbm/` and exact earlier baseline in `/workspace/bg-llm/baselines.pkl`. Research dependencies were installed on the box only. No secrets were read or written.

Validation checks: eight synthetic checks cover target crossing, strict consistency, stop gap/daily breach, intratrade equity breach, cost stress/lot rounding, margin rejection/inactivity, five funded profitable days and virtual-balance reporting; bootstrap weekday/split-boundary assertions; no positions cross a reset in generated templates. These checks are not broker or rule certification. Final verification manifest records code hashes and completed result files; any supplemental methodological corrections are disclosed in `protocol.md`.

### Official public sources, checked 2026-11-08 Africa/Accra
- https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules
- https://help.blueguardian.com/en/articles/9660857-how-do-payouts-work

**Honest verdict:** the innovation is a cash-cycle/survival framework and a useful data-audit correction, not a newly proven money machine. Low correlations, clever staking and cheap evaluation fees do not establish sustainable payouts. No deployable upgrade or Nov17 payout claim is supported.
