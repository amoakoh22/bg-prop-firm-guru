"""Purged chronological walk-forward training and Nano Challenge evaluation for BTCUSD.

Evaluates NeuroBookClassifier (CausalConv1d + CausalMHA + Residual MLP) against
HistGradientBoosting and LogisticRegression baselines across 10 six-month OOS folds
(2022-H1 .. 2026-H2), with 2026 kept as an untouched final holdout for threshold/model
selection. Enforces 2024+ BlueGuardian-Server BTCUSD cost calibration across all folds.
"""

from __future__ import annotations

import os

# Keep BLAS single-threaded per worker when parallelizing folds
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import concurrent.futures
import json
import math
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from features import build_sequences, compute_causal_features, label_triple_barrier
from model_neuro import NeuroBookClassifier, TabularBaselineModel
from nano_sim import (
    DEFAULT_RULES,
    OHLCBars,
    SymbolSpec,
    accra_day_ordinal,
    run_block_bootstrap_mc,
    run_rolling_start_mc,
    simulate_trade,
    _bootstrap_pf_ci95_low,
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
H1_PATH = DATA_DIR / "bg_btcusd_h1.csv"
M15_PATH = DATA_DIR / "bg_btcusd_m15.csv"
SPECS_PATH = DATA_DIR / "specs.json"
AUDIT_PATH = DATA_DIR / "data_audit.json"
RESULTS_PATH = BASE_DIR / "results.json"

# Walk-forward configuration
SEQ_LEN = 24
MAX_TRAIN_BARS = 26280  # ~3 years of H1 bars (post-2019 liquid era)
LABEL_COST_BPS = 15.0  # ~8 bps spread + 2 bps slip + 0.7 bps comm + ~4 bps swap

# Broker & cost calibration (2024+ BlueGuardian-Server BTCUSD)
POINT_VALUE = 0.01
SPREAD_2024_FLOOR_USD = 66.50
SPREAD_SCALED_PCT = 0.0008  # 0.08% (2024+ median = 0.0784%)
SLIPPAGE_PCT = 0.0001  # 1 bps per side (~$6.5-$8 at $65k-$80k)
COMMISSION_PER_LOT = 5.0
SWAP_ANNUAL_PCT = 15.0  # swap_long=-15.0, swap_short=-15.0, swap_mode=6 (open notional APR)
BASELINE_EQUITY = 5000.0

THRESHOLDS = [0.55, 0.60, 0.65]
RISK_BUDGETS = [15.0, 25.0, 35.0]
MODELS = ["neuro", "hgbc", "logistic"]

HORIZON_CONFIGS: List[Dict[str, Any]] = [
    {"name": "h48_sl15_tp30", "k_sl": 1.5, "k_tp": 3.0, "horizon_bars": 48},
    {"name": "h72_sl20_tp40", "k_sl": 2.0, "k_tp": 4.0, "horizon_bars": 72},
]

FOLDS: List[Tuple[str, str, str, bool]] = [
    ("2022-H1", "2022-01-01 00:00:00", "2022-07-01 00:00:00", False),
    ("2022-H2", "2022-07-01 00:00:00", "2023-01-01 00:00:00", False),
    ("2023-H1", "2023-01-01 00:00:00", "2023-07-01 00:00:00", False),
    ("2023-H2", "2023-07-01 00:00:00", "2024-01-01 00:00:00", False),
    ("2024-H1", "2024-01-01 00:00:00", "2024-07-01 00:00:00", False),
    ("2024-H2", "2024-07-01 00:00:00", "2025-01-01 00:00:00", False),
    ("2025-H1", "2025-01-01 00:00:00", "2025-07-01 00:00:00", False),
    ("2025-H2", "2025-07-01 00:00:00", "2026-01-01 00:00:00", False),
    ("2026-H1", "2026-01-01 00:00:00", "2026-07-01 00:00:00", True),
    ("2026-H2", "2026-07-01 00:00:00", "2027-01-01 00:00:00", True),
]


def _utc_epoch(iso_str: str) -> float:
    return pd.Timestamp(iso_str, tz="UTC").timestamp()


def load_dedup_ohlcv(path: Path) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Load CSV, parse UTC timestamps, deduplicate (keep='last'), and sort ascending."""
    raw = pd.read_csv(path)
    n_raw = len(raw)
    raw["time"] = pd.to_datetime(raw["time"], utc=True)
    raw = raw.sort_values("time", kind="mergesort")
    n_dups = int(raw["time"].duplicated().sum())
    df = raw.drop_duplicates(subset=["time"], keep="last").reset_index(drop=True)
    for col in ("open", "high", "low", "close", "tick_volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(np.float64)
    if "spread" in df.columns:
        df["spread"] = pd.to_numeric(df["spread"], errors="coerce").fillna(0.0).astype(np.float64)
    else:
        df["spread"] = 0.0
    return df, {"raw_rows": n_raw, "duplicates_removed": n_dups, "clean_rows": len(df)}


def build_calibrated_bars(df: pd.DataFrame) -> OHLCBars:
    """Build OHLCBars with 2024+ BlueGuardian spread calibration applied across all eras.

    - Pre-2024: scaled 0.08% of bar open (avoids zero-spread MT5 bias AND avoids
      over-penalizing $20k BTC with $100k-era nominal $66.50 spread).
    - 2024+: max(bar_spread_usd, $66.50) so zero-spread 2024 rows are floored at $66.50
      while preserving wider real MT5 spreads.
    """
    ts = df["time"].dt.as_unit("s").astype("int64").to_numpy(dtype=np.float64)
    op = df["open"].to_numpy(dtype=np.float64)
    hi = df["high"].to_numpy(dtype=np.float64)
    lo = df["low"].to_numpy(dtype=np.float64)
    cl = df["close"].to_numpy(dtype=np.float64)
    raw_sp_usd = df["spread"].to_numpy(dtype=np.float64) * POINT_VALUE

    cutoff_2024 = _utc_epoch("2024-01-01 00:00:00")
    scaled_sp = SPREAD_SCALED_PCT * op
    sp_2024_plus = np.maximum(raw_sp_usd, SPREAD_2024_FLOOR_USD)
    calibrated_spread = np.where(ts >= cutoff_2024, sp_2024_plus, scaled_sp)
    return OHLCBars(ts=ts, open=op, high=hi, low=lo, close=cl, spread=calibrated_spread)


def make_trade_spec(entry_open: float, entry_spread: Optional[float] = None) -> SymbolSpec:
    """Construct BlueGuardian-Server BTCUSD SymbolSpec at entry notional.

    Uses exact 1:2 leverage, 0.01 min/step, $5/lot commission, 1 bps/side slippage,
    and MT5 swap_mode=6 (-15% APR on open notional / 360 days).
    """
    swap_per_lot = float(entry_open) * (SWAP_ANNUAL_PCT / 100.0) / 360.0
    slip_price = float(entry_open) * SLIPPAGE_PCT
    spread_price = SPREAD_2024_FLOOR_USD if entry_spread is None else float(entry_spread)
    return SymbolSpec(
        symbol="BTCUSD",
        contract_size=1.0,
        leverage=2.0,
        volume_min=0.01,
        volume_step=0.01,
        volume_max=50.0,
        spread_price=spread_price,
        slippage_price=slip_price,
        commission_per_lot=COMMISSION_PER_LOT,
        swap_cost_long_per_lot=swap_per_lot,
        swap_cost_short_per_lot=swap_per_lot,
        spread_mode="bid",
    )


# Globals populated once before worker pool forks / spawns
_GLOBAL_DATA: Dict[str, Any] = {}


def _init_worker(
    X_seq: np.ndarray,
    X_tab: np.ndarray,
    valid_idx: np.ndarray,
    bar_ts: np.ndarray,
) -> None:
    _GLOBAL_DATA["X_seq"] = X_seq
    _GLOBAL_DATA["X_tab"] = X_tab
    _GLOBAL_DATA["valid_idx"] = valid_idx
    _GLOBAL_DATA["bar_ts"] = bar_ts


def _train_predict_task(task: Dict[str, Any]) -> Dict[str, Any]:
    """Train one (horizon, fold, model) unit strictly inside its purged train window."""
    t0 = time.perf_counter()
    X_seq = _GLOBAL_DATA["X_seq"]
    X_tab = _GLOBAL_DATA["X_tab"]
    valid_idx = _GLOBAL_DATA["valid_idx"]
    bar_ts = _GLOBAL_DATA["bar_ts"]

    y_all: np.ndarray = task["y_all"]
    lbl_valid_all: np.ndarray = task["lbl_valid_all"]
    horizon_bars: int = task["horizon_bars"]
    fold_name: str = task["fold_name"]
    start_ts: float = task["start_ts"]
    end_ts: float = task["end_ts"]
    model_name: str = task["model_name"]
    seed: int = task["seed"]

    # Locate first bar >= fold start
    test_start_bar = int(np.searchsorted(bar_ts, start_ts, side="left"))
    # Strict purge (horizon_bars) + embargo (horizon_bars) between train decision bar and test_start_bar
    max_train_bar = test_start_bar - 1 - 2 * horizon_bars

    sample_bars = valid_idx
    sample_ts = bar_ts[sample_bars]

    train_mask = (sample_bars <= max_train_bar) & lbl_valid_all[sample_bars]
    train_pos = np.where(train_mask)[0]
    if len(train_pos) > MAX_TRAIN_BARS:
        train_pos = train_pos[-MAX_TRAIN_BARS:]

    # Test samples: strictly inside [start_ts, end_ts) and with t + 1 < len(bar_ts) for entry
    test_mask = (sample_ts >= start_ts) & (sample_ts < end_ts) & (sample_bars + 1 < len(bar_ts))
    test_pos = np.where(test_mask)[0]

    X_seq_tr = X_seq[train_pos]
    X_tab_tr = X_tab[train_pos]
    y_tr = y_all[sample_bars[train_pos]]

    X_seq_te = X_seq[test_pos]
    X_tab_te = X_tab[test_pos]
    test_bars = sample_bars[test_pos]

    classes = np.array([0, 1, 2], dtype=np.int64)
    if model_name == "neuro":
        clf = NeuroBookClassifier(
            d_model=24,
            n_heads=4,
            dropout=0.2,
            lr=2e-3,
            weight_decay=1e-2,
            max_epochs=15,
            batch_size=256,
            patience=4,
            val_frac=0.15,
            use_class_weights=True,
            backend="auto",
            seed=seed,
        )
        clf.fit(X_seq_tr, X_tab_tr, y_tr, classes=classes)
        probs = clf.predict_proba(X_seq_te, X_tab_te)
        extra = {
            "backend": clf.active_backend_,
            "epochs_run": len(clf.history_["train_loss"]),
            "best_val_loss": float(min(clf.history_["val_loss"])) if clf.history_["val_loss"] else None,
        }
    elif model_name == "hgbc":
        clf = TabularBaselineModel(
            model_type="hgbc",
            use_seq_summary=False,
            max_iter=250,
            learning_rate=0.05,
            max_depth=5,
            l2_regularization=1.0,
            seed=seed,
        )
        clf.fit(X_seq_tr, X_tab_tr, y_tr, classes=classes)
        probs = clf.predict_proba(X_seq_te, X_tab_te)
        extra = {"backend": "sklearn_hgbc"}
    elif model_name == "logistic":
        clf = TabularBaselineModel(
            model_type="logistic",
            use_seq_summary=False,
            C=0.5,
            seed=seed,
        )
        clf.fit(X_seq_tr, X_tab_tr, y_tr, classes=classes)
        probs = clf.predict_proba(X_seq_te, X_tab_te)
        extra = {"backend": "sklearn_logistic"}
    else:
        raise ValueError(f"Unknown model_name: {model_name}")

    elapsed = time.perf_counter() - t0
    counts = np.bincount(y_tr, minlength=3).tolist()
    print(
        f"  [{task['horizon_name']}] {fold_name} {model_name:8s}: "
        f"tr={len(train_pos)} te={len(test_pos)} counts={counts} dt={elapsed:.1f}s",
        flush=True,
    )
    return {
        "horizon_name": task["horizon_name"],
        "fold_name": fold_name,
        "model_name": model_name,
        "test_bars": test_bars,
        "probs": probs,
        "n_train": int(len(train_pos)),
        "n_test": int(len(test_pos)),
        "train_bar_end": int(sample_bars[train_pos[-1]]) if len(train_pos) > 0 else -1,
        "test_bar_start": int(test_bars[0]) if len(test_bars) > 0 else -1,
        "elapsed_s": round(elapsed, 2),
        **extra,
    }


def simulate_oos_trades(
    fold_preds: List[Dict[str, Any]],
    bars_h1: OHLCBars,
    atr_14: np.ndarray,
    k_sl: float,
    k_tp: float,
    horizon_bars: int,
    threshold: float,
    risk_usd: float,
    cost_mult: float,
    bars_m15: Optional[OHLCBars] = None,
) -> Dict[str, Any]:
    """Simulate chronological OOS trades enforcing max 1 open position, >=120s hold, 1:2 margin cap."""
    trades: List[Dict[str, Any]] = []
    m15_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    rejects: Dict[str, int] = {"margin_cap": 0, "below_volume_min": 0, "other": 0}
    open_until_ts = -1e18

    m15_start_ts = float(bars_m15.ts[0]) if bars_m15 is not None else float("inf")

    for fp in sorted(fold_preds, key=lambda x: x["fold_name"]):
        fold_name = fp["fold_name"]
        test_bars = fp["test_bars"]
        probs = fp["probs"]

        for t, p_row in zip(test_bars, probs):
            t_int = int(t)
            entry_bar = t_int + 1
            if entry_bar >= len(bars_h1.ts):
                continue
            entry_ts = float(bars_h1.ts[entry_bar])
            # Max 1 open BTCUSD position at a time
            if entry_ts < open_until_ts:
                continue

            p_long = float(p_row[1])
            p_short = float(p_row[2])
            if p_long >= p_short:
                side = 1
                conf = p_long
            else:
                side = -1
                conf = p_short

            if conf < threshold:
                continue

            atr_t = float(atr_14[t_int])
            if not math.isfinite(atr_t) or atr_t <= 1e-12:
                continue

            sl_dist = k_sl * atr_t
            tp_dist = k_tp * atr_t
            entry_open = float(bars_h1.open[entry_bar])
            entry_spread = float(bars_h1.spread[entry_bar]) if bars_h1.spread is not None else None
            spec = make_trade_spec(entry_open, entry_spread)

            sim = simulate_trade(
                bars_h1,
                entry_ts=entry_ts,
                side=side,
                sl_dist=sl_dist,
                tp_dist=tp_dist,
                risk_usd=risk_usd,
                max_bars=horizon_bars,
                spec=spec,
                cost_mult=cost_mult,
                equity=BASELINE_EQUITY,
                current_margin=0.0,
                rules=DEFAULT_RULES,
                bar_duration_seconds=3600.0,
            )

            if not sim.accepted:
                if sim.reject_reason in rejects:
                    rejects[sim.reject_reason] += 1
                else:
                    rejects["other"] += 1
                continue

            open_until_ts = sim.exit_ts
            t_dict = {
                "fold": fold_name,
                "decision_bar": t_int,
                "entry_ts": sim.entry_ts,
                "exit_ts": sim.exit_ts,
                "side": sim.side,
                "lots": sim.lots,
                "entry_price": sim.entry_price,
                "exit_price": sim.exit_price,
                "sl_price": sim.sl_price,
                "tp_price": sim.tp_price,
                "exit_reason": sim.exit_reason,
                "gross_pnl": sim.gross_pnl,
                "commission": sim.commission,
                "swap_cost": sim.swap_cost,
                "net_pnl": sim.net_pnl,
                "r_mult": sim.r_mult,
                "hold_seconds": sim.hold_seconds,
                "min_hold_ok": sim.min_hold_ok,
                "required_margin": sim.required_margin,
                "worst_unrealized_pnl": sim.worst_unrealized_pnl,
                "conf": conf,
            }
            trades.append(t_dict)

            # 2024+ M15 intrabar path validation (exact same entry_ts, sl_price, tp_price, lots)
            if bars_m15 is not None and sim.entry_ts >= m15_start_ts:
                max_exit_ts = sim.entry_ts + horizon_bars * 3600.0
                m15_sim = simulate_trade(
                    bars_m15,
                    entry_ts=sim.entry_ts,
                    side=sim.side,
                    sl_price=sim.sl_price,
                    tp_price=sim.tp_price,
                    lots=sim.lots,
                    max_exit_ts=max_exit_ts,
                    spec=spec,
                    cost_mult=cost_mult,
                    equity=BASELINE_EQUITY,
                    current_margin=0.0,
                    rules=DEFAULT_RULES,
                    bar_duration_seconds=900.0,
                )
                if m15_sim.accepted:
                    m15_pairs.append((
                        t_dict,
                        {
                            "exit_reason": m15_sim.exit_reason,
                            "net_pnl": m15_sim.net_pnl,
                            "r_mult": m15_sim.r_mult,
                            "hold_seconds": m15_sim.hold_seconds,
                            "min_hold_ok": m15_sim.min_hold_ok,
                        },
                    ))

    return {"trades": trades, "rejects": rejects, "m15_pairs": m15_pairs}


def compute_trade_stats(trades: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute core performance metrics, max drawdown, and block-bootstrap 95% PF CI."""
    n = len(trades)
    if n == 0:
        return {
            "n_trades": 0,
            "win_rate": 0.0,
            "net_r": 0.0,
            "net_pnl": 0.0,
            "pf": 0.0,
            "pf_ci95_low": 0.0,
            "max_dd_usd": 0.0,
            "avg_hold_hours": 0.0,
            "min_hold_violations": 0,
            "avg_lots": 0.0,
            "avg_margin_usd": 0.0,
        }

    pnls = [float(t["net_pnl"]) for t in trades]
    rs = [float(t["r_mult"]) for t in trades]
    gains = sum(p for p in pnls if p > 0.0)
    losses = -sum(p for p in pnls if p < 0.0)
    pf = (gains / losses) if losses > 0.0 else (float("inf") if gains > 0.0 else 0.0)

    # Peak-to-trough equity DD across trades
    eq = BASELINE_EQUITY
    peak = BASELINE_EQUITY
    max_dd = 0.0
    for t in trades:
        worst_eq = eq + min(0.0, float(t["worst_unrealized_pnl"]))
        if worst_eq < peak:
            max_dd = max(max_dd, peak - worst_eq)
        eq += float(t["net_pnl"])
        if eq > peak:
            peak = eq
        max_dd = max(max_dd, peak - eq)

    # Calendar Accra day PnL buckets for 7-day block-bootstrap PF CI95 low
    ords = [accra_day_ordinal(float(t["exit_ts"])) for t in trades]
    min_o, max_o = min(ords), max(ords)
    day_pnls: List[List[float]] = [[] for _ in range(max_o - min_o + 1)]
    for t, o in zip(trades, ords):
        day_pnls[o - min_o].append(float(t["net_pnl"]))
    pf_ci95_low = _bootstrap_pf_ci95_low(day_pnls, block_days=7, n_boot=1000, seed=42)

    return {
        "n_trades": n,
        "win_rate": sum(1 for p in pnls if p > 0.0) / n,
        "net_r": float(sum(rs)),
        "net_pnl": float(sum(pnls)),
        "pf": float(pf) if math.isfinite(pf) else 999.0,
        "pf_ci95_low": float(pf_ci95_low) if math.isfinite(pf_ci95_low) else 999.0,
        "max_dd_usd": float(max_dd),
        "avg_hold_hours": float(np.mean([float(t["hold_seconds"]) / 3600.0 for t in trades])),
        "min_hold_violations": sum(1 for t in trades if not t["min_hold_ok"]),
        "avg_lots": float(np.mean([float(t["lots"]) for t in trades])),
        "avg_margin_usd": float(np.mean([float(t["required_margin"]) for t in trades])),
    }


def summarize_m15_validation(pairs: Sequence[Tuple[Dict[str, Any], Dict[str, Any]]]) -> Dict[str, Any]:
    if not pairs:
        return {"n_trades": 0}
    h1_pnls = [p[0]["net_pnl"] for p in pairs]
    m15_pnls = [p[1]["net_pnl"] for p in pairs]

    def _pf(vals: List[float]) -> float:
        g = sum(v for v in vals if v > 0.0)
        l = -sum(v for v in vals if v < 0.0)
        return g / l if l > 0.0 else (999.0 if g > 0.0 else 0.0)

    reason_match = sum(1 for h, m in pairs if h["exit_reason"] == m["exit_reason"])
    tp_to_sl = sum(1 for h, m in pairs if h["exit_reason"] == "tp" and m["exit_reason"] == "sl")
    sl_to_tp = sum(1 for h, m in pairs if h["exit_reason"] == "sl" and m["exit_reason"] == "tp")
    m15_min_hold_violations = sum(1 for _, m in pairs if not m["min_hold_ok"])
    return {
        "n_trades": len(pairs),
        "h1_2024plus_pf": _pf(h1_pnls),
        "m15_2024plus_pf": _pf(m15_pnls),
        "h1_2024plus_net_pnl": float(sum(h1_pnls)),
        "m15_2024plus_net_pnl": float(sum(m15_pnls)),
        "h1_2024plus_win_rate": sum(1 for v in h1_pnls if v > 0) / len(pairs),
        "m15_2024plus_win_rate": sum(1 for v in m15_pnls if v > 0) / len(pairs),
        "exit_reason_agreement_rate": reason_match / len(pairs),
        "tp_to_sl_flips": tp_to_sl,
        "sl_to_tp_flips": sl_to_tp,
        "m15_min_hold_violations": m15_min_hold_violations,
    }


def evaluate_full_combo(
    fold_preds: List[Dict[str, Any]],
    bars_h1: OHLCBars,
    atr_14: np.ndarray,
    k_sl: float,
    k_tp: float,
    horizon_bars: int,
    threshold: float,
    risk_usd: float,
    bars_m15: Optional[OHLCBars] = None,
    run_mc: bool = True,
) -> Dict[str, Any]:
    """Evaluate a (horizon, model, threshold, risk) combination at 1.0x and 1.5x costs."""
    sim_1x = simulate_oos_trades(
        fold_preds, bars_h1, atr_14, k_sl, k_tp, horizon_bars, threshold, risk_usd, 1.0, bars_m15=bars_m15
    )
    sim_15x = simulate_oos_trades(
        fold_preds, bars_h1, atr_14, k_sl, k_tp, horizon_bars, threshold, risk_usd, 1.5, bars_m15=None
    )

    trades_1x = sim_1x["trades"]
    trades_15x = sim_15x["trades"]

    dev_trades_1x = [t for t in trades_1x if not t["fold"].startswith("2026")]
    holdout_trades_1x = [t for t in trades_1x if t["fold"].startswith("2026")]
    dev_trades_15x = [t for t in trades_15x if not t["fold"].startswith("2026")]
    holdout_trades_15x = [t for t in trades_15x if t["fold"].startswith("2026")]

    all_1x_stats = compute_trade_stats(trades_1x)
    all_15x_stats = compute_trade_stats(trades_15x)
    dev_1x_stats = compute_trade_stats(dev_trades_1x)
    dev_15x_stats = compute_trade_stats(dev_trades_15x)
    holdout_1x_stats = compute_trade_stats(holdout_trades_1x)
    holdout_15x_stats = compute_trade_stats(holdout_trades_15x)

    fold_breakdown: List[Dict[str, Any]] = []
    pos_folds_all = 0
    pos_folds_dev = 0
    for fname, _, _, is_holdout in FOLDS:
        f_tr_1x = [t for t in trades_1x if t["fold"] == fname]
        f_tr_15x = [t for t in trades_15x if t["fold"] == fname]
        st_1x = compute_trade_stats(f_tr_1x)
        st_15x = compute_trade_stats(f_tr_15x)
        if st_1x["net_pnl"] > 0.0:
            pos_folds_all += 1
            if not is_holdout:
                pos_folds_dev += 1
        fold_breakdown.append({
            "fold": fname,
            "is_holdout": is_holdout,
            "n_trades": st_1x["n_trades"],
            "win_rate": st_1x["win_rate"],
            "net_r": st_1x["net_r"],
            "net_pnl": st_1x["net_pnl"],
            "pf": st_1x["pf"],
            "max_dd_usd": st_1x["max_dd_usd"],
            "stress_1_5x_pf": st_15x["pf"],
            "stress_1_5x_net_pnl": st_15x["net_pnl"],
        })

    out: Dict[str, Any] = {
        "threshold": threshold,
        "risk_usd": risk_usd,
        "all_1x": all_1x_stats,
        "all_15x": all_15x_stats,
        "dev_2022_2025_1x": dev_1x_stats,
        "dev_2022_2025_15x": dev_15x_stats,
        "holdout_2026_1x": holdout_1x_stats,
        "holdout_2026_15x": holdout_15x_stats,
        "positive_folds_all": pos_folds_all,
        "positive_folds_dev": pos_folds_dev,
        "rejects_1x": sim_1x["rejects"],
        "rejects_15x": sim_15x["rejects"],
        "fold_breakdown": fold_breakdown,
        "m15_validation": summarize_m15_validation(sim_1x["m15_pairs"]),
    }

    if run_mc:
        out["mc_rolling_1x"] = run_rolling_start_mc(trades_1x, strict_min_hold=True, seed=42)
        out["mc_bootstrap_1x"] = run_block_bootstrap_mc(
            trades_1x, n_paths=1000, block_days=7, strict_min_hold=True, seed=42
        )
        out["mc_rolling_15x"] = run_rolling_start_mc(trades_15x, strict_min_hold=True, seed=42)
        out["mc_bootstrap_15x"] = run_block_bootstrap_mc(
            trades_15x, n_paths=1000, block_days=7, strict_min_hold=True, seed=42
        )

    return out


def check_go_nogo(eval_res: Dict[str, Any]) -> Dict[str, Any]:
    """Apply the 5 explicit GO/NO-GO gates strictly on full OOS + Nano MC."""
    all_1x = eval_res["all_1x"]
    all_15x = eval_res["all_15x"]
    pos_folds = eval_res["positive_folds_all"]
    mc_roll = eval_res.get("mc_rolling_1x", {})
    mc_boot = eval_res.get("mc_bootstrap_1x", {})

    gate_1 = all_1x["pf"] >= 1.15 and all_1x["n_trades"] > 0
    gate_2 = all_15x["pf"] >= 1.05 and all_15x["n_trades"] > 0
    gate_3 = all_1x["pf_ci95_low"] > 1.0
    gate_4 = pos_folds >= 6
    gate_5_roll = mc_roll.get("pass_rate", 0.0) > mc_roll.get("bust_rate", 1.0)
    gate_5_boot = mc_boot.get("pass_rate", 0.0) > mc_boot.get("bust_rate", 1.0)
    gate_5 = gate_5_roll and gate_5_boot

    passed_all = bool(gate_1 and gate_2 and gate_3 and gate_4 and gate_5)
    return {
        "verdict": "GO" if passed_all else "NO-GO",
        "gates": {
            "gate_1_oos_pf_ge_1_15": {"passed": gate_1, "value": all_1x["pf"], "threshold": 1.15},
            "gate_2_stress_1_5x_pf_ge_1_05": {"passed": gate_2, "value": all_15x["pf"], "threshold": 1.05},
            "gate_3_pf_ci95_low_gt_1_0": {"passed": gate_3, "value": all_1x["pf_ci95_low"], "threshold": 1.0},
            "gate_4_pos_folds_ge_6_of_10": {"passed": gate_4, "value": pos_folds, "threshold": 6},
            "gate_5_nano_pass_gt_bust": {
                "passed": gate_5,
                "rolling_pass_rate": mc_roll.get("pass_rate", 0.0),
                "rolling_bust_rate": mc_roll.get("bust_rate", 0.0),
                "bootstrap_pass_rate": mc_boot.get("pass_rate", 0.0),
                "bootstrap_bust_rate": mc_boot.get("bust_rate", 0.0),
            },
        },
    }


def main() -> int:
    t_start = time.perf_counter()
    print("[1/5] Loading and deduplicating H1 & M15 BlueGuardian BTCUSD data...", flush=True)
    h1_df, h1_load_info = load_dedup_ohlcv(H1_PATH)
    m15_df, m15_load_info = load_dedup_ohlcv(M15_PATH)
    print(f"  H1:  {h1_load_info}", flush=True)
    print(f"  M15: {m15_load_info}", flush=True)

    bars_h1 = build_calibrated_bars(h1_df)
    bars_m15 = build_calibrated_bars(m15_df)

    print("[2/5] Computing strictly causal features and sequences...", flush=True)
    feat_df, feature_cols = compute_causal_features(h1_df)
    atr_14 = feat_df["atr_14"].to_numpy(dtype=np.float64)
    bar_ts = feat_df["time"].dt.as_unit("s").astype("int64").to_numpy(dtype=np.float64)
    X_seq, X_tab, valid_idx = build_sequences(feat_df, feature_cols, seq_len=SEQ_LEN)
    print(
        f"  Features={len(feature_cols)}, seq_len={SEQ_LEN}, valid_samples={len(valid_idx)} "
        f"(first_valid={feat_df['time'].iloc[int(valid_idx[0])]})",
        flush=True,
    )

    # Precompute triple-barrier labels for each swing horizon config
    horizon_labels: Dict[str, Dict[str, Any]] = {}
    tasks: List[Dict[str, Any]] = []
    for h_cfg in HORIZON_CONFIGS:
        h_name = h_cfg["name"]
        lbl_df = label_triple_barrier(
            feat_df,
            k_sl=h_cfg["k_sl"],
            k_tp=h_cfg["k_tp"],
            horizon_bars=h_cfg["horizon_bars"],
            cost_bps=LABEL_COST_BPS,
            atr_col="atr_14",
        )
        y_all = lbl_df["label"].to_numpy(dtype=np.int64)
        lbl_valid_all = lbl_df["valid"].to_numpy(dtype=bool)
        v_mask = lbl_valid_all
        vc = {int(k): float(v) for k, v in pd.Series(y_all[v_mask]).value_counts(normalize=True).sort_index().items()}
        horizon_labels[h_name] = {
            **h_cfg,
            "valid_count": int(v_mask.sum()),
            "class_dist": vc,
        }
        print(f"  Labels {h_name}: valid={int(v_mask.sum())}, dist={vc}", flush=True)

        for fold_idx, (fold_name, start_iso, end_iso, _) in enumerate(FOLDS):
            start_ts = _utc_epoch(start_iso)
            end_ts = _utc_epoch(end_iso)
            for model_name in MODELS:
                tasks.append({
                    "horizon_name": h_name,
                    "horizon_bars": h_cfg["horizon_bars"],
                    "y_all": y_all,
                    "lbl_valid_all": lbl_valid_all,
                    "fold_name": fold_name,
                    "start_ts": start_ts,
                    "end_ts": end_ts,
                    "model_name": model_name,
                    "seed": 42 + fold_idx * 10,
                })

    model_priority = {"neuro": 0, "hgbc": 1, "logistic": 2}
    tasks.sort(key=lambda t: model_priority[t["model_name"]])
    print(f"[3/5] Running {len(tasks)} purged walk-forward fits across 4 workers...", flush=True)
    results_by_hm: Dict[Tuple[str, str], List[Dict[str, Any]]] = {
        (h["name"], m): [] for h in HORIZON_CONFIGS for m in MODELS
    }
    n_workers = min(4, os.cpu_count() or 1)
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=n_workers,
        initializer=_init_worker,
        initargs=(X_seq, X_tab, valid_idx, bar_ts),
    ) as ex:
        for res in ex.map(_train_predict_task, tasks):
            results_by_hm[(res["horizon_name"], res["model_name"])].append(res)

    print("[4/5] Simulating OOS trades, selecting on 2022-2025 dev only, evaluating 2026 holdout & Nano MC...", flush=True)
    grid_summaries: List[Dict[str, Any]] = []
    dev_candidates: List[Tuple[Tuple[float, float, float], Dict[str, Any]]] = []

    for h_cfg in HORIZON_CONFIGS:
        h_name = h_cfg["name"]
        for model_name in MODELS:
            fold_preds = results_by_hm[(h_name, model_name)]
            for thresh in THRESHOLDS:
                for risk in RISK_BUDGETS:
                    # Run quick trade eval first across whole grid; MC on all combos too or top/all
                    ev = evaluate_full_combo(
                        fold_preds,
                        bars_h1,
                        atr_14,
                        h_cfg["k_sl"],
                        h_cfg["k_tp"],
                        h_cfg["horizon_bars"],
                        thresh,
                        risk,
                        bars_m15=bars_m15,
                        run_mc=False,
                    )
                    entry = {
                        "horizon": h_name,
                        "k_sl": h_cfg["k_sl"],
                        "k_tp": h_cfg["k_tp"],
                        "horizon_bars": h_cfg["horizon_bars"],
                        "model": model_name,
                        "fit_meta": [
                            {
                                "fold": fp["fold_name"],
                                "n_train": fp["n_train"],
                                "n_test": fp["n_test"],
                                "train_bar_end": fp["train_bar_end"],
                                "test_bar_start": fp["test_bar_start"],
                                "elapsed_s": fp["elapsed_s"],
                                "backend": fp.get("backend"),
                            }
                            for fp in sorted(fold_preds, key=lambda x: x["fold_name"])
                        ],
                        **ev,
                    }
                    grid_summaries.append(entry)

                    # Strict 2022-2025 dev selection score (2026 completely untouched!)
                    dev_1x = ev["dev_2022_2025_1x"]
                    dev_15x = ev["dev_2022_2025_15x"]
                    # Require meaningful sample size (>= 40 trades in 4 dev years) to avoid tiny-N noise
                    eligible = dev_1x["n_trades"] >= 40
                    score = (
                        1.0 if eligible else 0.0,
                        min(dev_15x["pf"], 5.0) if dev_1x["n_trades"] > 0 else 0.0,
                        dev_1x["net_r"],
                    )
                    dev_candidates.append((score, entry))

    dev_candidates.sort(key=lambda x: x[0], reverse=True)
    best_dev_entry = dev_candidates[0][1]

    # Run full Nano Monte Carlo on the 2022-2025 selected winner AND on the best combo per model (for fair comparison table)
    best_per_model: Dict[str, Dict[str, Any]] = {}
    for model_name in MODELS:
        m_cands = [x for x in dev_candidates if x[1]["model"] == model_name]
        m_cands.sort(key=lambda x: x[0], reverse=True)
        top = m_cands[0][1]
        full_ev = evaluate_full_combo(
            results_by_hm[(top["horizon"], model_name)],
            bars_h1,
            atr_14,
            top["k_sl"],
            top["k_tp"],
            top["horizon_bars"],
            top["threshold"],
            top["risk_usd"],
            bars_m15=bars_m15,
            run_mc=True,
        )
        full_ev["horizon"] = top["horizon"]
        full_ev["k_sl"] = top["k_sl"]
        full_ev["k_tp"] = top["k_tp"]
        full_ev["horizon_bars"] = top["horizon_bars"]
        full_ev["model"] = model_name
        full_ev["go_nogo"] = check_go_nogo(full_ev)
        best_per_model[model_name] = full_ev

    # Also compute a fixed apples-to-apples comparison at (horizon=selected, threshold=0.55 & 0.60, risk=$25)
    sel_h = best_dev_entry["horizon"]
    sel_t = best_dev_entry["threshold"]
    sel_r = best_dev_entry["risk_usd"]
    apples_to_apples: Dict[str, Dict[str, Any]] = {}
    for model_name in MODELS:
        ev = evaluate_full_combo(
            results_by_hm[(sel_h, model_name)],
            bars_h1,
            atr_14,
            best_dev_entry["k_sl"],
            best_dev_entry["k_tp"],
            best_dev_entry["horizon_bars"],
            sel_t,
            sel_r,
            bars_m15=bars_m15,
            run_mc=True,
        )
        ev["horizon"] = sel_h
        ev["model"] = model_name
        ev["go_nogo"] = check_go_nogo(ev)
        apples_to_apples[model_name] = ev

    overall_selected = best_per_model[best_dev_entry["model"]]

    specs_data = json.loads(SPECS_PATH.read_text(encoding="utf-8"))
    audit_data = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))

    # Strip heavy per-fold fit_meta from grid_summaries for cleaner results.json
    compact_grid = []
    for g in grid_summaries:
        compact_grid.append({
            "horizon": g["horizon"],
            "model": g["model"],
            "threshold": g["threshold"],
            "risk_usd": g["risk_usd"],
            "all_1x": g["all_1x"],
            "all_15x": g["all_15x"],
            "dev_2022_2025_1x": g["dev_2022_2025_1x"],
            "dev_2022_2025_15x": g["dev_2022_2025_15x"],
            "holdout_2026_1x": g["holdout_2026_1x"],
            "holdout_2026_15x": g["holdout_2026_15x"],
            "positive_folds_all": g["positive_folds_all"],
            "positive_folds_dev": g["positive_folds_dev"],
            "rejects_1x": g["rejects_1x"],
        })

    results_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.perf_counter() - t_start, 2),
        "data_loading": {"h1": h1_load_info, "m15": m15_load_info},
        "broker_calibration": {
            "server": specs_data.get("account_summary", {}).get("server"),
            "symbol": specs_data.get("symbol"),
            "contract_size": 1.0,
            "btcusd_leverage": 2.0,
            "margin_for_min_lot_live": specs_data.get("margin_for_min_lot"),
            "volume_min": 0.01,
            "volume_step": 0.01,
            "volume_max": 50.0,
            "spread_2024_plus_floor_usd": SPREAD_2024_FLOOR_USD,
            "spread_pre2024_scaled_pct": SPREAD_SCALED_PCT,
            "audit_median_spread_2024_plus_usd": audit_data.get("alignment", {}).get("median_bg_spread_usd_2024_plus"),
            "audit_median_spread_2024_plus_pct": audit_data.get("alignment", {}).get("median_bg_spread_pct_2024_plus"),
            "slippage_pct_per_side": SLIPPAGE_PCT,
            "commission_per_lot": COMMISSION_PER_LOT,
            "swap_long": -SWAP_ANNUAL_PCT,
            "swap_short": -SWAP_ANNUAL_PCT,
            "swap_mode": 6,
        },
        "walkforward_config": {
            "seq_len": SEQ_LEN,
            "max_train_bars": MAX_TRAIN_BARS,
            "label_cost_bps": LABEL_COST_BPS,
            "n_folds": len(FOLDS),
            "dev_folds": [f[0] for f in FOLDS if not f[3]],
            "holdout_folds": [f[0] for f in FOLDS if f[3]],
            "horizon_labels": horizon_labels,
        },
        "selected_on_dev_2022_2025": {
            "horizon": overall_selected["horizon"],
            "k_sl": overall_selected["k_sl"],
            "k_tp": overall_selected["k_tp"],
            "horizon_bars": overall_selected["horizon_bars"],
            "model": overall_selected["model"],
            "threshold": overall_selected["threshold"],
            "risk_usd": overall_selected["risk_usd"],
            "go_nogo": overall_selected["go_nogo"],
            "all_1x": overall_selected["all_1x"],
            "all_15x": overall_selected["all_15x"],
            "dev_2022_2025_1x": overall_selected["dev_2022_2025_1x"],
            "holdout_2026_1x": overall_selected["holdout_2026_1x"],
            "holdout_2026_15x": overall_selected["holdout_2026_15x"],
            "positive_folds_all": overall_selected["positive_folds_all"],
            "fold_breakdown": overall_selected["fold_breakdown"],
            "mc_rolling_1x": overall_selected["mc_rolling_1x"],
            "mc_bootstrap_1x": overall_selected["mc_bootstrap_1x"],
            "mc_rolling_15x": overall_selected["mc_rolling_15x"],
            "mc_bootstrap_15x": overall_selected["mc_bootstrap_15x"],
            "m15_validation": overall_selected["m15_validation"],
            "rejects_1x": overall_selected["rejects_1x"],
        },
        "best_per_model_dev_selected": best_per_model,
        "apples_to_apples_at_selected_setting": apples_to_apples,
        "grid_summaries": compact_grid,
    }

    print(f"[5/5] Saving results to {RESULTS_PATH}...", flush=True)
    RESULTS_PATH.write_text(json.dumps(results_payload, indent=2), encoding="utf-8")

    verdict = overall_selected["go_nogo"]["verdict"]
    print(
        f"\nDONE in {results_payload['elapsed_seconds']}s | "
        f"Selected (2022-2025 dev): {overall_selected['model']} / {overall_selected['horizon']} / "
        f"th={overall_selected['threshold']} / risk=${overall_selected['risk_usd']} | "
        f"Full OOS PF={overall_selected['all_1x']['pf']:.3f}, "
        f"1.5x PF={overall_selected['all_15x']['pf']:.3f}, "
        f"CI95_low={overall_selected['all_1x']['pf_ci95_low']:.3f}, "
        f"PosFolds={overall_selected['positive_folds_all']}/10, "
        f"Verdict={verdict}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
