from pathlib import Path
import json,shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-988dee38fadc4c3ea13ef931ea2c4c11';A=ROOT/'artifacts/research-sessions'/RUN;R=ROOT/'reports'/RUN;l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=CentralStore()
end=session.stage_session(l,span_id='db2fd7056cd44fd1b4e83615b559c7e6');wait=session.stage_session(l,phase='waiting_direction');write_json(A/'waiting-direction-span.json',{'reading_closed':end,'waiting':wait,'returns_or_targets':False})
paths=[ROOT/'docs/adaptive-etf-tracking-cost-development.md',ROOT/'docs/adaptive-etf-continuous-information-development.md',ROOT/'docs/adaptive-etf-petroleum-current-input.md',ROOT/'docs/adaptive-etf-drought-development.md',ROOT/'reports/research-a0fb832845a44cfcad8f14e8856aaf9e/candidates/AER241-01/plan.md',ROOT/'reports/research-a0fb832845a44cfcad8f14e8856aaf9e/candidates/AER241-01/review.md']
with session.session_scope(l) as timer,timer.stage('history_supplement'):
 resolved=s.resolve_many(file_hash(p) for p in paths);refs=[]
 for p in paths:
  dst=A/'restored-originals/history'/p.relative_to(ROOT);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[file_hash(p)],dst);assert file_hash(dst)==file_hash(p);refs.append({'git_ref':session.reference(p),'restored_ref':session.reference(dst)})
 write_json(A/'history-supplement.json',{'originals':refs,'all_nas_verified':True,'target_or_return_inspected':False})
 # Inspect source eligible flags without making a target or touching return metrics.
 import pandas as pd
 q=pd.read_parquet(A/'restored-originals/snapshot-etf-quotes.parquet');rows={}
 for c in ['159981.SZ','159985.SZ']:
  v=q[q.ts_code==c];rows[c]={'ineligible_original_rows':v.loc[~v.eligible,['trade_date','raw_open','raw_close','raw_volume','raw_amount','eligible']].astype({'trade_date':str}).to_dict('records'),'permission_refs':read_json(A/'contract.json')['benchmarks']['deployed']['config']['permission_receipts']}
 write_json(A/'eligible-semantics-original.json',rows)
 print(json.dumps({'stage':wait,'history_refs':refs,'partial_source_ref':session.reference(A/'partial-source-audit.json')},ensure_ascii=False))