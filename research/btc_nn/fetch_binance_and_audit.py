"""Fetch public Binance BTCUSDT H1 klines and audit alignment with BlueGuardian BTCUSD."""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
BINANCE_HOSTS = [
    "https://api.binance.com/api/v3/klines",
    "https://data-api.binance.vision/api/v3/klines",
    "https://api1.binance.com/api/v3/klines",
    "https://api4.binance.com/api/v3/klines",
]


def fetch_binance_h1(symbol: str = "BTCUSDT", start_utc: str = "2020-01-01 00:00:00") -> list[list]:
    start_dt = dt.datetime.strptime(start_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)
    start_ms = int(start_dt.timestamp() * 1000)
    end_ms = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)

    all_rows: dict[int, list] = {}
    cursor = start_ms
    req_count = 0
    while cursor < end_ms:
        params = urllib.parse.urlencode({
            "symbol": symbol,
            "interval": "1h",
            "startTime": cursor,
            "limit": 1000,
        })
        payload = None
        for attempt in range(6):
            base_url = BINANCE_HOSTS[attempt % len(BINANCE_HOSTS)]
            url = f"{base_url}?{params}"
            if not url.startswith("https://"):
                raise ValueError(f"Refusing non-HTTPS URL: {url}")
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "btc-nn-research/1.0"})
                with urllib.request.urlopen(req, timeout=25) as resp:  # nosec B310 - HTTPS allowlisted BINANCE_HOSTS
                    payload = json.loads(resp.read().decode("utf-8"))
                break
            except Exception as e:
                if attempt == 5:
                    raise
                print(f"  retry {attempt+1} ({base_url}) at cursor={cursor}: {e}", flush=True)
                time.sleep(1.0 * (attempt + 1))
        req_count += 1
        if not payload:
            break
        for k in payload:
            open_ms = int(k[0])
            all_rows[open_ms] = k
        last_open_ms = int(payload[-1][0])
        if last_open_ms <= cursor or len(payload) < 1000:
            break
        cursor = last_open_ms + 3_600_000
        if req_count % 10 == 0:
            print(f"  Binance H1 fetched {len(all_rows)} bars (requests={req_count})...", flush=True)
        time.sleep(0.05)

    ordered = [all_rows[ms] for ms in sorted(all_rows.keys())]
    print(f"Binance H1 total bars={len(ordered)} in {req_count} requests", flush=True)
    return ordered


