"""Blue Guardian rule monitor + LIVE strategy runner (london_orb, nas_overnight). Mode from config LIVE."""
import sys,json,time,logging,math,signal as signals
from logging.handlers import RotatingFileHandler
from datetime import datetime,timezone
from pathlib import Path
from collections import defaultdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
from state import advance_day
from mt5_readonly import ReadOnly
import london_orb
ENGINE=None
ROOT=Path(__file__).resolve().parent
import os
# Windows port: Blue Guardian terminal path from env (keep it separate from the Exness terminal!)
MT5_PATH=os.environ.get('BG_MT5_PATH',r'C:\Program Files\MetaTrader 5\terminal64.exe')
MT5_PORTABLE=os.environ.get('BG_MT5_PORTABLE','1')=='1'
EXPECTED_LOGIN=int(os.environ.get('BG_MT5_LOGIN','100001'))
EXPECTED_SERVER=os.environ.get('BG_MT5_SERVER','BlueGuardian-Server')
EXPECTED_ID=f'{EXPECTED_LOGIN}@{EXPECTED_SERVER}'
STOP=False
MODE='PAPER'

def history_state(deals,balance):
    if deals is None:return None
    running=0.;high=5000.;funded=False;days=defaultdict(float);last_trade=None;trades=0;errors=[]
    for d in sorted(deals,key=lambda d:(d.time_msc,d.ticket)):
        delta=d.profit+d.commission+d.swap+getattr(d,'fee',0)
        if d.type in (0,1):
            if not funded:errors.append('history_before_initial_funding')
            running+=delta;days[trading_day(d.time)]+=delta;last_trade=d.time;trades+=1
            if d.entry in (1,2,3):high=max(high,running)
        elif abs(delta)>.001:
            if not funded and abs(delta-5000)<.01:funded=True;running=5000
            else:errors.append('unreconciled_cash_transfer')
    if not funded or abs(running-balance)>.05:errors.append('history_balance_unknown')
    return {'high':high,'days':dict(days),'last_trade':last_trade,'trades':trades,'errors':errors}

def event(log,kind,**kw):
    log.info(json.dumps({'time':datetime.now(timezone.utc).isoformat(),'zone':'Africa/Accra','mode':MODE,'event':kind,**kw},allow_nan=False))

