# Phase 2 Research Report: BTCUSD Neural Walk-Forward & Blue Guardian $5K Nano Evaluation

**Verdict: `NO-GO`** (3 of 5 gates passed; fails Gate 3 `95% PF CI Low > 1.0` and Gate 5 `Nano pass_rate > bust_rate`).  
**Live trading status:** `C:\BG\bot` and live trading tasks were **not touched**. No standalone strategy was exported.

---

## 1. Executive Summary & GO / NO-GO Verdict

We ran a strict purged chronological walk-forward evaluation across **10 six-month OOS folds (`2022-H1` through `2026-H2`)**, keeping **`2026-H1` and `2026-H2` as an untouched final holdout** during model, horizon, confidence threshold, and risk-budget selection on `2022–2025`.

The top configuration selected strictly on `2022–2025` OOS was **`NeuroBookClassifier`** (`h72_sl20_tp40`: `k_sl=2.0`, `k_tp=4.0`, `horizon=72h`, `threshold=0.65`, `risk=$25/trade`). While its point-estimate Profit Factor is strong (`1.679` baseline, `1.620` at 1.5x cost stress) and M15 intrabar path validation confirms H1 execution fidelity (`97.96%` exit-reason agreement, `0` TP-to-SL flips), **its high-confidence signals occur only ~12 times per year (`N=59` trades over 4.9 years)**. Consequently, its 95% block-bootstrap PF lower bound stays below `1.0` (`0.965`), 2026 holdout produced only `3` trades (`PF=0.950`), and **0% of 180-day Nano challenges reach the `+$500` target (`100%` unresolved)**. Lowering the threshold to `0.60` or `0.55` increases trade count (`169–387` trades) but erodes Profit Factor to `0.96–1.06`.

### Explicit 5-Gate GO / NO-GO Assessment (Selected Strategy)

| Gate | Requirement | Observed Value | Status |
| :--- | :--- | :--- | :---: |
| **Gate 1** | Full OOS Profit Factor $\ge 1.15$ | **`1.679`** (`N=59`, Net `+$352.34` / `+19.65R`) | **PASS** |
| **Gate 2** | 1.5x Cost Stress PF $\ge 1.05$ | **`1.620`** (`N=59`, Net `+$318.00` / `+18.25R`) | **PASS** |
| **Gate 3** | 95% PF CI Lower Bound $> 1.0$ | **`0.965`** (1,000 x 7-day block bootstrap) | **FAIL** |
| **Gate 4** | Positive in $\ge 6/10$ folds | **`6 / 10`** (`2022-H1..H2`, `2024-H1..2025-H2`) | **PASS** |
| **Gate 5** | Nano `pass_rate > bust_rate` | Rolling: **`0.0%` vs `0.0%`** (100% unresolved)<br>Bootstrap: **`0.0%` vs `0.0%`** (100% unresolved) | **FAIL** |

---

## 2. BlueGuardian-Server BTCUSD Specs & 1:2 Margin / Cost Reality Check

Verified directly from [data/specs.json](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/data/specs.json) and [data/data_audit.json](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/data/data_audit.json):

### 2.1 Broker Specifications (`BlueGuardian-Server`)
- **Symbol / Contract:** `BTCUSD`, `contract_size = 1.0`, `point = 0.01`, `digits = 2`
- **Volume constraints:** `volume_min = 0.01`, `volume_step = 0.01`, `volume_max = 50.0` (floored strictly, never rounded up)
- **Effective BTCUSD Leverage = `1:2` (`leverage = 2.0`):** Although account metadata reports `leverage = 20`, live `margin_for_min_lot = $298.63` at `ask = $59,725.50` (`0.01 * 59,725.50 / 2 = $298.6275`), proving **1:2 BTCUSD margin**.
- **2024+ Spread Reality:**
  - Live tick spread: `$66.97` (`0.1122%` at `$59,658.53` bid)
  - 2024+ H1/M15 median spread: `$66.29` (`0.0784%` of price)
  - Pre-2024 MT5 CSV rows are mostly `0` spread (`100%` zeros in 2017–2019, `91.4%` zeros in 2020, `$5.82–$10.54` in 2021–2023).
