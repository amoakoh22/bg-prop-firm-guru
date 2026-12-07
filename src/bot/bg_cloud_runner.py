#!/usr/bin/env python3
"""Autonomous 24/7 Blue Guardian (Prop Firm Guru) cloud runner for Windows MT5.

Replicates the Exness Bot (Boom) free GitHub Actions windows-latest cloud architecture:
- Connects to isolated portable MT5 terminal (BG_MT5_PATH) using env-var auto-login
- Immediately wipes BG_MT5_PASSWORD from process env after attach_mt5()
- Pre-configures portable Config/common.ini [Experts] Enabled=1 for LIVE sessions (never writes passwords)
- Reuses src/bot/observer.py (cycle, risk guards) and london_orb.py (london_orb + nas_overnight) unchanged
- Supports --dry-run (forces LIVE=False in memory, zero orders placed) and bounded session duration
- Masks account IDs and balances in stdout logs for safe execution on public GitHub Actions runners
- Optional ntfy push on new live trade events / errors and optional Healthchecks.io ping.
"""
import argparse
import configparser
import datetime as dt
import json
import logging
import os
import signal
import sys
import time
import urllib.parse
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path

BOT_DIR = Path(os.environ.get("BG_BOT_DIR") or Path(__file__).resolve().parent)
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

import london_orb
import observer
from core import validate_config
from mt5_readonly import ReadOnly


def mask_id(val) -> str:
    s = str(val or "").strip()
    if len(s) <= 4:
        return "***"
    return f"…{s[-4:]}"


def log_stdout(msg: str) -> None:
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{ts}] {msg}", flush=True)


def _https_request(url: str, data: bytes | None = None, headers: dict | None = None, method: str = "GET", timeout: int = 10) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Only https:// URLs are permitted")
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=timeout):  # nosec B310 - scheme validated as https above
        pass


def notify(title: str, body: str) -> None:
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic or not body.strip():
        return
    safe_topic = urllib.parse.quote(topic, safe="-_")
    url = f"https://ntfy.sh/{safe_topic}"
    try:
        _https_request(url, data=body.encode("utf-8"), headers={"Title": title}, method="POST", timeout=10)
    except Exception as ex:
        log_stdout(f"NTFY_WARN: {type(ex).__name__}")


def ping_healthcheck(failed: bool = False) -> None:
    base = os.environ.get("HC_PING_URL", "").strip().rstrip("/")
    if not base:
        return
    url = f"{base}/fail" if failed else base
    try:
        _https_request(url, method="GET", timeout=10)
    except Exception as ex:
        log_stdout(f"HC_PING_WARN: {type(ex).__name__}")


def ensure_autotrading_ini(mt5_path: str, enable_experts: bool) -> None:
    """Ensure portable Config/common.ini sets [Experts] Enabled=1/0 without ever writing credentials."""
    if not mt5_path:
        return
    cfg_dir = Path(mt5_path).resolve().parent / "Config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    ini_path = cfg_dir / "common.ini"
    cp = configparser.RawConfigParser()
    cp.optionxform = str  # preserve MT5 key casing
    if ini_path.exists():
        try:
            cp.read(ini_path, encoding="utf-8")
        except Exception:
            cp = configparser.RawConfigParser()
            cp.optionxform = str
    if not cp.has_section("Experts"):
        cp.add_section("Experts")
    cp.set("Experts", "Enabled", "1" if enable_experts else "0")
    cp.set("Experts", "AllowLiveTrading", "1" if enable_experts else "0")
    cp.set("Experts", "AllowDllImport", "0")
    with open(ini_path, "w", encoding="utf-8") as f:
        cp.write(f, space_around_delimiters=False)


