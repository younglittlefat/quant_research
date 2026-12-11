"""AER245 frozen retained-prefix allocation rules; no realized outcome used."""
import numpy as np
import pandas as pd
from pathlib import Path
import importlib.util
OLD_PATH=Path(__file__).resolve().parents[3]/'tools/research/research-e49bca5b589040df93b7605390b0ad6f/provider.py'
_spec=importlib.util.spec_from_file_location('aer240_frozen',OLD_PATH);OLD=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(OLD)
from scipy.optimize import minimize
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
CN,MID,RED,TEN,GOLD='159919.SZ','510500.SH','510880.SH','511260.SH','518880.SH'
FUT,PROD='159980.SZ','512400.SH'
SECTORS=('512480.SH','512880.SH','512800.SH','512660.SH','159928.SZ','512170.SH')
SOURCE_CODES={'gold_unconditional_overlay':(CN,TEN,GOLD),'sector_diagonal_shrinkage':(TEN,*SECTORS),'metals_relative_pricing':(FUT,PROD),'realized_distribution_risk':(RED,CN),'style_estimated_continuation':(CN,MID,RED),'style_fixed_reference':(CN,MID,RED)}
REQUIRED={
 'gold_unconditional_overlay':{'information':{TEN:'holding',GOLD:'new_trade'},'matched':{TEN:'holding',GOLD:'new_trade'}},
 'sector_diagonal_shrinkage':{r:{TEN:'holding',**{c:'new_trade' for c in SECTORS}} for r in ('information','matched')},
 'metals_relative_pricing':{'information':{FUT:'new_trade',PROD:'new_trade'},'matched':{FUT:'holding',PROD:'holding'}},
 'realized_distribution_risk':{'information':{RED:'new_trade',CN:'new_trade'},'matched':{RED:'holding',CN:'holding'}},
 'style_estimated_continuation':{r:{MID:'new_trade',RED:'new_trade'} for r in ('information','matched')},
 'style_fixed_reference':{'information':{MID:'new_trade',RED:'new_trade'},'matched':{MID:'holding',RED:'holding'}}}

def _risk_cap(b,raw,cov):
 ceiling=max(0.,float(b@cov@b));var=max(0.,float(raw@cov@raw))
 factor=min(1.,np.sqrt(ceiling/var)) if var>1e-28 else 0.
 target=raw*factor
 require(np.isfinite(target).all() and target.min()>=-1e-12,'invalid target')
 require(target.sum()<=b.sum()+1e-10 and float(target@cov@target)<=ceiling+1e-12,'Base risk/gross cap broken')
 return target,float(factor),ceiling

def _sector_minvar(cov):
 matrix=cov*10000.;initial=np.repeat(1./6,6)
 result=minimize(lambda x:float(x@matrix@x),initial,jac=lambda x:2*matrix@x,method='SLSQP',bounds=[(.05,.35)]*6,constraints=[{'type':'eq','fun':lambda x:float(x.sum()-1),'jac':lambda x:np.ones(6)}],options={'ftol':1e-12,'maxiter':300})
 require(result.success and np.isfinite(result.x).all() and abs(result.x.sum()-1)<1e-8 and result.x.min()>=.05-1e-8 and result.x.max()<=.35+1e-8,'sector solver failed')
 return result.x

def ols(train,x,y):
 xv=train[x].to_numpy(float);yv=train[y].to_numpy(float);den=float(np.sum((xv-xv.mean())**2))
 if den<=1e-28:return None
 beta=float(np.sum((xv-xv.mean())*(yv-yv.mean()))/den);alpha=float(yv.mean()-beta*xv.mean())
 return alpha,beta

