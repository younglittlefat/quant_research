"""AER254 prespecified economic rules; native full44 cap and execution."""
import json
from decimal import Decimal
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
CN,HK,TEN,GOLD,BANK,SEC='159919.SZ','159920.SZ','511260.SH','518880.SH','512800.SH','512880.SH'
COMMODITIES=('159980.SZ','159981.SZ','159985.SZ')
KINDS=('bond_conditional_quadratic','commodity_common_residual_reversal','us_nominal_curve_shape','cross_venue_lagged_response','financing_recycling_intensity')
SOURCE_CODES={KINDS[0]:(TEN,GOLD),KINDS[1]:(*COMMODITIES,TEN),KINDS[2]:(TEN,GOLD),KINDS[3]:(CN,HK,TEN),KINDS[4]:(BANK,SEC,TEN)}
FOCUS={KINDS[0]:(GOLD,),KINDS[1]:COMMODITIES,KINDS[2]:(GOLD,),KINDS[3]:(CN,HK),KINDS[4]:(BANK,SEC)}
ROLES={KINDS[0]:('information','matched','parent','fixed','gold','ten'),KINDS[1]:('information','matched','momentum','fixed','ten'),KINDS[2]:('information','matched','fixed','gold','ten'),KINDS[3]:('information','matched','price','fixed','cn','hk','ten'),KINDS[4]:('information','matched','fixed','bank','sec','ten')}
DYNAMIC={k:tuple(r for r in ROLES[k] if r in ('information','matched','parent','momentum','price')) for k in KINDS}
STATIC={k:tuple(r for r in ROLES[k] if r not in DYNAMIC[k]) for k in KINDS}
REQUIRED={k:{} for k in KINDS}
for k in KINDS:
 for role in ROLES[k]:
  if role=='ten':a={TEN:'holding'}
  elif role=='gold':a={GOLD:'holding'}
  elif role in DYNAMIC[k]:a={TEN:'holding',**({GOLD:'new_trade'} if k in (KINDS[0],KINDS[2]) else {})}
  elif role=='fixed':a={c:'holding' for c in SOURCE_CODES[k]}
  else:a={TEN:'holding',{'cn':CN,'hk':HK,'bank':BANK,'sec':SEC}[role]:'holding'}
  REQUIRED[k][role]=a
CLOCK=DecisionClock();TINY=1e-28;ZERO=1e-12

def risk_cap(base,raw,cov):
 ceiling=max(0.,float(base@cov@base));v=max(0.,float(raw@cov@raw));f=min(1.,np.sqrt(ceiling/v)) if v>TINY else 0.;target=raw*f
 require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1+1e-10 and float(target@cov@target)<=ceiling+ZERO,'full44 Base cap broken')
 return target,float(f),ceiling

def quote_panels(q):
 q=q.copy();q.trade_date=pd.to_datetime(q.trade_date)
 return {n:q.pivot(index='trade_date',columns='ts_code',values=c).sort_index() for n,c in [('eligible','eligible'),('open','raw_open'),('close','raw_close'),('volume','raw_volume')]}

def source_frame(x):
 x=x.copy();x.trade_date=pd.to_datetime(x.trade_date).dt.normalize();x.available_at=CLOCK.publications(x.available_at)
 return x.sort_values(['trade_date','available_at'])

def known(x,date):
 cut=CLOCK.at(pd.DatetimeIndex([date]))[0];z=x.loc[x.available_at.le(cut)&x.trade_date.le(date)]
 return z.sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last')

def fresh(row,date,days):
 cut=CLOCK.at(pd.DatetimeIndex([date]))[0]
 return 0<=(date-row.trade_date).days<=days and 0<=(cut-row.available_at).total_seconds()<=days*86400

def quadratic_weight(t,g):
 x=np.asarray(g)-np.asarray(t);den=float(np.mean(x*x))
 return float(np.clip(-np.mean(np.asarray(t)*x)/den,0,.1)) if den>TINY else 0.

def nominal_deltas(z):
 d={c:[Decimal(str(x)) for x in z[c]] for c in ('y5_nominal','y10_nominal')}
 require(all(x.is_finite() for a in d.values() for x in a),'nonfinite nominal Decimal')
 first=d['y10_nominal'][0]-d['y5_nominal'][0];last=d['y10_nominal'][-1]-d['y5_nominal'][-1]
 return last-first,d['y10_nominal'][-1]-d['y10_nominal'][0],first,last

def ols(x,y,rank):
 if np.linalg.matrix_rank(x,tol=1e-12)!=rank:return None
 return np.linalg.lstsq(x,y,rcond=None)[0]