- **Swap (`swap_mode = 6`):** `swap_long = -15.0`, `swap_short = -15.0`. In MT5, `SYMBOL_SWAP_MODE_INTEREST_OPEN (6)` charges `-15.0%` APR on opening notional (`entry_price * 0.15 / 360` per lot per 22:00 UTC rollover) = **`$25.00/lot/day` at `$60k` BTC** and **`$41.67/lot/day` at `$100k` BTC**.
- **Commission & Slippage modeled:** `$5.00/lot` round-trip commission + `0.0001 * price` (`1 bps`) slippage per side (`~$13–$16/lot` round-trip at `$65k–$80k`).

### 2.2 Historical Cost Calibration Applied Across All Folds
To prevent pre-2024 zero/low-spread MT5 bars from flattering backtests while not over-penalizing `$20k` BTC with `$100k`-era nominal dollar spreads:
- **Pre-2024 bars (`< 2024-01-01`):** `spread = 0.08% * open` (`~$16–$22` at `$20k–$28k` BTC).
- **2024+ bars (`>= 2024-01-01`):** `spread = max(raw_mt5_spread_usd, $66.50)` (floors the `5.5%` zero-spread 2024 rows at `$66.50` while retaining wider real spreads).
- **Data cleaning:** Deduplicated `4` duplicate timestamps in [bg_btcusd_h1.csv](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/data/bg_btcusd_h1.csv) (`74,000 -> 73,996` bars) and `2` in [bg_btcusd_m15.csv](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/data/bg_btcusd_m15.csv) (`100,000 -> 99,998` bars).

### 2.3 The 1:2 Margin Cap vs `0.01` Lot Floor Squeeze
On a `$5,000` Nano account with `< 50%` equity margin cap (`< $2,500`):
- At **`$103,497` BTC (2025 median)**: `0.01` lot requires `$517.50` margin (`10.35%` equity), capping maximum position size at **`0.04` lots** (`$2,070` margin; `0.05` lots breaches `$2,500`).
- **Volume-floor squeeze (`risk = $15`):** On `h72_sl20_tp40` (`2.0 * ATR ≈ $1,175` in 2025), `$15 / ($1,175 + $87)` floors below `0.01` lots -> **`792` signals rejected** (`below_volume_min`) on `hgbc th=0.55`.
- **Margin-cap squeeze (`risk = $35`):** On `h48_sl15_tp30` during calm volatility, `$35` risk sizes `0.05–0.09` lots -> **`1,145` signals rejected** (`margin_cap`) on `hgbc th=0.55`.
- **`$25/trade` risk** sits in the narrow feasible corridor between the `0.01` lot floor and the `50%` 1:2 margin ceiling.

---

## 3. Walk-Forward OOS Model Comparison

All models trained strictly inside each fold on a `26,280`-bar (~3-year) rolling window with `2 * horizon_bars` (`96h` or `144h`) purge+embargo before test fold start, in-fold scalers, `seq_len=24`, max `1` open position, `>=120s` hold, and SL-first bar resolution. Pure-NumPy backend was used for `NeuroBookClassifier` (`torch` is not installed in `.venv`).

### 3.1 Best Configuration per Model (Selected Strictly on 2022–2025 Dev OOS)

| Model | Horizon / Config | Thresh | Risk | All N (10 folds) | Win Rate | Net R | Net PnL ($) | OOS PF | 95% PF CI Low | 1.5x Stress PF | Max DD ($) | Pos Folds | 2026 Holdout N / PF |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **NeuroBook NN** | `h72_sl20_tp40` | `0.65` | `$25` | **59** | **47.5%** | **+19.65** | **+$352.34** | **1.679** | 0.965 | **1.620** | **$107.19** | 6 / 10 | 3 / 0.950 |
| **HGB (`hgbc`)** | `h72_sl20_tp40` | `0.60` | `$35` | 823 | 37.2% | +22.59 | +$593.66 | 1.040 | 0.888 | 0.900 | $1,371.89 | 7 / 10 | 142 / 1.094 |
| **Logistic** *(n=2)* | `h48_sl15_tp30` | `0.60` | `$15` | 2 | 50.0% | -0.48 | -$6.80 | 0.441 | 0.000 | 0.582 | $12.16 | 1 / 10 | 1 / 0.000 |
| **Logistic** *(th=0.55)* | `h48_sl15_tp30` | `0.55` | `$25` | 17 | 52.9% | +7.97 | +$156.19 | 1.982 | 0.873 | 1.338 | $77.52 | 6 / 10 | 5 / 0.493 |

