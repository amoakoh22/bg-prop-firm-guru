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
            # 1) Try attaching to an already-logged-in terminal
            ok = mt.initialize(path=mt5_path, timeout=30000, **kw) if mt5_path else mt.initialize(timeout=30000)
            if ok:
                info = mt.account_info()
                if info and info.login == login_id and info.server == server:
                    log_stdout(f"MT5_ATTACH: connected #{mask_id(login_id)} on {mt5_path}")
                    return True
                last_err = f"wrong_account={mask_id(getattr(info, 'login', None))}"
                if pw:
                    if mt.login(login=login_id, password=pw, server=server):
                        info = mt.account_info()
                        if info and info.login == login_id and info.server == server:
                            log_stdout(f"MT5_AUTO_LOGIN: re-authenticated #{mask_id(login_id)} on {mt5_path}")
                            return True
                    last_err = f"login_failed={mt.last_error()}"
            else:
                last_err = f"init_failed={mt.last_error()}"
                if mt5_path and pw:
                    if mt.initialize(path=mt5_path, login=login_id, password=pw, server=server, timeout=60000, **kw):
                        info = mt.account_info()
                        if info and info.login == login_id and info.server == server:
                            log_stdout(f"MT5_AUTO_LOGIN: initialized & logged in #{mask_id(login_id)} on {mt5_path}")
                            return True
                    last_err = f"init_login_failed={mt.last_error()}"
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


def run_cloud_session(
    *,
    bot_dir: Path,
    dry_run: bool,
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
    effective_live = (cfg.get("LIVE") is True) and (not dry_run)
    cfg["LIVE"] = effective_live

    if mt5_path and os.path.exists(mt5_path):
        ensure_autotrading_ini(mt5_path, enable_experts=effective_live)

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

    deadline = time.monotonic() + max(0.0, duration_minutes) * 60.0 if duration_minutes > 0 else None
    cycles_done = 0
    initial_live_lines = read_live_trade_count(bot_dir)
    last_summary = None
    consecutive_errors = 0

    log_stdout(
        f"SESSION_START mode={observer.MODE} dry_run={dry_run} "
        f"duration_min={duration_minutes} max_cycles={max_cycles} server={server}"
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

            if max_cycles > 0 and cycles_done >= max_cycles:
                break
            if deadline is not None and time.monotonic() >= deadline:
                break
            if max_cycles == 0 and deadline is None:
                break

            sleep_end = time.monotonic() + interval_s
            while not stop_flag and time.monotonic() < sleep_end:
                if deadline is not None and time.monotonic() >= deadline:
                    break
                time.sleep(min(1.0, max(0.1, sleep_end - time.monotonic())))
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
        duration_minutes=args.duration_minutes,
        max_cycles=max_cycles,
        interval_s=max(1, args.interval),
    )


if __name__ == "__main__":
    raise SystemExit(main())
