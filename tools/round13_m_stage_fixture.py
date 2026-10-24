"""Prepare M migration through the original technical chain in NAS only."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from round13_fixture_storage import (
    NASFixtureLedger, NASFixtureStore, fixture_output_root,
    fixture_session_loader, readonly_pool_factory, capture_fixture_ledger,
)
from validate_round13_aer_preparation import read, reference, save, load
from validate_round13_dispatch_chain import technical


def run(config_ref):
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import central_ledger, provider_pool, session

    q = read(config_ref)
    assert q['author'] == '/root' and q['automatic_retry'] is False
    assert q['financial_calls_authorized'] is q['production_writes_authorized'] is False
    root = fixture_output_root(q['capture_root'])
    if q.get('capture_current_production_if_absent', False):
        assert not root.exists()
        entry = read(q['technical_context_template_ref'])
        guard_ref = entry['dependencies']['guard']['module_ref']
        guard = load('_round13_current_capture_guard', guard_ref['path'])
        assert reference(guard.__file__) == guard_ref
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        guard.no_financial_process()
        _, _, captured = capture_fixture_ledger(root, lane='adaptive_etf_rotation',
            run_id='research-period-aer-20261006', workspace=Path.cwd())
        assert captured['original_head'] == q['expected_production_head']
        assert captured['original_sequence'] == q['expected_production_sequence']
    capture = read(reference(root/'capture-proof.json'))
    assert capture['Source_version'] == q['seed_Source'] == 191
    assert capture['production_writes'] == capture['financial_calls'] == 0
    assert not (root/'technical-bootstrap.json').exists()
    (root/'executed-M-fixture-driver.py').write_bytes(Path(__file__).read_bytes())
    save(root/'M-fixture-input-reference.json', config_ref)
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=capture['original_head'], expected_sequence=capture['original_sequence'])
    template = read(q['technical_context_template_ref'])
    original_load = session.load_session
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    from unittest.mock import patch
    with ExitStack() as stack:
        prior_path = list(sys.path)
        sys.path.insert(0, str(helper))
        stack.callback(lambda: sys.path.__setitem__(slice(None), prior_path))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-readonly-pool')))
        with store.batch_connections():
            result_ref = technical(template, store, ledger, q, root)
    result = read(result_ref)
    assert result['after_checkpoint']['Source_version'] == 192
    assert result['financial_replays'] == result['new_M_N_PUBLIC'] == 0
    proof = dict(status='passed_fixture_only_original_Source191_to_192',
        scope='Technical fixture preparation only; M migration and production are not admitted',
        result_ref=result_ref, after_checkpoint=result['after_checkpoint'],
        production_writes=0, financial_calls=0, M_migration_admitted=False)
    save(root/'M-technical-fixture-result.json', proof)
    print(json.dumps(proof, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    run(reference(args.input))
