"""Pure, deterministic risk rules for the read-only account monitor."""
import math,json,os
from datetime import datetime,timezone,timedelta
from pathlib import Path

def validate_config(c):
    if not isinstance(c.get('LIVE'),bool): raise ValueError('LIVE must be a JSON boolean')

def trading_day(t): return (datetime(1970,1,1,tzinfo=timezone.utc)+timedelta(seconds=t-22*3600)).date().isoformat()
def reset_at(t): return math.floor((t-22*3600)/86400)*86400+22*3600
def trailing_floor(high): return min(5000.,max(5000.,high)-300.)
def consistent(days):
    total=sum(days)
    return total>0 and max(days,default=0)/total<.5

def risk_guard(balance,equity,margin,state,proposed=0):
    errors=[];anchor=state.get('anchor');high=state.get('high',5000)
    try:
        if not math.isfinite(high) or high<5000 or (anchor is not None and not math.isfinite(anchor)):return ['invalid_state_values']
    except (TypeError,ValueError):return ['invalid_state_values']
    floor=trailing_floor(high)
    if not all(math.isfinite(v) for v in (balance,equity,margin,proposed)) or equity<=0 or balance<=0 or margin<0 or proposed<0:return ['invalid_account_values']
    if anchor is None:errors.append('daily_anchor_unknown')
    else:
        if equity<=anchor-130:state['daily_locked']=True
        if state.get('daily_locked'):errors.append('daily_soft_stop')
        if equity-proposed<anchor-130:errors.append('daily_risk_budget')
    if equity<=floor+100:state['total_locked']=True
    if state.get('total_locked'):errors.append('total_buffer_lock')
    if equity-proposed<=floor+100:errors.append('total_risk_budget')
    if margin/equity>=.70:errors.append('margin_cap')
    if balance>=5500:errors.append('profit_target_pause')
    return list(dict.fromkeys(errors))

def lots_for_risk(risk,stop_loss_one_lot,cost_per_lot,minimum,step,maximum):
    if min(risk,stop_loss_one_lot,minimum,step,maximum)<=0:return 0
    raw=risk/(stop_loss_one_lot+cost_per_lot)
    lot=math.floor((min(raw,maximum)+1e-12)/step)*step
    return round(lot,8) if lot+1e-12>=minimum else 0

def market_guard(now,bid,ask,pip,spread_limit,tick_time):
    reasons=[]
    if not all(math.isfinite(v) for v in (now,bid,ask,pip,tick_time)) or min(bid,ask,pip)<=0 or ask<bid:return ['invalid_quote']
    if now-tick_time>120 or tick_time>now+10:reasons.append('stale_tick')
    if (ask-bid)/pip>spread_limit+1e-8:reasons.append('spread_cap')
    dt=datetime.fromtimestamp(now,timezone.utc)
    if dt.weekday()>4 or not 7<=dt.hour<17:reasons.append('market_closed_or_outside_session')
    return reasons

def save_json(path,data):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp')
    with tmp.open('w',encoding='utf8') as f:json.dump(data,f,allow_nan=False,sort_keys=True);f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
