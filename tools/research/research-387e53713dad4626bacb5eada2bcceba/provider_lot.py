"""AER250 private causal targets; native risk, account and qualification unchanged."""
import json
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
CN,TEN,GOLD,BROAD,BANK,PROPERTY,FUT,PROD='159919.SZ','511260.SH','518880.SH','510300.SH','512800.SH','512200.SH','159980.SZ','512400.SH'
KINDS=('base_score_budget','base_gold_projection','funding_sector_spread','metal_equity_catchup','negative_gap_repair')
SOURCE_CODES={KINDS[0]:(BROAD,TEN),KINDS[1]:(GOLD,TEN),KINDS[2]:(BANK,PROPERTY,TEN),KINDS[3]:(FUT,PROD,TEN),KINDS[4]:(CN,GOLD,TEN)}
ROLES={KINDS[0]:('information','matched','midpoint','fixed_cn','ten'),KINDS[1]:('information','matched','fixed','gold','ten'),KINDS[2]:('information','matched','reverse','bank','property','ten'),KINDS[3]:('information','matched','fixed','future','producer','ten'),KINDS[4]:('information','matched','trend','fixed','cn','gold','ten')}
FOCUS={KINDS[0]:(BROAD,TEN),KINDS[1]:(GOLD,),KINDS[2]:(BANK,PROPERTY),KINDS[3]:(FUT,PROD),KINDS[4]:(CN,GOLD)}
REQUIRED={k:{r:{} for r in ROLES[k]} for k in KINDS}
for k in KINDS:REQUIRED[k]['ten']={TEN:'holding'}
REQUIRED[KINDS[0]].update(fixed_cn={BROAD:'holding'})
REQUIRED[KINDS[1]].update(information={GOLD:'new_trade'},matched={GOLD:'new_trade'},fixed={GOLD:'holding'},gold={GOLD:'holding'})
REQUIRED[KINDS[2]].update(matched={BANK:'holding',PROPERTY:'holding'},bank={BANK:'holding'},property={PROPERTY:'holding'})
REQUIRED[KINDS[3]].update(information={FUT:'new_trade',PROD:'new_trade'},matched={FUT:'new_trade',PROD:'new_trade'},fixed={FUT:'holding',PROD:'holding'},future={FUT:'holding'},producer={PROD:'holding'})
REQUIRED[KINDS[4]].update(fixed={CN:'holding',GOLD:'holding'},cn={CN:'holding'},gold={GOLD:'holding'})
TINY=1e-28;ZERO=1e-12;CLOCK=DecisionClock()
def risk_cap(base,raw,cov):
 ceiling=max(0.,float(base@cov@base));v=max(0.,float(raw@cov@raw));f=min(1.,np.sqrt(ceiling/v)) if v>TINY else 0.;target=raw*f
 require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1+1e-10 and float(target@cov@target)<=ceiling+ZERO,'full44 Base cap broken')
 return target,float(f),ceiling
def external_q(u,score,sigma,role):
 lo=min(u,.25);ex=max(u-.25,0.)
 if role=='matched':return u if score>-.0025 else lo
 if role=='midpoint':return lo+.5*ex
 return lo+ex*(.5+.5*np.tanh((score+.0025)/sigma))
def gold_fraction(vb,vg,c):
 den=vb+vg-2*c
 return float(np.clip((vb-c)/den,0.,1.)) if den>TINY else 0.

def feasible_gold_fraction(vb,vg,c,k,objective_cross):
 # Current retained Base has zero GOLD. Feasibility is on final true-S cap.
 if not np.isfinite([vb,vg,c,k,objective_cross]).all() or vb<=TINY or not 0<k<=1:return 0.,'zero_or_invalid_budget'
 A=vb-k*k*(vb+vg-2*c);B=-2*k*k*(c-vb);C=-k*k*vb
 roots=np.roots([A,B,C]) if abs(A)>TINY else np.roots([B,C]) if abs(B)>TINY else np.array([])
 if not np.isfinite(roots).all():return 0.,'unreliable_roots'
 cuts=sorted(set([k,1.]+[float(z.real) for z in roots if abs(z.imag)<=1e-12 and k<=z.real<=1]))
 def variance(a,cross):return (1-a)**2*vb+a*a*vg+2*a*(1-a)*cross
 def feasible(a):
  v=variance(a,c)
  return v>TINY and a*min(1.,np.sqrt(vb/v))>=k-1e-14
 objective_opt=gold_fraction(vb,vg,objective_cross);options=[0.]
 for lo,hi in zip(cuts[:-1],cuts[1:]):
  if feasible((lo+hi)/2):options.append(float(np.clip(objective_opt,lo,hi)))
 for a in cuts:
  if feasible(a):options.append(a)
 best=0.;bestv=vb
 for a in sorted(set(options)):
  if a>0 and feasible(a):
   v=variance(a,objective_cross)
   if v<bestv:best=a;bestv=v
 if best==0:return 0.,'zero_optimum_or_empty_feasible'
 if not feasible(best):return 0.,'final_cap_feasibility_degenerate'
 return best,'nonzero_final_cap_feasible'

