"""Unit tests for BG 360 AI Trade Desk guardrails and deterministic lot sizing."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bg_360_desk import (
    compute_safe_lots,
    has_imminent_high_impact,
    load_account_state,
    verify_and_sanitize_decision,
)


def _sample_snap() -> dict:
    return {
        "EURUSD": {"price": 1.0865},
        "USDJPY": {"price": 160.85},
        "USDCAD": {"price": 1.4240},
        "XAUUSD": {"price": 3800.0},
    }


def test_compute_safe_lots_respects_risk_cap() -> None:
    snap = _sample_snap()
    lots, est_risk = compute_safe_lots("EURUSD", 1.0865, 1.0885, 10.0, snap)
    assert lots == 0.04
    assert est_risk <= 10.0

    lots_jpy, risk_jpy = compute_safe_lots("USDJPY", 160.60, 160.30, 10.0, snap)
    assert lots_jpy == 0.05
    assert risk_jpy <= 10.0


def test_guardrail_blocks_imminent_high_impact_news() -> None:
    snap = _sample_snap()
    events = [
        {"utc": "2026-12-09 19:00 UTC", "mins_from_now": 20, "ccy": "USD", "impact": "High", "title": "FOMC"}
    ]
    assert has_imminent_high_impact("EURUSD", events) is not None
    acct = {"balance": 4987.0, "trailing_room": 149.3, "max_risk_usd": 10.0, "open_trades": []}
    dec = verify_and_sanitize_decision(
        {"verdict": "ENTER", "symbol": "EURUSD", "side": "SELL", "entry": 1.0910, "sl": 1.0930, "tp": 1.0860},
        snap,
        events,
        acct,
    )
    assert dec["verdict"] == "NO_TRADE"
    assert "news blackout" in dec["guardrail_note"].lower()


def test_guardrail_enforces_min_rr_and_valid_enter() -> None:
    snap = _sample_snap()
    acct = {"balance": 4987.0, "trailing_room": 149.3, "max_risk_usd": 10.0, "open_trades": []}

    # Low R:R rejected
    bad = verify_and_sanitize_decision(
        {"verdict": "ENTER", "symbol": "USDJPY", "side": "BUY", "entry": 160.60, "sl": 160.30, "tp": 160.85},
        snap,
        [],
        acct,
    )
    assert bad["verdict"] == "NO_TRADE"

    # Valid A+ setup passes with deterministic lot sizing
    good = verify_and_sanitize_decision(
        {"verdict": "ENTER_MARKET", "symbol": "USDJPY", "side": "BUY", "entry": 160.60, "sl": 160.30, "tp": 161.25},
        snap,
        [],
        acct,
    )
    assert good["verdict"] == "ENTER_MARKET"
    assert good["lots"] == 0.05
    assert good["risk_usd"] <= 10.0
    assert good["rr"] >= 2.0

    # Valid PLACE_LIMIT pullback ticket also passes deterministic lot sizing
    lim = verify_and_sanitize_decision(
        {"verdict": "PLACE_LIMIT", "symbol": "EURUSD", "side": "SELL", "entry": 1.0830, "sl": 1.0860, "tp": 1.0760},
        snap,
        [],
        acct,
    )
    assert lim["verdict"] == "PLACE_LIMIT"
    assert lim["lots"] == 0.03
    assert lim["risk_usd"] <= 10.0


def test_market_hours_guard_blocks_weekends() -> None:
    from datetime import datetime, timezone
    from bg_360_desk import is_market_open_for_scan

    sat = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
    fri_late = datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)
    mon_london = datetime(2026, 12, 14, 8, 30, tzinfo=timezone.utc)
    assert is_market_open_for_scan(sat)[0] is False
    assert is_market_open_for_scan(fri_late)[0] is False
    assert is_market_open_for_scan(mon_london)[0] is True


def test_load_account_state_reads_journal(tmp_path: Path) -> None:
    p = tmp_path / "manual_trades.jsonl"
    p.write_text(
        json.dumps({"status": "closed", "balance_after_close": 4987.0, "net_pnl_usd": -18.64}) + "\n",
        encoding="utf-8",
    )
    st = load_account_state(p)
    assert st["balance"] == 4987.0
    assert st["max_risk_usd"] == 10.0
