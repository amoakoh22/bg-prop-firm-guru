import numpy as np, pandas as pd, pickle, json, itertools
from strats import *
TOK='Asia/Tokyo'
def m15(s,tz): return daily(s,tz)
out={}
def rec(n,tr):
    out[n]=tr
    if len(tr): sp=split(tr); print(n,{k:stats(v) for k,v in sp.items() if k!='hold'},flush=True)
    else: print(n,'none')
# A lead-lag: NAS cash-open shock -> AUDUSD / USDJPY
def leadlag(fx, k=1.5, hold='11:45', sgn=1):
    n=m15('usatechidxusd',NY); D=dbars(fx,NY,17); f=m15(fx,NY)
    r=np.log(n.close).diff(); sd=r.rolling(96*20).std()
    tr=[]
    for ts in n.index[(n.index.hour==9)&(n.index.minute==30)]:
        day=ts.date()
        if nfp(day) or ts not in sd.index or np.isnan(sd[ts]) : continue
        if abs(r[ts])<k*sd[ts]: continue
        lab=(pd.Timestamp(day)-pd.Timedelta(days=1)).date()
        A=D.atr.get(lab,np.nan)
        if np.isnan(A): continue
        dr=sgn*np.sign(r[ts])
        t=run_trade(fx,ts+pd.Timedelta(minutes=15),dr,0.4*A,None,T(day,hold,NY))
        if t: tr.append(t)
    return pd.DataFrame(tr)
# B gotobi Tokyo fix
def gotobi(stopk=0.3, only=True):
    D=dbars('usdjpy',NY,17); tr=[]
    for lab in D.index:
        day=(pd.Timestamp(lab)+pd.Timedelta(days=1))
        if day.weekday()>4: continue
        g=day.day%5==0 or day.day==pd.Timestamp(day).days_in_month
        if only and not g: continue
        A=D.loc[lab].atr
        if np.isnan(A): continue
        t=run_trade('usdjpy',T(day.date(),'08:00',TOK),1,stopk*A,None,T(day.date(),'09:55',TOK))
        if t: tr.append(t)
    return pd.DataFrame(tr)
# C turn of month index (long last day 15:45 -> 3rd day 15:45), swap ~0.015%/night
def tom(s='usa500idxusd',stopk=1.5):
    D=dbars(s,NY,16); idx=pd.to_datetime(pd.Series(D.index)); tr=[]
    for (y,m),g in idx.groupby([idx.dt.year,idx.dt.month]):
        last=g.max().date(); nxt=idx[idx>g.max()]
        if len(nxt)<3: continue
        A=D.atr.get(g.max().date(),np.nan)
        # labels are previous-day; calendar day = label+1
        ed=(g.max()+pd.Timedelta(days=0)).date(); xd=nxt.iloc[2].date()
        if np.isnan(A): continue
        t=run_trade(s,T(ed,'15:30',NY),1,stopk*A,None,T(xd,'15:30',NY))
        if t:
            nights=4; sw=0.00015*t['entry']*nights; t['R']-=sw/t['stop']; t['Rs']-=1.5*sw/t['stop']; tr.append(t)
    return pd.DataFrame(tr)
# D vol-conditioned overnight NAS with smaller stop
def ovn_vol(k=0.5, cond='compress'):
    D=dbars('usatechidxusd',NY,16); rv5=np.log(D.c).diff().rolling(5).std(); rv20=np.log(D.c).diff().rolling(60).std()
    days=list(D.index); tr=[]
    for a in days:
        r=D.loc[a]; ed=(pd.Timestamp(a)+pd.Timedelta(days=1)).date()
        if pd.Timestamp(ed).weekday()>=4 or np.isnan(r.atr) or np.isnan(rv20[a]) or not r.c>r.sma200: continue
        if cond=='compress' and not rv5[a]<rv20[a]: continue
        if cond=='expand' and not rv5[a]>=rv20[a]: continue
        xd=(pd.Timestamp(ed)+pd.Timedelta(days=1)).date()
        t=run_trade('usatechidxusd',T(ed,'18:15',NY),1,k*r.atr,None,T(xd,'09:30',NY))
        if t: tr.append(t)
    return pd.DataFrame(tr)
# F extreme 15m fade, no-news hours
def xfade(s, z=4, hold=4, stopm=1.0):
    d=m15(s,NY); r=d.close-d.open; sd=r.rolling(96*20).std(); D=dbars(s,NY,17); tr=[]
    news={(8,30),(8,45),(10,0),(14,0),(14,15),(14,30)}
    for ts in d.index[(abs(r)>z*sd)]:
        if (ts.hour,ts.minute) in news or ts.hour in (16,17) or ts.weekday()>4: continue
        m=r[ts]; t=run_trade(s,ts+pd.Timedelta(minutes=15),-np.sign(m),stopm*abs(m),0.5*abs(m),ts+pd.Timedelta(minutes=15*(hold+1)))
        if t: tr.append(t)
    return pd.DataFrame(tr)
if __name__=='__main__':
    for fx,k,sg in itertools.product(['audusd','usdjpy'],[1.5,2.5],[1]): rec(f'll_{fx}_k{k}',leadlag(fx,k,sgn=sg))
    for st,o in itertools.product([0.3,0.6],[True,False]): rec(f'gotobi_st{st}_only{o}',gotobi(st,o))
    for s,st in itertools.product(['usa500idxusd','usatechidxusd','usa30idxusd'],[1.5]): rec(f'tom_{s}',tom(s,st))
    for k,c in itertools.product([0.5,1.0],['compress','expand']): rec(f'ovnvol_k{k}_{c}',ovn_vol(k,c))
    for s,z in itertools.product(['xauusd','usatechidxusd','usa30idxusd','usa500idxusd'],[3,4]): rec(f'xfade_{s}_z{z}',xfade(s,z))
    pickle.dump(out,open('trades3.pkl','wb'))
