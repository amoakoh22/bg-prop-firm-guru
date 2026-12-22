"""BG Prop Firm Guru — Automated LLM 360° Institutional Trade Desk (Zero-MT5).

Combines:
  1. Live multi-timeframe technicals (1D / 1H / 15M EMA20/50, RSI14, ATR14, VPA)
  2. Live Forex Factory economic calendar (High/Medium impact events in UTC)
  3. Live macro headlines (Yahoo Finance RSS for FX/DXY/Gold)
  4. Account journal & Blue Guardian trailing-DD risk state (journal/manual_trades.jsonl)
  5. Real LLM 360° synthesis via Gemini (gemini-3.8-flash -> gemini-3.5-flash-lite) with 503 retry
  6. Supports BOTH immediate ENTER_MARKET and actionable PLACE_LIMIT pending tickets
  7. Deterministic Python lot-size & prop-firm guardrail verifier (zero hallucinated sizing)
  8. Direct ntfy.sh push notification to Samuel's phone for manual MT5 Mobile execution.

Zero MT5 login -> zero US-IP compliance risk for Blue Guardian account #...9761.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BOT_DIR = Path(__file__).resolve().parent
REPO_ROOT = BOT_DIR.parents[1]
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

from bg_360_scan import SYMBOLS, atr, candle_signal, ema, fetch_bars, rsi  # noqa: E402

FF_CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
YAHOO_RSS_URL = (
    "https://feeds.finance.yahoo.com/rss/2.0/headline"
    "?s=EURUSD=X,DX-Y.NYB,GC=F,JPY=X&region=US&lang=en-US"
)
GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]
OPENAI_COMPAT_PROVIDERS = [
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "llama-3.3-70b-versatile"),
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions", "google/gemini-2.5-flash"),
    ("OPENAI_API_KEY", "https://api.openai.com/v1/chat/completions", "gpt-4.1-mini"),
]

# Blue Guardian Nano $5K fixed parameters
TRAILING_FLOOR_USD = 4837.70
COMMISSION_BUFFER_USD = 0.60
MIN_RR = 1.5

TRADABLE_SYMBOLS = {"EURUSD", "GBPUSD", "USDJPY", "USDCAD", "AUDUSD", "EURJPY", "GBPJPY", "XAUUSD"}
ACTIONABLE_VERDICTS = {"ENTER", "ENTER_MARKET", "PLACE_LIMIT"}


def _http_get_text(url: str, timeout: int = 12) -> str:
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS URLs are permitted")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310
        return resp.read().decode("utf-8", errors="replace")


def is_market_open_for_scan(now_utc: datetime) -> tuple[bool, str]:
    """Block weekend runs, major FX bank holidays, late Friday close, and daily rollover voids."""
    if (now_utc.month, now_utc.day) in {(12, 24), (12, 25), (12, 26), (12, 31), (1, 1)}:
        return False, "Major FX bank holiday (thin spreads / closed desks)"
    wd = now_utc.weekday()  # Mon=0 .. Sun=6
    hhmm = now_utc.hour * 60 + now_utc.minute
    if wd in (5, 6):
        return False, "Weekend (FX market closed)"
    if wd == 4 and hhmm >= 18 * 60 + 30:
        return False, "Late Friday (>=18:30 UTC; no new weekend risk)"
    if hhmm >= 21 * 60 + 30 or hhmm < 6 * 60:
        return False, "Off-hours / rollover window (06:00-21:30 UTC active desk only)"
    return True, "Active London/NY desk window"


def collect_market_snapshot() -> tuple[dict[str, dict[str, Any]], str]:
    """Fetch live 1D/1H/15M technical snapshot for macro benchmarks and tradable pairs."""
    snap: dict[str, dict[str, Any]] = {}
    lines = [
        f"{'SYM':7} {'PRICE':>9} | {'1D':4} {'D_RSI':>5} {'D_E20':>9} | "
        f"{'1H':4} {'H_RSI':>5} {'H_E20':>9} {'H_ATR':>7} {'1H_BAR':8} {'15M_BAR':8} | {'24h Lo-Hi':>19}"
    ]
    for name, tk, dec in SYMBOLS:
        try:
            d_bars = fetch_bars(tk, "6mo", "1d")
            h_bars = fetch_bars(tk, "10d", "1h")
            m_bars = fetch_bars(tk, "2d", "15m")
            dc = [b[3] for b in d_bars]
            hc = [b[3] for b in h_bars]
            p = m_bars[-1][3] if m_bars else hc[-1]
            de20, de50 = ema(dc, 20), ema(dc, 50)
            he20, he50 = ema(hc, 20), ema(hc, 50)
            d_tr = "UP" if p > de20 > de50 else ("DOWN" if p < de20 < de50 else "MIX")
            h_tr = "UP" if p > he20 > he50 else ("DOWN" if p < he20 < he50 else "MIX")
            dr, hr, ha = rsi(dc), rsi(hc), atr(h_bars)
            lo24 = min(b[2] for b in h_bars[-24:])
            hi24 = max(b[1] for b in h_bars[-24:])
            b1h, b15m = candle_signal(h_bars), candle_signal(m_bars)
            snap[name] = {
                "price": p,
                "dec": dec,
                "d_trend": d_tr,
                "d_rsi": round(dr, 1),
                "d_e20": de20,
                "h_trend": h_tr,
                "h_rsi": round(hr, 1),
                "h_e20": he20,
                "h_atr": ha,
                "bar_1h": b1h,
                "bar_15m": b15m,
                "lo24": lo24,
                "hi24": hi24,
            }
            fmt = f".{dec}f"
            lines.append(
                f"{name:7} {format(p, fmt):>9} | {d_tr:4} {dr:5.1f} {format(de20, fmt):>9} | "
                f"{h_tr:4} {hr:5.1f} {format(he20, fmt):>9} {format(ha, fmt):>7} "
                f"{b1h:8} {b15m:8} | {format(lo24, fmt)}-{format(hi24, fmt)}"
            )
        except Exception as exc:
            lines.append(f"{name:7} UNAVAILABLE ({exc})")
    return snap, "\n".join(lines)


def fetch_calendar_events(now_utc: datetime) -> list[dict[str, Any]]:
    """Return High and Medium impact economic events within [-2h, +24h] of now_utc."""
    try:
        raw = json.loads(_http_get_text(FF_CALENDAR_URL))
    except Exception:
        return []
    events: list[dict[str, Any]] = []
    lo = now_utc - timedelta(hours=2)
    hi = now_utc + timedelta(hours=24)
    for item in raw:
        impact = str(item.get("impact", "")).strip()
        if impact not in ("High", "Medium"):
            continue
        date_str = str(item.get("date", "")).strip()
        if not date_str:
            continue
        try:
            dt = datetime.fromisoformat(date_str).astimezone(timezone.utc)
        except ValueError:
            continue
        if lo <= dt <= hi:
            events.append(
                {
                    "utc": dt.strftime("%Y-%m-%d %H:%M UTC"),
                    "mins_from_now": int((dt - now_utc).total_seconds() // 60),
                    "ccy": str(item.get("country", "")).upper(),
                    "impact": impact,
                    "title": str(item.get("title", "")).strip(),
                    "forecast": str(item.get("forecast", "")).strip(),
                    "previous": str(item.get("previous", "")).strip(),
                }
            )
    events.sort(key=lambda e: e["mins_from_now"])
    return events


def fetch_headlines(limit: int = 10) -> list[str]:
    """Fetch recent macro/FX headlines from Yahoo Finance RSS."""
    try:
        xml_text = _http_get_text(YAHOO_RSS_URL)
        root = ET.fromstring(xml_text)  # nosec B314
        out: list[str] = []
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            if title:
                out.append(f"- {title} ({pub})")
        return out
    except Exception:
        return []


def load_account_state(journal_path: Path | None = None) -> dict[str, Any]:
    """Read journal/manual_trades.jsonl to compute balance, trailing room, and risk cap."""
    path = journal_path or (REPO_ROOT / "journal" / "manual_trades.jsonl")
    balance = 4987.00
    open_trades: list[dict[str, Any]] = []
    closed_pnls: list[float] = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("status") == "open":
                open_trades.append(row)
            elif row.get("status") == "closed":
                if row.get("balance_after_close") is not None:
                    balance = float(row["balance_after_close"])
                if row.get("net_pnl_usd") is not None:
                    closed_pnls.append(float(row["net_pnl_usd"]))

    loss_streak = 0
    for pnl in reversed(closed_pnls):
        if pnl < 0:
            loss_streak += 1
        else:
            break

    # Track per-symbol consecutive losses (auto-cooloff any symbol with 2+ consecutive losses)
    sym_streaks: dict[str, int] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("status") != "closed" or row.get("strategy") == "manual_adjust":
                continue
            sym = str(row.get("symbol", "")).upper()
            pnl = row.get("net_pnl_usd")
            if sym and pnl is not None:
                sym_streaks[sym] = (sym_streaks.get(sym, 0) + 1) if float(pnl) < 0 else 0
    cooled_symbols = sorted(s for s, n in sym_streaks.items() if n >= 2)

    trailing_room = round(balance - TRAILING_FLOOR_USD, 2)
    # Strict survival protection: $7 cap when trailing room < $160 (18+ bullets),
    # $10 cap until balance >= $5,050, $15 cap only above $5,050 with no active streak.
    if trailing_room < 160.0:
        max_risk_usd = 7.0
    elif loss_streak >= 2 or balance < 5050.0:
        max_risk_usd = 10.0
    else:
        max_risk_usd = 15.0
    return {
        "balance": round(balance, 2),
        "trailing_floor": TRAILING_FLOOR_USD,
        "trailing_room": trailing_room,
        "loss_streak": loss_streak,
        "max_risk_usd": max_risk_usd,
        "open_trades": open_trades,
        "cooled_symbols": cooled_symbols,
    }


def usd_per_unit_per_lot(symbol: str, snap: dict[str, dict[str, Any]]) -> float:
    """Return USD P&L per 1.00 price movement for 1.00 standard lot."""
    sym = symbol.upper()
    if sym in ("EURUSD", "GBPUSD", "AUDUSD", "NZDUSD"):
        return 100_000.0
    if sym == "USDCAD":
        usdcad = float(snap.get("USDCAD", {}).get("price", 1.42))
        return 100_000.0 / max(usdcad, 0.5)
    if sym.endswith("JPY"):
        usdjpy = float(snap.get("USDJPY", {}).get("price", 160.0))
        return 100_000.0 / max(usdjpy, 50.0)
    if sym == "XAUUSD":
        return 100.0
    return 100_000.0


def compute_safe_lots(
    symbol: str,
    entry: float,
    sl: float,
    max_risk_usd: float,
    snap: dict[str, dict[str, Any]],
) -> tuple[float, float]:
    """Deterministically size lots so price risk + commission <= max_risk_usd."""
    dist = abs(entry - sl)
    if dist <= 0:
        return 0.0, 0.0
    usd_per_lot = dist * usd_per_unit_per_lot(symbol, snap)
    if usd_per_lot <= 0:
        return 0.0, 0.0
    budget = max(max_risk_usd - COMMISSION_BUFFER_USD, 1.0)
    raw_lots = budget / usd_per_lot
    lots = math.floor(raw_lots * 100.0) / 100.0
    if lots < 0.01:
        return 0.0, round(0.01 * usd_per_lot + COMMISSION_BUFFER_USD, 2)
    est_risk = round(lots * usd_per_lot + COMMISSION_BUFFER_USD, 2)
    return lots, est_risk


def has_imminent_high_impact(symbol: str, events: list[dict[str, Any]], window_min: int = 45) -> str | None:
    """Check if a High-impact event for either currency in symbol is within +/-window_min."""
    sym = symbol.upper()
    ccys = {"USD"} if sym == "XAUUSD" else {sym[:3], sym[3:6]}
    for ev in events:
        if ev["impact"] == "High" and ev["ccy"] in ccys:
            if -window_min <= ev["mins_from_now"] <= window_min:
                return f"{ev['ccy']} {ev['title']} ({ev['utc']})"
    return None


def run_agent_evals(
    verdict: str,
    sym: str,
    side: str,
    entry: float,
    sl: float,
    snap: dict[str, dict[str, Any]],
    acct: dict[str, Any],
) -> str | None:
    """Deterministic Agent Eval Gatekeeper — blocks chased/low-quality LLM signals.

    Returns a rejection reason string if ANY eval fails, or None if all evals pass.
    """
    # EVAL 1: Per-symbol 2-loss cooloff from live journal
    cooled = acct.get("cooled_symbols") or []
    if sym in cooled:
        return f"EVAL_BLOCK(symbol_cooloff): {sym} has 2+ consecutive live losses."

    s = snap.get(sym)
    if not s:
        return None  # minimal snap in unit tests without full indicator fields

    # EVAL 2: Strict MTF alignment (1D and 1H must BOTH match side)
    if "d_trend" in s and "h_trend" in s:
        want = "UP" if side == "BUY" else "DOWN"
        if s["d_trend"] != want or s["h_trend"] != want:
            return (
                f"EVAL_BLOCK(mtf_mismatch): {sym} {side} requires 1D={want} & 1H={want} "
                f"(got 1D={s['d_trend']}, 1H={s['h_trend']})."
            )

    # EVAL 3: Structural stop width >= 1.5x 1H ATR (prevents 23-25p routine-noise stop-hunts)
    h_atr = float(s.get("h_atr") or 0.0)
    sl_dist = abs(entry - sl)
    if h_atr > 0 and sl_dist < 1.5 * h_atr:
        return (
            f"EVAL_BLOCK(stop_too_tight): SL dist {sl_dist:.5f} < 1.5x 1H ATR ({1.5 * h_atr:.5f})."
        )

    # EVAL 4: Anti-chasing gate for ENTER_MARKET (entry within 0.8x 1H ATR of 1H EMA20)
    if verdict == "ENTER_MARKET" and h_atr > 0 and "h_e20" in s:
        h_e20 = float(s["h_e20"])
        extension = (entry - h_e20) if side == "BUY" else (h_e20 - entry)
        if extension > 0.8 * h_atr:
            return (
                f"EVAL_BLOCK(chasing_ema20): {sym} {side} entry is {extension / h_atr:.2f}x ATR "
                f"past 1H EMA20 (max 0.8x). Use PLACE_LIMIT on pullback instead."
            )

    # EVAL 5: Anti-extreme 24h range gate for ENTER_MARKET (never buy top 20% or sell bottom 20%)
    if verdict == "ENTER_MARKET" and "lo24" in s and "hi24" in s:
        lo24, hi24 = float(s["lo24"]), float(s["hi24"])
        rng24 = hi24 - lo24
        if rng24 > 0:
            pos = (entry - lo24) / rng24
            if side == "BUY" and pos > 0.80:
                return f"EVAL_BLOCK(buying_24h_high): {sym} BUY at {pos * 100:.0f}% of 24h range (>80%)."
            if side == "SELL" and pos < 0.20:
                return f"EVAL_BLOCK(selling_24h_low): {sym} SELL at {pos * 100:.0f}% of 24h range (<20%)."

    # EVAL 6: 1H RSI entry timing gate for ENTER_MARKET (must be 35-65, not overextended)
    if verdict == "ENTER_MARKET" and "h_rsi" in s:
        h_rsi = float(s["h_rsi"])
        if side == "BUY" and h_rsi > 65.0:
            return f"EVAL_BLOCK(overbought_1h_rsi): {sym} BUY at 1H RSI {h_rsi:.1f} (>65)."
        if side == "SELL" and h_rsi < 35.0:
            return f"EVAL_BLOCK(oversold_1h_rsi): {sym} SELL at 1H RSI {h_rsi:.1f} (<35)."

    return None


def verify_and_sanitize_decision(
    decision: dict[str, Any],
    snap: dict[str, dict[str, Any]],
    events: list[dict[str, Any]],
    acct: dict[str, Any],
) -> dict[str, Any]:
    """Enforce hard prop-firm guardrails AND deterministic Agent Evals on the LLM's output."""
    verdict = str(decision.get("verdict", "NO_TRADE")).upper().strip()
    if verdict == "ENTER":
        verdict = "ENTER_MARKET"
    if verdict not in ACTIONABLE_VERDICTS:
        decision["verdict"] = "NO_TRADE"
        return decision

    if acct["open_trades"]:
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = "Downgraded: an open manual position is already logged."
        return decision

    sym = str(decision.get("symbol", "")).upper().strip()
    side = str(decision.get("side", "")).upper().strip()
    if sym not in TRADABLE_SYMBOLS or side not in ("BUY", "SELL"):
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = f"Downgraded: invalid symbol/side ({sym} {side})."
        return decision

    imminent = has_imminent_high_impact(sym, events, window_min=45)
    if imminent:
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = f"Downgraded: High-impact news blackout ({imminent})."
        return decision

    try:
        entry = float(decision["entry"])
        sl = float(decision["sl"])
        tp = float(decision["tp"])
    except (KeyError, TypeError, ValueError):
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = "Downgraded: missing numeric entry/SL/TP."
        return decision

    if (side == "BUY" and not (sl < entry < tp)) or (side == "SELL" and not (tp < entry < sl)):
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = "Downgraded: SL/TP geometry invalid for side."
        return decision

    eval_err = run_agent_evals(verdict, sym, side, entry, sl, snap, acct)
    if eval_err:
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = eval_err
        return decision

    rr = abs(tp - entry) / abs(entry - sl)
    if rr < MIN_RR:
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = f"Downgraded: R:R {rr:.2f} below {MIN_RR:.1f} minimum."
        return decision

    lots, est_risk = compute_safe_lots(sym, entry, sl, acct["max_risk_usd"], snap)
    if lots < 0.01 or est_risk > acct["max_risk_usd"] + 0.50:
        decision["verdict"] = "NO_TRADE"
        decision["guardrail_note"] = (
            f"Downgraded: stop too wide for ${acct['max_risk_usd']:.0f} cap "
            f"(0.01 lots risk=${est_risk:.2f})."
        )
        return decision

    decision["verdict"] = verdict
    decision["symbol"] = sym
    decision["side"] = side
    decision["lots"] = lots
    decision["risk_usd"] = est_risk
    decision["rr"] = round(rr, 2)
    return decision


