"""Archive/read back AER226 original books, support bytes and final central closeout."""
from pathlib import Path
import json,shutil,sys
from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN;LANE='adaptive_etf_rotation'
FULL=['AER226-01','AER226-02','AER226-03','AER226-04','AER226-06-R1','AER226-07']
ALL=['AER226-01','AER226-02','AER226-03','AER226-04','AER226-06','AER226-06-R1','AER226-07']
CONCLUSION='AER226 delivered five centrally complete distinct candidates, six backtested candidates and six economic reviews (N/M/R=5/6/6) on the exposed 609-session 50000 CNY cohort. Seven registered comparison attempts include the preserved seven-account 06 implementation failure and a separate nine-account related repair. No qualified replacement, certified research Base or production change. Original power, PIT, opening capacity and independent future confirmation gaps remain.'

def _members(ledger,bundle,destination):
 members=read_json(ledger.store.resolve(bundle['sha256']))['files']
 if not destination.exists():ledger.store.restore_tree(bundle['sha256'],destination)
 assert all(file_hash(destination/name)==info['sha256'] for name,info in members.items())
 return members

def readback():
 l=MySQLResearchLedger(LANE,workspace=ROOT);body,_,_=session.load_session(l);rows=[];ids=set()
 with session.session_scope(l) as timer,timer.stage('account_nas_readback'):
  for item in FULL:
   folder=ART/'candidates'/item;bundle=read_json(folder/'evaluation-receipt.json')['bundle'];dest=ART/'independent-readback'/item
   members=_members(l,bundle,dest);accounts=read_json(dest/'accounts.json');store=RunStore(dest/'run');checked=[]
   for role,account in sorted(accounts.items()):
    tables,manifest=store.load_account(account['account_id'],account['identity'],required=True)
    assert manifest['audit']==account['audit'] and len(tables['daily_equity'])==609
    ids.add(account['account_id']);checked.append({'role':role,'account_id':account['account_id'],'manifest_sha256':file_hash(dest/'run/accounts'/account['account_id']/'manifest.json'),'tables':len(tables),'sessions':609})
   assert len(checked)==9,item
   rows.append({'item_id':item,'bundle':bundle,'readback_path':str(dest),'files_verified':len(members),'accounts':checked,'status':'full_descriptive_attempt'})
  old='AER226-06';source=ART/'candidates'/old/'evaluation';bundle=l.store.freeze_tree(source);dest=ART/'independent-readback'/old
  members=_members(l,bundle,dest);spec=next(x for x in body['comparisons'] if x['trial_id']=='AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT');store=RunStore(dest/'run');checked=[]
  for role,account in sorted(spec['accounts'].items()):
   path=dest/'run/accounts'/account['account_id']/'manifest.json'
   if not path.exists():continue
   tables,manifest=store.load_account(account['account_id'],account['identity'],required=True)
   assert len(tables['daily_equity'])==609
   if role=='matched:normal':assert manifest['audit']['implementation']['status']=='failed'
   else:assert manifest['audit'].get('status')=='passed'
   ids.add(account['account_id']);checked.append({'role':role,'account_id':account['account_id'],'manifest_sha256':file_hash(path),'tables':len(tables),'sessions':609,'implementation_status':manifest['audit'].get('implementation',{}).get('status')})
  assert len(checked)==7 and {x['role'] for x in checked}==set(spec['accounts'])-{'matched:cost','matched:delay'}
  rows.append({'item_id':old,'bundle':bundle,'readback_path':str(dest),'files_verified':len(members),'accounts':checked,'missing_roles':['matched:cost','matched:delay'],'status':'partial_failed_attempt_original'})
  progress=session.task_progress(l);assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,6,6,True)
  write_json(REPORT/'acceptance-progress.json',progress)
  write_json(REPORT/'receipts/account-readback.json',{'run_id':RUN,'attempts':rows,'role_paths':sum(len(x['accounts']) for x in rows),'unique_account_ids':len(ids),'method':'Each full evaluation bundle and preserved partial evaluation tree restored from NAS to different directories; every member SHA, manifest, native table and 609-session ledger independently reloaded. Original failed audit remains failed; no economic replay.'})
 print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'role_paths':sum(len(x['accounts']) for x in rows),'unique_ids':len(ids)},ensure_ascii=False))

