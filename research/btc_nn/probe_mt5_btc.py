"""Read-only MT5 probe & OHLCV exporter for BlueGuardian BTCUSD symbols."""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import sys
import time
import traceback

import MetaTrader5 as mt5

TERMINAL_PATH = r"C:\MT5\BlueGuardian\terminal64.exe"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def _safe_float(val):
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _pick_primary_btcusd(candidates: list[dict]) -> str | None:
    if not candidates:
        return None
    # Prefer exact BTCUSD, then tradeable symbols with shortest name
    def rank(c: dict) -> tuple:
        name = c["symbol"].upper()
        exact = 0 if name == "BTCUSD" else 1
        tradeable = 0 if c["trade_mode"] != mt5.SYMBOL_TRADE_MODE_DISABLED else 1
        return (exact, tradeable, len(name), name)

    return sorted(candidates, key=rank)[0]["symbol"]


def _fetch_all_rates(symbol: str, timeframe: int, chunk_size: int = 2000, max_chunks: int = 300) -> list:
    """Fetch all available OHLCV bars from MT5 by paging backwards from pos=0."""
    by_time: dict[int, object] = {}
    pos = 0
    for _ in range(max_chunks):
        t0 = time.time()
        rates = mt5.copy_rates_from_pos(symbol, timeframe, pos, chunk_size)
        dt_sec = time.time() - t0
        if rates is None or len(rates) == 0:
            err = mt5.last_error()
            print(f"  tf={timeframe} pos={pos}: stop (empty/None, err={err}, dt={dt_sec:.2f}s)", flush=True)
            break
        added = 0
        for row in rates:
            t = int(row["time"])
            if t not in by_time:
                by_time[t] = row
                added += 1
        print(
            f"  tf={timeframe} pos={pos}: got {len(rates)} bars (new={added}, dt={dt_sec:.2f}s), "
            f"earliest={dt.datetime.fromtimestamp(int(rates[0]['time']), tz=dt.timezone.utc).isoformat()}",
            flush=True,
        )
        if len(rates) < chunk_size or added == 0:
            break
        pos += len(rates)

    ordered = [by_time[t] for t in sorted(by_time.keys())]
    return ordered