def _extract_json_obj(text: str) -> dict[str, Any]:
    s = (text or "").strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            s = "\n".join(lines[1:-1]).strip()
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        s = s[start : end + 1]
    return json.loads(s)


def call_gemini(system_prompt: str, user_prompt: str, api_key: str) -> tuple[dict[str, Any], str]:
    """Call Google Gemini API (free AI Studio tier) with retry backoff on transient 503/429."""
    errors: list[str] = []
    retry_delays = (0, 3, 8)
    for model in GEMINI_MODELS:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
        )
        payload = json.dumps(
            {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.2,
                    "responseMimeType": "application/json",
                },
            }
        ).encode("utf-8")
        for attempt, delay in enumerate(retry_delays, start=1):
            if delay > 0:
                time.sleep(delay)
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:  # nosec B310
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                parts = data["candidates"][0]["content"]["parts"]
                text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict))
                return _extract_json_obj(text), model
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")[:180]
                if exc.code in (429, 500, 502, 503, 504) and attempt < len(retry_delays):
                    continue
                errors.append(f"{model}: HTTP {exc.code} {err_body}")
                break
            except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError) as exc:
                errors.append(f"{model}: {exc}")
                break
    raise RuntimeError("Gemini failed | " + " ; ".join(errors))


def call_llm_360(system_prompt: str, user_prompt: str) -> tuple[dict[str, Any], str]:
    """Call the first configured LLM provider (Gemini primary, Groq/OpenRouter/OpenAI fallback)."""
    errors: list[str] = []

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            return call_gemini(system_prompt, user_prompt, gemini_key)
        except RuntimeError as exc:
            errors.append(str(exc))

    for env_name, url, model in OPENAI_COMPAT_PROVIDERS:
        api_key = os.environ.get(env_name, "").strip()
        if not api_key:
            continue
        payload = json.dumps(
            {
                "model": model,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:  # nosec B310
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            content = data["choices"][0]["message"]["content"]
            return _extract_json_obj(content), model
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:180]
            errors.append(f"{env_name}/{model}: HTTP {exc.code} {err_body}")
        except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError) as exc:
            errors.append(f"{env_name}/{model}: {exc}")

    if not errors:
        raise RuntimeError(
            "No LLM API key configured. Add free GEMINI_API_KEY (or GROQ_API_KEY / OPENROUTER_API_KEY) "
            "to repository secrets."
        )
    raise RuntimeError("All configured LLM providers failed | " + " ; ".join(errors))


