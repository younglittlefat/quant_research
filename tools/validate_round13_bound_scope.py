"""Same-input regression for bound-only technical binding preparation.

The saved native-alias case includes an unbound Pure definition whose original
preparation succeeds. Skipping that unused preparation must leave every output
field unchanged. The current non-alias case is checked by the full M chain.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from benchmark_round13_stages import exact
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)
from validate_round13_aer_preparation import load, read, reference, save
from validate_round13_dispatch_chain import context, technical


def run(input_ref):
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import central_ledger, session, provider_pool
    from quant_research.continuity.models import period_aer_source as candidate
    from quant_research.core.experiment import canonical_hash

    q = read(input_ref)
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    assert q['financial_calls_authorized'] is q['automatic_retry'] is False
    root = fixture_output_root(q['output_root'])
    resume = q.get('resume_after_model_name_preflight', False)
    assert root.exists() is resume
    if not resume:
        root.mkdir(parents=True)
    phase_root = root/('continuation-'+input_ref['sha256'][:12]) if resume else root
    if resume:
        phase_root.mkdir(exist_ok=False)
    save(phase_root/'input-reference.json', input_ref)
    (phase_root/'executed-binding-scope-driver.py').write_bytes(Path(__file__).read_bytes())
    prior = read(q['prior_technical_result_ref'])
    cp = prior['after_checkpoint']
    assert cp['Source_version'] == q['seed_Source']
    if resume:
        completed = read(reference(root/'working/technical-continuation/result.json'))
        cp = completed['after_checkpoint']
        assert cp['Source_version'] == q['seed_Source']+1
        store = NASFixtureStore.resume(root/'central')
        ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
            expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
        assert store.revision == cp['session_revision']
    else:
        prior_store = NASFixtureStore.resume(Path(q['prior_fixture_root'])/'central')
        prior_ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=prior_store,
            expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
        assert prior_store.revision == cp['session_revision']
        with prior_ledger._transaction() as connection:
            rows = list(prior_ledger._rows(connection))
        body = deepcopy(prior_store.body)
        timing = root/'fixture-task-clock.jsonl'
        timing.write_bytes(Path(body['timing_path']).read_bytes())
        body['timing_path'] = str(timing)
        store = NASFixtureStore(root/'central', body, canonical_hash(body))
        ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=rows)
    template = read(q['binding_context_template_ref'])
    baseline_name = 'quant_research.continuity.models._round_thirteen_bound_scope_baseline'
    assert reference(q['baseline_module_ref']['path']) == q['baseline_module_ref']
    baseline = load(baseline_name, q['baseline_module_ref']['path'])
    assert baseline_name not in sys.modules
    sys.modules[baseline_name] = baseline
    old_binding = read(q['old_binding_result_ref'])
    pure = read(old_binding['Pure_ref'])
    assert {cell['item'] for cell in old_binding['cells']} <= {row['item'] for row in pure['rows']}
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    technical_template = read(q['technical_context_template_ref'])
    provider_ref = technical_template['dependencies']['original_aer_provider']['module_ref']
    assert reference(provider_ref['path']) == provider_ref
    provider_parent = Path(provider_ref['path']).parent
    original_load = session.load_session
    records = []
    with ExitStack() as stack:
        stack.enter_context(patch.object(sys, 'path', [str(helper), str(provider_parent), *sys.path]))
        provider_module = __import__('aer_period_provider')
        assert Path(provider_module.__file__).resolve() == Path(provider_ref['path']).resolve()
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, PerformanceGate, root/'readonly-pool')))
        with store.batch_connections():
            technical_ref = (reference(root/'working/technical-continuation/result.json') if resume else
                technical(read(q['technical_context_template_ref']), store, ledger, q, root))
            request = deepcopy(read(q['binding_request_template_ref']))
            request.update(actual_owner_PID=__import__('os').getpid(),
                technical_result_ref=technical_ref, guard_receipt_ref=q['guard_receipt_ref'],
                output_root=str(phase_root/'canonical-preparation'))
            request_ref = save(phase_root/'same-input-request.json', request)
            fixed = datetime.now().astimezone()
            class FrozenDateTime(datetime):
                @classmethod
                def now(cls, tz=None):
                    return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)
            before = ledger.status(), deepcopy(store.body), store.revision
            for arm, module in [('A', baseline), ('B', candidate)]:
                # Keep the real src path rule intact. A executes the frozen
                # production function directly; B uses the actual StageContext
                # entry. No NAS baseline is registered as a production module.
                ctx = context(template, candidate, 'prepare_runtime_binding', request_ref,
                              store, phase_root/('context-'+arm+'.json'))
                with patch.object(module, 'datetime', FrozenDateTime), patch.object(
                        module, 'time', SimpleNamespace(perf_counter=lambda: 0.)):
                    tick = time.perf_counter()
                    if arm == 'A':
                        module.prepare_runtime_binding(ctx, read(request_ref))
                    else:
                        ctx.callable()(ctx, read(request_ref))
                    seconds = time.perf_counter()-tick
                Path(request['output_root']).rename(root/('arm-'+arm))
                assert (ledger.status(), store.body, store.revision) == before
                records.append(dict(arm=arm, wall_seconds=seconds, module_ref=reference(module.__file__)))
            paths = sorted(p.relative_to(root/'arm-A') for p in (root/'arm-A').rglob('*.json'))
            assert paths == sorted(p.relative_to(root/'arm-B') for p in (root/'arm-B').rglob('*.json'))
            counts = dict(nodes=0, leaves=0)
            for path in paths:
                exact(json.loads((root/'arm-A'/path).read_bytes()),
                      json.loads((root/'arm-B'/path).read_bytes()), str(path), counts)
    ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
    result = dict(status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
        records=records, B_over_A=ratio, all_fields_including_nonfinancial_exact=True,
        comparison_counts=counts, technical_result_ref=technical_ref,
        production_writes=0, financial_calls=0, new_closed_cells=0,
        scope='Saved native-alias Pure including an unbound definition; current non-alias repair is a separate chain.')
    save(root/'result.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    args = p.parse_args()
    run(reference(args.input))
