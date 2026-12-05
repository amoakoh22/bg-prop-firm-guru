#!/usr/bin/env python3
"""Builds C:\\BG\\bot\\dashboard\\data\\data.json (and data.js) for the BG Prop Firm Guru KPI dashboard.

Read-only on bot state/logs. Never writes login, server, passwords, or secrets.
"""
import glob
import json
import os
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get("BG_BOT_DIR") or Path(__file__).resolve().parent)
OUT = ROOT / "dashboard" / "data"


def accra_day(utc_epoch: float) -> str:
    return (datetime.fromtimestamp(utc_epoch, timezone.utc) + timedelta(hours=2)).date().isoformat()


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def read_jsonl(path: Path) -> list:
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = read_json(ROOT / "config.json", {})
    st = read_json(ROOT / "state.json", {})
    orb_st = read_json(ROOT / "orb_state.json", {})

    sums = sorted(glob.glob(str(ROOT / "logs" / "summary-*.json")), key=os.path.getmtime)
    latest_sum = read_json(Path(sums[-1]), {}) if sums else {}
    sum_age = round(time.time() - os.path.getmtime(sums[-1])) if sums else None
    orb = latest_sum.get("orb") or {}

    balance = latest_sum.get("balance") or orb.get("balance") or st.get("last_balance") or 5000.0
    equity = latest_sum.get("equity") or orb.get("equity") or st.get("last_equity") or balance
    anchor = st.get("anchor")
    high = st.get("high") or 5000.0
    daily_floor = round(anchor - 200.0, 2) if anchor is not None else None
    trailing_floor = round(min(5000.0, max(5000.0, float(high)) - 300.0), 2)

    paper_rows = read_jsonl(ROOT / "logs" / "paper_trades.jsonl")
    broker_rows = read_jsonl(ROOT / "logs" / "broker_trades.jsonl")
    live_exits = broker_rows if broker_rows else [r for r in paper_rows if r.get("event") == "exit" and r.get("mode") == "live"]
    live_entries = [r for r in paper_rows if r.get("event") == "entry" and r.get("mode") == "live"]
    rejections = [r for r in paper_rows if r.get("event") == "entry_rejected"][-10:]

    days = defaultdict(float)
    wins = 0
    losses = 0
    gross_win = 0.0
    gross_loss = 0.0
    cum = 0.0
    curve = [{"t": "Start", "cum": 0.0}]
    trades_out = []

    for r in live_exits:
        usd = float(r.get("usd", 0.0))
        cum = round(cum + usd, 2)
        if usd >= 0:
            wins += 1
            gross_win += usd
        else:
            losses += 1
            gross_loss += abs(usd)
        exit_utc = r.get("exit_utc", "")
        try:
            t_epoch = datetime.fromisoformat(exit_utc).timestamp()
            days[accra_day(t_epoch)] += usd
        except Exception:
            pass
        curve.append({"t": exit_utc[:16].replace("T", " "), "cum": cum})
        trades_out.append({
            "symbol": r.get("symbol"),
            "side": r.get("side"),
            "variant": r.get("variant"),
            "lots": r.get("lots"),
            "usd": round(usd, 2),
            "R": r.get("R"),
            "reason": r.get("reason"),
            "held_s": r.get("held_s"),
            "exit_utc": exit_utc,
        })

    total_trades = wins + losses
    win_rate = round((wins / total_trades) * 100, 1) if total_trades else 0.0
    pf = round(gross_win / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
    total_realized = round(sum(days.values()), 2)
    best_day = max(days, key=days.get) if days else None
    best_day_val = round(days[best_day], 2) if best_day else 0.0
    best_pct = round((best_day_val / total_realized) * 100, 1) if (best_day and total_realized > 0) else None
    consistency_met = bool(best_pct is not None and best_pct < 50.0)

    wd_rows = read_jsonl(ROOT / "logs" / "autotrade_watchdog.jsonl")

    payload = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live": bool(cfg.get("LIVE")),
        "phase": cfg.get("PHASE", "evaluation"),
        "kill_file": (ROOT / "KILL").exists(),
        "summary_age_s": sum_age,
        "mode": latest_sum.get("mode"),
        "trade_allowed": orb.get("trade_allowed"),
        "orb_error": latest_sum.get("orb_error"),
        "kpis": {
            "balance": round(float(balance), 2),
            "equity": round(float(equity), 2),
            "net_pnl": round(cum, 2),
            "win_rate": win_rate,
            "wins": wins,
            "losses": losses,
            "total_trades": total_trades,
            "profit_factor": pf,
            "target": 5500.0,
            "to_target": round(5500.0 - float(balance), 2),
            "daily_floor": daily_floor,
            "room_daily": round(float(equity) - daily_floor, 2) if daily_floor is not None else None,
            "trailing_floor": trailing_floor,
            "room_trailing": round(float(equity) - trailing_floor, 2),
            "best_day": best_day,
            "best_day_pct": best_pct,
            "consistency_met": consistency_met,
        },
        "daily_accra": [{"day": k, "pnl": round(v, 2)} for k, v in sorted(days.items())],
        "curve": curve,
        "recent_trades": list(reversed(trades_out[-20:])),
        "rejections": [
            {"utc": r.get("utc"), "symbol": r.get("symbol"), "reasons": r.get("reasons")}
            for r in reversed(rejections)
        ],
        "strategies": {
            "london_orb": {
                "magic": 619001,
                "symbols": ["EURUSD", "US30"],
                "risk_usd": 20.0,
            },
            "nas_overnight": {
                "magic": 619002,
                "symbol": "NAS100",
                "armed": bool((latest_sum.get("nas") or {}).get("armed", orb_st.get("nas_armed"))),
            },
        },
        "watchdog_last": wd_rows[-1] if wd_rows else None,
        "live_entries_logged": len(live_entries),
    }

    txt = json.dumps(payload, indent=2)
    (OUT / "data.json").write_text(txt, encoding="utf-8")
    (OUT / "data.js").write_text(f"window.BG_DATA = {txt};\n", encoding="utf-8")
    print(f"Built {OUT / 'data.json'} (trades={total_trades}, net={cum:+.2f})")


if __name__ == "__main__":
    main()