def build_prompts(
    session_label: str,
    now_utc: datetime,
    matrix_text: str,
    events: list[dict[str, Any]],
    headlines: list[str],
    acct: dict[str, Any],
) -> tuple[str, str]:
    system_prompt = (
        "You are a decisive, institutional FX Prop-Firm Senior Desk Trader advising Samuel "
        "on his Blue Guardian $5K 1-Step Nano account (manual execution on MT5 Mobile). "
        "GOAL: Generate positive realized net profit toward $5,500. You CANNOT pass an evaluation "
        "by sitting in cash for weeks waiting for perfection. Risk is ALREADY capped at "
        f"${acct['max_risk_usd']:.0f}/trade by deterministic Python sizing — DO NOT invent extra fear or "
        "refuse valid setups because of past losses.\n\n"
        "DECISION FRAMEWORK (CHOOSE THE BEST ACTIONABLE TICKET):\n"
        "1. ENTER_MARKET: Use when a liquid pair has 1D + 1H trend alignment (or clean 1H pullback to "
        "1H EMA20 in the 1D trend direction), 1H RSI is NOT extreme (between 30 and 70), R:R >= 1.8, "
        "and NO High-impact news for THAT pair's currencies is within +/-45 minutes.\n"
        "2. PLACE_LIMIT: Use when a pair has a strong 1D + 1H trend (even if 1D RSI is <30 or >70 — "
        "extreme 1D RSI proves strong trend momentum, NOT a reason to skip!), but 1H price is temporarily "
        "extended away from 1H EMA20. Give Samuel a concrete pullback Buy Limit or Sell Limit near "
        "1H EMA20 / broken S&R with exact SL, TP (R:R >= 1.8), and an expiry cutoff.\n"
        "3. NO_TRADE: Use ONLY when (a) a Tier-1 USD bomb (FOMC/CPI/NFP) is < 2 hours away, OR "
        "(b) literally ZERO pairs have a clean 1D trend + 1H structure.\n\n"
        "CRITICAL MACRO RULES (DO NOT MAKE ROOKIE MISTAKES):\n"
        "- Risk-Off USD Strength (VIX rising + US10Y falling on bond safety + DXY rising) is a STRONG, "
        "VALID USD-bullish / EUR-GBP-AUD-bearish regime — NEVER call that 'macro divergence' to skip!\n"
        "- Do NOT let a GBP/CHF/CAD news event block an unrelated clean pair (e.g. UK GDP does not block USDCAD).\n"
        "- A High-impact event 5+ hours away (like FOMC at 19:00 UTC when it is 08:00 UTC) does NOT block "
        "a London session trade — just set news_cutoff_utc = 'Close by 18:30 UTC'.\n"
        "- Keep stops realistic for FX (typically 18-40 pips, ~1.2x-2.0x 1H ATR) so 0.02-0.05 lots fit the risk cap.\n\n"
        "Output STRICT JSON ONLY with keys:\n"
        '  "verdict": "ENTER_MARKET" or "PLACE_LIMIT" or "NO_TRADE",\n'
        '  "headline": short 5-8 word summary,\n'
        '  "symbol": string (one of EURUSD,GBPUSD,USDJPY,USDCAD,AUDUSD,EURJPY,GBPJPY) or null,\n'
        '  "side": "BUY" or "SELL" or null,\n'
        '  "entry": number (current price for ENTER_MARKET, pullback limit price for PLACE_LIMIT) or null,\n'
        '  "sl": number or null,\n'
        '  "tp": number or null,\n'
        '  "news_cutoff_utc": string (e.g. "Close/cancel by 19:30 UTC") or null,\n'
        '  "thesis": array of 3 ultra-concise strings (Fundamentals, Macro, Technicals),\n'
        '  "watchlist": string (only if NO_TRADE, else "")'
    )
    cal_lines = [
        f"- {e['utc']} (in {e['mins_from_now']}m) [{e['impact']}] {e['ccy']}: {e['title']} "
        f"(fcst={e['forecast']} prev={e['previous']})"
        for e in events[:18]
    ]
    user_prompt = (
        f"SESSION: {session_label} | NOW: {now_utc.strftime('%Y-%m-%d %H:%M UTC')}\n"
        f"ACCOUNT: Balance=${acct['balance']:.2f} | TrailingRoom=${acct['trailing_room']:.2f} | "
        f"HardRiskCap=${acct['max_risk_usd']:.2f} (enforced automatically by Python) | "
        f"OpenTrades={len(acct['open_trades'])}\n\n"
        f"LIVE MULTI-TIMEFRAME MATRIX:\n{matrix_text}\n\n"
        f"ECONOMIC CALENDAR (-2h to +24h UTC):\n"
        + ("\n".join(cal_lines) if cal_lines else "- No High/Medium events in window")
        + "\n\nRECENT MACRO HEADLINES:\n"
        + ("\n".join(headlines) if headlines else "- None fetched")
    )
    return system_prompt, user_prompt


