"""Price-activity/amount proxy-guided configuration, not an impact-charging engine."""
import numpy as np
import pandas as pd
import aer245_bound as common
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
SECTORS=common.SECTORS
REQUIRED={'information':{c:'new_trade' for c in SECTORS},'matched':{c:'holding' for c in SECTORS},'volume':{c:'new_trade' for c in SECTORS}}

def bounded_inverse(k):
 k=np.asarray(k,dtype=float);require(len(k)==6 and np.isfinite(k).all() and (k>=0).all(),'bad proxy')
 if k.max()==0.:return np.repeat(1./6,6)
 zero=k==0.;positive=~zero;w=np.zeros(6)
 if zero.any() and 1.-.05*positive.sum()<=.35*zero.sum():
  w[positive]=.05;w[zero]=(1.-w.sum())/zero.sum();return w
 w[zero]=.35;remaining=1.-w.sum();scaled=k[positive]/k.max();lo=0.;hi=float(scaled.max()*.35)
 for _ in range(80):
  lam=(lo+hi)/2.;p=np.clip(lam/scaled,.05,.35)
  if p.sum()<remaining:lo=lam
  else:hi=lam
 w[positive]=np.clip((lo+hi)/2./scaled,.05,.35)
 require(abs(w.sum()-1.)<1e-10 and w.min()>=.05-1e-12 and w.max()<=.35+1e-12,'invalid bounded solution')
 return w

def generate(base,returns,observed,role,amounts):
 require(role in REQUIRED,'bad role');out=base*0.;rows=[];columns=list(base.columns)
 for date in base.index:
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=columns);a=amounts.loc[:date,list(SECTORS)].tail(63)*1000.
  needed=set(SECTORS)|set(base.columns[b>0]);seen=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
  ready=len(risk)==len(a)==63 and np.isfinite(risk.to_numpy()).all() and np.isfinite(a.to_numpy()).all() and (a.to_numpy()>0).all() and seen.all().all()
  row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'base_gross':float(b.sum()),'role':role}
  if not ready:out.loc[date]=b;rows.append(row);continue
  k=(risk[list(SECTORS)].abs()/a).mean().to_numpy(float);k0=1./a.mean().to_numpy(float)
  w=np.repeat(1./6,6) if role=='matched' else bounded_inverse(k0 if role=='volume' else k)
  raw=np.zeros(44)
  for c,v in zip(SECTORS,w):raw[columns.index(c)]=float(b.sum())*float(v)
  target,scale,ceiling=common._risk_cap(b,raw,risk.cov().to_numpy(float));out.loc[date]=target
  row.update(selected='price_activity_amount' if role=='information' else 'equal_sector' if role=='matched' else 'amount_only',sector_weights=str({c:float(v) for c,v in zip(SECTORS,w)}),proxy_k_min=float(k.min()),proxy_k_max=float(k.max()),volume_k_min=float(k0.min()),volume_k_max=float(k0.max()),risk_scale=scale,target_gross=float(target.sum()),base_variance=ceiling,raw_gross=float(raw.sum()))
  rows.append(row)
 return out,pd.DataFrame(rows)

def prepare(request):
 config=request['config'];prepared=aer_actual.prepare(request)
 def panel(key):
  x=pd.read_parquet(verify_ref(config[key],request['workspace']));x['trade_date']=pd.to_datetime(x.trade_date);return x.set_index('trade_date')
 quote=pd.read_parquet(verify_ref(config['quote_ref'],request['workspace']));quote.trade_date=pd.to_datetime(quote.trade_date);amount=quote.pivot(index='trade_date',columns='ts_code',values='raw_amount').sort_index()
 targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['role'],amount)
 first=receipt.loc[receipt.risk_ready,'formation_date'];require(len(first)>0,'no ready formation');part=REQUIRED[config['role']]
 prepared.update(targets=targets,details={'decisions':prepared['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':str(first.iloc[0].date()),'required_instruments':list(part),'participation':part}})
 return prepared