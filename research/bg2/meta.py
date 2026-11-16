import numpy as np, pandas as pd, pickle
from strats import dbars
from eng import split, stats
T1=pickle.load(open('trades1.pkl','rb')); base=T1['ovn_usatechidxusd_k1.0_trFalse'].copy()
base['t']=pd.to_datetime(base.t,utc=True)
D=dbars('usatechidxusd','America/New_York',16); lr=np.log(D.c).diff()
F=pd.DataFrame({'r1':lr,'r5':lr.rolling(5).sum(),'rv':lr.rolling(5).std()/lr.rolling(60).std(),'tr':D.c/D.sma200-1})
F.index=pd.to_datetime(F.index)+pd.Timedelta(days=1)
base['d']=base.t.dt.tz_convert('America/New_York').dt.normalize().dt.tz_localize(None)
X=base.join(F,on='d').dropna(subset=['r1','r5','rv','tr']); X['wd']=X.d.dt.weekday
cols=['r1','r5','rv','tr','wd']; X['y']=(X.R>0).astype(float)
def fit(A,y,l2=1.0):
    A=np.c_[np.ones(len(A)),A]; w=np.zeros(A.shape[1])
    for _ in range(300):
        p=1/(1+np.exp(-A@w)); g=A.T@(p-y)/len(y)+l2*np.r_[0,w[1:]]/len(y); H=(A.T*(p*(1-p)))@A/len(y)+np.eye(len(w))*l2/len(y)
        w-=np.linalg.solve(H,g)
    return w
take=[]
for y in range(2020,2027):
    trn=X[X.t.dt.year<y]; tst=X[X.t.dt.year==y]
    mu,sd=trn[cols].mean(),trn[cols].std(); w=fit(((trn[cols]-mu)/sd).values,trn.y.values)
    A=np.c_[np.ones(len(tst)),((tst[cols]-mu)/sd).values]; p=1/(1+np.exp(-A@w))
    take.append(tst[p>0.55])
M=pd.concat(take); sp=split(M)
print('meta',{k:stats(v) for k,v in sp.items() if k!='hold'})
pickle.dump(M,open('meta_tr.pkl','wb'))
