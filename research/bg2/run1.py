import itertools, json, pickle
from strats import *
res={}; trades={}
def rec(name,tr):
    trades[name]=tr
    if len(tr)==0: res[name]={}; print(name,'none'); return
    sp=split(tr); res[name]={k:stats(v) for k,v in sp.items() if k!='hold'}
    print(name, res[name], flush=True)
for s in ['usatechidxusd','usa500idxusd','usa30idxusd']:
    for k,tr_ in itertools.product([1.0,2.0],[True,False]): rec(f'ovn_{s}_k{k}_tr{tr_}',overnight(s,k,tr_))
for k,ex,tr_ in itertools.product([1.0,2.0],['03:00','08:00'],[False,True]): rec(f'gold_ovn_k{k}_x{ex}_tr{tr_}',gold_overnight(k,ex,tr_))
for s in ['usa30idxusd','usa500idxusd','usatechidxusd']:
    for k,st in itertools.product([0.2,0.35],[0.4,0.7]): rec(f'nyfade_{s}_k{k}_st{st}',ny_fade(s,k,st))
for s in ['eurusd','gbpusd','usdjpy','xauusd']:
    for mode,q in [('orb',0.4),('orb',0.6),('fade',0.6),('fade',0.9)]: rec(f'asia_{mode}_{s}_q{q}',asia_regime(s,mode,q))
for st in [0.3,0.6]: rec(f'monthend_st{st}',month_end(stopk=st))
for zi,lk in itertools.product([2.0,2.5],[120,480]): rec(f'pairs_z{zi}_lk{lk}',pairs_eurgbp(zi,lk))
pickle.dump(trades,open('trades1.pkl','wb')); json.dump(res,open('res1.json','w'),indent=1)