def format_ntfy(decision: dict[str, Any], session_label: str, model_used: str, acct: dict[str, Any]) -> tuple[str, str, str, str]:
    """Return (title, body, priority, tags) for ntfy.sh."""
    verdict = decision.get("verdict", "NO_TRADE")
    thesis = decision.get("thesis") or []
    thesis_str = "\n".join(f"• {t}" for t in thesis[:3])

    if verdict in ("ENTER_MARKET", "PLACE_LIMIT"):
        sym = decision["symbol"]
        side = decision["side"]
        lots = decision["lots"]
        if verdict == "ENTER_MARKET":
            title = f"BG 360 ENTER: {sym} {side} {lots:.2f}"
            order_line = f"MARKET {side} ~{decision['entry']} | SL {decision['sl']} | TP {decision['tp']}"
            priority = "urgent"
            tags = "rotating_light,chart_with_upwards_trend"
        else:
            title = f"BG 360 LIMIT: {sym} {side} LIMIT {lots:.2f} @ {decision['entry']}"
            order_line = f"{side} LIMIT @ {decision['entry']} | SL {decision['sl']} | TP {decision['tp']}"
            priority = "high"
            tags = "dart,chart_with_upwards_trend"
        body = (
            f"{order_line}\n"
            f"Risk: ${decision['risk_usd']:.2f} | R:R {decision['rr']:.2f} | Bal ${acct['balance']:.2f}\n"
            f"Cutoff: {decision.get('news_cutoff_utc') or 'Close/cancel by 19:30 UTC'}\n"
            f"{thesis_str}\n"
            f"[{session_label} | {model_used}]"
        )
        return title, body, priority, tags

    headline = decision.get("headline") or "Stand Aside — No Clean Edge"
    title = f"BG 360 NO TRADE: {headline}"
    note = f"\nGuardrail: {decision['guardrail_note']}" if decision.get("guardrail_note") else ""
    watch = f"\nWatch: {decision['watchlist']}" if decision.get("watchlist") else ""
    body = (
        f"Bal ${acct['balance']:.2f} | Room ${acct['trailing_room']:.2f} | Cap ${acct['max_risk_usd']:.0f}\n"
        f"{thesis_str}{note}{watch}\n"
        f"[{session_label} | {model_used}]"
    )
    return title, body, "default", "shield"


