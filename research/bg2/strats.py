import numpy as np, pandas as pd
from eng import *
def dbars(s,tz,hour_close):
    """daily bars ending at local hour_close"""
    d=daily(s,tz)
    sh=d.index - pd.Timedelta(hours=hour_close)  # day label
    g=d.groupby(sh.date)
    D=pd.DataFrame({'o':g.open.first(),'h':g.high.max(),'l':g.low.min(),'c':g.close.last()})
    D=D[D.index.map(lambda x: x.weekday()<5)]
    pc=D.c.shift(); tr=np.maximum(D.h-D.l, np.maximum(abs(D.h-pc),abs(D.l-pc)))
    D['atr']=tr.rolling(14).mean().shift(1)   # known at start of day
    D['sma200']=D.c.rolling(200).mean()
    return D
def T(date,hm,tz): return pd.Timestamp(f'{date} {hm}',tz=tz)
def nfp(date):
    d=pd.Timestamp(date); return d.weekday()==4 and d.day<=7

def overnight(s, k=1.5, trend=True, tz=NY):
    D=dbars(s,tz,16); days=list(D.index); out=[]
    for a,b in zip(days[:-1],days[1:]):
        r=D.loc[a]
        if pd.Timestamp(a).weekday()==4 or np.isnan(r.atr): continue
        if trend and not (r.c>r.sma200): continue
        # D label a = session ending 16:00 on a+? ; label shift: bars from (a 16:00) to (a+1 16:00) -> label a. Use calendar day a+1 entry? simpler: entry at evening of day whose close completed
        ed=(pd.Timestamp(a)+pd.Timedelta(days=1)).date()  # day whose 16:00 close is r.c
        if pd.Timestamp(ed).weekday()>4: continue
        xd=(pd.Timestamp(ed)+pd.Timedelta(days=1)).date()
        if pd.Timestamp(xd).weekday()>4: continue
        t=run_trade(s,T(ed,'18:15',tz),1,k*r.atr,None,T(xd,'09:30',tz))
        if t: out.append(t)
    return pd.DataFrame(out)

def gold_overnight(k=1.5, exit_hm='03:00', trend=False, s='xauusd'):
    D=dbars(s,NY,17); out=[]
    for a in D.index:
        r=D.loc[a]
        ed=(pd.Timestamp(a)+pd.Timedelta(days=1)).date()
        if pd.Timestamp(ed).weekday()>=4 or np.isnan(r.atr): continue
        if trend and not r.c>r.sma200: continue
        xd=(pd.Timestamp(ed)+pd.Timedelta(days=1)).date()
        t=run_trade(s,T(ed,'18:15',NY),1,k*r.atr,None,T(xd,exit_hm,NY))
        if t: out.append(t)
    return pd.DataFrame(out)

def ny_fade(s, k=0.3, stopk=0.5, newsskip=True):
    d=daily(s,NY); D=dbars(s,NY,16); out=[]
    days=sorted(set(d.index.date))
    atr=D.atr
    for day in days:
        if pd.Timestamp(day).weekday()>4: continue
        if newsskip and nfp(day): continue
        lab=(pd.Timestamp(day)-pd.Timedelta(days=1)).date()
        if lab not in atr.index or np.isnan(atr[lab]): continue
        A=atr[lab]
        try:
            o=d.loc[T(day,'09:30',NY)].open; c=d.loc[T(day,'09:45',NY)].close
        except KeyError: continue
        m=c-o
        if abs(m)<k*A: continue
        dr=-np.sign(m)
        t=run_trade(s,T(day,'10:00',NY),dr,stopk*A,abs(m),T(day,'15:45',NY))
        if t: out.append(t)
    return pd.DataFrame(out)

