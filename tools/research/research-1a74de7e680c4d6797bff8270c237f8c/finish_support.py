from pathlib import Path
import json
from quant_research.adapters.storage import file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
root=Path.cwd().resolve();run='research-1a74de7e680c4d6797bff8270c237f8c';art=root/'artifacts/research-sessions'/run;report=root/'reports'/run
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=root)
source=art/'support-archive-repair';destination=art/'independent-readback/support-repair'
assert source.exists() and not destination.exists()
with session.session_scope(l) as timer,timer.stage('support_archive_recovery'):
 bundle=l.store.freeze_tree(source)
 restored=l.store.restore_tree(bundle['sha256'],destination)
 members=read_json(l.store.resolve(bundle['sha256']))['files']
 assert all(file_hash(destination/name)==item['sha256'] for name,item in members.items())
 dependencies={}
 def visit(v):
  if isinstance(v,dict):
   if isinstance(v.get('path'),str) and isinstance(v.get('sha256'),str):
    p=Path(v['path'])
    if p.is_file():
     assert file_hash(p)==v['sha256']
     dependencies[(str(p),v['sha256'])]=v
   for child in v.values():visit(child)
  elif isinstance(v,list):
   for child in v:visit(child)
 visit(read_json(art/'source-check.json'))
 for d in read_json(art/'active-designs.json')['definitions']:
  folder=art/'candidates'/d['item_id']
  visit(read_json(folder/'registered-plan.json'))
  visit(read_json(folder/'providers-final.json'))
 objects=[l.store.stage_object(Path(v['path']),v['sha256']) for v in dependencies.values()]
 l.store.register_objects(objects)
 l.store.resolve_many(v['sha256'] for v in dependencies.values())
 write_json(report/'receipts/support-archive.json',{'bundle':bundle,'readback':restored,'files':len(read_json(source/'path-map.json')),'frozen_dependencies_verified':list(dependencies.values()),'recovery':'Used existing second support bundle and new readback destination after two retained support-script failures; no strategy replay. Newly added recovery report/script also enter central closeout archive.','scope':'All source/selection/plan inputs, previous-run originals, representative artifacts, preview failures and human reports frozen in support bundle; candidate account bundles separate.'})
print(json.dumps({'bundle_sha256':bundle['sha256'],'files_verified':len(members),'dependencies':len(dependencies)}))