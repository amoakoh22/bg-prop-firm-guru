#!/usr/bin/env python3
"""AutoTrading watchdog (Linux side). Ctrl+E is a TOGGLE: only pressed when fresh status shows trade_allowed False while LIVE true,
at most once per incident; incident cleared only after trade_allowed is seen True again."""
import json,time,glob,os,subprocess,sys
B='/opt/mt5/bot';LOG=B+'/logs/autotrade_watchdog.jsonl';FLAG=B+'/logs/autotrade_toggle_attempted'
def log(**k):
    with open(LOG,'a') as f:f.write(json.dumps({'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),**k})+'\n')
def status():
    fs=sorted(glob.glob(B+'/logs/summary-*.json'),key=os.path.getmtime)
    if not fs:return None
    j=json.load(open(fs[-1]));age=time.time()-os.path.getmtime(fs[-1])
    return age,(j.get('orb') or {}).get('trade_allowed')
def main(wait=True):
    if json.load(open(B+'/config.json')).get('LIVE') is not True:return
    if wait and len(sys.argv)>1 and sys.argv[1]=='--startup':time.sleep(150)
    st=status()
    if st is None or st[0]>60 or st[1] is None:log(event='skip_stale_status',status=st);return
    if st[1] is True:
        if os.path.exists(FLAG):os.remove(FLAG);log(event='trade_allowed_restored')
        return
    if os.path.exists(FLAG):log(event='still_false_after_one_toggle_no_retry');return
    env=dict(os.environ,DISPLAY=open('/opt/mt5/logs/display').read().strip(),XAUTHORITY=open('/opt/mt5/logs/xauthority-path').read().strip())
    login_str=os.environ.get('BG_MT5_LOGIN','100001')
    w=subprocess.run(['xdotool','search','--name',login_str],capture_output=True,text=True,env=env).stdout.split()
    if not w:log(event='terminal_window_not_found');return
    open(FLAG,'w').write(str(time.time()))
    subprocess.run(['xdotool','key','--window',w[0],'ctrl+e'],capture_output=True,env=env)
    log(event='ctrl_e_sent',window=w[0]);time.sleep(45);st=status()
    log(event='recheck',trade_allowed=st[1] if st else None,status_age=st[0] if st else None)
    if st and st[1] is True:os.remove(FLAG)
if __name__=='__main__':main()
