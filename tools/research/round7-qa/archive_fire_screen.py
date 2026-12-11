"""Small supplement: preserve economic QA, reuse already archived FIRE accounts."""
from pathlib import Path
from datetime import datetime,timezone
import shutil
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session

root=Path(__file__).resolve().parents[3]
fire=Path('D:/git/quant-research-r7-fire')
art=root/'artifacts/round7-qa/fire-economic-audit'
receipt=root/'reports/round7-qa/fire-screen-audit-archive.json'
assert not receipt.exists(),'Keep previously published supplement immutable.'
proof=read_json(art/'screen-and-original-mapping-final.json')
corrections=read_json(art/'semantic-corrections.json')
assert corrections['all_corrections_verified']
for ref in proof['original_code_refs']:
    target=art/'source-bytes'/Path(ref['path']).name;target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ref['path'],target);assert file_hash(target)==ref['sha256']
for path in [root/'tools/research/round7-qa/verify_fire_screen.py',root/'tools/research/round7-qa/archive_fire_screen.py',
             root/'reports/round7-qa/fire-screen-audit.md',fire/'tools/research/round7-fire/hypotheses.py']:
    shutil.copyfile(path,art/path.name)
store=CentralStore()
# Resolve external account references by existing CAS identity rather than
# copying thousands of economic rows into a second artifact directory.
external={r['sha256'] for r in proof['evidence_refs']}
for ref in corrections['evidence_refs']:external.add(ref['sha256'])
source_bundle=store.freeze_tree(art)
store.resolve_many(sorted(external))
restored=Path('D:/bt_shared_data/quant_research/round7-qa-economic-readback')/source_bundle['sha256'][:16]
readback=store.restore_tree(source_bundle['sha256'],restored)
manifest=read_json(store.resolve(source_bundle['sha256']))
assert all(file_hash(restored/name)==value['sha256'] for name,value in manifest['files'].items())
body={'run_id':'round7-qa-fire-screen','lane':'cross_lane','observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
      'scope':'Read-only independent FIRE economic audit; no replay or real lane mutation.',
      'archive':source_bundle,'readback':readback,'existing_external_objects_verified':len(external),
      'checks':proof['checks'],'semantic_corrections':corrections['items'],'all_corrections_verified':True,
      'accounts_replayed':0,'screen_reviewed':49,'source_blocked_not_ranked':19,'top10_distinct':10,'old_reference_accounts_verified':252,
      'public_plan_sha256':proof['public_plan_sha256'],'complete_1560_matrix_audit':'not yet performed; matrix still running at this audit stage',
      'previous_qa_archive_unchanged':file_hash(root/'reports/round7-qa/archive.json'),
      'documents':[{'title':'FIRE Round7 独立经济复核：筛选与原参考账户','purpose':'Independent numeric and economic explanation verification, preserving corrections.',
                    'lane':'bank_fire_cashflow','run_id':'round7-qa-fire-screen','path':'reports/round7-qa/fire-screen-audit.md',
                    'sha256':file_hash(root/'reports/round7-qa/fire-screen-audit.md'),'status':'historical',
                    'retention_reason':'Keep proven numeric conclusions and corrected economic claims separate from final matrix completion.'}]}
revision=store.put('operational_review','cross_lane/round7-qa-fire-screen',body)
assert store.get('operational_review','cross_lane/round7-qa-fire-screen',revision)==(body,revision)
write_json(receipt,{**body,'record_key':'cross_lane/round7-qa-fire-screen','revision':revision})
obj=store.stage_object(receipt);store.register_objects([obj]);assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
print({'revision':revision,'bundle':source_bundle['sha256'],'files':readback['files'],'external_objects':len(external),'receipt_sha256':obj['sha256']})
