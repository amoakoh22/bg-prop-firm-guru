"""Unit tests for Blue Guardian $5K 1-Step Nano BTCUSD simulator."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nano_sim import (  # noqa: E402
    BTCUSD_SPEC,
    NanoAccount,
    OHLCBars,
    SymbolSpec,
    accra_trading_day,
    calc_margin,
    check_consistency,
    floor_volume,
    run_block_bootstrap_mc,
    run_rolling_start_mc,
    simulate_trade,
    size_for_risk,
    trailing_floor,
)


def _utc_ts(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> float:
    return datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc).timestamp()


# ---------------------------------------------------------------------------
# 1. Daily Reset Anchor at 22:00 UTC (Accra)
# ---------------------------------------------------------------------------

def test_daily_reset_anchor_2200_utc_cases() -> None:
    acc = NanoAccount()
    t_before = _utc_ts(2026, 1, 10, 21, 59, 59)
    t_reset = _utc_ts(2026, 1, 10, 22, 0, 0)
    assert accra_trading_day(t_before) == "2026-01-09"
    assert accra_trading_day(t_reset) == "2026-01-10"

    # Case A: $5,000 balance / $5,100 equity -> anchor = $5,100 -> floor $4,900
    acc.balance = 5000.0
    anchor_a = acc.reset_daily_anchor(t_reset, equity=5100.0)
    assert anchor_a == pytest.approx(5100.0)
    assert acc.daily_floor == pytest.approx(4900.0)

    # Case B: $5,000 equity / $4,900 balance -> anchor = $5,000 -> floor $4,800
    acc.balance = 4900.0
    anchor_b = acc.reset_daily_anchor(_utc_ts(2026, 1, 11, 22, 0, 0), equity=5000.0)
    assert anchor_b == pytest.approx(5000.0)
    assert acc.daily_floor == pytest.approx(4800.0)


def test_daily_roll_and_breach_on_2200_boundary() -> None:
    acc = NanoAccount()
    t0 = _utc_ts(2026, 1, 10, 21, 0, 0)
    acc.reset_daily_anchor(t0, equity=5000.0)
    assert acc.current_day == "2026-01-09"

    # Crossing 22:00 UTC rolls to next Accra day and resets anchor
    t1 = _utc_ts(2026, 1, 10, 22, 5, 0)
    rolled = acc.maybe_roll_day(t1, equity=5150.0)
    assert rolled is True
    assert acc.current_day == "2026-01-10"
    assert acc.daily_anchor == pytest.approx(5150.0)
    assert acc.daily_floor == pytest.approx(4950.0)

    # Dropping equity to daily floor busts with daily_loss
    reason = acc.check_breach(4950.0)
    assert reason == "daily_loss"
    assert acc.status == "bust"


# ---------------------------------------------------------------------------
# 2. Trailing Floor ($5,100 -> $4,800; $5,300 -> $5,000 locked permanently)
# ---------------------------------------------------------------------------

def test_trailing_floor_progression_and_permanent_lock() -> None:
    assert trailing_floor(5000.0) == pytest.approx(4700.0)
    assert trailing_floor(5100.0) == pytest.approx(4800.0)
    assert trailing_floor(5300.0) == pytest.approx(5000.0)
    assert trailing_floor(5450.0) == pytest.approx(5000.0)

    acc = NanoAccount()
    d0 = _utc_ts(2026, 2, 1, 22, 0, 0)
    acc.reset_daily_anchor(d0)
    acc.record_closed_trade(d0 + 600, net_pnl=100.0, hold_seconds=300.0)
    assert acc.highest_closed_balance == pytest.approx(5100.0)
    assert acc.trailing_dd_floor == pytest.approx(4800.0)

    d1 = _utc_ts(2026, 2, 2, 22, 0, 0)
    acc.record_closed_trade(d1 + 600, net_pnl=200.0, hold_seconds=300.0)
    assert acc.highest_closed_balance == pytest.approx(5300.0)
    assert acc.trailing_dd_floor == pytest.approx(5000.0)

    # Subsequent losses do NOT lower highest_closed_balance or trailing_dd_floor
    d2 = _utc_ts(2026, 2, 3, 22, 0, 0)
    acc.record_closed_trade(d2 + 600, net_pnl=-150.0, hold_seconds=300.0)
    assert acc.balance == pytest.approx(5150.0)
    assert acc.highest_closed_balance == pytest.approx(5300.0)
    assert acc.trailing_dd_floor == pytest.approx(5000.0)

    # Further loss down to $5,000 triggers permanent trailing floor breach
    d3 = _utc_ts(2026, 2, 4, 22, 0, 0)
    acc.record_closed_trade(d3 + 600, net_pnl=-150.0, hold_seconds=300.0)
    assert acc.status == "bust"
    assert acc.breach_reason == "trailing_dd"


# ---------------------------------------------------------------------------
# 3. Strict < 50% Consistency Rule ($250/$500 fails, $249/$500 passes)
# ---------------------------------------------------------------------------

def test_consistency_strict_inequality() -> None:
    assert check_consistency([250.0, 250.0], total_profit=500.0) is False
    assert check_consistency([249.0, 200.0, 51.0], total_profit=500.0) is True
    assert check_consistency([0.0, -100.0], total_profit=-100.0) is False

    # Account level: $250 + $250 hits $5,500 target but does NOT pass due to strict < 50%
    acc_fail = NanoAccount()
    d0 = _utc_ts(2026, 3, 1, 22, 0, 0)
    d1 = _utc_ts(2026, 3, 2, 22, 0, 0)
    d2 = _utc_ts(2026, 3, 3, 22, 0, 0)
    assert acc_fail.record_closed_trade(d0 + 300, 250.0, hold_seconds=300.0) == "active"
    assert acc_fail.record_closed_trade(d1 + 300, 250.0, hold_seconds=300.0) == "active"
    assert acc_fail.balance == pytest.approx(5500.0)
    assert acc_fail.is_consistent() is False

    # Extra $1 on day 3 drops best_day share to 250/501 < 0.50 -> passes
    assert acc_fail.record_closed_trade(d2 + 300, 1.0, hold_seconds=300.0) == "pass"

    # $249 + $200 + $51 passes immediately at $5,500
    acc_pass = NanoAccount()
    assert acc_pass.record_closed_trade(d0 + 300, 249.0, hold_seconds=300.0) == "active"
    assert acc_pass.record_closed_trade(d1 + 300, 200.0, hold_seconds=300.0) == "active"
    assert acc_pass.record_closed_trade(d2 + 300, 51.0, hold_seconds=300.0) == "pass"
    assert acc_pass.is_consistent() is True
    assert acc_pass.days_to_pass == 3


# ---------------------------------------------------------------------------
# 4. 1:2 Margin Cap Rejection (> 50% equity) & Volume Flooring
# ---------------------------------------------------------------------------

def test_btcusd_1_to_2_margin_rejection_over_50pct_equity() -> None:
    # At BTCUSD = $60,000, 1:2 leverage, contract_size=1.0 -> margin = $30,000 / lot.
    # On $5,000 equity, 50% cap = $2,500 -> max margin < $2,500 (~0.0833 lots).
    # 0.09 lots requires ~$2,700 margin (> 50% of $5,000) -> MUST be rejected.
    t0 = _utc_ts(2026, 4, 1, 10, 0, 0)
    bars = OHLCBars(
        ts=np.array([t0, t0 + 300, t0 + 600], dtype=float),
        open=np.array([60000.0, 60100.0, 60200.0]),
        high=np.array([60200.0, 60300.0, 60400.0]),
        low=np.array([59900.0, 60000.0, 60100.0]),
        close=np.array([60100.0, 60200.0, 60300.0]),
    )

    m_09 = calc_margin(0.09, 60022.0, BTCUSD_SPEC)
    assert m_09 > 0.50 * 5000.0

    rejected = simulate_trade(
        bars,
        entry_ts=t0,
        side="buy",
        sl_price=59500.0,
        tp_price=60500.0,
        lots=0.09,
        equity=5000.0,
        spec=BTCUSD_SPEC,
        cost_mult=1.0,
    )
    assert rejected.accepted is False
    assert rejected.reject_reason == "margin_cap"

    # 0.05 lots requires ~$1,500.55 margin (< 50% of $5,000) -> accepted
    accepted = simulate_trade(
        bars,
        entry_ts=t0,
        side="buy",
        sl_price=59500.0,
        tp_price=60350.0,
        lots=0.05,
        equity=5000.0,
        spec=BTCUSD_SPEC,
        cost_mult=1.0,
    )
    assert accepted.accepted is True
    assert accepted.required_margin < 0.50 * 5000.0


def test_volume_flooring_never_rounds_up() -> None:
    assert floor_volume(0.0099, volume_min=0.01, volume_step=0.01) == 0.0
    assert floor_volume(0.0199, volume_min=0.01, volume_step=0.01) == pytest.approx(0.01)
    assert floor_volume(0.03, volume_min=0.01, volume_step=0.01) == pytest.approx(0.03)
    assert floor_volume(0.029, volume_min=0.01, volume_step=0.01) == pytest.approx(0.02)

    # Risk sizing below volume_min returns 0.0 and trade is rejected (never rounded up to 0.01)
    spec = SymbolSpec(spread_price=20.0, slippage_price=2.0, commission_per_lot=5.0)
    lots = size_for_risk(risk_usd=5.0, stop_distance_price=1000.0, spec=spec)
    assert lots == 0.0

    t0 = _utc_ts(2026, 4, 1, 10, 0, 0)
    bars = OHLCBars(
        ts=np.array([t0, t0 + 300], dtype=float),
        open=np.array([60000.0, 60000.0]),
        high=np.array([60100.0, 60100.0]),
        low=np.array([59900.0, 59900.0]),
        close=np.array([60000.0, 60000.0]),
    )
    res = simulate_trade(
        bars,
        entry_ts=t0,
        side=1,
        sl_price=59000.0,
        tp_price=61000.0,
        risk_usd=5.0,
        spec=spec,
    )
    assert res.accepted is False
    assert res.reject_reason == "below_volume_min"


# ---------------------------------------------------------------------------
# 5. SL-First Resolution on Ambiguous Intrabar OHLC & Min-Hold Flag
# ---------------------------------------------------------------------------

def test_sl_first_when_both_sl_and_tp_inside_same_bar() -> None:
    t0 = _utc_ts(2026, 5, 1, 12, 0, 0)
    t1 = t0 + 300.0
    # Bar 1 contains BOTH SL (59500) and TP (60500) inside [59400, 60600]
    bars = OHLCBars(
        ts=np.array([t0, t1], dtype=float),
        open=np.array([60000.0, 60000.0]),
        high=np.array([60050.0, 60600.0]),
        low=np.array([59950.0, 59400.0]),
        close=np.array([60000.0, 60000.0]),
    )
    spec = SymbolSpec(spread_price=0.0, slippage_price=0.0, commission_per_lot=0.0)

    long_trade = simulate_trade(
        bars,
        entry_ts=t0,
        side="buy",
        sl_price=59500.0,
        tp_price=60500.0,
        lots=0.02,
        spec=spec,
        cost_mult=1.0,
    )
    assert long_trade.accepted is True
    assert long_trade.exit_reason == "sl"
    assert long_trade.exit_price == pytest.approx(59500.0)
    assert long_trade.net_pnl < 0.0
    assert long_trade.hold_seconds == pytest.approx(300.0)
    assert long_trade.min_hold_ok is True
    assert long_trade.under_min_hold is False

    # Short trade on same bar where Ask hits both SL (60500) and TP (59500) -> SL wins
    short_trade = simulate_trade(
        bars,
        entry_ts=t0,
        side="sell",
        sl_price=60500.0,
        tp_price=59500.0,
        lots=0.02,
        spec=spec,
        cost_mult=1.0,
    )
    assert short_trade.accepted is True
    assert short_trade.exit_reason == "sl"
    assert short_trade.exit_price == pytest.approx(60500.0)
    assert short_trade.net_pnl < 0.0


def test_min_hold_120s_flagging() -> None:
    t0 = _utc_ts(2026, 5, 1, 12, 0, 0)
    # 60s bars -> exit on next bar gives 60s hold (< 120s)
    bars = OHLCBars(
        ts=np.array([t0, t0 + 60.0], dtype=float),
        open=np.array([60000.0, 60200.0]),
        high=np.array([60050.0, 60600.0]),
        low=np.array([59950.0, 60150.0]),
        close=np.array([60000.0, 60500.0]),
    )
    spec = SymbolSpec(spread_price=0.0, slippage_price=0.0, commission_per_lot=0.0)
    trade = simulate_trade(
        bars,
        entry_ts=t0,
        side=1,
        sl_price=59500.0,
        tp_price=60500.0,
        lots=0.02,
        spec=spec,
    )
    assert trade.exit_reason == "tp"
    assert trade.hold_seconds == pytest.approx(60.0)
    assert trade.under_min_hold is True
    assert trade.min_hold_ok is False


# ---------------------------------------------------------------------------
# 6. 1.5x Cost Stress Reduces Net P&L vs 1.0x Baseline
# ---------------------------------------------------------------------------

def test_cost_stress_1_5x_reduces_net_pnl() -> None:
    d0_entry = _utc_ts(2026, 6, 1, 20, 0, 0)
    d1_exit = _utc_ts(2026, 6, 2, 23, 0, 0)  # crosses 22:00 UTC rollover -> swap applies
    bars = OHLCBars(
        ts=np.array([d0_entry, d1_exit], dtype=float),
        open=np.array([60000.0, 60400.0]),
        high=np.array([60100.0, 61200.0]),
        low=np.array([59900.0, 60300.0]),
        close=np.array([60050.0, 61000.0]),
    )
    spec = SymbolSpec(
        spread_price=20.0,
        slippage_price=5.0,
        commission_per_lot=5.0,
        swap_cost_long_per_lot=10.0,
    )

    base = simulate_trade(
        bars,
        entry_ts=d0_entry,
        side=1,
        sl_price=59000.0,
        tp_price=61000.0,
        lots=0.05,
        spec=spec,
        cost_mult=1.0,
    )
    stress = simulate_trade(
        bars,
        entry_ts=d0_entry,
        side=1,
        sl_price=59000.0,
        tp_price=61000.0,
        lots=0.05,
        spec=spec,
        cost_mult=1.5,
    )

    assert base.accepted and stress.accepted
    assert stress.commission == pytest.approx(1.5 * base.commission)
    assert stress.swap_cost == pytest.approx(1.5 * base.swap_cost)
    assert stress.net_pnl < base.net_pnl


# ---------------------------------------------------------------------------
# 7. Rolling-Start & Block-Bootstrap 180-Day Monte Carlo
# ---------------------------------------------------------------------------

def test_rolling_start_and_block_bootstrap_mc_metrics() -> None:
    # Build 20 days of deterministic alternating positive trades (+120, -40) per 2-day cycle
    base = _utc_ts(2026, 1, 1, 12, 0, 0)
    trades = []
    for day in range(20):
        exit_ts = base + day * 86400.0
        entry_ts = exit_ts - 600.0
        if day % 3 == 2:
            pnl, r_val = -40.0, -1.0
        else:
            pnl, r_val = 90.0, 2.25
        trades.append(
            {
                "entry_ts": entry_ts,
                "exit_ts": exit_ts,
                "net_pnl": pnl,
                "r_mult": r_val,
                "hold_seconds": 600.0,
                "worst_unrealized_pnl": -15.0 if pnl < 0 else -5.0,
                "required_margin": 1200.0,
            }
        )

    expected_keys = {
        "pass_rate",
        "bust_rate",
        "unresolved_rate",
        "median_days_to_pass",
        "consistency_met_rate",
        "max_dd",
        "pf",
        "pf_ci95_low",
        "net_r",
        "win_rate",
        "n_trades",
    }

    roll = run_rolling_start_mc(trades, challenge_days=180, seed=42)
    assert expected_keys.issubset(roll.keys())
    assert roll["n_trades"] == 20
    assert roll["pass_rate"] + roll["bust_rate"] + roll["unresolved_rate"] == pytest.approx(1.0)
    assert roll["pass_rate"] > 0.0
    assert roll["bust_rate"] == pytest.approx(0.0)
    assert roll["pf"] > 1.0
    assert roll["pf_ci95_low"] > 0.0
    assert roll["median_days_to_pass"] is not None

    boot1 = run_block_bootstrap_mc(trades, n_paths=200, block_days=3, challenge_days=180, seed=123)
    boot2 = run_block_bootstrap_mc(trades, n_paths=200, block_days=3, challenge_days=180, seed=123)
    assert expected_keys.issubset(boot1.keys())
    assert boot1 == boot2  # deterministic given seed
    assert boot1["pass_rate"] + boot1["bust_rate"] + boot1["unresolved_rate"] == pytest.approx(1.0)
    assert boot1["pass_rate"] > 0.5
    assert boot1["consistency_met_rate"] > 0.5
    assert boot1["win_rate"] == pytest.approx(14 / 20)
