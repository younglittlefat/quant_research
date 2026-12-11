"""AER249 frozen causal mechanisms; original risk and native execution unchanged."""
import json
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
CN,TEN,GOLD,MID,OTHER,HK='159919.SZ','511260.SH','518880.SH','159922.SZ','510300.SH','159920.SZ'
KINDS=('structural_erc_hold','within_index_valuation','paired_nav_basis','real_rate_gold','currency_adjusted_hk')
SOURCE_CODES={KINDS[0]:(CN,TEN,GOLD),KINDS[1]:(CN,MID,TEN),KINDS[2]:(CN,OTHER,TEN),KINDS[3]:(GOLD,TEN),KINDS[4]:(CN,HK,TEN)}
ROLES={KINDS[0]:('information','matched','fixed','ten','gold'),KINDS[1]:('information','matched','fixed','mid','ten'),KINDS[2]:('information','matched','other','fixed','ten'),KINDS[3]:('information','matched','gold','ten'),KINDS[4]:('information','matched','fixed','cn','hk','ten')}
FOCUS={KINDS[1]:(CN,MID),KINDS[2]:(CN,OTHER),KINDS[3]:(GOLD,),KINDS[4]:(CN,HK)}
REQUIRED={k:{r:{TEN:'holding'} for r in ROLES[k]} for k in KINDS}
REQUIRED[KINDS[0]].update(information={c:'holding' for c in SOURCE_CODES[KINDS[0]]},matched={c:'new_trade' for c in SOURCE_CODES[KINDS[0]]},fixed={c:'holding' for c in SOURCE_CODES[KINDS[0]]},gold={GOLD:'holding'})
REQUIRED[KINDS[1]].update(matched={CN:'holding',TEN:'holding'},fixed={CN:'holding',MID:'holding',TEN:'holding'},mid={MID:'holding',TEN:'holding'})
REQUIRED[KINDS[2]].update(matched={CN:'holding',TEN:'holding'},other={OTHER:'holding',TEN:'holding'},fixed={CN:'holding',OTHER:'holding',TEN:'holding'})
REQUIRED[KINDS[3]].update(information={GOLD:'new_trade',TEN:'holding'},matched={GOLD:'holding',TEN:'holding'},gold={GOLD:'holding'})
REQUIRED[KINDS[4]].update(fixed={CN:'holding',HK:'holding',TEN:'holding'},cn={CN:'holding',TEN:'holding'},hk={HK:'holding',TEN:'holding'})
TINY=1e-28;ZERO=1e-12;CLOCK=DecisionClock()

def risk_cap(base,raw,cov):
 ceiling=max(0.,float(base@cov@base));variance=max(0.,float(raw@cov@raw));factor=min(1.,np.sqrt(ceiling/variance)) if variance>TINY else 0.;target=raw*factor
 require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1.+1e-10 and float(target@cov@target)<=ceiling+ZERO,'full44 Base risk/maxgross cap broken')
 return target,float(factor),ceiling

def erc_weights(cov):
 cov=np.asarray(cov,float);n=len(cov);require(np.isfinite(cov).all() and (np.diag(cov)>TINY).all(),'invalid ERC covariance');x=1./np.sqrt(np.diag(cov));budget=1./n
 for iteration in range(10000):
  previous=x.copy()
  for j in range(n):
   off=float(cov[j]@x-cov[j,j]*x[j]);x[j]=(-off+np.sqrt(off*off+4*cov[j,j]*budget))/(2*cov[j,j])
  if np.max(np.abs(x-previous)/(1+np.abs(previous)))<1e-12:break
 residual=float(np.max(np.abs(x*(cov@x)-budget)));require(residual<=1e-8,'ERC solver failed');w=x/x.sum();relative=w*(cov@w)/float(w@cov@w)
 return w,{'iterations':iteration+1,'solver_residual':residual,'relative_rc_residual':float(np.max(np.abs(relative-budget)))}

def quote_panels(quote):
 q=quote.copy();q.trade_date=pd.to_datetime(q.trade_date)
 return {name:q.pivot(index='trade_date',columns='ts_code',values=column).sort_index() for name,column in [('eligible','eligible'),('open','raw_open'),('close','raw_close'),('amount','raw_amount')]}

def source_frame(x):
 x=x.copy();x.trade_date=pd.to_datetime(x.trade_date).dt.normalize();x.available_at=CLOCK.publications(x.available_at);return x.sort_values(['trade_date','available_at'])

def known(x,date,code=None):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];z=x.loc[x.available_at.le(cutoff)&x.trade_date.le(pd.Timestamp(date))]
 if code is not None:z=z.loc[z.ts_code.eq(code)]
 return z.sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last')

