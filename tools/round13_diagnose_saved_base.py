"""Read the first saved-M Base mismatch; stop before any binding or account write."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import sys
from unittest.mock import patch

from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)
from validate_round13_aer_preparation import read, reference, save
from validate_round13_dispatch_chain import context


def run(input_ref):
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central, performance_gate, storage
    from quant_research.continuity import central_ledger, session, provider_pool, campaign_delivery
    from quant_research.continuity.models import period_aer_source as model

    q = read(input_ref)
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    save(root/'input-reference.json', input_ref)
    technical = read(q['technical_result_ref'])
    cp = technical['after_checkpoint']
    store = NASFixtureStore.resume(Path(q['fixture_root'])/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    template = read(q['context_template_ref'])
    ctx = context(template, model, 'prepare_runtime_binding', input_ref, store, root/'context.json')
    before = ledger.status(), deepcopy(store.body), store.revision
    old = read(q['old_binding_result_ref'])
    pure = read(old['Pure_ref'])
    oracle = next(row for row in pure['rows'] if row['item'] == q['item'])
    expected = {row['role']: row['actual_execution_Base'] for row in oracle['true_Base']}
    original = campaign_delivery.prepare_base
    captured = []
    class BaseCaptured(Exception):
        pass
    def observe(*a, **k):
        actual, work, aliases = original(*a, **k)
        actual = storage.json_value(actual)
        diffs = []
        def compare(left, right, path):
            if type(left) is not type(right):
                diffs.append(dict(path=path, expected=left, actual=right))
            elif isinstance(left, dict):
                for key in sorted(set(left)|set(right)):
                    if key not in left or key not in right:
                        diffs.append(dict(path=path+'.'+key, missing=True))
                    else:
                        compare(left[key], right[key], path+'.'+key)
            elif isinstance(left, list):
                if len(left) != len(right):
                    diffs.append(dict(path=path, expected_length=len(left), actual_length=len(right)))
                else:
                    for i, (x,y) in enumerate(zip(left,right)):
                        compare(x,y,path+'['+str(i)+']')
            elif left != right:
                diffs.append(dict(path=path, expected=left, actual=right))
        compare(expected, actual, '$')
        captured.append(save(root/'Base-full-NI-diff.json', dict(status='diagnosed_not_adopted',
            item=q['item'], expected=expected, actual=actual, diffs=diffs,
            new_work_roles=list(work), alias_roles=list(aliases),
            prepared_Base_source=storage.json_value(next(iter(work.values()))['prepared']['adapter'].sources)
                if work else None, production_writes=0, financial_calls=0)))
        raise BaseCaptured()
    original_load = session.load_session
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    with ExitStack() as stack:
        provider_ref = q['original_aer_provider_ref']
        assert reference(provider_ref['path']) == provider_ref
        stack.enter_context(patch.object(sys, 'path',
            [str(helper), str(Path(provider_ref['path']).parent), *sys.path]))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, performance_gate.PerformanceGate, root/'readonly-pool')))
        stack.enter_context(patch.object(campaign_delivery, 'prepare_base', observe))
        with store.batch_connections():
            try:
                ctx.function('prepare_current_cell')(ledger, before[0], before[1], pure, q['item'],
                    ctx.ref('selector'), runtime_bridge_ref=q['runtime_bridge_ref'])
            except BaseCaptured:
                pass
    assert len(captured) == 1 and (ledger.status(), store.body, store.revision) == before
    guard.no_financial_process()
    save(root/'result.json', dict(status='passed_readonly_mismatch_diagnosis_only',
        full_diff_ref=captured[0], original_checkpoint_unchanged=True,
        production_writes=0, financial_calls=0, retry_attempts=0))
    print(captured[0], flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    args = p.parse_args()
    run(reference(args.input))
