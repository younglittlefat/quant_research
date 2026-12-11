"""AER248 v3: only sector residual/volume budget repaired to 90TEN/10sectors before their trial/accounts."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual
CN,TEN,GOLD='159919.SZ','511260.SH','518880.SH'
SECTORS=('512480.SH','512880.SH','512800.SH','512660.SH','159928.SZ','512170.SH')
KINDS=('crossasset_erc','sector_residual_momentum','sector_volume_direction','equity_variance_management','virtual_cushion_budget')
SOURCE_CODES={KINDS[0]:(CN,TEN,GOLD),KINDS[1]:(CN,TEN,*SECTORS),KINDS[2]:(TEN,*SECTORS),KINDS[3]:(CN,TEN),KINDS[4]:(CN,TEN)}
ROLES={KINDS[0]:('information','matched','fixed','ten','gold'),KINDS[1]:('information','matched','fixed','ten'),KINDS[2]:('information','matched','fixed','ten'),KINDS[3]:('information','matched','ten','equity'),KINDS[4]:('information','matched','ten','equity')}
REQUIRED={}
for kind in KINDS:
 REQUIRED[kind]={'ten':{TEN:'holding'}}
 if kind==KINDS[0]:
  REQUIRED[kind].update(information={c:'new_trade' for c in (CN,TEN,GOLD)},matched={c:'new_trade' for c in (CN,TEN,GOLD)},fixed={c:'holding' for c in (CN,TEN,GOLD)},gold={GOLD:'holding'})
 elif kind in KINDS[1:3]:
  REQUIRED[kind].update(information={TEN:'holding'},matched={TEN:'holding'},fixed={TEN:'holding',**{c:'holding' for c in SECTORS}})
 else:
  REQUIRED[kind].update(information={CN:'new_trade',TEN:'new_trade'},matched={CN:'holding',TEN:'holding'},equity={CN:'holding'})
TINY=1e-28
STD_MIN=1e-14
ZERO=1e-12

def risk_cap(base,raw,cov):
 ceiling=max(0.,float(base@cov@base));variance=max(0.,float(raw@cov@raw))
 factor=min(1.,np.sqrt(ceiling/variance)) if variance>TINY else 0.
 target=raw*factor
 require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1.+1e-10 and float(target@cov@target)<=ceiling+ZERO,'full44 Base risk/maxgross cap broken')
 return target,float(factor),ceiling

def erc_weights(cov):
 cov=np.asarray(cov,float);n=len(cov);require(np.isfinite(cov).all() and (np.diag(cov)>TINY).all(),'invalid ERC covariance')
 x=1./np.sqrt(np.diag(cov));budget=1./n
 for iteration in range(10000):
  previous=x.copy()
  for j in range(n):
   off=float(cov[j]@x-cov[j,j]*x[j]);x[j]=(-off+np.sqrt(off*off+4*cov[j,j]*budget))/(2*cov[j,j])
  if np.max(np.abs(x-previous)/(1+np.abs(previous)))<1e-12:break
 residual=float(np.max(np.abs(x*(cov@x)-budget)));require(residual<=1e-8,'ERC solver failed')
 w=x/x.sum();relative=w*(cov@w)/float(w@cov@w)
 return w,{'iterations':iteration+1,'solver_residual':residual,'relative_rc_residual':float(np.max(np.abs(relative-budget)))}

def residual_scores(values,market):
 values=np.asarray(values,float);market=np.asarray(market,float)
 mv=float(np.var(market,ddof=1));require(mv>TINY,'zero market variance')
 beta=np.sum((market-market.mean())[:,None]*(values-values.mean(axis=0)),axis=0)/(len(market)-1)/mv
 alpha=values.mean(axis=0)-beta*market.mean();residual=values-alpha-market[:,None]*beta
 sigma=residual.std(axis=0,ddof=1);require(np.isfinite(sigma).all() and (sigma>STD_MIN).all(),'invalid residual std')
 return residual[-20:].sum(axis=0)/sigma,alpha,beta,residual

def volume_scores(values,amount):
 values=np.asarray(values,float);amount=np.asarray(amount,float)
 require(np.isfinite(amount).all() and (amount>=0).all() and (amount.sum(axis=0)>0).all(),'invalid turnover amount')
 return np.sum(np.sign(values)*amount,axis=0)/amount.sum(axis=0)

def equity_budget(v20,v43):
 require(np.isfinite([v20,v43]).all() and min(v20,v43)>TINY,'invalid variance segments')
 return .3*min(1.,v43/v20)

def cushion_step(wealth,peak,previous_share,returns):
 returns=np.asarray(returns,float);require(np.isfinite(returns).all() and (returns>-1).all(),'cushion missing/invalid required daily return')
 wealth=float(wealth*(1.+previous_share*returns[0]+(1.-previous_share)*returns[1]));require(np.isfinite(wealth) and wealth>0,'cushion nonpositive wealth')
 peak=max(peak,wealth);share=float(np.clip(3.*(wealth-.9*peak)/wealth,0.,.3))
 return wealth,peak,share

def quote_panels(quote):
 q=quote.copy();q.trade_date=pd.to_datetime(q.trade_date)
 return {name:q.pivot(index='trade_date',columns='ts_code',values=column).sort_index() for name,column in [('eligible','eligible'),('open','raw_open'),('close','raw_close'),('amount','raw_amount')]}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');panels=panels or {};out=base*0.;columns=list(base.columns);idx={c:columns.index(c) for c in SOURCE_CODES[kind]};origin=None;pending=False;weights=None;selection=();wealth=peak=1.;share=.3;rows=[]
 for position,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=columns);needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);mask=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).astype(bool)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and mask.all().all();eligible=panels['eligible'].reindex(index=[date],columns=list(SOURCE_CODES[kind])).fillna(False).astype(bool);ready=bool(ready and eligible.iloc[0].all());reason='risk_observation_or_formation_eligibility';reset=origin is not None and (position-origin)%20==0
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':False,'base_fallback':True,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin}
  if kind==KINDS[4] and origin is not None:
   pair=returns.reindex(index=[date],columns=[CN,TEN]).iloc[0].to_numpy(float);seen=observed.reindex(index=[date],columns=[CN,TEN]).fillna(False).iloc[0].all();require(bool(seen),'cushion unobserved required daily return');wealth,peak,share=cushion_step(wealth,peak,share,pair);row['state_action']='raw_proxy_update'
  score_i=score_m=None;alpha=beta=None;solver={}
  if ready and kind==KINDS[0]:
   sub=risk[[CN,TEN,GOLD]].cov().to_numpy(float);ready=bool(np.isfinite(sub).all() and (np.diag(sub)>TINY).all());reason='invalid_erc_diagonal_variance'
  if ready and kind==KINDS[1]:
   values=risk[list(SECTORS)].to_numpy(float);market=risk[CN].to_numpy(float);std=values.std(axis=0,ddof=1);mv=float(np.var(market,ddof=1));ready=bool(np.isfinite(std).all() and (std>STD_MIN).all() and mv>TINY);reason='invalid_sector_std_or_market_variance'
   if ready:
    beta=np.sum((market-market.mean())[:,None]*(values-values.mean(axis=0)),axis=0)/(len(market)-1)/mv;alpha=values.mean(axis=0)-beta*market.mean();residual=values-alpha-market[:,None]*beta;rs=residual.std(axis=0,ddof=1);ready=bool(np.isfinite(rs).all() and (rs>STD_MIN).all());reason='invalid_sector_residual_std'
    if ready:score_i=residual[-20:].sum(axis=0)/rs;score_m=values[-20:].sum(axis=0)/std
  if ready and kind==KINDS[2]:
   values=risk[list(SECTORS)].to_numpy(float);amount=panels['amount'].reindex(index=risk.index,columns=list(SECTORS)).to_numpy(float);ready=bool(np.isfinite(amount).all() and (amount>=0).all() and (amount.sum(axis=0)>0).all());reason='invalid_sector_amount'
   if ready:score_i=volume_scores(values,amount);score_m=np.mean(np.sign(values),axis=0)
  if ready and kind==KINDS[3]:
   cn=risk[CN].to_numpy(float);v20=float(np.var(cn[-20:],ddof=1));v43=float(np.var(cn[:-20],ddof=1));ready=bool(np.isfinite([v20,v43]).all() and min(v20,v43)>TINY);reason='invalid_nonoverlap_variance';row.update(variance20=v20,variance43=v43)
  if not ready:
   if kind in KINDS[:3] and reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=reason,pending_selection=pending,preserved_selection='|'.join(selection),virtual_wealth=wealth,virtual_peak=peak,virtual_share=share);rows.append(row);continue
  if origin is None:
   origin=position;row['origin_position']=origin
   if kind==KINDS[4]:wealth=peak=1.;share=.3;row['state_action']='initial_without_today_return'
  cov=risk.cov().to_numpy(float);raw=b*0.;row.update(risk_ready=True,base_fallback=False)
  if role=='ten':raw[idx[TEN]]=1.;row['selected']='ten'
  elif role=='gold':raw[idx[GOLD]]=1.;row['selected']='gold'
  elif role=='equity':raw[idx[CN]]=1.;row['selected']='equity'
  elif kind==KINDS[0]:
   refresh=weights is None or reset or pending
   if role=='fixed':weights=np.array([.2,.6,.2]);refresh=False
   elif refresh:
    if role=='information':weights,solver=erc_weights(sub)
    else:weights=1./np.sqrt(np.diag(sub));weights/=weights.sum()
   for c,w in zip((CN,TEN,GOLD),weights):raw[idx[c]]=w
   rc=weights*(sub@weights)/float(weights@sub@weights);row.update(selected=role,selection_updated=refresh,erc_same_date_relative_residual=float(np.max(np.abs(rc-1./3.))),raw_weights=str(dict(zip((CN,TEN,GOLD),map(float,weights)))),**solver)
  elif kind in KINDS[1:3]:
   refresh=not selection or reset or pending
   if role=='fixed':selection=tuple(SECTORS);refresh=False
   elif refresh:
    score=score_i if role=='information' else score_m;selection=tuple(sorted(SECTORS,key=lambda c:(-float(score[SECTORS.index(c)]),c))[:2]);row['scores']=str(dict(zip(SECTORS,map(float,score))))
    if alpha is not None:row.update(alpha=str(dict(zip(SECTORS,map(float,alpha)))),beta=str(dict(zip(SECTORS,map(float,beta)))))
   raw[idx[TEN]]=.9
   for c in selection:raw[idx[c]]=.1/len(selection)
   row.update(selected='|'.join(selection),selection_updated=refresh)
  else:
   cn_share=.3 if role=='matched' else equity_budget(v20,v43) if kind==KINDS[3] else share;raw[idx[CN]]=cn_share;raw[idx[TEN]]=1.-cn_share;row.update(selected=role,internal_cn_weight=cn_share,virtual_wealth=wealth,virtual_peak=peak,virtual_share=share)
  pending=False;target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;row.update(risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),pending_selection=pending);rows.append(row)
 return out,pd.DataFrame(rows)

def prepare(request):
 prepared=aer_actual.prepare(request);config=request['config']
 def panel(key):
  value=pd.read_parquet(verify_ref(config[key],request['workspace']))
  if 'trade_date' in value:value.trade_date=pd.to_datetime(value.trade_date);value=value.set_index('trade_date')
  value.index=pd.to_datetime(value.index);return value
 quote=pd.read_parquet(verify_ref(config['quote_ref'],request['workspace']));targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'],config['role'],quote_panels(quote));ready=receipt.loc[receipt.risk_ready,'formation_date'];require(len(ready)>0,'no common source-ready signal');participation=REQUIRED[config['kind']][config['role']]
 prepared.update(targets=targets,details={'decisions':prepared['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':pd.Timestamp(ready.iloc[0]).date().isoformat(),'required_instruments':list(participation),'participation':participation}})
 return prepared