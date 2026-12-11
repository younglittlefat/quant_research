from common import *
import json,shutil
from quant_research.core.experiment import EvidenceError
l=MySQLResearchLedger(LANE,workspace=ROOT);body,path,revision=session.load_session(l);assert body['status']=='completed';s=l.status()['state'];assert not s['lease'];pending={k:v['status'] for k,v in s['trials'].items() if v['status'] in ('planned','retryable','running')};assert not pending
progress=session.task_progress(l);assert progress['N']==progress['M']==progress['R']==5 and progress['ready']
a=read_json(REPORT/'receipts/account-readback.json');su=read_json(REPORT/'receipts/support-archive.json');cl=read_json(REPORT/'receipts/closeout.json');lg=read_json(REPORT/'receipts/completed-close-log-readback.json');assert a['all_native_members_hash_checked'] and a['all_native_accounts_loaded'] and lg['all_member_sha_verified']
sm=read_json(l.store.resolve(su['bundle']['sha256']))['files'];mapping=read_json(ART/'support-archive/path-map.json');assert len(mapping)==su['files'];missing=[x for x in mapping if x['bundle_member'] not in sm];assert missing and all(Path(x['bundle_member']).name=='artifact_bundle.json' for x in missing)
assert set(sm)-{x['bundle_member'] for x in mapping}=={'path-map.json'};present=[x for x in mapping if x['bundle_member'] in sm]
for x in present:assert sm[x['bundle_member']]['sha256']==x['sha256'] and file_hash(Path(su['restore']['path'])/x['bundle_member'])==x['sha256']
assert len(sm)==len(present)+1 and len(mapping)==len(present)+len(missing)
ind=ART/'independent-readback/support-reserved-name';assert not ind.exists();ind.mkdir();separate=[]
for i,x in enumerate(missing):
 src=Path(x['path']);assert file_hash(src)==x['sha256'];existed=True
 try:resolved=l.store.resolve(x['sha256'])
 except EvidenceError as error:
  if 'object is not registered' not in str(error):raise
  existed=False;obj=l.store.stage_object(src,x['sha256']);l.store.register_objects([obj]);resolved=l.store.resolve(x['sha256'])
 dst=ind/(str(i)+'-representative-payload-manifest.json');shutil.copyfile(resolved,dst);assert file_hash(dst)==x['sha256'];separate.append({'original_ref':ref(src),'bundle_member_excluded':x['bundle_member'],'reason':'CentralStore.freeze_tree excludes every file named artifact_bundle.json (central.py:304).','already_registered_on_nas':existed,'independent_readback_ref':ref(dst)})
failed=read_json(ART/'archive_completion.command.json');assert failed['exit_code']==1 and 'end' in failed
supp=ART/'post-close-archive-correction';assert not supp.exists();supp.mkdir();sources=[CODE/'archive_completion.py',CODE/'archive_completion_v2.py']
for prefix in ('archive_completion','completed-log-readback','qa_archive_fix'):
 cmd=read_json(ART/(prefix+'.command.json'));assert 'end' in cmd
 sources += [ART/(prefix+'.'+suffix) for suffix in ('started.json','command.json','stdout.txt','stderr.txt')]
sources += [REPORT/'receipts'/n for n in ('qa-post-close-archive-fix.json','closeout.json','final-central-status.json','completed-close-log-readback.json','summary-archive-wording.json')]
source_map=[]
for src in sources:
 rel=src.relative_to(ROOT);dst=supp/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst);source_map.append({'source':str(src),'bundle_member':rel.as_posix(),'sha256':file_hash(src)})
for row in separate:
 src=Path(row['original_ref']['path']);dst=supp/'representative-payload-manifest-original.json';assert not dst.exists();shutil.copyfile(src,dst);source_map.append({'source':str(src),'bundle_member':dst.relative_to(supp).as_posix(),'sha256':file_hash(src)})
write_json(supp/'supplement-path-map.json',source_map);suppbundle=l.store.freeze_tree(supp);suppdest=ART/'independent-readback/post-close-archive-correction';supprestore=l.store.restore_tree(suppbundle['sha256'],suppdest);suppmembers=read_json(l.store.resolve(suppbundle['sha256']))['files'];assert all(file_hash(suppdest/n)==x['sha256'] for n,x in suppmembers.items())
lm=read_json(l.store.resolve(lg['bundle']['sha256']))['files'];assert len(lm)==lg['files']
refs={name:ref(REPORT/'receipts'/name) for name in ('account-readback.json','support-archive.json','closeout.json','completed-close-log-readback.json','final-central-status.json','qa-post-close-archive-fix.json')}
payload={'run_id':RUN,'round_number':248,'batch_round':'4/10','task_status':body['status'],'N':progress['N'],'M':progress['M'],'R':progress['R'],'ready':progress['ready'],'lease':s['lease'],'pending_trials':pending,'formal_role_paths':a['formal_role_paths'],'formal_unique_account_ids':a['formal_unique_account_ids'],'native_bundles':[{'item_id':r['item_id'],'bundle':r['bundle'],'members_verified':r['files_verified'],'role_paths':len(r['accounts'])} for r in a['rows']],'support_bundle':su['bundle'],'support_mapped_source_files':len(mapping),'support_source_members':len(present),'support_separately_archived_originals':separate,'support_actual_bundle_members':len(sm),'support_path_map_members':len(set(sm)-{x['bundle_member'] for x in mapping}),'closed_log_bundle':lg['bundle'],'closed_log_actual_bundle_members':len(lm),'closed_log_source_snapshots':len(lg['snapshots']),'closeout_archive':cl.get('archive'),'post_close_correction_bundle':suppbundle,'post_close_correction_restore':supprestore,'post_close_correction_actual_members':len(suppmembers),'post_close_failed_command_ref':ref(ART/'archive_completion.command.json'),'all_supplement_member_sha_verified':True,'receipt_refs':refs,'counts_origin':'Counted this run completed manifest, source map and exact standalone object. Old +1 assertion/log and premature prose remain preserved.','scope':'No research clock reopened, provider/account/closed conclusion unchanged. Later receipt execution keeps its own logs.'}
out=REPORT/'receipts/archive-completion.json';assert not out.exists();write_json(out,payload);obj=l.store.stage_object(out,file_hash(out));l.store.register_objects([obj]);resolved=l.store.resolve(file_hash(out));dest=ART/'independent-readback/archive-completion.json';assert not dest.exists();shutil.copyfile(resolved,dest);assert file_hash(dest)==file_hash(out)
print(json.dumps({'status':body['status'],'role_paths':a['formal_role_paths'],'unique_ids':a['formal_unique_account_ids'],'support_mapped_sources':len(mapping),'support_source_members':len(present),'support_separate_originals':len(separate),'support_members':len(sm),'closed_log_members':len(lm),'post_close_correction_members':len(suppmembers),'receipt_ref':ref(out),'receipt_independent_readback_sha256':file_hash(dest)},ensure_ascii=False))
