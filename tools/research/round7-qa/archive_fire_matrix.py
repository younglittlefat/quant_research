"""Archive the final independent QA without duplicating FIRE account bundles."""
from pathlib import Path
from datetime import datetime,timezone
import shutil
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash

root=Path(__file__).resolve().parents[3]
art=root/'artifacts/round7-qa/fire-matrix-audit'
report=root/'reports/round7-qa/fire-matrix-audit.md'
receipt=root/'reports/round7-qa/fire-matrix-audit-archive.json'
assert not receipt.exists(),'Keep previously published supplement immutable.'
proof=read_json(art/'final-verification.json')
assert all(proof['checks'].values()) and proof['matrix_accounts']==proof['matrix_economic_reviews']==1560
for path in [root/'tools/research/round7-qa/verify_fire_matrix.py',
             root/'tools/research/round7-qa/archive_fire_matrix.py',report]:
    shutil.copyfile(path,art/path.name)
store=CentralStore()
external={ref['sha256'] for ref in proof['evidence_refs']+proof['all_public_evidence_refs']}
store.resolve_many(sorted(external))
bundle=store.freeze_tree(art)
restored=Path('D:/bt_shared_data/quant_research/round7-qa-matrix-readback')/bundle['sha256'][:16]
readback=store.restore_tree(bundle['sha256'],restored)
manifest=read_json(store.resolve(bundle['sha256']))
assert all(file_hash(restored/name)==value['sha256'] for name,value in manifest['files'].items())
old={'archive.json':'30215381a70d63f37c4952e6c01cbdca9c812dd6a31bbc7fb24265458c912579',
     'fire-screen-audit-archive.json':'7e45101f25c7ed73510d4cef04f3e377df908070e8da84111876f198de1ec59b'}
assert all(file_hash(root/'reports/round7-qa'/name)==digest for name,digest in old.items())
body={'run_id':'round7-qa-fire-matrix','lane':'cross_lane','observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
      'scope':'Final read-only inspection of1560 existing FIRE matrix accounts; no replay or real lane mutation.',
      'archive':bundle,'readback':readback,'existing_external_objects_verified':len(external),
      'checks':proof['checks'],'accounts_replayed':0,'matrix_accounts':1560,'matrix_economic_reviews':1560,
      'reused_screen_accounts':proof['reused_screen_accounts'],'progress':proof['progress'],
      'previous_archive_sha256':old,
      'documents':[{'title':'FIRE Round7 正式矩阵独立验收','purpose':'Verify complete fixed Top10 matrix and accurately retain outstanding reference blockers.',
                    'lane':'bank_fire_cashflow','run_id':'round7-qa-fire-matrix','path':'reports/round7-qa/fire-matrix-audit.md',
                    'sha256':file_hash(report),'status':'historical',
                    'retention_reason':'Final numeric and review verification does not erase original reference failures or imply replacement qualification.'}]}
revision=store.put('operational_review','cross_lane/round7-qa-fire-matrix',body)
assert store.get('operational_review','cross_lane/round7-qa-fire-matrix',revision)==(body,revision)
write_json(receipt,{**body,'record_key':'cross_lane/round7-qa-fire-matrix','revision':revision})
obj=store.stage_object(receipt);store.register_objects([obj])
assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
print({'revision':revision,'bundle':bundle['sha256'],'files':readback['files'],
       'external_objects':len(external),'receipt_sha256':obj['sha256']},flush=True)
