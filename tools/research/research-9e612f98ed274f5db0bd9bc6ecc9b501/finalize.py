"""FIRE78 real inventory, native closeout, and independent NAS account readback."""
from common import *
from paths import result_path,account_cache,campaign_root
from study import jobs,policy
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,load_session,task_logs,task_progress,close_session
from quant_research.continuity.contracts import verify_ref
from datetime import datetime,timezone
from collections import Counter
import argparse
ITEMS=[f'FIRE78-{i:02}' for i in range(1,6)]
EXPECTED_CHECKS=sum(len(jobs(k)) for k in policy.KEYS)
EXPECTED_ROLES=EXPECTED_CHECKS+5*len(ITEMS)

def progress():
    p=task_progress(ledger());assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5) and not p['unbound_results']
    assert p['reference_matrix']['ready'] and p['reference_matrix']['completed']==1872
    full=OUT/'task-progress-final-full.json';write_json(full,p)
    small={k:p[k] for k in ('N','M','R','ready','research_ready','reference_matrix_ready','minimum_candidates','economic_review_rate','unbound_results')};small['reference_matrix']={k:p['reference_matrix'][k] for k in ('ready','completed')};small['detail_ref']=reference(full)
    write_json(REPORT/'receipts/task-progress-final.json',small);print({k:p[k] for k in ('N','M','R','ready')},flush=True)

