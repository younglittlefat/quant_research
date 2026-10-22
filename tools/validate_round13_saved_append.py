"""Characterize the original saved AER244 append with identical fixture input.

The saved Source185 technical identity is fixture data, never production
authority. Both arms use current unchanged financial code and original full
NIs. Actual current-runtime append validation is required separately.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from validate_round13_dispatch_chain import context
from validate_round13_aer_preparation import reference, read, save, load
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory,
    register_fixture_binding_groups, ReadOnlyProduction)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    q = read(json.loads(args.input.read_bytes()))
    assert q['author'] == '/root' and q['mode'] == 'saved_append_pair'
    assert q['production_writes_authorized'] is q['financial_replay_authorized'] is False
    from quant_research.lanes import aer_actual
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, contracts, execution, provider_pool, provider_binding, ledger as ledger_module
    from quant_research.continuity.models import period_aer_source as candidate
    from quant_research.core.experiment import canonical_hash
    from benchmark_round13_stages import exact

    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    template = read(q['context_template_ref'])
    template['dependencies']['archive'] = dict(module_ref=q['archive_ref'], function='archive')
    template['dependencies']['legacy_append'] = dict(module_ref=q['legacy_append_ref'], function='main')
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = load('_r13_saved_append_guard', guard_ref['path'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    original_request = read(q['original_append_request_ref'])
    saved_identity = read(original_request['identity_ref'])
    actual_runtime = contracts.runtime_identity()
    actual_code = runner.code_identity()
    assert saved_identity['environment_identity'] == contracts.environment_identity()
    financial = read(q['financial_source_check_ref'])
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    financial_keys = set()
    for row in financial['files']:
        try:
            financial_keys.add(Path(row['path']).resolve().relative_to(
                Path.cwd()/'src/quant_research').as_posix())
        except ValueError:
            pass
    assert financial_keys and set(q['required_financial_runtime_keys']) == financial_keys
    for key in financial_keys:
        assert actual_code[key] == saved_identity['code_identity'][key]
    root.mkdir(parents=True)
    save(root/'actual-current-execution-identity.json', dict(
        code_identity=actual_code, runtime_identity=actual_runtime,
        model_ref=reference(candidate.__file__), saved_identity_ref=original_request['identity_ref']))
    seed = read(q['seed_ref'])
    rows = seed['rows'][:q['seed_until_sequence']]
    production = ReadOnlyProduction()
    original_body, revision = production.get('research_session',
        seed['session']['lane']+'/'+seed['session']['run_id'], revision=original_request['expected_body_revision'])
    del seed
    save(root/'original-saved-session.json', original_body)
    assert canonical_hash(original_body) == revision
    legacy_path = Path(q['legacy_append_ref']['path']).parent
    archive = load('_r13_saved_append_original_archive', q['archive_ref']['path'])
    original_load = session.load_session
    canonical = root/'canonical'
    records = []
    for arm in ('A', 'B'):
        assert not canonical.exists()
        canonical.mkdir()
        body = deepcopy(original_body)
        body['timing_path'] = str(canonical/'task-clock.jsonl')
        Path(body['timing_path']).touch(exist_ok=False)
        store = NASFixtureStore(canonical/'central', body, canonical_hash(body), production=production)
        ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=rows)
        assert ledger.status()['state']['active_version'] == 185
        with ExitStack() as stack:
            old_path = list(sys.path)
            sys.path.insert(0, str(legacy_path))
            sys.path.insert(0, str(Path(q['archive_ref']['path']).parent))
            stack.callback(lambda: sys.path.__setitem__(slice(None), old_path))
            stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
            stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
            stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
            stack.enter_context(patch.object(provider_pool, 'ProviderPool',
                readonly_pool_factory(provider_pool, PerformanceGate, canonical/'pool')))
            # Only technical snapshot identity is frozen. Account execution,
            # original financial functions, reference SHA and all assertions
            # still run. No production store or writable production Gate exists.
            for module in (contracts, execution, provider_pool, ledger_module):
                if hasattr(module, 'runtime_identity'):
                    stack.enter_context(patch.object(module, 'runtime_identity',
                        lambda: deepcopy(saved_identity['runtime_identity'])))
            stack.enter_context(patch.object(runner, 'code_identity',
                lambda: deepcopy(saved_identity['code_identity'])))
            stack.enter_context(patch.object(runner, 'execute_account',
                side_effect=AssertionError('saved append fixture cannot replay accounts')))
            stack.enter_context(patch.dict(sys.modules, {'archive_exact_batch_catalog_v1': archive}))
            stack.enter_context(patch.object(archive, 'time', SimpleNamespace(perf_counter=lambda: 0.)))
            with store.batch_connections():
                preparation_tick = time.perf_counter()
                # Prepare the explicit NAS fixture projection before either
                # measured arm; the original saved financial inventory remains.
                session.prepare_session(ledger, run_id=body['run_id'], resume=True)
                previous = read(original_request['previous_binding_result_ref'])
                binding, pool, _ = provider_binding.load_binding(previous['binding_ref'], Path.cwd(), lane=body['lane'])
                decisions = register_fixture_binding_groups(binding, pool)
                provider_binding.require_binding(store.body, ledger.mandate(ledger.status()['state']), Path.cwd(), dispatch=True)
                save(canonical/'registered-fixture-groups.json', dict(
                    status='passed', decisions=decisions, production_gate_mutations=0,
                    boundary='Empty historical characterization fixture only; actual current integration preserves copied original Gate prefixes.'))
                preparation_seconds = time.perf_counter()-preparation_tick
                request = deepcopy(original_request)
                request.update(actual_owner_PID=os.getpid(), guard_receipt_ref=q['guard_receipt_ref'],
                    expected_body_revision=store.revision, output_root=str(canonical/'append'))
                request_ref = save(canonical/'same-input-request.json', request)
                ctx = context(template, candidate, 'append_cells', request_ref, store,
                              canonical/'src-context.json')
                ctx._modules['archive'] = archive
                legacy = load('_r13_saved_original_append', q['legacy_append_ref']['path'])
                producer = legacy if arm == 'A' else candidate
                with patch.object(producer, 'time', SimpleNamespace(perf_counter=lambda: 0.)):
                    tick = time.perf_counter()
                    if arm == 'A':
                        legacy.main(request_ref)
                    else:
                        ctx.callable()(ctx, read(request_ref))
                    seconds = time.perf_counter()-tick
                result = read(reference(canonical/'append/result.json'))
                assert result['status'] == 'passed'
                assert result['financial_calls'] == result['Source_changes'] == 0
                guard.no_financial_process()
        retained = root/('arm-'+arm)
        canonical.rename(retained)
        records.append(dict(arm=arm, wall_seconds=seconds,
            excluded_preparation_seconds=preparation_seconds, output_root=str(retained),
            producer_ref=reference(producer.__file__), actual_src_entry=(arm=='B')))
        save(root/('arm-'+arm+'-machine-clock.json'), records[-1])
    left, right = root/'arm-A/append', root/'arm-B/append'
    paths = sorted(p.relative_to(left) for p in left.rglob('*') if p.is_file())
    assert paths == sorted(p.relative_to(right) for p in right.rglob('*') if p.is_file())
    counts = dict(nodes=0, leaves=0)
    binary_files = 0
    for relative in paths:
        if relative.suffix == '.json':
            exact(json.loads((left/relative).read_bytes()), json.loads((right/relative).read_bytes()), counts=counts)
        else:
            assert (left/relative).read_bytes() == (right/relative).read_bytes()
            binary_files += 1
    ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
    result = dict(schema='round13_saved_append_migration_pair_v1',
        status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
        records=records, B_over_A=ratio, maximum_B_over_A=1.10,
        all_fields_including_nonfinancial_exact=True, comparison_counts=counts,
        binary_copies_exact=binary_files, model_ref=reference(candidate.__file__),
        historical_runtime_identity_fixture=True, actual_current_runtime_admission=False,
        original_financial_source38_unchanged=True, production_writes=0,
        financial_replays=0, normal_samples_added=0,
        scope='Saved AER244 four-cell append only; current-runtime AER245 append and full downstream chain still required.')
    save(root/'result.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