def asia_regime(s, mode='orb', q=0.5, newsskip=True):
    """Asia range 19:00-02:00 NY. orb: if range/ATR<q, trade first M15 close break 02:00-05:00 NY, stop other side, target 1.5R, exit 11:00.
       fade: if range/ATR>q, fade first break, target mid, stop 0.5 range beyond"""
    d=daily(s,NY); D=dbars(s,NY,17); out=[]
    for lab in D.index:
        day=(pd.Timestamp(lab)+pd.Timedelta(days=1)).date()
        if pd.Timestamp(day).weekday()>4: continue
        if newsskip and nfp(day): continue
        A=D.loc[lab].atr
        if np.isnan(A): continue
        w=d[T(lab,'19:00',NY):T(day,'01:45',NY)]
        if len(w)<20: continue
        H,L=w.high.max(),w.low.min(); R=H-L; ratio=R/A
        if mode=='orb' and ratio>=q: continue
        if mode=='fade' and ratio<=q: continue
        x=d[T(day,'02:00',NY):T(day,'04:45',NY)]
        for ts,b in x.iterrows():
            if b.close>H or b.close<L:
                up=b.close>H
                if mode=='orb':
                    dr=1 if up else -1; st=abs(b.close-(L if up else H)); tg=1.5*st
                else:
                    dr=-1 if up else 1; st=abs(b.close-(H if up else L))+0.5*R; tg=abs(b.close-(H+L)/2)
                if st<=0: break
                t=run_trade(s,ts+pd.Timedelta(minutes=15),dr,st,tg,T(day,'11:00',NY))
                if t: out.append(t)
                break
    return pd.DataFrame(out)

def month_end(pairs=('eurusd','gbpusd','audusd'), stopk=0.5):
    spx=dbars('usa500idxusd',NY,16); out=[]
    for s in pairs:
        D=dbars(s,NY,17)
        idx=pd.to_datetime(pd.Series(D.index))
        last=idx.groupby([idx.dt.year,idx.dt.month]).max()
        for lab in last:
            # label lab = session ending lab+1 17:00 ; trading calendar day = lab+1 ; use lab itself as last day approx
            day=lab.date()
            m0=pd.Timestamp(day).replace(day=1)
            sx=spx[(pd.to_datetime(spx.index)>=m0-pd.Timedelta(days=1))&(pd.to_datetime(spx.index)<pd.Timestamp(day))]
            if len(sx)<5: continue
            mtd=sx.c.iloc[-1]/sx.o.iloc[0]-1
            dr=1 if mtd>0 else -1   # USD selling when US equities up -> buy XXXUSD
            A=D.atr.get(day,np.nan)
            if np.isnan(A): continue
            t=run_trade(s,T(day,'10:00',LON),dr,stopk*A,None,T(day,'16:00',LON))
            if t: out.append(t)
    return pd.DataFrame(out)

def pairs_eurgbp(z_in=2.0, look=240, maxh=48):
    a=get('eurusd')[0].close.resample('1h').last().dropna(); b=get('gbpusd')[0].close.resample('1h').last().dropna()
    j=pd.concat([a,b],axis=1,keys=['a','b']).dropna(); sp=np.log(j.a/j.b)
    mu=sp.rolling(look).mean(); sd=sp.rolling(look).std(); z=(sp-mu)/sd
    out=[]; i=look; n=len(sp); zv=z.values; spv=sp.values; ix=sp.index
    while i<n-maxh-1:
        if abs(zv[i])>z_in and abs(zv[i])<z_in+1.5:
            dr=-np.sign(zv[i]); e=spv[i+1]; stopd=1.5*sd.values[i]
            x=None
            for k in range(i+1,i+1+maxh):
                if dr*(spv[k]-e)<=-stopd: x=spv[k]; break
                if dr*zv[k]>=0 : x=spv[k]; break
            if x is None: x=spv[i+1+maxh]; k=i+1+maxh
            g=dr*(x-e); cost=(1.4e-4/a.iloc[i]+1.9e-4/b.iloc[i])  # both legs in log terms
            out.append(dict(sym='eurgbp_syn',t=ix[i],dir=dr,gross=g,stop=stopd,R=(g-cost)/stopd,Rs=(g-1.5*cost)/stopd,exit_t=ix[k]))
            i=k+1
        else: i+=1
    return pd.DataFrame(out)
