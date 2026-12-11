"""AER247 separately frozen replacements after original zero-difference probes."""
import numpy as np,pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
CN,RED,TEN,US,SHORT='159919.SZ','510880.SH','511260.SH','513500.SH','511010.SH'
SECTORS=('512480.SH','512880.SH','512800.SH','512660.SH','159928.SZ','512170.SH')
COMMODITIES=('159980.SZ','159981.SZ','159985.SZ')
KINDS=('commodity_absolute_trend','commodity_pressure_duration')
ROLES={k:('information','matched','fixed','local') for k in KINDS}
SOURCE_CODES={KINDS[0]:(TEN,*COMMODITIES),KINDS[1]:(SHORT,TEN,*COMMODITIES[:2])}
REQUIRED={KINDS[0]:{'information':{TEN:'holding'},'matched':{TEN:'holding',**{c:'holding' for c in COMMODITIES}},'fixed':{TEN:'holding'},'local':{c:'holding' for c in COMMODITIES}},KINDS[1]:{'information':{SHORT:'new_trade',TEN:'new_trade'},'matched':{SHORT:'new_trade',TEN:'new_trade'},'fixed':{TEN:'holding'},'local':{SHORT:'holding',TEN:'holding'}}}

def quote_panels(q):
 q=q.copy();q.trade_date=pd.to_datetime(q.trade_date);return {'eligible':q.pivot(index='trade_date',columns='ts_code',values='eligible').sort_index()}
def risk_cap(b,raw,cov):
 ceiling=max(0.,float(b@cov@b));variance=max(0.,float(raw@cov@raw));factor=min(1.,np.sqrt(ceiling/variance)) if variance>1e-28 else 0.;target=raw*factor
 require(np.isfinite(target).all() and target.min()>=-1e-12 and target.sum()<=1.+1e-10 and float(target@cov@target)<=ceiling+1e-12,'full44 risk/gross residual failed');return target,factor,ceiling

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown replacement kind/role');cols=list(base.columns);index={c:cols.index(c) for c in SOURCE_CODES[kind]};out=base*0.;rows=[];origin=None;selection=();pending=False
 for position,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);mask=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).astype(bool);elig=panels['eligible'].reindex(index=[date],columns=list(SOURCE_CODES[kind])).fillna(False).astype(bool)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and mask.all().all() and bool(elig.iloc[0].all()) and (risk[list(SOURCE_CODES[kind])].to_numpy()>-1.).all();reset=origin is not None and (position-origin)%20==0
  row={'formation_date':date,'kind':kind,'role':role,'risk_ready':bool(ready),'base_fallback':not ready,'scheduled_reset':reset,'origin_position':origin,'selected':'fallback','preserved_selection':str(selection)}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row['pending_selection']=pending;rows.append(row);continue
  first=origin is None
  if first:origin=position;row['origin_position']=origin
  updated=first or reset or pending
  if updated:
   scores=np.log1p(risk[list(SOURCE_CODES[kind])]).sum();row['scores']=str(scores.to_dict())
   if kind==KINDS[0]:selection=tuple(c for c in COMMODITIES if scores[c]>0.) if role=='information' else tuple(COMMODITIES) if role in ('matched','local') else ()
   else:
    stress=bool(scores[TEN]<0.);commodity=bool(scores[COMMODITIES[0]]>0. and scores[COMMODITIES[1]]>0.);selection=(SHORT,) if role=='information' and stress and commodity or role=='matched' and stress else (TEN,)
    if role=='local':selection=(SHORT,TEN)
    row.update(long_bond_loss=stress,industrial_positive_agreement=commodity)
   pending=False
  raw=b*0.
  if kind==KINDS[0]:
   if role=='local':
    for c in COMMODITIES:raw[index[c]]=1./3.
   elif role=='fixed' or not selection:raw[index[TEN]]=1.
   else:
    raw[index[TEN]]=.5
    for c in selection:raw[index[c]]=.5/len(selection)
  else:
   for c in selection:raw[index[c]]=1./len(selection)
  target,scale,ceiling=risk_cap(b,raw,risk.cov().to_numpy(float));out.loc[date]=target;row.update(selected='|'.join(selection) if selection else 'ten_only',selection_updated=updated,pending_selection=pending,raw_gross=float(raw.sum()),target_gross=float(target.sum()),risk_scale=scale,base_variance=ceiling,final_variance=float(target@risk.cov().to_numpy(float)@target));rows.append(row)
 return out,pd.DataFrame(rows)

def prepare(request):
 prepared=aer_actual.prepare(request);config=request['config']
 def panel(k):
  x=pd.read_parquet(verify_ref(config[k],request['workspace']));x.trade_date=pd.to_datetime(x.trade_date);return x.set_index('trade_date')
 quotes=pd.read_parquet(verify_ref(config['quote_ref'],request['workspace']));targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'],config['role'],quote_panels(quotes));ready=receipt.loc[receipt.risk_ready,'formation_date'];require(len(ready)>0,'no replacement-ready signal');required=REQUIRED[config['kind']][config['role']];prepared.update(targets=targets,details={'decisions':prepared['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':pd.Timestamp(ready.iloc[0]).date().isoformat(),'required_instruments':list(required),'participation':required}});return prepared