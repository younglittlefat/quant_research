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
    guard = load('_batch_saved_chain_original_guard', guard_ref['path'])
    assert reference(guard.__file__) == guard_ref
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
    main(parser.parse_args().input)