*\*Note: Logistic `th>=0.60` emitted 0–4 trades over 5 years due to conservative probability calibration under `C=0.5` (`devN < 40` across the entire logistic grid).*

### 3.2 Apples-to-Apples Comparison at Selected Setting (`h72_sl20_tp40`, `th=0.65`, `risk=$25`)

| Model | N Trades | Win Rate | Net R | Net PnL ($) | OOS PF | 95% PF CI Low | 1.5x Stress PF | Max DD ($) | Pos Folds |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **NeuroBook NN** | 59 | 47.5% | +19.65 | +$352.34 | **1.679** | 0.965 | **1.620** | $107.19 | 6 / 10 |
| **HGB (`hgbc`)** | 567 | 36.0% | -12.56 | -$357.84 | 0.951 | 0.777 | 0.809 | $993.25 | 5 / 10 |
| **Logistic** | 1 | 0.0% | -1.03 | -$16.74 | 0.000 | 0.000 | 0.000 | $16.74 | 0 / 10 |

### 3.3 Sensitivity Across Thresholds & Horizons (`risk=$25`)

| Horizon | Model | Thresh | Dev N (22–25) | Dev PF | All N (22–26) | OOS PF | 1.5x PF | CI95 Low | 2026 Holdout N / PF |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `h48_sl15_tp30` | `neuro` | `0.55` | 260 | 1.064 | 330 | 0.945 | 0.831 | 0.757 | 70 / 0.588 |
| `h48_sl15_tp30` | `neuro` | `0.60` | 103 | 1.239 | 131 | 0.975 | 0.895 | 0.699 | 28 / 0.317 |
| `h48_sl15_tp30` | `neuro` | `0.65` | 39 | 1.959 | 48 | 1.422 | 1.149 | 0.752 | 9 / **0.244** |
| `h72_sl20_tp40` | `neuro` | `0.55` | 325 | 1.026 | 387 | 0.964 | 0.865 | 0.776 | 62 / 0.679 |
| `h72_sl20_tp40` | `neuro` | `0.60` | 157 | 1.059 | 173 | 1.031 | 0.986 | 0.730 | 16 / 0.799 |
| `h72_sl20_tp40` | `neuro` | `0.65` | 56 | 1.741 | **59** | **1.679** | **1.620** | **0.965** | 3 / 0.950 |
| `h72_sl20_tp40` | `hgbc` | `0.55` | 925 | 0.943 | 1124 | 0.962 | 0.876 | 0.848 | 199 / 1.060 |
| `h72_sl20_tp40` | `hgbc` | `0.60` | 700 | 0.974 | 843 | 0.993 | 0.862 | 0.839 | 143 / 1.101 |

### 3.4 Fold-by-Fold Breakdown (`2022-H1` .. `2026-H2`)

