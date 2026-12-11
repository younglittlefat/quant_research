"""AER251 frozen allocation questions using known historical inputs; original native engine and gates unchanged."""
import json
import numpy as np
import pandas as pd
from scipy.optimize import minimize,linprog
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
CN,TEN,GOLD,MID,BROAD,RED,ENERGY='159919.SZ','511260.SH','518880.SH','159922.SZ','510300.SH','510880.SH','159981.SZ'
KINDS=('base_domestic_compression','crossasset_maxdiv','paired_share_residual','crossasset_minimax_loss','known_rate_factor_projection')
# Explicit cohort definition: the five positive domestic-equity Base carriers, not a purported full44 taxonomy.
DOM=(BROAD,'510500.SH','512100.SH',RED,'515000.SH')
SOURCE_CODES={KINDS[0]:(BROAD,RED,TEN),KINDS[1]:(CN,TEN,GOLD),KINDS[2]:(CN,MID,TEN),KINDS[3]:(CN,TEN,GOLD),KINDS[4]:(GOLD,ENERGY,TEN)}
FOCUS={KINDS[0]:(BROAD,RED),KINDS[1]:(CN,TEN,GOLD),KINDS[2]:(CN,MID),KINDS[3]:(CN,TEN,GOLD),KINDS[4]:(GOLD,ENERGY)}
ROLES={KINDS[0]:('information','matched','red','fixed_cn','ten'),KINDS[1]:('information','matched','inversevol','fixed','ten','gold'),KINDS[2]:('information','matched','price','fixed','cn','mid','ten'),KINDS[3]:('information','matched','fixed','cn','ten','gold'),KINDS[4]:('information','matched','fixed','gold','energy','ten')}
REQUIRED={k:{r:{} for r in ROLES[k]} for k in KINDS}
for k in KINDS:REQUIRED[k]['ten']={TEN:'holding'}
REQUIRED[KINDS[0]].update(fixed_cn={BROAD:'holding'})
REQUIRED[KINDS[1]].update(matched={c:'new_trade' for c in (CN,TEN,GOLD)},inversevol={c:'holding' for c in (CN,TEN,GOLD)},fixed={c:'holding' for c in (CN,TEN,GOLD)},gold={GOLD:'holding'})
REQUIRED[KINDS[2]].update(fixed={CN:'holding',MID:'holding'},cn={CN:'holding'},mid={MID:'holding'})
REQUIRED[KINDS[3]].update(fixed={c:'holding' for c in (CN,TEN,GOLD)},cn={CN:'holding'},gold={GOLD:'holding'})
REQUIRED[KINDS[4]].update(fixed={GOLD:'holding',ENERGY:'holding'},gold={GOLD:'holding'},energy={ENERGY:'holding'})
TINY=1e-28;ZERO=1e-12;CLOCK=DecisionClock()
def risk_cap(base,raw,cov):
 ceiling=max(0.,float(base@cov@base));v=max(0.,float(raw@cov@raw));f=min(1.,np.sqrt(ceiling/v)) if v>TINY else 0.;target=raw*f
 require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1+1e-10 and float(target@cov@target)<=ceiling+ZERO,'full44 Base cap broken')
 return target,float(f),ceiling

def erc_weights(cov):
 cov=np.asarray(cov,float);n=len(cov);require(np.isfinite(cov).all() and (np.diag(cov)>TINY).all(),'invalid ERC covariance');x=1./np.sqrt(np.diag(cov));budget=1./n
 for iteration in range(10000):
  previous=x.copy()
  for j in range(n):
   off=float(cov[j]@x-cov[j,j]*x[j]);x[j]=(-off+np.sqrt(off*off+4*cov[j,j]*budget))/(2*cov[j,j])
  if np.max(np.abs(x-previous)/(1+np.abs(previous)))<1e-12:break
 residual=float(np.max(np.abs(x*(cov@x)-budget)));require(residual<=1e-8,'ERC solver failed');w=x/x.sum();relative=w*(cov@w)/float(w@cov@w)
 return w,{'iterations':iteration+1,'solver_residual':residual,'relative_rc_residual':float(np.max(np.abs(relative-budget)))}

