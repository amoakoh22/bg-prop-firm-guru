#!/usr/bin/env python3
"""Read-only status check for the Blue Guardian bot (works on Windows native or the droplet under Wine Python).
Never places, modifies or closes orders: it uses the bot's ReadOnly allowlist wrapper.
Usage:  python bg_status.py [--bot-dir C:\\BG\\bot] [--no-mt5]
Prints one JSON object. Daily P&L is bucketed by Accra trading day ending at the 22:00 Accra reset
(a deal at 23:30 Accra on Nov 10 belongs to Nov 11), using MT5 deal times converted from server time to UTC."""
import json, os, sys, glob, time, argparse
from datetime import datetime, timezone, timedelta
from collections import defaultdict

ap = argparse.ArgumentParser()
ap.add_argument('--bot-dir', default=os.environ.get('BG_BOT_DIR', os.path.dirname(os.path.abspath(__file__))))
ap.add_argument('--mt5-path', default=os.environ.get('BG_MT5_PATH', r'C:\Program Files\MetaTrader 5\terminal64.exe'))
ap.add_argument('--no-mt5', action='store_true', help='only read log/state files')
a = ap.parse_args()
B = a.bot_dir
sys.path.insert(0, B)
out = {'checked_at_accra': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'bot_dir': B}

def accra_day(utc_epoch):  # trading day that ENDS at 22:00 Accra (UTC+0)
    return (datetime.fromtimestamp(utc_epoch, timezone.utc) + timedelta(hours=2)).date().isoformat()

def jl(name):
    p = os.path.join(B, 'logs', name)
    if not os.path.exists(p): return []
    return [json.loads(l) for l in open(p, encoding='utf8') if l.strip()]

cfg = json.load(open(os.path.join(B, 'config.json')))
st = json.load(open(os.path.join(B, 'state.json'))) if os.path.exists(os.path.join(B, 'state.json')) else {}
out['LIVE'] = cfg.get('LIVE'); out['kill_file'] = os.path.exists(os.path.join(B, 'KILL'))
out['state'] = {k: st.get(k) for k in ('anchor', 'high', 'day', 'daily_locked', 'identity')}
sums = sorted(glob.glob(os.path.join(B, 'logs', 'summary-*.json')), key=os.path.getmtime)
if sums:
    s = json.load(open(sums[-1])); out['summary_age_s'] = round(time.time() - os.path.getmtime(sums[-1]))
    out['trade_allowed'] = (s.get('orb') or {}).get('trade_allowed'); out['mode'] = s.get('mode')
    out['orb_error'] = s.get('orb_error')
wd = jl('autotrade_watchdog.jsonl'); out['watchdog_last'] = wd[-1] if wd else None

# live trades from logs (broker SL/TP closes only appear in paper_trades.jsonl as broker_close)
rows = jl('paper_trades.jsonl')
live_exits = [r for r in rows if r.get('event') == 'exit' and r.get('mode') == 'live']
live_entries = [r for r in rows if r.get('event') == 'entry' and r.get('mode') == 'live']
out['live_entries_logged'] = len(live_entries); out['live_exits_logged'] = len(live_exits)
out['last_live_exit'] = live_exits[-1] if live_exits else None
lt = jl('live_trades.jsonl')
out['order_failures_last50'] = [r for r in lt[-50:] if r.get('event') in ('order_check_fail',) or (r.get('event') == 'order_result' and r.get('retcode') not in (10009, 10008))][-5:]
out['entry_rejections_last5'] = [{'utc': r.get('utc'), 'symbol': r.get('symbol'), 'reasons': r.get('reasons')} for r in rows if r.get('event') == 'entry_rejected'][-5:]

days = defaultdict(float); src = 'logs'
for r in live_exits:
    t = datetime.fromisoformat(r['exit_utc']).timestamp(); days[accra_day(t)] += r['usd']

if not a.no_mt5:
    try:
        import MetaTrader5 as mt
        from mt5_readonly import ReadOnly
        from london_orb import server_to_utc
        api = ReadOnly(mt)
        if not api.initialize(path=a.mt5_path, portable=True, timeout=10000):
            out['mt5_error'] = str(api.last_error())
        else:
            ac = api.account_info(); ti = api.terminal_info()
            out['identity'] = f'{ac.login}@{ac.server}'
            expected_login = int(os.environ.get('BG_MT5_LOGIN', '100001'))
            expected_server = os.environ.get('BG_MT5_SERVER', 'BlueGuardian-Server')
            if ac.login != expected_login or ac.server != expected_server: out['IDENTITY_MISMATCH'] = True
            out.update(balance=ac.balance, equity=ac.equity, margin=ac.margin, terminal_trade_allowed=ti.trade_allowed)
            out['positions'] = [dict(symbol=p.symbol, type='buy' if p.type == 0 else 'sell', lots=p.volume, price_open=p.price_open,
                                     sl=p.sl, tp=p.tp, profit=p.profit, magic=p.magic, ticket=p.ticket) for p in (api.positions_get() or [])]
            out['orders'] = len(api.orders_get() or [])
            deals = api.history_deals_get(datetime(2026, 11, 1, tzinfo=timezone.utc), datetime.now(timezone.utc) + timedelta(days=2)) or []
            days = defaultdict(float); src = 'mt5_deals'
            for d in deals:
                if d.type in (0, 1):
                    days[accra_day(server_to_utc(d.time))] += d.profit + d.commission + d.swap + getattr(d, 'fee', 0)
            api.shutdown()
    except Exception as e:
        out['mt5_error'] = type(e).__name__ + ': ' + str(e)[:200]

days = {k: round(v, 2) for k, v in sorted(days.items()) if abs(v) > 0.004}
total = round(sum(days.values()), 2); best = max(days.values(), default=0)
out['daily_realized_accra'] = days; out['pnl_source'] = src; out['total_realized'] = total
out['best_day'] = max(days, key=days.get) if days else None
out['best_day_pct_of_total'] = round(100 * best / total, 1) if total > 0 else None
out['consistency_met'] = total > 0 and best / total < 0.5
if 'balance' not in out and st.get('last'):
    out['balance'] = st['last']['balance']; out['equity'] = st['last']['equity']; out['balance_source'] = 'state.json last'
bal = out.get('balance'); anc = st.get('anchor'); high = st.get('high', 5000)
tf = min(5000.0, max(5000.0, high) - 300.0)   # core.trailing_floor
out['limits'] = {'target': 5500, 'to_target': round(5500 - bal, 2) if bal else None,
                 'daily_floor': round(anc - 200, 2) if anc is not None else None,
                 'room_to_daily_floor': round(out.get('equity', 0) - (anc - 200), 2) if anc is not None and bal else None,
                 'trailing_floor': round(tf, 2), 'room_to_trailing_floor': round(out.get('equity', 0) - tf, 2) if bal else None}
print(json.dumps(out, indent=1, default=str))