def cycle(api,cfg,s,log,now):
    validate_config(cfg)
    if s.get('identity') not in (None,EXPECTED_ID):raise ValueError('State identity mismatch')
    s['identity']=EXPECTED_ID
    a=api.account_info();t=api.terminal_info()
    if not a or not t or not t.connected:raise RuntimeError('MT5 disconnected')
    if a.login!=EXPECTED_LOGIN or a.server!=EXPECTED_SERVER or a.currency!='USD':raise RuntimeError('Wrong account/server/currency')
    positions=api.positions_get();orders=api.orders_get()
    if positions is None or orders is None:raise RuntimeError('Position/order snapshot unavailable')
    reasons=[]
    if t.trade_allowed:reasons.append('AUTOTRADING_UNEXPECTEDLY_ON')
    if (ROOT/'KILL').exists():reasons.append('KILL_SWITCH')
    if cfg.get('PHASE')!='evaluation':reasons.append('funded_news_calendar_not_implemented')
    if [p for p in positions if getattr(p,'magic',0)!=london_orb.MAGIC] or [x for x in orders if getattr(x,'magic',0)!=london_orb.MAGIC]:reasons.append('external_exposure_unreconciled')
    if any(p.sl<=0 or p.tp<=0 for p in positions):reasons.append('external_position_missing_protection')
    deals=api.history_deals_get(datetime(1970,1,1,tzinfo=timezone.utc),datetime.fromtimestamp(now,timezone.utc))
    hist=history_state(deals,a.balance)
    if hist is None:reasons.append('history_unavailable')
    else:
        reasons+=hist['errors'];s['high']=max(s.get('high',5000),hist['high'])
    advance_day(s,now,a.balance,a.equity,len(positions)+len(orders))
    if s.get('anchor') is None and not positions and not orders and not s.get('corrupt'):
        s['anchor']=max(a.balance,a.equity);s['anchor_source']='startup_flat_init';event(log,'daily_anchor_initialised_at_startup',anchor=s['anchor'],day=s.get('day'))
    if s.get('corrupt'):reasons.append('state_corrupt_or_clock_reversed')
    reasons+=risk_guard(a.balance,a.equity,a.margin,s,0)
    days=list(hist['days'].values()) if hist else [];total=sum(days)
    last_trade=hist['last_trade'] if hist else None
    inactivity_days=(now-(last_trade or cfg['ACCOUNT_CREATED_UTC']))/86400
    inactivity_warning=next((n for n in (28,25,20) if inactivity_days>=n),None)
    checks=[];s.setdefault('counts',{})
    for symbol,spread_cap in [('EURUSD',1.5),('GBPUSD',2.0)]:
        item={'symbol':symbol,'reasons':list(reasons)+['london_orb_engine_separate'],'signal':None}
        tick=api.symbol_info_tick(symbol)
        if tick is None:item['reasons'].append('market_data_unavailable')
        else:item['reasons']+=market_guard(now,tick.bid,tick.ask,.0001,spread_cap,tick.time)
        item['reasons']=list(dict.fromkeys(item['reasons']));checks.append(item)
    s['counts']['cycles']=s['counts'].get('cycles',0)+1
    event(log,'signal_check',balance=a.balance,equity=a.equity,margin=a.margin,autotrading=t.trade_allowed,daily_anchor=s.get('anchor'),daily_floor=(s['anchor']-200 if s.get('anchor') is not None else None),trailing_floor=trailing_floor(s.get('high',5000)),checks=checks)
    summary={'mode':'LIVE' if cfg.get('LIVE') is True else 'PAPER','day':s['day'],'updated_utc':now,'balance':a.balance,'equity':a.equity,'actual_net_realized':total,'actual_daily_net':hist['days'] if hist else {},'best_day_fraction':max(days,default=0)/total if total>0 else None,'consistency_below_50_percent':consistent(days),'target_eligible':a.balance>=5500 and not positions and not orders and consistent(days),'daily_anchor':s.get('anchor'),'daily_locked':s.get('daily_locked',False),'total_locked':s.get('total_locked',False),'trailing_floor':trailing_floor(s.get('high',5000)),'inactivity_days':inactivity_days,'inactivity_warning_day':inactivity_warning,'inactivity_note':'Paper signals do not satisfy the 30-day actual-trade requirement','positions':len(positions),'orders':len(orders),'strategy':'london_orb+nas_overnight','cumulative_counts':s['counts'],'last_check_reasons':{i['symbol']:i['reasons'] for i in checks}}
    if ENGINE is not None:
        try:summary['orb']=ENGINE.step(api,cfg,s,a,t,now,hist);summary['strategy']=summary['orb']['strategy']
        except Exception as e:summary['orb_error']=type(e).__name__+': '+str(e)[:200]
        event(log,'orb_status',orb=summary.get('orb'),orb_error=summary.get('orb_error'))
    save_json(ROOT/'logs'/('summary-'+s['day']+'.json'),summary);save_json(ROOT/'state.json',s)
    return summary

def main():
    import MetaTrader5 as mt
    api=ReadOnly(mt);(ROOT/'logs').mkdir(exist_ok=True)
    log=logging.getLogger('observer');log.setLevel(logging.INFO)
    h=RotatingFileHandler(ROOT/'logs/signals.jsonl',maxBytes=5_000_000,backupCount=5,encoding='utf8');log.addHandler(h)
    c=json.loads((ROOT/'config.json').read_text());validate_config(c)
    global ENGINE,MODE
    MODE='LIVE' if c.get('LIVE') is True else 'PAPER'
    if api.initialize(path=MT5_PATH,portable=MT5_PORTABLE,timeout=10000):
        for sym in list(london_orb.SYMBOLS)+[london_orb.NAS]:api.symbol_select(sym,True)
    ENGINE=london_orb.Engine(ROOT,log,mt if c.get('LIVE') is True else None)
    state_path=ROOT/'state.json'
    try:s=json.loads(state_path.read_text()) if state_path.exists() else {}
    except (ValueError,OSError):s={'corrupt':True}
    global STOP
    def stop(*_):
        global STOP;STOP=True
    signals.signal(signals.SIGTERM,stop);signals.signal(signals.SIGINT,stop)
    event(log,'started',LIVE=c.get('LIVE'),execution_supported=c.get('LIVE') is True,strategies=['london_orb','nas_overnight'],strategy='london_orb_live+nas_overnight_live' if c.get('LIVE') is True else 'london_orb_paper+nas_overnight_paper')
    try:
        while not STOP:
            cfg=json.loads((ROOT/'config.json').read_text());validate_config(cfg)
            try:
                if not api.initialize(path=MT5_PATH,portable=MT5_PORTABLE,timeout=10000):raise RuntimeError('Read-only MT5 IPC unavailable')
                cycle(api,cfg,s,log,time.time())
            except Exception as e:event(log,'cycle_blocked',error_type=type(e).__name__,reason=str(e)[:200])
            for _ in range(15):
                if STOP:break
                time.sleep(1)
    finally:api.shutdown();event(log,'stopped')
if __name__=='__main__':main()
