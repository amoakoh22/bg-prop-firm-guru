"""Strict causality and leakage tests for features.py."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from features import build_sequences, compute_causal_features, label_triple_barrier


def _make_synthetic_ohlcv(n_bars: int = 900, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    times = pd.date_range("2024-01-01 00:00:00", periods=n_bars, freq="1h", tz="UTC")
    log_rets = rng.normal(loc=0.0001, scale=0.008, size=n_bars)
    close = 40_000.0 * np.exp(np.cumsum(log_rets))
    open_ = np.empty(n_bars, dtype=np.float64)
    open_[0] = 40_000.0
    open_[1:] = close[:-1] * np.exp(rng.normal(0.0, 0.001, size=n_bars - 1))

    spread = np.abs(rng.normal(0.003, 0.002, size=n_bars)) * close
    high = np.maximum(open_, close) + spread
    low = np.minimum(open_, close) - spread * rng.uniform(0.5, 1.5, size=n_bars)
    low = np.maximum(low, 1.0)
    tick_volume = rng.integers(500, 15_000, size=n_bars).astype(np.float64)

    return pd.DataFrame(
        {
            "time": times,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "tick_volume": tick_volume,
        }
    )


def test_truncation_bit_identical_across_all_features() -> None:
    df = _make_synthetic_ohlcv(n_bars=900, seed=7)
    full_df, feature_cols = compute_causal_features(df)

    # Check warmup, H4-boundary, non-boundary, and late bars
    check_indices = [25, 199, 200, 479, 480, 523, 651, 899]
    check_cols = feature_cols + ["atr_14"]

    for t in check_indices:
        trunc_df, trunc_cols = compute_causal_features(df.iloc[: t + 1].copy())
        assert trunc_cols == feature_cols

        full_row = full_df.loc[t, check_cols].to_numpy(dtype=np.float64)
        trunc_row = trunc_df.loc[t, check_cols].to_numpy(dtype=np.float64)

        full_nan = np.isnan(full_row)
        trunc_nan = np.isnan(trunc_row)
        assert np.array_equal(full_nan, trunc_nan), f"NaN mask mismatch at t={t}"

        finite_mask = ~full_nan
        assert finite_mask.any()
        max_diff = float(np.max(np.abs(full_row[finite_mask] - trunc_row[finite_mask])))
        assert max_diff <= 1e-12, f"Leakage/drift at t={t}: max_diff={max_diff}"

    # At late bar t=651 all features must be finite (warmup complete)
    assert full_df.loc[651, feature_cols].notna().all()


def test_future_shock_never_alters_past_features() -> None:
    df = _make_synthetic_ohlcv(n_bars=700, seed=19)
    full_df, feature_cols = compute_causal_features(df)

    t_cut = 540
    shocked = df.copy()
    shocked.loc[t_cut + 1 :, ["open", "high", "low", "close"]] *= 5.0
    shocked.loc[t_cut + 1 :, "tick_volume"] = 0.0

    shocked_df, _ = compute_causal_features(shocked)
    cols = feature_cols + ["atr_14"]

    a = full_df.loc[:t_cut, cols].to_numpy(dtype=np.float64)
    b = shocked_df.loc[:t_cut, cols].to_numpy(dtype=np.float64)

    assert np.array_equal(np.isnan(a), np.isnan(b))
    finite = ~np.isnan(a)
    assert float(np.max(np.abs(a[finite] - b[finite]))) <= 1e-12


def test_build_sequences_causality_and_alignment() -> None:
    df = _make_synthetic_ohlcv(n_bars=700, seed=99)
    feat_df, feature_cols = compute_causal_features(df)
    seq_len = 48

    X_seq, X_tab, valid_idx = build_sequences(feat_df, feature_cols, seq_len=seq_len)
    assert len(valid_idx) > 0
    assert X_seq.shape == (len(valid_idx), seq_len, len(feature_cols))
    assert X_tab.shape == (len(valid_idx), len(feature_cols))
    assert np.isfinite(X_seq).all()
    assert np.isfinite(X_tab).all()

    # Verify exact alignment and truncation equivalence for the last valid index
    t_test = int(valid_idx[-1])
    expected_seq = feat_df[feature_cols].iloc[t_test - seq_len + 1 : t_test + 1].to_numpy(
        dtype=np.float32
    )
    expected_tab = feat_df[feature_cols].iloc[t_test].to_numpy(dtype=np.float32)
    assert np.allclose(X_seq[-1], expected_seq, atol=1e-12, rtol=0.0)
    assert np.allclose(X_tab[-1], expected_tab, atol=1e-12, rtol=0.0)

    trunc_feat, _ = compute_causal_features(df.iloc[: t_test + 1].copy())
    X_seq_t, X_tab_t, valid_t = build_sequences(trunc_feat, feature_cols, seq_len=seq_len)
    assert int(valid_t[-1]) == t_test
    assert np.allclose(X_seq_t[-1], X_seq[-1], atol=1e-12, rtol=0.0)
    assert np.allclose(X_tab_t[-1], X_tab[-1], atol=1e-12, rtol=0.0)


def test_triple_barrier_never_inspects_index_le_t_for_outcome() -> None:
    n = 40
    times = pd.date_range("2024-03-01 00:00:00", periods=n, freq="1h", tz="UTC")
    df = pd.DataFrame(
        {
            "time": times,
            "open": np.full(n, 100.0),
            "high": np.full(n, 100.2),
            "low": np.full(n, 99.8),
            "close": np.full(n, 100.0),
            "tick_volume": np.full(n, 1000.0),
            "atr_14": np.full(n, 1.0),
        }
    )

    t = 10
    horizon = 6
    # Future bars u in [t+1..t+horizon]: long TP (100 + 2.0 = 102.0) hits at t+3 without hitting SL (98.5)
    df.loc[t + 1, ["high", "low", "close"]] = [100.8, 99.5, 100.5]
    df.loc[t + 2, ["high", "low", "close"]] = [101.5, 100.0, 101.2]
    df.loc[t + 3, ["high", "low", "close"]] = [102.5, 101.0, 102.1]

    base_labels = label_triple_barrier(
        df, k_sl=1.5, k_tp=2.0, horizon_bars=horizon, cost_bps=10.0, atr_col="atr_14"
    )
    assert bool(base_labels.loc[t, "valid"]) is True
    assert int(base_labels.loc[t, "label"]) == 1
    assert int(base_labels.loc[t, "exit_bar_long"]) == 3
    assert int(base_labels.loc[t, "exit_bar_short"]) >= 1

    # Spike high/low at bar t itself AND corrupt all bars < t AND > t+horizon:
    # Outcome at t must remain completely invariant (never inspects <= t for SL/TP hits).
    df_mut = df.copy()
    df_mut.loc[t, "high"] = 1e9
    df_mut.loc[t, "low"] = 1e-6
    df_mut.loc[: t - 1, ["open", "high", "low", "close"]] = 50_000.0
    df_mut.loc[t + horizon + 1 :, ["open", "high", "low", "close"]] = 1.0

    mut_labels = label_triple_barrier(
        df_mut, k_sl=1.5, k_tp=2.0, horizon_bars=horizon, cost_bps=10.0, atr_col="atr_14"
    )

    for col in ("label", "net_r", "net_r_long", "net_r_short", "exit_bar_long", "exit_bar_short", "valid"):
        assert mut_labels.loc[t, col] == base_labels.loc[t, col], f"Mismatch in {col}"

    # Tail bars without full horizon must be invalid / label 0
    assert bool(base_labels.loc[n - 1, "valid"]) is False
    assert int(base_labels.loc[n - 1, "label"]) == 0


def test_triple_barrier_sl_first_conservative_resolution() -> None:
    n = 15
    times = pd.date_range("2024-04-01 00:00:00", periods=n, freq="1h", tz="UTC")
    df = pd.DataFrame(
        {
            "time": times,
            "open": np.full(n, 100.0),
            "high": np.full(n, 100.1),
            "low": np.full(n, 99.9),
            "close": np.full(n, 100.0),
            "tick_volume": np.full(n, 1000.0),
            "atr_14": np.full(n, 2.0),
        }
    )

    t = 2
    # k_sl=1.0 -> risk=2.0 (SL long=98, SL short=102)
    # k_tp=2.0 -> reward=4.0 (TP long=104, TP short=96)
    # Bar t+1 breaches BOTH long SL (98) and long TP (104), and short SL (102) & short TP (96)
    df.loc[t + 1, "low"] = 95.0
    df.loc[t + 1, "high"] = 105.0

    cost_bps = 10.0
    res = label_triple_barrier(
        df, k_sl=1.0, k_tp=2.0, horizon_bars=5, cost_bps=cost_bps, atr_col="atr_14"
    )
    expected_cost_r = (100.0 * cost_bps / 10_000.0) / 2.0

    assert int(res.loc[t, "label"]) == 0
    assert np.isclose(res.loc[t, "net_r_long"], -1.0 - expected_cost_r, atol=1e-12)
    assert np.isclose(res.loc[t, "net_r_short"], -1.0 - expected_cost_r, atol=1e-12)
    assert int(res.loc[t, "exit_bar_long"]) == 1
    assert int(res.loc[t, "exit_bar_short"]) == 1