def simplex_qp(S):
 S=np.asarray(S,float);require(np.isfinite(S).all() and np.max(np.diag(S))>TINY,'invalid QP covariance');A=S/np.max(np.diag(S));n=len(S)
 z=minimize(lambda w:float(w@A@w),np.ones(n)/n,jac=lambda w:2*A@w,bounds=[(0.,1.)]*n,constraints=[{'type':'eq','fun':lambda w:w.sum()-1.,'jac':lambda w:np.ones(n)}],method='SLSQP',options={'ftol':1e-12,'maxiter':1000,'disp':False})
 require(z.success,'QP solver failed');w=np.maximum(z.x,0.);w/=w.sum();g=2*A@w;active=w>1e-7;lag=float(g[active].mean());res=max(float(np.max(np.abs(g[active]-lag))),float(np.max(np.maximum(lag-g[~active],0.))) if (~active).any() else 0.)
 require(res<=1e-5 and abs(w.sum()-1)<1e-10,'QP KKT residual');return w,{'solver':'SLSQP','iterations':int(z.nit),'scaled_kkt_residual':res}

def maxdiv_weights(S):
 sigma=np.sqrt(np.diag(S));require((sigma>TINY).all(),'zero maxdiv sigma');z,md=simplex_qp(S/(sigma[:,None]*sigma[None,:]));w=z/sigma;w/=w.sum();md['predicted_diversification_ratio']=float(sigma@w/np.sqrt(w@S@w));return w,md

def minimax_weights(values):
 values=np.asarray(values,float);n=values.shape[1];c=np.r_[np.zeros(n),1.];z=linprog(c,A_ub=np.c_[-values,-np.ones(len(values))],b_ub=np.zeros(len(values)),A_eq=np.array([np.r_[np.ones(n),0.]]),b_eq=[1.],bounds=[(0.,1.)]*n+[(None,None)],method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
 require(z.success,'minimax solver failed');w=np.maximum(z.x[:n],0.);w/=w.sum();loss=-values@w;res=float(np.max(loss-z.x[-1]));require(res<=1e-8,'minimax feasibility');return w,{'solver':'HiGHS','iterations':int(z.nit),'max_loss':float(loss.max()),'constraint_residual':res,'active_worst_positions':json.dumps(np.flatnonzero(abs(loss-loss.max())<=1e-8).tolist())}

def quote_panels(q):
 q=q.copy();q.trade_date=pd.to_datetime(q.trade_date);return {n:q.pivot(index='trade_date',columns='ts_code',values=c).sort_index() for n,c in [('eligible','eligible'),('open','raw_open'),('close','raw_close'),('pre_close','raw_pre_close'),('amount','raw_amount')]}

def source_frame(x):
 x=x.copy();x.trade_date=pd.to_datetime(x.trade_date).dt.normalize();x.available_at=CLOCK.publications(x.available_at);return x.sort_values(['trade_date','available_at'])

def known(x,date,code=None):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];z=x.loc[x.available_at.le(cutoff)&x.trade_date.le(date)]
 if code is not None:z=z.loc[z.ts_code.eq(code)]
 return z.sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last')

def fresh(row,date,days=10):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];return 0<=(date-row.trade_date).days<=days and 0<=(cutoff-row.available_at).total_seconds()<=days*86400

