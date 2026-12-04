# Fx TRADER → Blue Guardian Nano Port Implementation Plan

> For agentic workers: use subagent-driven-development or executing-plans to implement this plan task by task. This document authorizes no implementation, service change or trade.

**Goal:** Preserve Samuel's existing Fx TRADER decision and learning system while adapting its data, accounting and safeguards to Blue Guardian account <BG_MT5_LOGIN>, $5,000 1 Step Nano.

**Architecture:** An isolated, versioned fork of the four verified Fx TRADER scripts, fed broker MT5 quotes and bars, with a separate deterministic Nano compliance layer and immutable decision/deal journal. Read-only research and replay precede paper evaluation; execution is a separately reviewed, permission-gated component, not a configuration toggle.

**Tech stack:** Python, Wine Windows Python/MetaTrader5 API, MT5 on the existing Frankfurt droplet; deterministic offline tests and archived market/calendar inputs.

**Research date:** 8 November 2026, Africa/Accra (GMT). All times below use Africa/Accra unless explicitly describing a firm's original timezone wording.

## Global constraints

- Study/plan only: no trades, code deployments, bot changes, firewall changes or service restarts in this task.
- Do not modify Fx TRADER, its routines, its journal or learned weights. Do not touch `/opt/binance-bot`.
- No credential files, passwords, registry authentication data or browser session stores were read for this audit.
- A working login is not proof that the proposed AI operator/strategy is permitted. Written firm clarification is a pre-execution gate.
- Do not guarantee profit, passing, payout or exact maximum losses through gaps/disconnection.

## 1. Verified current system: not a new strategy

### Execution location and schedule

Fx TRADER (formerly Money MAKING, agent c737de88-5e24-4432-ac63-9815012ab41a) executes Exness Real account <EXNESS_LOGIN> via a browser agent using the MT5 web terminal, https://my.exness.com/webtrading/. The Python scripts print signals; they do NOT submit broker orders. The agent routine reads positions/history, journals closes, calls decide.py, and places selected orders through the browser.

The export has hourly `10 * * * *`. More recent Fx TRADER transcript confirms the enabled schedule was subsequently split into these Africa/Accra schedules, with ±15-minute flexibility:

- `10 * * * 1-4`
- `10 0-21 * * 5`
- `10 21-23 * * 0`

This is hourly supervision during the market week, not a continuously executing every-tick strategy. A fixed Sunday 21:10 start may require seasonal correction; use broker sessions, not an assumed year-round reopening hour.

`/workspace/mt5/README.txt`, check.py and out.txt establish that the local Wine Exness attempt failed (IPC timeout; README attributes raw-protocol failure to box egress). No active Wine/MT5 process was found on the box in this inspection. `/home/box/.wine-mt5` is an old installation footprint, not evidence of a currently operating Exness API bot. Its private account/configuration contents were not inspected.

Read-only SSH inventory found the existing Blue Guardian MT5 service active under user mt5, `/opt/mt5`, on <DROPLET_IP>. It also found an active **read-only generic observer**, `/opt/mt5/bot`, mt5-bot.service; its current README says the earlier EMA strategy was removed, strategy is unset, signal=null, LIVE must be false, and there is no execution adapter. This is not Fx TRADER running on the droplet. I changed none of it.

### Authoritative source files

- `/workspace/scan_multi.py`: current technical playbooks, risk conversion and signal generation.
- `/workspace/decide.py`: technical ranking + news + cross-market sentiment + learned adjustments.
- `/workspace/journal_append.py`, `/workspace/learn.py`: close logging and weight calculation.
- `/workspace/research/trade_journal.jsonl`, learn_weights.json, open_reasons.json, decide_last.txt, last_boom_state.txt.
- `/workspace/grok-bot-export-money-making.json`: full routine/instructions and memories, supplemented by newer Fx TRADER transcript.
- `/workspace/research/backtest_trailing.py`, .md, trailing_summary.json and CSV datasets: older research, NOT current strategy parity.
- `/workspace/scan.py`, sig.py: earlier/smaller signal diagnostics, not the routine's authoritative pipeline.
- `/workspace/research/trader-stack.md`: provenance/ideas, but stale wording about clipped stops. Current code never clips stops to fit risk.

### Exact technical rules

All nine markets: EURUSD, GBPUSD, USDJPY, AUDUSD, NZDUSD, USDCAD, EURJPY, GBPJPY, XAUUSD. H1 Yahoo bars, nominal 120-day window; H4 bars resampled from H1. RSI14 and ATR14 use EWM alpha=1/14, EMA20 on H1, EMA50/EMA200 on H4. Current live scanner uses the latest available bar, which may be unfinished; resampled H4 can also be partial. Treat this as actual legacy behavior, not silently as a completed-candle strategy.