def source_signal(kind,date,panels,risk,history):
 if kind==KINDS[0]:
  bad=risk[TEN].lt(0);good=~bad
  if int(bad.sum())<8 or int(good.sum())<8:return False,{}, {'source_reason':'TEN_bad_good_each_min8_in63'}
  hb=quadratic_weight(risk.loc[bad,TEN],risk.loc[bad,GOLD]);hu=quadratic_weight(risk[TEN],risk[GOLD]);c=float(risk.loc[bad,GOLD].mean());u=float(risk[GOLD].mean());hp=.1*float(c-u>0)
  return True,{'information':hb,'matched':hu,'parent':hp},{'TEN_negative_days':int(bad.sum()),'TEN_nonnegative_days':int(good.sum()),'conditional_quadratic_weight':hb,'unconditional_quadratic_weight':hu,'GOLD_conditional_mean':c,'GOLD_unconditional_mean':u,'parent_conditional_mean_increment':c-u,'objective':'uncentered squared return both positive and negative deviations'}
 if kind==KINDS[1]:
  w=np.log1p(history.loc[:,COMMODITIES].tail(83));train=w.iloc[:63];test=w.iloc[63:];x=train.mean(axis=1).to_numpy();xt=test.mean(axis=1).to_numpy();X=np.column_stack((np.ones(63),x))
  if float(np.var(x,ddof=1))<=TINY or np.linalg.matrix_rank(X,tol=1e-12)!=2:return False,{}, {'source_reason':'common_commodity_train63_rank_variance'}
  errors={};betas={};raw=test.sum()
  for c in COMMODITIES:
   a,b=np.linalg.lstsq(X,train[c].to_numpy(),rcond=None)[0];errors[c]=float(np.mean(test[c].to_numpy()-a-b*xt));betas[c]={'alpha':float(a),'beta':float(b)}
  picks={'information':sorted(COMMODITIES,key=lambda c:(errors[c],c))[0],'matched':sorted(COMMODITIES,key=lambda c:(float(raw[c]),c))[0],'momentum':sorted(COMMODITIES,key=lambda c:(-float(raw[c]),c))[0]}
  return True,picks,{'train_start':str(train.index[0].date()),'train_end':str(train.index[-1].date()),'test_start':str(test.index[0].date()),'test_end':str(test.index[-1].date()),'commodity_train_coefficients':json.dumps(betas,sort_keys=True),'commodity_test_residual_mean':json.dumps(errors,sort_keys=True),'commodity20_log_returns':json.dumps(raw.to_dict(),sort_keys=True)}
 if kind==KINDS[2]:
  z=known(panels['treasury'],date).tail(22)
  if len(z)!=22 or not fresh(z.iloc[-1],date,10) or not np.isfinite(z[['y5_nominal','y10_nominal']].to_numpy(float)).all():return False,{}, {'source_reason':'US_nominal22_finite_age10'}
  delta,level,first,last=nominal_deltas(z)
  return True,{'information':.1*float(delta<0),'matched':.1*float(level<0)},{'nominal_slope_first_pp':str(first),'nominal_slope_last_pp':str(last),'nominal_slope_change_pp':str(delta),'nominal10_level_change_pp':str(level),'source_first_underlying':str(z.trade_date.iloc[0].date()),'source_last_underlying':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1]),'numeric_sign_rule':'Decimal original quotes exact; zero TEN'}
 if kind==KINDS[3]:
  w=history.loc[:,(CN,HK)].tail(64);y=(w[HK]-w[CN]).to_numpy();X=np.column_stack((np.ones(63),w[CN].to_numpy()[:-1],w[HK].to_numpy()[:-1]));A=np.column_stack((np.ones(63),y[:-1]));b=ols(X,y[1:],3);a=ols(A,y[1:],2)
  if b is None or a is None:return False,{}, {'source_reason':'lagged_pairs63_common_rank'}
  q=float(np.array([1.,w[CN].iloc[-1],w[HK].iloc[-1]])@b);qa=float(np.array([1.,y[-1]])@a);p=float(np.log1p(w[HK].tail(20)).sum()-np.log1p(w[CN].tail(20)).sum())
  return True,{'information':HK if q>0 else CN,'matched':HK if qa>0 else CN,'price':HK if p>0 else CN},{'lagged_prediction_close_to_close_proxy':q,'own_relative_AR_prediction':qa,'relative_log20':p,'information_coefficients':json.dumps(b.tolist()),'AR_coefficients':json.dumps(a.tolist()),'source_first_underlying':str(w.index[0].date()),'source_last_underlying':str(w.index[-1].date()),'adoption_rule':'daily latest close; T1 open cannot receive elapsed overnight'}
 if kind==KINDS[4]:
  z=known(panels['margin'],date).tail(83)
  if len(z)!=83 or not fresh(z.iloc[-1],date,10) or not np.isfinite(z[['rzye','rzmre','rzche']].to_numpy(float)).all() or not z.rzye.gt(0).all() or not z[['rzmre','rzche']].ge(0).all().all():return False,{}, {'source_reason':'margin83_positive_balance_nonnegative_flows_age10'}
  v=2*np.minimum(z.rzmre.to_numpy(float),z.rzche.to_numpy(float))/z.rzye.to_numpy(float);recent=float(np.mean(v[-20:]));prior=float(np.mean(v[:63]));net=float((z.rzmre-z.rzche).tail(20).sum())
  return True,{'information':SEC if recent>prior else BANK,'matched':SEC if net>0 else BANK},{'recycling_recent20_mean':recent,'recycling_prior63_mean':prior,'recycling_increment':recent-prior,'net_financing20_source_unit':net,'source_first_underlying':str(z.trade_date.iloc[0].date()),'source_last_underlying':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1]),'unit':'same monetary unit cancels in v; net competition is not exact A19606 replication'}
 raise ValueError(kind)

