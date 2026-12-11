"""Delivery-only correction and final stable seal; no task/account restart."""
from study import ROOT,OUT,REPORT,RUN,ledger
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,load_session
from pathlib import Path
from datetime import datetime,timezone

l=ledger();body,_,_=load_session(l);assert body['status']=='completed'
arc=read_json(REPORT/'receipts/archive.json');tim=read_json(REPORT/'receipts/final-timing.json')
assert arc['roles_native_readback']==155 and not arc['pending'] and arc['lease'] is None
old=REPORT/'receipts/stable-completion-archive.json';assert old.exists()
cap=REPORT/'receipts/model-capacity-recovery.json';cb=Path(arc['readbacks']['reports']['path'])/'receipts/model-capacity-recovery.json';assert file_hash(cb)==file_hash(cap)
errors=[p for p in (OUT/'stdout').glob('*.txt') if "can't find '__main__' module in ''" in p.read_text(encoding='utf-8-sig',errors='replace')]
assert len(errors)==1
correction=REPORT/'receipts/delivery-command-correction.json';assert not correction.exists()
write_json(correction,{'at_utc':datetime.now(timezone.utc).isoformat(),'failed_stdout_ref':reference(errors[0]),'failure':'Attempted run.ps1 -c invocation resulted in Python empty script argument; completion.json was not created.','correction':'Use this saved delivery-only Python file through direct existing Python with explicit PYTHONPATH. Original stdout is retained and included in final stable_stdout bundle.','prior_stable_seal_ref':reference(old),'scope':'After completed closeout, delivery metadata only. No new task, stage, clock, target or account. Prior stable receipt bytes remain unchanged.'})
completion=REPORT/'completion.json';assert not completion.exists()
proof={'run_id':RUN,'round':73,'batch_round':5,'branch':'codex/fire-ten-20261002-05','worktree':str(ROOT),'status':'completed','N':5,'M':5,'R':5,'ready':True,'native_role_paths':155,'non_base_participation_checks':130,'unique_campaign_accounts':130,'physical_campaign_manifests':130,'actual_account_result_events':182,'actual_new_events':131,'actual_reused_or_checkpoint_events':51,'reference_inherited':1872,'reference_reruns':0,'formal_replacements':0,'new_certified_base':0,'archive_receipt_ref':reference(REPORT/'receipts/archive.json'),'capacity_recovery_ref':reference(cap),'capacity_recovery_independent_readback':reference(cb),'clock':tim['overview'],'lease':arc['lease'],'pending':arc['pending'],'all_self_stages_ended_before_closeout':True,'own_retained_readback_paths':arc['readbacks'],'moves':[],'deletes':[],'writer_handoff':'After final stable stdout seal and own commit, child stops writing; parent owns acceptance/merge/D-drive preservation.','process_limits':'Source/helper failures, post-return explanation corrections, model capacity interruption and uncovered time preserved. No return-driven account addback/removal/replay. Original candidate/qualification objects unchanged.','delivery_command_correction_ref':reference(correction),'observed_at_utc':datetime.now(timezone.utc).isoformat()}
write_json(completion,proof)
standalone=[]
for p in (completion,correction,cap,OUT/'stable-seal-ended-stdout.txt'):
    o=l.store.stage_object(p);standalone.append(o)
l.store.register_objects(standalone)
assert all(file_hash(l.store.resolve(o['sha256']))==o['sha256'] for o in standalone)
bundles={};backs={};destroot=ROOT/'artifacts/research-sessions'/(RUN+'-final-readback-v2')
for name,src in [('stable_stdout',OUT/'stdout'),('reports',REPORT),('code',ROOT/'tools/research'/RUN),('efficiency',OUT/'efficiency-final')]:
    b=l.store.freeze_tree(src);m=read_json(l.store.resolve(b['sha256']));dst=destroot/(name+'-'+b['sha256'][:16])
    if not dst.exists():l.store.restore_tree(b['sha256'],dst)
    assert all(file_hash(dst/p)==r['sha256'] for p,r in m['files'].items());bundles[name]=b;backs[name]={'path':str(dst),'files':len(m['files'])}
    print(name,len(m['files']),'final delivery SHA readback passed',flush=True)
for p in (cap,completion,correction):assert file_hash(Path(backs['reports']['path'])/p.relative_to(REPORT))==file_hash(p)
seal={'run_id':RUN,'status':'completed','observed_at_utc':datetime.now(timezone.utc).isoformat(),'prior_stable_seal_ref':reference(old),'completion_ref':reference(completion),'archive_ref':reference(REPORT/'receipts/archive.json'),'original_clock_ref':reference(REPORT/'receipts/final-timing.json'),'bundles':bundles,'independent_readbacks':backs,'late_standalone_objects':standalone,'method':'All prior stdout writers ended. Original failed delivery-command stdout, model capacity recovery, first seal and new completion/correction bytes retained; second delivery seal output lives outside these trees and is registered after it ends. No research time backfill or account replay.'}
rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/stable-completion-seal-v2',seal);assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/stable-completion-seal-v2')==(seal,rev)
seal['mysql_revision']=rev;p=REPORT/'receipts/stable-completion-archive-v2.json';write_json(p,seal);o=l.store.stage_object(p);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256']
print('Final delivery seal v2 and standalone correction objects registered/resolved; task and accounts unchanged',flush=True)
