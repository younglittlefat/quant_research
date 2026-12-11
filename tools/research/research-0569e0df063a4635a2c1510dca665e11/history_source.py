from pathlib import Path
import shutil
import json
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash, Snapshot
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
R=Path(__file__).resolve().parents[3]; RUN='research-0569e0df063a4635a2c1510dca665e11'; A=R/'artifacts/research-sessions'/RUN; L='financial_sector_tactical_allocation'
l=MySQLResearchLedger(L,workspace=R); s=l.store
with session.session_scope(l) as timer,timer.stage('precise_history_and_source_readback'):
 queries=['residual_variance','downside_impact_asymmetry','roe profitability level','positive return frequency trend','dividend persistence']
 for i,q in enumerate(queries,1):
  result={'query':q,'legacy':s.legacy_search(query=q,lane=L,limit=15),'documents':s.search_documents(query=q,lane=L,limit=20)}
  write_json(A/'history'/('search-'+str(i)+'.json'),result)
 h=read_json(A/'history.json'); refs=[]
 def visit(x):
  if isinstance(x,dict):
   if set(('path','sha256'))<=set(x): refs.append(x)
   else:
    for v in x.values():visit(v)
  elif isinstance(x,list):
   for v in x:visit(v)
 visit(h['previous_completed_task'])
 seen=set(); original=[]
 for r in refs:
  if r['sha256'] in seen:continue
  seen.add(r['sha256']); source=s.resolve(r['sha256']); target=A/'history/originals'/(r['sha256']+Path(r['path']).suffix)
  target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
  assert file_hash(target)==r['sha256']; original.append({'original':r,'readback':session.reference(target)})
 write_json(A/'history/originals-readback.json',original)
 snap=Snapshot(Path('D:/git/quant-research/artifacts/research-inputs/round5/fsta'))
 out={}
 for name in ['raw_daily','daily_basic','financial_indicator','base_targets']:
  t=snap.table(name);out[name]={'rows':len(t),'columns':list(t.columns)}
  if name=='financial_indicator':
   for c in ['ann_date','end_date']:t[c]=pd.to_datetime(t[c],format='%Y%m%d',errors='coerce')
   annual=t[t.end_date.dt.month.eq(12)&t.end_date.dt.day.eq(31)]
   out[name].update(annual_rows=len(annual),roe_finite=int(pd.to_numeric(annual.roe,errors='coerce').notna().sum()),start=str(annual.end_date.min()),end=str(annual.end_date.max()),ann_missing=int(annual.ann_date.isna().sum()),roe_unit='percentage points; cross-sectional ranks invariant to percent scaling')
  if name in ['raw_daily','daily_basic']:
   t.trade_date=pd.to_datetime(t.trade_date)
   out[name].update(start=str(t.trade_date.min()),end=str(t.trade_date.max()),per_asset_rows=t.groupby('ts_code').size().describe().to_dict())
 write_json(A/'input-availability.json',out)
 print(json.dumps({'original_refs_readback':len(original),'inputs':out},ensure_ascii=False))
