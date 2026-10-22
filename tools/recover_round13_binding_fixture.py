"""Resume only the stopped NAS binding-install tail; keep all successful work."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

from validate_round13_aer_preparation import reference, read, save, load
from validate_round13_dispatch_chain import context
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    q = read(json.loads(args.input.read_bytes()))
    assert q['author'] == '/root' and q['mode'] == 'recover_fixture_binding_tail'
    assert q['production_Central_writes_authorized'] is q['financial_replay_authorized'] is False
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool, provider_binding
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.contracts import runtime_identity
    root = fixture_output_root(q['output_root'])
    assert root.is_dir() and not (root/'result.json').exists()
    failure = Path(q['original_owner_stderr_ref']['path']).read_text(encoding='utf-8-sig')
    assert reference(q['original_owner_stderr_ref']['path']) == q['original_owner_stderr_ref']
    assert 'provider repair must preserve the gate and retain distinct old attempt outputs' in failure
    template = read(q['binding_context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = load('_r13_resume_binding_fixture_guard', guard_ref['path'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    technical_ref = reference(root/'working/technical-continuation/result.json')
    technical = read(technical_ref)
    assert technical['status'] == 'passed_original_AER_same_mandate_cached_runtime_only'
    assert technical['current_runtime'] == runtime_identity()
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=technical['after_head'], expected_sequence=technical['after_sequence'])
    install = root/'binding-install'
    request_ref = reference(root/'binding-install-request.json')
    request = read(request_ref)
    prep = read(request['preparation_ref'])
    assert prep['complete_Pure_financial_rows_exact'] is True
    assert read(prep['new_execution_ref'])['runtime'] == runtime_identity()
    worker, delivery = read(request['saved_worker_validation_ref']), read(request['saved_delivery_validation_ref'])
    assert worker['status'] == 'passed_saved_original_worker_runtime'
    assert worker['financial_replays'] == worker['production_Gate_mutations'] == 0
    assert delivery['status'] == 'passed' and delivery['full_NI_audit_and_financial_review_exact'] is True
    result_root = root/'binding-tail-recovery'
    result_root.mkdir(exist_ok=False)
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
            readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-readonly-pool', output_namespace=root)))
        with store.batch_connections():
            ctx = context(template, model, 'install_runtime_binding', request_ref, store,
                          result_root/'context.json')
            u = ctx.module('utility')
            status, body, before = u.point(ledger)
            assert before == prep['before_checkpoint']
            old = read(prep['old_binding_result_ref'])
            assert body['provider_execution_ref'] == old['binding_ref']
            binding_ref = reference(install/'binding.json')
            packet_ref = reference(install/'provider-execution-repair.json')
            packet = read(packet_ref)
            assert packet['previous_binding_ref'] == old['binding_ref']
            assert packet['next_binding_ref'] == binding_ref
            snapshot_ref = save(result_root/'before.json', dict(checkpoint=before,
                unchanged_successful_worker_ref=request['saved_worker_validation_ref'],
                unchanged_delivery_ref=request['saved_delivery_validation_ref'],
                original_gate_repair_packet_ref=packet_ref))
            # Exercise the full original downstream validator before its CAS.
            tick = time.perf_counter()
            repaired = provider_binding.repair_binding(old['binding_ref'], binding_ref,
                body, status['state'], ctx.workspace, packet_ref)
            save(result_root/'full-original-repair-preflight.json', dict(status='passed',
                result=repaired, wall_seconds=time.perf_counter()-tick,
                current_runtime_identity=True, original_assertion_unchanged=True))
            guard.no_financial_process()
            session.prepare_session(ledger, run_id=u.RUN, resume=True,
                provider_execution_ref=binding_ref, provider_execution_repair_ref=packet_ref)
            after_status, after_body, after = u.point(ledger)
            excluded = {'provider_execution_ref', 'provider_execution_history', 'provider_execution_repairs'}
            assert after_status == status
            assert {k:v for k,v in after_body.items() if k not in excluded} == {
                k:v for k,v in body.items() if k not in excluded}
            provider_binding.require_binding(after_body, ledger.mandate(status['state']), ctx.workspace, dispatch=True)
            session.require_session(ledger, status['state'])
            guard.no_financial_process()
            result = dict(schema='Root_AER_original_finite_Pool_binding_v1', author='/root', status='passed',
                binding_ref=binding_ref, profile_ref=reference(install/'profile.json'),
                execution_ref=prep['new_execution_ref'], jobs_ref=prep['new_inventory_ref'],
                cells=prep['cells'], checkpoint_before=before, checkpoint_after=after, Pure_ref=prep['Pure_ref'],
                Root_Pure_adoption_ref=request['Root_Pure_adoption_ref'], Root_Source_adoption_ref=old['Root_Source_adoption_ref'],
                runtime_bridge_ref=prep['runtime_chain_ref'], completed_origin_Source_version=model.technical_before_source(prep, read),
                completed_carry_refs=packet['completed_carry_refs'], unsubmitted_repair_refs={}, zero_account_repair_refs={},
                repair_ref=packet_ref, Source_changes=0, financial_calls=0, N_calls=0, PUBLIC_calls=0,
                normal_samples_added=0, automatic_retry=False, new_subagents=0)
            result_ref = save(result_root/'result.json', result)
            ctx.function('archive')(store, [reference(p) for p in install.iterdir() if p.is_file()]+[
                snapshot_ref, result_ref, reference(result_root/'full-original-repair-preflight.json')],
                result_root/'independent-readback', result_root/'archive.json',
                dict(proof_ref=result_ref, financial_calls=0, Source_changes=0))
            gate_proof_ref = reference(root/'original-gates-copied-exact.json')
            for group in read(gate_proof_ref)['groups']:
                for member in group['members']:
                    assert reference(member['production_readonly_ref']['path']) == member['production_readonly_ref']
            final = dict(status='passed_current_technical_binding_chain_only',
                technical_result_ref=technical_ref, binding_preparation_ref=request['preparation_ref'],
                saved_worker_validation_ref=request['saved_worker_validation_ref'],
                saved_delivery_validation_ref=request['saved_delivery_validation_ref'],
                installed_binding_result_ref=result_ref, original_gates_fixture_copy_ref=gate_proof_ref,
                final_checkpoint=after, actual_runtime_lineage=read(prep['verified_runtime_lineage_ref']),
                original_comparison_and_delivery_counts_unchanged=True,
                original_provider_binding_dispatch_reader_passed=True,
                actual_stage_source_workspace=str(ctx.workspace), fixture_ledger_output_workspace=str(ledger.workspace),
                production_SQL_read_only=True, production_Central_writes=0, production_Gate_mutations=0,
                financial_replays=0, formal_PUBLIC_calls=0, new_closed_cells=0, new_normal_samples=0,
                original_failure_ref=q['original_owner_stderr_ref'], repeated_Source_revisions=0,
                repeated_worker_or_delivery_validations=0, repeated_Gate_recoveries=0,
                later_Source_Pure_append_PUBLIC_chain_accepted=False)
            save(root/'result.json', final)
            print(json.dumps(final), flush=True)


if __name__ == '__main__':
    main()