Let P be signal price, A ATR14, q pip unit (0.0001 FX, 0.01 JPY, legacy gold 0.1):

|Playbook|Entry condition|SL distance|TP distance/level|
|---|---|---|---|
|Trend pullback|H4 EMA50>EMA200, P>=H1 EMA20, RSI 30–70 ⇒ buy; inverse ⇒ sell|max(8q,A)|1.5 × stop distance|
|Breakout|P above prior 20-hour high & RSI>=52 ⇒ buy; below prior low & RSI<=48 ⇒ sell|max(8q,0.75A)|1.8 × stop distance|
|Mean reversion|RSI<=30 or >=70 and abs(P−EMA20)>=0.5A; fade extreme|max(10q,0.8A)|EMA20, then minimum 1.2R enforcement|
|Impulse|A>1.1 × mean(last 20 ATR values), last H1 price change positive & RSI>=48 ⇒ buy; negative & RSI<=52 ⇒ sell|max(8q,0.7A)|1.6 × stop distance|

All targets have at least 1.2 technical R; reject stops <0.25ATR. **Mean reversion has zero recorded executed trades, not zero generated signals**: risk verification shows mean_revert proposals. Its stretch test is absolute distance rather than explicitly requiring the correct side of EMA; target adjustment can conceal a wrong-side EMA target. Audit this with parity fixtures before proposing a separately tested fix.

Technical base scores: breakout 3, impulse 2, trend_pullback 2, mean_revert 1. Add 1 when 126-hour momentum aligns, and 0.5 for rounded RSI 40–60. Sentiment alignment adds 1.5 per alignment unit. Reject alignment<=−2, or −1 with technical score<3. Learned adjustment is play score + half symbol score. Sort descending and allow at most two distinct-symbol TAKE rows. There is no independent minimum total score. A negative learned score demotes but does not itself prohibit a playbook.

### Fundamentals and sentiment: what they really mean

- Fundamentals is a calendar avoidance filter, not an economic forecasting model. High-impact ForexFactory/faireconomy events on either currency block new signals ±30 minutes. **Calendar failure currently permits trading** (fail-open).
- USD regime: 24 H1 bar percentage change in DXY (UUP fallback), minus 0.6×EURUSD percentage change; thresholds ±0.15.
- Risk regime: SPY change − VIX percentage change/10 − (VIX level−20)/10; thresholds ±0.3.
- Currency risk weights: AUD/NZD +1, GBP/EUR/CAD +0.5, USD −0.5, JPY/XAU −1. Score long/short differential against risk-on/off.
- Gold change is fetched/reported but not used directly in regime formula. Missing sentiment data are effectively treated as zero/neutral in several places; no staleness safety gate exists.
- Gold currently prefers GC=F, a futures proxy, not the actual XAUUSD CFD. This is a material feed mismatch, not an acceptable execution price.

### Sizing/exits and real discrepancies

Fixed 0.01 lots, at most $2 estimated spread-inclusive initial risk, at most two positions on different symbols; Exness equity stop $14. No trailing, breakeven, TP extension or averaging. Actual spread gate in routine: <=3 FX pips, <=$1.50 gold; code risk estimate uses a static 2-pip FX/$0.30 gold allowance. New proposed trades exceeding risk must be skipped, never squeezed into a tighter stop.

Current risk conversion correctly uses USDJPY for JPY cross conversion, USDCAD/USDJPY for their quote currencies. However, actual broker fill, commissions, swap and gaps are not fully captured by proxy risk. Several journal orders' original SL/TP differ from current scanner geometry. Preserve actual history and label historical code versions; do not claim current formulas exactly generated every past fill.

### Learning loop: real but limited

Every close is appended to trade_journal.jsonl; journal_append.py invokes learn.py (routine may invoke it again). learn.py aggregates **all-time** per-play and per-symbol win rate and mean dollar P/L:

- n>=3 & win rate>=60%: adjustment +1.
- Else n>=3 & win rate<=35%: −1.5.
- Else n>=5 & average P/L<0: −1.
- Else zero; bounded to [−2,+2], but actual current branches produce only +1, −1.5, −1, 0.

These weights affect next ranking; they do not learn entries, stop distances, lot size or market models. There is no discovered autonomous model training, parameter search, regime-conditioned learning, exploration algorithm or separate Hermes engine. The Hermes analogy refers to the journal→review→ranking feedback loop. The n=3 positive-win-rate branch can override negative expectancy, and raw-dollar P/L is unsuitable for learning across changed size/accounts. journal_append.py itself has no duplicate-ticket protection; the routine manually checks tickets, and early records lack tickets. open_reasons.json presently holds only the two open positions.

