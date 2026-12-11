"""AER254 prespecified economic rules; native full44 cap and execution."""
import json
from decimal import Decimal
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
TEN,FIVE='511260.SH','511010.SH'
KINDS=('shibor_directional_quadratic_variation',)
SOURCE_CODES={KINDS[0]:(TEN,FIVE)}
FOCUS={KINDS[0]:(TEN,FIVE)}
ROLES={KINDS[0]:('information','matched','parent','fixed','five','ten')}
DYNAMIC={KINDS[0]:('information','matched','parent')}
STATIC={KINDS[0]:('fixed','five','ten')}
REQUIRED={KINDS[0]:{r:({TEN:'new_trade',FIVE:'new_trade'} if r in DYNAMIC[KINDS[0]] else {TEN:'holding',FIVE:'holding'} if r=='fixed' else {FIVE if r=='five' else TEN:'holding'}) for r in ROLES[KINDS[0]]}}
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

def directional_variation(values):
 q=[Decimal(str(v)) for v in values];require(all(v.is_finite() for v in q),'nonfinite rate Decimal');changes=[b-a for a,b in zip(q,q[1:])]
 up=sum((max(v,Decimal(0))**2 for v in changes),Decimal(0));down=sum((max(-v,Decimal(0))**2 for v in changes),Decimal(0))
 return up,down,q[-1]-q[0]

def source_signal(kind,date,panels,risk):
 z=known(panels['shibor'],date).tail(64)
 if len(z)!=64 or not fresh(z.iloc[-1],date,7) or not np.isfinite(z.rate_on).all():return False,{}, {'source_reason':'SHIBOR64_finite_age7'}
 up,down,net=directional_variation(z.rate_on);changes=np.diff(z.rate_on.to_numpy(float));recent=float(np.std(changes[-21:],ddof=1));prior=float(np.std(changes[:42],ddof=1))
 picks={'information':FIVE if up>down else TEN,'matched':FIVE if net>0 else TEN,'parent':FIVE if recent>prior else TEN}
 return True,picks,{'upward_quadratic_variation_pp2':str(up),'downward_quadratic_variation_pp2':str(down),'signed_net63_pp':str(net),'parent_recent21_std_pp':recent,'parent_prior42_std_pp':prior,'source_first_underlying':str(z.trade_date.iloc[0].date()),'source_last_underlying':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1]),'sign_rule':'original Decimal quotes; U=D TEN; source quote directions are not financing shocks'}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);ix={c:i for i,c in enumerate(cols)};origin=None;pending=False;weights=None;adopted=None;metadata={};rows=[];panels=panels or {}
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>ZERO]);ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and risk.loc[:,SOURCE_CODES[kind]].gt(-1).all().all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all();ready=bool(ready and panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False).iloc[0].all());sig={};meta={}
  if ready:ready,sig,meta=source_signal(kind,date,panels,risk)
  reset=origin is not None and (pos-origin)%20==0;row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin,**meta}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=meta.get('source_reason','risk_observation_or_formation_eligibility'),selection_updated=False,pending_selection=pending);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  raw=b*0.;refresh=weights is None or reset or pending;fixed={'fixed':{TEN:.5,FIVE:.5},'five':{FIVE:1.},'ten':{TEN:1.}}
  if role in fixed:active=fixed[role];refresh=False
  else:
   if refresh:weights={sig[role]:1.}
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
 for key in ('shibor',):p[key]=source_frame(pd.read_parquet(verify_ref(config[key+'_ref'],workspace)))
 return p

def prepare(request):
 x=aer_actual.prepare(request);c=request['config'];p=make_panels(x,c,request['workspace'])
 def panel(k):
  z=pd.read_parquet(verify_ref(c[k],request['workspace']));z=z.set_index('trade_date') if 'trade_date' in z else z;z.index=pd.to_datetime(z.index);return z
 t,r=generate(x['targets'],panel('risk_returns_ref'),panel('observed_ref'),c['kind'],c['role'],p);ready=r.loc[r.risk_ready,'formation_date'];require(len(ready)>0,'no source-ready signal');a=REQUIRED[c['kind']][c['role']];x.update(targets=t,details={'decisions':x['sessions'],'receipt':r,'implementation':{'version':2,'signal_start':str(pd.Timestamp(ready.iloc[0]).date()),'required_instruments':list(a),'participation':a}});return x