def save_binance_csv(rows: list[list], path: str) -> dict:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time", "open", "high", "low", "close", "volume", "quote_volume", "trades"])
        for k in rows:
            iso = dt.datetime.fromtimestamp(int(k[0]) / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            w.writerow([
                iso,
                float(k[1]),
                float(k[2]),
                float(k[3]),
                float(k[4]),
                float(k[5]),
                float(k[7]),
                int(k[8]),
            ])
    if not rows:
        return {"bars": 0, "start_utc": None, "end_utc": None}
    return {
        "bars": len(rows),
        "start_utc": dt.datetime.fromtimestamp(int(rows[0][0]) / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "end_utc": dt.datetime.fromtimestamp(int(rows[-1][0]) / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }


def load_ohlcv_csv(path: str) -> dict[str, dict]:
    data: dict[str, dict] = {}
    with open(path, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            t = row["time"]
            data[t] = {
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "spread": int(row["spread"]) if "spread" in row and row["spread"] != "" else None,
            }
    return data


def _compute_alignment(bg: dict[str, dict], bn: dict[str, dict], point: float) -> dict:
    common = sorted(set(bg.keys()) & set(bn.keys()))
    if len(common) < 2:
        return {"overlap_bars": len(common)}
    bg_close = np.array([bg[t]["close"] for t in common], dtype=np.float64)
    bn_close = np.array([bn[t]["close"] for t in common], dtype=np.float64)
    bg_ret = np.diff(np.log(bg_close))
    bn_ret = np.diff(np.log(bn_close))
    basis = bg_close - bn_close
    basis_pct = basis / bn_close * 100.0

    # Check spread from BG H1 bars (in points * point = USD)
    spreads_usd = np.array([bg[t]["spread"] * point for t in common if bg[t]["spread"] is not None], dtype=np.float64)
    spreads_pct = np.array(
        [bg[t]["spread"] * point / bg[t]["close"] * 100.0 for t in common if bg[t]["spread"] is not None],
        dtype=np.float64,
    )

    recent_usd = np.array(
        [bg[t]["spread"] * point for t in common if t >= "2024-01-01" and bg[t]["spread"] is not None],
        dtype=np.float64,
    )
    recent_pct = np.array(
        [bg[t]["spread"] * point / bg[t]["close"] * 100.0 for t in common if t >= "2024-01-01" and bg[t]["spread"] is not None],
        dtype=np.float64,
    )

    return {
        "overlap_bars": len(common),
        "overlap_start_utc": common[0],
        "overlap_end_utc": common[-1],
        "close_price_correlation": float(np.corrcoef(bg_close, bn_close)[0, 1]),
        "log_return_correlation": float(np.corrcoef(bg_ret, bn_ret)[0, 1]),
        "mean_price_basis_usd": float(np.mean(basis)),
        "median_price_basis_usd": float(np.median(basis)),
        "std_price_basis_usd": float(np.std(basis)),
        "mean_abs_basis_usd": float(np.mean(np.abs(basis))),
        "mean_basis_pct": float(np.mean(basis_pct)),
        "median_bg_spread_usd_from_h1": float(np.median(spreads_usd)) if len(spreads_usd) else None,
        "mean_bg_spread_usd_from_h1": float(np.mean(spreads_usd)) if len(spreads_usd) else None,
        "median_bg_spread_pct_from_h1": float(np.median(spreads_pct)) if len(spreads_pct) else None,
        "median_bg_spread_usd_2024_plus": float(np.median(recent_usd)) if len(recent_usd) else None,
        "median_bg_spread_pct_2024_plus": float(np.median(recent_pct)) if len(recent_pct) else None,
    }


def run_audit(bn_meta: dict | None = None) -> dict:
    bg_h1_path = os.path.join(DATA_DIR, "bg_btcusd_h1.csv")
    bg_m15_path = os.path.join(DATA_DIR, "bg_btcusd_m15.csv")
    bn_h1_path = os.path.join(DATA_DIR, "binance_btcusdt_h1.csv")
    specs_path = os.path.join(DATA_DIR, "specs.json")

    with open(specs_path, "r", encoding="utf-8") as f:
        specs = json.load(f)

    point = float(specs["point"])
    bg_h1 = load_ohlcv_csv(bg_h1_path)
    bn_h1 = load_ohlcv_csv(bn_h1_path)

    # Verify timestamp shift assumption (shift=0 vs -2h/+2h) by maximizing log-return correlation
    shift_checks = {}
    for shift_h in (-3, -2, -1, 0, 1, 2, 3):
        shifted_bg = {}
        for t_str, vals in bg_h1.items():
            dt_obj = dt.datetime.strptime(t_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)
            shifted_key = (dt_obj + dt.timedelta(hours=shift_h)).strftime("%Y-%m-%d %H:%M:%S")
            shifted_bg[shifted_key] = vals
        common = sorted(set(shifted_bg.keys()) & set(bn_h1.keys()))
        if len(common) >= 100:
            bg_r = np.diff(np.log([shifted_bg[t]["close"] for t in common]))
            bn_r = np.diff(np.log([bn_h1[t]["close"] for t in common]))
            shift_checks[str(shift_h)] = {
                "overlap_bars": len(common),
                "log_return_corr": float(np.corrcoef(bg_r, bn_r)[0, 1]),
            }

    align = _compute_alignment(bg_h1, bn_h1, point)

    # Also compute BG full-dataset spread stats across all H1 and M15 bars
    bg_h1_times = sorted(bg_h1.keys())
    h1_spreads_usd = np.array([bg_h1[t]["spread"] * point for t in bg_h1_times if bg_h1[t]["spread"] is not None], dtype=np.float64)
    h1_spreads_pct = np.array(
        [bg_h1[t]["spread"] * point / bg_h1[t]["close"] * 100.0 for t in bg_h1_times if bg_h1[t]["spread"] is not None],
        dtype=np.float64,
    )

    m15_count = 0
    m15_start = None
    m15_end = None
    m15_median_spread_usd = None
    m15_median_spread_pct = None
    if os.path.exists(bg_m15_path):
        bg_m15 = load_ohlcv_csv(bg_m15_path)
        m15_times = sorted(bg_m15.keys())
        m15_count = len(m15_times)
        if m15_times:
            m15_start = m15_times[0]
            m15_end = m15_times[-1]
            m15_sp = np.array([bg_m15[t]["spread"] * point for t in m15_times if bg_m15[t]["spread"] is not None], dtype=np.float64)
            m15_sp_pct = np.array(
                [bg_m15[t]["spread"] * point / bg_m15[t]["close"] * 100.0 for t in m15_times if bg_m15[t]["spread"] is not None],
                dtype=np.float64,
            )
            if len(m15_sp):
                m15_median_spread_usd = float(np.median(m15_sp))
                m15_median_spread_pct = float(np.median(m15_sp_pct))

    bn_times = sorted(bn_h1.keys())
    audit = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "bg_btcusd_h1": {
            "path": bg_h1_path,
            "bars": len(bg_h1_times),
            "start_utc": bg_h1_times[0] if bg_h1_times else None,
            "end_utc": bg_h1_times[-1] if bg_h1_times else None,
            "detected_broker_utc_offset_sec": specs.get("detected_broker_utc_offset_sec"),
            "median_spread_usd": float(np.median(h1_spreads_usd)) if len(h1_spreads_usd) else None,
            "median_spread_pct": float(np.median(h1_spreads_pct)) if len(h1_spreads_pct) else None,
            "live_tick_spread_usd": specs.get("spread_usd"),
            "live_tick_spread_pct": specs.get("spread_pct"),
        },
        "bg_btcusd_m15": {
            "path": bg_m15_path,
            "bars": m15_count,
            "start_utc": m15_start,
            "end_utc": m15_end,
            "median_spread_usd": m15_median_spread_usd,
            "median_spread_pct": m15_median_spread_pct,
        },
        "binance_btcusdt_h1": bn_meta or {
            "path": bn_h1_path,
            "bars": len(bn_times),
            "start_utc": bn_times[0] if bn_times else None,
            "end_utc": bn_times[-1] if bn_times else None,
        },
        "alignment": align,
        "hour_shift_verification": shift_checks,
    }
    audit_path = os.path.join(DATA_DIR, "data_audit.json")
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)
    print(f"Saved data audit to {audit_path}", flush=True)
    return audit


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    bn_h1_path = os.path.join(DATA_DIR, "binance_btcusdt_h1.csv")
    bn_meta = None
    if mode in ("all", "fetch"):
        rows = fetch_binance_h1("BTCUSDT", "2020-10-01 00:00:00")
        bn_meta = save_binance_csv(rows, bn_h1_path)
        bn_meta["path"] = bn_h1_path
        print(f"Saved Binance H1 CSV: {bn_meta}", flush=True)
    if mode in ("all", "audit"):
        if os.path.exists(os.path.join(DATA_DIR, "bg_btcusd_h1.csv")) and os.path.exists(os.path.join(DATA_DIR, "specs.json")):
            audit = run_audit(bn_meta)
            print(json.dumps(audit, indent=2), flush=True)
        else:
            print("BG files not ready yet; skipping audit.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
