"""Exact, deterministic Blue Guardian $5K 1-Step Nano simulator for BTCUSD.

Implements:
- Account state: $5,000 start, $5,500 target (+$500), $200 daily loss limit anchored at
  22:00 Accra (UTC+0) with anchor = max(balance, equity), $300 trailing drawdown below
  highest_closed_balance permanently locked at $5,000 once highest_closed_balance >= $5,300.
- Strict < 50% consistency rule: best_accra_day_profit < 0.50 * total_profit (with total_profit > 0).
- >= 120s minimum hold flagging (and optional strict enforcement).
- Margin cap < 50% of equity (below firm's 80% gambling rule) at 1:2 BTCUSD leverage
  (or configurable contract_size / leverage / margin_per_lot).
- volume_min / volume_step flooring (never silently rounding upward).
- Realistic OHLC bar trade simulation: side-specific spread, slippage, swap, commission
  ($5/lot default, configurable), SL-first resolution on ambiguous intrabar OHLC, and
  cost_mult stress scaling (e.g. 1.0 baseline, 1.5 stress).
- Rolling-start and block-bootstrap 180-day Nano challenge Monte Carlo simulations.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

import numpy as np

# ---------------------------------------------------------------------------
# Constants & Specifications
# ---------------------------------------------------------------------------

START_BALANCE = 5000.0
PROFIT_TARGET = 5500.0
DAILY_LOSS_LIMIT = 200.0
TRAILING_DD_LIMIT = 300.0
TRAILING_LOCK_BALANCE = 5300.0
CONSISTENCY_MAX_SHARE = 0.50
MIN_HOLD_SECONDS = 120.0
MARGIN_CAP_RATIO = 0.50
RESET_HOUR_UTC = 22
CHALLENGE_DAYS = 180


@dataclass(frozen=True)
class NanoRules:
    """Blue Guardian $5K 1-Step Nano account rules."""

    start_balance: float = START_BALANCE
    profit_target: float = PROFIT_TARGET
    daily_loss_limit: float = DAILY_LOSS_LIMIT
    trailing_dd_limit: float = TRAILING_DD_LIMIT
    consistency_max_share: float = CONSISTENCY_MAX_SHARE
    min_hold_seconds: float = MIN_HOLD_SECONDS
    margin_cap_ratio: float = MARGIN_CAP_RATIO
    reset_hour_utc: int = RESET_HOUR_UTC
    max_challenge_days: int = CHALLENGE_DAYS


@dataclass(frozen=True)
class SymbolSpec:
    """Instrument specification and transaction cost parameters."""

    symbol: str = "BTCUSD"
    contract_size: float = 1.0
    leverage: float = 2.0
    margin_per_lot: Optional[float] = None
    volume_min: float = 0.01
    volume_step: float = 0.01
    volume_max: float = 100.0
    spread_price: float = 20.0
    slippage_price: float = 2.0
    commission_per_lot: float = 5.0
    swap_cost_long_per_lot: float = 0.0
    swap_cost_short_per_lot: float = 0.0
    spread_mode: str = "bid"  # "bid" (MT5 OHLC bars) or "mid"


DEFAULT_RULES = NanoRules()
BTCUSD_SPEC = SymbolSpec()


# ---------------------------------------------------------------------------
# Time & Volume / Margin Helpers
# ---------------------------------------------------------------------------

def _validate_finite(*values: float, name: str = "value") -> None:
    for v in values:
        if not math.isfinite(v):
            raise ValueError(f"Non-finite {name}: {v!r}")


def normalize_side(side: Union[int, str]) -> int:
    """Normalize trade side to +1 (long/buy) or -1 (short/sell)."""
    if isinstance(side, str):
        s = side.strip().lower()
        if s in ("buy", "long", "+1", "1"):
            return 1
        if s in ("sell", "short", "-1"):
            return -1
        raise ValueError(f"Unsupported side string: {side!r}")
    if side in (1, -1):
        return int(side)
    raise ValueError(f"Side must be +1/-1 or buy/sell/long/short, got {side!r}")


def accra_day_ordinal(ts: float, reset_hour_utc: int = RESET_HOUR_UTC) -> int:
    """Integer day index using fixed 22:00 Accra (UTC+0) daily reset."""
    _validate_finite(ts, name="timestamp")
    return math.floor((ts - reset_hour_utc * 3600.0) / 86400.0)


def accra_trading_day(ts: float, reset_hour_utc: int = RESET_HOUR_UTC) -> str:
    """ISO date string of the Accra trading day (22:00 UTC+0 reset)."""
    ordinal = accra_day_ordinal(ts, reset_hour_utc=reset_hour_utc)
    dt = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(days=ordinal)
    return dt.date().isoformat()


def next_reset_ts(ts: float, reset_hour_utc: int = RESET_HOUR_UTC) -> float:
    """Next 22:00 UTC+0 reset timestamp strictly after ts."""
    ordinal = accra_day_ordinal(ts, reset_hour_utc=reset_hour_utc)
    return (ordinal + 1) * 86400.0 + reset_hour_utc * 3600.0


def trailing_floor(
    highest_closed_balance: float,
    rules: NanoRules = DEFAULT_RULES,
) -> float:
    """Trailing drawdown floor: min(5000, max(5000, highest_closed_balance) - 300)."""
    _validate_finite(highest_closed_balance, name="highest_closed_balance")
    hi = max(rules.start_balance, highest_closed_balance)
    return min(rules.start_balance, hi - rules.trailing_dd_limit)


def floor_volume(
    raw_lots: float,
    volume_min: float = 0.01,
    volume_step: float = 0.01,
    volume_max: Optional[float] = None,
) -> float:
    """Floor raw_lots to volume_step without ever rounding upward.

    Returns 0.0 when raw_lots <= 0 or the floored lot size is below volume_min.
    """
    if (
        not math.isfinite(raw_lots)
        or not math.isfinite(volume_min)
        or not math.isfinite(volume_step)
        or raw_lots <= 0.0
        or volume_min <= 0.0
        or volume_step <= 0.0
    ):
        return 0.0
    if volume_max is not None:
        if not math.isfinite(volume_max) or volume_max <= 0.0:
            return 0.0
        capped = min(raw_lots, volume_max)
    else:
        capped = raw_lots
    # Guard against IEEE-754 representation shortfall (e.g. 0.03 / 0.01 = 2.9999999999999996)
    steps = math.floor((capped + 1e-12) / volume_step)
    floored = round(steps * volume_step, 8)
    if floored + 1e-12 < volume_min:
        return 0.0
    return floored


def calc_margin(
    lots: float,
    price: float,
    spec: SymbolSpec = BTCUSD_SPEC,
) -> float:
    """Required initial margin in USD for a position."""
    _validate_finite(lots, price, name="margin_inputs")
    if lots <= 0.0 or price <= 0.0:
        return 0.0
    if spec.margin_per_lot is not None:
        return lots * spec.margin_per_lot
    if spec.leverage <= 0.0 or spec.contract_size <= 0.0:
        raise ValueError("contract_size and leverage must be positive")
    return (lots * spec.contract_size * price) / spec.leverage


def check_margin_cap(
    equity: float,
    new_margin: float,
    current_margin: float = 0.0,
    margin_cap_ratio: float = MARGIN_CAP_RATIO,
) -> bool:
    """Return True iff projected margin stays strictly below margin_cap_ratio * equity."""
    if (
        not math.isfinite(equity)
        or not math.isfinite(new_margin)
        or not math.isfinite(current_margin)
        or equity <= 0.0
        or new_margin < 0.0
        or current_margin < 0.0
    ):
        return False
    return (current_margin + new_margin) < (margin_cap_ratio * equity)


def size_for_risk(
    risk_usd: float,
    stop_distance_price: float,
    spec: SymbolSpec = BTCUSD_SPEC,
    cost_mult: float = 1.0,
) -> float:
    """Compute floored lot size for a target USD risk including entry/exit costs."""
    if (
        not math.isfinite(risk_usd)
        or not math.isfinite(stop_distance_price)
        or not math.isfinite(cost_mult)
        or risk_usd <= 0.0
        or stop_distance_price <= 0.0
        or cost_mult < 0.0
    ):
        return 0.0
    loss_per_lot = (
        stop_distance_price * spec.contract_size
        + (spec.spread_price + 2.0 * spec.slippage_price) * cost_mult * spec.contract_size
        + spec.commission_per_lot * cost_mult
    )
    if loss_per_lot <= 0.0:
        return 0.0
    return floor_volume(
        risk_usd / loss_per_lot,
        volume_min=spec.volume_min,
        volume_step=spec.volume_step,
        volume_max=spec.volume_max,
    )


def check_consistency(
    daily_profits: Union[Sequence[float], Dict[Any, float]],
    total_profit: Optional[float] = None,
    max_share: float = CONSISTENCY_MAX_SHARE,
) -> bool:
    """Enforce strict < 50% consistency: best_accra_day_profit < 0.50 * total_profit."""
    vals = list(daily_profits.values()) if isinstance(daily_profits, dict) else list(daily_profits)
    tot = sum(vals) if total_profit is None else total_profit
    if not math.isfinite(tot) or tot <= 0.0 or not vals:
        return False
    best_day = max(vals)
    if not math.isfinite(best_day):
        return False
    return best_day < (max_share * tot)


# ---------------------------------------------------------------------------
# Account State Machine
# ---------------------------------------------------------------------------

@dataclass
class NanoAccount:
    """Stateful Blue Guardian $5K 1-Step Nano challenge account."""

    rules: NanoRules = field(default_factory=NanoRules)
    balance: float = field(init=False)
    highest_closed_balance: float = field(init=False)
    daily_anchor: float = field(init=False)
    current_day_ordinal: Optional[int] = field(default=None, init=False)
    current_day: Optional[str] = field(default=None, init=False)
    start_day_ordinal: Optional[int] = field(default=None, init=False)
    daily_pnl: Dict[int, float] = field(default_factory=dict, init=False)
    status: str = field(default="active", init=False)  # "active", "pass", "bust"
    breach_reason: Optional[str] = field(default=None, init=False)
    peak_equity: float = field(init=False)
    max_dd: float = field(default=0.0, init=False)
    min_hold_violations: int = field(default=0, init=False)
    margin_rejections: int = field(default=0, init=False)
    n_trades: int = field(default=0, init=False)
    pass_day_ordinal: Optional[int] = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.balance = self.rules.start_balance
        self.highest_closed_balance = self.rules.start_balance
        self.daily_anchor = self.rules.start_balance
        self.peak_equity = self.rules.start_balance

    @property
    def daily_floor(self) -> float:
        return self.daily_anchor - self.rules.daily_loss_limit

    @property
    def trailing_dd_floor(self) -> float:
        return trailing_floor(self.highest_closed_balance, self.rules)

    @property
    def effective_floor(self) -> float:
        return max(self.daily_floor, self.trailing_dd_floor)

    def reset_daily_anchor(self, ts: float, equity: Optional[float] = None) -> float:
        """Reset daily anchor at or after 22:00 UTC+0 Accra boundary."""
        eq = self.balance if equity is None else equity
        _validate_finite(ts, eq, name="reset_daily_anchor")
        ordinal = accra_day_ordinal(ts, reset_hour_utc=self.rules.reset_hour_utc)
        if self.start_day_ordinal is None:
            self.start_day_ordinal = ordinal
        self.current_day_ordinal = ordinal
        self.current_day = accra_trading_day(ts, reset_hour_utc=self.rules.reset_hour_utc)
        self.daily_anchor = max(self.balance, eq)
        self.daily_pnl.setdefault(ordinal, 0.0)
        return self.daily_anchor

    def maybe_roll_day(self, ts: float, equity: Optional[float] = None) -> bool:
        """Advance to new Accra day if ts crossed 22:00 UTC+0 reset. Returns True if rolled."""
        ordinal = accra_day_ordinal(ts, reset_hour_utc=self.rules.reset_hour_utc)
        if self.current_day_ordinal is None or ordinal > self.current_day_ordinal:
            self.reset_daily_anchor(ts, equity=equity)
            return True
        return False

    def update_drawdown(self, equity: float) -> None:
        """Update peak equity and maximum drawdown ($)."""
        _validate_finite(equity, name="equity")
        if equity > self.peak_equity:
            self.peak_equity = equity
        dd = self.peak_equity - equity
        if dd > self.max_dd:
            self.max_dd = dd

    def check_breach(self, equity: float) -> Optional[str]:
        """Check daily and trailing drawdown floors against current/worst equity."""
        _validate_finite(equity, name="equity")
        self.update_drawdown(equity)
        daily_breach = equity <= self.daily_floor
        trailing_breach = equity <= self.trailing_dd_floor
        if daily_breach and trailing_breach:
            self.status = "bust"
            self.breach_reason = "daily_and_trailing"
            return self.breach_reason
        if daily_breach:
            self.status = "bust"
            self.breach_reason = "daily_loss"
            return self.breach_reason
        if trailing_breach:
            self.status = "bust"
            self.breach_reason = "trailing_dd"
            return self.breach_reason
        return None

    def can_open(self, new_margin: float, equity: Optional[float] = None, current_margin: float = 0.0) -> bool:
        """Validate margin cap (< 50% equity) and active challenge status."""
        if self.status != "active":
            return False
        eq = self.balance if equity is None else equity
        ok = check_margin_cap(eq, new_margin, current_margin, self.rules.margin_cap_ratio)
        if not ok:
            self.margin_rejections += 1
        return ok

    def is_consistent(self) -> bool:
        """Check strict < 50% best-day consistency over total profit."""
        total_profit = self.balance - self.rules.start_balance
        return check_consistency(
            self.daily_pnl,
            total_profit=total_profit,
            max_share=self.rules.consistency_max_share,
        )

    def record_closed_trade(
        self,
        exit_ts: float,
        net_pnl: float,
        hold_seconds: float = MIN_HOLD_SECONDS,
        worst_unrealized_pnl: float = 0.0,
        strict_min_hold: bool = False,
    ) -> str:
        """Apply a closed trade (including intrabar MAE breach check) and update status."""
        _validate_finite(exit_ts, net_pnl, hold_seconds, worst_unrealized_pnl, name="trade_values")
        if self.status != "active":
            return self.status

        self.maybe_roll_day(exit_ts, equity=self.balance)
        ordinal = accra_day_ordinal(exit_ts, reset_hour_utc=self.rules.reset_hour_utc)

        # Intrabar worst-equity check before/at trade exit
        worst_eq = self.balance + min(0.0, worst_unrealized_pnl)
        if self.check_breach(worst_eq) is not None:
            return self.status

        if hold_seconds < self.rules.min_hold_seconds:
            self.min_hold_violations += 1
            if strict_min_hold:
                self.status = "bust"
                self.breach_reason = "min_hold"
                return self.status

        self.balance += net_pnl
        self.n_trades += 1
        self.daily_pnl[ordinal] = self.daily_pnl.get(ordinal, 0.0) + net_pnl
        if self.balance > self.highest_closed_balance:
            self.highest_closed_balance = self.balance

        if self.check_breach(self.balance) is not None:
            return self.status

        if self.balance >= self.rules.profit_target and self.is_consistent():
            self.status = "pass"
            self.pass_day_ordinal = ordinal

        return self.status

    @property
    def days_to_pass(self) -> Optional[int]:
        if self.status != "pass" or self.pass_day_ordinal is None or self.start_day_ordinal is None:
            return None
        return (self.pass_day_ordinal - self.start_day_ordinal) + 1


# ---------------------------------------------------------------------------
# OHLC Trade Simulation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class OHLCBars:
    """Chronological OHLC bar container backed by 1D float64 NumPy arrays."""

    ts: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    spread: Optional[np.ndarray] = None

    def __post_init__(self) -> None:
        ts = np.asarray(self.ts, dtype=np.float64)
        op = np.asarray(self.open, dtype=np.float64)
        hi = np.asarray(self.high, dtype=np.float64)
        lo = np.asarray(self.low, dtype=np.float64)
        cl = np.asarray(self.close, dtype=np.float64)
        n = len(ts)
        if not (len(op) == len(hi) == len(lo) == len(cl) == n):
            raise ValueError("All OHLC arrays must have identical length")
        if n == 0:
            raise ValueError("OHLCBars cannot be empty")
        if np.any(~np.isfinite(ts)) or np.any(~np.isfinite(op)) or np.any(~np.isfinite(hi)) or np.any(~np.isfinite(lo)) or np.any(~np.isfinite(cl)):
            raise ValueError("OHLCBars contains non-finite values")
        if n > 1 and np.any(np.diff(ts) <= 0):
            raise ValueError("OHLCBars.ts must be strictly increasing")
        sp = None
        if self.spread is not None:
            sp = np.asarray(self.spread, dtype=np.float64)
            if len(sp) != n or np.any(~np.isfinite(sp)) or np.any(sp < 0):
                raise ValueError("OHLCBars.spread must match length and be finite >= 0")
        object.__setattr__(self, "ts", ts)
        object.__setattr__(self, "open", op)
        object.__setattr__(self, "high", hi)
        object.__setattr__(self, "low", lo)
        object.__setattr__(self, "close", cl)
        object.__setattr__(self, "spread", sp)


@dataclass(frozen=True)
class SimulatedTrade:
    """Result of simulating a single trade over OHLC bars."""

    accepted: bool
    reject_reason: Optional[str]
    side: int
    lots: float
    entry_ts: float
    exit_ts: float
    entry_price: float
    exit_price: float
    sl_price: Optional[float]
    tp_price: Optional[float]
    exit_reason: str  # "sl", "tp", "timeout", "eod", "rejected"
    gross_pnl: float
    commission: float
    swap_cost: float
    net_pnl: float
    r_mult: float
    hold_seconds: float
    under_min_hold: bool
    min_hold_ok: bool
    required_margin: float
    worst_unrealized_pnl: float
    cost_mult: float


def _rejected_trade(
    reason: str,
    side: int,
    lots: float,
    entry_ts: float,
    required_margin: float,
    cost_mult: float,
) -> SimulatedTrade:
    return SimulatedTrade(
        accepted=False,
        reject_reason=reason,
        side=side,
        lots=lots,
        entry_ts=entry_ts,
        exit_ts=entry_ts,
        entry_price=0.0,
        exit_price=0.0,
        sl_price=None,
        tp_price=None,
        exit_reason="rejected",
        gross_pnl=0.0,
        commission=0.0,
        swap_cost=0.0,
        net_pnl=0.0,
        r_mult=0.0,
        hold_seconds=0.0,
        under_min_hold=False,
        min_hold_ok=False,
        required_margin=required_margin,
        worst_unrealized_pnl=0.0,
        cost_mult=cost_mult,
    )


def _bar_bid_ohlc(
    bars: OHLCBars,
    k: int,
    spread_k: float,
    spread_mode: str,
) -> Tuple[float, float, float, float]:
    o, h, l, c = float(bars.open[k]), float(bars.high[k]), float(bars.low[k]), float(bars.close[k])
    if spread_mode == "bid":
        return o, h, l, c
    if spread_mode == "mid":
        half = 0.5 * spread_k
        return o - half, h - half, l - half, c - half
    raise ValueError(f"Unsupported spread_mode: {spread_mode!r}")


def _bar_ask_ohlc(
    bars: OHLCBars,
    k: int,
    spread_k: float,
    spread_mode: str,
) -> Tuple[float, float, float, float]:
    o, h, l, c = float(bars.open[k]), float(bars.high[k]), float(bars.low[k]), float(bars.close[k])
    if spread_mode == "bid":
        return o + spread_k, h + spread_k, l + spread_k, c + spread_k
    if spread_mode == "mid":
        half = 0.5 * spread_k
        return o + half, h + half, l + half, c + half
    raise ValueError(f"Unsupported spread_mode: {spread_mode!r}")


def simulate_trade(
    bars: OHLCBars,
    entry_ts: float,
    side: Union[int, str],
    sl_price: Optional[float] = None,
    tp_price: Optional[float] = None,
    *,
    sl_dist: Optional[float] = None,
    tp_dist: Optional[float] = None,
    lots: Optional[float] = None,
    risk_usd: Optional[float] = None,
    max_exit_ts: Optional[float] = None,
    max_bars: Optional[int] = None,
    spec: SymbolSpec = BTCUSD_SPEC,
    cost_mult: float = 1.0,
    equity: Optional[float] = None,
    current_margin: float = 0.0,
    rules: NanoRules = DEFAULT_RULES,
    bar_duration_seconds: float = 0.0,
) -> SimulatedTrade:
    """Simulate one BTCUSD trade over OHLC bars with side-specific costs and SL-first priority.

    - Enters at the open of the first bar with ts >= entry_ts.
    - Long enters at Ask + slippage and checks SL/TP on Bid (exits at Bid - slippage).
    - Short enters at Bid - slippage and checks SL/TP on Ask (exits at Ask + slippage).
    - If both SL and TP fall inside the same bar's [low, high], SL ALWAYS resolves first.
    - Volumes are floored via floor_volume(volume_min, volume_step), never rounded upward.
    - Margin cap rejects if current_margin + required_margin >= 50% of equity.
    """
    _validate_finite(entry_ts, cost_mult, current_margin, bar_duration_seconds, name="sim_inputs")
    if cost_mult < 0.0:
        raise ValueError("cost_mult must be >= 0")
    direction = normalize_side(side)

    i = int(np.searchsorted(bars.ts, entry_ts, side="left"))
    if i >= len(bars.ts):
        return _rejected_trade("no_entry_bar", direction, 0.0, entry_ts, 0.0, cost_mult)

    actual_entry_ts = float(bars.ts[i])
    spread_i = float(bars.spread[i] if bars.spread is not None else spec.spread_price) * cost_mult
    slip = spec.slippage_price * cost_mult

    if direction == 1:
        ask_o, _, _, _ = _bar_ask_ohlc(bars, i, spread_i, spec.spread_mode)
        entry_no_cost = float(bars.open[i]) + (0.5 * spread_i if spec.spread_mode == "bid" else 0.0)
        entry_fill = ask_o + slip
    else:
        bid_o, _, _, _ = _bar_bid_ohlc(bars, i, spread_i, spec.spread_mode)
        entry_no_cost = float(bars.open[i]) + (0.5 * spread_i if spec.spread_mode == "bid" else 0.0)
        entry_fill = bid_o - slip

    resolved_sl = sl_price
    if resolved_sl is None and sl_dist is not None:
        _validate_finite(sl_dist, name="sl_dist")
        if sl_dist <= 0.0:
            raise ValueError("sl_dist must be positive")
        resolved_sl = entry_fill - direction * sl_dist

    resolved_tp = tp_price
    if resolved_tp is None and tp_dist is not None:
        _validate_finite(tp_dist, name="tp_dist")
        if tp_dist <= 0.0:
            raise ValueError("tp_dist must be positive")
        resolved_tp = entry_fill + direction * tp_dist

    if resolved_sl is not None:
        _validate_finite(resolved_sl, name="sl_price")
    if resolved_tp is not None:
        _validate_finite(resolved_tp, name="tp_price")

    # Determine floored lot size
    if lots is not None:
        floored_lots = floor_volume(lots, spec.volume_min, spec.volume_step, spec.volume_max)
    elif risk_usd is not None and resolved_sl is not None:
        stop_dist = abs(entry_fill - resolved_sl)
        floored_lots = size_for_risk(risk_usd, stop_dist, spec=spec, cost_mult=cost_mult)
    else:
        raise ValueError("Provide either lots or (risk_usd and sl_price/sl_dist)")

    if floored_lots <= 0.0:
        return _rejected_trade("below_volume_min", direction, 0.0, actual_entry_ts, 0.0, cost_mult)

    req_margin = calc_margin(floored_lots, entry_fill, spec=spec)
    if equity is not None and not check_margin_cap(equity, req_margin, current_margin, rules.margin_cap_ratio):
        return _rejected_trade("margin_cap", direction, floored_lots, actual_entry_ts, req_margin, cost_mult)

    # Determine exit bar horizon
    n = len(bars.ts)
    timeout_j: Optional[int] = None
    last_check_k = n - 1
    if max_exit_ts is not None:
        _validate_finite(max_exit_ts, name="max_exit_ts")
        j = int(np.searchsorted(bars.ts, max_exit_ts, side="left"))
        if j <= i:
            return _rejected_trade("invalid_horizon", direction, floored_lots, actual_entry_ts, req_margin, cost_mult)
        if j < n:
            timeout_j = j
            last_check_k = j - 1
    if max_bars is not None:
        if max_bars <= 0:
            raise ValueError("max_bars must be positive")
        last_check_k = min(last_check_k, i + max_bars - 1)
        if i + max_bars < n and (timeout_j is None or i + max_bars <= timeout_j):
            timeout_j = i + max_bars

    exit_fill = entry_fill
    exit_no_cost = entry_no_cost
    exit_ts = actual_entry_ts
    exit_reason = "eod"
    worst_price_pnl = 0.0

    for k in range(i, last_check_k + 1):
        spread_k = float(bars.spread[k] if bars.spread is not None else spec.spread_price) * cost_mult
        if direction == 1:
            b_o, b_h, b_l, _ = _bar_bid_ohlc(bars, k, spread_k, spec.spread_mode)
            # SL checked strictly before TP on ambiguous intrabar OHLC
            if resolved_sl is not None and b_l <= resolved_sl:
                raw_exit = min(resolved_sl, b_o)
                exit_fill = raw_exit - slip
                exit_no_cost = raw_exit + 0.5 * spread_k
                exit_ts = float(bars.ts[k]) + bar_duration_seconds
                exit_reason = "sl"
                worst_price_pnl = min(worst_price_pnl, (exit_fill - entry_fill) * floored_lots * spec.contract_size)
                break
            worst_price_pnl = min(worst_price_pnl, ((b_l - slip) - entry_fill) * floored_lots * spec.contract_size)
            if resolved_tp is not None and b_h >= resolved_tp:
                raw_exit = max(resolved_tp, b_o) if k > i else resolved_tp
                exit_fill = raw_exit - slip
                exit_no_cost = raw_exit + 0.5 * spread_k
                exit_ts = float(bars.ts[k]) + bar_duration_seconds
                exit_reason = "tp"
                break
        else:
            a_o, a_h, a_l, _ = _bar_ask_ohlc(bars, k, spread_k, spec.spread_mode)
            # SL checked strictly before TP on ambiguous intrabar OHLC
            if resolved_sl is not None and a_h >= resolved_sl:
                raw_exit = max(resolved_sl, a_o)
                exit_fill = raw_exit + slip
                exit_no_cost = raw_exit - 0.5 * spread_k
                exit_ts = float(bars.ts[k]) + bar_duration_seconds
                exit_reason = "sl"
                worst_price_pnl = min(worst_price_pnl, -(exit_fill - entry_fill) * floored_lots * spec.contract_size)
                break
            worst_price_pnl = min(worst_price_pnl, -((a_h + slip) - entry_fill) * floored_lots * spec.contract_size)
            if resolved_tp is not None and a_l <= resolved_tp:
                raw_exit = min(resolved_tp, a_o) if k > i else resolved_tp
                exit_fill = raw_exit + slip
                exit_no_cost = raw_exit - 0.5 * spread_k
                exit_ts = float(bars.ts[k]) + bar_duration_seconds
                exit_reason = "tp"
                break
    else:
        if timeout_j is not None and timeout_j < n:
            spread_j = float(bars.spread[timeout_j] if bars.spread is not None else spec.spread_price) * cost_mult
            if direction == 1:
                b_o, _, _, _ = _bar_bid_ohlc(bars, timeout_j, spread_j, spec.spread_mode)
                exit_fill = b_o - slip
                exit_no_cost = b_o + 0.5 * spread_j
            else:
                a_o, _, _, _ = _bar_ask_ohlc(bars, timeout_j, spread_j, spec.spread_mode)
                exit_fill = a_o + slip
                exit_no_cost = a_o - 0.5 * spread_j
            exit_ts = float(bars.ts[timeout_j])
            exit_reason = "timeout"
        else:
            last_k = last_check_k
            spread_l = float(bars.spread[last_k] if bars.spread is not None else spec.spread_price) * cost_mult
            if direction == 1:
                _, _, _, b_c = _bar_bid_ohlc(bars, last_k, spread_l, spec.spread_mode)
                exit_fill = b_c - slip
                exit_no_cost = b_c + 0.5 * spread_l
            else:
                _, _, _, a_c = _bar_ask_ohlc(bars, last_k, spread_l, spec.spread_mode)
                exit_fill = a_c + slip
                exit_no_cost = a_c - 0.5 * spread_l
            exit_ts = float(bars.ts[last_k]) + bar_duration_seconds
            exit_reason = "eod"

    hold_seconds = max(0.0, exit_ts - actual_entry_ts)
    under_min_hold = hold_seconds < rules.min_hold_seconds

    price_pnl = direction * (exit_fill - entry_fill) * floored_lots * spec.contract_size
    gross_pnl = direction * (exit_no_cost - entry_no_cost) * floored_lots * spec.contract_size
    commission = spec.commission_per_lot * floored_lots * cost_mult

    rollovers = max(
        0,
        accra_day_ordinal(exit_ts, rules.reset_hour_utc) - accra_day_ordinal(actual_entry_ts, rules.reset_hour_utc),
    )
    swap_rate = spec.swap_cost_long_per_lot if direction == 1 else spec.swap_cost_short_per_lot
    swap_cost = swap_rate * floored_lots * rollovers * cost_mult

    net_pnl = price_pnl - commission - swap_cost
    worst_unrealized_pnl = min(0.0, worst_price_pnl - commission - swap_cost)

    if resolved_sl is not None and abs(entry_fill - resolved_sl) > 0.0:
        risk_basis = abs(entry_fill - resolved_sl) * floored_lots * spec.contract_size
    elif risk_usd is not None and risk_usd > 0.0:
        risk_basis = risk_usd
    else:
        risk_basis = 1.0
    r_mult = net_pnl / risk_basis

    return SimulatedTrade(
        accepted=True,
        reject_reason=None,
        side=direction,
        lots=floored_lots,
        entry_ts=actual_entry_ts,
        exit_ts=exit_ts,
        entry_price=entry_fill,
        exit_price=exit_fill,
        sl_price=resolved_sl,
        tp_price=resolved_tp,
        exit_reason=exit_reason,
        gross_pnl=gross_pnl,
        commission=commission,
        swap_cost=swap_cost,
        net_pnl=net_pnl,
        r_mult=r_mult,
        hold_seconds=hold_seconds,
        under_min_hold=under_min_hold,
        min_hold_ok=not under_min_hold,
        required_margin=req_margin,
        worst_unrealized_pnl=worst_unrealized_pnl,
        cost_mult=cost_mult,
    )


# ---------------------------------------------------------------------------
# Monte Carlo: Rolling-Start & Block-Bootstrap (180-day Nano Challenge)
# ---------------------------------------------------------------------------

def _profit_factor(pnls: Sequence[float]) -> float:
    gains = sum(p for p in pnls if p > 0.0)
    losses = -sum(p for p in pnls if p < 0.0)
    if losses == 0.0:
        return float("inf") if gains > 0.0 else 0.0
    return gains / losses


def _extract_trade_fields(trade: Union[SimulatedTrade, Dict[str, Any]]) -> Tuple[float, float, float, float, float, float, float]:
    """Return (entry_ts, exit_ts, net_pnl, r_mult, hold_seconds, worst_unrealized_pnl, required_margin)."""
    if isinstance(trade, SimulatedTrade):
        return (
            trade.entry_ts,
            trade.exit_ts,
            trade.net_pnl,
            trade.r_mult,
            trade.hold_seconds,
            trade.worst_unrealized_pnl,
            trade.required_margin,
        )
    exit_ts = float(trade["exit_ts"])
    entry_ts = float(trade.get("entry_ts", exit_ts - float(trade.get("hold_seconds", MIN_HOLD_SECONDS))))
    hold_s = float(trade.get("hold_seconds", max(0.0, exit_ts - entry_ts)))
    net_pnl = float(trade["net_pnl"])
    r_mult = float(trade.get("r_mult", 0.0))
    worst_mae = float(trade.get("worst_unrealized_pnl", 0.0))
    req_margin = float(trade.get("required_margin", 0.0))
    return entry_ts, exit_ts, net_pnl, r_mult, hold_s, worst_mae, req_margin


def _prepare_accepted_trades(
    trades: Iterable[Union[SimulatedTrade, Dict[str, Any]]],
) -> List[Tuple[float, float, float, float, float, float, float]]:
    parsed = []
    for t in trades:
        if isinstance(t, SimulatedTrade) and not t.accepted:
            continue
        if isinstance(t, dict) and t.get("accepted", True) is False:
            continue
        parsed.append(_extract_trade_fields(t))
    parsed.sort(key=lambda x: (x[1], x[0]))
    return parsed


def _run_challenge_on_day_buckets(
    day_buckets: Sequence[Sequence[Tuple[float, float, float, float, float, float]]],
    *,
    rules: NanoRules = DEFAULT_RULES,
    strict_min_hold: bool = False,
) -> NanoAccount:
    """Replay a sequence of Accra day buckets (each tuple relative within day) on a fresh NanoAccount.

    Each item in a day bucket is:
    (net_pnl, r_mult, hold_seconds, worst_unrealized_pnl, required_margin, intra_day_offset_s).
    """
    acc = NanoAccount(rules=rules)
    base_ordinal = 0
    for day_idx, bucket in enumerate(day_buckets):
        day_ts = (base_ordinal + day_idx) * 86400.0 + rules.reset_hour_utc * 3600.0
        acc.reset_daily_anchor(day_ts, equity=acc.balance)
        for net_pnl, _r_mult, hold_s, worst_mae, req_margin, offset_s in bucket:
            if req_margin > 0.0 and not acc.can_open(req_margin, equity=acc.balance):
                continue
            status = acc.record_closed_trade(
                exit_ts=day_ts + offset_s,
                net_pnl=net_pnl,
                hold_seconds=hold_s,
                worst_unrealized_pnl=worst_mae,
                strict_min_hold=strict_min_hold,
            )
            if status in ("pass", "bust"):
                return acc
    # Normalize unresolved accounts: status remains "active"
    return acc


def _bootstrap_pf_ci95_low(
    day_pnls: Sequence[Sequence[float]],
    *,
    block_days: int = 7,
    n_boot: int = 1000,
    seed: int = 42,
) -> float:
    """Block-bootstrap 95% CI lower bound (2.5th percentile) for Profit Factor."""
    n_days = len(day_pnls)
    if n_days == 0:
        return 0.0
    all_pnls = [p for d in day_pnls for p in d]
    if not all_pnls:
        return 0.0
    rng = np.random.default_rng(seed)
    b = max(1, min(block_days, n_days))
    n_blocks = math.ceil(n_days / b)
    pfs = np.empty(n_boot, dtype=np.float64)
    for m in range(n_boot):
        starts = rng.integers(0, n_days, size=n_blocks)
        sample: List[float] = []
        picked = 0
        for s in starts:
            for k in range(b):
                if picked >= n_days:
                    break
                sample.extend(day_pnls[(int(s) + k) % n_days])
                picked += 1
        pfs[m] = _profit_factor(sample)
    finite_pfs = pfs[np.isfinite(pfs)]
    if len(finite_pfs) == 0:
        return float("inf") if all(p >= 0 for p in all_pnls) and any(p > 0 for p in all_pnls) else 0.0
    # If some resamples have inf (zero losses) and others finite, rank inf at top
    return float(np.percentile(pfs, 2.5)) if len(finite_pfs) == len(pfs) else float(np.percentile(np.where(np.isfinite(pfs), pfs, 1e12), 2.5))


def _summarize_mc_accounts(
    accounts: Sequence[NanoAccount],
    executed_trades: Sequence[Tuple[float, float, float, float, float, float, float]],
    pf_ci95_low: float,
) -> Dict[str, Any]:
    n = len(accounts)
    if n == 0:
        return {
            "pass_rate": 0.0,
            "bust_rate": 0.0,
            "unresolved_rate": 0.0,
            "median_days_to_pass": None,
            "consistency_met_rate": 0.0,
            "max_dd": 0.0,
            "pf": 0.0,
            "pf_ci95_low": 0.0,
            "net_r": 0.0,
            "win_rate": 0.0,
            "n_trades": 0,
            "n_paths": 0,
        }

    passes = sum(1 for a in accounts if a.status == "pass")
    busts = sum(1 for a in accounts if a.status == "bust")
    unresolved = sum(1 for a in accounts if a.status == "active")
    ttps = [a.days_to_pass for a in accounts if a.days_to_pass is not None]
    consistent_cnt = sum(1 for a in accounts if a.is_consistent())
    max_dd = max((a.max_dd for a in accounts), default=0.0)
    median_max_dd = float(np.median([a.max_dd for a in accounts]))

    pnls = [t[2] for t in executed_trades]
    rs = [t[3] for t in executed_trades]
    n_trades = len(executed_trades)
    win_rate = (sum(1 for p in pnls if p > 0.0) / n_trades) if n_trades > 0 else 0.0

    return {
        "pass_rate": passes / n,
        "bust_rate": busts / n,
        "unresolved_rate": unresolved / n,
        "median_days_to_pass": float(np.median(ttps)) if ttps else None,
        "consistency_met_rate": consistent_cnt / n,
        "max_dd": float(max_dd),
        "median_max_dd": median_max_dd,
        "pf": float(_profit_factor(pnls)),
        "pf_ci95_low": float(pf_ci95_low),
        "net_r": float(sum(rs)),
        "win_rate": float(win_rate),
        "n_trades": n_trades,
        "n_paths": n,
        "min_hold_violations": sum(a.min_hold_violations for a in accounts),
        "margin_rejections": sum(a.margin_rejections for a in accounts),
    }


def _build_calendar_buckets(
    parsed_trades: Sequence[Tuple[float, float, float, float, float, float, float]],
    reset_hour_utc: int = RESET_HOUR_UTC,
) -> Tuple[int, List[List[Tuple[float, float, float, float, float, float]]]]:
    if not parsed_trades:
        return 0, []
    ordinals = [accra_day_ordinal(t[1], reset_hour_utc=reset_hour_utc) for t in parsed_trades]
    min_ord, max_ord = min(ordinals), max(ordinals)
    buckets: List[List[Tuple[float, float, float, float, float, float]]] = [
        [] for _ in range(max_ord - min_ord + 1)
    ]
    for (entry_ts, exit_ts, net_pnl, r_mult, hold_s, worst_mae, req_margin), ord_idx in zip(parsed_trades, ordinals):
        day_start = ord_idx * 86400.0 + reset_hour_utc * 3600.0
        offset_s = max(0.0, min(86399.0, exit_ts - day_start))
        buckets[ord_idx - min_ord].append((net_pnl, r_mult, hold_s, worst_mae, req_margin, offset_s))
    return min_ord, buckets


def run_rolling_start_mc(
    trades: Iterable[Union[SimulatedTrade, Dict[str, Any]]],
    *,
    rules: NanoRules = DEFAULT_RULES,
    challenge_days: int = CHALLENGE_DAYS,
    strict_min_hold: bool = False,
    start_on_active_days_only: bool = True,
    block_days_for_ci: int = 7,
    n_ci_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Rolling-start 180-day Nano challenge replay across historical start days."""
    parsed = _prepare_accepted_trades(trades)
    if not parsed:
        return _summarize_mc_accounts([], [], 0.0)

    min_ord, cal_buckets = _build_calendar_buckets(parsed, reset_hour_utc=rules.reset_hour_utc)
    if start_on_active_days_only:
        start_indices = [idx for idx, b in enumerate(cal_buckets) if len(b) > 0]
    else:
        start_indices = list(range(len(cal_buckets)))

    accounts: List[NanoAccount] = []
    for s_idx in start_indices:
        window = cal_buckets[s_idx : s_idx + challenge_days]
        accounts.append(_run_challenge_on_day_buckets(window, rules=rules, strict_min_hold=strict_min_hold))

    day_pnls = [[item[0] for item in b] for b in cal_buckets]
    pf_ci95_low = _bootstrap_pf_ci95_low(
        day_pnls,
        block_days=block_days_for_ci,
        n_boot=n_ci_boot,
        seed=seed,
    )
    return _summarize_mc_accounts(accounts, parsed, pf_ci95_low)


