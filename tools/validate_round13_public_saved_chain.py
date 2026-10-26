"""Real saved PUBLIC/technical APIs against a structurally private NAS Central.

No account callback and no production write capability. Frozen producer fields
and actual external clocks are recorded separately. This is not a batch resume
entry; production always uses run_native_aer_batch.py.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import time
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.batch_policy import authorized_batch
from round13_fixture_storage import (capture_fixture_ledger, fixture_output_root,
    fixture_session_loader, fixture_stage_gate_boundary, readonly_pool_factory)
from run_native_aer_batch import read, removed_process_guard_scope, preload_original_aer


def deny(*args, **kwargs):
    raise AssertionError('saved PUBLIC fixture cannot execute a financial account')


def technical_fixture(q):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import central_ledger, session, provider_pool
    from validate_round13_dispatch_chain import technical
    root = fixture_output_root(q['output_root'])
    assert q['production_writes_authorized'] is False and not root.exists()
    started = time.perf_counter()
    ledger, store, capture = capture_fixture_ledger(root, lane='adaptive_etf_rotation',
        run_id='research-period-aer-20261006', workspace=Path.cwd())
    (root/'executed-validator.py').write_bytes(Path(__file__).read_bytes())
    write_json(root/'input-ref.json', reference(q['_input_path']))
    template = read(q['context_template_ref'])
    old = deepcopy(read(q['old_runtime_request_template_ref']))
    state = ledger.status()['state']
    old['runtime'] = state['versions'][state['active_version']]['runtime']
    assert old['mandate'] == ledger.mandate(state)
    write_json(root/'old-runtime-request.json', old)
    authority = dict(technical_request_template_ref=q['technical_request_template_ref'],
        guard_receipt_ref=q['guard_receipt_ref'], old_runtime_request_ref=reference(root/'old-runtime-request.json'),
        seed_Source=state['active_version'], financial_source_check_ref=q['financial_source_check_ref'],
        historical_failure_ref=q['historical_failure_ref'])
    if q.get('source_extension_ref'):
        authority['source_extension_ref'] = q['source_extension_ref']
    reader = readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)
    original_pool, original_load = provider_pool.ProviderPool, session.load_session
    def choose_pool(ref, workspace, **kwargs):
        return (original_pool(ref, workspace, **kwargs)
            if Path(ref['path']).resolve().is_relative_to(root) else reader(ref, workspace, **kwargs))
    with ExitStack() as stack:
        stack.enter_context(removed_process_guard_scope(q['external_process_policy_ref']))
        if q.get('source_extension_ref'):
            extension = read(q['source_extension_ref'])
            stack.enter_context(authorized_batch(extension['policy_ref'], root/'flow'))
        stack.enter_context(fixture_stage_gate_boundary(root))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        # The original technical representative calls execute_account only
        # after seeding the identical cache. Its adapter.replay is already
        # forbidden by period_aer.technical_continue; retain that real path.
        stack.enter_context(patch.object(runner, 'run_campaign', deny))
        stack.enter_context(store.batch_connections())
        result_ref = technical(template, store, ledger, authority, root)
    write_json(root/'technical-complete.json', dict(result_ref=result_ref, production_writes=0))
    write_json(root/'result.json', dict(status='passed_private_original_technical_chain',
        capture_ref=reference(root/'capture-proof.json'), technical_result_ref=result_ref,
        actual_runtime=runtime_identity(), financial_calls=0, production_writes=0,
        seconds=time.perf_counter()-started))
    print('private original technical continuation passed', flush=True)


def main(path):
    q = read_json(path)
    q['_input_path'] = str(path)
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    preload_original_aer(q['financial_source_check_ref'])
    assert q['mode'] == 'technical'
    technical_fixture(q)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    main(Path(parser.parse_args().input))
