import pandas as pd, glob, os
def load(sym):
    p=f'data/{sym}.pkl'
    if os.path.exists(p): return pd.read_pickle(p)
    f=glob.glob(f'data/{sym}-m15-*.csv')[0]
    d=pd.read_csv(f); d['t']=pd.to_datetime(d.timestamp,unit='ms',utc=True)
    d=d.set_index('t')[['open','high','low','close']]
    flat=(d.high==d.low)
    d=d[~flat]
    d.to_pickle(p); return d
