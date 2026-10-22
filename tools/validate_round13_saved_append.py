"""Characterize the original saved AER244 append with identical fixture input.

The saved Source185 technical identity is fixture data, never production
authority. Both arms use current unchanged financial code and original full
NIs. Actual current-runtime append validation is required separately.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch

from validate_round13_dispatch_chain import context
from validate_round13_aer_preparation import reference, read, save, load
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory,
    register_fixture_binding_groups, ReadOnlyProduction)


RECEIPT_EXCEPTION_FIELDS = frozenset((
    'schema', 'original_request_ref', 'original_postwrite_failure_ref',
    'same_original_append_only_verified', 'original_postwrite_failure_preserved',
    'original_nonprovider_body_hash_exact', 'wall_seconds', 'human_seconds'))


def parse_utc_deadline(value):
    """Accept the original PowerShell UTC spelling on the existing Python."""
    normalized = value[:-1]+'+00:00' if value.endswith('Z') else value
    normalized = re.sub(r'(\d{2}:\d{2}:\d{2})\.(\d+)([+-]\d{2}:\d{2})$',
                        lambda m: m[1]+'.'+m[2][:6].ljust(6, '0')+m[3], normalized)
    deadline = datetime.fromisoformat(normalized)
    assert deadline.tzinfo is not None and deadline.utcoffset().total_seconds() == 0
    return deadline


def authorized_receipt_comparison(left, right, request_ref, failure_ref):
    """The human exception is restricted to this successful receipt's root.

    The original recovery still verifies the complete saved session and old
    binding. Its provenance assertions must be true, not merely excluded.
    No nested field or other producer file receives an exception.
    """
    from benchmark_round13_stages import exact
    assert left['schema'] == 'Root_AER_original_finite_Pool_append_saved_tail_v1'
    assert right['schema'] == 'Root_AER_original_finite_Pool_append_v1'
    assert left['original_request_ref'] == request_ref
    assert left['original_postwrite_failure_ref'] == failure_ref
    for key in ('same_original_append_only_verified',
                'original_postwrite_failure_preserved', 'original_nonprovider_body_hash_exact'):
        assert left[key] is True, key
    assert right['wall_seconds'] == 0. and right['human_seconds'] is None
    assert not (RECEIPT_EXCEPTION_FIELDS - {'schema', 'wall_seconds', 'human_seconds'}) & right.keys()
    counts = exact({k:v for k,v in left.items() if k not in RECEIPT_EXCEPTION_FIELDS},
                   {k:v for k,v in right.items() if k not in RECEIPT_EXCEPTION_FIELDS})
    differences = []
    for key in sorted(RECEIPT_EXCEPTION_FIELDS):
        assert key in left or key in right
        assert (key in left) != (key in right) or left[key] != right[key]
        differences.append(dict(field=key, A_present=key in left, B_present=key in right,
                                A=left.get(key), B=right.get(key)))
    return counts, differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    q = read(json.loads(args.input.read_bytes()))
    assert q['author'] == '/root' and q['mode'] == 'saved_append_pair'
    assert reference(__file__) == q['expected_entry_ref']
    assert reference(sys.modules[NASFixtureStore.__module__].__file__) == q['expected_fixture_transport_ref']
    assert q['production_writes_authorized'] is q['financial_replay_authorized'] is False
    authority = read(q['exception_authorization_ref'])
    assert authority['schema'] == 'round13_scoped_append_receipt_exception_authorization'
    assert authority['user_answer'] == '好，授权你例外，继续你的目标'
    assert set(authority['allowed_receipt_fields']) == RECEIPT_EXCEPTION_FIELDS
    assert authority['all_other_fields_including_NI_books_financial_and_business_exact'] is True
    assert authority['original_assertion_and_provenance_obligations_retained'] is True
    deadline = parse_utc_deadline(authority['deadline_UTC'])
    assert datetime.now(timezone.utc) < deadline, 'Authorized engineering timebox expired'
    from quant_research.lanes import aer_actual
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, contracts, execution, provider_pool, provider_binding, ledger as ledger_module
    from quant_research.continuity.models import period_aer_source as candidate
    assert reference(candidate.__file__) == q['expected_model_ref']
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
    receipt_results = {}
    failure_ref = None
    for arm in ('A', 'B'):
        assert datetime.now(timezone.utc) < deadline, 'Preserve completed arm; engineering timebox expired'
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
                        try:
                            legacy.main(request_ref)
                        except AssertionError:
                            failure = traceback.format_exc()
                            expected = "assert {k:v for k,v in after_body.items() if k != 'provider_execution_ref'} == body"
                            assert expected in failure and 'append_current_AER_native_cells.py' in failure
                            assert not (canonical/'append/result.json').exists()
                            failure_ref = save(canonical/'original-append-postwrite-failure.json', dict(
                                schema='round13_original_append_preserved_failure', traceback=failure,
                                automatic_retry=False, original_request_ref=request_ref))
                            recovery = load('_r13_saved_original_append_recovery', q['legacy_recovery_ref']['path'])
                            assert reference(recovery.__file__) == q['legacy_recovery_ref']
                            with patch.object(recovery, 'time', SimpleNamespace(perf_counter=lambda: 0.)):
                                recovery.main(request_ref['path'], failure_ref['path'], str(canonical/'recovery'))
                        else:
                            raise AssertionError('The scoped A baseline requires the exact original postwrite failure')
                    else:
                        ctx.callable()(ctx, read(request_ref))
                    seconds = time.perf_counter()-tick
                result = read(reference(canonical/('recovery/result.json' if arm == 'A' else 'append/result.json')))
                assert result['status'] == 'passed'
                assert result['financial_calls'] == result['Source_changes'] == 0
                receipt_results[arm] = result
                save(canonical/'complete-post-state.json', dict(
                    status=ledger.status(), session=deepcopy(store.body), revision=store.revision))
                guard.no_financial_process()
        retained = root/'arm-A' if arm == 'A' else canonical
        if arm == 'A':
            canonical.rename(retained)
        records.append(dict(arm=arm, wall_seconds=seconds,
            excluded_preparation_seconds=preparation_seconds, output_root=str(retained),
            producer_ref=reference(producer.__file__), actual_src_entry=(arm=='B')))
        save(root/('arm-'+arm+'-machine-clock.json'), records[-1])
    # Retain B at the common input paths. Shared producer bytes are exact;
    # restore the distinct A failure/recovery bytes there as well so original
    # receipt references remain directly readable after characterization.
    shutil.copy2(root/'arm-A/original-append-postwrite-failure.json',
                 canonical/'original-append-postwrite-failure.json')
    shutil.copytree(root/'arm-A/recovery', canonical/'recovery')
    assert read(failure_ref)['automatic_retry'] is False
    assert read(receipt_results['A']['original_request_ref']) == read(reference(canonical/'same-input-request.json'))
    left, right = root/'arm-A/append', canonical/'append'
    # The old producer has no successful result; its real recovery receipt is
    # compared separately under the exact eight-field human authorization.
    assert not (left/'result.json').exists() and (right/'result.json').exists()
    paths = sorted(p.relative_to(left) for p in left.rglob('*') if p.is_file())
    assert paths == sorted(p.relative_to(right) for p in right.rglob('*')
                           if p.is_file() and p.relative_to(right) != Path('result.json'))
    counts = dict(nodes=0, leaves=0)
    binary_files = 0
    for relative in paths:
        if relative.suffix == '.json':
            exact(json.loads((left/relative).read_bytes()), json.loads((right/relative).read_bytes()), counts=counts)
        else:
            assert (left/relative).read_bytes() == (right/relative).read_bytes()
            binary_files += 1
    state_counts = exact(json.loads((root/'arm-A/complete-post-state.json').read_bytes()),
                         json.loads((canonical/'complete-post-state.json').read_bytes()))
    receipt_counts, receipt_differences = authorized_receipt_comparison(
        receipt_results['A'], receipt_results['B'],
        reference(canonical/'same-input-request.json'), failure_ref)
    save(root/'receipt-field-differences.json', dict(
        authorization_ref=q['exception_authorization_ref'], differences=receipt_differences,
        all_other_receipt_fields_exact=True, comparison_counts=receipt_counts))
    ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
    result = dict(schema='round13_saved_append_migration_pair_v1',
        status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
        records=records, B_over_A=ratio, maximum_B_over_A=1.10,
        all_fields_including_nonfinancial_exact=False,
        all_non_exception_fields_exact=True, allowed_receipt_fields=sorted(RECEIPT_EXCEPTION_FIELDS),
        exception_authorization_ref=q['exception_authorization_ref'], comparison_counts=counts,
        complete_post_state_exact=True, complete_post_state_counts=state_counts,
        receipt_non_exception_counts=receipt_counts,
        receipt_differences_ref=reference(root/'receipt-field-differences.json'),
        original_recovery_ref=q['legacy_recovery_ref'],
        binary_copies_exact=binary_files, model_ref=reference(candidate.__file__),
        entry_ref=reference(__file__), input_ref=json.loads(args.input.read_bytes()),
        fixture_transport_ref=q['expected_fixture_transport_ref'],
        historical_runtime_identity_fixture=True, actual_current_runtime_admission=False,
        original_financial_source38_unchanged=True, production_writes=0,
        financial_replays=0, normal_samples_added=0,
        scope='Saved AER244 four-cell append only; current-runtime AER245 append and full downstream chain still required.')
    save(root/'result.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
