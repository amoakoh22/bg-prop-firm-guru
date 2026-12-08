"""Unit tests for bg_signal_alerter.py (EURUSD London ORB zero-MT5 signal alerts)."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bg_signal_alerter as alerter


def _utc(y, m, d, h, mn):
    return int(dt.datetime(y, m, d, h, mn, tzinfo=dt.timezone.utc).timestamp())


def test_compute_eurusd_lots():
    # 20 pips SL = $200/lot + $5 comm = $205/lot -> $20 / $205 = 0.097 -> 0.09 lots
    assert alerter.compute_eurusd_lots(0.0020, risk_usd=20.0) == 0.09
    # 10 pips SL = $100/lot + $5 comm = $105/lot -> $20 / $105 = 0.190 -> 0.19 lots
    assert alerter.compute_eurusd_lots(0.0010, risk_usd=20.0) == 0.19


def test_signal_fires_once_and_sends_exit_reminder():
    # Build 12 M5 bars for 08:00-08:55 UTC (winter = London GMT) with range 1.0800 - 1.0810
    bars = [(_utc(2026, 12, 8, 8, m), 1.0805, 1.0810, 1.0800, 1.0805) for m in range(0, 60, 5)]
    # Add 09:00 UTC breakout bar closing above 1.0810 at 1.0815
    bars.append((_utc(2026, 12, 8, 9, 0), 1.0806, 1.0816, 1.0805, 1.0815))

    sent = []

    def fake_alert(title, body, tags):
        sent.append((title, body, tags))
        return True

    state = {"signals": {}, "exit_reminders": {}}
    st1 = alerter.check_once(
        state=state,
        now_utc=_utc(2026, 12, 8, 9, 6),
        risk_usd=20.0,
        fetch_fn=lambda: bars,
        alert_fn=fake_alert,
    )
    assert st1 == "signal_sent"
    assert len(sent) == 1
    assert "EURUSD BUY" in sent[0][0]
    assert "SL " in sent[0][0] and "TP " in sent[0][0]
    assert "lots | SL " in sent[0][1] and "TP " in sent[0][1]

    # Second check same morning must NOT re-alert
    st2 = alerter.check_once(
        state=state,
        now_utc=_utc(2026, 12, 8, 9, 10),
        risk_usd=20.0,
        fetch_fn=lambda: bars,
        alert_fn=fake_alert,
    )
    assert st2 == "already_signaled_today"
    assert len(sent) == 1

    # 19:55 UTC check sends 20:00 UTC time-exit reminder once
    st3 = alerter.check_once(
        state=state,
        now_utc=_utc(2026, 12, 8, 19, 55),
        risk_usd=20.0,
        fetch_fn=lambda: bars,
        alert_fn=fake_alert,
    )
    assert st3 == "exit_reminder_sent"
    assert len(sent) == 2
    assert "EXIT REMINDER" in sent[1][0]
