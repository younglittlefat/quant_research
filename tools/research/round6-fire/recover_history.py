from pathlib import Path
import json,re,shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,file_hash
root=Path(__file__).resolve().parents[3];out=root/'artifacts/round6-fire/history';s=CentralStore()
items=json.loads((out/'full-document-inventory.json').read_text())
selected=[r for r in items if r['logical_name'] and (r['logical_name'].split('/')[-1].removesuffix('.json').removesuffix('.csv').removesuffix('.md') in {'summary','strategy_contracts','research_item_contracts','window_contract','method_grid','method_results','method_summary','method_review','research_retrospective_memo','research_memory','mechanism_cards','contract_specs','deployment_base_identity'} or any(k in r['logical_name'] for k in ('window_contract','cohort','lane_study_contract','execution_contract','leader','retirement_start_grid','rolling_window_summary','start_month_grid','retrospective_method_ledger','candidate_metrics')))]
recovered=[]
for r in selected:
 target=out/'originals'/r['run_id']/(r['logical_name'].replace('/','__'))
 target.parent.mkdir(parents=True,exist_ok=True)
 try:
  if not target.exists():
   d=s.legacy_document(r['run_id'],r['logical_name'])
   if 'path' in d: shutil.copyfile(d['path'],target)
   else: target.write_text(json.dumps(d['body'],ensure_ascii=False,indent=2) if not isinstance(d['body'],str) else d['body'],encoding='utf-8')
  recovered.append({**r,'local_path':str(target.relative_to(root)),'local_sha256':file_hash(target),'status':'available'})
 except Exception as e: recovered.append({**r,'status':'unavailable','error':str(e)})
write_json(out/'recovered-index.json',recovered)
print(json.dumps({'selected':len(selected),'available':sum(r['status']=='available' for r in recovered),'unavailable':[{k:r.get(k) for k in ('run_id','logical_name','error')} for r in recovered if r['status']!='available']},ensure_ascii=False))