## 2. Performance: verified arithmetic, not a full broker audit

Current journal: **25 closed trades, 15 wins, 10 losses, 60% winners, gross wins $21.05, gross losses $11.00, net +$10.05, profit factor 1.9136**. Journal-write dates are 5–6 November 2026; timestamps are not reliable entry or exit times.

|Playbook|N|Wins|Net P/L|
|---|---:|---:|---:|
|Trend pullback|12|8|+$7.91|
|Breakout|10|5|+$0.31|
|Impulse|3|2|+$1.83|
|Mean reversion|0|0|$0|

Journal-order closed-P/L peak-to-trough drawdown: **$2.85**. This is NOT broker chronological maximum equity drawdown: one batch contains exits written out of actual exit order, and no intratrade equity series is recorded. Largest journal loss $1.50; largest win $2.60. Early 11 trades lack original SL/TP, precise entry/exit and size; later rows include some metadata in free-text notes. Commission/swap completeness, cash flows and entire broker lifetime history were not independently reconciled. Therefore do not publish a whole-account ROI or audited max DD.

Latest saved state: balance $30.10, equity $29.84; NZDUSD sell ticket 151638233 and AUDUSD sell ticket 151687572 still open. State file written 8 November 08:27 Africa/Accra explicitly skipped a live terminal check due to weekend closure. The balance/equity are last-known observations, not a fresh broker read in this audit.

Older proxy research is **negative**, despite recent real-journal gains:
- Paired 436-entry fixed-SL/TP cohort: −$58.43, 36.5% wins, PF 0.81.
- Its $2 risk-admission portfolio: 442 fixed trades, −$52.60, PF 0.83.
- 90-day H1 fixed portfolio: 636 trades, −$66.75, PF 0.85.
- In the paired sample, trailing/breakeven/wider-stop variants did not establish a robust improvement. Some different-entry portfolios differ; do not claim every conceivable trailing method is worse.

Important: backtest_trailing.py still clips stops and uses older risk geometry while current scan_multi.py rejects expensive stops and fixes conversion. Its parity_check now compares against changed source, so its old 'parity passed' result does not validate a rerun/current scanner. It also omitted historical news/sentiment/adaptive weights, used Yahoo proxies and no full margin/account-failure simulation. Keep it as historical research; do not rerun it in place or overwrite Fx TRADER's artifacts.

Conclusion: small positive recent live sample in a strong-dollar period, **not a demonstrated durable edge**. No claim that this will pass Nano is justified.

## 3. Blue Guardian rule ledger (official current pages unless stated)

[Nano]: https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules
[Policy]: https://help.blueguardian.com/en/articles/9661512-prohibited-trading-practices-account-policies
[Platform]: https://help.blueguardian.com/en/articles/9661525-platform-rules
[General]: https://help.blueguardian.com/en/articles/15618204-general-information-rules
[Payout]: https://help.blueguardian.com/en/articles/9660857-how-do-payouts-work
[Terms]: https://blueguardian.com/terms-and-conditions