def fixed_weights(kind):
 if kind in (KINDS[0],KINDS[2]):return {'fixed':{GOLD:.1,TEN:.9},'gold':{GOLD:1.},'ten':{TEN:1.}}
 if kind==KINDS[1]:return {'fixed':{TEN:.9,**{c:.1/3 for c in COMMODITIES}},'ten':{TEN:1.}}
 if kind==KINDS[3]:return {'fixed':{CN:.05,HK:.05,TEN:.9},'cn':{CN:.1,TEN:.9},'hk':{HK:.1,TEN:.9},'ten':{TEN:1.}}
 return {'fixed':{SEC:.05,BANK:.05,TEN:.9},'bank':{BANK:.1,TEN:.9},'sec':{SEC:.1,TEN:.9},'ten':{TEN:1.}}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);ix={c:i for i,c in enumerate(cols)};origin=None;pending=False;weights=None;adopted=None;metadata={};rows=[];panels=panels or {};source_n={KINDS[1]:83,KINDS[3]:64}.get(kind,63)
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);history=returns.loc[:date].tail(source_n).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>ZERO]);sc=list(SOURCE_CODES[kind])
  ready=len(risk)==63 and len(history)==source_n and np.isfinite(risk.to_numpy()).all() and np.isfinite(history[sc].to_numpy()).all() and history[sc].gt(-1).all().all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all() and observed.reindex(index=history.index,columns=sc).fillna(False).all().all()
  ready=bool(ready and panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False).iloc[0].all());sig={};meta={}
  if ready:ready,sig,meta=source_signal(kind,date,panels,risk,history)
  reset=origin is not None and (pos-origin)%20==0;daily=kind==KINDS[3] and role in DYNAMIC[kind]
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset and not daily),'origin_position':origin,**meta}
  if not ready:
   if reset and not daily:pending=True
   out.loc[date]=b;row.update(fallback_reason=meta.get('source_reason','risk_observation_or_formation_eligibility'),selection_updated=False,pending_selection=pending);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  raw=b*0.;refresh=weights is None or reset or pending or daily;fixed=fixed_weights(kind)
  if role in fixed:active=fixed[role];refresh=False
  else:
   if refresh:
    if kind in (KINDS[0],KINDS[2]):h=sig[role];weights={TEN:1-h,**({GOLD:h} if h>0 else {})}
    else:weights={sig[role]:.1,TEN:.9}
   active=weights
  for c,w in active.items():raw[ix[c]]=w
  if refresh:adopted=date;metadata=meta.copy()
  cov=risk.cov().to_numpy(float);target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;pending=False;row.update(selected='|'.join(sorted(c for c,w in active.items() if w>ZERO)),selection_updated=bool(refresh),raw_estimation_date=str(adopted.date()) if adopted is not None else None,adopted_estimation_metadata=json.dumps(metadata,sort_keys=True,default=str),raw_weights=json.dumps(active,sort_keys=True),raw_vs_base_l1=float(abs(raw-b).sum()),risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),pending_selection=False);rows.append(row)
 return out,pd.DataFrame(rows)

def make_panels(prepared,config,workspace):
 p=quote_panels(pd.read_parquet(verify_ref(config['quote_ref'],workspace)))
 for c in prepared['adapter'].quotes['open'].columns:
  op=prepared['adapter'].quotes['open'][c];cl=prepared['adapter'].quotes['close'][c];vo=prepared['adapter'].quotes['volume'][c]
  if c not in p['eligible']:p['eligible'][c]=np.isfinite(op)&op.gt(0)&np.isfinite(cl)&cl.gt(0)&np.isfinite(vo)&vo.gt(0)
  for n,v in [('open',op),('close',cl),('volume',vo)]:
   if c not in p[n]:p[n][c]=v
 for key in ('treasury','margin'):p[key]=source_frame(pd.read_parquet(verify_ref(config[key+'_ref'],workspace)))
 return p

def prepare(request):
 x=aer_actual.prepare(request);c=request['config'];p=make_panels(x,c,request['workspace'])
 def panel(k):
  z=pd.read_parquet(verify_ref(c[k],request['workspace']));z=z.set_index('trade_date') if 'trade_date' in z else z;z.index=pd.to_datetime(z.index);return z
 t,r=generate(x['targets'],panel('risk_returns_ref'),panel('observed_ref'),c['kind'],c['role'],p);ready=r.loc[r.risk_ready,'formation_date'];require(len(ready)>0,'no source-ready signal');a=REQUIRED[c['kind']][c['role']];x.update(targets=t,details={'decisions':x['sessions'],'receipt':r,'implementation':{'version':2,'signal_start':str(pd.Timestamp(ready.iloc[0]).date()),'required_instruments':list(a),'participation':a}});return x