def adjusted_share_intervals(shares,returns,actions,code,date):
 z=known(shares,date,code).copy();z['previous_date']=z.trade_date.shift();z['total_share_previous']=z.total_share.shift();z=z.set_index('trade_date');z['total_share_current']=z.total_share;z['split_factor']=1.;calendar_previous=pd.Series(returns.index,index=returns.index).shift();r=returns[code].reindex(z.index);valid=z.previous_date.eq(calendar_previous.reindex(z.index))&np.isfinite(r)&r.gt(-1)&np.isfinite(z.total_share)&z.total_share.gt(0)&np.isfinite(z.total_share_previous)&z.total_share_previous.gt(0)
 for e in actions:
  if e['ts_code']!=code:continue
  d=pd.Timestamp(e['effective_date']);interval=z.previous_date.lt(d)&(z.index>=d)
  if pd.Timestamp(e['known_date'])>date or e.get('status')!='confirmed' or float(e['ratio'])<=0:valid&=~interval
  else:z.loc[interval,'split_factor']*=float(e['ratio'])
 z['y']=np.log(z.total_share/z.total_share_previous)-np.log(z.split_factor);z['x']=np.log1p(r);z['available_at']=pd.concat([z.available_at,z.available_at.shift()],axis=1).max(axis=1)
 return z.loc[valid,['previous_date','y','x','split_factor','available_at','total_share_previous','total_share_current']]

def rate_intervals(treasury,returns):
 rows=[];clockrows=[];last=None
 for d in returns.index:
  cutoff=d.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=15);z=treasury.loc[treasury.available_at.le(cutoff)&treasury.trade_date.le(d)];row=z.iloc[-1] if len(z) else None
  valid=row is not None and np.isfinite([row.y10_real,row.breakeven_10y]).all() and 0<=(d-row.trade_date).days<=10 and 0<=(cutoff-row.available_at).total_seconds()<=10*86400
  endpoint={'date':str(d.date()),'cutoff':str(cutoff),'valid':bool(valid),'underlying':str(row.trade_date.date()) if row is not None else None,'publication':str(row.available_at) if row is not None else None,'real10_pp':float(row.y10_real) if valid else None,'be10_pp':float(row.breakeven_10y) if valid else None};clockrows.append(endpoint)
  if last is not None and last['valid'] and valid:
   rows.append({'trade_date':d,'previous_etf_session':last['date'],'left_underlying':last['underlying'],'left_publication':last['publication'],'left_cutoff':last['cutoff'],'right_underlying':endpoint['underlying'],'right_publication':endpoint['publication'],'right_cutoff':endpoint['cutoff'],'real_delta':endpoint['real10_pp']-last['real10_pp'],'be_delta':endpoint['be10_pp']-last['be10_pp']})
  last=endpoint
 return pd.DataFrame(rows).set_index('trade_date'),clockrows