def support():
 l=MySQLResearchLedger(LANE,workspace=ROOT);target=ART/'support-archive';assert not target.exists()
 paths=list(CODE.glob('*.py'))+list(CODE.glob('*.json'))+[p for p in REPORT.rglob('*') if p.is_file()]
 paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
 paths += [p for p in (ART/'history-originals').rglob('*') if p.is_file()]
 paths += [p for p in (ART/'representative').rglob('*') if p.is_file()]
 for folder in sorted((ART/'candidates').iterdir()):paths += [p for p in folder.iterdir() if p.is_file()]
 paths=list(dict.fromkeys(paths));mapping=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for source in paths:
   name=source.relative_to(ROOT);dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
   mapping.append({'original_path':str(source),'bundle_member':name.as_posix(),'sha256':file_hash(source)})
  write_json(target/'path-map.json',mapping);bundle=l.store.freeze_tree(target);restored=l.store.restore_tree(bundle['sha256'],ART/'independent-readback/support')
  members=read_json(l.store.resolve(bundle['sha256']))['files']
  assert all(file_hash(ART/'independent-readback/support'/name)==info['sha256'] for name,info in members.items())
  dependencies={}
  def visit(value):
   if isinstance(value,dict):
    if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str):
     p=Path(value['path'])
     if p.is_file():
      assert file_hash(p)==value['sha256'];dependencies[(str(p),value['sha256'])]=value
    for child in value.values():visit(child)
   elif isinstance(value,list):
    for child in value:visit(child)
  visit(read_json(ART/'source-check.json'))
  for item in ALL:
   folder=ART/'candidates'/item
   visit(read_json(folder/'registered-plan.json'));visit(read_json(folder/'providers-final.json'))
  objects=[l.store.stage_object(Path(ref['path']),ref['sha256']) for ref in dependencies.values()]
  l.store.register_objects(objects);l.store.resolve_many(ref['sha256'] for ref in dependencies.values())
  write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'readback':restored,'files':len(mapping),'frozen_dependencies_verified':list(dependencies.values()),'scope':'Private actual code, frozen plans/sources/history, representative artifacts, failed/repaired comparison evidence and human reports. All native books separately archived and read back.'})
 print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(dependencies)},ensure_ascii=False))

def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);refs=[session.reference(p) for p in REPORT.rglob('*') if p.is_file()]
 refs += [session.reference(p) for p in CODE.glob('*.py')]+[session.reference(p) for p in CODE.glob('*.json')]
 refs += [session.reference(ART/name) for name in ('active-designs.json','frozen-designs.json','frozen-extension.json','frozen-07.json','repair-06-freeze.json','source-check.json','source-units-window.json','history-readback.json','history-original-readback.json','contract.json','round-scope.json')]
 metadata={p.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER226 research plan, result, economic review or correction: '+p.name,'retention_reason':'Original pre-return 05 lot failure, original 06 implementation failure, post-exposure linked repair and all account results remain independently auditable; production and original scientific gates unchanged.'} for p in REPORT.rglob('*.md')}
 receipt=session.close_session(l,evidence_refs=refs,conclusion=CONCLUSION,document_metadata=metadata)
 write_json(REPORT/'receipts/closeout.json',receipt)
 print(json.dumps({key:receipt.get(key) for key in ('run_id','task_status','publication_revision','archive','final_timing')},ensure_ascii=False))
if __name__=='__main__':{'readback':readback,'support':support,'close':close}[sys.argv[1]]()
