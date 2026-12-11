"""AER223 frozen target mechanisms with pre-return executable extension. No outcome is read here."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.adapters.storage import Snapshot
from quant_research.lanes import aer_actual

EQ_A='159915.SZ'; EQ_B='159919.SZ'; BOND='511260.SH'; GOLD='518880.SH'
CODES=(EQ_A,EQ_B,BOND,GOLD,'511010.SH')
REQUIRED={
 'breadth_binary':{'information':{EQ_B:'new_trade',BOND:'holding'},'matched':{EQ_B:'new_trade',BOND:'holding'}},
 'quiet_trend':{'information':{EQ_A:'new_trade',BOND:'holding'},'matched':{EQ_A:'holding',BOND:'holding'}},
 'correlation_hedge':{'information':{EQ_A:'new_trade',BOND:'holding'},'matched':{EQ_A:'holding',BOND:'holding'}},
 'relative_equity':{'information':{EQ_A:'new_trade',EQ_B:'new_trade',BOND:'holding'},'matched':{EQ_A:'holding',EQ_B:'holding',BOND:'holding'}},
 'duration_minvol':{'information':{'511010.SH':'new_trade',BOND:'holding'},'matched':{BOND:'holding'}},
 'quiet_switch':{'information':{EQ_A:'new_trade',BOND:'holding'},'matched':{EQ_A:'new_trade',BOND:'holding'}},
 'correlation_switch':{'information':{EQ_A:'new_trade',BOND:'holding'},'matched':{BOND:'holding'}},
 'relative_equity_full':{'information':{EQ_A:'new_trade',EQ_B:'new_trade'},'matched':{EQ_A:'holding',EQ_B:'holding'}},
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
  if kind=='breadth_binary':
   b1=float(np.sign(r[EQ_A]).mean());b2=float(np.sign(r[EQ_B]).mean())
   equity=.5 if b1>0 and b2>0 else 0.
   parent=.5 if (b1+b2)>0 else 0.
   allocations={'information':{EQ_B:equity,BOND:1.-equity},'matched':{EQ_B:parent,BOND:1.-parent}}
   row.update(breadth_a=b1,breadth_b=b2,binary_confirmation=equity,binary_parent=parent)
  elif kind=='quiet_trend':
   vol20=float(r[EQ_A].tail(20).std());vol63=float(sd[EQ_A]);trend20=float((1+r[EQ_A].tail(20)).prod()-1.)
   calm=vol20<=vol63 and trend20>0
   equity=.2+(.2 if calm else 0.)
   allocations={'information':{EQ_A:equity,BOND:1.-equity},'matched':{EQ_A:.2,BOND:.8}}
   row.update(volatility_20=vol20,volatility_63=vol63,equity_20_return=trend20,calm_positive=bool(calm))
  elif kind=='correlation_hedge':
   corr=float(r[[EQ_A,BOND]].tail(20).corr().loc[EQ_A,BOND]);hedged=corr<0
   equity=.3 if hedged else 0.
   allocations={'information':{EQ_A:equity,BOND:1.-equity},'matched':{EQ_A:.15,BOND:.85}}
   row.update(equity_bond_correlation=corr,negative_correlation=bool(hedged))
  elif kind=='relative_equity':
   a=float((1+r[EQ_A].tail(20)).prod()-1.);bret=float((1+r[EQ_B].tail(20)).prod()-1.)
   winner=EQ_A if a>bret else EQ_B
   allocations={'information':{winner:.5,BOND:.5},'matched':{EQ_A:.25,EQ_B:.25,BOND:.5}}
   row.update(equity_a_20_return=a,equity_b_20_return=bret,selected_equity=winner)
  elif kind=='duration_minvol':
   short='511010.SH';vol_short=float(r[short].tail(20).std());vol_bond=float(r[BOND].tail(20).std())
   selected=short if vol_short<vol_bond else BOND
   allocations={'information':{selected:1.},'matched':{BOND:1.}}
   row.update(duration_short_vol20=vol_short,duration_bond_vol20=vol_bond,selected_duration=selected)
  elif kind=='quiet_switch':
   vol20=float(r[EQ_A].tail(20).std());vol63=float(sd[EQ_A]);trend20=float((1+r[EQ_A].tail(20)).prod()-1.)
   calm=vol20<=vol63 and trend20>0
   info=EQ_A if calm else BOND;simple=EQ_A if trend20>0 else BOND
   allocations={'information':{info:1.},'matched':{simple:1.}}
   row.update(volatility_20=vol20,volatility_63=vol63,equity_20_return=trend20,calm_positive=bool(calm))
  elif kind=='correlation_switch':
   corr=float(r[[EQ_A,BOND]].tail(20).corr().loc[EQ_A,BOND]);hedged=corr<0
   selected=EQ_A if hedged else BOND
   allocations={'information':{selected:1.},'matched':{BOND:1.}}
   row.update(equity_bond_correlation=corr,negative_correlation=bool(hedged))
  elif kind=='relative_equity_full':
   a=float((1+r[EQ_A].tail(20)).prod()-1.);bret=float((1+r[EQ_B].tail(20)).prod()-1.)
   winner=EQ_A if a>bret else EQ_B
   allocations={'information':{winner:1.},'matched':{EQ_A:.5,EQ_B:.5}}
   row.update(equity_a_20_return=a,equity_b_20_return=bret,selected_equity=winner)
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
