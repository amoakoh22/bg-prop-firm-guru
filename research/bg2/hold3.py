import pickle, pandas as pd, numpy as np
from eng import stats, split
from nano import nano
T=pickle.load(open('trades3.pkl','rb')); T1=pickle.load(open('trades1.pkl','rb'))
ref=T1['ovn_usatechidxusd_k1.0_trTrue']; ref['t']=pd.to_datetime(ref.t,utc=True)
for f in ['ovnvol_k1.0_expand','tom_usatechidxusd']:
    tr=T[f]; tr['t']=pd.to_datetime(tr.t,utc=True); tr['exit_t']=pd.to_datetime(tr.exit_t,utc=True)
    h=split(tr)['hold']
    print(f,'HOLD',stats(h),'stress',stats(h,'Rs'),'byyear',{y:stats(g)['pf'] for y,g in h.groupby(h.t.dt.year)})
    for risk in [20,40,80]: print('  risk',risk,nano(h,risk),'stress',nano(h,risk,'Rs'))
    a=h.set_index(h.t.dt.date).R; b=split(ref)['hold'].set_index(split(ref)['hold'].t.dt.date).R
    j=pd.concat([a,b],axis=1).fillna(0); print('  corr w/ NAS ovn base daily R:',round(j.corr().iloc[0,1],2))
