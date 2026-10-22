"""Run the actual current AER technical/binding write chain in NAS Central.

This is an isolated engineering owner. It cannot write production SQL, gates,
session projections or stream rows, and it never dispatches a financial replay.
It does not by itself admit a later Source/Pure/append/PUBLIC chain.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

from validate_round13_dispatch_chain import context, technical
from validate_round13_aer_preparation import reference, read, save, load
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)


def clone_gates(q, root):
    from quant_research.adapters.performance_gate import PerformanceGate
    old = read(q['old_binding_result_ref'])
    binding = read(old['binding_ref'])
    profile = read(binding['profile_ref'])
    original = PerformanceGate(profile['gate_root'], require_nas=True)
    isolated = PerformanceGate(root/'binding-readonly-pool/gates', require_nas=True)
    groups = [*profile['groups'].values(), binding['closure_group']]
    proofs = []
    for group in groups:
        source = original._folder(group['lane'], group['comparable_key'])
        state = original._load(source)['state']
        assert not state['pending'] and state['block'] is None
        target = isolated._folder(group['lane'], group['comparable_key'])
        target.mkdir(parents=True, exist_ok=False)
        members = []
        for name in ('state.json', 'events.jsonl', 'completed.jsonl'):
            before = reference(source/name)
            data = (source/name).read_bytes()
            (target/name).write_bytes(data)
            assert (target/name).read_bytes() == data
            assert reference(source/name) == before
            members.append(dict(production_readonly_ref=before, fixture_copy_ref=reference(target/name)))
        assert isolated._load(target)['state'] == state
        proofs.append(dict(lane=group['lane'], comparable_key=group['comparable_key'],
            counters_and_fixed_baseline_exact=True, members=members))
    return save(root/'original-gates-copied-exact.json', dict(
        status='passed', groups=proofs, production_gate_mutations=0))


def invoke(template, module, function, request, store, root, name):
    request.update(actual_owner_PID=os.getpid())
    request_ref = save(root/(name+'-request.json'), request)
    ctx = context(template, module, function, request_ref, store, root/(name+'-context.json'))
    tick = time.perf_counter()
    value = ctx.callable()(ctx, read(request_ref))
    save(root/(name+'-clock.json'), dict(wall_seconds=time.perf_counter()-tick,
        request_ref=request_ref, actual_src_entry_ref=reference(module.__file__),
        production_writes=0, financial_replays=0))
    return value, request_ref


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    q = read(json.loads(args.input.read_bytes()))
    assert q['mode'] == 'current_binding_chain' and q['author'] == '/root'
    assert q['production_Central_writes_authorized'] is q['financial_replay_authorized'] is False
    assert (q['seed_Source'], q['seed_until_sequence']) in ((189, 3011), (190, 3012))
    target_source = q['seed_Source'] + 1
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool, provider_binding
    from quant_research.continuity.models import period_aer as admitted
    from quant_research.continuity.models import period_aer_source as candidate
    from quant_research.core.experiment import canonical_hash
    from quant_research.continuity.contracts import runtime_identity

    for proof_ref in (q['Source_Pure_migration_proof_ref'], q['binding_migration_proof_ref']):
        proof = read(proof_ref)
        assert proof['status'] == 'passed'
        assert proof['all_fields_including_nonfinancial_exact'] is True
        assert proof['B_over_A'] <= 1.10
        assert proof['records'][1]['module_ref'] == reference(candidate.__file__)
    template = read(q['binding_context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    assert reference(guard_ref['path']) == {**guard_ref,
        'bytes':Path(guard_ref['path']).stat().st_size}
    guard = load('_r13_current_binding_fixture_guard', guard_ref['path'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    seed = read(q['seed_ref'])
    body, rows = deepcopy(seed['session']), seed['rows']
    assert len(rows) == q['seed_until_sequence']
    assert canonical_hash(body) == seed['revision']
    del seed
    save(root/'original-current-session.json', body)
    body['timing_path'] = str(root/'fixture-task-clock.jsonl')
    Path(body['timing_path']).touch(exist_ok=False)
    store = NASFixtureStore(root/'central', body, canonical_hash(body))
    ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=rows)
    assert ledger.status()['state']['active_version'] == q['seed_Source']
    assert ledger.workspace.is_relative_to(root)
    gate_proof_ref = clone_gates(q, root)
    original_load = session.load_session
    legacy_path = Path(template['dependencies']['utility']['module_ref']['path']).parent
    with ExitStack() as stack:
        old_path = list(sys.path)
        sys.path.insert(0, str(legacy_path))
        stack.callback(lambda: sys.path.__setitem__(slice(None), old_path))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-readonly-pool')))
        with store.batch_connections():
            technical_ref = technical(read(q['technical_context_template_ref']), store, ledger, q, root)
            prep_request = dict(author='/root', financial_calls_authorized=False, automatic_retry=False,
                guard_receipt_ref=q['guard_receipt_ref'], old_binding_result_ref=q['old_binding_result_ref'],
                technical_result_ref=technical_ref, financial_source_check_ref=q['financial_source_check_ref'],
                remaining_items=[], output_root=str(root/'binding-preparation'))
            prep, _ = invoke(template, candidate, 'prepare_runtime_binding', prep_request,
                             store, root, 'binding-preparation')
            prep_ref = reference(root/'binding-preparation/preparation.json')
            assert prep['complete_Pure_financial_rows_exact'] is True
            lineage_ref = prep.get('verified_runtime_lineage_ref')
            lineage = read(lineage_ref) if lineage_ref is not None else None
            if lineage is not None:
                old_binding = read(q['old_binding_result_ref'])
                assert lineage['old_binding_Source'] == old_binding['checkpoint_after']['Source_version']
                assert lineage['current_Source'] == target_source
            worker_request = deepcopy(read(q['saved_worker_request_template_ref']))
            worker_request.update(author='/root', guard_receipt_ref=q['guard_receipt_ref'],
                                  output_root=str(root/'saved-workers'))
            worker, _ = invoke(template, admitted, 'validate_saved_worker_runtime', worker_request,
                               store, root, 'saved-workers')
            worker_ref = reference(root/'saved-workers/result.json')
            assert worker['status'] == 'passed_saved_original_worker_runtime'
            delivery_request = deepcopy(read(q['saved_delivery_request_template_ref']))
            delivery_request.update(author='/root', guard_receipt_ref=q['guard_receipt_ref'],
                                    output_root=str(root/'saved-delivery'))
            delivery, _ = invoke(template, admitted, 'validate_saved_delivery', delivery_request,
                                 store, root, 'saved-delivery')
            delivery_ref = reference(root/'saved-delivery/result.json')
            assert delivery['status'] == 'passed'
            old = read(q['old_binding_result_ref'])
            install_request = dict(author='/root', funding_authorized=False,
                PUBLIC_authorized=False, automatic_retry=False, guard_receipt_ref=q['guard_receipt_ref'],
                preparation_ref=prep_ref, saved_worker_validation_ref=worker_ref,
                saved_delivery_validation_ref=delivery_ref,
                Root_Pure_adoption_ref=old['Root_Pure_adoption_ref'],
                output_root=str(root/'binding-install'))
            installed, _ = invoke(template, admitted, 'install_runtime_binding', install_request,
                                  store, root, 'binding-install')
            installed_ref = reference(root/'binding-install/result.json')
            status, final_body, checkpoint = context(template, admitted, 'install_runtime_binding',
                reference(root/'binding-install-request.json'), store, root/'downstream-context.json'
                ).module('utility').point(ledger)
            assert checkpoint['Source_version'] == target_source
            assert status['sequence'] == q['seed_until_sequence'] + 1
            assert len(final_body['comparisons']) == len(body['comparisons'])
            assert len(final_body['deliveries']) == len(body['deliveries'])
            assert final_body.get('logical_reference_corrections') == body.get('logical_reference_corrections')
            session.require_session(ledger, status['state'])
            required = provider_binding.require_binding(final_body, ledger.mandate(status['state']),
                                                        Path.cwd(), dispatch=True)
            assert read(installed['execution_ref'])['runtime'] == runtime_identity()
            for group in read(gate_proof_ref)['groups']:
                for member in group['members']:
                    assert reference(member['production_readonly_ref']['path']) == member['production_readonly_ref']
            guard.no_financial_process()
            result = dict(status='passed_current_technical_binding_chain_only',
                technical_result_ref=technical_ref, binding_preparation_ref=prep_ref,
                saved_worker_validation_ref=worker_ref, saved_delivery_validation_ref=delivery_ref,
                installed_binding_result_ref=installed_ref, original_gates_fixture_copy_ref=gate_proof_ref,
                final_checkpoint=checkpoint, actual_runtime_lineage=lineage,
                original_comparison_and_delivery_counts_unchanged=True,
                original_logical_reference_corrections_unchanged=True,
                original_provider_binding_dispatch_reader_passed=True,
                actual_stage_source_workspace=str(Path.cwd()), fixture_ledger_output_workspace=str(ledger.workspace),
                production_SQL_read_only=True, production_Central_writes=0,
                production_Gate_mutations=0, financial_replays=0, formal_PUBLIC_calls=0,
                new_closed_cells=0, new_normal_samples=0,
                later_Source_Pure_append_PUBLIC_chain_accepted=False)
            save(root/'result.json', result)
            print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