| Fold | Split | NeuroBook (`h72`, `th=0.65`, `$25`)<br>N / WR / Net R / PnL / PF / 1.5x PF | HGB (`h72`, `th=0.60`, `$35`)<br>N / WR / Net R / PnL / PF / 1.5x PF |
| :--- | :---: | :--- | :--- |
| `2022-H1` | Dev | `7` / `57.1%` / `+3.48R` / `+$73.84` / `2.687` / `2.589` | `75` / `36.0%` / `-4.60R` / `-$161.79` / `0.887` / `0.833` |
| `2022-H2` | Dev | `2` / `50.0%` / `+0.78R` / `+$17.34` / `1.747` / `1.829` | `79` / `41.8%` / `+10.75R` / `+$307.13` / `1.213` / `0.896` |
| `2023-H1` | Dev | `1` / `0.0%` / `-1.02R` / `-$21.39` / `0.000` / `0.000` | `110` / `35.5%` / `-0.28R` / `-$11.33` / `0.995` / `0.812` |
| `2023-H2` | Dev | `0` / `0.0%` / `0.00R` / `$0.00` / `0.000` / `0.000` | `89` / `32.6%` / `-13.61R` / `-$402.19` / `0.783` / `0.652` |
| `2024-H1` | Dev | `10` / `50.0%` / `+4.62R` / `+$59.13` / `1.634` / `1.743` | `68` / `35.3%` / `+0.63R` / `+$45.20` / `1.039` / `0.937` |
| `2024-H2` | Dev | `6` / `83.3%` / `+8.77R` / `+$147.53` / `10.199` / `9.939` | `87` / `41.4%` / `+13.10R` / `+$359.89` / `1.263` / `1.126` |
| `2025-H1` | Dev | `4` / `50.0%` / `+0.05R` / `+$15.30` / `1.564` / `1.494` | `83` / `38.6%` / `+7.33R` / `+$203.75` / `1.147` / `1.074` |
| `2025-H2` | Dev | `26` / `38.5%` / `+3.02R` / `+$62.63` / `1.247` / `1.126` | `90` / `36.7%` / `+0.42R` / `+$25.09` / `1.017` / `0.974` |
| **`2026-H1`** | **Holdout** | `3` / `33.3%` / `-0.05R` / `-$2.04` / `0.950` / `0.939` | `81` / `37.0%` / `+3.82R` / `+$133.27` / `1.096` / `0.926` |
| **`2026-H2`** | **Holdout** | `0` / `0.0%` / `0.00R` / `$0.00` / `0.000` / `0.000` | `61` / `37.7%` / `+5.03R` / `+$94.64` / `1.093` / `0.947` |

### 3.5 2024+ M15 Intrabar Path Validation
Re-simulating all 2024+ trades on 15-minute BlueGuardian OHLC bars (`bar_duration=900s`) with identical entry timestamp, SL/TP prices, and lot sizes:
- **NeuroBook (`49` matched trades):** H1 PF = `1.657` (`+$282.54`) vs M15 PF = `1.651` (`+$279.66`), Win Rate identical (`46.94%`), exit-reason agreement = **`97.96%`**, `0` TP-to-SL flips, `0` SL-to-TP flips, `0` `<120s` min-hold violations.
- **HGB (`470` matched trades):** H1 PF = `1.110` vs M15 PF = `1.113`, exit-reason agreement = **`100.0%`**, `0` flips, `0` min-hold violations.

---

## 4. Nano 180-Day Challenge Monte Carlo (`1.0x` and `1.5x` Cost Stress)

| Strategy | MC Method | Cost | Paths | Pass Rate | Bust Rate | Unresolved Rate | Median Days to Pass | Consistency Met Rate | Max DD ($) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **NeuroBook (`h72`, `0.65`, `$25`)** | Rolling-Start | `1.0x` | 56 | **0.0%** | **0.0%** | **100.0%** | `N/A` | 42.9% | $107.19 |
| **NeuroBook (`h72`, `0.65`, `$25`)** | Block-Bootstrap | `1.0x` | 1000 | **0.0%** | **0.0%** | **100.0%** | `N/A` | 23.0% | $176.12 |
| **NeuroBook (`h72`, `0.65`, `$25`)** | Rolling-Start | `1.5x` | 56 | **0.0%** | **0.0%** | **100.0%** | `N/A` | 37.5% | $109.70 |
| **NeuroBook (`h72`, `0.65`, `$25`)** | Block-Bootstrap | `1.5x` | 1000 | **0.0%** | **0.0%** | **100.0%** | `N/A` | 21.0% | $180.54 |
| **HGB (`h72`, `0.60`, `$35`)** | Rolling-Start | `1.0x` | 662 | 14.2% | **50.9%** | 34.9% | 114.5 | 34.0% | $519.89 |
| **HGB (`h72`, `0.60`, `$35`)** | Block-Bootstrap | `1.0x` | 1000 | 17.4% | **60.5%** | 22.1% | 115.5 | 28.6% | $499.10 |
| **HGB (`h72`, `0.60`, `$35`)** | Rolling-Start | `1.5x` | 675 | 0.4% | **63.3%** | 36.3% | 165.0 | 12.2% | $447.44 |
| **HGB (`h72`, `0.60`, `$35`)** | Block-Bootstrap | `1.5x` | 1000 | 7.5% | **77.2%** | 15.3% | 107.0 | 14.3% | $470.65 |

