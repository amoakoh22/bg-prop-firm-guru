# Can the Blue Guardian bot run on the same Windows PC / IP as Samuel's Exness account?

Researched Mon Nov 16, 2026 (Africa/Accra) from Blue Guardian's own help centre and Terms. Quotes are word for word.

## Verdict
**Probably allowed, with conditions — not explicitly confirmed.** No Blue Guardian page we found forbids running your own Blue Guardian account on the same personal PC/IP as your own account at an outside broker (Exness). The device rule targets devices "linked to **other traders'** accounts", and the Exness account is Samuel's own. The real risk is in **how the two bots trade**, not the shared PC: any opposite/offsetting positions across the two accounts count as prohibited cross-account hedging or arbitrage, and copying is only allowed between accounts he legally owns.

## What is CONFIRMED (official wording)
1. **Devices / IP** — https://help.blueguardian.com/en/articles/18426721-account-rules-ownership-devices-and-fair-use
   > "Only access your account from your own personal devices. Using devices or VPS services that are linked to other traders' accounts is not allowed. We monitor devices, logins and links between accounts, and accounts linked to shared devices may be flagged during a payout review. This can lead to payout disqualification, profit removal, or suspension or closure of the account."
   → Samuel's own PC is a personal device. Fine as long as **no other person's** prop/broker account is ever used on that PC.
2. **Hedging across accounts (any owner, any firm)** — https://help.blueguardian.com/en/articles/9661512-prohibited-trading-practices-account-policies
   > "Hedging between separate accounts, whether they belong to you or to someone else"
   > "Coordinated trading with other people, such as placing identical or opposing trades across different accounts"
   > CFD table: "Hedging within one account — Allowed"; "Hedging across accounts — Not allowed"; CFD not allowed: "Reverse arbitrage, latency arbitrage and hedge arbitrage"
3. **Arbitrage with an outside firm/broker** — https://blueguardian.com/terms-and-conditions
   > "Attempting to arbitrage a challenge account with another account with the Company or any third-party Company, as determined by the Company in its sole and absolute discretion"
   > "This includes, without limitation, hedging across accounts, offsetting positions, exploiting pricing inefficiencies, abusing promotions, or bypassing risk management, trading limits, or payout restrictions."
   > "Front-running of trades placed elsewhere"
4. **Copy trading** — https://help.blueguardian.com/en/articles/16444654-1-step-nano-rules
   > "Copy trading: only between accounts you legally own, including between your own evaluation and funded accounts."
   > "Expert Advisors: allowed, if they're your own setup. VPNs and VPS are allowed, but not to get around copy trading, group trading or signal rules."
5. **EA / third-party strategy** — Terms: "Utilizing any third-party strategy, off-the-shelf strategy or one marketed to pass challenge accounts". Prohibited page (CFD): "Fully automated trading (bots, AI) — HFT, tick scalping and arbitrage bots not allowed". Account rules: "Don't let anyone place or manage trades for you."
6. **Competing prop firms** (only relevant if Exness were a prop firm — it is a broker): Terms: "Traders are prohibited from being a principal, owner or otherwise directly associated with a competing proprietary trading firm".

## What is UNKNOWN (not stated anywhere we found)
- Whether Blue Guardian's device/IP monitoring treats an IP or computer ID that also connects to an *outside broker* account as a "link". No page mentions outside brokers in the device rule.
- Whether trading **the same instrument in the same direction** on Exness and Blue Guardian at the same time (e.g. both bots long EURUSD) is viewed as "identical trades across different accounts". The quoted line is about "coordinated trading with other people"; same-owner same-direction is not addressed except via the copy-trading allowance (own accounts = allowed).
- Whether an AI agent (Antigravity) running Samuel's own code counts as "someone else" managing trades. The CFD wording bans only HFT/tick/arbitrage bots, and EAs that are "your own setup" are allowed; the strategy code is Samuel's own (built for him), not third-party/off-the-shelf.
- Only a written answer from Blue Guardian support would confirm. (Samuel said on Nov 12 not to chase support; this stays a documented open risk.)

## Practical risk and required safeguards
- **Biggest risk: cross-account hedging.** If the Exness bot is short EURUSD/US30/NAS100 (or a closely related instrument such as GBPUSD vs EURUSD, US30 vs US500/NAS100) while Blue Guardian is long, that is offsetting positions across accounts → payout denial/termination at Blue Guardian's discretion. Safeguard: before each BG entry, the BG bot (or the routine) should check the Exness terminal's open positions read-only and **skip any BG trade that would be opposite to an open Exness position in the same or a closely related instrument**. Until that check exists, keep the two bots on **different instruments** or ensure the Exness bot never trades EURUSD, US30, NAS100.
- **Do not copy** Exness signals into BG as-is or vice-versa unless Samuel accepts the "own accounts only" copy rule (allowed) — and never inverted.
- **Separate terminals:** install the Blue Guardian MT5 and the Exness MT5 in different folders; the BG bot must `initialize(path=<BG terminal64.exe>)` and keeps its hard login check (<BG_MT5_LOGIN>@BlueGuardian-Server). Never log the BG account into the Exness terminal or vice-versa.
- **Nobody else** may use that PC for any other trader's prop/broker account (that is the confirmed device rule).
- **Same IP** (home internet) is fine for Samuel's own accounts on the confirmed wording; do not use a shared/commercial VPS or a VPN exit shared with other traders.
- Magic numbers: BG uses 619001/619002; keep Exness magics different so neither bot adopts the other's positions (they are in different terminals anyway).
