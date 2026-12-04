"""Strictly causal feature engineering, sequence builder, and triple-barrier labeling for H1 BTC OHLCV."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

REQUIRED_OHLCV_COLS: tuple[str, ...] = (
    "time",
    "open",
    "high",
    "low",
    "close",
    "tick_volume",
)


def load_ohlcv(source: str | Path | pd.DataFrame) -> pd.DataFrame:
    """Load and validate an H1 OHLCV DataFrame sorted ascending by UTC time."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        if path.suffix.lower() == ".parquet":
            df = pd.read_parquet(path)
        else:
            df = pd.read_csv(path)
    else:
        df = source.copy()

    missing = [c for c in REQUIRED_OHLCV_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {missing}")

    df = df.copy()
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df = df.sort_values("time", kind="mergesort").reset_index(drop=True)
    for col in ("open", "high", "low", "close", "tick_volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(np.float64)
    return df


def _causal_true_range(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
    """Compute True Range strictly causally (bar 0 uses high[0] - low[0])."""
    n = len(close)
    tr = np.empty(n, dtype=np.float64)
    if n == 0:
        return tr
    tr[0] = high[0] - low[0]
    if n > 1:
        prev_close = close[:-1]
        hl = high[1:] - low[1:]
        hc = np.abs(high[1:] - prev_close)
        lc = np.abs(low[1:] - prev_close)
        tr[1:] = np.maximum(hl, np.maximum(hc, lc))
    return tr


def _causal_wilder_rma(values: np.ndarray, period: int) -> np.ndarray:
    """Compute Wilder RMA strictly forward-recursively so truncating at t is bit-identical."""
    n = len(values)
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0 or period <= 0:
        return out
    alpha = 1.0 / float(period)
    started = False
    valid_count = 0
    acc = 0.0
    for i in range(n):
        v = values[i]
        if np.isnan(v):
            continue
        if not started:
            acc = v
            started = True
            valid_count = 1
        else:
            acc = alpha * v + (1.0 - alpha) * acc
            valid_count += 1
        if valid_count >= period:
            out[i] = acc
    return out


def _causal_ema(values: np.ndarray, span: int, min_periods: int | None = None) -> np.ndarray:
    """Compute standard EMA(adjust=False) strictly forward-recursively."""
    n = len(values)
    req = span if min_periods is None else min_periods
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0 or span <= 0:
        return out
    alpha = 2.0 / float(span + 1)
    started = False
    valid_count = 0
    acc = 0.0
    for i in range(n):
        v = values[i]
        if np.isnan(v):
            continue
        if not started:
            acc = v
            started = True
            valid_count = 1
        else:
            acc = alpha * v + (1.0 - alpha) * acc
            valid_count += 1
        if valid_count >= req:
            out[i] = acc
    return out


def _causal_htf_ema_from_h1(
    timestamps_sec: np.ndarray,
    close: np.ndarray,
    bucket_seconds: int,
    span: int,
    min_periods: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute strictly causal higher-timeframe closed & live partial EMA on H1 bars.

    A higher-timeframe bucket closes only when a bar from a newer bucket arrives,
    updating the closed HTF EMA with the previous bar's close (<= t-1). At bar t,
    the live partial HTF EMA blends close[t] with the closed HTF EMA state.
    This guarantees zero lookahead and bit-identical truncation at any bar t.
    """
    n = len(close)
    req = span if min_periods is None else min_periods
    closed_ema_arr = np.full(n, np.nan, dtype=np.float64)
    live_ema_arr = np.full(n, np.nan, dtype=np.float64)
    if n == 0:
        return closed_ema_arr, live_ema_arr

    buckets = timestamps_sec // int(bucket_seconds)
    alpha = 2.0 / float(span + 1)

    closed_count = 0
    ema_closed = np.nan

    for i in range(n):
        if i > 0 and buckets[i] != buckets[i - 1]:
            prev_c = close[i - 1]
            if not np.isnan(prev_c):
                if closed_count == 0:
                    ema_closed = prev_c
                else:
                    ema_closed = alpha * prev_c + (1.0 - alpha) * ema_closed
                closed_count += 1

        if closed_count >= req:
            closed_ema_arr[i] = ema_closed
            if not np.isnan(close[i]):
                live_ema_arr[i] = alpha * close[i] + (1.0 - alpha) * ema_closed

    return closed_ema_arr, live_ema_arr


def _causal_wilder_rsi(close: np.ndarray, period: int = 14) -> np.ndarray:
    """Compute Wilder RSI(period) strictly causally, returned in [0, 100]."""
    n = len(close)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= 1:
        return out

    gains = np.full(n, np.nan, dtype=np.float64)
    losses = np.full(n, np.nan, dtype=np.float64)
    diff = close[1:] - close[:-1]
    gains[1:] = np.maximum(diff, 0.0)
    losses[1:] = np.maximum(-diff, 0.0)

    avg_gain = _causal_wilder_rma(gains, period)
    avg_loss = _causal_wilder_rma(losses, period)

    for i in range(n):
        ag = avg_gain[i]
        al = avg_loss[i]
        if np.isnan(ag) or np.isnan(al):
            continue
        if ag == 0.0 and al == 0.0:
            out[i] = 50.0
        elif al == 0.0:
            out[i] = 100.0
        else:
            rs = ag / al
            out[i] = 100.0 - (100.0 / (1.0 + rs))
    return out


def _causal_rolling_mean_std(
    values: np.ndarray, window: int, ddof: int = 0
) -> tuple[np.ndarray, np.ndarray]:
    """Compute exact rolling mean and std over [t-window+1 .. t] strictly causally."""
    n = len(values)
    means = np.full(n, np.nan, dtype=np.float64)
    stds = np.full(n, np.nan, dtype=np.float64)
    if n < window or window <= 0:
        return means, stds

    for i in range(window - 1, n):
        win = values[i - window + 1 : i + 1]
        if np.isnan(win).any():
            continue
        m = float(np.mean(win))
        means[i] = m
        stds[i] = float(np.std(win, ddof=ddof))
    return means, stds


def _causal_donchian_pos(
    high: np.ndarray, low: np.ndarray, close: np.ndarray, window: int
) -> np.ndarray:
    """Compute Donchian channel position (close - LL) / (HH - LL) over [t-window+1..t]."""
    n = len(close)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < window or window <= 0:
        return out

    for i in range(window - 1, n):
        h_win = high[i - window + 1 : i + 1]
        l_win = low[i - window + 1 : i + 1]
        c = close[i]
        if np.isnan(h_win).any() or np.isnan(l_win).any() or np.isnan(c):
            continue
        hh = float(np.max(h_win))
        ll = float(np.min(l_win))
        span = hh - ll
        out[i] = (c - ll) / span if span > 1e-12 else 0.5
    return out


def compute_causal_features(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Compute strictly causal H1, H4, and D1 features at every bar close t (using only <= t).

    Returns:
        feat_df: Copy of input df augmented with all feature columns (and causal atr_14).
        feature_cols: Ordered list of model feature column names.
    """
    out = load_ohlcv(df)
    n = len(out)

    open_ = out["open"].to_numpy(dtype=np.float64)
    high = out["high"].to_numpy(dtype=np.float64)
    low = out["low"].to_numpy(dtype=np.float64)
    close = out["close"].to_numpy(dtype=np.float64)
    vol = out["tick_volume"].to_numpy(dtype=np.float64)

    ts_utc = pd.to_datetime(out["time"], utc=True)
    ts_sec = ts_utc.dt.as_unit("s").astype("int64").to_numpy()

    feature_cols: list[str] = []

    def _add(name: str, arr: np.ndarray) -> None:
        out[name] = arr
        feature_cols.append(name)

    def _safe_div(num: np.ndarray, den: np.ndarray, mask: np.ndarray, fallback: float) -> np.ndarray:
        safe_den = np.where(mask, den, 1.0)
        return np.where(mask, num / safe_den, fallback)

    # 1. Multi-horizon log returns (1h, 3h, 6h, 12h, 24h, 72h, 168h)
    safe_close = np.where(close > 0.0, close, np.nan)
    log_close = np.log(safe_close)
    ret_1h = np.full(n, np.nan, dtype=np.float64)
    if n > 1:
        ret_1h[1:] = log_close[1:] - log_close[:-1]

    for h in (1, 3, 6, 12, 24, 72, 168):
        r = np.full(n, np.nan, dtype=np.float64)
        if n > h:
            r[h:] = log_close[h:] - log_close[:-h]
        _add(f"ret_{h}h", r)

    # 2. Realized volatility (12h, 24h, 72h)
    for w in (12, 24, 72):
        _, r_std = _causal_rolling_mean_std(ret_1h, w, ddof=1)
        _add(f"rvol_{w}h", r_std)

    # 3. ATR(14)/close and ATR(14)/ATR(72) regime ratio
    tr = _causal_true_range(high, low, close)
    atr_14 = _causal_wilder_rma(tr, 14)
    atr_72 = _causal_wilder_rma(tr, 72)
    out["atr_14"] = atr_14  # Auxiliary causal scale column (not forced into feature_cols)

    atr_14_norm = _safe_div(atr_14, close, (~np.isnan(atr_14)) & (close > 1e-12), np.nan)
    atr_regime = _safe_div(
        atr_14, atr_72, (~np.isnan(atr_14)) & (~np.isnan(atr_72)) & (atr_72 > 1e-12), np.nan
    )
    _add("atr_14_norm", atr_14_norm)
    _add("atr_14_72_ratio", atr_regime)

    # 4. EMA(20/50/200) normalized distances on H1
    for span in (20, 50, 200):
        ema = _causal_ema(close, span, min_periods=span)
        dist = _safe_div(close - ema, ema, (~np.isnan(ema)) & (ema > 1e-12), np.nan)
        _add(f"ema_{span}_dist", dist)

    # 5. Causal H4 (4h) and D1 (24h) trend and EMA distances
    h4_closed_20, h4_live_20 = _causal_htf_ema_from_h1(ts_sec, close, 4 * 3600, span=20)
    h4_closed_50, _ = _causal_htf_ema_from_h1(ts_sec, close, 4 * 3600, span=50)
    d1_closed_10, _ = _causal_htf_ema_from_h1(ts_sec, close, 24 * 3600, span=10)
    d1_closed_20, d1_live_20 = _causal_htf_ema_from_h1(ts_sec, close, 24 * 3600, span=20)

    h4_dist_20 = _safe_div(
        close - h4_live_20, h4_live_20, (~np.isnan(h4_live_20)) & (h4_live_20 > 1e-12), np.nan
    )
    h4_trend = _safe_div(
        h4_closed_20 - h4_closed_50,
        h4_closed_50,
        (~np.isnan(h4_closed_20)) & (~np.isnan(h4_closed_50)) & (h4_closed_50 > 1e-12),
        np.nan,
    )
    d1_dist_20 = _safe_div(
        close - d1_live_20, d1_live_20, (~np.isnan(d1_live_20)) & (d1_live_20 > 1e-12), np.nan
    )
    d1_trend = _safe_div(
        d1_closed_10 - d1_closed_20,
        d1_closed_20,
        (~np.isnan(d1_closed_10)) & (~np.isnan(d1_closed_20)) & (d1_closed_20 > 1e-12),
        np.nan,
    )
    _add("h4_ema20_dist", h4_dist_20)
    _add("h4_trend_20_50", h4_trend)
    _add("d1_ema20_dist", d1_dist_20)
    _add("d1_trend_10_20", d1_trend)

    # 6. Wilder RSI(14) normalized to [-1, 1]
    rsi_14 = _causal_wilder_rsi(close, 14)
    rsi_14_norm = np.where(~np.isnan(rsi_14), (rsi_14 - 50.0) / 50.0, np.nan)
    _add("rsi_14_norm", rsi_14_norm)

    # 7. Bollinger z-score(20)
    bb_mean, bb_std = _causal_rolling_mean_std(close, 20, ddof=0)
    bb_z = np.where(
        np.isnan(bb_mean) | np.isnan(bb_std),
        np.nan,
        _safe_div(close - bb_mean, bb_std, bb_std > 1e-12, 0.0),
    )
    _add("bb_z_20", bb_z)

    # 8. Donchian position(24, 72)
    _add("donchian_pos_24", _causal_donchian_pos(high, low, close, 24))
    _add("donchian_pos_72", _causal_donchian_pos(high, low, close, 72))

    # 9. Bar range / ATR(14) and signed body ratio
    bar_range = high - low
    bar_range_atr = _safe_div(
        bar_range, atr_14, (~np.isnan(atr_14)) & (atr_14 > 1e-12), np.nan
    )
    body_ratio = np.where(
        np.isnan(bar_range) | np.isnan(close) | np.isnan(open_),
        np.nan,
        _safe_div(close - open_, bar_range, bar_range > 1e-12, 0.0),
    )
    _add("bar_range_atr", bar_range_atr)
    _add("body_ratio", body_ratio)

    # 10. Volume z-score(24)
    vol_mean, vol_std = _causal_rolling_mean_std(vol, 24, ddof=0)
    vol_z_24 = np.where(
        np.isnan(vol_mean) | np.isnan(vol_std),
        np.nan,
        _safe_div(vol - vol_mean, vol_std, vol_std > 1e-12, 0.0),
    )
    _add("vol_z_24", vol_z_24)

    # 11. Cyclical UTC hour and day-of-week encodings
    hour_frac = ts_utc.dt.hour.to_numpy(dtype=np.float64) + (
        ts_utc.dt.minute.to_numpy(dtype=np.float64) / 60.0
    )
    dow = ts_utc.dt.day_of_week.to_numpy(dtype=np.float64)
    _add("hour_sin", np.sin(2.0 * np.pi * hour_frac / 24.0))
    _add("hour_cos", np.cos(2.0 * np.pi * hour_frac / 24.0))
    _add("dow_sin", np.sin(2.0 * np.pi * dow / 7.0))
    _add("dow_cos", np.cos(2.0 * np.pi * dow / 7.0))

    return out, feature_cols


def build_sequences(
    df: pd.DataFrame,
    feature_cols: Iterable[str],
    seq_len: int = 48,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build strictly causal sequence windows [t-seq_len+1 .. t] and tabular snapshots at t.

    Returns:
        X_seq: float32 array of shape (N_valid, seq_len, n_features)
        X_tab: float32 array of shape (N_valid, n_features)
        valid_idx: int64 array of bar indices t included in (X_seq, X_tab)
    """
    cols = list(feature_cols)
    if seq_len <= 0:
        raise ValueError(f"seq_len must be positive, got {seq_len}")

    n_feat = len(cols)
    if len(df) < seq_len or n_feat == 0:
        return (
            np.empty((0, seq_len, n_feat), dtype=np.float32),
            np.empty((0, n_feat), dtype=np.float32),
            np.empty((0,), dtype=np.int64),
        )

    mat = df[cols].to_numpy(dtype=np.float32)
    row_finite = np.isfinite(mat).all(axis=1)

    valid_indices: list[int] = []
    seqs: list[np.ndarray] = []
    tabs: list[np.ndarray] = []

    for t in range(seq_len - 1, len(df)):
        start = t - seq_len + 1
        if row_finite[start : t + 1].all():
            valid_indices.append(t)
            seqs.append(mat[start : t + 1])
            tabs.append(mat[t])

    if not valid_indices:
        return (
            np.empty((0, seq_len, n_feat), dtype=np.float32),
            np.empty((0, n_feat), dtype=np.float32),
            np.empty((0,), dtype=np.int64),
        )

    return (
        np.stack(seqs, axis=0).astype(np.float32, copy=False),
        np.stack(tabs, axis=0).astype(np.float32, copy=False),
        np.asarray(valid_indices, dtype=np.int64),
    )


def _eval_direction_barrier(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    t: int,
    horizon_bars: int,
    entry: float,
    risk: float,
    reward: float,
    cost_r: float,
    is_long: bool,
) -> tuple[int, float, int]:
    """Evaluate single-direction triple barrier strictly over u in [t+1 .. t+horizon_bars].

    SL is checked BEFORE TP on every bar u for conservative resolution.
    Returns (outcome in {-1=SL, 0=timeout, 1=TP}, net_r, exit_offset in 1..horizon_bars).
    """
    sl_price = entry - risk if is_long else entry + risk
    tp_price = entry + reward if is_long else entry - reward
    tp_r = reward / risk

    for offset in range(1, horizon_bars + 1):
        u = t + offset
        if is_long:
            if low[u] <= sl_price:
                return -1, -1.0 - cost_r, offset
            if high[u] >= tp_price:
                return 1, tp_r - cost_r, offset
        else:
            if high[u] >= sl_price:
                return -1, -1.0 - cost_r, offset
            if low[u] <= tp_price:
                return 1, tp_r - cost_r, offset

    last_close = close[t + horizon_bars]
    raw_r = ((last_close - entry) / risk) if is_long else ((entry - last_close) / risk)
    return 0, raw_r - cost_r, horizon_bars


def label_triple_barrier(
    df: pd.DataFrame,
    k_sl: float = 1.5,
    k_tp: float = 2.0,
    horizon_bars: int = 24,
    cost_bps: float = 8.0,
    atr_col: str | None = "atr_14",
) -> pd.DataFrame:
    """Compute triple-barrier labels evaluating SL/TP strictly in t+1..t+horizon_bars.

    SL is checked before TP on every future bar (conservative same-bar ambiguity resolution).
    Label convention: 0 = flat/skip, 1 = long, 2 = short.
    """
    if k_sl <= 0 or k_tp <= 0 or horizon_bars <= 0:
        raise ValueError("k_sl, k_tp, and horizon_bars must be positive.")

    n = len(df)
    high = df["high"].to_numpy(dtype=np.float64)
    low = df["low"].to_numpy(dtype=np.float64)
    close = df["close"].to_numpy(dtype=np.float64)

    if atr_col is not None and atr_col in df.columns:
        atr = df[atr_col].to_numpy(dtype=np.float64)
    else:
        tr = _causal_true_range(high, low, close)
        atr = _causal_wilder_rma(tr, 14)

    labels = np.zeros(n, dtype=np.int64)
    net_r = np.full(n, np.nan, dtype=np.float64)
    net_r_long = np.full(n, np.nan, dtype=np.float64)
    net_r_short = np.full(n, np.nan, dtype=np.float64)
    exit_bar_long = np.full(n, -1, dtype=np.int64)
    exit_bar_short = np.full(n, -1, dtype=np.int64)
    valid = np.zeros(n, dtype=bool)

    cost_frac = float(cost_bps) / 10_000.0
    max_t = n - horizon_bars

    for t in range(max(0, max_t)):
        entry = close[t]
        atr_t = atr[t]
        if not np.isfinite(entry) or entry <= 0.0 or not np.isfinite(atr_t) or atr_t <= 1e-12:
            continue

        fut_slice = slice(t + 1, t + horizon_bars + 1)
        if not (
            np.isfinite(high[fut_slice]).all()
            and np.isfinite(low[fut_slice]).all()
            and np.isfinite(close[fut_slice]).all()
        ):
            continue

        risk = k_sl * atr_t
        reward = k_tp * atr_t
        cost_r = (entry * cost_frac) / risk

        l_out, l_net_r, l_off = _eval_direction_barrier(
            high, low, close, t, horizon_bars, entry, risk, reward, cost_r, is_long=True
        )
        s_out, s_net_r, s_off = _eval_direction_barrier(
            high, low, close, t, horizon_bars, entry, risk, reward, cost_r, is_long=False
        )

        valid[t] = True
        net_r_long[t] = l_net_r
        net_r_short[t] = s_net_r
        exit_bar_long[t] = l_off
        exit_bar_short[t] = s_off

        long_win = l_out == 1 and l_net_r > 0.0
        short_win = s_out == 1 and s_net_r > 0.0

        if long_win and not short_win:
            labels[t] = 1
            net_r[t] = l_net_r
        elif short_win and not long_win:
            labels[t] = 2
            net_r[t] = s_net_r
        elif long_win and short_win:
            if l_off < s_off or (l_off == s_off and l_net_r > s_net_r):
                labels[t] = 1
                net_r[t] = l_net_r
            elif s_off < l_off or (s_off == l_off and s_net_r > l_net_r):
                labels[t] = 2
                net_r[t] = s_net_r
            else:
                labels[t] = 0
                net_r[t] = 0.0
        else:
            labels[t] = 0
            net_r[t] = 0.0

    return pd.DataFrame(
        {
            "label": labels,
            "net_r": net_r,
            "net_r_long": net_r_long,
            "net_r_short": net_r_short,
            "exit_bar_long": exit_bar_long,
            "exit_bar_short": exit_bar_short,
            "valid": valid,
        },
        index=df.index,
    )