def _nth_sunday(y: int, m: int, n: int) -> dt.date:
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(6 - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _us_dst(utc_ts: int) -> bool:
    x = dt.datetime.fromtimestamp(utc_ts, tz=dt.timezone.utc)
    y = x.year
    start = dt.datetime.combine(_nth_sunday(y, 3, 2), dt.time.min, tzinfo=dt.timezone.utc) + dt.timedelta(hours=7)
    end = dt.datetime.combine(_nth_sunday(y, 11, 1), dt.time.min, tzinfo=dt.timezone.utc) + dt.timedelta(hours=6)
    return start <= x < end


def server_to_utc(server_ts: int) -> int:
    """Convert BlueGuardian MT5 server timestamp (NY+7: UTC+2 winter / UTC+3 US DST) to UTC epoch seconds."""
    offset = 3600 * (3 if _us_dst(server_ts - 7200) else 2)
    return server_ts - offset


def _write_rates_csv(path: str, rates: list, offset_seconds: int) -> dict:
    """Write rates to CSV with true UTC timestamps using BlueGuardian NY+7 DST conversion."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"])
        for row in rates:
            utc_ts = server_to_utc(int(row["time"]))
            iso = dt.datetime.fromtimestamp(utc_ts, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            writer.writerow([
                iso,
                float(row["open"]),
                float(row["high"]),
                float(row["low"]),
                float(row["close"]),
                int(row["tick_volume"]),
                int(row["spread"]),
                int(row["real_volume"]),
            ])

    if not rates:
        return {"bars": 0, "start_utc": None, "end_utc": None}
    start_ts = server_to_utc(int(rates[0]["time"]))
    end_ts = server_to_utc(int(rates[-1]["time"]))
    return {
        "bars": len(rates),
        "start_utc": dt.datetime.fromtimestamp(start_ts, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "end_utc": dt.datetime.fromtimestamp(end_ts, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "raw_start_mt5": dt.datetime.fromtimestamp(int(rates[0]["time"]), tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "raw_end_mt5": dt.datetime.fromtimestamp(int(rates[-1]["time"]), tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(line_buffering=True)
    os.makedirs(DATA_DIR, exist_ok=True)
    print(f"[{dt.datetime.now(dt.timezone.utc).isoformat()}] Starting read-only MT5 probe...", flush=True)
    ok = mt5.initialize(path=TERMINAL_PATH, portable=True, timeout=10000)
    print(f"[{dt.datetime.now(dt.timezone.utc).isoformat()}] mt5.initialize returned {ok}", flush=True)
    if not ok:
        print(f"ERROR: mt5.initialize failed: {mt5.last_error()}", flush=True)
        return 1

    try:
        term = mt5.terminal_info()
        acct = mt5.account_info()
        print(f"Terminal: name={getattr(term, 'name', None)} connected={getattr(term, 'connected', None)} path={getattr(term, 'path', None)}")
        print(
            f"Account: login={getattr(acct, 'login', None)} server={getattr(acct, 'server', None)} "
            f"balance={getattr(acct, 'balance', None)} equity={getattr(acct, 'equity', None)} "
            f"leverage={getattr(acct, 'leverage', None)} currency={getattr(acct, 'currency', None)}"
        )

        # Discover all *BTC* symbols
        btc_syms = mt5.symbols_get(group="*BTC*")
        if not btc_syms:
            all_syms = mt5.symbols_get() or []
            btc_syms = [s for s in all_syms if "BTC" in s.name.upper()]

        all_btc_info = []
        for s in sorted(btc_syms, key=lambda x: x.name):
            all_btc_info.append({
                "symbol": s.name,
                "description": s.description,
                "path": s.path,
                "trade_mode": int(s.trade_mode),
                "visible": bool(s.visible),
            })
        print(f"Discovered {len(all_btc_info)} *BTC* symbols: {[x['symbol'] for x in all_btc_info]}")

        btcusd_names = [x["symbol"] for x in all_btc_info if "BTCUSD" in x["symbol"].upper()]
        if not btcusd_names:
            print("WARNING: No *BTCUSD* symbol found! Saving empty/summary specs.")
            specs_out = {
                "found_btcusd": False,
                "all_btc_symbols": all_btc_info,
                "account_summary": {
                    "server": getattr(acct, "server", None),
                    "balance": _safe_float(getattr(acct, "balance", None)),
                    "equity": _safe_float(getattr(acct, "equity", None)),
                    "leverage": getattr(acct, "leverage", None),
                    "currency": getattr(acct, "currency", None),
                },
            }
            with open(os.path.join(DATA_DIR, "specs.json"), "w", encoding="utf-8") as f:
                json.dump(specs_out, f, indent=2)
            return 0

        candidates = []
        for sym in btcusd_names:
            sel_ok = mt5.symbol_select(sym, True)
            time.sleep(0.5)
            info = mt5.symbol_info(sym)
            tick = mt5.symbol_info_tick(sym)
            if info is None:
                print(f"WARNING: symbol_info({sym}) is None: {mt5.last_error()}")
                continue

            bid = _safe_float(tick.bid if tick else info.bid)
            ask = _safe_float(tick.ask if tick else info.ask)
            ref_buy = ask if (ask and ask > 0) else bid
            ref_sell = bid if (bid and bid > 0) else ask

            margin_min = None
            profit_1pct_buy = None
            profit_1pct_sell = None
            if ref_buy and ref_buy > 0:
                margin_min = _safe_float(mt5.order_calc_margin(mt5.ORDER_TYPE_BUY, sym, info.volume_min, ref_buy))
                profit_1pct_buy = _safe_float(
                    mt5.order_calc_profit(mt5.ORDER_TYPE_BUY, sym, info.volume_min, ref_buy, ref_buy * 1.01)
                )
            if ref_sell and ref_sell > 0:
                profit_1pct_sell = _safe_float(
                    mt5.order_calc_profit(mt5.ORDER_TYPE_SELL, sym, info.volume_min, ref_sell, ref_sell * 0.99)
                )

            tick_time = int(tick.time) if tick and getattr(tick, "time", 0) else None
            now_utc = int(time.time())
            # Round broker clock offset to nearest 900s (15 min) if tick is fresh
            raw_diff = (tick_time - now_utc) if tick_time else 0
            offset_sec = int(round(raw_diff / 900.0) * 900) if abs(raw_diff) < 86400 else 0

            spread_usd = (ask - bid) if (ask is not None and bid is not None and ask > 0 and bid > 0) else None
            spread_pct = (spread_usd / ((ask + bid) / 2.0) * 100.0) if spread_usd is not None else None

            rec = {
                "symbol": info.name,
                "description": info.description,
                "path": info.path,
                "selected": bool(sel_ok),
                "trade_mode": int(info.trade_mode),
                "digits": int(info.digits),
                "point": float(info.point),
                "contract_size": float(info.trade_contract_size),
                "volume_min": float(info.volume_min),
                "volume_step": float(info.volume_step),
                "volume_max": float(info.volume_max),
                "stops_level": int(info.trade_stops_level),
                "freeze_level": int(info.trade_freeze_level),
                "spread": int(info.spread),
                "spread_usd": spread_usd,
                "spread_pct": spread_pct,
                "swap_long": float(info.swap_long),
                "swap_short": float(info.swap_short),
                "swap_mode": int(info.swap_mode),
                "currency_base": info.currency_base,
                "currency_profit": info.currency_profit,
                "currency_margin": info.currency_margin,
                "bid": bid,
                "ask": ask,
                "tick_time_mt5": tick_time,
                "detected_broker_utc_offset_sec": offset_sec,
                "margin_for_min_lot": margin_min,
                "profit_1pct": profit_1pct_buy,
                "profit_1pct_sell": profit_1pct_sell,
                "margin_pct_of_5000": (margin_min / 5000.0 * 100.0) if margin_min is not None else None,
                "tradeable_under_50pct_5000": (
                    margin_min is not None
                    and margin_min <= 2500.0
                    and int(info.trade_mode) != int(mt5.SYMBOL_TRADE_MODE_DISABLED)
                ),
            }
            candidates.append(rec)
            print(f"Candidate {sym}: bid={bid} ask={ask} spread_pts={info.spread} vol_min={info.volume_min} "
                  f"contract={info.trade_contract_size} margin_min={margin_min} profit_1pct={profit_1pct_buy} "
                  f"offset_sec={offset_sec}")

        primary_sym = _pick_primary_btcusd(candidates)
        primary_rec = next(c for c in candidates if c["symbol"] == primary_sym)
        offset_sec = primary_rec["detected_broker_utc_offset_sec"]

        print(f"Primary BTCUSD symbol selected: {primary_sym} (detected broker offset={offset_sec}s)")
        print("Fetching H1 bars...")
        h1_rates = _fetch_all_rates(primary_sym, mt5.TIMEFRAME_H1)
        h1_meta = _write_rates_csv(os.path.join(DATA_DIR, "bg_btcusd_h1.csv"), h1_rates, offset_sec)
        print(f"H1 exported: {h1_meta}")

        print("Fetching M15 bars...")
        m15_rates = _fetch_all_rates(primary_sym, mt5.TIMEFRAME_M15)
        m15_meta = _write_rates_csv(os.path.join(DATA_DIR, "bg_btcusd_m15.csv"), m15_rates, offset_sec)
        print(f"M15 exported: {m15_meta}")

        specs_out = dict(primary_rec)
        specs_out["found_btcusd"] = True
        specs_out["all_btc_symbols"] = all_btc_info
        specs_out["btcusd_candidates"] = candidates
        specs_out["account_summary"] = {
            "server": getattr(acct, "server", None),
            "balance": _safe_float(getattr(acct, "balance", None)),
            "equity": _safe_float(getattr(acct, "equity", None)),
            "leverage": getattr(acct, "leverage", None),
            "currency": getattr(acct, "currency", None),
        }
        specs_out["exports"] = {
            "h1": h1_meta,
            "m15": m15_meta,
        }

        specs_path = os.path.join(DATA_DIR, "specs.json")
        with open(specs_path, "w", encoding="utf-8") as f:
            json.dump(specs_out, f, indent=2)
        print(f"Saved specs to {specs_path}")
        return 0
    except Exception:
        traceback.print_exc()
        return 1
    finally:
        mt5.shutdown()
        print("MT5 shutdown complete.")


if __name__ == "__main__":
    sys.exit(main())
