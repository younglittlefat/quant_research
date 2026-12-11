"""AER253: prespecified economic comparisons, native risk/execution unchanged."""
import json
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
CN,BROAD,TEN,FIVE,GOLD='159919.SZ','510300.SH','511260.SH','511010.SH','518880.SH'
COMMODITIES=('159980.SZ','159981.SZ','159985.SZ')
KINDS=('base_adoption_batch','own_nav_basis_deviation','shibor_quote_variation','bond_bad_gold_response','commodity_relative_reversal')
SOURCE_CODES={KINDS[0]:(TEN,),KINDS[1]:(CN,BROAD,TEN),KINDS[2]:(TEN,FIVE),KINDS[3]:(TEN,GOLD),KINDS[4]:(*COMMODITIES,TEN)}
FOCUS={KINDS[0]:('159920.SZ','510300.SH','510500.SH','510880.SH','511260.SH','512100.SH','513100.SH','513500.SH','515000.SH'),KINDS[1]:(CN,BROAD),KINDS[2]:(TEN,FIVE),KINDS[3]:(GOLD,),KINDS[4]:COMMODITIES}
ROLES={KINDS[0]:('information','matched','slow','cn','ten'),KINDS[1]:('information','matched','fixed','cn','other','ten'),KINDS[2]:('information','matched','fixed','five','ten'),KINDS[3]:('information','matched','fixed','gold','ten'),KINDS[4]:('information','matched','fixed','ten')}
STATIC={KINDS[0]:('cn','ten'),KINDS[1]:('fixed','cn','other','ten'),KINDS[2]:('fixed','five','ten'),KINDS[3]:('fixed','gold','ten'),KINDS[4]:('fixed','ten')}
DYNAMIC={KINDS[0]:('information','matched','slow'),KINDS[1]:('information','matched'),KINDS[2]:('information','matched'),KINDS[3]:('information','matched'),KINDS[4]:('information','matched')}
REQUIRED={k:{r:{} for r in ROLES[k]} for k in KINDS}
for k in KINDS:REQUIRED[k]['ten']={TEN:'holding'}
REQUIRED[KINDS[0]]['cn']={BROAD:'holding'}
for r in ('information','matched'):REQUIRED[KINDS[1]][r]={TEN:'holding'}
for r in ('fixed','cn','other'):
 REQUIRED[KINDS[1]][r]={TEN:'holding',**({CN:'holding',BROAD:'holding'} if r=='fixed' else {CN if r=='cn' else BROAD:'holding'})}
for r in ('information','matched'):REQUIRED[KINDS[2]][r]={TEN:'new_trade',FIVE:'new_trade'}
REQUIRED[KINDS[2]]['fixed']={TEN:'holding',FIVE:'holding'};REQUIRED[KINDS[2]]['five']={FIVE:'holding'}
for r in ('information','matched'):REQUIRED[KINDS[3]][r]={TEN:'holding',GOLD:'new_trade'}
REQUIRED[KINDS[3]]['fixed']={TEN:'holding',GOLD:'holding'};REQUIRED[KINDS[3]]['gold']={GOLD:'holding'}
for r in ('information','matched'):REQUIRED[KINDS[4]][r]={TEN:'holding'}
REQUIRED[KINDS[4]]['fixed']={TEN:'holding',**{c:'holding' for c in COMMODITIES}}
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

def known(x,date,code=None):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];z=x.loc[x.available_at.le(cutoff)&x.trade_date.le(date)]
 if code is not None:z=z.loc[z.ts_code.eq(code)]
 return z.sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last')

def fresh(row,date,days):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0]
 return 0<=(date-row.trade_date).days<=days and 0<=(cutoff-row.available_at).total_seconds()<=days*86400

