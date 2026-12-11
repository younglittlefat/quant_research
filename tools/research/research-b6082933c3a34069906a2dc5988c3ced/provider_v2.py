"""AER221 frozen portfolio hypotheses; causal targets, native engine unchanged."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.adapters.storage import Snapshot
from quant_research.lanes import aer_actual
FOUR=('159915.SZ','159919.SZ','511260.SH','518880.SH')
BONDS=('511010.SH','511260.SH')
REQUIRED={'downside_budget':['511260.SH'],'bond_hurdle':['511260.SH'],'duration_rotation':list(BONDS),'participation_budget':['159919.SZ','511260.SH'],'calendar_allocation':['159919.SZ','511260.SH']}

def normalized(v):
 v=np.asarray(v,float);return v/v.sum() if v.sum()>0 else v

def generate(base,returns,observed,amount,kind):
 outputs={role:base*0. for role in ('information','matched')};rows=[];allocations=None
 codes=BONDS if kind=='duration_rotation' else (('159915.SZ','159919.SZ','511260.SH') if kind=='participation_budget' else (('159919.SZ','511260.SH') if kind=='calendar_allocation' else FOUR))
 loc=[base.columns.get_loc(c) for c in codes]
 calendar=pd.DatetimeIndex(returns.index)
 month=pd.Series(calendar,index=calendar).groupby(calendar.to_period('M'))
 tom=set()
 for _,days in month:
  tom.update(days.iloc[:3]);tom.add(days.iloc[-1])
 for ordinal,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);gross=float(b.sum());risk=returns.loc[:date].tail(63).reindex(columns=base.columns)
  needed=list(set(codes)|set(base.columns[b>0]));seen=observed.reindex(index=risk.index,columns=needed).fillna(False)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
  if kind=='participation_budget':
   a=amount.reindex(index=risk.index,columns=codes[:2]);ready=ready and np.isfinite(a.to_numpy()).all() and (a.to_numpy()>0).all()
  row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'rebalance':False,'source_qualified':int(ready)}
  if not ready:
   for role in outputs:outputs[role].loc[date]=b
   allocations=None;rows.append(row);continue
  r=risk.loc[:,codes];sd=r.std();require((sd>0).all(),'zero dispersion')
  rebalance=allocations is None or ordinal%20==0 or kind=='calendar_allocation'
  if rebalance:
   if kind=='downside_budget':
    loss=r.clip(upper=0).pow(2).mean();require((loss>0).all(),'zero downside moment')
    allocations={'information':normalized(1/loss),'matched':normalized(1/r.var())}
   elif kind=='bond_hurdle':
    total=np.log1p(r).sum();info=total.gt(total['511260.SH']);info['511260.SH']=True
    parent=total.gt(0)
    allocations={'information':normalized(info/sd),'matched':normalized(parent/sd)}
    row.update(information_selected=int(info.sum()),matched_selected=int(parent.sum()),bond_log_hurdle=float(total['511260.SH']))
   elif kind=='duration_rotation':
    total=np.log1p(r).sum();chosen=min(codes,key=lambda c:(-float(total[c]),c));w=np.zeros(len(codes));w[codes.index(chosen)]=1
    allocations={'information':w,'matched':np.array([0.,1.])};row['selected']=chosen
   elif kind=='participation_budget':
    signed=((a*np.sign(r[list(codes[:2])])).sum()/a.sum()).mean();plain=np.sign(r[list(codes[:2])]).mean().mean()
    eq=max(0.,float(signed));eq_plain=max(0.,float(plain))
    allocations={'information':np.array([0.,eq,1-eq]),'matched':np.array([0.,eq_plain,1-eq_plain])};row.update(signed_amount_balance=float(signed),plain_sign_balance=float(plain))
   else:
    eq=float(date in tom);allocations={'information':np.array([eq,1-eq]),'matched':np.array([4/21,17/21])};row['turn_of_month']=bool(eq)
  row['rebalance']=bool(rebalance)
  cov=risk.cov().to_numpy();variance=lambda w:max(0.,float(w@cov@w));ceiling=variance(b)
  row.update(base_variance=ceiling,base_gross=gross)
  for role,a0 in allocations.items():
   w=np.zeros(len(b));w[loc]=gross*a0;v=variance(w);scale=min(1.,np.sqrt(ceiling/v)) if v>1e-28 else 0.;t=w*scale
   require(np.isfinite(t).all() and t.min()>=0 and t.sum()<=gross+1e-10,'invalid allocation')
   require(variance(t)<=ceiling+1e-12,'Base covariance ceiling violated')
   outputs[role].loc[date]=t;row.update({role+'_scale':float(scale),role+'_variance':variance(t),role+'_gross':float(t.sum())})
   for c,value in zip(codes,a0):row[role+'_raw_'+c]=float(value)
  rows.append(row)
 return outputs,pd.DataFrame(rows)

def prepare(request):
 p=aer_actual.prepare(request);config=request['config']
 def panel(key):
  f=pd.read_parquet(verify_ref(config[key],request['workspace']));f.trade_date=pd.to_datetime(f.trade_date);return f.set_index('trade_date')
 amount=None
 if config['kind']=='participation_budget':
  q=Snapshot(config['snapshot_root']).table('etf_quotes');amount=q.pivot(index='trade_date',columns='ts_code',values='raw_amount')
 targets,receipt=generate(p['targets'],panel('risk_returns_ref'),panel('observed_ref'),amount,config['kind'])
 receipt['role']=config['role'];receipt['kind']=config['kind'];receipt['information_clock']='T-close observed inputs only; first-vintage and exact opening capacity remain uncertified.'
 start=pd.Timestamp(receipt.loc[receipt.risk_ready,'formation_date'].iloc[0]).date().isoformat()
 required=list(REQUIRED[config['kind']])
 if config['kind']=='duration_rotation' and config['role']=='matched':required=['511260.SH']
 p.update(targets=targets[config['role']],details={'decisions':p['sessions'],'receipt':receipt,'implementation':{'signal_start':start,'required_instruments':required}})
 return p
