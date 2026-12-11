"""AER252 five economic questions; native engine and scientific criteria unchanged."""
import json
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
from quant_research.core.admission import DecisionClock
CN,TEN,MID,BROAD,RED,STEEL,MED='159919.SZ','511260.SH','159922.SZ','510300.SH','510880.SH','515210.SH','512170.SH'
DOM=(BROAD,'510500.SH','512100.SH',RED,'515000.SH')
KINDS=('base_domestic_temporal_mix','index_pbpe_change','margin_short_composition','pmi_month_change','sameindex_share_turnover')
SOURCE_CODES={KINDS[0]:(*DOM,TEN),KINDS[1]:(CN,MID,TEN),KINDS[2]:(CN,RED,TEN),KINDS[3]:(STEEL,MED,TEN),KINDS[4]:(CN,BROAD,TEN)}
FOCUS={KINDS[0]:DOM,KINDS[1]:(CN,MID),KINDS[2]:(CN,RED),KINDS[3]:(STEEL,MED),KINDS[4]:(CN,BROAD)}
ROLES={KINDS[0]:('information','matched','compress','equal','fixed_cn','ten'),KINDS[1]:('information','matched','pb_only','fixed','cn','mid','ten'),KINDS[2]:('information','matched','short_only','fixed','cn','red','ten'),KINDS[3]:('information','matched','fixed','steel','med','ten'),KINDS[4]:('information','matched','size_only','fixed','cn','broad','ten')}
STATIC={KINDS[0]:('fixed_cn','ten'),KINDS[1]:('fixed','cn','mid','ten'),KINDS[2]:('fixed','cn','red','ten'),KINDS[3]:('fixed','steel','med','ten'),KINDS[4]:('fixed','cn','broad','ten')}
DYNAMIC={KINDS[0]:('information','compress','equal'),KINDS[1]:('information','matched','pb_only'),KINDS[2]:('information','matched','short_only'),KINDS[3]:('information','matched'),KINDS[4]:('information','matched','size_only')}
REQUIRED={k:{r:{} for r in ROLES[k]} for k in KINDS}
for k in KINDS:REQUIRED[k]['ten']={TEN:'holding'}
REQUIRED[KINDS[0]]['fixed_cn']={BROAD:'holding'}
for k in KINDS[1:]:
 REQUIRED[k]['fixed']={c:'holding' for c in FOCUS[k]}
 for r,c in [('cn',CN),('mid',MID),('red',RED),('steel',STEEL),('med',MED),('broad',BROAD)]:
  if r in ROLES[k]:REQUIRED[k][r]={c:'holding'}
CLOCK=DecisionClock();TINY=1e-28;ZERO=1e-12

def risk_cap(base,raw,cov):
 ceiling=max(0.,float(base@cov@base));v=max(0.,float(raw@cov@raw));f=min(1.,np.sqrt(ceiling/v)) if v>TINY else 0.;target=raw*f
 require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1+1e-10 and float(target@cov@target)<=ceiling+ZERO,'full44 Base cap broken')
 return target,float(f),ceiling

def quote_panels(q):
 q=q.copy();q.trade_date=pd.to_datetime(q.trade_date)
 return {n:q.pivot(index='trade_date',columns='ts_code',values=c).sort_index() for n,c in [('eligible','eligible'),('open','raw_open'),('close','raw_close'),('pre_close','raw_pre_close'),('volume','raw_volume'),('amount','raw_amount')]}

def source_frame(x):
 x=x.copy();x.available_at=CLOCK.publications(x.available_at)
 if 'trade_date' in x:x.trade_date=pd.to_datetime(x.trade_date).dt.normalize();return x.sort_values(['trade_date','available_at'])
 x.release_at=CLOCK.publications(x.release_at);return x.sort_values(['month','available_at'])

def known(x,date,code=None):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];z=x.loc[x.available_at.le(cutoff)&x.trade_date.le(date)]
 if code is not None:z=z.loc[z.ts_code.eq(code)]
 return z.sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last')

def fresh(row,date,days=10):
 cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0]
 return 0<=(date-row.trade_date).days<=days and 0<=(cutoff-row.available_at).total_seconds()<=days*86400