def attach_mt5(mt, mt5_path: str, portable: bool, login_id: int, server: str) -> bool:
    """Attach to isolated Blue Guardian MT5 terminal with env-var auto-login fallback.

    Always wipes BG_MT5_PASSWORD from os.environ before returning.
    """
    pw = os.environ.get("BG_MT5_PASSWORD", "")
    try:
        if not login_id:
            log_stdout("MT5_ATTACH_ERR: BG_MT5_LOGIN not configured")
            return False

        kw = {"portable": True} if (mt5_path and portable) else {}
        last_err = None

        for attempt in range(3):
            ok = mt.initialize(path=mt5_path, timeout=30000, **kw) if mt5_path else mt.initialize(timeout=30000)
            if ok:
                info = mt.account_info()
                if info and info.login == login_id and info.server == server:
                    log_stdout(f"MT5_ATTACH: connected #{mask_id(login_id)} on {mt5_path}")
                    return True
                last_err = f"wrong_account={mask_id(getattr(info, 'login', None))}"
                if pw and mt.login(login=login_id, password=pw, server=server):
                    info = mt.account_info()
                    if info and info.login == login_id and info.server == server:
                        log_stdout(f"MT5_AUTO_LOGIN: re-authenticated #{mask_id(login_id)} on {mt5_path}")
                        return True
                    last_err = f"login_failed={mt.last_error()}"
            elif mt5_path and pw:
                if mt.initialize(path=mt5_path, login=login_id, password=pw, server=server, timeout=60000, **kw):
                    info = mt.account_info()
                    if info and info.login == login_id and info.server == server:
                        log_stdout(f"MT5_AUTO_LOGIN: initialized & logged in #{mask_id(login_id)} on {mt5_path}")
                        return True
                    last_err = f"wrong_account={mask_id(getattr(info, 'login', None))}"
                else:
                    last_err = f"init_login_failed={mt.last_error()}"
            else:
                last_err = f"init_failed={mt.last_error()}"
            mt.shutdown()
            if attempt < 2:
                time.sleep(3 * (attempt + 1))

        log_stdout(f"MT5_ATTACH_ERR: {last_err}")
        return False
    finally:
        os.environ.pop("BG_MT5_PASSWORD", None)
        pw = ""


def read_live_trade_count(bot_dir: Path) -> int:
    p = bot_dir / "logs" / "live_trades.jsonl"
    if not p.exists():
        return 0
    return sum(1 for line in p.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip())