def source_signal(kind,date,risk,returns,panels):
 if kind==KINDS[0]:return True,{},{}
 if kind in (KINDS[1],KINDS[3]):
  v=risk[[CN,TEN,GOLD]].to_numpy(float);S=np.cov(v,rowvar=False,ddof=1)
  if not np.isfinite(S).all() or (np.diag(S)<=TINY).any():return False,{}, {'source_reason':'invalid_variance'}
  try:
   if kind==KINDS[1]:a,md=maxdiv_weights(S);b,bmd=erc_weights(S)
   else:a,md=minimax_weights(v);b,bmd=simplex_qp(S)
  except Exception as e:return False,{}, {'source_reason':'common_solver_failure','solver_failure':str(e)}
  iv=1/np.sqrt(np.diag(S));iv/=iv.sum();return True,{'information':a,'matched':b,'inversevol':iv},{'solver_metadata':json.dumps(md,sort_keys=True),'matched_solver_metadata':json.dumps(bmd,sort_keys=True)}
 if kind==KINDS[2]:
  pair=[]
  for c in (CN,MID):
   z=adjusted_share_intervals(panels['shares'],returns,panels['actions'],c,date)
   if z.empty:return False,{}, {'source_reason':'no_paired_share_intervals'}
   last=z.iloc[-1].copy();last['trade_date']=z.index[-1]
   if not fresh(last,date):return False,{}, {'source_reason':'shares_age10'}
   pair.append(z)
  ds=pair[0].index.intersection(pair[1].index).sort_values()[-83:]
  if len(ds)!=83:return False,{}, {'source_reason':'share_pairs83'}
  scores={r:{} for r in ('information','matched','price')};stat={}
  for c,z in zip((CN,MID),pair):
   z=z.loc[ds];common_last=z.iloc[-1].copy();common_last['trade_date']=ds[-1]
   if not fresh(common_last,date):return False,{}, {'source_reason':'shares_common_endpoint_age10'}
   X=np.c_[np.ones(63),z.x.iloc[:63].to_numpy(float)];y=z.y.iloc[:63].to_numpy(float)
   if np.linalg.matrix_rank(X,tol=1e-12)!=2 or np.var(X[:,1],ddof=1)<=TINY:return False,{}, {'source_reason':'share_OLS_rank_or_zero_variance'}
   beta=np.linalg.lstsq(X,y,rcond=1e-12)[0];scores['information'][c]=float((z.y.iloc[63:]-beta[0]-beta[1]*z.x.iloc[63:]).mean());scores['matched'][c]=float(z.y.iloc[63:].mean());scores['price'][c]=float(z.x.iloc[63:].mean());stat[c]={'alpha':float(beta[0]),'beta':float(beta[1]),'source_underlying':str(ds[-1].date()),'source_available_at':str(z.available_at.iloc[-1]),'training_start':str(ds[0].date()),'training_end':str(ds[62].date()),'score_start':str(ds[63].date()),'score_end':str(ds[-1].date()),'pairs':83}
  return True,scores,{'paired_scores':json.dumps(scores,sort_keys=True),'paired_statistics':json.dumps(stat,sort_keys=True),'train_observations':63,'score_observations':20}
 f=panels['factor_intervals'].reindex(risk.index)
 if len(f)!=63 or f[['real_delta','be_delta']].isna().any().any():return False,{}, {'source_reason':'rate_exact63_intervals'}
 X=np.c_[np.ones(63),f[['real_delta','be_delta']].to_numpy(float)]
 if np.linalg.matrix_rank(X,tol=1e-12)!=3:return False,{}, {'source_reason':'rate_OLS_rank3'}
 Y=risk[[GOLD,ENERGY]].to_numpy(float);B=np.linalg.lstsq(X,Y,rcond=1e-12)[0];F=np.cov(X[:,1:],rowvar=False,ddof=1);V=B[1:].T@F@B[1:];S=np.cov(Y,rowvar=False,ddof=1)
 def fraction(S):
  den=float(S[0,0]+S[1,1]-2*S[0,1]);return float(np.clip((S[0,0]-S[0,1])/den,0.,1.)) if den>TINY else .5
 a=fraction(V);b=fraction(S);res=Y-X@B
 return True,{'information':np.array([1-a,a]),'matched':np.array([1-b,b])},{'factor_OLS_rank':3,'interval_start':str(risk.index[0].date()),'interval_end':str(risk.index[-1].date()),'factor_beta':json.dumps(B[1:].tolist()),'factor_covariance':json.dumps(F.tolist()),'residual_variances':json.dumps(np.var(res,axis=0,ddof=1).tolist()),'last_endpoint_pair':json.dumps(f.iloc[-1].astype(str).to_dict(),sort_keys=True)}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);idx={c:i for i,c in enumerate(cols)};origin=None;pending=False;weights=None;raw_estimation_date=None;adopted_metadata={};rows=[];panels=panels or {}
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all();ready=bool(ready and panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False).iloc[0].all());reset=origin is not None and (pos-origin)%20==0;sig={};meta={};reason='risk_observation_or_formation_eligibility'
  if ready:ready,sig,meta=source_signal(kind,date,risk,returns,panels);reason=meta.get('source_reason','source_missing')
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin,**meta}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=reason,pending_selection=pending,selection_updated=False);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  cov=risk.cov().to_numpy(float);raw=b*0.;refresh=weights is None or reset or pending
  if kind==KINDS[0]:
   raw=b.copy()
   if role in ('information','red'):
    budget=float(b[[idx[c] for c in DOM]].sum());raw[[idx[c] for c in DOM]]=0.;raw[idx[BROAD if role=='information' else RED]]=budget
   elif role=='fixed_cn':raw=b*0.;raw[idx[BROAD]]=1.
   elif role=='ten':raw=b*0.;raw[idx[TEN]]=1.
   row['domestic_budget']=float(b[[idx[c] for c in DOM]].sum());row['raw_vs_base_l1']=float(abs(raw-b).sum());refresh=True
  else:
   assets=(CN,TEN,GOLD) if kind in (KINDS[1],KINDS[3]) else (CN,MID) if kind==KINDS[2] else (GOLD,ENERGY)
   fixed={'ten':{TEN:1.},'gold':{GOLD:1.},'cn':{CN:1.},'mid':{MID:1.},'energy':{ENERGY:1.},'fixed':dict(zip(assets,[.2,.6,.2] if len(assets)==3 else [.5,.5]))}
   if role in fixed:
    for c,w in fixed[role].items():raw[idx[c]]=w
    refresh=False
   else:
    if refresh:
     if kind==KINDS[2]:pick=sorted(sig[role],key=lambda c:(-sig[role][c],c))[0];weights=np.array([float(c==pick) for c in assets])
     else:weights=np.asarray(sig[role],float)
    for c,w in zip(assets,weights):raw[idx[c]]=w
  if refresh:raw_estimation_date=date;adopted_metadata=meta.copy()
  row.update(raw_estimation_date=str(raw_estimation_date.date()) if raw_estimation_date is not None else None,fresh_estimation_only=not refresh,adopted_estimation_metadata=json.dumps(adopted_metadata,sort_keys=True,default=str))
  target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;weights=weights if weights is not None else np.array([]);pending=False;selection=tuple(sorted(cols[j] for j in np.flatnonzero(raw>1e-12)));row.update(selected='|'.join(selection),selection_updated=bool(refresh),risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),raw_weights=json.dumps({cols[j]:float(raw[j]) for j in np.flatnonzero(raw>1e-12)},sort_keys=True),pending_selection=False);rows.append(row)
 return out,pd.DataFrame(rows)