def run_block_bootstrap_mc(
    trades: Iterable[Union[SimulatedTrade, Dict[str, Any]]],
    *,
    n_paths: int = 1000,
    block_days: int = 7,
    challenge_days: int = CHALLENGE_DAYS,
    rules: NanoRules = DEFAULT_RULES,
    strict_min_hold: bool = False,
    seed: int = 42,
) -> Dict[str, Any]:
    """Block-bootstrap 180-day Nano challenge Monte Carlo preserving zero-trade days."""
    parsed = _prepare_accepted_trades(trades)
    if not parsed or n_paths <= 0:
        return _summarize_mc_accounts([], [], 0.0)

    _, cal_buckets = _build_calendar_buckets(parsed, reset_hour_utc=rules.reset_hour_utc)
    n_cal = len(cal_buckets)
    b = max(1, min(block_days, n_cal))
    n_blocks = math.ceil(challenge_days / b)
    rng = np.random.default_rng(seed)

    accounts: List[NanoAccount] = []
    for _ in range(n_paths):
        starts = rng.integers(0, n_cal, size=n_blocks)
        sampled_days: List[List[Tuple[float, float, float, float, float, float]]] = []
        for s in starts:
            for k in range(b):
                if len(sampled_days) >= challenge_days:
                    break
                sampled_days.append(cal_buckets[(int(s) + k) % n_cal])
        accounts.append(_run_challenge_on_day_buckets(sampled_days, rules=rules, strict_min_hold=strict_min_hold))

    day_pnls = [[item[0] for item in bucket] for bucket in cal_buckets]
    pf_ci95_low = _bootstrap_pf_ci95_low(
        day_pnls,
        block_days=b,
        n_boot=max(n_paths, 500),
        seed=seed,
    )
    return _summarize_mc_accounts(accounts, parsed, pf_ci95_low)