def read_new_live_trades(bot_dir: Path, since_line: int) -> list[dict]:
    p = bot_dir / "logs" / "live_trades.jsonl"
    if not p.exists():
        return []
    lines = [ln for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
    out = []
    for ln in lines[since_line:]:
        try:
            out.append(json.loads(ln))
        except Exception:
            pass
    return out


def fetch_and_export_broker_trades(mt, bot_dir: Path) -> int:
    """Fetch full MT5 deal history with 4x3s retry + 1-day server-TZ buffer and export scrubbed closed trades."""
    now = dt.datetime.now(dt.timezone.utc)
    date_from = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    date_to = now + dt.timedelta(days=1)
    deals = []
    for attempt in range(4):
        deals = mt.history_deals_get(date_from, date_to) or []
        if deals:
            break
        if attempt < 3:
            time.sleep(3)

    by_pos: dict[int, list] = {}
    for d in deals:
        pos_id = getattr(d, "position_id", 0)
        if pos_id and getattr(d, "type", -1) in (0, 1):
            by_pos.setdefault(pos_id, []).append(d)

    magic_map = getattr(london_orb, "MAGICS", {619001: "main_b0_s1.5", 619002: "nas_overnight"})
    rows = []
    for _pos_id, pdeals in sorted(by_pos.items(), key=lambda kv: max(getattr(x, "time", 0) for x in kv[1])):
        ins = [d for d in pdeals if getattr(d, "entry", -1) == 0]
        outs = [d for d in pdeals if getattr(d, "entry", -1) in (1, 2, 3)]
        if not ins or not outs:
            continue
        din, dout = ins[0], outs[-1]
        pnl = round(
            sum(
                float(getattr(d, "profit", 0.0))
                + float(getattr(d, "commission", 0.0))
                + float(getattr(d, "swap", 0.0))
                + float(getattr(d, "fee", 0.0))
                for d in pdeals
            ),
            2,
        )
        t_in = int(getattr(din, "time", 0))
        t_out = int(getattr(dout, "time", 0))
        held_s = max(0, t_out - t_in)
        exit_utc = dt.datetime.fromtimestamp(london_orb.server_to_utc(t_out), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        magic = int(getattr(din, "magic", 0) or getattr(dout, "magic", 0))
        rows.append(
            {
                "event": "exit",
                "mode": "live",
                "symbol": str(getattr(dout, "symbol", "")),
                "side": "buy" if getattr(din, "type", 0) == 0 else "sell",
                "variant": magic_map.get(magic, f"magic_{magic}" if magic else "manual"),
                "lots": float(getattr(din, "volume", 0.0)),
                "usd": pnl,
                "R": None,
                "reason": "broker_close",
                "held_s": held_s,
                "exit_utc": exit_utc,
            }
        )

    out_path = bot_dir / "logs" / "broker_trades.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if rows or not out_path.exists() or out_path.stat().st_size == 0:
        out_path.write_text("\n".join(json.dumps(r) for r in rows) + ("\n" if rows else ""), encoding="utf-8")
    return len(rows)


def run_cloud_session(
    *,
    bot_dir: Path,
    dry_run: bool,
    sync_only: bool = False,
    duration_minutes: float,
    max_cycles: int,
    interval_s: int,
    mt=None,
) -> int:
    """Run bounded observer cycles against Blue Guardian MT5."""
    if mt is None:
        import MetaTrader5 as mt  # type: ignore

    mt5_path = os.environ.get("BG_MT5_PATH", r"C:\MT5-BlueGuardian\terminal64.exe")
    portable = os.environ.get("BG_MT5_PORTABLE", "1") == "1"
    raw_login = os.environ.get("BG_MT5_LOGIN", "").strip()
    login_id = int(raw_login) if raw_login.isdigit() else 0
    server = os.environ.get("BG_MT5_SERVER", "BlueGuardian-Server").strip()

    cfg = json.loads((bot_dir / "config.json").read_text(encoding="utf-8"))
    validate_config(cfg)
    effective_live = (cfg.get("LIVE") is True) and (not dry_run) and (not sync_only)
    cfg["LIVE"] = effective_live

    if effective_live and mt5_path and os.path.exists(mt5_path):
        ensure_autotrading_ini(mt5_path, enable_experts=True)

    if not attach_mt5(mt, mt5_path, portable, login_id, server):
        notify("BG Cloud ERROR", "MT5 attach/login failed on cloud runner.")
        ping_healthcheck(failed=True)
        return 1

    (bot_dir / "logs").mkdir(exist_ok=True)
    log = logging.getLogger("bg_cloud_observer")
    log.setLevel(logging.INFO)
    if not log.handlers:
        h = RotatingFileHandler(bot_dir / "logs" / "signals.jsonl", maxBytes=5_000_000, backupCount=5, encoding="utf8")
        log.addHandler(h)

    api = ReadOnly(mt)
    for sym in list(london_orb.SYMBOLS) + [london_orb.NAS]:
        api.symbol_select(sym, True)

    # Warm up MT5 deal history with 4x3s retry + server-TZ buffer before first cycle
    synced_trades = fetch_and_export_broker_trades(mt, bot_dir)
    log_stdout(f"HISTORY_SYNC closed_trades={synced_trades}")

    observer.ROOT = bot_dir
    observer.EXPECTED_LOGIN = login_id
    observer.EXPECTED_SERVER = server
    observer.EXPECTED_ID = f"{login_id}@{server}"
    observer.MODE = "LIVE" if effective_live else "PAPER"
    observer.ENGINE = london_orb.Engine(bot_dir, log, mt if effective_live else None)

    state_path = bot_dir / "state.json"
    try:
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    except (ValueError, OSError):
        state = {"corrupt": True}

    stop_flag = False

    def _handle_stop(*_):
        nonlocal stop_flag
        stop_flag = True

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    deadline = time.monotonic() + max(0.0, duration_minutes) * 60.0 if (duration_minutes > 0 and not sync_only) else None
    effective_max_cycles = 1 if sync_only else max_cycles
    cycles_done = 0
    initial_live_lines = read_live_trade_count(bot_dir)
    last_summary = None
    consecutive_errors = 0

    log_stdout(
        f"SESSION_START mode={observer.MODE} dry_run={dry_run} sync_only={sync_only} "
        f"duration_min={duration_minutes} max_cycles={effective_max_cycles} server={server}"
    )

    try:
        while not stop_flag:
            try:
                last_summary = observer.cycle(api, cfg, state, log, time.time())
                consecutive_errors = 0
                cycles_done += 1
                if cycles_done == 1:
                    orb = last_summary.get("orb") or {}
                    log_stdout(
                        f"CYCLE_1 ok mode={last_summary.get('mode')} bal=hidden eq=hidden "
                        f"pos={last_summary.get('positions')} ord={last_summary.get('orders')} "
                        f"trade_allowed={orb.get('trade_allowed')} day={last_summary.get('day')}"
                    )
            except Exception as ex:
                consecutive_errors += 1
                log_stdout(f"CYCLE_ERR ({consecutive_errors}): {type(ex).__name__}: {str(ex)[:200]}")
                if consecutive_errors >= 5:
                    notify("BG Cloud ERROR", f"5 consecutive cycle errors: {type(ex).__name__}")
                    ping_healthcheck(failed=True)
                    return 1

            if effective_max_cycles > 0 and cycles_done >= effective_max_cycles:
                break
            if deadline is not None and time.monotonic() >= deadline:
                break
            if effective_max_cycles == 0 and deadline is None:
                break

            sleep_end = time.monotonic() + interval_s
            while not stop_flag and time.monotonic() < sleep_end:
                if deadline is not None and time.monotonic() >= deadline:
                    break
                time.sleep(min(1.0, max(0.1, sleep_end - time.monotonic())))

        # Refresh exported broker trades at end of session in case any trade closed during run
        if cycles_done > 1:
            fetch_and_export_broker_trades(mt, bot_dir)
    finally:
        mt.shutdown()

    new_live = read_new_live_trades(bot_dir, initial_live_lines)
    if new_live:
        lines = [
            f"{r.get('event', 'trade')} {r.get('symbol', '?')} {r.get('side', '')} lots={r.get('lots', '')} rc={r.get('retcode', '')}".strip()
            for r in new_live
        ]
        log_stdout("LIVE_EVENTS:\n" + "\n".join(lines))
        notify("BG Prop Firm Guru", "\n".join(lines))

    log_stdout(f"SESSION_END cycles={cycles_done} new_live_events={len(new_live)}")
    ping_healthcheck(failed=False)
    return 0


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Blue Guardian (Prop Firm Guru) 24/7 Cloud MT5 Runner")
    p.add_argument("--dry-run", action="store_true", help="Force PAPER mode in memory; never place live orders")
    p.add_argument("--sync-only", action="store_true", help="Connect, sync MT5 history & state for dashboard, place zero orders")
    p.add_argument("--duration-minutes", type=float, default=0.0, help="Run cycles for N minutes (0 = single cycle)")
    p.add_argument("--cycles", type=int, default=0, help="Stop after N cycles (0 = unlimited until duration)")
    p.add_argument("--interval", type=int, default=15, help="Seconds between cycles (default 15)")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    max_cycles = args.cycles
    if args.duration_minutes <= 0 and max_cycles <= 0:
        max_cycles = 1
    return run_cloud_session(
        bot_dir=BOT_DIR,
        dry_run=args.dry_run,
        sync_only=args.sync_only,
        duration_minutes=args.duration_minutes,
        max_cycles=max_cycles,
        interval_s=max(1, args.interval),
    )


if __name__ == "__main__":
    raise SystemExit(main())