def fresh(row,date,days):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];d=pd.Timestamp(date).normalize();pub=pd.Timestamp(row.available_at)
 return bool(pub<=cutoff and 0<= (d-pd.Timestamp(row.trade_date).normalize()).days<=days and 0<= (cutoff-pub).total_seconds()<=days*86400)

def fx_endpoint(x,date):
 z=known(x,date,'USDCNH.FXCM');z=z.loc[np.isfinite(z.mid_close)&z.mid_close.gt(0)]
 if z.empty or not fresh(z.iloc[-1],date,7):return None
 return z.iloc[-1]

def source_signal(kind,date,risk,returns,panels):
 meta={};scores=None
 if kind==KINDS[0]:return True,None,meta
 if kind==KINDS[1]:
  scores={};meta['source_family']='valuation';meta['source_underlying_dates']={};meta['source_available_at']={};meta['source_valid_count']={}
  for c,index in ((CN,'000300.SH'),(MID,'000905.SH')):
   z=known(panels['valuation'],date,index);z=z.loc[np.isfinite(z.pe_ttm)&z.pe_ttm.gt(0)].tail(252)
   if len(z)!=252 or not fresh(z.iloc[-1],date,10):return False,None,{'source_reason':'valuation252_or_age'}
   scores[c]=-float(np.log(z.pe_ttm.iloc[-1]/z.pe_ttm.median()));meta['source_underlying_dates'][c]=str(z.trade_date.iloc[-1].date());meta['source_available_at'][c]=str(z.available_at.iloc[-1]);meta['source_valid_count'][c]=len(z)
 elif kind==KINDS[2]:
  pairs=[]
  for c in (CN,OTHER):
   z=known(panels['shares'],date,c);price=panels['close'][c].reindex(pd.DatetimeIndex(z.trade_date)).to_numpy(float);z=z.copy();z['paired_close']=price;z=z.loc[np.isfinite(z.nav)&z.nav.gt(0)&np.isfinite(z.paired_close)&z.paired_close.gt(0)].set_index('trade_date');pairs.append(z)
  common=pairs[0].index.intersection(pairs[1].index).sort_values()
  if len(common)<20:return False,None,{'source_reason':'shares20_valid_pairs'}
  latest=common[-1];scores={};meta={'source_family':'shares','source_underlying_dates':{CN:str(latest.date()),OTHER:str(latest.date())},'source_available_at':{},'source_valid_count':len(common),'paired_premiums':{}}
  for c,z in zip((CN,OTHER),pairs):
   row=z.loc[latest].copy();row['trade_date']=latest
   if not fresh(row,date,10):return False,None,{'source_reason':'shares10day_age'}
   premium=float(row.paired_close/row.nav-1.);scores[c]=-premium;meta['paired_premiums'][c]=premium;meta['source_available_at'][c]=str(row.available_at)
 elif kind==KINDS[3]:
  z=known(panels['treasury'],date);z=z.loc[np.isfinite(z.y10_real)].tail(21)
  if len(z)!=21 or not fresh(z.iloc[-1],date,10):return False,None,{'source_reason':'treasury21_or_age'}
  delta=float(z.y10_real.iloc[-1]-z.y10_real.iloc[0]);scores={GOLD:float(delta<0)};meta={'source_family':'treasury','source_underlying_dates':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1]),'source_valid_count':len(z),'real_rate_delta_pp':delta}
 else:
  pair=returns.loc[:date,[CN,HK]].tail(21)
  if len(pair)!=21 or not np.isfinite(pair.to_numpy()).all() or (pair.to_numpy()<=-1).any():return False,None,{'source_reason':'economic_return_interval'}
  start,end=pair.index[0],pair.index[-1];left=fx_endpoint(panels['fx'],start);right=fx_endpoint(panels['fx'],end)
  if left is None or right is None:return False,None,{'source_reason':'fx_endpoint7day_age'}
  raw=np.log1p(pair.iloc[1:]).sum();fx=float(np.log(right.mid_close/left.mid_close));scores={CN:float(raw[CN]),HK:float(raw[HK]-fx)};meta={'source_family':'fx','source_underlying_dates':{'start':str(left.trade_date.date()),'end':str(right.trade_date.date())},'source_available_at':{'start':str(left.available_at),'end':str(right.available_at)},'source_valid_count':2,'return_start':str(start.date()),'return_end':str(end.date()),'return_sessions':20,'raw_scores':raw.to_dict(),'fx_log_change':fx}
 return True,scores,meta

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');panels=panels or {};out=base*0.;columns=list(base.columns);idx={c:columns.index(c) for c in SOURCE_CODES[kind]};origin=None;pending=False;weights=None;selection=();selection_initialized=False;rows=[]
 for position,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=columns);needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);mask=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).astype(bool)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and mask.all().all();eligible=panels['eligible'].reindex(index=[date],columns=list(SOURCE_CODES[kind])).fillna(False).astype(bool);ready=bool(ready and eligible.iloc[0].all());reason='risk_observation_or_formation_eligibility';reset=origin is not None and (position-origin)%20==0
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':False,'base_fallback':True,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin};scores=None;meta={};solver={}
  if ready and kind==KINDS[0]:
   sub=risk[[CN,TEN,GOLD]].cov().to_numpy(float);ready=bool(np.isfinite(sub).all() and (np.diag(sub)>TINY).all());reason='invalid_erc_diagonal_variance'
  if ready and kind!=KINDS[0]:
   ready,scores,meta=source_signal(kind,date,risk,returns,panels);reason=meta.get('source_reason','source_age_or_missing');row.update(meta)
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=reason,pending_selection=pending,preserved_selection='|'.join(selection));rows.append(row);continue
  if origin is None:origin=position;row['origin_position']=origin
  cov=risk.cov().to_numpy(float);raw=b*0.;row.update(risk_ready=True,base_fallback=False)
  if kind==KINDS[0]:
   refresh=weights is None or (role=='matched' and (reset or pending))
   if role=='ten':raw[idx[TEN]]=1.;refresh=False
   elif role=='gold':raw[idx[GOLD]]=1.;refresh=False
   else:
    if role=='fixed':weights=np.array([.2,.6,.2]);refresh=False
    elif refresh:weights,solver=erc_weights(sub)
    for c,w in zip((CN,TEN,GOLD),weights):raw[idx[c]]=w
    rc=weights*(sub@weights)/float(weights@sub@weights);row.update(raw_weights=str(dict(zip((CN,TEN,GOLD),map(float,weights)))),erc_same_date_relative_residual=float(np.max(np.abs(rc-1./3.))),**solver)
   row.update(selected=role,selection_updated=refresh)
  else:
   refresh=not selection_initialized or reset or pending
   if role in ('ten','gold'):
    c=TEN if role=='ten' else GOLD;raw[idx[c]]=1.;selection=(c,);refresh=False
   else:
    fixed={KINDS[1]:{'matched':(CN,),'fixed':(CN,MID),'mid':(MID,)},KINDS[2]:{'matched':(CN,),'other':(OTHER,),'fixed':(CN,OTHER)},KINDS[3]:{'matched':(GOLD,)},KINDS[4]:{'fixed':(CN,HK),'cn':(CN,),'hk':(HK,)}}[kind]
    if role in fixed:selection=fixed[role];refresh=False
    elif refresh:
     score=meta['raw_scores'] if kind==KINDS[4] and role=='matched' else scores
     selection=(GOLD,) if kind==KINDS[3] and score[GOLD]>0 else () if kind==KINDS[3] else (sorted(score,key=lambda c:(-float(score[c]),c))[0],)
    raw[idx[TEN]]=.9 if selection else 1.
    for c in selection:raw[idx[c]]=.1/len(selection)
   selection_initialized=True;row.update(selected='|'.join(sorted(selection)),selection_updated=refresh,scores=str(scores))
  pending=False;target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;row.update(risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),pending_selection=pending);rows.append(row)
 receipt=pd.DataFrame(rows)
 for c in receipt:
  receipt[c]=receipt[c].map(lambda z:json.dumps(z,sort_keys=True,ensure_ascii=False) if isinstance(z,dict) else z)
 return out,receipt

def prepare(request):
 prepared=aer_actual.prepare(request);config=request['config']
 def panel(key):
  value=pd.read_parquet(verify_ref(config[key],request['workspace']))
  if 'trade_date' in value:value.trade_date=pd.to_datetime(value.trade_date);value=value.set_index('trade_date')
  value.index=pd.to_datetime(value.index);return value
 quote=pd.read_parquet(verify_ref(config['quote_ref'],request['workspace']));panels=quote_panels(quote)
 for name,r in config.get('nonprice_refs',{}).items():panels[name]=source_frame(pd.read_parquet(verify_ref(r,request['workspace'])))
 targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'],config['role'],panels);ready=receipt.loc[receipt.risk_ready,'formation_date'];require(len(ready)>0,'no common source-ready signal');participation=REQUIRED[config['kind']][config['role']]
 prepared.update(targets=targets,details={'decisions':prepared['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':pd.Timestamp(ready.iloc[0]).date().isoformat(),'required_instruments':list(participation),'participation':participation}})
 return prepared
