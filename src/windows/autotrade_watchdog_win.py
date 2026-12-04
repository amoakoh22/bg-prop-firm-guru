#!/usr/bin/env python3
"""Windows port of autotrade_watchdog.py. Same logic: Ctrl+E (Algo Trading) is a TOGGLE, so it is pressed only when
the fresh bot summary shows trade_allowed False while LIVE is true, at most once per incident.
Targets ONLY the window whose title contains BG_MT5_LOGIN (the Blue Guardian terminal) — never the Exness terminal.
Requires: pip install pywinauto.  Run every 2 minutes from Task Scheduler (task "BG AutoTrading Watchdog")."""
import json, time, glob, os, sys
B = os.environ.get('BG_BOT_DIR', os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(B, 'logs', 'autotrade_watchdog.jsonl'); FLAG = os.path.join(B, 'logs', 'autotrade_toggle_attempted')
def log(**k):
    with open(LOG, 'a') as f: f.write(json.dumps({'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), **k}) + '\n')
def status():
    fs = sorted(glob.glob(os.path.join(B, 'logs', 'summary-*.json')), key=os.path.getmtime)
    if not fs: return None
    j = json.load(open(fs[-1])); return time.time() - os.path.getmtime(fs[-1]), (j.get('orb') or {}).get('trade_allowed')
def main():
    if json.load(open(os.path.join(B, 'config.json'))).get('LIVE') is not True: return
    st = status()
    if st is None or st[0] > 60 or st[1] is None: log(event='skip_stale_status', status=st); return
    if st[1] is True:
        if os.path.exists(FLAG): os.remove(FLAG); log(event='trade_allowed_restored')
        return
    if os.path.exists(FLAG): log(event='still_false_after_one_toggle_no_retry'); return
    from pywinauto import Desktop
    login_str = os.environ.get('BG_MT5_LOGIN', '100001')
    wins = [w for w in Desktop(backend='win32').windows() if login_str in (w.window_text() or '')]
    if not wins: log(event='terminal_window_not_found'); return
    open(FLAG, 'w').write(str(time.time()))
    w = wins[0]; w.set_focus(); w.type_keys('^e')
    log(event='ctrl_e_sent', window=w.window_text()); time.sleep(45); st = status()
    log(event='recheck', trade_allowed=st[1] if st else None, status_age=st[0] if st else None)
    if st and st[1] is True: os.remove(FLAG)
if __name__ == '__main__': main()
