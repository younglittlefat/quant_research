from common import *
import json,numpy as np,pandas as pd
from quant_research.adapters.storage import Snapshot
from quant_research.core.admission import DecisionClock
from quant_research.lanes import aer_actual
l=MySQLResearchLedger(LANE,workspace=ROOT);clock=DecisionClock()
with session.session_scope(l) as timer,timer.stage('exact_new_source_fields_before_draft'):
 m=read_json(ART/'contract.json');snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']);q=pd.read_parquet(ART/'restored-originals/snapshot-etf-quotes.parquet');b,br=aer_actual.load_prefixes(m['benchmarks']['deployed']['config'],ROOT);b=b.loc['2021-07-01':'2023-12-29'];br=br.loc[br.formation_date.isin(b.index)].set_index('formation_date');bp=snap.table('base_quotes');merged=pd.concat([bp[['trade_date','ts_code','open','close','pre_close','volume']].rename(columns={k:'raw_'+k for k in ('open','close','pre_close','volume')}),q.loc[~q.ts_code.isin(bp.ts_code.unique())]],ignore_index=True)
 codes=('510300.SH','511260.SH','518880.SH','512800.SH','512200.SH','159980.SZ','512400.SH','159919.SZ');rows={}
 for c in codes:
  x=merged.loc[merged.ts_code.eq(c)&merged.trade_date.between('2021-07-01','2023-12-29')];rows[c]={'rows':len(x),'nonpositive_or_missing':{f:int((~np.isfinite(x[f])|x[f].le(0)).sum()) for f in ('raw_open','raw_close','raw_pre_close','raw_volume')},'lot_min':float(x.raw_open.min()*100),'lot_max':float(x.raw_open.max()*100)}
 sh=snap.table('shibor').copy();sh.available_at=clock.publications(sh.available_at);valid=[]
 for d in b.index:
  z=sh.loc[sh.available_at.le(clock.at(pd.DatetimeIndex([d]))[0])&sh.trade_date.le(d)].sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last').tail(1)
  valid.append({'date':str(d.date()),'valid':bool(len(z) and np.isfinite(z[['rate_on','rate_3m']].to_numpy()).all() and (d-z.trade_date.iloc[0]).days<=7),'latest_trade_date':str(z.trade_date.iloc[0].date()) if len(z) else None,'available_at':str(z.available_at.iloc[0]) if len(z) else None})
 rawpath=Path(m['benchmarks']['deployed']['config']['decisions_ref']['path']);original=[json.loads(z) for z in rawpath.read_text(encoding='utf8').splitlines()];pairrows=[]
 for r in original:
  if r['as_of_date']< '2021-07-01' or r['as_of_date']>'2023-12-29':continue
  md=r['decision']['metadata'];weights=r['decision']['target_weights'];choices=[]
  for label in ('latest_rebalance_event','latest_trace'):
   z=md.get(label,{})
   if z.get('broad_target') and z.get('reference_target') and set(weights)<=set((z['broad_target'],z['reference_target'])):choices.append((label,z['broad_target'],z['reference_target']))
  pairrows.append({'date':r['as_of_date'],'score':md['model_score'],'score_date':md['model_score_date'],'pair_candidates':choices,'weights':weights})
 write_json(ART/'pair-source-metadata.json',pairrows)
 out={'source_references':{'shibor':ref(snap.root/snap.manifest['entries']['shibor']['file']),'original_decisions':m['benchmarks']['deployed']['config']['decisions_ref']},'cohort_sessions':609,'used_quote_fields':rows,'shibor_latest_legal_days':sum(v['valid'] for v in valid),'shibor_audit':valid,'pair_covered_days':sum(bool(r['pair_candidates']) for r in pairrows),'event_trace_difference_days':sum(len(r['pair_candidates'])==2 and r['pair_candidates'][0][1:]!=r['pair_candidates'][1][1:] for r in pairrows),'limitations':'candidate targets/returns not computed; full44 observed/risk and original native permission retained; etf_quotes42 is not all adapter prices; retained vintages and opening depth not certified'}
 write_json(ART/'draft-source-capability.json',out);print(json.dumps({k:v for k,v in out.items() if k!='shibor_audit'},ensure_ascii=False))
