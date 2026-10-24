"""Finish unchanged src binding stages after a completed private continuation.

All writable capabilities remain in the supplied NAS fixture. No production
adoption, new M, PUBLIC, replay, model admission or baseline reset is possible.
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
from validate_round13_aer_preparation import read, reference, save, load
from validate_round13_current_binding_chain import clone_gates, invoke


def run(config_path):
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import central_ledger, provider_pool, session, provider_binding
    from quant_research.continuity.models import period_aer as model, period_aer_source as source
    from quant_research.continuity.contracts import runtime_identity

    q = read(reference(config_path))
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    assert q['financial_calls_authorized'] is q['automatic_retry'] is False
    root = fixture_output_root(q['fixture_root'])
    technical = read(q['technical_result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    assert technical['financial_replays'] == technical['new_M_N_PUBLIC'] == 0
    assert technical['changed_mandate_fields'] == []
    assert technical['all_seven_original_tables_exact'] is True
    template = read(q['binding_context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = load('_ordinary_current_binding_guard', guard_ref['path'])
    assert reference(guard.__file__) == guard_ref
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    assert not (root/'binding-tail-result.json').exists()
    recovery = q.get('recover_readonly_after_outer_guard', False)
    suffix = '-recovery' if recovery else ''
    save(root/('binding-tail'+suffix+'-input-reference.json'), reference(config_path))
    (root/('executed-original-binding-tail'+suffix+'-driver.py')).write_bytes(Path(__file__).read_bytes())
    installed = read(reference(root/'binding-install/result.json')) if recovery else None
    cp = installed['checkpoint_after'] if recovery else technical['after_checkpoint']
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    assert store.revision == cp['session_revision']
    old = read(q['old_binding_result_ref'])
    assert store.body['provider_execution_ref'] == (installed['binding_ref'] if recovery else old['binding_ref'])
    gates_ref = reference(root/'original-gates-copied-exact.json') if recovery else clone_gates(q, root)
    before = ledger.status(), (read(technical['after_body_ref']) if recovery else deepcopy(store.body))
    started = time.perf_counter()
    original_load = session.load_session
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    provider_parent = Path(template['dependencies']['original_aer_provider']['module_ref']['path']).parent
    with ExitStack() as stack:
        previous_path = list(sys.path)
        sys.path[:0] = [str(helper), str(provider_parent)]
        stack.callback(lambda: sys.path.__setitem__(slice(None), previous_path))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-readonly-pool', output_namespace=root)))
        with store.batch_connections():
            if recovery:
                prep = read(reference(root/'binding-preparation/preparation.json'))
                finite = read(reference(root/'saved-workers/result.json'))
                delivery = read(reference(root/'saved-delivery/result.json'))
                assert prep['complete_Pure_financial_rows_exact'] is True
                assert prep['old_binding_result_ref'] == q['old_binding_result_ref']
                assert finite['status'] == 'passed_saved_original_worker_runtime'
                assert finite['current_runtime'] == runtime_identity()
                assert finite['financial_replays'] == finite['PUBLIC_calls'] == 0
                assert delivery['status'] == 'passed' and delivery['full_NI_audit_and_financial_review_exact'] is True
                assert installed['status'] == 'passed'
                assert installed['financial_calls'] == installed['N_calls'] == installed['PUBLIC_calls'] == 0
                assert installed['checkpoint_before'] == technical['after_checkpoint']
            else:
                _execute_original_stages(q, root, template, store, source, model, old)
            after = ledger.status()
            assert after == before[0]
            excluded = {'provider_execution_ref', 'provider_execution_history', 'provider_execution_repairs'}
            assert {k:v for k,v in store.body.items() if k not in excluded} == {
                k:v for k,v in before[1].items() if k not in excluded}
            session.require_session(ledger, after['state'])
            provider_binding.require_binding(store.body, ledger.mandate(after['state']), Path.cwd(), dispatch=True)
            assert ledger._preflight(after['state'])['status'] == 'passed'
    for group in read(gates_ref)['groups']:
        for member in group['members']:
            assert reference(member['production_readonly_ref']['path']) == member['production_readonly_ref']
    guard.no_financial_process()
    result = dict(status='passed_private_original_technical_and_binding_tail',
        technical_result_ref=q['technical_result_ref'], installed_binding_result_ref=reference(root/'binding-install/result.json'),
        original_gate_copy_ref=gates_ref, model_ref=reference(model.__file__), source_ref=reference(source.__file__),
        private_Source=cp['Source_version'], original_binding_consumers_passed=True,
        production_writes=0, financial_calls=0, new_M=0, formal_PUBLIC=0, new_normal_samples=0,
        all_downstream_checks_passed=False,
        remaining='Saved-stage Source/profile consumers and actual old-M financial prewrite barrier',
        readonly_recovery_of_completed_stages=recovery, stages_replayed_during_recovery=0,
        wall_seconds=time.perf_counter()-started)
    save(root/'binding-tail-result.json', result)
    print(json.dumps(result), flush=True)


def _execute_original_stages(q, root, template, store, source, model, old):
    prep_q = dict(author='/root', financial_calls_authorized=False, automatic_retry=False,
        guard_receipt_ref=q['guard_receipt_ref'], old_binding_result_ref=q['old_binding_result_ref'],
        technical_result_ref=q['technical_result_ref'], financial_source_check_ref=q['financial_source_check_ref'],
        remaining_items=[], output_root=str(root/'binding-preparation'))
    prep, _ = invoke(template, source, 'prepare_runtime_binding', prep_q, store, root, 'binding-preparation')
    assert prep['complete_Pure_financial_rows_exact'] is True
    for phase, function, ref_key in (
        ('saved-workers', 'validate_saved_worker_runtime', 'saved_worker_request_template_ref'),
        ('saved-delivery', 'validate_saved_delivery', 'saved_delivery_request_template_ref')):
        request = deepcopy(read(q[ref_key]))
        request.update(author='/root', guard_receipt_ref=q['guard_receipt_ref'], output_root=str(root/phase))
        invoke(template, model, function, request, store, root, phase)
    install_q = dict(author='/root', funding_authorized=False, PUBLIC_authorized=False,
        automatic_retry=False, guard_receipt_ref=q['guard_receipt_ref'],
        preparation_ref=reference(root/'binding-preparation/preparation.json'),
        saved_worker_validation_ref=reference(root/'saved-workers/result.json'),
        saved_delivery_validation_ref=reference(root/'saved-delivery/result.json'),
        Root_Pure_adoption_ref=old['Root_Pure_adoption_ref'], output_root=str(root/'binding-install'))
    invoke(template, model, 'install_runtime_binding', install_q, store, root, 'binding-install')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    run(parser.parse_args().input)