---

## 5. Failure Modes & Concrete Next Research Iterations

1. **Confidence–Frequency Cliff:** `NeuroBookClassifier` achieves `PF = 1.679` only in the extreme tail (`p >= 0.65`, `~12 trades/yr`), where `N=59` is too sparse for `PF CI95_low > 1.0` (`0.965`) and cannot accumulate `+$500` inside a 180-day Nano window at `$25` risk (`100%` unresolved). Lowering the threshold (`0.60`/`0.55`) raises trade count to `169–387` but collapses PF to `0.96–1.06`.
2. **2026 Untouched Holdout Decay:** `h48_sl15_tp30` (`th=0.65`) looked strong on `2022–2025` dev (`PF = 1.959`) yet collapsed to `PF = 0.244` (`N=9`) on `2026`. Even `h72_sl20_tp40` only emitted `3` trades in `2026` (`-$2.04`, `PF = 0.950`), showing weak out-of-sample generalization into the 2026 volatility regime.
3. **3-Class Balanced Cross-Entropy Mismatch:** Training with balanced 3-class cross-entropy optimizes class separation rather than expected post-cost `R`. Probability calibration (temperature/isotonic scaling) or direct expected-R regression / meta-labeling is needed so high-confidence scores track positive expectancy cleanly across `0.55–0.65`.
4. **Structural 1:2 Margin & Cost Drag on BTCUSD:** With `$66.50` spread + `~$15` slippage/comm + `-15%` APR swap (`swap_mode=6`) and a `1:2` leverage ceiling (`0.04` max lots at `$100k` BTC), H1 BTCUSD swing trading pays `~10–15%` of `1R` in friction per trade.

### Recommended Next Research Iterations (Keep Live Bot Untouched)
- **Iteration A — Expected-R Meta-Labeling & Calibration:** Replace raw 3-class softmax thresholding with out-of-fold isotonic/Platt calibration or a two-stage trend-filter + meta-model predicting `E[net_r] > 0.25` to unlock `40–80` trades per 180-day window without losing edge.
- **Iteration B — Richer Cross-Market Features:** Incorporate spot/perp volume & basis features from [data/binance_btcusdt_h1.csv](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/data/binance_btcusdt_h1.csv) (already audited at `0.997` return correlation) and cross-asset volatility/DXY regime features.
- **Iteration C — PyTorch GPU/CPU Deeper Hyperparameter Search:** Install PyTorch in `.venv` so `NeuroBookClassifier` can train wider/deeper causal attention stacks (`d_model=64`, `seq_len=48`) with focal or cost-weighted loss in seconds instead of pure-NumPy (~3 min/fold).
- **Iteration D — Multi-Symbol Nano Allocation:** Because BTCUSD 1:2 margin restricts single-asset sizing and trade frequency, evaluate combining a selective BTCUSD signal with higher-leverage FX/gold signals inside the same `$5K` Nano account budget.

---

## 6. Test & Verification Summary

- Walk-forward results persisted to [results.json](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/results.json) via [train_walkforward.py](file:///C:/Users/KOJO/Downloads/Grok%20Bots/bg-prop-firm-guru/research/btc_nn/train_walkforward.py).
- All existing unit tests in `tests/` (`test_features_leakage.py`, `test_model_neuro.py`, `test_nano_sim.py`) pass (`18 passed`).