|Topic|Verified rule and $5K consequence|Source|
|---|---|---|
|Challenge target|10%, i.e. +$500; final review still required.|[Nano]|
|Daily loss|Fixed $200 amount. At reset anchor=max(balance,equity); floor=anchor−$200, not always $4,800. Open gains can lift next day's floor; floating losses do not lower anchor.|[Nano]|
|Reset|Published as a fixed trading-day cycle at 5 PM EST: 22:00 Africa/Accra in literal EST and on 8 November. No explicit official daylight-saving policy found. If firm actually means New York time, summer is 21:00 Africa/Accra. Obtain written confirmation; do not silently assume either annually.|[Nano], [Platform]|
|Trailing loss|$300 below highest closed-balance watermark, initially $4,700. At +$300 closed profit, floor locks at starting $5,000. Track each close, not only end-of-day. Fees/swaps/commissions count; monitor equity against floors conservatively.|[Nano]|
|Withdrawal buffer|After +6%/trailing lock, keep 1% of initial=$50 in account on withdrawal. This is a payout reserve, NOT permission to move the drawdown floor down by $50 or a general extra loss allowance. Payout before +6% is possible if other conditions met.|[Nano]|
|Consistency|**Both challenge and funded**: best profitable day must be strictly <50% of total profit. Equality fails eligibility, not an immediate account breach. At +$500 total, best day must be <$250; otherwise keep trading until total>2×best day. Funded payout button unavailable until met.|[Nano]|
|Minimum days|No evaluation minimum. Funded requires 5 nonconsecutive qualifying days, each at least 0.5% initial=$25. Do not force risky trades just to manufacture days.|[Nano]|
|2-minute minimum|A close under 2 minutes may be flagged as tick scalping. The article supplies **no explicit exception for protective SL, TP, partial close or forced stop-out**. Ask how unavoidable exits are treated; never disable/widen protective stops merely to wait 120 seconds.|[Nano]|
|News|Challenge news allowed, but broad boom/bust risk bans still apply. Funded opening OR closing affected instruments within ±5 minutes of red-folder events and FOMC speeches/statements/events can lose profit. 'Significantly influenced' and attempts to bypass extend review beyond mechanical timestamps. SL/TP-triggered exits are not explicitly exempted.|[Nano], [Terms]|
|Affected instruments|Both currency legs matter. USD/FOMC also affects gold, US indices and listed crypto. Use full official mapping; its CAD/CHF rows have apparent formatting omissions, so obtain corrected map rather than guessing exemptions.|[Nano]|
|Overnight/weekend|Holding permitted on all account types. This is not a guarantee of liquidity, fixed spread or safe gaps; Equity-CFD intentional gap exploitation is separately prohibited.|[Nano], [Terms]|
|EA/VPS|EAs configured to one's own strategy allowed; VPN/VPS allowed but not to bypass group/signal/copy restrictions.|[Nano]|
|Own-account copying|Help allows own Blue Guardian/evaluation/funded/external accounts only; third-party account copying or third-party management/execution prohibited. This does not automatically approve AI-agent operation.|[Nano]|
|Third-party/off-the-shelf strategy|Terms explicitly ban third-party/off-the-shelf/challenge-passing strategies; also prohibit using a different strategy once funded. Custom code or a personalized bot is NOT by itself written clearance. Reconcile permitted EA use with this broad wording before execution.|[Terms]|
|Account ownership|No sharing password or allowing another person access; use legal account-holder identity, original firm-issued trading password (changing it prohibited). Payout recipient/payment/identity mismatch can hard-breach/blacklist.|[Policy], [Terms]|
|Devices/IP|Personal devices only; shared devices/VPS linked to multiple trader accounts prohibited, monitored through CID/device/account associations. No universal numeric IP limit, fixed-IP mandate or country-change allowance found. One prop account on a droplet does not by itself prove compliance. Same-owner external accounts and the shared agent-computer arrangement require clarification.|[Policy], [Nano]|
|Gambling/margin|Margin usage exceeding 80% across running trade(s) classified as gambling; payout denial/profit removal/termination possible. Denominator not explicitly defined in article; conservatively use margin/equity and margin/balance and obtain definition. Separate Terms prohibit excessive single/overlapping/news risk even below80%.|[Policy], [Terms]|
|Lot cap/exposure|No Nano-specific numeric max lots/trade or total-lot cap found in the applicable pages; do NOT import the competition's 'no lot restrictions' statement. MT5 volume_max/volume_limit, leverage, margin, aggregate risk and discretionary Terms still bind. Get numeric cap confirmation.|[Platform], [Policy], [Terms]|
|Leverage/stop-out|1-Step Nano evaluation FX1:50, indices/commodities1:20, crypto1:2. 100% margin level stop-out closes least-profitable running trade. Funded Nano commodity leverage is not separately labeled clearly in the platform table; query actual symbol terms and firm.|[Platform]|
|Commissions|Published FX/commodities $5 per lot, indices/crypto0; varying spreads. Page does not specify per-side versus round-trip. Verify actual deals before cost calibration.|[Platform]|
|HFT/arbitrage|Tick/HFT bots, latency/reverse/hedge arbitrage, demo/feed-error exploitation, delayed-chart trading prohibited. Hedging within one account allowed, between accounts prohibited. No quote-latency exploitation using external signals.|[Policy], [Terms]|
|Martingale/grid|No explicit named blanket martingale or grid ban found in reviewed applicable pages. This is NOT approval: cumulative risk/gambling/cross-account hedging bans apply. Port uses neither; prohibit averaging down and loss-driven size escalation internally.|[Policy], [Terms]|
|Inactivity|One actual trade every30days, counted from account creation even before first trade; evaluation starts at first trade. Account can breach despite 'not started'. Monitoring/sign-in do not count.|[General], [Policy]|
|KYC/country|Age18+; Ghana not on current restricted list. KYC before first funded/instant payout, dashboard Verification via Sumsub; additional live KYC/AML may be requested case-by-case. Funded trader agreement required. This is not a guarantee a particular Ghanaian document will pass.|[General]|
|Payouts|Nano every7days,85% default;100% add-on optional (Samuel's purchased add-on recorded in parent context, not independently rechecked here). Flat positions AND orders, above initial,5days,consistency<50%,no violations. Requests trigger read-only until approval.|[Nano], [Payout]|
|Payout costs/min/max|$100 crypto minimum,$500 Rise minimum; max crypto$1,000/request; above that Rise; **3% processing fee on all payouts even with100% split**. Published processing24business hours, subject to risk review.|[Payout]|
|Refund|Evaluation fee refunded only after4th payout for eligible accounts bought since21Jan2026; hard breach before then=no refund.|[General]|
|Guardian Shield|**Does not apply to Nano**. Do not import Standard/Instant Shield rules or assume automatic closure will protect this account.|[Nano]|
|Reviews/changes|Risk reviews may occur at any stage and detect violations only at payout; Risk Team decisions final/binding per policy. Terms incorporate help/FAQ, allow updates and broad discretion; no dashboard warning is assurance of compliance.|[Policy], [Terms]|
|Legal/conflicting text|Terms one-active-account-per-challenge-level wording conflicts with General's unlimited evaluations. Current Terms educational section mentions live accounts while General explicitly says ALL accounts are simulated. All profiles must be disclosed; abuse/multi-profile circumvention banned. Seek clarification when expanding, not a loophole.|[Terms], [General]|

Coverage: read the complete current Nano, prohibited-practices, platform, general-information, payout and main Terms pages. The prohibited-practices collection lists one consolidated article. The old `/faq` URL returned404; current help centre is the practical rule source. This is a diligent public-source audit, not a claim to have seen unpublished internal policies or Samuel's future signed funded agreement.

## 4. Enforcement in practice: allegations, not independently proven findings

- CFD/Instant Reddit claimant says copy-trading accusation, denied $10K payout and strategy interview; reports unresponsive email/chat/Discord: https://www.reddit.com/r/PropFirmTester/comments/1warx77/blue_guardian_prop_firm_is_a_big_scam/ . Different account model, not a Nano precedent or proof of misconduct.
- Another CFD claimant says payout-review Shield breaches were asserted without auto-close/dashboard warnings and disputes slippage/threshold records: https://www.reddit.com/r/PropFirmTester/comments/1ua4akv/blue_guardian_reached_payout_eligibility_with/ . Nano has no Shield; relevant lesson is retroactive/manual review and need for timestamped equity/deal evidence, not importing its1% limit.
- Futures claimant alleges $12K payout refusal after risk-sizing interview and closed website/Discord tickets: https://www.reddit.com/r/propfirm/comments/1rci5nn/blue_guardian_futures_refuses_to_pay_me_out_12000/ . Futures is a different product; cannot transfer its rulebook to CFD Nano.
- Trustpilot search-visible reviews include alleged third-party/copy/reverse trading denial, interviews, delayed/disabled payout buttons and slower-than-promised processing: https://www.trustpilot.com/review/blueguardian.com . Direct fetch AND public Python fallback returned403, so these remain search-index extracts, not full verified original review records. Both positive and negative reviews exist; no reliable denial rate can be inferred.
- Public device/CID dispute reporting: https://joinprop.com/prop-news/blue-guardian-faces-scrutiny-after-trader-alleges-payout-denied-over-unverified-device-flag/ ; claimant disputes device links and withheld evidence. It does not establish how CID detection actually works.
- Forum example: https://www.forexpeacearmy.com/community/threads/blue-guardian-account-522621-unjust-payout-denial-false-cid-match-on-mt5-mobile-execution.90393/ . Search result alleges mobile-device links; its '44days' versus listed first-trade/date chronology appears inconsistent, so do not rely on its technical theory or timeline as proven.
- Official public Discord invite exists at https://discord.gg/blueguardian . No authenticated Discord connector/history was available; I did not join, post, or claim to read its private reports. References to Discord above are complainants' accounts, not direct verification.

Practical controls: keep independently timestamped bid/ask, equity/margin, reset snapshots, decision reasons, symbol specs, calendar version, fills, stop changes and broker deal IDs; retain exact rule/strategy versions. Samuel must genuinely understand his strategy and sizing and answer identity/risk questions himself—no impersonated interviews. A successful payout elsewhere or a green dashboard does not waive Terms.

## 5. Port specification and risk adaptations

### Preserve versus improve

Preserve all four playbooks, score components, two-slot distinct-symbol limit, original SL/TP geometry, no trailing/BE/TP extension, and journal-driven ranking. Do not narrow universe to EURUSD/GBPUSD or replace it with the discarded generic EMA strategy. Do not copy trades automatically from Exness until own-account copying/AI/Terms conflicts are expressly resolved.

Broker H1/H4 and executable bid/ask replace Yahoo execution proxies; market-regime feeds may remain external, explicitly archived with market-hours/freshness checks. Map symbols from actual MT5 catalogue, not hard-coded suffix assumptions. Gold must use broker XAUUSD, not GC=F for prices/stops/risk. Recompute risk from actual side-specific entry and stop via order_calc_profit and actual contract/volume/tick specifications. Use order_calc_margin with projected portfolio margin after fill, stressed equity and commissions. No silent rounding upward in lots.

Create a parity mode matching legacy partial H1/H4 behavior at observed timestamps, then a separately evaluated completed-H1/H4 variant. Do not call completed bars an identical port; quantify its changed signals first. Resolve gold pip floors in broker price units rather than blindly inheriting0.1.

### Proposed conservative sizing (not approved for execution)

First paper parity baseline remains0.01 lot and <=$2 risk as Fx TRADER. For the Nano adaptation, test a separate fixed-dollar ceiling **$5/trade**, <=$10 aggregate planned stop loss, max2positions, and <=$5 in a highly correlated USD cluster. Risk is a ceiling, not a requirement to increase .01 to spend the budget. Do not scale $2 proportionally from a $20 account to$5K: the actual consumable trailing cushion is only$300.

Proposed daily soft budget **$25 from the official reset anchor**, including floating loss/costs; stop new entries when projected worst-case equity crosses that budget. Keep at least **$100 buffer above both firm equity floors**, and latch a permanent review stop after$75 cumulative drawdown from the strategy's own realized watermark (stricter than firm floor; funding-stage reset only by explicit reviewed procedure). These are proposed paper-tested internal settings, not Blue Guardian rules and not modifications to the current observer's$130 daily stop. No live size increase until separate approval and validation. $12.50/trade would consume4.17% of the entire$300 cushion and should not be assumed safe merely because it is0.25% of notional balance.

Admission uses all open/pending risk, fees/slippage reserve, and stricter of daily/trailing/internal buffers; calculate present equity less ADDITIONAL remaining entry-to-stop deterioration, not full original risk counted twice. Refuse if required min lot exceeds budget; floor volume to broker step and cap at volume_max/volume_limit. Proposed projected margin/equity cap20% under stress, far below80%; exact exposure cap still requires confirmation. Never size up after losses.

Trailing state: record every realized closed-balance watermark net of costs; candidate floor=min(5000,highest_closed_balance−300), never reduced by withdrawals or later losses; reconcile deposits/credits/withdrawals instead of treating them as strategy profit. Daily anchor=max(B,E) at confirmed reset, persisted atomically with broker time and evidence. Missing reset/ambiguous history means no new entries, not invented anchor. Before lock, proposed payouts must also respect existing trailing floor and headroom; after lock, retain$50 reserve and operational buffer.

### Duration/news/consistency safeguards

- Record open time to broker milliseconds where available; no voluntary partial/full close before120seconds. **Do not suppress protective exits**; early SL/TP may still violate interpretation, so explicit firm exception/handling is required before execution. H1 signals do not guarantee a120-second hold.
- Change calendar failures from fail-open to fail-closed. Archive weekly rollover, red-folder and FOMC speech/statement events, both currency legs and affected asset map. Default new-entry block±30min on challenge and funded, but this ALONE is insufficient funded compliance because old trades may close during event windows.
- Funded mode additionally requires a validated policy for upcoming events and outstanding trades: stop new risk before window, flatten eligible positions before the pre-event boundary if consistent with min hold, or use only a firm-approved holding policy. Never cancel SL merely to prevent a news-window close. Profits 'significantly influenced' remain a discretionary risk; obtain definition.
- Daily net profit attributed by firm reset, best day/total strict inequality, separate challenge and payout-period ledgers. A best day of$100 needs total>$200, not exactly$200. Losses can worsen the ratio. Stop adding risk as verified completion approaches; if$5,500 balance is reached but consistency is not met, do not blindly claim passed or automatically take new trades. Require reviewed continuation plan/firm confirmation.
- Inactivity alerts at days20,25,28 since creation/last qualifying trade; no tiny synthetic forced trade just for the timer. Owner decides if no valid setup emerges.

### Learning improvements worth testing, not promises of alpha

Use a private Nano journal and normalized net R after all costs, not merged raw-dollar Exness P/L. Preserve legacy weighting as baseline and compare capped/shrunk expectancy-aware weights only in walk-forward experiments. Minimum sample requirements and uncertainty must prevent n=3 overreaction; win-rate must not override negative average net R. Keep immutable decision-time weight snapshots; update only after a broker-confirmed close, idempotently keyed by account+position/deal IDs. Separate market regimes and distribution drift alerts from automatic parameter changes. No changing strategy between challenge/funded without firm approval; safe learning changes still may count as strategy changes under Terms.

Execution robustness for future phase: account/server allowlist, process lock, Magic/tag namespace, unique signal IDs, reconcile broker deals after any timeout before considering retry, native protective orders verified after fill, no repeated blind submissions, failed quote/calendar/history/account checks block new risk, watchdog/KILL plan with explicit protective-exit semantics, and connection-loss recovery tests. Alerts report real events, not speculative fills.

### Existing observer gaps to address only in a later authorized revision

Its inspected core.py hard-codes22:00 reset, current70% margin cap, daily$130 soft stop, and07:00–17:00 weekday market guard; these are generic infrastructure choices, not inherited Fx TRADER behavior or verified DST/session policy. risk_guard pauses atbalance>=5500 regardless of consistency. It cannot close positions. Retain read-only status; audit and test these assumptions before reusing helpers. Its README not finding off-the-shelf wording in help does NOT remove the explicit prohibition in main Terms.

## 6. Ordered research/implementation work packages (all unexecuted)

Future isolated workspace: `/workspace/bg-fx-port/`; future server candidate path only after approval: `/opt/mt5/bg-fx-port/`. Do not overwrite either Fx TRADER source or existing observer.

### Task1 — permission and frozen baseline
- [ ] Obtain written firm answers on AI-assisted personalized EA and true operator; third-party/off-the-shelf definition; own Exness copying and cross-account hedging; VPS/shared computer/CID policy; duration exceptions; exact reset DST; projected margin denominator; numeric lot limits; funded Nano leverage; fees; news protective exits and 'significantly influenced'; permissible learning updates.
- [ ] Preserve source hashes, source export, rule pages and actual signed/purchase-specific rules locally; no account secrets.
- [ ] Create `source_manifest.json`, `RULES.md`, `legacy/scan_multi.py`, `legacy/decide.py`, `legacy/learn.py` in isolated workspace, with corrected path isolation only. Original files stay unchanged.
- [ ] Confirm broker history and cash flows independently from a sanctioned read-only MT5 API or owner-provided statement. Do not log into/mutate Exness to get around unavailable access.

### Task2 — broker data and exact signal parity
Files: `data_export.py`, `data_contracts.py`, `signals.py`, `tests/test_signal_parity.py`, `data/manifest.json`.
- [ ] Use the existing authenticated MT5 session in read-only mode; verify account<BG_MT5_LOGIN>/server before export.
- [ ] Export **1–2 years of broker H1 history for ALL9 symbols**, with >=200H4 bars warm-up, plus M1/ticks where available to resolve exits and2-minute events. Report actual coverage; never fill missing years with invented bars. H1 alone cannot prove intrabar order or duration compliance.
- [ ] Archive symbol specifications, sessions, bid/ask sample, UTC/server offset, actual spread/commission/swap; perform missing-bar, duplicate, timestamp, OHLC and stale-quote checks.
- [ ] Build fixtures from current scanner math to test threshold equalities, previous20H extreme exclusion, partialH4, RSI/ATR warm-up, all4 playbooks, exact scores, tie-breaking, .25ATR,2-slot rejection, USDJPY/CAD conversion and gold units.
- [ ] Run `python3 -m pytest tests/test_signal_parity.py -v`; require every frozen fixture to pass before performance comparisons.

### Task3 — deterministic Nano rule engine and evidence
Files: `nano_rules.py`, `account_ledger.py`, `calendar_guard.py`, `tests/test_nano_rules.py`, `tests/test_calendar_guard.py`.
- [ ] Define explicit rule state: anchor/time, closed watermark, trail-lock, creation/lasttrade, day profits, payout-cycle profits, positions/pending risk, fees, source versions.
- [ ] Test daily anchor with$5Kbalance/$5.1Kequity→floor$4.9K; $5Kequity/$4.9Kbalance→floor$4.8K. Test closed watermark$5,100→$4,800, $5,300→$5,000locked; subsequent losses/withdrawals cannot lower floor.
- [ ] Test bestday$250,total$500 fails; bestday$249,total$500 passes;5funded days each>=$25; no challenge min-days; withdrawal$50reserve after lock.
- [ ] Test119.999s voluntary close blocked/120s allowed, urgent protective action retained and flagged; news/calendar unavailable/week rollover/DST ambiguity block eligibility; no trades forced by inactivity.
- [ ] Test projected margin and risk after costs, duplicate deals, withdrawals, restart during reset, missing anchor, bad symbol size, stale quotes, spread widening and disconnected history.
- [ ] Run `python3 -m pytest tests/test_nano_rules.py tests/test_calendar_guard.py -v`; all tests must pass. Keep no execution method available.

### Task4 — credible historical replay and independent validation
Files: `backtest.py`, `cost_model.py`, `walkforward.py`, `tests/test_backtest.py`, `reports/broker_backtest.md`, `reports/trades.csv`.
- [ ] Replay exact playbooks/ranking and two-slot portfolio over available1–2years, fixed0.01/$2parity, then separately$5Nano ceiling variant. Recreate actual observed scan timing/partial candles where possible and compare completed-bars candidate separately.
- [ ] Strict point-in-time signals and next executable quote; SL-first ambiguous OHLC plus sensitivity, gap/slippage, spreads/costs, margin, daily/trailing equity paths,2-minute closings, consistency and news removals. H1 proxy-only results must be labeled insufficient for intraminute compliance.
- [ ] Record historical news/sentiment availability. Where unavailable, label technical-only counterfactual; never backfill current sentiment or current final weights into past decisions. Walk-forward learning starts each training window only with prior closed trades.
- [ ] Report N/netR/PF/winrate, costs, portfolio equity-DD, largest loss, worst day, rule breaches, probability/time of reaching$500target before floors via day-block bootstrap, and calibration uncertainty. Include per-symbol/playbook/regime and test-set coverage; include failed regimes, not just winners.
- [ ] Use chronological train/validation/untouched test and cost/slippage stresses; compare frozen legacy learning vs normalized/shrunk alternative as a separate candidate. No exhaustive tuning on holdout.
- [ ] Acceptance requires documented positive out-of-sample net expectancy with uncertainty assessed, no known deterministic rule failures, and adequate data for funded/news/duration claims. If evidence is negative/insufficient, stop at research—do not launch because recent25trades won.

### Task5 — paper shadow and review gate
Files: `paper_observer.py`, `paper_journal.jsonl`, `reports/shadow_validation.md`, `tests/test_restart_reconcile.py`.
- [ ] Run shadow-only after separate approval for deployment; compare every signal to frozen playbook and compliance reasons, actual spread/fill opportunity, cost assumptions and data freshness.
- [ ] Observe multiple market regimes and at least a predeclared meaningful sample; no arbitrary short run presented as statistical proof. Freeze acceptance criteria before observation.
- [ ] Restart/calendar/quote outage and reset-boundary tests must retain all safety latches. Reconcile simulated positions and MT5 account independently; paper P/L is never real-account profit.
- [ ] Review report with Samuel; do not add order_send or enable AutoTrading. A later execution implementation needs separate approved scope, tested fill reconciliation/protection/emergency logic and firm permission. This plan ends before implementation/trading.

## 7. Mandatory no-go items and honest unknowns

1. AI/third-party operator and strategy permission unresolved; owner instruction cannot waive the firm's contract.
2. Under2-minute protective exits/news exits/DST/margin definition/numeric cap/funded Nano leverage need firm answers.
3. Existing journal positive but small and not full audited broker history; exact equity-DD/ROI unavailable.
4. Older backtest negative and not current-code parity; no1–2year broker backtest performed in this task.
5. Live news/sentiment freshness and historical point-in-time datasets missing; present news fail-open must not carry into port.
6. Device/CID and strategy-change rules broad; no assumed 'single prop account means safe' exemption.
7. Trustpilot full page blocked; no direct private Discord evidence; public complaints cannot establish a denial rate or all hidden policies.
8. At all times protective stops/gaps can still exceed estimates; do not trade until unavoidable duration/news cases are expressly handled.

## Source fingerprints at audit

- decide.py `993daefabfce968f7b81eb7c732411bffa9aa0b5120b6ecf60656fa3ccfd93a9`
- scan_multi.py `9d6584f14a8a0e2d8217f29540600f0030a72a54957deb4ced3d8385232f1dda`
- learn.py `39a6f9b8718e2e07178b193179ad2fb5043ad982a3cf7c19efb15226b9fa7330`
- journal_append.py `3ffac81c69e5fe1edbca5bb9f3c0b0f1a079d4b43253ce851615569dc4e915ab`
- trade_journal.jsonl `4595c6ec0076b33a978887545e5aa31a4f2dac060772ff41b116c7d5c24a3958`
- learn_weights.json `f3c63a2181713be395fbe91feb17d47b64b8d0294b8ebca1edd5ed9f4f630bbf`
