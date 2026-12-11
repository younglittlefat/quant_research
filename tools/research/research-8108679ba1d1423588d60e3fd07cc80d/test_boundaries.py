from common import provider
import numpy as np
import pandas as pd
from decimal import Decimal
P=provider()

def test_nominal_parallel_shift_exact_zero_and_zero_ten():
 z=pd.DataFrame({'y5_nominal':[3.83,4.13],'y10_nominal':[4.01,4.31]})
 slope,level,first,last=P.nominal_deltas(z)
 assert slope==Decimal('0.00') and level==Decimal('.30') and first==last==Decimal('.18')
 assert not slope<0 and not level<0

def test_quadratic_uncentered_bounded_objective():
 t=np.array([-.01,-.02,-.003]);g=np.array([.02,.03,-.001]);h=P.quadratic_weight(t,g)
 assert 0<=h<=.1
 x=g-t;objective=lambda v:np.mean((t+v*x)**2)
 assert objective(h)<=objective(0)+1e-14 and objective(h)<=objective(.1)+1e-14
 assert P.quadratic_weight(t,t)==0
 # Positive returns contribute to uncentered square, never silently discarded.
 assert P.quadratic_weight(np.array([.1]),np.array([0.]))==.1

def fixture(n=100):
 idx=pd.bdate_range('2020-01-01',periods=n);cols=[P.CN,P.HK,P.TEN,P.GOLD,*P.COMMODITIES,P.BANK,P.SEC]
 rng=np.random.default_rng(582);r=pd.DataFrame(rng.normal(.0002,.01,(n,len(cols))),index=idx,columns=cols)
 b=r*0.;b[P.CN]=1.;o=pd.DataFrame(True,index=idx,columns=cols);p={'eligible':o.copy()};return idx,r,b,o,p

def test_lagged_signal_dynamic_daily_static_fixed(monkeypatch):
 idx,r,b,o,p=fixture()
 def fake(k,d,panels,risk,history):
  pick=P.CN if idx.get_loc(d)%2 else P.HK
  return True,{q:pick for q in ('information','matched','price')},{'source_last_underlying':str(d.date())}
 monkeypatch.setattr(P,'source_signal',fake)
 t,rr=P.generate(b,r,o,P.KINDS[3],'information',p);ready=rr.loc[rr.risk_ready]
 assert len(ready)==37 and ready.selection_updated.all()
 assert ready.selected.ne(ready.selected.shift()).sum()==37
 assert rr.loc[:62,'base_fallback'].all() and t.iloc[:63].equals(b.iloc[:63])
 _,fixed=P.generate(b,r,o,P.KINDS[3],'fixed',p)
 assert not fixed.selection_updated.fillna(False).any() and fixed.loc[fixed.risk_ready].raw_weights.nunique()==1
 short,_=P.generate(b.iloc[:85],r,o,P.KINDS[3],'information',p);assert short.equals(t.iloc[:85])

def test_commodity_train_test_nonoverlap_and_original_weak_formula():
 idx,r,b,o,p=fixture();w=r.tail(83)
 ok,s,m=P.source_signal(P.KINDS[1],idx[-1],p,r.tail(63),w)
 assert ok and m['train_end']<m['test_start'] and m['train_end']==str(w.index[62].date()) and m['test_start']==str(w.index[63].date())
 raw=np.log1p(w.loc[:,P.COMMODITIES].tail(20)).sum()
 assert s['matched']==sorted(P.COMMODITIES,key=lambda c:(float(raw[c]),c))[0]

def test_holding_and_new_trade_declarations_not_conflated():
 for k in P.KINDS:
  assert set(P.REQUIRED[k])==set(P.ROLES[k])
  for role in P.STATIC[k]:assert set(P.REQUIRED[k][role].values())=={'holding'}
 assert P.REQUIRED[P.KINDS[0]]['information'][P.GOLD]=='new_trade'
 assert P.REQUIRED[P.KINDS[3]]['information']=={P.TEN:'holding'}
