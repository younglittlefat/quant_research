"""Archive the bounded QA evidence and verify recovery outside its worktree."""
from pathlib import Path
from datetime import datetime,timezone
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session

root=Path(__file__).resolve().parents[3]
art=root/'artifacts/round7-qa';reports=root/'reports/round7-qa'
receipt=reports/'archive.json'
assert not receipt.exists(),'A published QA receipt must not be overwritten.'
source_names=['src/quant_research/continuity/reference_delivery.py','tests/test_reference_delivery.py',
              'tests/test_round_delivery.py','tests/test_continuity.py','examples/continuous_provider.py',
              'tools/research/round7-qa/live_qa.py','tools/research/round7-qa/real_read_only.py','tools/research/round7-qa/archive.py']
for name in source_names:
    target=art/'source-snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(root/name,target)
store=CentralStore();artifact_bundle=store.freeze_tree(art);report_bundle=store.freeze_tree(reports)
readback=Path('D:/bt_shared_data/quant_research/round7-qa-readback')/artifact_bundle['sha256'][:16]
restored=[]
for label,bundle in [('artifacts',artifact_bundle),('reports',report_bundle)]:
    target=readback/label;out=store.restore_tree(bundle['sha256'],target)
    manifest=read_json(store.resolve(bundle['sha256']))
    assert all(file_hash(target/name)==row['sha256'] for name,row in manifest['files'].items())
    restored.append({'kind':label,'files':out['files'],'root':str(target),'sha256':bundle['sha256']})
live=read_json(art/'live-qa.json');readonly=read_json(art/'real-fire-read-only.json')
body={'run_id':'round7-qa','lane':'cross_lane','scope':'Independent public completion QA; synthetic real NAS/MySQL fixture plus read-only actual FIRE verification.',
      'observed_at_utc':datetime.now(timezone.utc).isoformat(),'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
      'flow_identity':session.flow_identity(),'artifact_bundle':artifact_bundle,'report_bundle':report_bundle,'readback':restored,
      'checks':live['checks'],'fixture_id':live['fixture_id'],'real_fire_progress':{k:readonly['observed'][k] for k in ['N','M','R','research_ready','reference_matrix_ready','ready']},
      'distinct_related_tests':15,'last_affected_tests_rechecked':4,'account_replay_for_references':0,'production_changes':0,
      'documents':[{'title':'Round7 独立公共流程验收','purpose':'实际缺陷、局部修复、真实存储验收与恢复证据',
                    'lane':None,'run_id':'round7-qa','path':'reports/round7-qa/README.md','sha256':file_hash(reports/'README.md'),
                    'status':'historical','retention_reason':'Retain verified public workflow and its limits; final FIRE matrix remains independently lane-owned.'}]}
revision=store.put('operational_review','cross_lane/round7-qa',body)
assert store.get('operational_review','cross_lane/round7-qa',revision)==(body,revision)
write_json(receipt,{**body,'record_key':'cross_lane/round7-qa','revision':revision})
obj=store.stage_object(receipt);store.register_objects([obj]);assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
print({'revision':revision,'artifact_bundle':artifact_bundle['sha256'],'report_bundle':report_bundle['sha256'],'receipt_sha256':obj['sha256'],'readback':restored})