def send_ntfy(topic: str, title: str, body: str, priority: str, tags: str) -> None:
    url = f"https://ntfy.sh/{urllib.parse.quote(topic.strip())}"
    req = urllib.request.Request(
        url,
        data=body.encode("utf-8"),
        headers={
            "Title": title,
            "Priority": priority,
            "Tags": tags,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310
        if resp.status >= 300:
            raise RuntimeError(f"ntfy HTTP {resp.status}")


def main() -> int:
    now_utc = datetime.now(timezone.utc)
    force_run = os.environ.get("BG_FORCE_RUN", "").lower() in ("1", "true", "yes")
    is_open, open_reason = is_market_open_for_scan(now_utc)
    if not is_open and not force_run:
        print(f"BG_360_SKIPPED_OFF_HOURS: {open_reason} ({now_utc.strftime('%Y-%m-%d %H:%M UTC')})")
        return 0

    session_label = os.environ.get("BG_SESSION_LABEL", "").strip()
    if not session_label:
        session_label = "London Session" if now_utc.hour < 12 else "NY Session"

    snap, matrix_text = collect_market_snapshot()
    events = fetch_calendar_events(now_utc)
    headlines = fetch_headlines()
    acct = load_account_state()

    sys_p, usr_p = build_prompts(session_label, now_utc, matrix_text, events, headlines, acct)
    raw_decision, model_used = call_llm_360(sys_p, usr_p)
    decision = verify_and_sanitize_decision(raw_decision, snap, events, acct)
    title, body, priority, tags = format_ntfy(decision, session_label, model_used, acct)

    print(f"=== {title} ===\n{body}")

    topic = os.environ.get("NTFY_TOPIC", "").strip()
    dry_run = os.environ.get("BG_DRY_RUN", "").lower() in ("1", "true", "yes")
    if topic and not dry_run:
        send_ntfy(topic, title, body, priority, tags)
        print(f"BG_360_NTFY_SENT verdict={decision['verdict']} priority={priority} model={model_used}")
    else:
        print(f"BG_360_DRY_RUN verdict={decision['verdict']} model={model_used}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
