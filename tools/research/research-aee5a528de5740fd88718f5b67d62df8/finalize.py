"""Archive and independently reread AER224 original accounts and support evidence."""
from pathlib import Path
import json,shutil,sys
from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
LANE='adaptive_etf_rotation'
CONCLUSION=('AER224 completed five distinct capital-feasible nine-role native descriptive comparisons on the exposed 609-session 50000 CNY cohort and all five backtested candidates received economic reviews. No formal replacement, certified research Base or production change; original power, provenance, capacity and future confirmation gates remain.')

def readback():
 l=MySQLResearchLedger(LANE,workspace=ROOT);rows=[];ids=set()
 with session.session_scope(l) as timer,timer.stage('account_nas_readback'):
  for d in read_json(ART/'active-designs.json')['definitions']:
   folder=ART/'candidates'/d['item_id'];receipt=read_json(folder/'evaluation-receipt.json')
   destination=ART/'independent-readback'/d['item_id'];bundle=receipt['bundle']
   if not destination.exists():l.store.restore_tree(bundle['sha256'],destination)
   members=read_json(l.store.resolve(bundle['sha256']))['files']
   assert all(file_hash(destination/name)==item['sha256'] for name,item in members.items())
   accounts=read_json(destination/'accounts.json');restored_store=RunStore(destination/'run');checked=[]
   for key,account in accounts.items():
    tables,manifest=restored_store.load_account(account['account_id'],required=True)
    assert manifest['audit']==account['audit']
    equity=tables['daily_equity'];assert len(equity)==609
    ids.add(account['account_id'])
    checked.append({'role':key,'account_id':account['account_id'],
      'manifest_sha256':file_hash(destination/'run/accounts'/account['account_id']/'manifest.json'),
      'tables':len(tables),'sessions':len(equity)})
   assert len(checked)==9
   rows.append({'item_id':d['item_id'],'trial_id':d['trial_id'],'bundle':bundle,
     'readback_path':str(destination),'files_verified':len(members),'accounts':checked})
  progress=session.task_progress(l)
  assert progress['ready'] and progress['N']==5 and progress['M']==progress['R']==5
  write_json(REPORT/'acceptance-progress.json',progress)
  write_json(REPORT/'receipts/account-readback.json',
    {'run_id':RUN,'comparisons':rows,'role_paths':sum(len(x['accounts']) for x in rows),
     'unique_account_ids':len(ids),'mode':'NAS content bundles restored to a different directory; every member SHA and all original nine-role manifests/native account tables verified; no economic replay.'})
 print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'unique_account_ids':len(ids)},ensure_ascii=False))

def support():
 l=MySQLResearchLedger(LANE,workspace=ROOT);target=ART/'support-archive'
 assert not target.exists(),'support archive frozen once'
 paths=list(CODE.glob('*.py'))+list(CODE.glob('*.json'))+list(REPORT.rglob('*'))
 paths=[p for p in paths if p.is_file()]
 paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
 
 paths += [p for p in (ART/'history-originals').rglob('*') if p.is_file()]
 paths += [p for p in (ART/'representative').rglob('*') if p.is_file()]
 for folder in sorted((ART/'candidates').iterdir()):
  paths += [p for p in folder.iterdir() if p.is_file()]
 paths=list(dict.fromkeys(paths));mapping=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for source in paths:
   name=source.relative_to(ROOT);destination=target/name;destination.parent.mkdir(parents=True,exist_ok=True)
   shutil.copyfile(source,destination)
   mapping.append({'original_path':str(source),'bundle_member':name.as_posix(),'sha256':file_hash(source)})
  write_json(target/'path-map.json',mapping)
  bundle=l.store.freeze_tree(target)
  restored=l.store.restore_tree(bundle['sha256'],ART/'independent-readback/support')
  members=read_json(l.store.resolve(bundle['sha256']))['files']
  assert all(file_hash(ART/'independent-readback/support'/name)==item['sha256'] for name,item in members.items())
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
  visit(read_json(ART/'source-check.json'))
  for d in read_json(ART/'active-designs.json')['definitions']:
   folder=ART/'candidates'/d['item_id']
   visit(read_json(folder/'registered-plan.json'))
   visit(read_json(folder/'providers-final.json'))
  objects=[l.store.stage_object(Path(ref['path']),ref['sha256']) for ref in dependencies.values()]
  l.store.register_objects(objects)
  l.store.resolve_many(ref['sha256'] for ref in dependencies.values())
  write_json(REPORT/'receipts/support-archive.json',
   {'bundle':bundle,'readback':restored,'files':len(mapping),
    'frozen_dependencies_verified':list(dependencies.values()),
    'scope':'Code, source/selection/plan inputs, original history readbacks, representative artifacts, failure/correction notes and human reports. Native candidate accounts separately frozen/read back in each evaluation bundle.'})
 print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(dependencies)},ensure_ascii=False))

def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 refs=[session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
 refs += [session.reference(p) for p in CODE.glob('*.py')] + [session.reference(p) for p in CODE.glob('*.json')]
 refs += [session.reference(ART/name) for name in ('active-designs.json','frozen-designs.json','frozen-extension.json','source-check.json','source-units-window.json','history-readback.json','history-original-readback.json','history-final.json','legacy-extraction-readback.json')]
 metadata={p.relative_to(ROOT).as_posix():
  {'status':'historical','purpose':'AER224 research plan, economic review or correction: '+p.name,
   'retention_reason':'Frozen task evidence; original zero-difference prefilter and appended title clarification retained; production and scientific gates unchanged.'}
  for p in REPORT.rglob('*.md')}
 receipt=session.close_session(l,evidence_refs=refs,conclusion=CONCLUSION,document_metadata=metadata)
 write_json(REPORT/'receipts/closeout.json',receipt)
 print(json.dumps({key:receipt.get(key) for key in ('run_id','task_status','publication_revision','archive','final_timing')},ensure_ascii=False))
if __name__=='__main__':{'readback':readback,'support':support,'close':close}[sys.argv[1]]()
