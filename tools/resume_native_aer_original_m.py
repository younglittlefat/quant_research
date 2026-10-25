"""Root resumes one diagnosed original M at its retained path, without new stages."""
import argparse
from copy import deepcopy
from pathlib import Path
import os
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json,write_json,Snapshot,RunStore
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from run_native_aer_batch import read, removed_process_guard_scope, preload_original_aer, check_code_boundary


def diagnosed_interruption(failure, q, cell):
    """Accept the retained SQL diagnosis or a proved pre-comparison interruption."""
    assert failure['item']==q['item'] and failure['delivery_comparison_id']==cell['comparison_id']
    assert failure['automatic_retry'] is False
    if 'Lost connection to MySQL server during query' in failure.get('traceback', ''):
        return False
    assert failure['schema']=='Root_original_M_owner_interruption_v1'
    assert failure['status']=='STOP' and failure['stage']=='batch_M_before_comparison'
    assert failure['completed_accounts_preserved'] is True and failure['owner_observed_absent'] is True
    proof=read(failure['authoritative_readonly_ref'])
    assert proof['author']=='/root' and proof['financial_calls']==proof['central_writes']==0
    assert proof['Source']==q['expected_Source'] and proof['head']==q['expected_head']
    assert proof['ledger_lease'] is None and proof['pending'] is None
    assert proof['selected_comparisons']==proof['selected_deliveries']==[]
    return True


