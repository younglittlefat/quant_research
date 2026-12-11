"""AER222 frozen target mechanisms. No outcome is read here."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.adapters.storage import Snapshot
from quant_research.lanes import aer_actual

EQ_A='159915.SZ'; EQ_B='159919.SZ'; BOND='511260.SH'; GOLD='518880.SH'
CODES=(EQ_A,EQ_B,BOND,GOLD)
REQUIRED={
 'duration_drawdown':{'information':{BOND:'holding'},'matched':{BOND:'holding'}},
 'breadth_concordance':{'information':{EQ_B:'new_trade',BOND:'holding'},'matched':{EQ_B:'new_trade',BOND:'holding'}},
 'conditional_gold':{'information':{GOLD:'new_trade',BOND:'holding'},'matched':{GOLD:'holding',BOND:'holding'}},
 'equity_reversal':{'information':{EQ_B:'new_trade',BOND:'holding'},'matched':{EQ_B:'holding',BOND:'holding'}},
 'volatility_breakout':{'information':{EQ_A:'new_trade',BOND:'holding'},'matched':{EQ_A:'holding',BOND:'holding'}},
}

def generate(base,returns,observed,kind):
 outputs={role:base*0. for role in ('information','matched')}
 rows=[]
 for date in base.index:
  b=base.loc[date].to_numpy(float);gross=float(b.sum())
  risk=returns.loc[:date].tail(63).reindex(columns=base.columns)
  needed=set(CODES)|set(base.columns[b>0])
  seen=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
  row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'base_gross':gross}
  if not ready:
   for role in outputs:outputs[role].loc[date]=b
   rows.append(row);continue
  r=risk.loc[:,list(CODES)]
  sd=r.std()
  require((sd>0).all(),'zero dispersion')
  allocations={}
  if kind=='duration_drawdown':
   trail=(1+r[BOND]).cumprod()
   dd=float(trail.iloc[-1]/trail.cummax().iloc[-1]-1.)
   scale=max(0.,min(1.,1.+dd/(float(sd[BOND])*np.sqrt(20.))))
   allocations={'information':{BOND:scale},'matched':{BOND:1.}}
   row.update(duration_drawdown=dd, duration_share=scale)
  elif kind=='breadth_concordance':
   b1=float(np.sign(r[EQ_A]).mean());b2=float(np.sign(r[EQ_B]).mean())
   matched=max(0.,(b1+b2)/2.)
   confirm=max(0.,min(b1,b2))
   allocations={'information':{EQ_B:confirm,BOND:1.-confirm},
                'matched':{EQ_B:matched,BOND:1.-matched}}
   row.update(breadth_a=b1,breadth_b=b2,confirmed_equity_share=confirm,unconfirmed_equity_share=matched)
  elif kind=='conditional_gold':
   cum=(1+r[EQ_B].tail(20)).prod()-1.
   shelter=.5 if cum<0 else 0.
   allocations={'information':{GOLD:shelter,BOND:1.-shelter},
                'matched':{GOLD:.25,BOND:.75}}
   row.update(equity_20_return=float(cum),gold_shelter=shelter)
  elif kind=='equity_reversal':
   cum=(1+r[EQ_B].tail(5)).prod()-1.
   eq=.5 if cum<0 else 0.
   allocations={'information':{EQ_B:eq,BOND:1.-eq},
                'matched':{EQ_B:.25,BOND:.75}}
   row.update(equity_5_return=float(cum),reversal_equity_share=eq)
  elif kind=='volatility_breakout':
   vol20=float(r[EQ_A].tail(20).std());vol63=float(sd[EQ_A])
   trend20=float((1+r[EQ_A].tail(20)).prod()-1.)
   breakout=vol20>vol63 and trend20>0
   eq=.2+(.3 if breakout else 0.)
   allocations={'information':{EQ_A:eq,BOND:1.-eq},
                'matched':{EQ_A:.2,BOND:.8}}
   row.update(volatility_20=vol20,volatility_63=vol63,equity_20_return=trend20,breakout=bool(breakout))
  else:raise ValueError(kind)
  cov=risk.cov().to_numpy()
  ceiling=max(0.,float(b@cov@b))
  row['base_variance']=ceiling
  for role,weights in allocations.items():
   w=np.zeros(len(b))
   for code,value in weights.items():w[base.columns.get_loc(code)]=gross*float(value)
   variance=max(0.,float(w@cov@w))
   factor=min(1.,np.sqrt(ceiling/variance)) if variance>1e-28 else 0.
   t=w*factor
   require(np.isfinite(t).all() and t.min()>=0 and t.sum()<=gross+1e-10,'invalid allocation')
   require(float(t@cov@t)<=ceiling+1e-12,'Base covariance ceiling violated')
   outputs[role].loc[date]=t
   row.update({role+'_scale':float(factor),role+'_variance':float(t@cov@t),
               role+'_gross':float(t.sum())})
   for code,value in weights.items():row[role+'_raw_'+code]=float(value)
  rows.append(row)
 return outputs,pd.DataFrame(rows)

def prepare(request):
 p=aer_actual.prepare(request)
 config=request['config']
 def panel(key):
  frame=pd.read_parquet(verify_ref(config[key],request['workspace']))
  frame.trade_date=pd.to_datetime(frame.trade_date)
  return frame.set_index('trade_date')
 targets,receipt=generate(p['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'])
 receipt['role']=config['role'];receipt['kind']=config['kind']
 receipt['information_clock']='T close retained prices only; first historical publication vintage and exact opening capacity uncertified.'
 start=pd.Timestamp(receipt.loc[receipt.risk_ready,'formation_date'].iloc[0]).date().isoformat()
 participation=REQUIRED[config['kind']][config['role']]
 p.update(targets=targets[config['role']],details={'decisions':p['sessions'],'receipt':receipt,
   'implementation':{'version':2,'signal_start':start,
                      'required_instruments':list(participation),'participation':participation}})
 return p