def quote_panels(q):
 q=q.copy();q.trade_date=pd.to_datetime(q.trade_date)
 return {n:q.pivot(index='trade_date',columns='ts_code',values=c).sort_index() for n,c in [('eligible','eligible'),('open','raw_open'),('close','raw_close'),('pre_close','raw_pre_close'),('amount','raw_amount')]}
def source_frame(x):
 x=x.copy();x.trade_date=pd.to_datetime(x.trade_date).dt.normalize();x.available_at=CLOCK.publications(x.available_at);return x.sort_values(['trade_date','available_at'])
def known(x,date):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];z=x.loc[x.available_at.le(cutoff)&x.trade_date.le(date)]
 return z.sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last')
def metadata_panel(path):
 rows=[]
 for text in path.read_text(encoding='utf8').splitlines():
  r=json.loads(text);md=r['decision']['metadata'];w=r['decision']['target_weights'];picked=None
  for label in ('latest_rebalance_event','latest_trace'):
   x=md.get(label,{})
   if not all(f in x for f in ('relative_guarded_broad_weight','broad_target','reference_target')):continue
   B,R=x['broad_target'],x['reference_target'];q=float(x.get('external_guarded_broad_weight',x.get('used_broad_weight',np.nan)));expected={B:q,R:1-q} if B!=R else {B:1.};expected=x['weights'] if label=='latest_rebalance_event' and 'weights' in x else expected
   match=all(abs(float(expected.get(c,0))-float(w.get(c,0)))<5e-9 for c in set(expected)|set(w));u=x['relative_guarded_broad_weight']
   if match and np.isfinite(u) and 0<=u<=1:picked={'broad':B,'reference':R,'u':float(u),'metadata_label':label};break
  rows.append({'date':pd.Timestamp(r['as_of_date']),'score':md['model_score'],'score_date':md['model_score_date'],'basis_date':md['latest_decision_basis_date'],**(picked or {})})
 return pd.DataFrame(rows).set_index('date').sort_index()
def action_excluded(actions,code,date):
 dates=set()
 for family,events in actions.items():
  field='ex_date' if family=='actions_cash_events' else 'effective_date'
  for e in events:
   if e['ts_code']==code and pd.Timestamp(e[field])<=date and pd.Timestamp(e['known_date'])<=date:dates.add(pd.Timestamp(e[field]))
 return dates

