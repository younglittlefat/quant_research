"""AER224 causal mechanisms. No account outcome is loaded by this provider."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual
EQ_A='159915.SZ'; EQ_B='159919.SZ'; BOND='511260.SH'; GOLD='518880.SH'
CODES=(EQ_A, EQ_B, BOND, GOLD)
REQUIRED={
 'opportunity_quiet':{'information':{EQ_A:'new_trade',BOND:'new_trade'},'matched':{EQ_A:'new_trade',BOND:'new_trade'}},
 'downside_quiet':{'information':{EQ_A:'new_trade',BOND:'new_trade'},'matched':{EQ_A:'new_trade',BOND:'new_trade'}},
 'friction_leader':{'information':{EQ_A:'new_trade',EQ_B:'new_trade'},'matched':{EQ_A:'new_trade',EQ_B:'new_trade'}},
 'serial_regime':{'information':{EQ_B:'new_trade',BOND:'new_trade'},'matched':{EQ_B:'new_trade',BOND:'new_trade'}},
 'tail_dispersion':{'information':{EQ_A:'new_trade',EQ_B:'new_trade',GOLD:'new_trade'},'matched':{GOLD:'holding'}},
 'covariance_mix':{'information':{EQ_B:'new_trade',GOLD:'new_trade'},'matched':{EQ_B:'holding',GOLD:'holding'}}}
FRICTION=2*.002 + 2*5/50000

def generate(base,returns,observed,kind):
 outputs={role:base*0. for role in ('information','matched')};rows=[];held=None
 for date in base.index:
  b=base.loc[date].to_numpy(float);gross=float(b.sum())
  risk=returns.loc[:date].tail(63).reindex(columns=base.columns)
  needed=set(CODES)|set(base.columns[b>0]);seen=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
  row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'base_gross':gross}
  if not ready:
   held=None
   for role in outputs:outputs[role].loc[date]=b
   rows.append(row);continue
  r=risk.loc[:,list(CODES)];sd=r.std();require((sd>0).all(),'zero dispersion');allocations={}
  if kind=='downside_quiet':
   x=r[EQ_A].tail(20);trend=float((1+x).prod()-1);calm=float(x.std())<=float(sd[EQ_A]) and trend>0
   loss=float(np.square(np.minimum(x,0)).mean());gain=float(np.square(np.maximum(x,0)).mean())
   selected=EQ_A if calm and loss<=gain else BOND;parent=EQ_A if calm else BOND
   allocations={'information':{selected:1.},'matched':{parent:1.}}
   row.update(trend20=trend,quiet=bool(calm),loss_second_moment=loss,gain_second_moment=gain,selected=selected,parent=parent)
  elif kind=='opportunity_quiet':
   x=r[EQ_A].tail(20);trend=float((1+x).prod()-1);bond_return=float((1+r[BOND].tail(20)).prod()-1)
   calm=float(x.std())<=float(sd[EQ_A]) and trend>0
   selected=EQ_A if calm and trend>bond_return else BOND;parent=EQ_A if calm else BOND
   allocations={'information':{selected:1.},'matched':{parent:1.}}
   row.update(trend20=trend,bond_return20=bond_return,quiet=bool(calm),selected=selected,parent=parent)
  elif kind=='friction_leader':
   a=float((1+r[EQ_A].tail(20)).prod()-1);z=float((1+r[EQ_B].tail(20)).prod()-1);leader=EQ_A if a>z else EQ_B
   spread=a-z
   if held is None:held=leader
   elif (held==EQ_A and spread < -FRICTION) or (held==EQ_B and spread > FRICTION):held=leader
   allocations={'information':{held:1.},'matched':{leader:1.}}
   row.update(relative_return20=spread,friction=FRICTION,selected=held,parent=leader)
  elif kind=='serial_regime':
   x=r[EQ_B];rho=float(x.autocorr(lag=1));short=float((1+x.tail(5)).prod()-1)
   equity=(short>0) if rho>=0 else (short<0)
   selected=EQ_B if equity else BOND;parent=EQ_B if short>0 else BOND
   allocations={'information':{selected:1.},'matched':{parent:1.}}
   row.update(autocorrelation63=rho,return5=short,selected=selected,parent=parent)
  elif kind=='tail_dispersion':
   pool=[EQ_A,EQ_B,GOLD];loss=np.square(np.minimum(r[pool],0));scores=loss.max()/loss.sum()
   require(np.isfinite(scores).all(),'invalid loss concentration')
   selected=min(pool,key=lambda c:(float(scores[c]),c));parent=min(pool,key=lambda c:(float(sd[c]),c))
   allocations={'information':{selected:1.},'matched':{parent:1.}}
   row.update(selected=selected,parent=parent)
   for c in pool:row['tail_share_'+c]=float(scores[c])
  elif kind=='covariance_mix':
   corr=float(r[[EQ_B,GOLD]].tail(20).corr().loc[EQ_B,GOLD]);low=min([EQ_B,GOLD],key=lambda c:(float(sd[c]),c))
   weights={EQ_B:.5,GOLD:.5} if corr<0 else {low:1.}
   allocations={'information':weights,'matched':{EQ_B:.5,GOLD:.5}}
   row.update(correlation20=corr,diversifying=bool(corr<0),fallback_low_vol=low)
  else:raise ValueError(kind)
  cov=risk.cov().to_numpy();ceiling=max(0.,float(b@cov@b));row['base_variance']=ceiling
  for role,weights in allocations.items():
   w=np.zeros(len(b))
   for code,value in weights.items():w[base.columns.get_loc(code)]=gross*float(value)
   variance=max(0.,float(w@cov@w));factor=min(1.,np.sqrt(ceiling/variance)) if variance>1e-28 else 0.;t=w*factor
   require(np.isfinite(t).all() and t.min()>=0 and t.sum()<=gross+1e-10,'invalid allocation')
   require(float(t@cov@t)<=ceiling+1e-12,'Base covariance ceiling violated')
   outputs[role].loc[date]=t;row.update({role+'_scale':float(factor),role+'_variance':float(t@cov@t),role+'_gross':float(t.sum())})
   for code,value in weights.items():row[role+'_raw_'+code]=float(value)
  rows.append(row)
 return outputs,pd.DataFrame(rows)

def prepare(request):
 p=aer_actual.prepare(request);config=request['config']
 def panel(key):
  frame=pd.read_parquet(verify_ref(config[key],request['workspace']));frame.trade_date=pd.to_datetime(frame.trade_date)
  return frame.set_index('trade_date')
 targets,receipt=generate(p['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'])
 receipt['role']=config['role'];receipt['kind']=config['kind'];receipt['information_clock']='T close observed prefix; historical first-vintage and exact opening depth uncertified'
 start=pd.Timestamp(receipt.loc[receipt.risk_ready,'formation_date'].iloc[0]).date().isoformat();participation=REQUIRED[config['kind']][config['role']]
 p.update(targets=targets[config['role']],details={'decisions':p['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':start,'required_instruments':list(participation),'participation':participation}})
 return p
