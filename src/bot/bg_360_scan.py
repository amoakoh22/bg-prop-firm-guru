"""Live multi-timeframe technical & macro tape scanner for BG 360 AI Trade Desk.

Pure Python stdlib (no MT5 login, zero US-IP broker footprint).
Fetches public Yahoo Finance chart bars for macro benchmarks (DXY, US10Y, VIX)
and Blue Guardian liquid FX/Gold instruments across 1D, 1H, and 15M timeframes.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

SYMBOLS: list[tuple[str, str, int]] = [
    # (name, yahoo_ticker, decimals)
    ("DXY", "DX-Y.NYB", 2),
    ("US10Y", "^TNX", 2),
    ("VIX", "^VIX", 2),
    ("EURUSD", "EURUSD=X", 5),
    ("GBPUSD", "GBPUSD=X", 5),
    ("USDJPY", "JPY=X", 3),
    ("USDCAD", "CAD=X", 5),
    ("AUDUSD", "AUDUSD=X", 5),
    ("EURJPY", "EURJPY=X", 3),
    ("GBPJPY", "GBPJPY=X", 3),
    ("XAUUSD", "GC=F", 2),
]


def fetch_bars(ticker: str, rng: str, interval: str) -> list[tuple[float, float, float, float]]:
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{urllib.parse.quote(ticker)}?range={rng}&interval={interval}"
    )
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS URLs are permitted")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:  # nosec B310
        data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
    q = data["chart"]["result"][0]["indicators"]["quote"][0]
    bars: list[tuple[float, float, float, float]] = []
    for o, h, l, c in zip(q["open"], q["high"], q["low"], q["close"]):
        if None not in (o, h, l, c):
            bars.append((float(o), float(h), float(l), float(c)))
    return bars


def ema(vals: list[float], period: int) -> float:
    if not vals:
        return 0.0
    k = 2.0 / (period + 1)
    val = vals[0]
    for v in vals[1:]:
        val = v * k + val * (1.0 - k)
    return val


def rsi(vals: list[float], period: int = 14) -> float:
    if len(vals) < period + 1:
        return 50.0
    gains = [max(vals[i] - vals[i - 1], 0.0) for i in range(1, len(vals))]
    losses = [max(vals[i - 1] - vals[i], 0.0) for i in range(1, len(vals))]
    avg_g = sum(gains[:period]) / period
    avg_l = sum(losses[:period]) / period
    for g, l in zip(gains[period:], losses[period:]):
        avg_g = (avg_g * (period - 1) + g) / period
        avg_l = (avg_l * (period - 1) + l) / period
    if avg_l == 0.0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + avg_g / avg_l)


def atr(bars: list[tuple[float, float, float, float]], period: int = 14) -> float:
    if len(bars) < period + 1:
        return 0.0
    trs: list[float] = []
    for i in range(1, len(bars)):
        _, h, l, _ = bars[i]
        pc = bars[i - 1][3]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    val = sum(trs[:period]) / period
    for tr in trs[period:]:
        val = (val * (period - 1) + tr) / period
    return val


def candle_signal(bars: list[tuple[float, float, float, float]]) -> str:
    """Classify the latest completed candle's wick/body rejection."""
    if len(bars) < 2:
        return "-"
    o, h, l, c = bars[-2]
    rng = h - l
    if rng <= 0:
        return "DOJI"
    body = abs(c - o)
    upper = h - max(o, c)
    lower = min(o, c) - l
    if lower >= 0.55 * rng and body <= 0.35 * rng:
        return "BULL_PIN"
    if upper >= 0.55 * rng and body <= 0.35 * rng:
        return "BEAR_PIN"
    if body >= 0.65 * rng:
        return "BULL_IMP" if c > o else "BEAR_IMP"
    return "NEUT"


def main() -> int:
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"=== BG 360 LIVE MARKET MATRIX ({now_utc}) ===")
    print(
        f"{'SYM':7} {'PRICE':>9} | {'1D':5} {'D_RSI':>5} {'D_E20':>9} | "
        f"{'1H':5} {'H_RSI':>5} {'H_E20':>9} {'H_ATR':>7} {'1H_BAR':8} | "
        f"{'15M_BAR':8} | {'24h Lo - Hi':>21}"
    )
    print("-" * 124)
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
            dr = rsi(dc)
            hr = rsi(hc)
            ha = atr(h_bars)
            lo24 = min(b[2] for b in h_bars[-24:])
            hi24 = max(b[1] for b in h_bars[-24:])
            fmt = f".{dec}f"
            print(
                f"{name:7} {format(p, fmt):>9} | {d_tr:5} {dr:5.1f} {format(de20, fmt):>9} | "
                f"{h_tr:5} {hr:5.1f} {format(he20, fmt):>9} {format(ha, fmt):>7} "
                f"{candle_signal(h_bars):8} | {candle_signal(m_bars):8} | "
                f"{format(lo24, fmt)}-{format(hi24, fmt)}"
            )
        except Exception as exc:
            print(f"{name:7} ERROR: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
