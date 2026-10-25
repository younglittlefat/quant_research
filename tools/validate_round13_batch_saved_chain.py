"""Actual src saved-book and batch-publication chain in the isolated NAS Central."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import time

from quant_research.adapters.storage import read_json, write_json, Snapshot, json_value
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger, fixture_output_root,
    fixture_session_loader, readonly_pool_factory)
from validate_round13_aer_preparation import load
from round13_batch_admission import exact
from run_native_aer_batch import removed_external_process_guard, removed_process_guard_scope


def repair_tail(q):
    """Exercise the common Src recovery, prior-PUBLIC reuse and native readers."""
    import shutil
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate, DispatchBlocked
    from quant_research.continuity import session, central_ledger, provider_pool, batch_policy
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer, period_aer_batch, period_aer_numeric
    from round13_batch_admission import ProducerClock
    from round13_fixture_storage import fixture_stage_gate_boundary
    from validate_round13_aer_preparation import load
    normalized = load('_combined_tail_normalized_payload', q['saved_N_qualifier_ref']['path']).normalized
    root, out = fixture_output_root(q['fixture_root']), fixture_output_root(q['output_root'])
    assert out.is_relative_to(root) and not out.exists()
    out.mkdir()
    (out/'executed-tail-validator.py').write_bytes(Path(__file__).read_bytes())
    template = read(q['context_template_ref'])
    guard = removed_external_process_guard(q['external_process_policy_ref'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda:wait_for_original_guard(guard, out/'external-guard-STOPs')
    # Wait before reopening the large fixture or preparing any account inputs.
    check_guard()
    tech_ref = read_json(root/'technical-complete.json')['result_ref']
    tech = read(tech_ref)
    assert tech['current_runtime'] == runtime_identity()
    cp = tech['after_checkpoint']
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    old_module, old_load = StageContext.module, session.load_session
    def guarded_module(ctx, name):
        module = old_module(ctx, name)
        if name == 'guard':
            return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
                no_financial_process=check_guard, UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
        return module
    def context(function, request, tag, *, legacy_numeric=False):
        folder = out/'contexts'/tag
        folder.mkdir(parents=True, exist_ok=False)
        write_json(folder/'request.json', request)
        config = deepcopy(template)
        config['purpose'] = 'engineering_fixture'
        config['parameters'].update(fixture_root=str(root), account_cache=q['account_cache'],
            account_tables=q['account_tables'], numeric_function_bounds=[20,114] if legacy_numeric else [15,122])
        config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
        config['dependencies']['numeric'] = dict(module_ref=q['legacy_numeric_ref'] if legacy_numeric else q['numeric_ref'], function='numeric')
        config['dependencies']['archive'] = deepcopy(config['dependencies']['technical_archive'])
        stage = config['cells'][0]['stages'][0]
        stage.update(module_ref=reference(period_aer_batch.__file__), request_ref=reference(folder/'request.json'),
            function_ref=dict(module=period_aer_batch.__name__, function=function, stage_version=period_aer_batch.STAGE_VERSION))
        write_json(folder/'spec.json', config)
        ctx = StageContext(config, config['cells'][0], stage)
        ctx.isolated_backend = store
        return ctx
    with ExitStack() as stack:
        stack.enter_context(fixture_stage_gate_boundary(out))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, PerformanceGate, out/'binding-reader', output_namespace=root)))
        stack.enter_context(authorized_batch(q['policy_ref'], out/'flow', defer_M_deliveries=True,
            lane='adaptive_etf_rotation'))
        stack.enter_context(central.read_evidence_operation())
        check_guard()
        frozen = read(q['preparation_ref'])
        target = next(row for row in frozen['cells'] if row['item'] == q['quarantined_item'])
        inventory = read(read(frozen['binding_ref'])['jobs_ref'])
        jobs = {key:read(ref) for key,ref in inventory['comparisons'][target['comparison_id']]['jobs'].items()}
        job = jobs['candidate']
        request = {**deepcopy(job['request']), 'runtime':runtime_identity(), 'environment':environment_identity()}
        ctx = context('recover_saved_M_batch', dict(author='/root'), 'read-context')
        stack.enter_context(ctx.import_paths(ctx.stage.get('python_paths', ())))
        legacy = load('_finite_actual_Root_N', q['legacy_N_entry_ref']['path'])
        old_policy = load('quant_research.continuity._finite_original_M_proposal_loader', q['legacy_batch_policy_ref']['path'])
        assert reference(old_policy.__file__)['sha256'] == tech['old_runtime']['continuity/batch_policy.py']
        with Snapshot.reuse_scope():
            prepared = prepare(job['provider'], request, Path.cwd(), role='deployed')
            checked = set()
            for role,key,cost,delay,withdrawal in prepared['adapter'].account_jobs:
                frame, details = prepared['adapter'].targets(prepared['adapter'].keys[0], prepared['adapter'].target_directions[key])
                if key not in checked:
                    provider_pool._selected_original_implementation_check(prepared, jobs[key], frame, details)
                    checked.add(key)
                assert json_value(runner.account_identity(prepared['adapter'], frame, details,
                    cost=cost, delay=delay, withdrawal=withdrawal)) == target['native'][role]['identity']
        # Freeze one read operation's exact completed M. The full original
        # proposal/session histories remain untouched and are separately used
        # by the common B recovery below.
        row = batch_policy.completed_M_delivery_proposal(q['compute_observation_root'],
            lane='adaptive_etf_rotation', policy_ref=q['policy_ref'], comparison_id=target['comparison_id'])
        finite_flow = out/'finite-read-operation'
        with authorized_batch(q['policy_ref'], finite_flow, defer_M_deliveries=True, lane='adaptive_etf_rotation'):
            session.record_delivery(ledger, **row)
        pair_values, clocks = {}, {}
        for arm, module in [('A', legacy), ('B', period_aer_batch)]:
            folder = out/('quarantined-finite-'+arm)
            folder.mkdir()
            accepted = dict(schema='performance_gate_acceptance_v1', status='passed', correctness_passed=True,
                lane='adaptive_etf_rotation', comparable_key='engineering_same_input_quarantined_N',
                stage='saved_numeric', entry_version=reference(module.__file__)['sha256'], max_inflight=1)
            write_json(folder/'acceptance.json', accepted)
            group = dict(lane=accepted['lane'], comparable_key=accepted['comparable_key'], stage=accepted['stage'],
                entry_version=accepted['entry_version'], max_inflight=1, gate_root=str(folder/'gate'),
                acceptance_ref=reference(folder/'acceptance.json'), baseline_ref=None)
            read_ctx = context('recover_saved_M_batch', dict(author='/root', arm=arm), 'finite-'+arm, legacy_numeric=arm=='A')
            call_q = dict(policy_ref=q['policy_ref'], compute_observation_root=str(finite_flow))
            tick = time.perf_counter()
            with patch.object(module, 'time', ProducerClock()), ExitStack() as arm_stack:
                if arm == 'A':
                    arm_stack.enter_context(patch.object(batch_policy, 'load_M_delivery_proposals', old_policy.load_M_delivery_proposals))
                finite_frozen = {**frozen, 'stage_profiles':{'N':group}}
                assert fixture_output_root(group['gate_root']).is_relative_to(out)
                record = module.read_saved_one(read_ctx, call_q, ledger=ledger, frozen=finite_frozen, cell=target,
                    prepared=prepared, folder=folder, result_path=Path(row['result_ref']['path']),
                    check_guard=check_guard, numeric=period_aer._original_numeric(read_ctx))
            clocks[arm] = time.perf_counter()-tick
            write_json(folder/'returned-record.json', record)
            files = [Path(name) for name in ('comparison-spec.json','observed.json','summary.json','N/result.json','N/clock.json')]
            files += [p.relative_to(folder) for p in sorted((folder/'N').glob('*-numeric.json'))]
            pair_values[arm] = {str(path):normalized(read_json(folder/path),folder,{}) for path in files}
            pair_values[arm]['returned-record'] = normalized(record,folder,{})
        counts = exact(pair_values['A'], pair_values['B'])
        assert clocks['B']/clocks['A'] <= 1.10, 'compatibility regression requires three declared pairs'
        write_json(out/'quarantined-same-input-AB.json', dict(status='passed', all_fields_exact=True,
            same_frozen_input=True, original_failure_ref=q['original_quarantine_ref'], counts=counts,
            A_seconds=clocks['A'], B_seconds=clocks['B'], B_over_A=clocks['B']/clocks['A'],
            producer_clock_seconds=100.0, real_external_clock_separate=True,
            A_entry_ref=q['legacy_N_entry_ref'], B_entry_ref=reference(period_aer_batch.__file__),
            A_dependency_ref=q['legacy_batch_policy_ref'], production_writes=0, account_replays=0))
        print('quarantined saved N full-field A/B passed', flush=True)
        frozen = deepcopy(frozen)
        profiles = deepcopy(frozen['stage_profiles'])
        gate = PerformanceGate(out/'copied-original-stage-gates')
        for name, group in profiles.items():
            previous = deepcopy(group)
            from quant_research.core.experiment import canonical_hash
            origin = Path(previous['gate_root'])/canonical_hash([group['lane'],group['comparable_key']])
            destination = gate._folder(group['lane'],group['comparable_key'])
            if origin.exists():
                shutil.copytree(origin,destination)
            group['gate_root'] = str(gate.root)
            frozen['stage_profiles'][name]['gate_root'] = str(gate.root)
            group['entry_version'] = reference(period_aer_batch.__file__)['sha256']
            acceptance = out/(name+'-acceptance.json')
            write_json(acceptance,dict(schema='performance_gate_acceptance_v1', lane=group['lane'],
                comparable_key=group['comparable_key'], stage=group['stage'], entry_version=group['entry_version'],
                max_inflight=1, status='passed', correctness_passed=True, all_fields_exact=True,
                entry_ref=reference(period_aer_batch.__file__), same_gate_key_and_history=True,
                finite_validation_ref=reference(out/'quarantined-same-input-AB.json')))
            group['acceptance_ref'] = reference(acceptance)
            if not origin.exists():
                continue
            before = gate._load(destination)['state']
            assert not before['pending'] and before['block'] is None
            try:
                gate.reserve(group['lane'],group['comparable_key'],'new-Src-entry-preflight',group['entry_version'],
                    cell_id='new-Src-entry-preflight',pilot=True)
            except DispatchBlocked as error:
                assert str(error) == 'entry_version_drift'
            else:
                raise AssertionError('original entry drift did not stop')
            blocked = gate._load(destination)['state']
            common = dict(lane=group['lane'],comparable_key=group['comparable_key'],stage=group['stage'],
                block_id=blocked['block']['id'],old_entry_version=before['entry_version'],new_entry_version=group['entry_version'])
            cell_id = target['candidate_id']+':'+frozen['cohort']
            release = {cell_id:q['original_quarantine_ref']} if name=='N' else {}
            change = reference(out/'quarantined-same-input-AB.json')
            write_json(out/(name+'-repair.json'),dict(schema='performance_gate_repair_v1',**common,
                repair_id='original-cell-and-Src-recovery',change_ref=change,new_acceptance_ref=group['acceptance_ref'],
                quarantined_cells=release))
            repair_ref = reference(out/(name+'-repair.json'))
            sample = dict(schema='performance_gate_validation_sample_v1',lane=group['lane'],
                comparable_key=group['comparable_key'],stage=group['stage'],entry_version=group['entry_version'],
                sample_id='same-input-finite-N',wall_seconds=clocks['B'],status='completed',correctness_passed=True,
                observation_complete=True,repaired_cell_id=cell_id,original_failure_ref=q['original_quarantine_ref'],
                all_fields_exact=True,same_frozen_input=True,full_field_comparison_ref=change)
            write_json(out/(name+'-validation-sample.json'),sample)
            validation = dict(schema='performance_gate_validation_v1',**common,repair_ref=repair_ref,
                correctness_passed=True,observation_complete=True,limited_validation=True,performance_recovered=True,
                bounded_pilot_only=True,samples=[dict(sample_id=sample['sample_id'],wall_seconds=clocks['B'],
                    evidence_ref=reference(out/(name+'-validation-sample.json')))])
            write_json(out/(name+'-validation.json'),validation)
            gate.recover(group['lane'],group['comparable_key'],repair_ref=repair_ref,
                validation_ref=reference(out/(name+'-validation.json')))
            after = gate._load(destination)['state']
            for field in ('baseline','baseline_source_ref','successful_cells','failed_attempts','unknown_attempts'):
                assert before[field] == after[field]
        write_json(out/'frozen-preparation-output-roots.json',frozen)
        write_json(out/'new-stage-profiles.json',profiles)
        recovery = dict(author='/root',policy_ref=q['policy_ref'],financial_calls_authorized=False,automatic_retry=False,
            preparation_ref=reference(out/'frozen-preparation-output-roots.json'),technical_result_ref=tech_ref,
            stage_profiles_ref=reference(out/'new-stage-profiles.json'),reused_N_result_ref=q['reused_N_result_ref'],
            retained_STOP_refs=q['retained_STOP_refs'],selected_items=q['selected_items'],
            output_root=str(out/'M-N-recovered'),saved_M_output_root=q['saved_M_output_root'],
            compute_observation_root=q['compute_observation_root'],guard_receipt_ref=q['guard_receipt_ref'])
        recovery_ctx = context('recover_saved_M_batch', recovery, 'common-saved-M-N')
        result = recovery_ctx.callable()(recovery_ctx,recovery)
        write_json(out/'awaiting-Root-review.json',dict(M_N_result_ref=reference(out/'M-N-recovered/result.json'),
            records=len(result['records']),exceptions=len(result['failures']),production_writes=0,
            account_replays=0,original_stage_gate_counts_preserved=True))
        print('common saved recovery complete; awaiting actual Root review',flush=True)


def read(ref):
    return read_json(pinned(ref))


def mapped(value, root):
    if isinstance(value, dict):
        return {key:mapped(member, root) for key, member in value.items()}
    if isinstance(value, list):
        return [mapped(member, root) for member in value]
    return value.replace(str(root), '$SAVED_N_OUTPUT') if isinstance(value, str) else value


def main(path):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.delivery import inspect_comparison, verify_review
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.models import period_aer, period_aer_batch
    q = read_json(path)
    if q.get('mode') == 'repair_tail':
        return repair_tail(q)
    root = fixture_output_root(q['fixture_root'])
    out = fixture_output_root(q['output_root'])
    assert out.is_relative_to(root) and not out.exists()
    out.mkdir(parents=True)
    (out/'executed-saved-chain.py').write_bytes(Path(__file__).read_bytes())
    frontier = read(q['frontier_ref'])
    assert frontier['status'] == 'passed_actual_cohort_binding_and_M_prewrite'
    technical = read(read_json(root/'technical-complete.json')['result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    cp = technical['after_checkpoint']
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    template = read(q['technical_context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = removed_external_process_guard(q['external_process_policy_ref'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda:wait_for_original_guard(guard, out/'external-guard-STOPs')
    check_guard()
    original_load = session.load_session
    original_pool = provider_pool.ProviderPool
    original_module = StageContext.module
    reader = readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)
    def choose_pool(profile, workspace, **kwargs):
        return (original_pool(profile, workspace, **kwargs)
                if Path(profile['path']).resolve().is_relative_to(root) else reader(profile, workspace, **kwargs))
    def guarded_module(context, name):
        module = original_module(context, name)
        return (SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
            no_financial_process=check_guard, UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
            if name == 'guard' else module)
    def context(function, request, *, tag=None, module=period_aer_batch):
        folder = out/(tag or function)
        folder.mkdir(exist_ok=False)
        write_json(folder/'request.json', request)
        spec = deepcopy(template)
        spec['purpose'] = 'engineering_fixture'
        spec['parameters'].update(fixture_root=str(root), numeric_function_bounds=[20,114], account_tables=q['account_tables'])
        spec['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
        spec['dependencies']['archive'] = deepcopy(spec['dependencies']['technical_archive'])
        stage = spec['cells'][0]['stages'][0]
        stage.update(module_ref=reference(module.__file__), request_ref=reference(folder/'request.json'),
            function_ref=dict(module=module.__name__, function=function, stage_version=module.STAGE_VERSION))
        write_json(folder/'spec.json', spec)
        return StageContext(spec, spec['cells'][0], stage)
    def deny(*a, **k):
        raise AssertionError('saved chain cannot execute or recompute an account')
    started = time.perf_counter()
    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a,**k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a,**k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(patch.object(runner, 'execute_account', deny))
        stack.enter_context(patch.object(runner, 'run_campaign', deny))
        stack.enter_context(authorized_batch(q['policy_ref'], out/'flow', defer_M_deliveries=True,
                                           lane='adaptive_etf_rotation'))
        packet = read(q['Root_read_saved_reviews_packet_ref'])
        assert q['Root_actual_packet_read'] is True
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
        records, reviews, counts = [], [], []
        reused = q.get('saved_N_result_ref')
        if reused:
            prior = read(reused)
            assert prior['schema'] == 'native_AER_batch_M_N_v1' and not prior['failures']
            records = prior['records']
            prior_authority = read(q['saved_Root_review_authority_ref'])
            assert prior_authority['M_N_result_ref'] == reused
            reviews = prior_authority['economic_reviews']
            originals = {row['item']:row for row in q['saved_cells']}
            for record in records:
                original = read(originals[record['item']]['N_ref'])
                current = read(record['N_ref'])
                count = exact(mapped(original['unique_accounts'], Path(originals[record['item']]['N_ref']['path']).parent),
                              mapped(current['unique_accounts'], Path(record['N_ref']['path']).parent))
                assert original['role_to_account'] == current['role_to_account']
                for account in current['unique_accounts'].values():
                    read(account['numeric_ref'])
                    read(account['manifest_ref'])
                    for table in account['raw_seven_table_refs'].values():
                        pinned(table)
                counts.append(dict(item=record['item'], all_fields_exact=True, counts=count,
                                   reused_successful_N_ref=record['N_ref']))
        for saved in ([] if reused else q['saved_cells']):
            item = saved['item']
            n = read(saved['N_ref'])
            summary = read(n['summary_ref'])
            cid = summary['comparison_id']
            original_review = next(row for row in packet if row['item'] == item)
            assert original_review['comparison_id'] == cid
            observed = read(summary['observed_ref'])
            spec = read(summary['comparison_spec_ref'])
            compact = next(row for row in body['comparisons'] if row['comparison_id'] == cid)
            actual = session.materialize_session_body({**body, 'comparisons':[compact]}, Path.cwd())['comparisons'][0]
            assert actual == spec and spec['accounts'] == summary['full_role_NI']
            money = read(n['money_result_ref'])
            binding = read(money['binding_ref'])
            jobs = read(binding['jobs_ref'])['comparisons'][cid]['jobs']
            job = read(jobs['candidate'])
            request = deepcopy(job['request'])
            request.update(runtime=runtime_identity(), environment=environment_identity())
            folder = out/item
            folder.mkdir()
            helper = context('read_saved_books', dict(author='/root', financial_calls_authorized=False,
                saved_N_ref=saved['N_ref'], comparison_spec_ref=summary['comparison_spec_ref'],
                observed_ref=summary['observed_ref'], output_root=str(folder)),
                tag='N_'+item, module=period_aer)
            with Snapshot.reuse_scope():
                prepared = prepare(job['provider'], request, Path.cwd(), role='deployed')
                adapter = prepared['adapter']
                checked = set()
                for role, target, cost, delay, withdrawal in adapter.account_jobs:
                    frame, info = adapter.targets(adapter.keys[0], adapter.target_directions[target])
                    if target not in checked:
                        selected_job = read(jobs[target])
                        provider_pool._selected_original_implementation_check(prepared, selected_job, frame, info)
                        checked.add(target)
                    assert json_value(runner.account_identity(adapter, frame, info, cost=cost, delay=delay,
                        withdrawal=withdrawal)) == spec['accounts'][role]['identity']
                # The original consumer receives the verified workload's native
                # roles followed by Base roles. A sorted report JSON is a
                # serialization, not that live input order. Keep both raw
                # reports and reproduce the actual original workload input.
                fresh, valid, _ = inspect_comparison(actual, body, ledger.status()['state'], Path.cwd())
                write_json(folder/'current-observed.json', fresh)
                try:
                    assert valid
                    exact(observed, fresh)
                except BaseException as exc:
                    write_json(folder/'observed-difference.json', dict(status='STOP',
                        original_observed_ref=summary['observed_ref'],
                        current_observed_ref=reference(folder/'current-observed.json'),
                        difference=str(exc), financial_calls=0, production_writes=0))
                    raise
                numeric = period_aer._original_numeric(helper)
                unique, roles, evidence = helper.callable()(helper, dict(adapter=adapter,
                    spec=spec, observed=fresh, account_root=Path(spec['account_root']), numeric=numeric,
                    output=folder, guard=check_guard))
            comparison = exact(mapped(n['unique_accounts'], Path(saved['N_ref']['path']).parent), mapped(unique, folder))
            assert roles == n['role_to_account']
            write_json(folder/'N.json', dict(comparison_id=cid, unique_accounts=unique, role_to_account=roles,
                seven_table_original_refs=evidence, financial_calls=0))
            records.append(dict(item=item, comparison_id=cid, summary_ref=n['summary_ref'],
                N_ref=reference(folder/'N.json'), qualification_ref=summary['result_ref']))
            write_json(folder/'analysis.json', original_review['analysis'])
            reviews.append(dict(item=item, summary_ref=n['summary_ref'], N_ref=reference(folder/'N.json'),
                analysis_ref=reference(folder/'analysis.json'), report_ref=original_review['report_ref']))
            counts.append(dict(item=item, all_fields_exact=True, counts=comparison))
        request_ids = []
        for record in records:
            original_review = next(row for row in packet if row['item'] == record['item'])
            row = deepcopy(original_review['raw_delivery'])
            original_id = row['item_id']
            if q.get('fixture_new_M_unaccepted_delivery_case'):
                # A closed saved cell already has its historical M delivery.
                # Use a distinct TEST request to exercise the production-new-M
                # branch. All original result/account/reference fields remain.
                # The existing-raw-M recovery branch is not qualified here.
                suffix = q.get('fixture_request_suffix', ':engineering-unaccepted-M-request')
                assert suffix.startswith(':engineering-')
                row['item_id'] += suffix
                assert not any(old['item_id'] == row['item_id'] for old in body['deliveries'])
            session.record_delivery(ledger, **row)
            request_ids.append(dict(original_item_id=original_id, fixture_item_id=row['item_id'],
                comparison_id=row['comparison_id'], result_ref=row['result_ref']))
        write_json(out/'fixture-delivery-inputs.json', dict(requests=request_ids,
            scope='New-M unaccepted-delivery branch only; historical originals untouched; no production writes.'))
        computed = dict(schema='native_AER_batch_M_N_v1', status='awaiting_Root_review', records=records,
            failures=[], formal_PUBLIC=0, closed_cells=0, engineering_saved_inputs=True)
        write_json(out/'saved-M-N.json', computed)
        write_json(out/'Root-saved-batch-review.json', dict(author='/root', policy_ref=q['policy_ref'],
            M_N_result_ref=reference(out/'saved-M-N.json'), actual_Root_all_summaries_and_exceptions_reviewed=True,
            independent_reviewer=False, scientific_promotion=False, economic_reviews=reviews,
            full_review_items=[row['item'] for row in records[:2]], handled_failure_items=[],
            Root_literal_judgment=q['Root_literal_judgment'], engineering_only=True))
        public_q = dict(author='/root', policy_ref=q['policy_ref'], M_N_result_ref=reference(out/'saved-M-N.json'),
            Root_batch_review_authority_ref=reference(out/'Root-saved-batch-review.json'),
            compute_observation_root=str(out/'flow'), guard_receipt_ref=q['guard_receipt_ref'],
            batch_tag=q.get('batch_tag', 'engineering-saved-pair'), output_root=str(out/'PUBLIC'))
        public_ctx = context('publish_batch', public_q)
        result = public_ctx.callable()(public_ctx, public_q)
        assert result['status'] == 'passed' and result['closed'] == len(records)
        after, _, _ = session.load_session(ledger, materialize_accounts=False)
        for row in result['bindings']:
            spec = session._comparison(after, comparison_id=row['comparison_id'])
            if 'accounts_digest' in spec:
                spec = {**{key:value for key,value in spec.items() if key != 'accounts_digest'},
                        'accounts':session._workload_accounts(spec, Path.cwd())}
            fresh, valid, _ = inspect_comparison(spec, after, ledger.status()['state'], Path.cwd())
            assert valid
            verify_review(row['review_ref'], spec, fresh, Path.cwd())
        write_json(out/'result.json', dict(status='passed_saved_N_and_batch_PUBLIC_all_downstream',
            all_saved_N_fields_exact=True, comparisons=counts, financial_calls=0, production_writes=0,
            N_entry_ref=reference(period_aer.__file__), PUBLIC_entry_ref=reference(period_aer_batch.__file__),
            numeric_ref=q['numeric_ref'], actual_runtime=runtime_identity(),
            formal_PUBLIC=0, new_closed_cells=0, private_reviews=len(records),
            original_record_deliveries_calls=1, archive_readback_calls=1,
            fixture_delivery_inputs_ref=reference(out/'fixture-delivery-inputs.json'),
            previous_raw_M_recovery_admitted=False,
            wall_seconds=time.perf_counter()-started, PUBLIC_result_ref=reference(out/'PUBLIC/result.json')))
        print(json.dumps(dict(status='passed_saved_N_and_batch_PUBLIC_all_downstream',
            financial_calls=0, production_writes=0, seconds=time.perf_counter()-started)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    selected = parser.parse_args().input
    with removed_process_guard_scope(read_json(selected)['external_process_policy_ref']):
        main(selected)
