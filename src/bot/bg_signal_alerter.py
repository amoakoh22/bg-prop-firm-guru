#!/usr/bin/env python3
"""Zero-MT5, Zero-US-IP Signal Alerter for BG Prop Firm Guru (EURUSD London ORB).

Fetches live public M5 EURUSD=X candles (Yahoo Finance Chart API), runs the exact
src/bot/london_orb.py opening-range breakout & $20 risk lot-sizing math, and pushes
copy-pasteable manual MT5 Mobile trade tickets via ntfy.sh (NTFY_TOPIC) and/or
Telegram (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID).

Never connects to BlueGuardian-Server or MetaTrader 5.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BOT_DIR = Path(os.environ.get("BG_BOT_DIR") or Path(__file__).resolve().parent)
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

import london_orb

YAHOO_EURUSD_M5_URL = "https://query1.finance.yahoo.com/v8/finance/chart/EURUSD=X?interval=5m&range=2d"
PIP_SIZE = 0.0001
PIP_VALUE_PER_LOT = 10.0  # $10/pip per 1.00 standard lot on EURUSD


def _https_urlopen(req: urllib.request.Request, timeout: int = 15) -> bytes:
    parsed = urllib.parse.urlparse(req.full_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Only https:// URLs are permitted")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - scheme validated as https
        return resp.read()


def log(msg: str) -> None:
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{ts}] {msg}", flush=True)


def fetch_eurusd_m5_bars(url: str = YAHOO_EURUSD_M5_URL) -> list[tuple[int, float, float, float, float]]:
    """Fetch public M5 EURUSD bars as [(utc_epoch, o, h, l, c), ...]."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = _https_urlopen(req, timeout=15)
    data = json.loads(raw.decode("utf-8"))
    res = data["chart"]["result"][0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    bars = []
    for t, o, h, l, c in zip(ts, q["open"], q["high"], q["low"], q["close"]):
        if None in (o, h, l, c):
            continue
        bars.append((int(t), float(o), float(h), float(l), float(c)))
    return bars


def compute_eurusd_lots(sl_dist: float, risk_usd: float = london_orb.RISK_USD) -> float:
    """Compute exact MT5 lot size (0.01 step) for EURUSD including $5/lot commission."""
    sl_pips = sl_dist / PIP_SIZE
    stop_one_lot = sl_pips * PIP_VALUE_PER_LOT
    return london_orb.lots_for(risk_usd, stop_one_lot, 0.01, 0.01, 100.0, london_orb.COMMISSION_LOT)


def format_signal_message(sig: dict, lday: dt.date, risk_usd: float = london_orb.RISK_USD) -> tuple[str, str]:
    side = "BUY" if sig["side"] > 0 else "SELL"
    entry = sig["signal_price"]
    sl = sig["sl"]
    tp = sig["tp"]
    sl_pips = abs(entry - sl) / PIP_SIZE
    tp_pips = abs(tp - entry) / PIP_SIZE
    lots = compute_eurusd_lots(abs(entry - sl), risk_usd=risk_usd)
    rng_pips = (sig["range_hi"] - sig["range_lo"]) / PIP_SIZE

    title = f"BG SIGNAL: EURUSD {side} ({lots:.2f} lots)"
    body = (
        f"MT5 Mobile Manual Ticket — {lday.isoformat()}\n"
        f"Symbol: EURUSD\n"
        f"Action: {side}\n"
        f"Lots:   {lots:.2f} (risk ~${risk_usd:.0f} incl. comm)\n"
        f"Entry:  ~{entry:.5f}\n"
        f"SL:     {sl:.5f} ({sl_pips:.1f} pips)\n"
        f"TP:     {tp:.5f} ({tp_pips:.1f} pips, 2.0R)\n"
        f"Range:  {sig['range_lo']:.5f} - {sig['range_hi']:.5f} ({rng_pips:.1f} pips)\n"
        f"Rule:   Close manually at 20:00 UTC if still open."
    )
    return title, body


def send_alert(title: str, body: str, tags: str = "chart_with_upwards_trend") -> bool:
    """Send push notification via ntfy.sh (NTFY_TOPIC) and/or Telegram if configured."""
    sent = False
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if topic:
        safe_topic = urllib.parse.quote(topic, safe="-_")
        url = f"https://ntfy.sh/{safe_topic}"
        req = urllib.request.Request(
            url,
            data=body.encode("utf-8"),
            headers={"Title": title, "Priority": "high", "Tags": tags},
            method="POST",
        )
        try:
            _https_urlopen(req, timeout=10)
            log("ALERT_SENT via ntfy.sh")
            sent = True
        except Exception as ex:
            log(f"NTFY_ERR: {type(ex).__name__}")

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
        payload = urllib.parse.urlencode({"chat_id": tg_chat, "text": f"{title}\n\n{body}"}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        try:
            _https_urlopen(req, timeout=10)
            log("ALERT_SENT via Telegram")
            sent = True
        except Exception as ex:
            log(f"TELEGRAM_ERR: {type(ex).__name__}")

    if not topic and not (tg_token and tg_chat):
        log("ALERT_CHANNEL_UNCONFIGURED: set NTFY_TOPIC (or TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID) in GitHub Secrets")
    return sent


def load_state(path: Path) -> dict:
    if not path.exists():
        return {"signals": {}, "exit_reminders": {}}
    try:
        st = json.loads(path.read_text(encoding="utf-8"))
        st.setdefault("signals", {})
        st.setdefault("exit_reminders", {})
        return st
    except Exception:
        return {"signals": {}, "exit_reminders": {}}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def check_once(
    *,
    state: dict,
    now_utc: float,
    risk_usd: float,
    fetch_fn=fetch_eurusd_m5_bars,
    alert_fn=send_alert,
) -> str:
    """Evaluate EURUSD London ORB once. Returns status string."""
    lday = london_orb.london_local(now_utc).date()
    day_key = lday.isoformat()
    utc_hour = dt.datetime.fromtimestamp(now_utc, dt.timezone.utc).hour

    # 20:00 UTC time-exit reminder if a signal fired today
    if utc_hour >= 19 and day_key in state["signals"] and day_key not in state["exit_reminders"]:
        prev = state["signals"][day_key]
        title = f"BG EXIT REMINDER: EURUSD {prev['side']} (20:00 UTC)"
        body = (
            f"20:00 UTC London ORB deadline approaching for today's EURUSD {prev['side']} signal "
            f"(entry ~{prev['entry']:.5f}). Close manually on MT5 Mobile if still open."
        )
        alert_fn(title, body, "alarm_clock")
        state["exit_reminders"][day_key] = dt.datetime.fromtimestamp(now_utc, dt.timezone.utc).isoformat()
        return "exit_reminder_sent"

    if day_key in state["signals"]:
        return "already_signaled_today"

    bars = fetch_fn()
    if not bars:
        return "no_bars"

    rng = london_orb.opening_range(bars, lday)
    if not rng:
        return "range_not_ready"

    closed = [b for b in bars if b[0] + 300 <= now_utc]
    sig = london_orb.breakout(
        closed,
        lday,
        rng,
        atr=0.0,
        buffer=london_orb.MAIN["buffer"],
        stop=london_orb.MAIN["stop"],
        target_r=london_orb.MAIN["target_r"],
    )
    if not sig:
        return "no_breakout_yet"

    title, body = format_signal_message(sig, lday, risk_usd=risk_usd)
    log("SIGNAL_TRIGGERED:\n" + body)
    tags = "chart_with_upwards_trend" if sig["side"] > 0 else "chart_with_downwards_trend"
    alert_fn(title, body, tags)
    state["signals"][day_key] = {
        "side": "BUY" if sig["side"] > 0 else "SELL",
        "entry": sig["signal_price"],
        "sl": sig["sl"],
        "tp": sig["tp"],
        "signal_close_utc": sig["signal_close_utc"],
    }
    return "signal_sent"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="BG Prop Firm Guru EURUSD London ORB Signal Alerter (Zero-MT5)")
    p.add_argument("--duration-minutes", type=float, default=0.0, help="Poll for N minutes (0 = single check)")
    p.add_argument("--interval", type=int, default=60, help="Seconds between polls (default 60)")
    p.add_argument("--risk-usd", type=float, default=london_orb.RISK_USD, help="Dollar risk per trade (default 20)")
    p.add_argument("--test-alert", action="store_true", help="Send a test alert to verify phone notifications")
    p.add_argument("--state-file", type=str, default=str(BOT_DIR / "logs" / "signal_state.json"))
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.test_alert:
        bars = fetch_eurusd_m5_bars()
        last_px = bars[-1][4] if bars else 0.0
        title = "BG Signal Alerter TEST OK"
        body = (
            f"Zero-MT5 EURUSD London ORB alerter is LIVE.\n"
            f"Latest EURUSD=X M5 close: {last_px:.5f} ({len(bars)} bars fetched).\n"
            f"Live alerts fire Mon-Fri 08:55-12:05 London time (EURUSD only, ${args.risk_usd:.0f} risk)."
        )
        log(body)
        send_alert(title, body, "white_check_mark")
        return 0

    state_path = Path(args.state_file)
    state = load_state(state_path)
    deadline = time.monotonic() + args.duration_minutes * 60.0 if args.duration_minutes > 0 else None
    polls = 0

    log(f"ALERTER_START duration_min={args.duration_minutes} interval_s={args.interval} risk_usd={args.risk_usd}")
    while True:
        try:
            status = check_once(state=state, now_utc=time.time(), risk_usd=args.risk_usd)
            polls += 1
            if polls == 1 or status in ("signal_sent", "exit_reminder_sent"):
                log(f"POLL_{polls} status={status}")
            save_state(state_path, state)
            if status in ("signal_sent", "exit_reminder_sent", "already_signaled_today"):
                if status == "signal_sent" or (status == "already_signaled_today" and dt.datetime.now(dt.timezone.utc).hour < 19):
                    log("Daily EURUSD signal already handled — exiting early.")
                    break
                if status == "exit_reminder_sent":
                    break
        except Exception as ex:
            log(f"POLL_ERR: {type(ex).__name__}: {str(ex)[:200]}")

        if deadline is None or time.monotonic() >= deadline:
            break
        time.sleep(max(5, min(args.interval, int(deadline - time.monotonic()) + 1)))

    log(f"ALERTER_END polls={polls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