def inventory():
    l=ledger();body,path,_=load_session(l);summary=summarize(task_logs(body,path));export(summary,OUT/'efficiency-before-close')
    events=[e for e in summary['outcomes'] if e.get('event',e.get('phase'))=='account_result'];rows=[];physical=[];checks=0;slots={}
    for item,key in zip(ITEMS,policy.KEYS):
        r=read_json(result_path(item));pa=read_json(OUT/'analysis'/item/'participation-audit.json')
        assert pa['all_passed'] and pa['non_base_roles']==len(pa['records'])==len(jobs(key));checks+=len(pa['records'])
        assert all(z['receipt']['status']=='passed' for z in pa['records'].values())
        slots[item]={role:z['max_actual_positive_slots'] for role,z in read_json(OUT/'analysis'/item/'target-execution-audit.json')['roles'].items()}
        assert all(n<=14 for role,n in slots[item].items() if not role.startswith('base:'))
        for role,ref in {**r['accounts'],**r['base_accounts']}.items():
            assert ref['audit']['status']=='passed';account_cache(item).load_account(ref['account_id'],ref['identity'],required=True)
            rows.append({'item':item,'role':role,'account_id':ref['account_id'],'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
    for mp in sorted((OUT/'campaign').glob('*/_accounts/accounts/*/manifest.json')):
        m=read_json(mp);RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
        physical.append({'account_id':mp.parent.name,'path':str(mp),'manifest_sha256':file_hash(mp)})
    shared=list((OUT/'shared-accounts/accounts').glob('*/manifest.json'))
    for mp in shared:
        m=read_json(mp);RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
    assert len(rows)==EXPECTED_ROLES and checks==EXPECTED_CHECKS
    expected_physical=sum(len({r['account_id']for r in rows if r['item']==item})for item in ITEMS)
    assert len(physical)==expected_physical
    result={'run_id':RUN,'mechanisms':5,'comparison_attempts':5,'reviewed_attempts':5,'role_paths':len(rows),'frozen_non_base_participation_readbacks':checks,'actual_positive_slot_maxima':slots,'physical_manifests':len(physical),'shared_cache_manifests':len(shared),'unique_account_identities':len({r['account_id'] for r in rows}),'role_declared_new':sum(not r['reused'] for r in rows),'role_declared_reused':sum(r['reused'] for r in rows),'actual_account_result_events':len(events),'actual_new_events':sum(e['new_accounts'] for e in events),'actual_reused_events':sum(e['reused_accounts'] for e in events),'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),'reference_cells_inherited':1872,'reference_cells_recomputed':0,'roles':rows,'physical':physical,'method':'Native rolepaths and nonBase implementation checks derive from frozen jobs; shared-cache copies not extra unique accounts. Source/preflight/helper failures and all corrections preserved; public12gate and qualification unchanged.'}
    result.update(verified_checkpoint_events=sum(e.get('cache_origin')=='verified_checkpoint'for e in events),campaign_manifest_copy_surplus=len(physical)-len({r['account_id']for r in rows}),physical_copy_method='Campaign and sharedcache manifests counted separately; sharedcache duplicatebytes not newaccountidentity; checkpoint reuse events separately reported.')
    full=OUT/'account-inventory-full.json';write_json(full,result)
    small={k:v for k,v in result.items()if k not in ('roles','physical','actual_positive_slot_maxima')};small['detail_ref']=reference(full);write_json(REPORT/'receipts/account-inventory.json',small);print({k:v for k,v in result.items() if k not in ('roles','physical','actual_positive_slot_maxima')},flush=True)

def close():
    l=ledger();p=read_json(REPORT/'receipts/task-progress-final.json');assert p['ready'] and not p['unbound_results']
    assert read_json(REPORT/'receipts/parent-final-feedback.json')['status']=='passed'
    for item in ITEMS[1:]:assert(REPORT/'receipts'/(item+'-stage-ended.json')).exists()
    assert read_json(REPORT/'receipts'/('all-self-stages-ended-v2.json' if (REPORT/'receipts/all-self-stages-ended-v2.json').exists() else 'all-self-stages-ended.json'))['all_known_self_stages_ended']
    conclusion=read_json(REPORT/'conclusion.json')['conclusion']
    l.decide({'mode':'broad_search','reason':conclusion,'next_action':'FIRE78 completed；下一获授权轮从中央领取新task，先读本轮五项实际经济复盘、conclusion原件、实际来源/时点/同分、原生可投资基数、直接强控制、五项公共Holm和真实Base/1872继承；各方向可行动作以最终真实结论为准，原科学门和未执行独立确认保持。','resume_condition':None})
    refs=[reference(x) for root in (REPORT,ROOT/'tools/research'/RUN) for x in sorted(root.rglob('*')) if x.is_file() and x.name!='artifact_bundle.json' and x.suffix in ('.json','.md','.py','.ps1')]
    refs += [reference(x) for x in sorted(OUT.rglob('*')) if x.is_file() and x.name not in ('session.json','artifact_bundle.json') and x.suffix in ('.json','.parquet','.csv','.pdf','.txt') and 'stdout' not in x.parts and '_accounts' not in x.parts and 'shared-accounts' not in x.parts and 'representative' not in x.parts and not x.name.startswith('close')]
    rec=close_session(l,evidence_refs=refs,conclusion=conclusion,document_metadata={});write_json(REPORT/'receipts/closeout.json',rec);print('FIRE78 closed',rec['task_status'],flush=True)

def archive():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed';rec=read_json(verify_ref(body['closeout_ref'],ROOT));p=read_json(verify_ref(rec['result_ref'],ROOT))['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5);export(summarize(task_logs(body,path)),OUT/'efficiency-final')
    bundles={};backs={};base=ROOT/'artifacts/research-sessions'/(RUN+'-readback')
    for name,src in (('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)):
        b=l.store.freeze_tree(src);m=read_json(l.store.resolve(b['sha256']));dst=base/(name+'-'+b['sha256'][:16])
        if not dst.exists():l.store.restore_tree(b['sha256'],dst)
        assert all(file_hash(dst/k)==v['sha256'] for k,v in m['files'].items());bundles[name]=b;backs[name]={'path':str(dst),'files':len(m['files'])};print(name,len(m['files']),'SHA readbackpassed',flush=True)
    restored=Path(backs['artifacts']['path']);seen=set();copies=0;shared=set();representative=set();roles=0
    for mp in restored.rglob('manifest.json'):
        if mp.parent.parent.name!='accounts':continue
        m=read_json(mp)
        if 'identity' not in m:continue
        RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
        if 'shared-accounts' in mp.parts:shared.add(mp.parent.name)
        elif any('representative' in part for part in mp.parts):representative.add(mp.parent.name)
        else:seen.add(mp.parent.name);copies+=1
    inv=read_json(REPORT/'receipts/account-inventory.json');assert len(seen)==inv['unique_account_identities'] and copies==inv['physical_manifests'] and len(shared)==inv['shared_cache_manifests']
    for item in ITEMS:
        root=restored/'campaign'/item;r=read_json(root/'bank_fire_cashflow/items'/item/'result.json');cache=RunStore(root/'_accounts')
        for ref in {**r['accounts'],**r['base_accounts']}.values():cache.load_account(ref['account_id'],ref['identity'],required=True);roles+=1
    assert roles==EXPECTED_ROLES
    state=l.status()['state'];pending=[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')];assert not pending and not state['lease']
    proof={'run_id':RUN,'round':78,'status':'completed','N':5,'M':5,'R':5,'comparison_attempts':5,'ready':True,'reference_matrix':p['reference_matrix'],'reference_replays':0,'roles_native_readback':roles,'unique_campaign_account_ids_readback':len(seen),'campaign_manifests_readback':copies,'shared_cache_manifests_readback':len(shared),'representative_unique_ids_readback':len(representative),'bundles':bundles,'readbacks':backs,'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],'evidence_archive':rec['evidence_archive'],'lease':state['lease'],'pending':pending,'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat(),'writer_handoff':'Parent acceptance/merge/Ddrive preservation only after child commit andstopwriting'}
    rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof);assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,rev);proof['mysql_revision']=rev
    path=REPORT/'receipts/archive.json';write_json(path,proof);obj=l.store.stage_object(path);l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256'];print('FIRE78 roles andunique',len(seen),'archive registered/resolved',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=('progress','inventory','close','archive'));x=a.parse_args();globals()[x.action]()