def source_signal(kind,date,panels):
 if kind==KINDS[0]:return True,{},{}
 if kind==KINDS[1]:
  scores={r:{} for r in ('information','matched','pb_only')};stat={}
  frames={i:known(panels['valuation'],date,i).set_index('trade_date') for i in ('000300.SH','000905.SH')};ds=frames['000300.SH'].index.intersection(frames['000905.SH'].index).sort_values()[-21:]
  if len(ds)!=21:return False,{}, {'source_reason':'valuation_common21_dates'}
  for c,index in ((CN,'000300.SH'),(MID,'000905.SH')):
   z=frames[index].loc[ds].reset_index()
   if len(z)!=21 or not fresh(z.iloc[-1],date) or not np.isfinite(z[['pe_ttm','pb']]).all().all() or not z[['pe_ttm','pb']].gt(0).all().all():return False,{}, {'source_reason':'valuation21_positive_finite_age10'}
   pe=np.log(float(z.pe_ttm.iloc[-1])/float(z.pe_ttm.iloc[0]));pb=np.log(float(z.pb.iloc[-1])/float(z.pb.iloc[0]));scores['information'][c]=pb-pe;scores['matched'][c]=-pe;scores['pb_only'][c]=pb;stat[c]={'first_underlying':str(z.trade_date.iloc[0].date()),'last_underlying':str(z.trade_date.iloc[-1].date()),'available_at':str(z.available_at.iloc[-1]),'pe_log_change':pe,'pb_log_change':pb}
  return True,scores,{'scores':json.dumps(scores,sort_keys=True),'source_statistics':json.dumps(stat,sort_keys=True),'source_available_at':json.dumps({c:s['available_at'] for c,s in stat.items()},sort_keys=True)}
 if kind==KINDS[2]:
  z=known(panels['margin'],date).tail(21)
  if len(z)!=21 or not fresh(z.iloc[-1],date) or not np.isfinite(z[['rzye','rqye','rzmre','rzche']]).all().all() or not z.rzye.gt(0).all() or not z.rqye.ge(0).all():return False,{}, {'source_reason':'margin21_finite_age10'}
  q=z.rqye/(z.rzye+z.rqye);dq=float(q.iloc[-1]-q.iloc[0]);short=float(z.rqye.iloc[-1]-z.rqye.iloc[0]);net=float((z.rzmre-z.rzche).iloc[-20:].sum()/z.rzye.iloc[-1]);picks={'information':RED if dq>0 else CN,'matched':CN if net>0 else RED,'short_only':RED if short>0 else CN}
  return True,{r:{c:float(c==pick) for c in (CN,RED)} for r,pick in picks.items()},{'composition_change':dq,'short_balance_change':short,'net_finance20_fraction':net,'source_first_underlying':str(z.trade_date.iloc[0].date()),'source_last_underlying':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1])}
 if kind==KINDS[3]:
  cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];z=panels['pmi_initial'].loc[panels['pmi_initial'].available_at.le(cutoff)].sort_values(['month','available_at']).drop_duplicates('month',keep='first').tail(2);months=[pd.Period(str(x),freq='M') for x in z.month]
  if len(z)!=2 or months[-1].ordinal-months[-2].ordinal!=1 or not np.isfinite(z.pmi).all() or not z.release_at.le(z.available_at).all() or not 0<=(cutoff-z.available_at.iloc[-1]).total_seconds()<=45*86400:return False,{}, {'source_reason':'pmi_two_adjacent_first_months_age45'}
  change=float(z.pmi.iloc[-1]-z.pmi.iloc[0]);level=float(z.pmi.iloc[-1]);picks={'information':STEEL if change>0 else MED,'matched':STEEL if level>=50 else MED};month=str(z.month.iloc[-1])
  return True,{r:{c:float(c==pick) for c in (STEEL,MED)} for r,pick in picks.items()},{'source_month':month,'pmi_change_pp':change,'pmi_latest':level,'source_available_at':str(z.available_at.iloc[-1]),'source_release_at':str(z.release_at.iloc[-1])}
 zs={c:known(panels['shares'],date,c).set_index('trade_date') for c in (CN,BROAD)};ds=zs[CN].index.intersection(zs[BROAD].index)
 for c in (CN,BROAD):
  v=panels['volume'][c];ds=ds.intersection(v.index[np.isfinite(v)&v.gt(0)&v.index.to_series().le(date)])
 ds=ds.sort_values()[-20:]
 if len(ds)!=20:return False,{}, {'source_reason':'shares_volume_common20'}
 scores={r:{} for r in ('information','matched','size_only')};stats={}
 for c,z in zs.items():
  last=z.loc[ds[-1]].copy();last['trade_date']=ds[-1];s=z.loc[ds,'total_share'];v=panels['volume'].loc[ds,c]
  if not fresh(last,date) or not np.isfinite(s).all() or not s.gt(0).all():return False,{}, {'source_reason':'shares_common_age10_positive'}
  turn=float((100*v/(10000*s)).mean());scores['information'][c]=-turn;scores['matched'][c]=-float(v.mean());scores['size_only'][c]=float(s.mean());stats[c]={'turnover_fraction_mean20':turn,'volume_lots_mean20':float(v.mean()),'shares_10000_mean20':float(s.mean()),'latest_underlying':str(ds[-1].date()),'latest_available_at':str(last.available_at)}
 return True,scores,{'scores':json.dumps(scores,sort_keys=True),'source_statistics':json.dumps(stats,sort_keys=True),'source_first_underlying':str(ds[0].date()),'source_last_underlying':str(ds[-1].date()),'source_available_at':json.dumps({c:s['latest_available_at'] for c,s in stats.items()},sort_keys=True)}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);ix={c:i for i,c in enumerate(cols)};origin=None;pending=False;weights=None;adopted_date=None;adopted_metadata={};last_month=None;rows=[];panels=panels or {}
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all();ready=bool(ready and panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False).iloc[0].all());sig={};meta={};reason='risk_observation_or_formation_eligibility';reset=origin is not None and (pos-origin)%20==0
  if ready:ready,sig,meta=source_signal(kind,date,panels);reason=meta.get('source_reason','source_missing')
  if kind==KINDS[3]:reset=ready and last_month!=meta.get('source_month')
  row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin,**meta}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=reason,pending_selection=pending,selection_updated=False);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  cov=risk.cov().to_numpy(float);raw=b*0.;refresh=weights is None or reset or pending
  if kind==KINDS[0]:
   raw=b.copy();budget=float(b[[ix[c] for c in DOM]].sum());window=base.iloc[max(0,pos-19):pos+1].loc[:,DOM];budgets=window.sum(axis=1);positive=window.loc[budgets.gt(0)].div(budgets.loc[budgets.gt(0)],axis=0)
   if role in ('information','compress','equal') and budget>0:
    raw[[ix[c] for c in DOM]]=0.;parts=positive.mean().reindex(DOM).to_numpy(float) if role=='information' else np.array([float(c==BROAD) for c in DOM]) if role=='compress' else np.ones(5)/5
    for c,w in zip(DOM,parts):raw[ix[c]]=budget*w
   elif role in ('fixed_cn','ten'):raw=b*0.;raw[ix[BROAD if role=='fixed_cn' else TEN]]=1.
   row.update(domestic_budget=budget,domestic_positive_base_observations=len(positive),raw_vs_base_l1=float(abs(raw-b).sum()));refresh=True
  else:
   assets=FOCUS[kind];fixed={'ten':{TEN:1.},'cn':{CN:1.},'mid':{MID:1.},'red':{RED:1.},'steel':{STEEL:1.},'med':{MED:1.},'broad':{BROAD:1.},'fixed':{c:.5 for c in assets}}
   if role in fixed:
    for c,w in fixed[role].items():raw[ix[c]]=w
    refresh=False
   else:
    if refresh:
     pick=sorted(sig[role],key=lambda c:(-sig[role][c],c))[0];weights={c:float(c==pick) for c in assets}
    for c,w in weights.items():raw[ix[c]]=w
  if refresh:adopted_date=date;adopted_metadata=meta.copy()
  row.update(raw_estimation_date=str(adopted_date.date()) if adopted_date is not None else None,fresh_estimation_only=not refresh,adopted_estimation_metadata=json.dumps(adopted_metadata,sort_keys=True,default=str))
  target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;pending=False
  if kind==KINDS[3]:last_month=meta['source_month']
  selection=tuple(sorted(cols[j] for j in np.flatnonzero(raw>ZERO)));row.update(selected='|'.join(selection),selection_updated=bool(refresh),risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),raw_weights=json.dumps({cols[j]:float(raw[j]) for j in np.flatnonzero(raw>ZERO)},sort_keys=True),pending_selection=False);rows.append(row)
 return out,pd.DataFrame(rows)