def source_signal(kind,date,returns,observed,panels,b):
 meta={}
 if kind==KINDS[0]:
  z=panels['metadata'];hist=z.loc[:date].tail(63)
  if date not in z.index or len(hist)!=63 or not np.isfinite(hist.score).all():return False,{}, {'source_reason':'metadata_or_score63'}
  row=z.loc[date];sigma=float(hist.score.std(ddof=1))
  if not all(pd.notna(row.get(f)) for f in ('broad','reference','u')) or sigma<=0 or pd.Timestamp(row.score_date)>date or pd.Timestamp(row.basis_date)>date:return False,{}, {'source_reason':'metadata_identity_or_sigma'}
  return True,dict(row),{'score_sigma63':sigma,'pre_external_u':float(row.u),'score':float(row.score),'metadata_label':row.metadata_label,'broad':row.broad,'reference':row.reference}
 if kind==KINDS[1]:return True,{},meta
 if kind==KINDS[2]:
  z=known(panels['shibor'],date)
  if z.empty:return False,{}, {'source_reason':'shibor_missing'}
  row=z.iloc[-1];cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];age=(date-row.trade_date).days;pubage=(cutoff-row.available_at).total_seconds()/86400
  if not np.isfinite([row.rate_3m,row.rate_on]).all() or not 0<=age<=7 or not 0<=pubage<=7:return False,{}, {'source_reason':'shibor_age_or_rate'}
  spread=float(row.rate_3m-row.rate_on);return True,{PROPERTY:float(spread>0),BANK:float(spread<=0)},{'spread_pp':spread,'source_underlying_date':str(row.trade_date.date()),'source_available_at':str(row.available_at)}
 if kind==KINDS[3]:
  x=returns.loc[:date,[FUT,PROD]].tail(83);o=observed.reindex(index=x.index,columns=[FUT,PROD]).fillna(False)
  if len(x)!=83 or not np.isfinite(x.to_numpy()).all() or not o.all().all():return False,{}, {'source_reason':'metal83'}
  train=x.iloc[:63];tail=x.iloc[63:];xv=train[FUT].to_numpy(float);yv=train[PROD].to_numpy(float);den=float(np.sum((xv-xv.mean())**2))
  if den<=TINY:return False,{}, {'source_reason':'metal_ols_den'}
  beta=float(np.sum((xv-xv.mean())*(yv-yv.mean()))/den);alpha=float(yv.mean()-beta*xv.mean());raw=float((tail[PROD]-tail[FUT]).sum());res=float((tail[PROD]-alpha-beta*tail[FUT]).sum());f=float((1+tail[FUT]).prod()-1)
  return True,{'raw':raw,'ols':res,'future20':f},{'raw_error20':raw,'ols_error20':res,'ols_alpha':alpha,'ols_beta':beta,'future20':f,'train_sessions':63,'signal_sessions':20}
 ds=returns.loc[:date].tail(63).index;scores={};unconditional={};trend={};counts={}
 for c in (CN,GOLD):
  op=panels['open'][c].reindex(ds);cl=panels['close'][c].reindex(ds);pc=panels['pre_close'][c].reindex(ds);valid=np.isfinite(op)&np.isfinite(cl)&np.isfinite(pc)&op.gt(0)&cl.gt(0)&pc.gt(0)&observed[c].reindex(ds).fillna(False)&~ds.isin(action_excluded(panels['actions'],c,date));g=np.log(op/pc);h=np.log(cl/op);negative=valid&g.lt(0);counts[c]={'valid63':int(valid.sum()),'negative_gap63':int(negative.sum())}
  if valid.sum()<45 or negative.sum()<8:return False,{}, {'source_reason':'gap_conditional_counts','source_counts':json.dumps(counts,sort_keys=True)}
  scores[c]=float(h[negative].mean());unconditional[c]=float(h[valid].mean());trend[c]=float((g+h)[valid].mean())
 return True,{'information':scores,'matched':unconditional,'trend':trend},{'source_counts':json.dumps(counts,sort_keys=True),'conditional_means':json.dumps(scores,sort_keys=True),'unconditional_means':json.dumps(unconditional,sort_keys=True)}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);idx={c:i for i,c in enumerate(cols)};origin=None;pending=False;selection=();initialized=False;rows=[];panels=panels or {}
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);sig={};meta={}
  if kind==KINDS[0] and date in panels['metadata'].index:
   md=panels['metadata'].loc[date];needed|={md.get('broad'),md.get('reference')};needed.discard(None);needed.discard(np.nan)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all()
  eligible=panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False);ready=bool(ready and eligible.iloc[0].all());reset=origin is not None and (pos-origin)%20==0;reason='risk_observation_or_formation_eligibility'
  if ready:ready,sig,meta=source_signal(kind,date,returns,observed,panels,b);reason=meta.get('source_reason','source_missing')
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin,**meta}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=reason,pending_selection=pending,preserved_selection='|'.join(selection),selection_updated=False);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  cov=risk.cov().to_numpy(float);raw=b*0.;refresh=not initialized or reset or pending
  if role=='ten':raw[idx[TEN]]=1.;selection=(TEN,);refresh=False
  elif kind==KINDS[0]:
   if role=='fixed_cn':raw[idx[BROAD]]=1.;selection=(BROAD,)
   else:
    B,R=sig['broad'],sig['reference'];q=external_q(float(sig['u']),float(sig['score']),meta['score_sigma63'],role)
    if B==R:raw=b.copy()
    else:raw[idx[B]]=q;raw[idx[R]]=1-q
    selection=tuple(sorted(set((B,R))));row['broad_budget_q']=q
   refresh=True
  elif kind==KINDS[1]:
   g=b*0.;g[idx[GOLD]]=1.;vb=float(b@cov@b);vg=float(g@cov@g);c=float(b@cov@g)
   k=(100*float(panels['close'].at[date,GOLD])+5)/50000;lot_reason='static_control';a=1. if role=='gold' else .5 if role=='fixed' else 0.
   if role in ('information','matched'):a,lot_reason=feasible_gold_fraction(vb,vg,c,k,0. if role=='matched' else c)
   raw=(1-a)*b+a*g;test_t,test_f,_=risk_cap(b,raw,cov)
   if role in ('information','matched') and a>0 and (a*test_f<k-1e-14 or float(raw@cov@raw)<=TINY):a=0.;raw=b.copy();lot_reason='selected_solution_degenerate_to_base'
   row.update(gold_lot_min_fraction=k,gold_lot_projection_reason=lot_reason,final_gold_fraction=float(raw[idx[GOLD]]*test_f) if a>0 else 0.); selection=tuple(sorted(cols[j] for j in np.flatnonzero(raw>0)));row.update(gold_fraction=a,base_gold_cross=c,base_variance_raw=vb,gold_variance=vg);refresh=True
  elif kind==KINDS[3]:
   w=.5 if role=='fixed' else 0. if role=='future' else 1. if role=='producer' else .7 if sig['future20']>0 and sig['raw' if role=='information' else 'ols']<0 else .3
   raw[idx[PROD]]=w;raw[idx[FUT]]=1-w;selection=(PROD,FUT);row['producer_fraction']=w;refresh=True
  else:
   fixed={KINDS[2]:{'matched':(BANK,PROPERTY),'bank':(BANK,),'property':(PROPERTY,)},KINDS[4]:{'fixed':(CN,GOLD),'cn':(CN,),'gold':(GOLD,)}}[kind]
   if role in fixed:selection=fixed[role];refresh=False
   elif refresh:
    score=sig if kind==KINDS[2] else sig[role];selection=(sorted(score,key=lambda c:((float(score[c]) if role=='reverse' else -float(score[c])),c))[0],)
   for c in selection:raw[idx[c]]=1/len(selection)
  initialized=True;pending=False;target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;row.update(selected='|'.join(sorted(selection)),selection_updated=bool(refresh),selection_initialized=True,risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),pending_selection=False);rows.append(row)
 return out,pd.DataFrame(rows)
