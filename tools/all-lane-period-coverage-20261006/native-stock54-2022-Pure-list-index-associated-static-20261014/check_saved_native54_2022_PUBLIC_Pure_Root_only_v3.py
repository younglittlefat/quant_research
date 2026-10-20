"""Root-only PUBLIC Pure on one saved native54/2022 input scope. Default STOP.
No source revision, campaign/ledger registration, account execution or NAS write.
Exact old reference transport may use the established readonly Central CAS resolver.
"""
from pathlib import Path
import argparse,hashlib,json,os,time,traceback
from datetime import datetime
P=Path('D:/git/quant-research-period-coverage-20261006')
B='all-lane-period-coverage-20261006'
CID='b9dba62b3f0036504d6d3b96b3612bd3c712a5ca275df8d3d3fc6e28445063aa'

def checked(r):
    assert isinstance(r,dict) and set(r) in ({'path','sha256'},{'path','sha256','bytes'})
    p=Path(r['path']);h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    assert h.hexdigest()==r['sha256'] and ('bytes' not in r or p.stat().st_size==r['bytes'])
    return p

def read(r):return json.loads(checked(r).read_text('utf-8-sig'))
def ref(p):
    p=Path(p).resolve();return {'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}

def main(args):
    assert Path.cwd().resolve()==P.resolve() and Path(os.environ['PYTHONPATH']).resolve()==(P/'src').resolve()
    auth_ref=json.loads(args.parent_request_ref);auth=read(auth_ref)
    assert auth['schema']=='native54_01_2022_Root_PUBLIC_Pure_request_v1' and auth['author']=='/root'
    assert auth['helper_ref']==ref(__file__)
    assert all(auth[k] is True for k in ('Root_Pure_only_authorized','Root_full_packet_read','Root_unique_Python_window_verified','Root_exact_same_SHA_CAS_read_allowed','fresh_full_state_and_materialized_body_actual','no_lease_or_pending_actual'))
    assert all(auth[k] is False for k in ('financial_authorized','Source_change_authorized','Central_ledger_write_authorized','NAS_write_authorized'))
    checked(auth['actual_process_window_proof_ref']);cp_proof=read(auth['fresh_CP_proof_ref'])
    assert cp_proof['state_ref']==auth['fresh_state_ref'] and cp_proof['materialized_body_ref']==auth['fresh_materialized_body_ref']
    assert cp_proof['revision']==auth['fresh_revision'] and auth['fresh_revision'] is not None
    assert cp_proof['Source_version']==auth['fresh_Source_version']
    assert cp_proof['state_sha256']==auth['fresh_state_sha256'] and cp_proof['body_sha256']==auth['fresh_body_sha256']
    state=read(auth['fresh_state_ref']);body=read(auth['fresh_materialized_body_ref'])
    from quant_research.core.experiment import canonical_hash
    from quant_research.runner import code_identity,frame_identity
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare,provider_dependencies
    from quant_research.continuity.period_coverage import implementation_constraints
    from quant_research.adapters.storage import Snapshot
    import numpy as np
    import pandas as pd
    assert canonical_hash(state)==auth['fresh_state_sha256'] and canonical_hash(body)==auth['fresh_body_sha256']
    assert state['active_version']==auth['fresh_Source_version']
    mandate=state['versions'][state['active_version']]['mandate']
    assert canonical_hash(mandate)==auth['current_mandate_sha256']
    assert body['run_id']=='research-period-emn-20261006' and body['started_at']==auth['original_started_at']
    assert datetime.fromisoformat(auth['original_started_at'])==datetime.fromisoformat('2026-10-06T08:00:13.106776+00:00')
    assert code_identity()==auth['current_public_code_identity'] and runtime_identity()==auth['current_runtime_identity']
    binding=read(auth['common_binding_ref']);original_plan=read(binding['original_plan_ref'])
    experiment=binding['original_experiment'];assert candidate_identity(experiment)==CID
    constraints=implementation_constraints(mandate,body,CID,P,experiment=experiment)
    assert canonical_hash(constraints)==auth['actual_implementation_constraints_sha256']
    descriptor=read(auth['descriptor_draft_ref'])
    assert descriptor['entrypoint']==auth['carrier_ref']
    assert descriptor['config']['common_binding_ref']==auth['common_binding_ref']
    descriptor['config']['Root_Pure_authorization_ref']=auth_ref
    request={'lane':'equity_market_neutral','window':binding['scope']['window'],'execution':mandate['execution'],
        'constraints':constraints,'mandate':mandate,'experiment':experiment,'runtime':auth['current_runtime_identity'],
        'implementation_checks':True,'data_refs':descriptor['reference_refs']}
    assert request['execution']['initial_cash']==1000000
    out=Path(auth['exact_new_output']).resolve()
    assert out.is_relative_to(P/'artifacts'/B) and not out.exists()
    out.mkdir();tic,cpu=time.perf_counter(),time.process_time();phase='PUBLIC_Pure';result=None
    def put(name,x):
        p=out/name;assert not p.exists();p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str,allow_nan=False)+'\n','utf-8')
    try:
        put('protocol.json',{'Root_authority_ref':auth_ref,'common_binding_ref':auth['common_binding_ref'],
            'original_plan_ref':binding['original_plan_ref'],'scope':binding['scope'],'Source_revision':0,'ledger_registration':0,'financial':0,
            'Central_transport':'Established verify_ref/resolve_evidence exact SHA readonly CAS may be used; not claimed zero Central reads'})
        prepared={}
        with Snapshot.reuse_scope(),provider_dependencies(descriptor,P,strict=True):
            for role in ('candidate','control','reverse','base_source_version','deployed_base'):
                provider=json.loads(json.dumps(descriptor));provider['config']['target_role']=role
                prepared[role]=prepare(provider,request,P,role='benchmark' if role=='deployed_base' else 'information')
            a=prepared['candidate']['adapter'];base=prepared['deployed_base']['adapter']
            assert type(a) is type(base) and all(type(z['adapter']) is type(a) for z in prepared.values())
            assert all(z['adapter'].sources==a.sources and z['adapter'].session==a.session for z in prepared.values())
            assert all(z['sessions'].equals(prepared['candidate']['sessions']) for z in prepared.values())
            Original=type(a).__mro__[1]
            old=Original(binding['original_config'],binding['scope']['window'],group='54',item_ids=['EMN54-01'])
            assert a.replay.__func__ is old.replay.__func__ and a.audit.__func__ is old.audit.__func__ and a._crop.__func__ is old._crop.__func__
            original_rows=[]
            for role in ('candidate','control','reverse','base_source_version'):
                prior,details=old.targets(old.keys[0],old.target_directions[role]);z=prepared[role]
                pd.testing.assert_frame_equal(z['targets'],prior,check_exact=True)
                pd.testing.assert_frame_equal(z['details']['receipt'],details['receipt'],check_exact=True)
                assert z['details']['decisions'].equals(details['decisions'])
                original_rows.append({'role':role,'targets':frame_identity(prior),'receipt':frame_identity(details['receipt']),'decisions':list(map(str,details['decisions']))})
            seven=('open','close','pre_close','volume','adv20','up_limit','down_limit')
            assert set(a.market.arrays)==set(old.market.arrays)==set(seven)
            assert a.market.calendar.equals(old.market.calendar) and a.market.codes==old.market.codes
            for k in seven:
                x,y=a.market.arrays[k],old.market.arrays[k]
                assert x.shape==y.shape and x.dtype==y.dtype and np.array_equal(x,y,equal_nan=True)
            assert a.market.actions==old.market.actions and a.market.action_issues==old.market.action_issues and a.market.suspensions==old.market.suspensions
            assert a.market.delisted==old.market.delisted and a.market.pauses==old.market.pauses and a.execution_units==old.execution_units=='a_share_board_v1'
            assert a.initial_cash==old.initial_cash==1000000 and a.slot_limit==old.slot_limit==50
            daily=prepared['deployed_base'];records=read(binding['daily_inputs']['decisions_ref'])
            raw=pd.read_parquet(checked(binding['daily_inputs']['target_ref']));receipt=pd.read_parquet(checked(binding['daily_inputs']['receipt_ref']))
            assert len(records)==len(receipt)==243
            for record,row in zip(records,receipt.itertuples()):
                assert pd.Timestamp(record['formation_date'])==row.formation_date and pd.Timestamp(record['visible_asof'])==row.visible_asof
                assert record['status']==row.status
                actual=raw[pd.to_datetime(raw.formation_date).eq(row.formation_date)]
                if row.status=='blocked':
                    assert record['target_weights']=={} and (actual.empty or actual.target_weight.isna().all())
                else:
                    assert len(actual)==50 and record['target_weights']=={str(z.ts_code):float(z.target_weight) for z in actual.itertuples()}
            pd.testing.assert_frame_equal(daily['details']['receipt'],receipt,check_exact=True)
            passed=pd.DatetimeIndex(receipt.loc[receipt.status.eq('passed'),'formation_date'])
            effective=raw[pd.to_datetime(raw.formation_date).isin(passed)].copy()
            pd.testing.assert_frame_equal(daily['targets'],effective,check_exact=True)
            values,dates=a.source_projection(a.keys[0]);codes=set()
            for name,frame in values.items():
                if name.startswith('targets/'):codes.update(frame.loc[frame.target_weight.ne(0),'ts_code'])
            assert codes<=set(a.market.codes)
            source_metadata={name:({'frame_sha256':frame_identity(v)} if isinstance(v,pd.DataFrame) else {'literal_value':v}) for name,v in values.items()}
            summaries={role:{'actual_class':type(z['adapter']).__name__,'sources':z['adapter'].sources,'session':z['adapter'].session,
                'targets':frame_identity(z['targets']),'receipt':frame_identity(z['details']['receipt']),
                'decisions':list(map(str,z['details']['decisions'])),'implementation':z['details'].get('_implementation_check')} for role,z in prepared.items()}
        phase='saved_metadata_unchanged'
        for r in (auth['fresh_state_ref'],auth['fresh_materialized_body_ref'],auth['fresh_CP_proof_ref'],auth['actual_process_window_proof_ref']):checked(r)
        assert code_identity()==auth['current_public_code_identity'] and runtime_identity()==auth['current_runtime_identity']
        result={'schema':'native54_01_2022_actual_PUBLIC_Pure_only_v1','status':'actual_Pure_checks_complete_PENDING_Root_source_decision_not_account_admission',
            'scope':binding['scope'],'fresh_Source_version':auth['fresh_Source_version'],'original_four_streams_exact':original_rows,
            'prepared_roles':summaries,'complete_source_projection':source_metadata,'required_execution_codes':sorted(codes),
            'actions_in_projection':values['execution/actions'],'action_issues_in_projection':values['execution/action_issues'],
            'suspensions_in_projection':values['execution/suspensions'],'daily_attempted':len(receipt),'daily_passed':int(receipt.status.eq('passed').sum()),
            'daily_blocked':int(receipt.status.eq('blocked').sum()),'raw_daily_rows':len(raw),'effective_daily_rows':len(effective),
            'seven_arrays_original_shape_dtype_values_exact':True,'units':'a_share_board_v1 original inherited native rules; no volume unit conversion',
            'Source_change':0,'ledger_writes':0,'financial_calls':0,'new_periods':0,'new_registered_comparisons':0,
            'Root_Source_adopted':False,'rights_or_firstPIT_certification':False,'scientific_promotion':False,
            'Central_readonly_CAS_transport':'possible for exact original missing literals; actual resolver receipt remains Root evidence, not a zero-read claim'}
        put('result.json',result)
    except BaseException:
        put('failure.json',{'phase':phase,'traceback':traceback.format_exc(),'automatic_retry':False,'financial_calls':0,'Source_changes':0});raise
    finally:
        put('clock.json',{'phase':phase,'wall_seconds':time.perf_counter()-tic,'CPU_seconds':time.process_time()-cpu,'human_seconds':None,'financial_calls':0})

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--Root-Pure-only',action='store_true');parser.add_argument('--parent-request-ref');args=parser.parse_args()
    if not args.Root_Pure_only:print('DEFAULT STOP: no research imports, PUBLIC preparation, Source or account execution')
    else:assert args.parent_request_ref;main(args)