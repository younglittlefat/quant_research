"""Adopt an actually qualified cached finite Base through the original API."""
import argparse
from pathlib import Path
import time

from quant_research.adapters.storage import read_json, write_json, json_value, RunStore
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.contracts import verify_ref, runtime_identity
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.process_guard import wait_for_original_guard
from quant_research.continuity.batch_policy import authorized_batch


def main(input_path):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore, read_evidence_operation
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.models import period_aer_source
    from quant_research.continuity.representative import validate_delivery
    q = read_json(input_path)
    assert q['author'] == '/root' and q['maximum_new_accounts'] == 0
    from run_native_aer_batch import preload_original_aer
    preload_original_aer(q['financial_source_check_ref'])
    read = lambda ref: read_json(verify_ref(ref, Path.cwd()))
    out = nas_output(q['output_root'])
    assert '\\tests\\' not in str(out).lower() and not out.exists()
    out.mkdir(parents=True)
    (out/'executed-adoption.py').write_bytes(Path(__file__).read_bytes())
    proof, downstream = read(q['fixture_guard_proof_ref']), read(q['fixture_downstream_proof_ref'])
    runtime = runtime_identity()
    assert proof['status'] == 'passed_actual_finite_seven_steps_and_original_runner_write_barrier'
    assert proof['original_runner_guard_reached'] is proof['all_seven_original_tables_exact'] is True
    assert proof['actual_runtime'] == downstream['actual_runtime'] == runtime
    assert downstream['status'] in ('passed_saved_N_and_batch_PUBLIC_all_downstream',
        'passed_combined_Src_recovery_PUBLIC_and_original_native_closure')
    assert proof['production_writes'] == downstream['production_writes'] == 0
    if downstream['status']=='passed_saved_N_and_batch_PUBLIC_all_downstream':
        assert downstream['all_saved_N_fields_exact'] is True
    else:
        migration=read(q['saved_N_full_fields_proof_ref'])
        assert migration['all_fields_exact'] and migration['production_writes']==migration['financial_replays']==0
        assert migration['candidate_ref']==downstream['batch_entry_ref'] and migration['N_core_ref']==downstream['N_entry_ref']
        assert downstream['original_first10_terminal'] and downstream['actual_common_src_entry_exercised']
    config = read(q['context_spec_ref'])
    ctx = StageContext(config, config['cells'][0], config['cells'][0]['stages'][0])
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda: wait_for_original_guard(guard, out/'external-guard-STOPs')
    check_guard()
    u = ctx.module('utility')
    ledger = MySQLResearchLedger(u.LANE, workspace=Path.cwd(), store=CentralStore())
    started = time.perf_counter()
    with ctx.import_paths(ctx.stage.get('python_paths', ())), read_evidence_operation(), \
         authorized_batch(q['policy_ref'], out/'flow', defer_M_deliveries=True, lane=u.LANE):
        status, body, checkpoint = u.point(ledger)
        assert status['state']['active_version'] == q['Source']
        assert status['sha256'] == q['expected_head'] and status['sequence'] == q['expected_sequence']
        assert status['state']['versions'][q['Source']]['runtime'] == runtime
        assert not body.get('pending') and not status['state']['lease']
        frozen = read(q['batch_preparation_ref'])
        assert body['provider_execution_ref'] == frozen['binding_ref']
        write_json(out/'before-body.json', body, compact=True)
        for row in read(q['financial_source_check_ref'])['files']:
            assert reference(row['path'])['sha256'] == row['baseline_sha256']
        if q.get('registered_saved_input_ref'):
            from copy import deepcopy
            from quant_research.continuity.execution import prepare
            from quant_research.continuity.contracts import environment_identity
            from quant_research.continuity.provider_pool import _selected_original_implementation_check
            job=read(q['registered_saved_input_ref'])
            request=deepcopy(job['request'])
            request.update(runtime=runtime,environment=environment_identity())
            prepared=prepare(job['provider'],request,Path.cwd(),role='deployed')
            cell=next(row for row in frozen['cells'] if row['item']==q['item'])
            assert any(row['comparison_id']==cell['comparison_id'] for row in body['comparisons'])
            selected=read(cell['pool_inventory']['jobs'][q['Base_target_key']])
            target,details=prepared['adapter'].targets(selected['selection']['key'],selected['selection']['direction'])
            details=_selected_original_implementation_check(prepared,selected,target,details)
            prepared['targets']={q['Base_target_key']:(target,details)}
            prepared['base']=cell['true_Base']
        else:
            pure = read(frozen['Pure_ref'])
            prepared = period_aer_source.prepare_cell(ctx, ledger, status, body, pure, q['item'], ctx.ref('selector'))
        adapter = prepared['adapter']
        assert type(adapter).__name__ == 'FiniteC889PeriodAER'
        targets, details = prepared['targets'][q['Base_target_key']]
        ni = json_value(runner.account_identity(adapter, targets, details, cost=1.0, delay=1, withdrawal=False))
        aid = runner.canonical_hash(ni)
        assert aid == proof['account_id'] and ni == read(proof['identity_ref'])
        assert prepared['base']['base:candidate'] == dict(account_id=aid, identity=ni)
        source = RunStore(proof['reference_account_root'])
        source.verify_account_files(aid, ni)
        assert reference(source.root/'accounts'/aid/'manifest.json') == proof['reference_manifest_ref']
        replica = RunStore(out/'delivery/accounts')
        replica.copy_account_from(source, aid, ni)
        def forbidden(*args, **kwargs):
            raise AssertionError('successful finite Base cannot be replayed')
        adapter.replay = forbidden
        receipt_ref = validate_delivery(lambda:dict(adapter=adapter, targets=targets, details=details),
            root=out/'delivery', reference_root=source.root,
            reference_account=dict(account_id=aid, identity=ni,
                                   manifest_sha256=proof['reference_manifest_ref']['sha256']),
            cost=1.0, delay=1, store=ledger.store, bindings=dict(
                schema='Root_actual_finite_Base_production_representative_v1', input_ref=reference(input_path),
                fixture_guard_proof_ref=q['fixture_guard_proof_ref'],
                fixture_downstream_proof_ref=q['fixture_downstream_proof_ref'],
                full_NI_exact=True, financial_replays=0))
        receipt = session.validate_representative(receipt_ref, Path.cwd(), adapter=adapter)
        assert receipt['adapter_engine'] == 'FiniteC889PeriodAER' and receipt['account_refs'][0]['reused'] is True
        assert u.point(ledger) == (status, body, checkpoint)
    check_guard()
    # Publish this already successful exact account through the existing cache
    # API; the production campaign must reuse it rather than recompute its NI.
    RunStore(u.CACHE).copy_account_from(source, aid, ni)
    write_json(out/'seven-steps-ready.json', dict(representative_ref=receipt_ref, account_id=aid,
        exact_successful_account_published_to_cache=True, new_accounts=0, Source=q['Source']))
    tick = time.perf_counter()
    session.record_validation(ledger, receipt_ref)
    recording_seconds = time.perf_counter()-tick
    after_status, after, after_cp = u.point(ledger)
    assert after_status == status and after['validation_ref'] == receipt_ref
    changed = [key for key in set(body)|set(after) if body.get(key) != after.get(key)]
    assert changed == ['validation_ref'] or set(changed) == {'validation_ref'}
    write_json(out/'result.json', dict(status='passed_actual_finite_representative_production_adoption',
        Source=q['Source'], author='/root', actual_runtime=runtime, representative_ref=receipt_ref,
        account_id=aid, original_successful_account_replayed=False, financial_calls=0, new_closed=0,
        changed_session_fields=changed, before_checkpoint=checkpoint, after_checkpoint=after_cp,
        original_record_validation_seconds=recording_seconds, wall_seconds=time.perf_counter()-started))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, type=Path)
    args = p.parse_args()
    try:
        from run_native_aer_batch import removed_process_guard_scope
        with removed_process_guard_scope(read_json(args.input)['external_process_policy_ref']):
            main(args.input)
    except BaseException:
        import traceback
        q = read_json(args.input)
        out = nas_output(q['output_root'])
        out.mkdir(parents=True, exist_ok=True)
        write_json(out/('STOP-'+str(time.time_ns())+'.json'), dict(status='STOP', traceback=traceback.format_exc(),
            successful_accounts_preserved=True, automatic_retry=False))
        raise