def source_signal(kind,date,panels,risk):
 if kind==KINDS[0]:return True,{},{}
 if kind==KINDS[1]:
  zs={c:known(panels['shares'],date,c).set_index('trade_date') for c in (CN,BROAD)};ds=zs[CN].index.intersection(zs[BROAD].index)
  for c in (CN,BROAD):
   cl=panels['close'][c];ds=ds.intersection(cl.index[np.isfinite(cl)&cl.gt(0)&cl.index.to_series().le(date)])
  ds=ds.sort_values()[-20:]
  if len(ds)!=20:return False,{}, {'source_reason':'NAV_common20_missing'}
  scores={r:{} for r in ('information','matched')};stats={}
  for c in (CN,BROAD):
   z=zs[c].loc[ds];last=z.iloc[-1].copy();last['trade_date']=ds[-1]
   if not fresh(last,date,10) or not np.isfinite(z.nav).all() or not z.nav.gt(0).all():return False,{}, {'source_reason':'NAV_common20_positive_age10'}
   basis=panels['close'].loc[ds,c]/z.nav-1.;lastb=float(basis.iloc[-1]);mean=float(basis.mean());scores['information'][c]=-(lastb-mean);scores['matched'][c]=-lastb;stats[c]={'latest_basis_fraction':lastb,'own_mean20_basis_fraction':mean,'latest_deviation_fraction':lastb-mean,'available_at':str(last.available_at),'underlying':str(ds[-1].date())}
  return True,scores,{'scores':json.dumps(scores,sort_keys=True),'source_statistics':json.dumps(stats,sort_keys=True),'source_available_at':json.dumps({c:x['available_at'] for c,x in stats.items()},sort_keys=True),'source_first_underlying':str(ds[0].date()),'source_last_underlying':str(ds[-1].date())}
 if kind==KINDS[2]:
  z=known(panels['shibor'],date).tail(64)
  if len(z)!=64 or not fresh(z.iloc[-1],date,7) or not np.isfinite(z.rate_on).all():return False,{}, {'source_reason':'SHIBOR64_finite_age7'}
  changes=np.diff(z.rate_on.to_numpy(float));recent=float(np.std(changes[-21:],ddof=1));prior=float(np.std(changes[:42],ddof=1));net=float(z.rate_on.iloc[-1]-z.rate_on.iloc[-22]);picks={'information':FIVE if recent>prior else TEN,'matched':FIVE if net>0 else TEN}
  return True,{r:{c:float(c==pick) for c in (TEN,FIVE)} for r,pick in picks.items()},{'recent21_quote_change_std_pp':recent,'previous42_quote_change_std_pp':prior,'recent21_net_change_pp':net,'source_first_underlying':str(z.trade_date.iloc[0].date()),'source_last_underlying':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1])}
 if kind==KINDS[3]:
  a=risk[TEN].lt(0);good=~a
  if int(a.sum())<8 or int(good.sum())<8:return False,{}, {'source_reason':'TEN_bad_good_each_min8_in63'}
  conditional=float(risk.loc[a,GOLD].mean());unconditional=float(risk[GOLD].mean());delta=conditional-unconditional
  return True,{'information':{GOLD:float(delta>0)},'matched':{GOLD:float(unconditional>0)}},{'TEN_negative_days':int(a.sum()),'TEN_nonnegative_days':int(good.sum()),'GOLD_conditional_mean':conditional,'GOLD_unconditional_mean':unconditional,'conditional_increment':delta}
 scores={r:{} for r in ('information','matched')};cum=np.log1p(risk.loc[:,COMMODITIES].tail(20)).sum()
 for c in COMMODITIES:scores['information'][c]=-float(cum[c]);scores['matched'][c]=float(cum[c])
 return True,scores,{'commodity20_log_returns':json.dumps(cum.to_dict(),sort_keys=True),'source_first_underlying':str(risk.index[-20].date()),'source_last_underlying':str(risk.index[-1].date())}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);ix={c:i for i,c in enumerate(cols)};origin=None;pending=False;weights=None;adopted=None;metadata={};rows=[];seen=set();panels=panels or {}
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>ZERO])
  if kind==KINDS[0]:seen|=set(base.columns[b>ZERO]);needed|=seen
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all();ready=bool(ready and panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False).iloc[0].all());sig={};meta={}
  if ready and kind!=KINDS[0]:ready=bool(risk.loc[:,SOURCE_CODES[kind]].gt(-1).all().all())
  if ready:ready,sig,meta=source_signal(kind,date,panels,risk)
  stride=60 if kind==KINDS[0] and role=='slow' else 20;reset=origin is not None and (pos-origin)%stride==0
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin,**meta}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=meta.get('source_reason','risk_observation_or_formation_eligibility'),selection_updated=False,pending_selection=pending);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  raw=b*0.;refresh=weights is None or reset or pending
  fixed={}
  if kind==KINDS[0]:
   fixed={'cn':{BROAD:1.},'ten':{TEN:1.}}
   if role=='matched':weights={c:float(b[ix[c]]) for c in cols if b[ix[c]]>ZERO};refresh=True
   elif role in ('information','slow') and refresh:weights={c:float(b[ix[c]]) for c in cols if b[ix[c]]>ZERO}
  elif kind==KINDS[1]:
   fixed={'fixed':{CN:.05,BROAD:.05,TEN:.9},'cn':{CN:.1,TEN:.9},'other':{BROAD:.1,TEN:.9},'ten':{TEN:1.}}
   if role not in fixed and refresh:pick=sorted(sig[role],key=lambda c:(-sig[role][c],c))[0];weights={pick:.1,TEN:.9}
  elif kind==KINDS[2]:
   fixed={'fixed':{TEN:.5,FIVE:.5},'five':{FIVE:1.},'ten':{TEN:1.}}
   if role not in fixed and refresh:pick=sorted(sig[role],key=lambda c:(-sig[role][c],c))[0];weights={pick:1.}
  elif kind==KINDS[3]:
   fixed={'fixed':{GOLD:.1,TEN:.9},'gold':{GOLD:1.},'ten':{TEN:1.}}
   if role not in fixed and refresh:gold=.1*sig[role][GOLD];weights={TEN:1-gold,**({GOLD:gold} if gold>0 else {})}
  else:
   fixed={'fixed':{TEN:.9,**{c:.1/3 for c in COMMODITIES}},'ten':{TEN:1.}}
   if role not in fixed and refresh:pick=sorted(sig[role],key=lambda c:(-sig[role][c],c))[0];weights={pick:.1,TEN:.9}
  if role in fixed:active=fixed[role];refresh=False
  else:active=weights
  for c,w in active.items():raw[ix[c]]=w
  if refresh:adopted=date;metadata=meta.copy()
  target,factor,ceiling=risk_cap(b,raw,risk.cov().to_numpy(float));out.loc[date]=target;pending=False;selection='|'.join(sorted(c for c,w in active.items() if w>ZERO));row.update(selected=selection,selection_updated=bool(refresh),raw_estimation_date=str(adopted.date()) if adopted is not None else None,adopted_estimation_metadata=json.dumps(metadata,sort_keys=True,default=str),raw_weights=json.dumps(active,sort_keys=True),raw_vs_base_l1=float(abs(raw-b).sum()),risk_scale=factor,base_variance=ceiling,final_variance=float(target@risk.cov().to_numpy(float)@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),pending_selection=False);rows.append(row)
 return out,pd.DataFrame(rows)

