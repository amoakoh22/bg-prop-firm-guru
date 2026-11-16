import numpy as np, pandas as pd
from load import load
NY='America/New_York'; LON='Europe/London'
# round-trip cost in price units (spread+commission $7/lot RT for FX) ; conservative retail ECN-ish
COST={'eurusd':1.4e-4,'gbpusd':1.9e-4,'audusd':1.8e-4,'nzdusd':2.2e-4,'usdcad':2.2e-4,'usdjpy':0.016,
      'xauusd':0.35,'usa30idxusd':3.0,'usa500idxusd':0.6,'usatechidxusd':2.0}
_c={}
def get(s):
    if s not in _c:
        d=load(s); _c[s]=(d, d.index.values, d.open.values,d.high.values,d.low.values,d.close.values)
    return _c[s]
def run_trade(s, t_entry, direction, stop, target, t_exit):
    """enter at open of first bar >= t_entry; exit at stop/target (SL first) or open of bar at t_exit"""
    d,ix,o,h,l,c=get(s)
    i=np.searchsorted(ix, np.datetime64(t_entry.tz_convert('UTC').tz_localize(None),'ns'))
    j=np.searchsorted(ix, np.datetime64(t_exit.tz_convert('UTC').tz_localize(None),'ns'))
    if i>=len(ix) or j<=i or j>=len(ix): return None
    if (ix[i]-np.datetime64(t_entry.tz_convert('UTC').tz_localize(None),'ns'))>np.timedelta64(60,'m'): return None
    e=o[i]; sp=e-direction*stop; tp=e+direction*target if target else None
    for k in range(i,j):
        if direction>0:
            if l[k]<=sp: x=min(sp,o[k]); break
            if tp is not None and h[k]>=tp: x=max(tp,o[k]) if k>i else tp; break
        else:
            if h[k]>=sp: x=max(sp,o[k]); break
            if tp is not None and l[k]<=tp: x=min(tp,o[k]) if k>i else tp; break
    else:
        x=o[j]
    gross=direction*(x-e)
    return dict(sym=s,t=t_entry,dir=direction,entry=e,exit=x,stop=stop,gross=gross,
                R=(gross-COST[s])/stop, Rs=(gross-1.5*COST[s])/stop, exit_t=pd.Timestamp(ix[min(k,j)],tz='UTC'))
def daily(s, tz):
    d=get(s)[0].copy(); d.index=d.index.tz_convert(tz)
    return d
def stats(tr, col='R'):
    if len(tr)==0: return dict(n=0)
    r=tr[col]; g=r[r>0].sum(); b=-r[r<0].sum()
    return dict(n=len(r), pf=round(g/b,3) if b>0 else np.inf, sumR=round(r.sum(),1), avgR=round(r.mean(),3), win=round((r>0).mean(),3))
def split(tr):
    y=tr.t.dt.tz_convert('UTC')
    return {'train':tr[y<'2023-01-01'],'val':tr[(y>='2023-01-01')&(y<'2025-01-01')],'hold':tr[y>='2025-01-01']}