def quote_panels(quote):
 q=quote.copy();q.trade_date=pd.to_datetime(q.trade_date)
 return {key:q.pivot(index='trade_date',columns='ts_code',values=col).sort_index() for key,col in [('cash','cash_per_old_share'),('split','split_ratio'),('close','raw_close')]}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in SOURCE_CODES and role in REQUIRED[kind],'unregistered role')
 if role=='matched' and kind in ('gold_unconditional_overlay','sector_diagonal_shrinkage'):
  return OLD.generate(base,returns,observed,'gold_core_overlay' if kind=='gold_unconditional_overlay' else 'sector_minvariance','information')
 panels=panels or {};out=base*0.;rows=[];columns=list(base.columns);idx={c:columns.index(c) for c in SOURCE_CODES[kind]}
 for date in base.index:
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=columns)
  needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);seen=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
  extra={}
  if kind in ('metals_relative_pricing','style_estimated_continuation','style_fixed_reference'):
   history=returns.loc[:date,list(SOURCE_CODES[kind])].tail(83)
   ready=ready and len(history)==83 and np.isfinite(history.to_numpy()).all() and observed.reindex(index=history.index,columns=list(SOURCE_CODES[kind])).fillna(False).all().all()
   if ready:
    train,signal=history.iloc[:63],history.iloc[63:]
    fits={PROD:ols(train,FUT,PROD)} if kind=='metals_relative_pricing' else {c:ols(train,CN,c) for c in (MID,RED)}
    ready=all(x is not None for x in fits.values())
  if kind=='realized_distribution_risk':
   cash=panels['cash'].loc[:date,[RED,CN]].tail(252);splits=panels['split'].loc[:date,[RED,CN]].tail(252)
   ready=ready and len(cash)==252 and np.isfinite(cash.to_numpy()).all() and np.isfinite(splits.to_numpy()).all() and (splits.to_numpy()==1.).all() and observed.reindex(index=cash.index,columns=[RED,CN]).fillna(False).all().all()
  row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'base_gross':float(b.sum()),'kind':kind,'role':role}
  if not ready:out.loc[date]=b;rows.append(row);continue
  raw=b.copy();gross=float(b.sum())
  if kind=='gold_unconditional_overlay':
   core=float(b[idx[TEN]]);sleeve=max(0.,gross-core)
   for i,c in enumerate(columns):
    if c!=TEN:raw[i]*=.7
   raw[idx[GOLD]]+=.3*sleeve
   row.update(bond_core=core,risk_sleeve=sleeve,gold_overlay=.3*sleeve,selected='unconditional_overlay')
  elif kind=='sector_diagonal_shrinkage':
   cov=risk[list(SECTORS)].cov().to_numpy(float);shrunk=.5*cov+.5*np.diag(np.diag(cov));weights=_sector_minvar(shrunk);core=float(b[idx[TEN]]);sleeve=max(0.,gross-core);raw[:]=0.;raw[idx[TEN]]=core
   for c,w in zip(SECTORS,weights):raw[idx[c]]=sleeve*float(w)
   row.update(sector_weights=str({c:float(w) for c,w in zip(SECTORS,weights)}),sector_gross=sleeve,shrinkage=.5,selected='diagonal_shrinkage')
  elif kind=='metals_relative_pricing':
   alpha,beta=fits[PROD];error=float((signal[PROD]-alpha-beta*signal[FUT]).sum());fut20=float(np.prod(1.+signal[FUT])-1.)
   share=(.7 if error<0. and fut20>0. else .3) if role=='information' else .5
   raw[:]=0.;raw[idx[PROD]]=gross*share;raw[idx[FUT]]=gross*(1.-share)
   row.update(alpha=alpha,beta=beta,sample_out_error20=error,futures20=fut20,producer_share=share,selected='producer' if share>.5 else 'futures' if share<.5 else 'fixed')
  elif kind=='realized_distribution_risk':
   close=panels['close'].loc[date,[RED,CN]];y=cash.sum()/close;down=np.sqrt(risk[[RED,CN]].clip(upper=0).pow(2).mean())
   score={c:0. if y[c]==0. else float(y[c]/down[c]) if down[c]>0. else float('inf') for c in (RED,CN)}
   same=score[RED]==score[CN] or (np.isfinite(score[RED]) and np.isfinite(score[CN]) and abs(score[RED]-score[CN])<=1e-12)
   share=(.5 if same else .7 if score[RED]>score[CN] else .3) if role=='information' else .5
   raw[:]=0.;raw[idx[RED]]=gross*share;raw[idx[CN]]=gross*(1.-share)
   row.update(red_cash_yield=float(y[RED]),cn_cash_yield=float(y[CN]),red_downside=float(down[RED]),cn_downside=float(down[CN]),red_score=score[RED],cn_score=score[CN],red_share=share,selected='red' if share>.5 else 'cn' if share<.5 else 'fixed')
  else:
   errors={};r20={}
   for c in (MID,RED):
    alpha,beta=fits[c];errors[c]=float((signal[c]-alpha-beta*signal[CN]).sum());r20[c]=float(np.prod(1.+signal[c])-1.);row.update({c+'_alpha':alpha,c+'_beta':beta,c+'_error20':errors[c],c+'_raw20':r20[c]})
   values=errors if role=='information' else r20;diff=values[MID]-values[RED]
   share=.5 if abs(diff)<=1e-12 else .7 if diff>0 else .3
   if kind=='style_fixed_reference' and role=='matched':share=.5
   raw[:]=0.;raw[idx[MID]]=gross*share;raw[idx[RED]]=gross*(1.-share)
   row.update(mid_share=share,selected='mid' if share>.5 else 'red' if share<.5 else 'fixed')
  target,factor,ceiling=_risk_cap(b,raw,risk.cov().to_numpy(float));out.loc[date]=target;row.update(risk_scale=factor,base_variance=ceiling,target_gross=float(target.sum()),raw_gross=float(raw.sum()));rows.append(row)
 return out,pd.DataFrame(rows)

def prepare(request):
 prepared=aer_actual.prepare(request);config=request['config']
 def panel(key):
  frame=pd.read_parquet(verify_ref(config[key],request['workspace']))
  if 'trade_date' in frame.columns:frame.trade_date=pd.to_datetime(frame.trade_date);frame=frame.set_index('trade_date')
  frame.index=pd.to_datetime(frame.index);return frame
 quote=pd.read_parquet(verify_ref(config['quote_ref'],request['workspace']))
 target,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'],config['role'],quote_panels(quote))
 receipt['information_clock']='Retained T-close prefix; first-vintage/opening depth uncertified'
 first=receipt.loc[receipt.risk_ready,'formation_date'];require(len(first)>0,'no source-ready formation')
 participation=REQUIRED[config['kind']][config['role']]
 prepared.update(targets=target,details={'decisions':prepared['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':pd.Timestamp(first.iloc[0]).date().isoformat(),'required_instruments':list(participation),'participation':participation}})
 return prepared