def main(path):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore,read_evidence_operation
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity,environment_identity
    from quant_research.continuity.models import period_aer_batch,period_aer_source
    q=read_json(path)
    assert q['schema']=='Root_retained_original_M_recovery_v1' and q['author']=='/root'
    assert q['automatic_retry'] is False and q['maximum_cells']==1 and q['max_workers']==3 and q['subagents']==0
    check_code_boundary(q['code_boundary_policy_ref'],Path.cwd())
    preload_original_aer(q['financial_source_check_ref'])
    out=nas_output(q['output_root'])
    assert not out.exists() and '\\tests\\' not in str(out).lower()
    out.mkdir(parents=True)
    (out/'executed-original-M-recovery.py').write_bytes(Path(__file__).read_bytes())
    write_json(out/'input-ref.json',reference(path))
    frozen=read(q['preparation_ref'])
    cell=next(row for row in frozen['cells'] if row['item']==q['item'])
    failure=read(q['diagnosed_failure_ref'])
    interrupted=diagnosed_interruption(failure,q,cell)
    original_root=nas_output(q['saved_M_output_root'])/q['item']/'campaign'
    plan_path=original_root/'adaptive_etf_rotation/plan.json'
    assert read(frozen['Pure_ref']) and read(cell['plan_ref'])==read_json(plan_path)
    config=deepcopy(read(q['context_template_ref']))
    config['purpose']='research'
    config['parameters'].update(account_cache=q['account_cache'],
        numeric_function_bounds=q.get('numeric_function_bounds',[20,114]),account_tables=q['account_tables'])
    config['dependencies']['selector']=dict(module_ref=q['selector_ref'],function='prepare')
    config['dependencies']['numeric']=dict(module_ref=q['numeric_ref'],function='numeric')
    stage=config['cells'][0]['stages'][0]
    write_json(out/'context-request.json',dict(author='/root',diagnosed_failure_ref=q['diagnosed_failure_ref'],financial_calls_authorized=True,item=q['item']))
    stage.update(module_ref=reference(period_aer_batch.__file__),request_ref=reference(out/'context-request.json'),
        function_ref=dict(module=period_aer_batch.__name__,function='compute_batch',stage_version=period_aer_batch.STAGE_VERSION))
    write_json(out/'context-spec.json',config)
    ctx=StageContext(config,config['cells'][0],stage)
    began=time.perf_counter()
    with removed_process_guard_scope(q['external_process_policy_ref']),authorized_batch(q['policy_ref'],q['compute_observation_root'],
        defer_M_deliveries=True,lane='adaptive_etf_rotation'),ctx.import_paths(stage.get('python_paths',())),read_evidence_operation():
        guard=ctx.module('guard')
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        guard.no_financial_process()
        central=CentralStore()
        health=[]
        # Both observed failures had an unknown SQL outcome. Establish a new
        # responsive connection before reconciling the authoritative records;
        # never replay the failed transaction or assume its COMMIT failed.
        for query in ("SELECT 1", "SHOW GLOBAL STATUS WHERE Variable_name IN ('Threads_running','Threads_connected','Innodb_row_lock_current_waits','Innodb_row_lock_waits','Innodb_log_waits','Innodb_data_pending_fsyncs','Innodb_data_pending_writes')"):
            tick=time.perf_counter()
            with central.connection() as connection,connection.cursor() as cursor:
                cursor.execute(query)
                rows=cursor.fetchall()
            health.append(dict(query=query,rows=rows,wall_seconds=time.perf_counter()-tick))
        assert health[0]['rows']==((1,),)
        with central.connection() as connection,connection.cursor() as cursor:
            cursor.execute('SHOW FULL PROCESSLIST')
            commits=[dict(id=r[0],command=r[4],seconds=r[5],state=r[6]) for r in cursor.fetchall()
                     if r[6]=='waiting for handler commit']
        write_json(out/'SQL-recovery-read-preflight.json',dict(status='passed_fresh_connection_and_read_commit',
            observations=health,pending_server_commits=commits,production_business_writes=0,automatic_query_retry=False,
            prior_write_outcome='Must reconcile exact authoritative registration below; not inferred from timeout.'))
        assert not any(r['seconds']>=90 for r in commits), 'unresolved server COMMIT: preserve and reconcile before resuming'
        ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=Path.cwd(),store=central)
        state=ledger.status()['state']
        assert state['active_version']==q['expected_Source']==frozen['checkpoint']['Source_version']
        assert state['versions'][state['active_version']]['runtime']==runtime_identity()
        assert state['versions'][state['active_version']]['environment']==environment_identity()
        for row in read(q['financial_source_check_ref'])['files']:
            assert reference(row['path'])['sha256']==row['baseline_sha256']
        assert ledger._preflight(state)['status']=='passed'
        utility=ctx.module('utility')
        status,body,before=utility.point(ledger)
        assert body['provider_execution_ref']==frozen['binding_ref'] and not body.get('pending') and not state.get('lease')
        plan_ref=reference(plan_path)
        registered=[row for row in body['campaigns'] if row['plan_ref']['sha256']==plan_ref['sha256']]
        assert len(registered)<=1 and (not registered or registered[0]['plan_ref']==dict(path=plan_ref['path'],sha256=plan_ref['sha256']))
        if interrupted:
            # This branch cannot turn a submitted worker or an unknown account
            # into a fresh job.  It only rejoins the unchanged original runner
            # before its first comparison registration, at the registered path.
            from quant_research.adapters.performance_gate import PerformanceGate
            assert status['sha256']==q['expected_head']
            binding=read(frozen['binding_ref']);profile=read(binding['profile_ref'])
            inventory=read(binding['jobs_ref']);entry=inventory['comparisons'][cell['comparison_id']]
            assert registered and not any(row['comparison_id']==cell['comparison_id'] for row in body['comparisons'])
            assert not list((original_root/'_accounts/accounts').glob('*/manifest.json'))
            gate=PerformanceGate(profile['gate_root'])
            for job_ref in entry['jobs'].values():
                job=read(job_ref);group=profile['groups'][job['model_key']]
                folder=gate._folder(group['lane'],group['comparable_key'])
                assert not read_json(folder/'state.json')['state']['pending'], 'drain the existing batch owner first'
                worker_root=Path(profile['output_root'])/job['job_id']
                assert not worker_root.exists(), 'submitted worker needs its original saved-resume protocol'
            write_json(out/'pre-comparison-interruption-preflight.json',dict(status='passed',
                registered_plan_ref=plan_ref,comparison_registered=False,worker_dispatches=0,
                original_accounts_present=False,successful_accounts_not_recomputed=True))
        write_json(out/'reconciled-central-registration.json',dict(status=(
            'passed_fresh_authoritative_read_after_owner_interruption' if interrupted else
            'passed_fresh_authoritative_read_after_query_timeout'),
            checkpoint=before,retained_plan_ref=plan_ref,campaign_registered=bool(registered),
            comparison_registered=any(row['comparison_id']==cell['comparison_id'] for row in body['comparisons']),
            original_query_failure_ref=q['diagnosed_failure_ref'],new_attempt_from_known_state=True,
            no_unknown_commit_assumed_success=True))
        pure=read(frozen['Pure_ref'])
        with Snapshot.reuse_scope():
            prepared=period_aer_source.prepare_cell(ctx,ledger,status,body,pure,q['item'],q['selector_ref'])
            assert prepared['native']==cell['native'] and prepared['base']==cell['true_Base']
            if q.get('prewrite_only'):
                write_json(out/'result.json',dict(status='passed_retained_original_M_write_barrier',
                    item=q['item'],comparison_id=cell['comparison_id'],Source=state['active_version'],
                    actual_runtime=runtime_identity(),original_campaign_root=str(original_root),
                    registered_plan_ref=plan_ref,native=prepared['native'],true_Base=prepared['base'],
                    financial_source_check_ref=q['financial_source_check_ref'],
                    financial_calls=0,production_business_writes=0,automatic_retry=False,
                    wall_seconds=time.perf_counter()-began))
                return
            if interrupted:
                barrier=read(q['write_barrier_ref'])
                assert barrier['status']=='passed_retained_original_M_write_barrier'
                assert barrier['financial_calls']==barrier['production_business_writes']==0
                assert barrier['item']==q['item'] and barrier['comparison_id']==cell['comparison_id']
                assert barrier['Source']==state['active_version'] and barrier['actual_runtime']==runtime_identity()
                assert barrier['original_campaign_root']==str(original_root) and barrier['registered_plan_ref']==plan_ref
                assert barrier['native']==prepared['native'] and barrier['true_Base']==prepared['base']
                assert barrier['financial_source_check_ref']==q['financial_source_check_ref']
            if q.get('full_original_runner_fixture_ref'):
                proof=read(q['full_original_runner_fixture_ref'])
                assert proof['status']=='passed_full_original_runner_N_PUBLIC_and_downstream'
                assert proof['production_writes']==proof['new_production_closed']==0
                assert proof['actual_runtime']==runtime_identity()
                assert proof['original_runner_all_cells_terminal'] is True
                assert q['item'] in proof['completed_items'], 'Failed fixture cells remain STOP'
                private_prepared=read(proof['preparation_ref'])
                private_cell=next(row for row in private_prepared['cells'] if row['item']==q['item'])
                assert private_cell['native']==cell['native'] and private_cell['true_Base']==cell['true_Base']
                isolation=read(proof['readonly_input_recovery_ref'])
                assert isolation['production_input_directory_creations']==0 and isolation['source_objects_have_no_write_methods']
                source_root=Path(q['full_original_runner_fixture_ref']['path']).parent/'M-N'/q['item']/'campaign/_accounts'
                assert source_root.is_dir() and '\\tests\\round13\\' in str(source_root).lower()
                source=SimpleNamespace(root=source_root)
                source.verify_account_files=lambda name,identity:RunStore.verify_account_files(source,name,identity)
                destination=RunStore(q['account_cache'])
                copied=[]
                for aid,row in {r['account_id']:r for r in {**cell['native'],**cell['true_Base']}.values()}.items():
                    manifest=source.verify_account_files(aid,row['identity'])
                    assert set(manifest['tables'])==set(q['account_tables']) and manifest['audit']['status']=='passed'
                    destination.copy_account_from(source,aid,row['identity'])
                    origin=reference(source_root/'accounts'/aid/'manifest.json')
                    actual=reference(destination.root/'accounts'/aid/'manifest.json')
                    assert origin['sha256']==actual['sha256'] and origin['bytes']==actual['bytes']
                    copied.append(dict(account_id=aid,source_manifest_ref=origin,production_cache_manifest_ref=actual))
                write_json(out/'qualified-original-NI-cache-reuse.json',dict(status='passed_exact_NI_and_original_seven_books',
                    fixture_full_chain_ref=q['full_original_runner_fixture_ref'],accounts=copied,
                    financial_replays=0,formal_PUBLIC=0,new_closed_cells=0))
            result_path=original_root/'adaptive_etf_rotation/items'/q['item']/'result.json'
            write_json(out/'ready-for-original-M.json',dict(item=q['item'],result_already_present=result_path.exists(),
                original_campaign_root=str(original_root),full_NI_exact=True,checkpoint=before))
            if result_path.exists():
                result=read_json(result_path)
                assert result['status']=='completed' and result['delivery_comparison_id']==cell['comparison_id']
                cache=RunStore(original_root/'_accounts')
                for row in {**cell['native'],**cell['true_Base']}.values():
                    _,manifest=cache.load_account(row['account_id'],row['identity'],required=True)
                    assert manifest['audit']['status']=='passed'
                session.record_delivery(ledger,item_id=cell['comparison_id'],comparison_id=cell['comparison_id'],
                    classification=read(cell['plan_ref'])['feasibility'][q['item']]['classification'],status='completed',result_ref=reference(result_path))
                M_seconds=0.0
            else:
                tick=time.perf_counter()
                with session.session_scope(ledger):
                    runner.run_campaign(prepared['adapter'],original_root,feasibility=read(cell['feasibility_ref']),account_cache=q['account_cache'])
                M_seconds=time.perf_counter()-tick
            result=read_json(result_path)
            assert result['status']=='completed' and result['delivery_comparison_id']==cell['comparison_id']
            assert read_json(plan_path)==read(cell['plan_ref'])
        write_json(out/'result.json',dict(status='passed_retained_original_M_recovery',item=q['item'],
            M_result_ref=reference(result_path),original_M_machine_seconds=M_seconds,wall_seconds=time.perf_counter()-began,
            original_frozen_plan_preserved=True,financial_source_changes=0,formal_PUBLIC=0,new_closed_cells=0,
            diagnosed_failure_ref=q['diagnosed_failure_ref'],automatic_retry=False,successful_accounts_not_recomputed=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True,type=Path)
    args=parser.parse_args()
    try:
        main(args.input)
    except BaseException as error:
        import traceback
        q=read_json(args.input)
        root=nas_output(q['output_root'])
        root.mkdir(parents=True,exist_ok=True)
        write_json(root/('STOP-'+str(time.time_ns())+'.json'),dict(error_type=type(error).__name__,error=str(error),
            traceback=traceback.format_exc(),automatic_retry=False,completed_accounts_preserved=True))
        raise