def make_panels(prepared,config,workspace):
 p=quote_panels(pd.read_parquet(verify_ref(config['quote_ref'],workspace)))
 for c in prepared['adapter'].quotes['open'].columns:
  op=prepared['adapter'].quotes['open'][c];cl=prepared['adapter'].quotes['close'][c];vo=prepared['adapter'].quotes['volume'][c]
  if c not in p['eligible']:p['eligible'][c]=np.isfinite(op)&op.gt(0)&np.isfinite(cl)&cl.gt(0)&np.isfinite(vo)&vo.gt(0)
  for n,v in [('open',op),('close',cl),('volume',vo)]:
   if c not in p[n]:p[n][c]=v
 for key in ('shibor','shares'):p[key]=source_frame(pd.read_parquet(verify_ref(config[key+'_ref'],workspace)))
 return p

def prepare(request):
 x=aer_actual.prepare(request);c=request['config'];p=make_panels(x,c,request['workspace'])
 def panel(k):
  z=pd.read_parquet(verify_ref(c[k],request['workspace']));z=z.set_index('trade_date') if 'trade_date' in z else z;z.index=pd.to_datetime(z.index);return z
 t,r=generate(x['targets'],panel('risk_returns_ref'),panel('observed_ref'),c['kind'],c['role'],p);ready=r.loc[r.risk_ready,'formation_date'];require(len(ready)>0,'no source-ready signal');a=REQUIRED[c['kind']][c['role']];x.update(targets=t,details={'decisions':x['sessions'],'receipt':r,'implementation':{'version':2,'signal_start':str(pd.Timestamp(ready.iloc[0]).date()),'required_instruments':list(a),'participation':a}});return x