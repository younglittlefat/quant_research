"""Root runs the real M/N/PUBLIC chain in an already isolated NAS fixture."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import subprocess
import shutil
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, RunStore, Snapshot
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard
from round13_fixture_storage import NASFixtureStore, NASFixtureLedger, fixture_output_root, fixture_session_loader, readonly_pool_factory
from run_native_aer_batch import read
from read_native_aer_saved_n import read_saved_one


def account_input(root):
    """A source has read methods only; RunStore.__init__ would create it."""
    source = SimpleNamespace(root=Path(root))
    source.verify_account_files = lambda name, identity:RunStore.verify_account_files(source, name, identity)
    return source


def precheck_original_lot_predicate(cell, campaign, folder, numeric_ref):
    """Evaluate the unchanged current N assertion before reserving its stage."""
    import pandas as pd
    from quant_research.adapters.storage import json_value
    from quant_research.core.experiment import EvidenceError
    evidence = []
    unique = {r['account_id']:r for r in {**cell['native'], **cell['true_Base']}.values()}
    for aid, row in unique.items():
        base = campaign/'_accounts/accounts'/aid
        manifest = read_json(base/'manifest.json')
        assert manifest['identity'] == json_value(row['identity'])
        table = manifest['tables']['order_ledger']
        path = base/table['file']
        assert path.resolve().is_relative_to(base.resolve())
        raw = reference(path)
        assert raw['sha256'] == table['sha256']
        orders = pd.read_parquet(path)
        invalid = (orders.requested_shares % 100 != 0) | (orders.filled_shares % 100 != 0)
        if invalid.any():
            evidence.append(dict(account_id=aid, manifest_ref=reference(base/'manifest.json'),
                order_ledger_ref=raw, non_round_rows=int(invalid.sum()),
                examples=json_value(orders.loc[invalid].head(6).to_dict('records'))))
    if evidence:
        target = folder/'original-lot-predicate-preflight-STOP.json'
        assert not target.exists()
        write_json(target, dict(status='STOP', item=cell['item'], delivery_comparison_id=cell['comparison_id'],
            original_numeric_ref=numeric_ref, unchanged_predicate='requested_shares%100 == filled_shares%100 == 0',
            evidence=evidence, M_success_preserved=True, N_executed=False, gate_waiver=False))
        raise EvidenceError('original_N_lot_predicate', 'current numeric rejects these saved orders; retain STOP, no retry', evidence_ref=reference(target))


def main(path):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.models import period_aer, period_aer_batch, period_aer_source
    from quant_research.continuity.provider_binding import require_binding
    q = read_json(path)
    assert q['author'] == '/root' and q['mode'] in ('compute', 'publish')
    root, out = fixture_output_root(q['fixture_root']), fixture_output_root(q['output_root'])
    assert out.is_relative_to(root)
    resume = q.get('resume_before_accounts', False)
    if q['mode'] == 'compute':
        assert out.is_dir() if resume else not out.exists()
        out.mkdir(exist_ok=resume)
    else:
        assert out.is_dir()
    execution_tag = q.get('execution_tag', q['mode'])
    entry = out/(execution_tag+'-executed-Root-fixture.py')
    assert not entry.exists()
    entry.write_bytes(Path(__file__).read_bytes())
    write_json(out/(execution_tag+'-input-ref.json'), reference(path))
    technical = read(read_json(root/'technical-complete.json')['result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    cp = technical['after_checkpoint']
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    template = read(q['context_template_ref'])
    flow_root = fixture_output_root(q.get('observation_root', str(out/'flow')))
    assert flow_root.is_relative_to(out)
    if q['mode'] == 'compute' and q.get('seed_completed_M_proposal_refs'):
        proposals = flow_root/'uncommitted-M-delivery-proposals'
        proposals.mkdir(parents=True, exist_ok=False)
        for original_ref in q['seed_completed_M_proposal_refs']:
            proposal = read(original_ref)
            assert proposal['accepted_by_central'] is False and proposal['policy_ref'] == q['policy_ref']
            row = proposal['entry']
            assert row['status'] == 'completed' and row['item_id'] == row['comparison_id']
            target = proposals/Path(original_ref['path']).name
            shutil.copyfile(original_ref['path'], target)
            assert reference(target)['sha256'] == original_ref['sha256']
    old_module, old_pool, old_load = StageContext.module, provider_pool.ProviderPool, session.load_session
    reader = readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)
    def choose_pool(ref, workspace, **kwargs):
        return old_pool(ref, workspace, **kwargs) if Path(ref['path']).resolve().is_relative_to(root) else reader(ref, workspace, **kwargs)
    def guarded_module(context, name):
        module = old_module(context, name)
        if name == 'guard':
            return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
                no_financial_process=lambda:wait_for_original_guard(module, out/'external-guard-STOPs'),
                UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
        return module
    def context(function, request, tag=None):
        tag = execution_tag+'-'+(tag or function)
        write_json(out/(tag+'-request.json'), request)
        config = deepcopy(template)
        config['purpose'] = 'engineering_fixture'
        config['parameters'].update(fixture_root=str(root), account_cache=q['account_cache'],
            numeric_function_bounds=[20,114], account_tables=q['account_tables'])
        config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
        config['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
        config['dependencies']['archive'] = deepcopy(config['dependencies']['technical_archive'])
        stage = config['cells'][0]['stages'][0]
        stage.update(module_ref=reference(period_aer_batch.__file__), request_ref=reference(out/(tag+'-request.json')),
            function_ref=dict(module=period_aer_batch.__name__, function=function, stage_version=period_aer_batch.STAGE_VERSION))
        write_json(out/(tag+'-spec.json'), config)
        return StageContext(config, config['cells'][0], stage)
    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        stack.enter_context(authorized_batch(q['policy_ref'], flow_root, defer_M_deliveries=True, lane='adaptive_etf_rotation'))
        stack.enter_context(central.read_evidence_operation())
        ctx = context('compute_batch', dict(author='/root', financial_calls_authorized=False), 'Root-read-context')
        stack.enter_context(ctx.import_paths(ctx.stage.get('python_paths', ())))
        guard = ctx.module('guard')
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        check_guard = lambda:wait_for_original_guard(guard, out/'external-guard-STOPs')
        check_guard()
        state = ledger.status()['state']
        assert ledger._preflight(state)['status'] == 'passed'
        if q['mode'] == 'publish':
            isolation = read(q['readonly_input_recovery_ref'])
            assert isolation['status'] == 'passed_read_only_input_recovery'
            assert isolation['production_input_directory_creations'] == 0
            assert isolation['source_objects_have_no_write_methods'] is True
            assert isolation['all_cache_input_fields_exact'] is True and isolation['prior_payload_ref'] is not None
            request = dict(author='/root', policy_ref=q['policy_ref'], M_N_result_ref=q['M_N_result_ref'],
                Root_batch_review_authority_ref=q['Root_batch_review_authority_ref'],
                compute_observation_root=str(flow_root), guard_receipt_ref=q['guard_receipt_ref'],
                batch_tag='engineering-full-original-runner', output_root=str(out/'PUBLIC'))
            public_ctx = context('publish_batch', request, 'PUBLIC')
            computed = read(q['M_N_result_ref'])
            frozen = read(q['preparation_ref'])
            complete_items = {row['item'] for row in computed['records']}
            blocked_items = {row['item'] for row in computed['failures']}
            assert not complete_items.intersection(blocked_items)
            assert complete_items.union(blocked_items) == {row['item'] for row in frozen['cells']}
            assert len(complete_items) == len(computed['records'])
            assert len(blocked_items) == len(computed['failures'])
            assert complete_items, 'No successful N: preserve STOPs without a PUBLIC call'
            tick = time.perf_counter()
            value = public_ctx.callable()(public_ctx, request)
            assert value['closed'] == len(complete_items)
            assert value['exceptions'] == len(blocked_items)
            assert {row['item'] for row in value['bindings']} == complete_items
            from quant_research.continuity.delivery import inspect_comparison, verify_review
            with session.readonly_session_reads():
                body, _, _ = session.load_session(ledger, materialize_accounts=False)
                for row in value['bindings']:
                    chosen = session._comparison(body, comparison_id=row['comparison_id'])
                    selected = session.materialize_session_body({**body, 'comparisons':[chosen]}, Path.cwd())
                    actual = selected['comparisons'][0]
                    observed, eligible, _ = inspect_comparison(actual, selected, ledger.status()['state'], Path.cwd())
                    assert eligible and observed['complete'] and not observed['errors']
                    verify_review(row['review_ref'], actual, observed, Path.cwd())
                accepted = read(value['accepted_deliveries_ref'])['rows']
                for failure in computed['failures']:
                    original = read(failure['failure_ref'])
                    cid = original['delivery_comparison_id']
                    blocked = [row for row in accepted if row.get('comparison_id') == cid
                        and row.get('status') == 'blocked']
                    assert len(blocked) == 1 and blocked[0]['result_ref'] == failure['failure_ref']
                    assert blocked[0] in body['deliveries']
            write_json(out/'result.json', dict(status='passed_full_original_runner_N_PUBLIC_and_downstream',
                private_closed=value['closed'], formal_PUBLIC=0, production_writes=0, financial_replays=0,
                private_blocked=len(blocked_items), completed_items=sorted(complete_items),
                blocked_items=sorted(blocked_items), preparation_ref=q['preparation_ref'],
                original_runner_all_cells_terminal=True, failed_cells_are_not_closed=True,
                M_N_result_ref=q['M_N_result_ref'],
                new_production_closed=0, original_record_deliveries_calls=1, archive_readback_calls=1,
                PUBLIC_seconds=time.perf_counter()-tick, PUBLIC_ref=reference(out/'PUBLIC/result.json'),
                actual_runtime=runtime_identity(), saved_N_core_ref=reference(period_aer.__file__),
                readonly_input_recovery_ref=q['readonly_input_recovery_ref'],
                retained_preparation_isolation_STOP_ref=isolation['retained_failed_prelude_ref'],
                Root_read_input_entry_ref=reference(Path(__file__).with_name('read_native_aer_saved_n.py'))))
            return
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
        frozen = read(q['preparation_ref'])
        authority = read(q['Root_original_financial_authority_ref'])
        assert authority['author'] == '/root' and authority['financial_calls_authorized'] is True
        assert authority['policy_ref'] == q['policy_ref'] and authority['scientific_promotion'] is False
        assert authority['preparation_ref'] == q['production_preparation_ref']
        assert body['provider_execution_ref'] == frozen['binding_ref']
        assert frozen['runtime'] == runtime_identity()
        representative = read(body['validation_ref'])
        assert representative['adapter_engine'] == 'FiniteC889PeriodAER' and representative['initial_cash'] == 50000
        require_binding(body, ledger.mandate(state), Path.cwd(), dispatch=True)
        for row in read(q['financial_source_check_ref'])['files']:
            assert reference(row['path'])['sha256'] == row['baseline_sha256']
        if q.get('saved_N_input_regression_ref'):
            qualified = read(q['saved_N_input_regression_ref'])
            import read_native_aer_saved_n as root_N
            assert qualified['all_fields_exact'] is True
            assert qualified['candidate_ref'] == reference(root_N.__file__)
            assert qualified['N_core_ref'] == reference(period_aer.__file__)
            assert all(row['one_pair_regression_passed'] for row in qualified['cases'])
            proof = q['saved_N_input_regression_ref']
        else:
            from qualify_saved_n_read_inputs import qualify
            proof = qualify(context, store, ledger, q, out/'saved-N-input-regression')
        regression_receipt = out/'saved-N-input-regression-ref.json'
        if regression_receipt.exists():
            assert read_json(regression_receipt) == dict(result_ref=proof)
        else:
            write_json(regression_receipt, dict(result_ref=proof))
        first_job = read(next(iter(frozen['cells'][0]['pool_inventory']['jobs'].values())))
        cache_root = fixture_output_root(first_job['request']['account_cache'])
        assert cache_root.is_relative_to(root)
        cache = RunStore(cache_root)
        original = read(q['production_preparation_ref'])
        original_cells = {row['item']:row for row in original['cells']}
        copies, missing = [], []
        production_cache = account_input(q['account_cache'])
        source_paths = [Path(q['production_saved_M_root'])/c['item']/'campaign/_accounts' for c in frozen['cells']]
        source_before = {str(p):p.exists() for p in [production_cache.root, *source_paths]}
        assert not any(hasattr(production_cache, method) for method in ('freeze','save_account','copy_account_from'))
        for cell in frozen['cells']:
            old = original_cells[cell['item']]
            assert old['native'] == cell['native'] and old['true_Base'] == cell['true_Base']
            source = account_input(Path(q['production_saved_M_root'])/cell['item']/'campaign/_accounts')
            for aid, row in {r['account_id']:r for r in {**old['native'], **old['true_Base']}.values()}.items():
                origin = next((s for s in (source, production_cache)
                    if (s.root/'accounts'/aid/'manifest.json').is_file()), None)
                if origin is None:
                    assert q.get('allow_missing_original_NI_compute') is True
                    assert cell['item'] in q['original_M_not_started_items']
                    missing.append(dict(item=cell['item'], account_id=aid))
                    continue
                cache.copy_account_from(origin, aid, row['identity'])
                books, manifest = cache.load_account(aid, row['identity'], required=True)
                assert set(books) == set(q['account_tables']) and manifest['audit']['status'] == 'passed'
                copies.append(dict(item=cell['item'], account_id=aid,
                    manifest_ref=reference(cache_root/'accounts'/aid/'manifest.json')))
        cache_proof = out/(execution_tag+'-private-cache-inputs.json')
        write_json(cache_proof, dict(financial_replays=0, copies=copies,
            original_NI_not_yet_calculated=missing, new_compute_only_in_isolated_fixture=True))
        assert source_before == {str(p):p.exists() for p in [production_cache.root, *source_paths]}
        if q.get('prior_cache_input_payload_ref'):
            assert read(q['prior_cache_input_payload_ref']) == read_json(cache_proof)
        write_json(out/(execution_tag+'-readonly-input-proof.json'), dict(status='passed_read_only_input_recovery',
            all_cache_input_fields_exact=True, prior_payload_ref=q.get('prior_cache_input_payload_ref'),
            current_payload_ref=reference(cache_proof), source_path_existence_unchanged=source_before,
            source_objects_have_no_write_methods=True, production_input_directory_creations=0,
            retained_failed_prelude_ref=q.get('input_reader_isolation_STOP_ref')))
        records, failures, calculated, began = [], [], set(), time.perf_counter()
        pure = read(frozen['Pure_ref'])
        utility = ctx.module('utility')
        mn = out/'M-N'
        mn.mkdir(exist_ok=resume)
        if resume:
            saved = {c['item']:reference(mn/c['item']/'campaign/adaptive_etf_rotation/items'/c['item']/'result.json')
                     for c in frozen['cells'] if (mn/c['item']/'campaign/adaptive_etf_rotation/items'/c['item']/'result.json').exists()}
            assert saved == q.get('retained_successful_M_refs', {}), 'resume must pin every successful M and never replay it'
        numeric = period_aer._original_numeric(ctx)
        for cell in frozen['cells']:
            item = cell['item']
            folder = mn/item
            folder.mkdir(exist_ok=resume)
            if item in q.get('retained_N_STOP_refs', {}):
                retained = q['retained_N_STOP_refs'][item]
                assert read(retained)['delivery_comparison_id'] == cell['comparison_id']
                failures.append(dict(item=item, failure_ref=retained))
                write_json(mn/'progress.json', dict(records=records, failures=failures, closed_cells=0,
                    formal_PUBLIC=0, wall_seconds=time.perf_counter()-began))
                continue
            try:
                check_guard()
                with Snapshot.reuse_scope():
                    status, body, checkpoint = utility.point(ledger)
                    assert body['provider_execution_ref'] == frozen['binding_ref']
                    session.require_session(ledger, status['state'], batch=True)
                    prepared = period_aer_source.prepare_cell(ctx, ledger, status, body, pure, item, q['selector_ref'])
                    assert prepared['native'] == cell['native'] and prepared['base'] == cell['true_Base']
                    plan, cid = utility.plan_preview(ledger, prepared, read(cell['feasibility_ref']))
                    assert plan == read(cell['plan_ref']) and cid == cell['comparison_id']
                    campaign = folder/'campaign'
                    result_path = campaign/'adaptive_etf_rotation/items'/item/'result.json'
                    if result_path.exists():
                        assert reference(result_path) == q['retained_successful_M_refs'][item]
                        store_for_books = RunStore(campaign/'_accounts')
                        saved = read_json(result_path)
                        for role, account in {**saved['accounts'], **saved['base_accounts']}.items():
                            books, manifest = store_for_books.load_account(account['account_id'], account['identity'], required=True)
                            assert account['manifest_sha256'] == reference(store_for_books.root/'accounts'/account['account_id']/'manifest.json')['sha256']
                            assert manifest['audit']['status'] == 'passed' and set(books) == set(q['account_tables'])
                    else:
                        tick = time.perf_counter()
                        with session.session_scope(ledger):
                            assert first_job['request']['account_cache'] == str(cache_root)
                            runner.run_campaign(prepared['adapter'], campaign, feasibility=read(cell['feasibility_ref']), account_cache=str(cache_root))
                        assert not (folder/'M-clock.json').exists()
                        write_json(folder/'M-clock.json', dict(wall_seconds=time.perf_counter()-tick, clock='M_machine', includes_Root_wait=False))
                    result = read_json(result_path)
                    assert result['status'] == 'completed' and result['delivery_comparison_id'] == cid
                    new = {row['account_id'] for row in {**result['accounts'], **result['base_accounts']}.values() if not row['reused']}
                    assert new <= {row['account_id'] for row in missing if row['item'] == item}
                    calculated.update(new)
                    if q.get('use_original_round_lot_precheck') is True:
                        precheck_original_lot_predicate(cell, campaign, folder, q['numeric_ref'])
                    records.append(read_saved_one(ctx, dict(policy_ref=q['policy_ref'], compute_observation_root=str(flow_root)),
                        ledger=ledger, frozen=frozen, cell=cell, prepared=prepared, folder=folder, result_path=result_path,
                        check_guard=check_guard, numeric=numeric))
            except Exception as error:
                import traceback
                stop = folder/('STOP-'+execution_tag+'.json')
                assert not stop.exists()
                write_json(stop, dict(status='STOP', item=item, delivery_comparison_id=cell['comparison_id'],
                    error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                    automatic_retry=False, completed_accounts_preserved=True, stage='fixture_M_N'))
                failures.append(dict(item=item, failure_ref=reference(stop)))
            write_json(mn/'progress.json', dict(records=records, failures=failures, closed_cells=0,
                formal_PUBLIC=0, wall_seconds=time.perf_counter()-began))
        write_json(mn/'result.json', dict(schema='native_AER_batch_M_N_v1', status='awaiting_Root_review',
            records=records, failures=failures, preparation_ref=q['preparation_ref'], formal_PUBLIC=0,
            closed_cells=0, wall_seconds=time.perf_counter()-began))
        subprocess.run(['pwsh', '-NoProfile', '-File', str(Path(__file__).with_name('read_native_batch_review_packet.ps1')),
            '-BatchRoot', str(mn), '-Output', str(out/'Root-reading-packet.json')], check=True)
        write_json(out/'awaiting-Root-review.json', dict(M_N_result_ref=reference(mn/'result.json'),
            reading_packet_ref=reference(out/'Root-reading-packet.json'), cases=len(records),
            original_runner_all_gates_executed=True, all_previously_successful_accounts_reused=True,
            new_engineering_NI_calculated=sorted(calculated), production_writes=0,
            financial_replays=0, formal_PUBLIC=0, machine_seconds=time.perf_counter()-began))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
