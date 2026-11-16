import pickle, pandas as pd
from eng import stats, split
from nano import nano
T=pickle.load(open('trades1.pkl','rb'))
fin=['ovn_usatechidxusd_k1.0_trTrue','monthend_st0.6','pairs_z2.0_lk480']
T['ensemble']=pd.concat([T[f] for f in fin])
for f in fin+['ensemble']:
    tr=T[f]; tr['t']=pd.to_datetime(tr.t,utc=True); tr['exit_t']=pd.to_datetime(tr.exit_t,utc=True)
    h=split(tr)['hold']
    print(f,'HOLD',stats(h),'stress',stats(h,'Rs'))
    for risk in [25,50,100]:
        print('  risk',risk,'hold',nano(h,risk),'stress',nano(h,risk,'Rs'),'| train+val',nano(tr[tr.t<'2025-01-01'],risk))
