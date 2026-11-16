# Blue Guardian Nano: novel-strategy search, round 3

Completed 2026-11-08 at about 20:45 Africa/Accra (UTC+0). This was box-only research: no trading and no droplet changes.
Code: /workspace/bg2/s3.py (families A–F), mine.py (data-mining with FDR), meta.py (meta-labelling), hold3.py (hold-out). Logs and outputs: s3.log, mine_sig.csv, trades3.pkl, meta_tr.pkl.
Data: Dukascopy M15, 2018–2026-11, 10 symbols. Splits: train 2018–2022, validation 2023–2024, touch-once hold-out 2025-01 to 2026-11. Costs are the same as round 2 (spread plus $7/lot FX commission), stress is 1.5x, and the Nano simulator is unchanged.
Promotion rule: train PF ≥ 1.05 **and** validation PF ≥ 1.15.
Gates: hold-out PF ≥ 1.15, stress PF ≥ 1.05, ≥ 80 trades, and positive in both 2025 and 2026.

## Verdict
**Nothing survived.** Of about 25 rule configurations, 1,200 data-mined hour×weekday×symbol cells and one meta-labelling model, only two configurations reached the hold-out, and both failed it. **There is no spec to code into /opt/mt5/bot.**

## Results by family (train PF → validation PF)
| # | Family and exact rules | Result |
|---|---|---|
| A | **Lead-lag:** if NAS100's 09:30–09:45 NY bar return is at least k×σ (20-day M15 σ), trade AUDUSD or USDJPY in the same direction (risk-on) from 09:45 to 11:45 NY. Stop 0.4×daily ATR, skip NFP days. k∈{1.5, 2.5} | AUDUSD 0.74–0.80 → 0.53–0.55. USDJPY 0.87–1.01 → 0.79–0.95. **Fail.** |
| B | **Gotobi / Tokyo fix:** long USDJPY from 08:00 to 09:55 JST on days 5/10/15/20/25 and month-end (or every day). Stop 0.3 or 0.6×ATR | Gotobi days 0.90 → 1.05–1.08. All days 0.78 → 0.82–0.83. **Fail:** the move is smaller than the 1.6-pip cost. |
| B | **Turn of month:** long the index at 15:30 NY on the last trading day, exit 15:30 NY on the third trading day. Stop 1.5×ATR, swap charged at 0.015%/night | US500 1.75 → 1.16; NAS 1.40 → 1.47; US30 1.76 → 0.99. Only about 12 trades a year. NAS was promoted, then **hold-out PF 0.70 on 21 trades**. |
| B | **Month-end USD flow (equities up → sell USD):** tested in round 2. Hold-out PF 1.21 on only 66 trades, with Nano busts above passes | **Fail** (trade count) |
| C | **Volatility-conditioned NAS overnight:** long 18:15 → 09:30 NY, Mon–Thu, above SMA200. Condition: 5-day realised vol below 60-day ("compress") or above it ("expand"). Stop k×ATR, k∈{0.5, 1} | Compress: 1.02/1.09 → 1.30/1.33. Expand with k=1: 1.16 → 1.55, promoted. **Hold-out PF 0.87 on 90 trades (2025: 1.66, 2026: 0.51), stress 0.86. Nano at $80 risk: 0% pass, 92% bust.** At $20–40 risk nothing resolves. Daily correlation with the base NAS overnight is 0.59, so it adds little diversification. |
| D | **Data-mining:** mean 1-hour return for every symbol × weekday × NY hour, train only. 1,200 tests, Benjamini-Hochberg FDR at 5%, and the edge must exceed costs | About 30 cells were significant, but nearly all sit at NY hours 16 and 18. That is the **17:00 rollover spread-widening artifact in bid data**: the bid sinks before the rollover and recovers after it. It is not tradeable, because the real ask/bid round trip costs more than the move then. The remaining cells (e.g. XAU Wednesday 16h, EURUSD Friday 07h) do not beat costs in validation. **Fail.** |
| E | **Meta-labelling:** logistic regression (L2) on NAS overnight signals using prior-day return, 5-day return, vol ratio, distance from SMA200 and weekday. Retrained each year (walk-forward), take a signal when p > 0.55 | Train 0.87 → validation 1.21. It is worse than the plain SMA200 filter (1.12 → 1.40). **Fail.** London ORB meta-labelling was not run, because the base ORB itself failed on the earlier data. |
| F | **Extreme 15-minute fade:** if \|bar body\| > z×σ (20-day), fade at the next bar, outside 08:30/10:00/14:00 NY news slots and the 16–17h rollover. Target 0.5×move, stop 1×move, exit after 1 hour. Gold, NAS, US30, US500; z∈{3, 4} | 0.73–0.84 → 0.68–0.99 everywhere. **Fail:** extreme moves continue rather than revert. |

## Hold-out (touched once)
| Candidate | n | PF | Stress PF | PF by year (2025 / 2026) | Nano @$20/$40/$80 pass–bust | Correlation with NAS overnight |
|---|---|---|---|---|---|---|
| Vol-expand NAS overnight (k=1) | 90 | 0.87 | 0.86 | 1.66 / 0.51 | 0–0 / 0–0 / 0–92% | 0.59 |
| NAS turn of month | 21 | 0.70 | 0.68 | 0.44 / 1.10 | 0–0 / 0–0 / 0–33% | 0.04 |

The correlation question is moot: no survivor exists. The turn of month would have been uncorrelated, but it trades too rarely and lost in the hold-out. London ORB trades were not rebuilt on this data, so correlation with ORB was not computed.

## Takeaways
- Cost-and-hold-out filtering keeps killing intraday ideas at retail CFD and FX costs. The only signal that has persisted across all periods is the plain **NAS100 overnight drift above SMA200** (round 2: hold-out PF 1.10). It is real but too thin for the Nano's $200 daily and $300 trailing limits at $20–80 risk.
- The data-mining warning stands: "significant" hour-of-day effects in free bid-only data are mostly spread artifacts.
- Not tested: pre-holiday drift, a separate quarter-end variant, and gold-vs-USD reaction lag. Each would have few trades or overlaps with the families above.
- Recommendation: keep live risk minimal (≤ $25) or stay in dry-run. Do not scale up risk based on any of these strategies.
