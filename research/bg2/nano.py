import numpy as np, pandas as pd
def nano(tr, risk=25.0, col='R', max_days=180, lev_ok=None):
    """Simulate Nano challenges starting at each distinct trading day in tr. Returns pass/bust/open rates.
    Daily P&L from closed trades; intraday worst = sum of losses that day (conservative)."""
    tr=tr.sort_values('t').copy()
    tr['day']=(tr.exit_t.dt.tz_convert('America/New_York')+pd.Timedelta(hours=7)).dt.date  # 17:00 NY reset
    days=sorted(tr.day.unique()); g=tr.groupby('day')
    pnl={d:(x[col].values*risk) for d,x in g}
    res={'pass':0,'bust':0,'open':0}; ttp=[]
    for si,start in enumerate(days):
        bal=5000.0; hi=5000.0; dp={}; out='open'
        for d in days[si:si+max_days]:
            v=pnl[d]; start_bal=bal
            cum=np.cumsum(v); worst=min(0,cum.min())
            if worst<=-200: out='bust'; break
            floor=min(hi-300,5000) if hi<5300 else 5000
            if start_bal+worst<=floor: out='bust'; break
            bal+=v.sum(); hi=max(hi,bal); dp[d]=v.sum()
            prof=bal-5000
            if prof>=500 and max(dp.values())<0.5*prof: out='pass'; ttp.append(len(dp)); break
        res[out]+=1
    n=sum(res.values())
    return {k:round(v/n,3) for k,v in res.items()}|{'starts':n,'med_days_to_pass':float(np.median(ttp)) if ttp else None}
