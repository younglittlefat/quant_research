"""Prepare a saved M's real runtime binding in independent NAS state.

This uses the original technical continuation, saved-worker validation,
saved-delivery validation and binding repair. It never dispatches M or PUBLIC.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

from round13_fixture_storage import (
    NASFixtureLedger, NASFixtureStore, fixture_output_root,
    fixture_session_loader, readonly_pool_factory,
)
from validate_round13_aer_preparation import read, reference, save
from validate_round13_current_binding_chain import clone_gates, invoke
from validate_round13_dispatch_chain import technical
from round13_saved_binding_recover import historical_gates


def run(config_ref):
    # Bind the economic parent before any frozen provider loader mounts it.
    # This is the same order used by validate_round13_current_binding_chain.
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import central_ledger, provider_pool, session
    from quant_research.continuity.models import period_aer as admitted
    from quant_research.continuity.models import period_aer_source as source
    from quant_research.core.experiment import canonical_hash

    q = read(config_ref)
    assert q['author'] == '/root' and q['automatic_retry'] is False
    assert q['financial_calls_authorized'] is q['production_writes_authorized'] is False
    old = read(q['old_binding_result_ref'])
    old_profile = read(read(old['binding_ref'])['profile_ref'])
    if not q.get('historical_before_drift_root'):
        # Do this before copying the ledger or running technical continuation.
        # A saved Source190 binding cannot be tested against live Source191
        # Gate state. Select authenticated historical inputs instead.
        actual_gate = PerformanceGate(old_profile['gate_root'], require_nas=True)
        old_entry = old_profile['execution_ref']['sha256']
        for group in old_profile['groups'].values():
            snapshot = actual_gate._load(actual_gate._folder(group['lane'], group['comparable_key']))
            assert snapshot['state']['entry_version'] == old_entry, (
                'Historical fixture Gate/binding epoch mismatch; select authenticated historical inputs')
    root = fixture_output_root(q['output_root'])
    prepared_resume = q.get('resume_after_preparation_guard_stop', False)
    guard_resume = q.get('resume_after_pre_binding_guard_stop', False) or prepared_resume
    resume = q.get('resume_after_parent_import_stop', False) or guard_resume
    assert root.exists() is resume
    if not resume:
        root.mkdir(parents=True)
    tick = time.perf_counter()
    save(root/('recovery-input-reference.json' if resume else 'input-reference.json'), config_ref)
    (root/('executed-runtime-chain-recovery-driver.py' if resume else
           'executed-runtime-chain-driver.py')).write_bytes(Path(__file__).read_bytes())
    captured = read(q['saved_input_capture_ref'])
    seed = read(q['complete_current_seed_ref'])
    body = deepcopy(read(captured['source_body_ref']))
    before = captured['checkpoint']
    assert before['Source_version'] == 190
    if resume:
        saved_technical = read(reference(root/'working/technical-continuation/result.json'))
        cp = saved_technical['after_checkpoint']
        assert cp['Source_version'] == q['seed_Source'] + 1
        store = NASFixtureStore.resume(root/'central')
        ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
            expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
        assert store.revision == cp['session_revision']
        failure = read(q['original_failure_ref'])
        assert failure['status'] == ('stopped_original_process_guard_before_binding_write' if guard_resume
                                    else 'stopped_original_parent_class_identity_before_binding_write')
        if guard_resume:
            assert failure['financial_calls'] == failure['production_writes'] == 0
            assert not (root/'binding-install/result.json').exists()
            gate_proof = reference(root/'binding-readonly-pool/authenticated-historical-gate-inputs.json')
        else:
            gate_proof = reference(root/'original-gates-copied-exact.json')
    elif q.get('refresh_previous_fixture_ref') is not None:
        prior = read(q['refresh_previous_fixture_ref'])
        cp = prior['after_checkpoint']
        assert cp['Source_version'] == q['seed_Source'] and q['seed_Source'] >= 191
        previous_root = fixture_output_root(q['previous_fixture_root'])
        previous_store = NASFixtureStore.resume(previous_root/'central')
        previous_ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=previous_store,
            expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
        assert previous_store.revision == cp['session_revision']
        body = deepcopy(previous_store.body)
        with previous_ledger._transaction() as connection:
            rows = list(previous_ledger._rows(connection))
        assert len(rows) == cp['ledger_sequence']
        save(root/'retained-previous-technical-input.json', dict(
            original_technical_ref=q['refresh_previous_fixture_ref'], checkpoint=cp,
            repeated_technical_versions=0, original_failure_refs=q['retained_failure_refs']))
        original_timing = Path(body['timing_path'])
        timing = root/'fixture-task-clock.jsonl'
        timing.write_bytes(original_timing.read_bytes())
        body['timing_path'] = str(timing)
        store = NASFixtureStore(root/'central', body, canonical_hash(body))
        ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=rows)
        assert ledger.status()['sha256'] == cp['ledger_sha256']
        if q.get('historical_before_drift_root'):
            _, gate_proof = historical_gates(q, root/'binding-readonly-pool', old)
        else:
            gate_proof = clone_gates(q, root)
    else:
        assert q['seed_Source'] == 190
        original_timing = Path(body['timing_path'])
        timing = root/'fixture-task-clock.jsonl'
        timing.write_bytes(original_timing.read_bytes())
        save(root/'timing-input-copy.json', dict(original_ref=reference(original_timing),
            fixture_ref=reference(timing), reason='Only fixture output capability changes.'))
        body['timing_path'] = str(timing)
        store = NASFixtureStore(root/'central', body, canonical_hash(body))
        rows = seed['rows'][:before['ledger_sequence']]
        ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=rows)
        assert ledger.status()['sha256'] == before['ledger_sha256']
        if q.get('historical_before_drift_root'):
            _, gate_proof = historical_gates(q, root/'binding-readonly-pool', old)
        else:
            gate_proof = clone_gates(q, root)
    assert old['binding_ref'] == body['provider_execution_ref']
    sequence_before = ledger.status()['sequence']
    template = read(q['binding_context_template_ref'])
    original_load = session.load_session
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    with ExitStack() as stack:
        old_path = list(sys.path)
        sys.path.insert(0, str(helper))
        stack.callback(lambda: sys.path.__setitem__(slice(None), old_path))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-readonly-pool')))
        with store.batch_connections():
            technical_ref = (reference(root/'working/technical-continuation/result.json') if resume else
                technical(read(q['technical_context_template_ref']), store, ledger, q, root))
            assert read(technical_ref)['current_runtime'] == __import__(
                'quant_research.continuity.contracts', fromlist=['runtime_identity']).runtime_identity()
            registered = {c['comparison_id'] for c in body['comparisons']}
            remaining = [c['item'] for c in old['cells'] if c['comparison_id'] not in registered]
            assert q['item'] in remaining
            prep_name = 'binding-preparation-recovered' if resume else 'binding-preparation'
            preparation_request = dict(
                author='/root', financial_calls_authorized=False, automatic_retry=False,
                guard_receipt_ref=q['guard_receipt_ref'], old_binding_result_ref=q['old_binding_result_ref'],
                technical_result_ref=technical_ref, financial_source_check_ref=q['financial_source_check_ref'],
                remaining_items=remaining, output_root=str(root/prep_name))
            if q.get('point_model_preparation'):
                preparation_request['point_model_preparation'] = q['point_model_preparation']
            if prepared_resume:
                prep_ref = q['completed_preparation_ref']
                prep_name = Path(prep_ref['path']).parent.name
                assert reference(root/prep_name/'preparation.json') == prep_ref
                preparation = read(prep_ref)
                clock = read(reference(root/(prep_name+'-clock.json')))
                assert clock['actual_src_entry_ref'] == reference(source.__file__)
                assert preparation['before_checkpoint'] == read(technical_ref)['after_checkpoint']
                assert read(preparation['new_execution_ref'])['runtime'] == __import__(
                    'quant_research.continuity.contracts', fromlist=['runtime_identity']).runtime_identity()
                save(root/'completed-preparation-reuse-proof.json', dict(
                    status='passed', preparation_ref=prep_ref, actual_src_ref=reference(source.__file__),
                    successful_stage_replayed=False, financial_calls=0, production_writes=0))
            else:
                preparation, _ = invoke(template, source, 'prepare_runtime_binding', preparation_request,
                    store, root, prep_name)
            if q.get('point_model_preparation'):
                assert preparation['complete_Pure_financial_rows_exact'] is False
                assert preparation['bound_Pure_financial_rows_exact'] is True
                assert preparation['unbound_Base_runtime_only_reprepared'] is True
            else:
                assert preparation['complete_Pure_financial_rows_exact'] is True
            if q.get('stop_after_preparation', False):
                assert q.get('point_model_preparation') and not q.get('point_model_validation_ref')
                save(root/'result.json', dict(status='passed_fixture_point_model_preparation_only',
                    preparation_ref=reference(root/prep_name/'preparation.json'),
                    technical_result_ref=technical_ref, production_writes=0, financial_calls=0,
                    model_registered=False, binding_installed=False, M_migration_admitted=False))
                return
            worker_name = 'saved-workers-recovered' if prepared_resume else 'saved-workers'
            delivery_name = 'saved-delivery-recovered' if prepared_resume else 'saved-delivery'
            worker_request = deepcopy(read(q['saved_worker_request_template_ref']))
            worker_request.update(author='/root', guard_receipt_ref=q['guard_receipt_ref'],
                                  output_root=str(root/worker_name))
            invoke(template, admitted, 'validate_saved_worker_runtime', worker_request,
                   store, root, worker_name)
            delivery_request = deepcopy(read(q['saved_delivery_request_template_ref']))
            delivery_request.update(author='/root', guard_receipt_ref=q['guard_receipt_ref'],
                                    output_root=str(root/delivery_name))
            invoke(template, admitted, 'validate_saved_delivery', delivery_request,
                   store, root, delivery_name)
            # Root's isolated adoption records the exact Pure it has read. The
            # immutable production adoption remains a retained input reference.
            adoption = deepcopy(read(old['Root_Pure_adoption_ref']))
            adoption['Pure_result_ref'] = preparation['Pure_ref']
            if not q.get('point_model_preparation'):
                assert read(preparation['Pure_ref'])['rows'] == read(old['Pure_ref'])['rows']
            adoption_ref = save(root/'Root-fixture-same-financial-Pure-adoption.json', adoption)
            install_request = dict(
                author='/root', funding_authorized=False, PUBLIC_authorized=False, automatic_retry=False,
                guard_receipt_ref=q['guard_receipt_ref'],
                preparation_ref=reference(root/prep_name/'preparation.json'),
                saved_worker_validation_ref=reference(root/worker_name/'result.json'),
                saved_delivery_validation_ref=reference(root/delivery_name/'result.json'),
                Root_Pure_adoption_ref=adoption_ref, output_root=str(root/'binding-install'))
            if q.get('point_model_preparation'):
                install_request['point_model_validation_ref'] = q['point_model_validation_ref']
            installed, _ = invoke(template, admitted, 'install_runtime_binding', install_request,
                store, root, 'binding-install')
            assert installed['checkpoint_after']['Source_version'] == q['seed_Source']+1
            assert ledger.status()['sequence'] == sequence_before+(0 if resume else 1)
            for group in read(gate_proof)['groups']:
                for member in group.get('members', []):
                    assert reference(member['production_readonly_ref']['path']) == member['production_readonly_ref']
    result = dict(status='passed_saved_M_current_runtime_binding_fixture_only',
        item=q['item'], technical_result_ref=technical_ref,
        binding_result_ref=reference(root/'binding-install/result.json'),
        gates_exact_copy_ref=gate_proof, after_checkpoint=installed['checkpoint_after'],
        wall_seconds=time.perf_counter()-tick, production_writes=0, financial_replays=0,
        M_migration_admitted=False, new_closed_cells=0)
    save(root/'result.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    run(reference(args.input))
