from common import *
import json,shutil
from quant_research.adapters.central import CentralStore
s=CentralStore();l=MySQLResearchLedger(LANE,workspace=ROOT)
paths=[ROOT/'reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-03/plan.md',ROOT/'reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-03/review.md',ROOT/'reports/research-030dcc16d5c24af19113c098cff714ab/candidates/AER238-05/plan.md',ROOT/'reports/research-1583e8987c014d4fa4baabee11314095/plan.md',ROOT/'reports/aer-ten-rounds-20261002/receipts/source-scope-513500.json',ROOT/'src/quant_research/continuity/implementation.py',ROOT/'src/quant_research/continuity/execution.py',ROOT/'tools/aer_development_evaluation.py',ROOT/'tools/aer_a12_decomposition.py']
with session.session_scope(l) as timer,timer.stage('precise_history_and_contract_scope'):
 resolved=s.resolve_many(file_hash(p) for p in paths);rows=[]
 for p in paths:
  dest=ART/'restored-originals/history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[file_hash(p)],dest);assert file_hash(dest)==file_hash(p);rows.append({'git_ref':ref(p),'restored_ref':ref(dest)})
 m=read_json(ART/'contract.json')
 req=s.resolve(m['requirements_ref']['sha256']);dest=ART/'restored-originals/mandate-requirements-original.md';shutil.copyfile(req,dest);assert file_hash(dest)==m['requirements_ref']['sha256']; print('REQUIREMENTS',dest.read_text(encoding='utf8'))
 write_json(ART/'history-supplement.json',{'originals':rows,'requirements':ref(dest),'source169_scope':'old candidate design only; common constraints max_gross1 and down-only44Cov63 ceiling','candidate_targets_or_returns_computed':False})
 print('SUPPLEMENT',json.dumps(ref(ART/'history-supplement.json')))
 for f in sorted(ART.glob('search-??.json')):
  v=read_json(f); x=v['legacy']; print('SEARCH',f.name,'legacy_truncated',x['results_truncated'],'n',len(x.get('matches',[])))
  for r in x.get('matches',[])[:3]:
   print(json.dumps({k:val for k,val in r.items() if k in ('run_id','item_id','logical_name','name','source','sha256','path','ref','evidence_ref','evidence_refs','title','mechanism','document_ref')},ensure_ascii=False)[:1400])