def make_panels(prepared,config,workspace):
 panels=quote_panels(pd.read_parquet(verify_ref(config['quote_ref'],workspace)))
 for c in prepared['adapter'].quotes['open'].columns:
  op=prepared['adapter'].quotes['open'][c];cl=prepared['adapter'].quotes['close'][c];vo=prepared['adapter'].quotes['volume'][c];pc=prepared['adapter'].quotes['pre_close'][c]
  if c not in panels['eligible']:panels['eligible'][c]=np.isfinite(op)&op.gt(0)&np.isfinite(cl)&cl.gt(0)&np.isfinite(vo)&vo.gt(0)
  for name,v in [('open',op),('close',cl),('pre_close',pc),('volume',vo)]:
   if c not in panels[name]:panels[name][c]=v
 for k in ('valuation','margin','pmi_initial','shares'):panels[k]=source_frame(pd.read_parquet(verify_ref(config[k+'_ref'],workspace)))
 return panels

def prepare(request):
 x=aer_actual.prepare(request);c=request['config'];panels=make_panels(x,c,request['workspace'])
 def panel(k):
  z=pd.read_parquet(verify_ref(c[k],request['workspace']));z=z.set_index('trade_date') if 'trade_date' in z else z;z.index=pd.to_datetime(z.index);return z
 t,r=generate(x['targets'],panel('risk_returns_ref'),panel('observed_ref'),c['kind'],c['role'],panels);ready=r.loc[r.risk_ready,'formation_date'];require(len(ready)>0,'no source ready signal');participation=REQUIRED[c['kind']][c['role']];x.update(targets=t,details={'decisions':x['sessions'],'receipt':r,'implementation':{'version':2,'signal_start':str(pd.Timestamp(ready.iloc[0]).date()),'required_instruments':list(participation),'participation':participation}});return x