def make_panels(prepared,config,workspace):
 quote=pd.read_parquet(verify_ref(config['quote_ref'],workspace));panels=quote_panels(quote)
 # Base carriers absent from ETF quote table use the adapter's same raw source.
 for c in prepared['adapter'].quotes['open'].columns:
  op=prepared['adapter'].quotes['open'][c];cl=prepared['adapter'].quotes['close'][c];vo=prepared['adapter'].quotes['volume'][c];pc=prepared['adapter'].quotes['pre_close'][c]
  if c not in panels['eligible']:panels['eligible'][c]=np.isfinite(op)&op.gt(0)&np.isfinite(cl)&cl.gt(0)&np.isfinite(vo)&vo.gt(0)
  for name,v in [('open',op),('close',cl),('pre_close',pc)]:
   if c not in panels[name]:panels[name][c]=v
 panels['metadata']=metadata_panel(verify_ref(config['decisions_ref'],workspace))
 panels['shibor']=source_frame(pd.read_parquet(verify_ref(config['shibor_ref'],workspace)))
 panels['actions']={k:__import__('quant_research.adapters.storage',fromlist=['read_json']).read_json(verify_ref(v,workspace)) for k,v in config['action_refs'].items()}
 for k,v in panels['actions'].items():panels['actions'][k]=v.get('events',[]) if isinstance(v,dict) else v
 return panels
def prepare(request):
 x=aer_actual.prepare(request);c=request['config'];panels=make_panels(x,c,request['workspace'])
 def panel(k):
  z=pd.read_parquet(verify_ref(c[k],request['workspace']))
  if 'trade_date' in z:z=z.set_index('trade_date')
  z.index=pd.to_datetime(z.index);return z
 t,r=generate(x['targets'],panel('risk_returns_ref'),panel('observed_ref'),c['kind'],c['role'],panels);ready=r.loc[r.risk_ready,'formation_date'];require(len(ready)>0,'no source-ready signal');participation=REQUIRED[c['kind']][c['role']]
 x.update(targets=t,details={'decisions':x['sessions'],'receipt':r,'implementation':{'version':2,'signal_start':str(pd.Timestamp(ready.iloc[0]).date()),'required_instruments':list(participation),'participation':participation}});return x
