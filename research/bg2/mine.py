# hour x weekday x symbol data-mining with BH-FDR on train, then val sign check (hold-out untouched here)
import numpy as np, pandas as pd, json
from eng import get, COST, NY
from math import erfc, sqrt
rows=[]
for s in COST:
    d=get(s)[0]; h=d.close.resample('1h').last(); o=d.open.resample('1h').first()
    r=(h-o).dropna(); r.index=r.index.tz_convert(NY)
    p=d.close.resample('1D').last().dropna().mean()
    for per,m in [('train',r.index.year<=2022),('val',(r.index.year>=2023)&(r.index.year<=2024))]:
        x=r[m]; g=x.groupby([x.index.weekday,x.index.hour])
        for (w,hr),v in g:
            if w>4 or len(v)<30: continue
            net=abs(v.mean())-COST[s]
            rows.append(dict(sym=s,per=per,wd=w,hr=hr,n=len(v),mean=v.mean(),t=v.mean()/v.std()*np.sqrt(len(v)),netabs=net))
R=pd.DataFrame(rows); tr=R[R.per=='train'].copy()
tr['p']=[erfc(abs(v)/sqrt(2)) for v in tr.t]; tr=tr.sort_values('p'); m=len(tr)
tr['bh']=tr.p.values<=(np.arange(1,m+1)/m*0.05)
sig=tr[tr.bh&(tr.netabs>0)]
va=R[R.per=='val'].set_index(['sym','wd','hr'])
sig['val_mean']=[va.loc[(a,b,c),'mean'] if (a,b,c) in va.index else np.nan for a,b,c in zip(sig.sym,sig.wd,sig.hr)]
sig['val_same_sign_net']=np.sign(sig.val_mean)==np.sign(sig['mean'])
sig['val_net']=abs(sig.val_mean)-sig.sym.map(COST)
print('tests',m,'BH-significant & cost-beating',len(sig))
print(sig.to_string())
sig.to_csv('mine_sig.csv',index=False)
