"""UNEXECUTED. Default STOP; only Source50->51 revise/resume, no money.
Root-authorized entry proposal must already satisfy all source/Pure/binding gates.
No Source49 seven-file exception, no runtime change, no automatic representative.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
import traceback

P=Path('D:/git/quant-research-period-coverage-20261006')
B='all-lane-period-coverage-20261006'
ENTRY_HELPER_SHA='cdff20f3c4d748d78c50589ec84ed33cdcdd06e6db6cc362e05b665419191ee8'

def fullref(path):
    path=Path(path).resolve(); raw=path.read_bytes()
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}

def checked(r):
    assert type(r) is dict and set(r) in ({'path','sha256'},{'path','sha256','bytes'})
    actual=fullref(r['path']); assert actual['sha256']==r['sha256']
    assert 'bytes' not in r or type(r['bytes']) is int and actual['bytes']==r['bytes']
    return Path(actual['path'])

def read(r): return json.loads(checked(r).read_text('utf-8-sig'))
def same(left,right): assert checked(left)==checked(right) and left['sha256']==right['sha256']

def main(args):
    assert Path.cwd().resolve()==P.resolve() and Path(os.environ['PYTHONPATH']).resolve()==(P/'src').resolve()
    ar={'path':str(Path(args.parent_request).resolve()),'sha256':args.request_sha}; auth=read(ar)
    assert auth['schema']=='fire70_Source51_source_only_activation_request_v1' and auth['author']=='/root'
    for field in ('Parentactualread','Root_source_activation_authorized','Root_actual_full_entry_dependency_read','Root_unique_Python_window_verified'):
        assert auth[field] is True,field
    assert auth['admittedSource51'] is False and auth['funds'] is False
    assert auth['expected_old_Source']==50 and auth['expected_new_Source']==51
    assert checked(auth['helper_ref'])==Path(__file__).resolve()
    gp=checked(auth['actual_process_guard_ref']); gr=checked(auth['actual_process_guard_receipt_ref'])
    gs=importlib.util.spec_from_file_location('_Root_FIRE70_Source51_guard',gp)
    guard=importlib.util.module_from_spec(gs); gs.loader.exec_module(guard)
    assert Path(guard.RECEIPT).resolve()==gr and guard.SHA==auth['actual_process_guard_receipt_ref']['sha256']
    guard.no_financial_process()
    entry=read(auth['entry_proposal_result_ref']); ea=read(auth['entry_proposal_archive_ref'])
    assert ea['status']=='passed'; same(ea['proof_ref'],auth['entry_proposal_result_ref'])
    assert entry['status']=='frozen_entry_proposal_only_NOT_Source_admission_representative_or_funds'
    assert entry['admittedSource51'] is False and entry['funds'] is False
    eq=read(entry['Root_actual_request_ref'])
    assert eq['schema']=='FIRE70_Source51_finite_ten_Root_entry_proposal_request_v1' and eq['author']=='/root'
    assert eq['helper_ref']['sha256']==ENTRY_HELPER_SHA; checked(eq['helper_ref'])
    for flag in ('Parentactualread','Root_actual_source_canonical_and_route_read','Root_actual_finite_ten_Pure_and_all_inputs_read',
                 'Root_actual_Source50_remaining9_all_formally_bound_read','Root_unique_Python_window_verified'):
        assert eq[flag] is True,flag
    same(entry['Root_actual_request_ref'],auth['entry_proposal_request_ref'])
    dependencies={}
    for prefix in ('actual64_CAS','actual_source_canonical','actual_Root_route_adoption','actual_finite_ten_Pure'):
        # Route adoption uses adoption_ref, while the other three use result_ref.
        rk=prefix+'_ref' if prefix=='actual_Root_route_adoption' else prefix+'_result_ref'
        ak=prefix+'_archive_ref'; dependencies[prefix]=read(eq[rk]); da=read(eq[ak])
        assert da['status']=='passed'; same(da['proof_ref'],eq[rk])
    recovery=dependencies['actual64_CAS']; canonical=dependencies['actual_source_canonical']; pure=dependencies['actual_finite_ten_Pure']
    assert recovery['status']=='passed_all64_original_SHA_bytes_restored_PENDING_Root_source_check_and_archive'
    assert recovery['original_ref_count']==recovery['restored_count']==64 and recovery['unrestored_count']==0
    assert canonical['status']=='passed_canonical_structures_and_explicit_bytes_PENDING_Root_route_adoption' and canonical['source_SHA_errors']==[]
    assert canonical['native_count']==197 and canonical['catalog_count']==212 and canonical['direction_count']==859
    route=dependencies['actual_Root_route_adoption']; assert route['author']=='/root' and route['status']=='approved_original_native197_route_source_only'
    assert pure['status']=='passed_actual_Pure_only_not_Source_or_funds' and pure['cell_count']==10 and pure['distinct_full_CIDs']==5 and pure['direction_count']==50
    assert pure['financial_calls']==pure['new_accounts']==pure['new_Source']==pure['central_research_writes']==0 and pure['before_equals_after'] is True
    pq=read(pure['request_ref'])
    new=read(entry['proposed_mandate_ref']); provider=read(entry['provider_ref']); cases=read(entry['scope_ref'])
    assert cases==pq['cases'] and len(cases)==10 and len({c['candidate_id'] for c in cases})==5
    assert new==read(pq['actual_proposed_mandate_ref']) and provider==read(pq['actual_proposed_provider_ref'])
    assert auth['archive_helper_ref']['sha256']=='1a848350555b6711ec86187524771a0cec7e3fb4486fc17690f81355bdad8926'
    checked(auth['archive_helper_ref'])
    sys.path.insert(0,str(P/'tools/research'/B))
    import quant_research
    assert Path(quant_research.__file__).resolve().is_relative_to(P/'src')
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import verify_provider,verify_ref,canonical_hash,runtime_identity,environment_identity
    from quant_research.runner import code_identity
    from archive_c112_and_adopt_c113 import archive
    store=CentralStore(); ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=P,store=store); ref=session.reference
    status=ledger.status(); state=status['state']; body,_,revision=session.load_session(ledger,state=state)
    stored,_,stored_revision=session.load_session(ledger,state=state,materialize_accounts=False)
    cp=auth['freshCP']; assert cp is not None
    assert status==read(cp['full_status_ref']) and body==read(cp['full_materialized_body_ref']) and stored==read(cp['full_stored_body_ref'])
    assert revision==stored_revision==cp['session_revision'] and type(revision) is str and len(revision)==64
    assert state['active_version']==50 and ledger._preflight(state)['status']=='passed'
    assert not state.get('lease') and not state.get('pending') and not body.get('pending')
    assert not any(t['status'] in ('planned','running','retryable') for t in state['trials'].values())
    assert body['status']=='active' and body['scope']=='historical_supplement'
    assert body['run_id']==cp['run_id'] and body['started_at']==cp['started_at']=='2026-10-08T17:18:22.145144+00:00'
    old=ledger.mandate(state); assert old==read(cp['full_mandate_ref'])
    assert new=={**old,'benchmarks':{**old['benchmarks'],old['target']:provider}}
    assert new['execution']['initial_cash']==1000000.0 and new['lane']=='bank_fire_cashflow'
    assert code_identity()==cp['code_identity']==pq['current_code_identity']
    assert runtime_identity()==cp['runtime_identity']==pq['current_runtime_identity']==state['versions'][50]['runtime']
    assert environment_identity()==cp['environment_identity']==pq['current_environment_identity']==state['versions'][50]['environment']
    assert len(runtime_identity())==71
    for c in cases:
        assert not any(s['candidate_id']==c['candidate_id'] and s['window']==c['window'] for s in body['comparisons'])
    # Already bound Source50 nine must remain actual completed deliveries in this fresh full body.
    for r in eq['actual_Source50_remaining9_binding_refs']:
        bound=read(r['result_ref']); arc=read(r['archive_ref']); assert arc['status']=='passed'; same(arc['proof_ref'],r['result_ref'])
        assert bound['status']=='passed' and bound['completed_added']==1
        actual=[d for d in body['deliveries'] if d.get('comparison_id')==bound['comparison_id'] and d['status']=='completed' and d.get('economic_review_ref')]
        assert len(actual)==1
    assert len(eq['actual_Source50_remaining9_binding_refs'])==9
    def refs_in(v):
        if isinstance(v,dict):
            if 'path' in v and 'sha256' in v: yield v
            else:
                for n in v.values(): yield from refs_in(n)
        elif isinstance(v,list):
            for n in v: yield from refs_in(n)
    for desc in new['benchmarks'].values(): verify_provider(desc,P)
    if new.get('qualification'): verify_provider(new['qualification'],P)
    for r in refs_in(new): verify_ref(r,P)
    leaf=auth['destination_leaf']; assert leaf.startswith('Root-FIRE70-Source51-source-only-') and '/' not in leaf and '\\' not in leaf
    out=Path(store.archive_root)/'quant_research/working'/B/leaf; assert not out.exists(); out.mkdir()
    revised=resumed=False; tick=time.perf_counter()
    try:
        write_json(out/'authorization.json',auth)
        write_json(out/'old-Source50-mandate.json',old); write_json(out/'proposed-Source51-mandate.json',new)
        write_json(out/'before-full-checkpoint.json',{'status':status,'body':body,'stored':stored,'session_revision':revision})
        inputs=[ar,ref(__file__),*list(refs_in(auth)),entry['provider_ref'],entry['proposed_mandate_ref'],entry['scope_ref'],ref(out/'authorization.json')]
        archive(store,inputs,Path(store.archive_root)/'quant_research/period_readbacks'/B/(leaf+'-inputs'),out/'inputs-archive.json',{'proof_ref':ref(out/'authorization.json'),'new_funds':0})
        guard.no_financial_process(); now=ledger.status(); nb,_,nr=session.load_session(ledger,state=now['state'])
        assert now==status and nb==body and nr==revision and ledger._preflight(now['state'])['status']=='passed'
        assert code_identity()==cp['code_identity'] and runtime_identity()==cp['runtime_identity'] and environment_identity()==cp['environment_identity']
        receipt=ledger.revise({'mandate':new,'reason':'Root FIRE70 finite five original fullCID/two years; exact native197 saved-stream route, original economic contract/runtime/exposure unchanged. No funds.', 'authorization_ref':ref(out/'authorization.json')})
        revised=True; write_json(out/'revise-receipt.json',{k:receipt[k] for k in ('sequence','sha256','result')})
        session.prepare_session(ledger,run_id=body['run_id'],resume=True); resumed=True
        after=ledger.status(); final,_,fr=session.load_session(ledger,state=after['state'])
        assert after['state']['active_version']==51 and ledger.mandate(after['state'])==new
        assert after['state']['versions'][50]==state['versions'][50]
        assert after['state']['versions'][51]['runtime']==cp['runtime_identity'] and after['state']['versions'][51]['environment']==cp['environment_identity']
        for name,value in body.items():
            if name not in ('history_ref','mandate_sha256','runtime_location'): assert final.get(name)==value,name
        pf=ledger._preflight(after['state']); assert pf['status']=='passed'
        assert not after['state'].get('lease') and not after['state'].get('pending') and not final.get('pending')
        write_json(out/'result.json',{'schema':'fire70_Source51_source_only_activation_result_v1','status':'passed_Source51_finite_ten_STOP_before_representative',
            'Source_version':51,'Source51_full_preflight':pf,'provider_ref':entry['provider_ref'],'scope_ref':entry['scope_ref'],
            'entry_proposal_result_ref':auth['entry_proposal_result_ref'],'source_authorization_ref':ar,'pure_request_ref':read(eq['actual_finite_ten_Pure_result_ref'])['request_ref'],
            'pure_result_ref':eq['actual_finite_ten_Pure_result_ref'],'pure_archive_ref':eq['actual_finite_ten_Pure_archive_ref'],
            'proposed_mandate_ref':entry['proposed_mandate_ref'],'run_id':final['run_id'],'started_at':final['started_at'],
            'session_revision':fr,'after_ledger_sha256':after['sha256'],'new_funds':0,'new_accounts':0,
            'old1872_replays':0,'representative_passed':False,'scientific_promotion':False,'production_change':False})
    except BaseException:
        write_json(out/'failure.json',{'traceback':traceback.format_exc(),'revised':revised,'resumed':resumed,'auto_retry_or_Source_restore':False,'financial_calls':0}); raise
    finally:
        write_json(out/'clock.json',{'wall_seconds':time.perf_counter()-tick,'revised':revised,'resumed':resumed,'manual_seconds':None,'financial_calls':0})
    archive(store,[ref(p) for p in out.iterdir() if p.is_file()],Path(store.archive_root)/'quant_research/period_readbacks'/B/(leaf+'-result'),out/'archive.json',{'proof_ref':ref(out/'result.json'),'new_funds':0})
    print(json.dumps({'result_ref':ref(out/'result.json'),'archive_ref':ref(out/'archive.json'),'STOP_before_representative':True}),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--Root-activate-source-only',action='store_true'); ap.add_argument('--parent-request'); ap.add_argument('--request-sha'); args=ap.parse_args()
    if not args.Root_activate_source_only: print('DEFAULT STOP: no Source/Central/API/funds imports or calls')
    else:
        assert args.parent_request and args.request_sha; main(args)
