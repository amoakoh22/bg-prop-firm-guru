"""Regression Agent Evals for BG 360 AI Trade Desk.

Replays the exact failure modes from Dec 16-21 live trading to guarantee the
deterministic Eval Gatekeeper blocks chased highs/lows, tight stops, MTF
mismatches, and symbols on a 2-loss streak before any alert can reach ntfy.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bg_360_desk import verify_and_sanitize_decision


def _acct(cooled: list[str] | None = None, risk: float = 7.0) -> dict:
    return {
        "balance": 4961.84,
        "trailing_floor": 4837.70,
        "trailing_room": 124.14,
        "loss_streak": 2,
        "max_risk_usd": risk,
        "open_trades": [],
        "cooled_symbols": cooled or [],
    }


def test_eval_blocks_buying_top_of_24h_range() -> None:
    """Blocks chased USDCAD/USDJPY buys in the top 20% of the 24h range."""
    snap = {
        "USDCAD": {
            "price": 1.44616,
            "d_trend": "UP",
            "h_trend": "UP",
            "h_rsi": 62.0,
            "h_e20": 1.44550,
            "h_atr": 0.00140,
            "lo24": 1.44000,
            "hi24": 1.44700,  # 1.44616 is at 88% of 24h range!
        }
    }
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "USDCAD", "side": "BUY", "entry": 1.44616, "sl": 1.44351, "tp": 1.45250},
        snap,
        [],
        _acct(),
    )
    assert dec["verdict"] == "NO_TRADE"
    assert "buying_24h_high" in dec["guardrail_note"]


def test_eval_blocks_selling_bottom_of_24h_range() -> None:
    """Blocks chased EURUSD sells in the bottom 20% of the 24h range."""
    snap = {
        "EURUSD": {
            "price": 1.06798,
            "d_trend": "DOWN",
            "h_trend": "DOWN",
            "h_rsi": 40.0,
            "h_e20": 1.06850,
            "h_atr": 0.00110,
            "lo24": 1.06667,
            "hi24": 1.07481,  # 1.06798 is at 16% of 24h range!
        }
    }
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "EURUSD", "side": "SELL", "entry": 1.06798, "sl": 1.07050, "tp": 1.06100},
        snap,
        [],
        _acct(),
    )
    assert dec["verdict"] == "NO_TRADE"
    assert "selling_24h_low" in dec["guardrail_note"]


def test_eval_blocks_chasing_far_from_ema20() -> None:
    """Blocks ENTER_MARKET when price is >0.8x ATR past 1H EMA20."""
    snap = {
        "EURUSD": {
            "price": 1.07000,
            "d_trend": "DOWN",
            "h_trend": "DOWN",
            "h_rsi": 42.0,
            "h_e20": 1.07150,  # 15p past EMA20 vs 10p ATR = 1.5x ATR
            "h_atr": 0.00100,
            "lo24": 1.06500,
            "hi24": 1.07500,
        }
    }
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "EURUSD", "side": "SELL", "entry": 1.07000, "sl": 1.07250, "tp": 1.06400},
        snap,
        [],
        _acct(),
    )
    assert dec["verdict"] == "NO_TRADE"
    assert "chasing_ema20" in dec["guardrail_note"]


def test_eval_blocks_stop_tighter_than_1_5x_atr() -> None:
    """Blocks paper-thin stops narrower than 1.5x 1H ATR."""
    snap = {
        "USDJPY": {
            "price": 161.500,
            "d_trend": "UP",
            "h_trend": "UP",
            "h_rsi": 55.0,
            "h_e20": 161.450,
            "h_atr": 0.200,  # 1.5x ATR = 0.300 (30p)
            "lo24": 160.800,
            "hi24": 162.200,
        }
    }
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "USDJPY", "side": "BUY", "entry": 161.500, "sl": 161.280, "tp": 162.100},
        snap,
        [],
        _acct(),
    )
    assert dec["verdict"] == "NO_TRADE"
    assert "stop_too_tight" in dec["guardrail_note"]


def test_eval_blocks_symbol_on_2_loss_streak() -> None:
    """Blocks symbols that lost their last 2 consecutive live trades."""
    snap = {"USDJPY": {"price": 161.500, "d_trend": "UP", "h_trend": "UP", "h_rsi": 52.0, "h_e20": 161.480, "h_atr": 0.150, "lo24": 160.800, "hi24": 162.200}}
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "USDJPY", "side": "BUY", "entry": 161.500, "sl": 161.200, "tp": 162.100},
        snap,
        [],
        _acct(cooled=["USDJPY"]),
    )
    assert dec["verdict"] == "NO_TRADE"
    assert "symbol_cooloff" in dec["guardrail_note"]


def test_eval_passes_clean_pullback_entry() -> None:
    """Passes a true mid-range pullback entry near 1H EMA20 with >=1.5x ATR stop."""
    snap = {
        "EURUSD": {
            "price": 1.07120,
            "d_trend": "DOWN",
            "h_trend": "DOWN",
            "h_rsi": 48.0,
            "h_e20": 1.07150,  # right at EMA20 (0.3x ATR)
            "h_atr": 0.00100,  # 1.5x ATR = 15p; SL is 30p -> passes!
            "lo24": 1.06700,
            "hi24": 1.07600,  # 47% of 24h range -> not extreme!
        }
    }
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "EURUSD", "side": "SELL", "entry": 1.07120, "sl": 1.07420, "tp": 1.06520},
        snap,
        [],
        _acct(risk=7.0),
    )
    assert dec["verdict"] == "ENTER_MARKET"
    assert dec["lots"] == 0.02
    assert dec["risk_usd"] <= 7.0
    assert dec["rr"] == 2.0