def make_panels(prepared,config,workspace):
 panels=quote_panels(pd.read_parquet(verify_ref(config['quote_ref'],workspace)))
 for c in prepared['adapter'].quotes['open'].columns:
  op=prepared['adapter'].quotes['open'][c];cl=prepared['adapter'].quotes['close'][c];vo=prepared['adapter'].quotes['volume'][c];pc=prepared['adapter'].quotes['pre_close'][c]
  if c not in panels['eligible']:panels['eligible'][c]=np.isfinite(op)&op.gt(0)&np.isfinite(cl)&cl.gt(0)&np.isfinite(vo)&vo.gt(0)
  for name,v in [('open',op),('close',cl),('pre_close',pc)]:
   if c not in panels[name]:panels[name][c]=v
 panels['shares']=source_frame(pd.read_parquet(verify_ref(config['shares_ref'],workspace)));panels['treasury']=source_frame(pd.read_parquet(verify_ref(config['treasury_ref'],workspace)))
 from quant_research.adapters.storage import read_json
 a=read_json(verify_ref(config['share_actions_ref'],workspace));panels['actions']=a.get('events',[]) if isinstance(a,dict) else a
 r=pd.read_parquet(verify_ref(config['risk_returns_ref'],workspace)).set_index('trade_date');r.index=pd.to_datetime(r.index);panels['factor_intervals'],panels['factor_endpoints']=rate_intervals(panels['treasury'],r)
 return panels

def prepare(request):
 x=aer_actual.prepare(request);c=request['config'];panels=make_panels(x,c,request['workspace'])
 def panel(k):
  z=pd.read_parquet(verify_ref(c[k],request['workspace']));z=z.set_index('trade_date') if 'trade_date' in z else z;z.index=pd.to_datetime(z.index);return z
 t,r=generate(x['targets'],panel('risk_returns_ref'),panel('observed_ref'),c['kind'],c['role'],panels);ready=r.loc[r.risk_ready,'formation_date'];require(len(ready)>0,'no source-ready signal');participation=REQUIRED[c['kind']][c['role']];x.update(targets=t,details={'decisions':x['sessions'],'receipt':r,'implementation':{'version':2,'signal_start':str(pd.Timestamp(ready.iloc[0]).date()),'required_instruments':list(participation),'participation':participation}});return x
