"""Actual finite Base through the existing seven steps and original M barrier."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
from pathlib import Path
import time
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, json_value, RunStore
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.contracts import verify_ref, runtime_identity
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.process_guard import wait_for_original_guard


def main(input_path):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.models import period_aer_source
    from quant_research.continuity.representative import validate_delivery
    from quant_research.continuity.batch_policy import authorized_batch
    from round13_fixture_storage import NASFixtureStore, NASFixtureLedger, fixture_session_loader, ReadOnlyProduction
    q = read_json(input_path)
    assert q['author'] == '/root' and q['mode'] == 'fixture'
    from run_native_aer_batch import preload_original_aer
    preload_original_aer(q['financial_source_check_ref'])
    assert q['maximum_new_accounts'] in (0,1) and q['financial_scope'] == 'frozen_actual_Base_only'
    out = nas_output(q['output_root'])
    private = nas_output(q['private_fixture_root'])
    assert '\\tests\\' in str(out).lower() and out.is_relative_to(private) and not out.exists()
    out.mkdir(parents=True)
    (out/'executed-qualification.py').write_bytes(Path(__file__).read_bytes())
    read = lambda ref: read_json(verify_ref(ref, Path.cwd()))
    spec = read(q['context_spec_ref'])
    ctx = StageContext(spec, spec['cells'][0], spec['cells'][0]['stages'][0])
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda: wait_for_original_guard(guard, out/'external-guard-STOPs')
    check_guard()
    u = ctx.module('utility')
    production = central_ledger.MySQLResearchLedger(u.LANE, workspace=Path.cwd(), store=ReadOnlyProduction())
    tick = time.perf_counter()
    with ctx.import_paths(ctx.stage.get('python_paths', ())), read_evidence_operation(), \
         authorized_batch(q['policy_ref'], out/'reference-flow', defer_M_deliveries=True, lane=u.LANE):
        status, body, before = u.point(production)
        source=q.get('Source',192)
        reference_source=q.get('reference_Source',source)
        assert not body.get('pending') and not status['state']['lease'] and status['state']['active_version'] == reference_source
        if reference_source==source:
            assert status['state']['versions'][source]['runtime'] == runtime_identity()
        else:
            assert reference_source+1==source and q['maximum_new_accounts']==0
            original=read(q['old_runtime_request_ref'])['runtime']
            current=runtime_identity()
            assert status['state']['versions'][reference_source]['runtime']==original
            delta=sorted(key for key in set(original)|set(current) if original.get(key)!=current.get(key))
            assert delta==q['qualified_runtime_files']==['continuity/provider_pool.py']
            transport=read(q['input_reader_validation_ref'])
            assert transport['status']=='passed_full_input_graph_byte_exact_and_negative_checks'
            assert transport['B_ref']==reference(provider_pool.__file__)
            assert all(row['bytes_exact'] for row in transport['all_75_input_bytes_exact'])
            assert transport['financial_calls']==transport['production_SQL_writes']==0
        for row in read(q['financial_source_check_ref'])['files']:
            assert reference(row['path'])['sha256']==row['baseline_sha256']
        frozen = read(q['batch_preparation_ref'])
        assert frozen['binding_ref'] == body['provider_execution_ref']
        if q.get('registered_saved_input_ref'):
            from quant_research.continuity.execution import prepare
            from quant_research.continuity.contracts import environment_identity
            job=read(q['registered_saved_input_ref'])
            request=deepcopy(job['request'])
            request.update(runtime=runtime_identity(),environment=environment_identity())
            prepared=prepare(job['provider'],request,Path.cwd(),role='deployed')
            cell=next(row for row in frozen['cells'] if row['item']==q['item'])
            assert any(row['comparison_id']==cell['comparison_id'] for row in body['comparisons'])
            expected={}
            selected_targets={}
            for target_key,job_ref in cell['pool_inventory']['jobs'].items():
                selected_job=read(job_ref)
                frame,receipt=prepared['adapter'].targets(selected_job['selection']['key'],selected_job['selection']['direction'])
                receipt=provider_pool._selected_original_implementation_check(prepared,selected_job,frame,receipt)
                selected_targets[target_key]=(frame,receipt)
            for role,target_key,cost,delay,withdrawal in prepared['adapter'].account_jobs:
                frame,receipt=selected_targets[target_key]
                identity=json_value(runner.account_identity(prepared['adapter'],frame,receipt,
                    cost=cost,delay=delay,withdrawal=withdrawal))
                expected[role]=dict(account_id=runner.canonical_hash(identity),identity=identity)
            assert expected==cell['native']
            prepared['native']=expected
            prepared['base']=cell['true_Base']
            prepared['targets']=selected_targets
        else:
            assert not {cell['comparison_id'] for cell in frozen['cells']}.intersection(
                row['comparison_id'] for row in body['comparisons'])
            pure = read(frozen['Pure_ref'])
            prepared = period_aer_source.prepare_cell(ctx, production, status, body, pure, q['item'], ctx.ref('selector'))
        adapter = prepared['adapter']
        assert type(adapter).__name__ == 'FiniteC889PeriodAER' and adapter.initial_cash == 50000
        target, details = prepared['targets'][q['Base_target_key']]
        ni = json_value(runner.account_identity(adapter, target, details, cost=1.0, delay=1, withdrawal=False))
        aid = runner.canonical_hash(ni)
        assert prepared['base']['base:candidate'] == dict(account_id=aid, identity=ni)
        assert any(ni == row['identity'] for row in prepared['native'].values())
        try:
            session.validate_representative(body['validation_ref'], Path.cwd(), adapter=adapter)
        except Exception as error:
            assert 'representative trading model or capital differs' in str(error)
            write_json(out/'original-representative-STOP.json', dict(status='STOP', error=str(error),
                prior_ref=body['validation_ref'], actual_engine=type(adapter).__name__,
                financial_calls=0, gates_changed=False))
        else:
            write_json(out/'original-representative-already-matches.json',dict(
                status='passed_read_only_original_representative',reference_Source=reference_source,
                actual_engine=type(adapter).__name__,production_writes=0))
        write_json(out/'identity.json', ni)
        cache, events = RunStore(out/'original-Base-reference'), RunStore(out/'reference-events')
        # This is a new engineering Base NI, never a candidate or a PUBLIC.
        # Existing successful exact accounts are copied and cannot be replayed.
        if (Path(u.CACHE)/'accounts'/aid/'manifest.json').exists():
            cache.copy_account_from(RunStore(u.CACHE), aid, ni)
        if q.get('reference_account_root'):
            cache.copy_account_from(RunStore(q['reference_account_root']), aid, ni)
        if q['maximum_new_accounts']==0:
            cache.load_account(aid,ni,required=True)
            def no_new_replay(*args,**kwargs):
                raise AssertionError('zero-new-account representative cannot replay')
            adapter.replay=no_new_replay
        _, account = runner.execute_account(adapter, cache, events, aid, ni, target, details,
                                            cost=1.0, delay=1, withdrawal=False)
        assert account['audit']['status'] == 'passed'
        books, manifest = cache.load_account(aid, ni, required=True)
        assert len(books) == 7 and manifest['identity'] == ni
        write_json(out/'original-Base-account.json', account)
        assert u.point(production) == (status, body, before)
    check_guard()
    store = NASFixtureStore.resume(private/'central')
    technical = read(q['private_technical_ref'])
    cp = technical['after_checkpoint']
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    old_load = session.load_session
    old_replay = adapter.replay
    def forbidden(*args, **kwargs):
        raise AssertionError('successful Base representative cannot replay')
    adapter.replay = forbidden
    replica = RunStore(out/'seven-steps/accounts')
    replica.copy_account_from(cache, aid, ni)
    old_pool = provider_pool.ProviderPool
    from quant_research.adapters.performance_gate import PerformanceGate
    from round13_fixture_storage import readonly_pool_factory
    reader = readonly_pool_factory(provider_pool, PerformanceGate, private/'binding-reader', output_namespace=private)
    def choose_pool(profile, workspace, **kwargs):
        if Path(profile['path']).resolve().is_relative_to(private):
            return old_pool(profile, workspace, **kwargs)
        return reader(profile, workspace, **kwargs)
    with ExitStack() as stack:
        stack.enter_context(ctx.import_paths(ctx.stage.get('python_paths', ())))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        stack.enter_context(authorized_batch(q['policy_ref'], out/'flow', defer_M_deliveries=True, lane=u.LANE))
        receipt_ref = validate_delivery(lambda:dict(adapter=adapter, targets=target, details=details),
            root=out/'seven-steps', reference_root=cache.root,
            reference_account=dict(account_id=aid, identity=ni, manifest_sha256=account['manifest_sha256']),
            cost=1.0, delay=1, store=store, bindings=dict(
                schema='Root_actual_finite_Base_representative_v1', input_ref=reference(input_path),
                batch_preparation_ref=q['batch_preparation_ref'], full_NI_exact=True,
                financial_sources38_unchanged=True, original_financial_functions=True))
        receipt = session.validate_representative(receipt_ref, Path.cwd(), adapter=adapter)
        assert receipt['adapter_engine'] == 'FiniteC889PeriodAER' and receipt['account_refs'][0]['reused'] is True
        session.record_validation(ledger, receipt_ref)
        write_json(out/'seven-steps-ready.json',dict(
            status='passed_actual_finite_seven_steps_original_binding_barrier_pending',
            author='/root',Source=source,actual_runtime=runtime_identity(),representative_ref=receipt_ref,
            account_id=aid,identity_ref=reference(out/'identity.json'),
            reference_account_root=str(cache.root),reference_manifest_ref=reference(cache.root/'accounts'/aid/'manifest.json'),
            existing_success_replayed=False,new_engineering_Base_accounts=int(not account['reused']),
            production_writes=0,all_seven_original_tables_exact=True))
        if q.get('stop_before_M_binding_barrier'):
            print('actual finite seven steps passed; original binding barrier remains pending',flush=True)
            return
        adapter.replay = old_replay
        # Exercise the real original public wrapper, including guard_campaign,
        # representative type, task/history, Source and NAS storage checks.
        class BarrierReached(BaseException):
            pass
        def barrier(*args, **kwargs):
            assert args[0] is adapter and kwargs['_ledger'] is ledger
            raise BarrierReached()
        cell = next(cell for cell in frozen['cells'] if cell['item'] == q['item'])
        feasibility = read(cell['feasibility_ref'])
        with patch.object(runner, '_run_campaign', side_effect=barrier), session.session_scope(ledger):
            try:
                runner.run_campaign(adapter, out/'M-write-barrier', feasibility=feasibility,
                                    account_cache=str(out/'M-write-barrier-account-cache'))
            except BarrierReached:
                pass
            else:
                raise AssertionError('original runner write barrier not reached')
        write_json(out/'result.json', dict(status='passed_actual_finite_seven_steps_and_original_runner_write_barrier',
            author='/root', mode='fixture', actual_runtime=runtime_identity(),
            representative_ref=receipt_ref, account_id=aid, identity_ref=reference(out/'identity.json'),
            reference_account_root=str(cache.root), reference_manifest_ref=reference(cache.root/'accounts'/aid/'manifest.json'),
            new_engineering_Base_accounts=int(not account['reused']), existing_success_replayed=False,
            all_seven_original_tables_exact=True, original_runner_guard_reached=True,
            PUBLIC_downstream_pending=True, production_writes=0, new_closed=0,
            wall_seconds=time.perf_counter()-tick))
    print(json.dumps(dict(result_ref=reference(out/'result.json'), account_id=aid,
        status='passed_actual_finite_seven_steps_and_original_runner_write_barrier', new_closed=0)), flush=True)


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
