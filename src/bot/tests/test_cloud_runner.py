"""Unit tests for bg_cloud_runner.py (masking, password wipe, common.ini, dry-run enforcement)."""
import configparser
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bg_cloud_runner


def test_mask_id():
    assert bg_cloud_runner.mask_id("12345678") == "…5678"
    assert bg_cloud_runner.mask_id("999") == "***"
    assert bg_cloud_runner.mask_id(None) == "***"


def test_ensure_autotrading_ini(tmp_path):
    fake_exe = tmp_path / "terminal64.exe"
    fake_exe.write_text("")
    bg_cloud_runner.ensure_autotrading_ini(str(fake_exe), enable_experts=True)
    ini = tmp_path / "Config" / "common.ini"
    assert ini.exists()
    cp = configparser.RawConfigParser()
    cp.optionxform = str
    cp.read(ini, encoding="utf-8")
    assert cp.get("Experts", "Enabled") == "1"
    assert cp.get("Experts", "AllowLiveTrading") == "1"
    assert cp.get("Experts", "AllowDllImport") == "0"
    assert "Password" not in ini.read_text(encoding="utf-8")

    bg_cloud_runner.ensure_autotrading_ini(str(fake_exe), enable_experts=False)
    cp2 = configparser.RawConfigParser()
    cp2.optionxform = str
    cp2.read(ini, encoding="utf-8")
    assert cp2.get("Experts", "Enabled") == "0"


def test_attach_mt5_wipes_password_on_success_and_failure(monkeypatch):
    class FakeMT5:
        def __init__(self, succeed: bool):
            self.succeed = succeed
            self.shutdown_called = 0

        def initialize(self, **kw):
            return self.succeed

        def account_info(self):
            if not self.succeed:
                return None
            return SimpleNamespace(login=100001, server="BlueGuardian-Server")

        def last_error(self):
            return (-1, "fake_err")

        def shutdown(self):
            self.shutdown_called += 1

    monkeypatch.setenv("BG_MT5_PASSWORD", "super-secret-value")
    ok = bg_cloud_runner.attach_mt5(FakeMT5(True), r"C:\MT5\terminal64.exe", True, 100001, "BlueGuardian-Server")
    assert ok is True
    assert "BG_MT5_PASSWORD" not in os.environ

    monkeypatch.setenv("BG_MT5_PASSWORD", "super-secret-value")
    monkeypatch.setattr(bg_cloud_runner.time, "sleep", lambda *_: None)
    ok2 = bg_cloud_runner.attach_mt5(FakeMT5(False), r"C:\MT5\terminal64.exe", True, 100001, "BlueGuardian-Server")
    assert ok2 is False
    assert "BG_MT5_PASSWORD" not in os.environ


def test_dry_run_forces_paper_mode(tmp_path, monkeypatch):
    cfg = {
        "LIVE": True,
        "PHASE": "evaluation",
        "ACCOUNT_CREATED_UTC": 1794096000,
        "RISK_USD": 20.0,
    }
    (tmp_path / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    monkeypatch.setenv("BG_MT5_LOGIN", "100001")
    monkeypatch.setenv("BG_MT5_SERVER", "BlueGuardian-Server")
    monkeypatch.setenv("BG_MT5_PATH", str(tmp_path / "terminal64.exe"))

    seen_modes = []

    class FakeMT5:
        def initialize(self, **kw):
            return True

        def account_info(self):
            return SimpleNamespace(login=100001, server="BlueGuardian-Server", currency="USD", balance=5000.0, equity=5000.0, margin=0.0, trade_expert=True)

        def symbol_select(self, sym, enable):
            return True

        def history_deals_get(self, frm, to):
            return []

        def shutdown(self):
            pass

    monkeypatch.setattr(bg_cloud_runner.time, "sleep", lambda *_: None)

    def fake_cycle(api, c, s, log, now):
        seen_modes.append(c["LIVE"])
        return {"mode": "PAPER", "positions": 0, "orders": 0, "day": "2026-12-05", "orb": {"trade_allowed": False}}

    monkeypatch.setattr(bg_cloud_runner.observer, "cycle", fake_cycle)
    rc = bg_cloud_runner.run_cloud_session(
        bot_dir=tmp_path,
        dry_run=True,
        duration_minutes=0.0,
        max_cycles=1,
        interval_s=1,
        mt=FakeMT5(),
    )
    assert rc == 0
    assert seen_modes == [False]


def test_history_retry_and_export(tmp_path, monkeypatch):
    calls = {"n": 0}
    deal_in = SimpleNamespace(position_id=77, type=0, entry=0, symbol="EURUSD", volume=0.1, profit=0.0, commission=-0.5, swap=0.0, fee=0.0, time=1794132000, magic=619001)
    deal_out = SimpleNamespace(position_id=77, type=1, entry=1, symbol="EURUSD", volume=0.1, profit=25.0, commission=0.0, swap=0.0, fee=0.0, time=1794135600, magic=619001)

    class RetryMT5:
        def history_deals_get(self, frm, to):
            calls["n"] += 1
            if calls["n"] < 2:
                return []
            return [deal_in, deal_out]

    monkeypatch.setattr(bg_cloud_runner.time, "sleep", lambda *_: None)
    n = bg_cloud_runner.fetch_and_export_broker_trades(RetryMT5(), tmp_path)
    assert n == 1
    assert calls["n"] == 2
    exported = json.loads((tmp_path / "logs" / "broker_trades.jsonl").read_text(encoding="utf-8").strip())
    assert exported["symbol"] == "EURUSD"
    assert exported["usd"] == 24.5
    assert exported["variant"] == "main_b0_s1.5"
