"""FIRE73 source-backed inventory, closeout and independent NAS readback."""
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import argparse

from quant_research.adapters.storage import read_json, write_json, RunStore, file_hash
from quant_research.adapters.research_efficiency import summarize, export
from quant_research.continuity.session import reference, load_session, task_logs, close_session, task_progress
from quant_research.continuity.contracts import verify_ref
from study import ROOT, RUN, OUT, REPORT, ledger

from paths import result_path,account_cache,campaign_root

ITEMS = [f'FIRE73-{i:02}' for i in range(1,6)]

def progress():
    p=task_progress(ledger())
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    assert p['reference_matrix']['ready'] and p['reference_matrix']['completed']==1872
    assert not p['unbound_results']
    write_json(REPORT/'receipts/task-progress-final.json',p)
    print({k:p[k] for k in ('N','M','R','ready')},flush=True)

def inventory():
    l=ledger();body,path,_=load_session(l)
    s=summarize(task_logs(body,path));export(s,OUT/'efficiency-before-close')
    events=[e for e in s['outcomes'] if e.get('event',e.get('phase'))=='account_result']
    cache=None
    rows=[];physical=[];participation_rows=0;actual_slot_maxima={}
    for item in ITEMS:
        r=read_json(result_path(item));cache=account_cache(item)
        pa=read_json(OUT/'analysis'/item/'participation-audit.json')
        assert pa['all_passed'] and pa['non_base_roles']==len(pa['records'])==26
        assert all(z['receipt']['status']=='passed' for z in pa['records'].values())
        participation_rows+=len(pa['records'])
        ea=read_json(OUT/'analysis'/item/'target-execution-audit.json')['roles']
        actual_slot_maxima[item]={role:row['max_actual_positive_slots'] for role,row in ea.items()}
        assert all(n<=14 for role,n in actual_slot_maxima[item].items() if not role.startswith('base:'))
        for role,ref in {**r['accounts'],**r['base_accounts']}.items():
            assert ref['audit']['status']=='passed'
            cache.load_account(ref['account_id'],ref['identity'],required=True)
            rows.append({'item':item,'role':role,'account_id':ref['account_id'],
                         'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
    for mp in sorted(OUT.glob('campaign*/_accounts/accounts/*/manifest.json')):
        cache=RunStore(mp.parent.parent.parent)
        m=read_json(mp);cache.load_account(mp.parent.name,m['identity'],required=True)
        physical.append({'account_id':mp.parent.name,'manifest_sha256':file_hash(mp)})
    assert len(rows)==155 and participation_rows==130
    result={'run_id':RUN,'mechanisms':5,'comparison_attempts':5,'reviewed_attempts':5,
            'role_paths':len(rows),'frozen_non_base_participation_readbacks':participation_rows,'actual_positive_slot_maxima':actual_slot_maxima,'physical_manifests':len(physical),
            'unique_account_identities':len({r['account_id'] for r in rows}),
            'role_declared_new':sum(not r['reused'] for r in rows),
            'role_declared_reused':sum(r['reused'] for r in rows),
            'actual_account_result_events':len(events),
            'actual_new_events':sum(e['new_accounts'] for e in events),
            'actual_reused_events':sum(e['reused_accounts'] for e in events),
            'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),
            'source_preflight_frozen':True,'source_and_plan_draft_revisions_preserved':True,
            'reference_cells_inherited':1872,
            'reference_cells_recomputed':0,'roles':rows,'physical':physical,
            'method':'True candidate/control/parent/extra/risk/reverse native books audited against FIRE73 frozen implementation declarations; five true Base scenario roles per comparison. Initial draft, failed/interrupted source probes, source and plan draft revisions, parent pretarget reviews preserved; checkpoint events are verification, not claimed compute savings.'}
    write_json(REPORT/'receipts/account-inventory.json',result)
    print({k:v for k,v in result.items() if k not in ('roles','physical')},flush=True)

from summary import main as summary

def close():
    l=ledger()
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    assert progress['ready'] and not progress['unbound_results']
    conclusion=read_json(REPORT/'conclusion.json')['conclusion']
    l.decide({'mode':'broad_search','reason':conclusion,
              'next_action':'FIRE73结案；下一获授权FIRE研究须从中央新建task74，读本轮五项逐项复盘、收益前来源与计划更正及首项经济复盘，保留真实Base、科学门和1872参考。',
              'resume_condition':None})
    refs=[reference(p) for p in sorted(REPORT.rglob('*')) if p.is_file() and p.name not in ('artifact_bundle.json','closeout.json','archive.json')]
    refs += [reference(p) for p in sorted((ROOT/'tools/research'/RUN).glob('*')) if p.is_file() and p.suffix in ('.py','.ps1')]
    refs += [reference(p) for p in sorted(OUT.glob('*.json')) if p.name not in ('session.json','artifact_bundle.json')]
    # The closeout command writes its own stdout/stderr while these refs are
    # verified. Preserve those changing logs in the later tree archive, but
    # never include an active closeout log in this immutable evidence set.
    refs += [reference(p) for p in sorted(OUT.glob('*.txt')) if not p.name.startswith('close')]
    refs += [reference(p) for p in sorted((OUT/'bootstrap').rglob('*')) if p.is_file() and not p.name.startswith('close') and not p.name.startswith('archive')]
    refs += [reference(p) for p in sorted(OUT.glob('*.parquet'))]
    refs += [reference(p) for p in sorted((OUT/'bank-income-pages').glob('*.json'))]
    refs += [reference(p) for p in sorted((OUT/'bank-balance-pages').glob('*.json'))]
    refs += [reference(p) for p in sorted((OUT/'analysis').rglob('*.json'))]
    refs += [reference(p) for p in sorted((OUT/'reviews').rglob('*.json'))]
    refs += [reference(p) for p in sorted((OUT/'bootstrap-evidence').rglob('*')) if p.is_file()]
    refs += [reference(p) for p in sorted((OUT/'command-logs').rglob('*')) if p.is_file()]
    refs += [reference(result_path(i)) for i in ITEMS]
    rec=close_session(l,evidence_refs=refs,conclusion=conclusion,document_metadata={})
    write_json(REPORT/'receipts/closeout.json',rec)
    print('closed',rec['task_status'],flush=True)

def archive():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
    rec=read_json(verify_ref(body['closeout_ref'],ROOT))
    p=read_json(verify_ref(rec['result_ref'],ROOT))['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    export(summarize(task_logs(body,path)),OUT/'efficiency-final')
    destroot=ROOT/'artifacts/research-sessions'/(RUN+'-readback')
    bundles={};backs={}
    for name,src in (('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)):
        bundle=l.store.freeze_tree(src)
        dst=destroot/(name+'-'+bundle['sha256'][:16])
        manifest=read_json(l.store.resolve(bundle['sha256']))
        if not dst.exists():l.store.restore_tree(bundle['sha256'],dst)
        assert all(file_hash(dst/k)==v['sha256'] for k,v in manifest['files'].items())
        bundles[name]=bundle;backs[name]={'path':str(dst),'files':len(manifest['files'])}
        print(name,len(manifest['files']),'SHA readback passed',flush=True)
    restored=Path(backs['artifacts']['path'])
    seen=set();copies=0;rep=set()
    for mp in restored.rglob('manifest.json'):
        if mp.parent.parent.name!='accounts':continue
        m=read_json(mp)
        if 'identity' not in m:continue
        RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
        if any(part.startswith('representative') for part in mp.parts):rep.add(mp.parent.name)
        else:seen.add(mp.parent.name);copies+=1
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert len(seen)==inv['unique_account_identities'] and copies==inv['physical_manifests']
    cache=RunStore(restored/'campaign/_accounts');roles=0
    for item in ITEMS:
        root=restored/'campaign';cache=RunStore(root/'_accounts');r=read_json(root/'bank_fire_cashflow/items'/item/'result.json')
        for ref in {**r['accounts'],**r['base_accounts']}.values():
            cache.load_account(ref['account_id'],ref['identity'],required=True);roles+=1
    assert roles==155
    state=l.status()['state']
    pending=[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')]
    assert not pending and not state['lease']
    proof={'run_id':RUN,'round':73,'status':'completed','N':5,'M':5,'R':5,
           'comparison_attempts':5,'ready':True,'reference_matrix':p['reference_matrix'],
           'reference_replays':0,'roles_native_readback':roles,
           'unique_campaign_account_ids_readback':len(seen),'campaign_manifests_readback':copies,
           'representative_unique_ids_readback':len(rep),'bundles':bundles,'readbacks':backs,
           'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],
           'evidence_archive':rec['evidence_archive'],'lease':state['lease'],'pending':pending,
           'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat(),
           'writer_handoff':'completed; parent owns acceptance merge and D-drive preservation'}
    revision=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,revision)
    proof['mysql_revision']=revision
    write_json(REPORT/'receipts/archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj])
    assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
    print({'roles':roles,'unique':len(seen),'archive_receipt_sha':obj['sha256']},flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('progress','inventory','summary','close','archive'))
    args=parser.parse_args()
    globals()[args.action]()




