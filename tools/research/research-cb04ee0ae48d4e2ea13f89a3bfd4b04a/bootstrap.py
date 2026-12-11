from pathlib import Path
import json, shutil
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json, Snapshot, read_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-cb04ee0ae48d4e2ea13f89a3bfd4b04a'
ART=ROOT/'artifacts/research-sessions'/RUN; OUT=ART/'restored-originals';OUT.mkdir(parents=True,exist_ok=True)
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=CentralStore()
with session.session_scope(l) as timer,timer.stage('source_inventory'):
 m=l.mandate(l.status()['state']);write_json(ART/'contract.json',m)
 assert m['execution']['initial_cash']==50000 and len(m['constraints']['assets'])==44
 objects={'return-library44.parquet':'cb019d30cf9a8582987b08d3a7ee0308627c4af072757441b9a8cd492b91bfac','observed-components44.parquet':'1ada2502dd0071ae730f3b787c806c43369646c3720de207fd7dc16e583edb9b','quote-panel.parquet':'6d006e646eaf6f6740b8bf6e059a33c1d8c43332e4bcf0dc4e8389438c36d5fc','etf-basic.parquet':'f39c63db4600debbe25dd4d8f9b1859efdf32715d34510226bca58e2d21226ff'}
 resolved=s.resolve_many(objects.values())
 for name,sha in objects.items():
  dest=OUT/name;shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha
 r=pd.read_parquet(OUT/'return-library44.parquet').set_index('trade_date').loc['2021-07-01':'2023-12-29'];o=pd.read_parquet(OUT/'observed-components44.parquet').set_index('trade_date').loc['2021-07-01':'2023-12-29']
 basic=pd.read_parquet(OUT/'etf-basic.parquet')
 with Snapshot.reuse_scope():
  snapshot=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']);q=snapshot.table('etf_quotes')
 q=q[q.trade_date.between('2021-07-01','2023-12-29')];q.to_parquet(OUT/'snapshot-etf-quotes.parquet',index=False)
 rows={}
 for c in m['constraints']['assets']:
  v=q[q.ts_code==c];idrow=basic[basic.ts_code==c]
  rows[c]={'rows':len(v),'eligible':int(v.eligible.sum()) if len(v) else 0,'missing_returns':int(r[c].isna().sum()),'observed':int(o[c].fillna(False).sum()),'identity':idrow[['cname','index_name']].to_dict('records'),'columns':list(v.columns) if len(v) else []}
 write_json(ART/'full-source-inventory.json',{'contract_assets':44,'sessions':len(r),'assets':rows,'quote_ref':session.reference(OUT/'snapshot-etf-quotes.parquet'),'source_objects':objects,'candidate_targets_or_returns_computed':False,'pit_first_publication_certified':False,'opening_depth_certified':False})
 print(json.dumps({'base':m['benchmarks']['deployed']['strategy_id'],'criteria':m['criteria'],'constraints':m['constraints'],'execution':m['execution'],'source_rows':rows},ensure_ascii=False))