"""Validate original AER continuation and binding in a NAS fixture Central.

Production exposes SQL reads only. Fixture authority, session, timing, ledger,
archive and producer outputs all reside under one independent test root.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from validate_round13_aer_preparation import reference, read, save, load
from round13_fixture_storage import (
    NASFixtureStore, NASFixtureLedger, fixture_output_root, fixture_session_loader,
    readonly_pool_factory, ReadOnlyProduction,
)


def context(template, module, function, request_ref, store, output):
    from quant_research.continuity.cell_spec import load_spec
    from quant_research.continuity.stage_context import StageContext
    config = deepcopy(template)
    config['purpose'] = 'engineering_fixture'
    stage = config['cells'][0]['stages'][0]
    stage.update(module_ref=reference(module.__file__), request_ref=request_ref)
    stage.pop('result_path', None)
    stage['function_ref'] = dict(module=module.__name__, function=function,
                                 stage_version=module.STAGE_VERSION)
    spec = load_spec(save(output, config))
    ctx = StageContext(spec, spec['cells'][0], spec['cells'][0]['stages'][0])
    ctx.isolated_backend = store
    # The technical stage's legacy utility provides explicit output-root DI.
    # Its original file, functions, financial cache and every assertion remain.
    original = ctx.module('utility')
    utility = ModuleType('_round13_fixture_utility')
    utility.__dict__.update(original.__dict__)
    utility.W = store.fixture_output_root.parent/'working'
    utility.W.mkdir(exist_ok=True)
    ctx._modules['utility'] = utility
    return ctx


def technical(ctx_template, store, ledger, q, root):
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer as model
    authority = deepcopy(read(q['technical_request_template_ref']))
    authority.update(actual_owner_PID=os.getpid(), helper_ref=reference(model.__file__),
        guard_receipt_ref=q['guard_receipt_ref'],
        old_runtime_request_ref=q['old_runtime_request_ref'],
        output_root=str(root/'working/technical-continuation'),
        reason='Isolated full original same-mandate continuation; no production registration or funding.')
    if q.get('source_extension_ref'):
        authority.update(schema='Root_AER_cached_runtime_and_Source_extension_v1',
            source_extension_ref=q['source_extension_ref'],
            Root_same_mandate_technical_revision_authorized=False,
            new_research_Source_Pure_M_N_PUBLIC_authorized=True,
            reason='Isolated additive original-source routes and cached runtime continuation; no production writes or accounts.')
    probe_ref = save(root/'technical-bootstrap.json', authority)
    ctx = context(ctx_template, model, 'technical_continue', probe_ref, store,
                  root/'technical-context-bootstrap.json')
    u = ctx.module('utility')
    status, body, before = u.point(ledger)
    old_runtime = status['state']['versions'][before['Source_version']]['runtime']
    assert read(q['old_runtime_request_ref'])['runtime'] == old_runtime
    code, runtime, environment = runner.code_identity(), runtime_identity(), environment_identity()
    delta = sorted(key for key in set(old_runtime)|set(runtime)
                   if old_runtime.get(key) != runtime.get(key))
    assert delta and before['Source_version'] == q['seed_Source']
    financial = read(q['financial_source_check_ref'])
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    prep = read(authority['preparation_ref'])
    raw = prep['identity_ref']
    strict = reference(raw['path'])
    assert all(strict[key] == value for key, value in raw.items())
    economic = read(strict)['computation_files']
    assert all(code[name] == sha for name, sha in economic.items())
    body_ref = save(root/'before-compact-body.json', body)
    authority['before_snapshot_ref'] = save(root/'before-snapshot.json', dict(
        checkpoint=before, expected_active_Source=before['Source_version'],
        compact_body_ref=body_ref, old_failure_ref=q['historical_failure_ref']))
    authority['identity_ref'] = save(root/'actual-current-identity.json', dict(
        code_identity=code, runtime_identity=runtime, environment_identity=environment))
    closeout = save(root/'before-Source-closeout.json', dict(
        status='passed_frozen_original_failure_clocks_Git_and_QA',
        references=[q['financial_source_check_ref'], q['historical_failure_ref']]))
    authority['QA_ref'] = save(root/'technical-QA.json', dict(
        status='passed', runtime_identity=runtime, code_identity=code,
        changed_runtime_files=delta, economic_code_identity=economic,
        new_financial_calls=0, before_Source_closeout_manifest_ref=closeout))
    request_ref = save(root/'technical-request.json', authority)
    ctx = context(ctx_template, model, 'technical_continue', request_ref, store,
                  root/'technical-context.json')
    started = time.perf_counter()
    ctx.callable()(ctx, read(request_ref))
    result_ref = reference(Path(authority['output_root'])/'result.json')
    result = read(result_ref)
    assert result['after_checkpoint']['Source_version'] == q['seed_Source']+1
    assert result['financial_replays'] == result['new_M_N_PUBLIC'] == 0
    save(root/'technical-machine-clock.json', dict(
        wall_seconds=time.perf_counter()-started, result_ref=result_ref,
        production_writes=0, fixture_full_original_technical_chain=True))
    return result_ref


def recover_technical_tail(template, store, ledger, q, root):
    """Continue after the actual fixture revise; never repeat seven steps."""
    from quant_research import runner
    from quant_research.continuity import session
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer as model
    output = root/'technical-tail-recovery'
    output.mkdir(exist_ok=False)
    request_ref = reference(root/'technical-request.json')
    request = read(request_ref)
    ctx = context(template, model, 'technical_continue', request_ref, store,
                  output/'context.json')
    u = ctx.module('utility')
    previous = read(request['before_snapshot_ref'])
    original_body = read(previous['compact_body_ref'])
    before = previous['checkpoint']
    status, body, current = u.point(ledger)
    assert current['Source_version'] == before['Source_version']+1
    assert status['sequence'] == q['resume_fixture_sequence']
    assert status['sha256'] == q['resume_fixture_head']
    assert body == original_body and store.revision == before['session_revision']
    identity = read(request['identity_ref'])
    assert identity == dict(code_identity=runner.code_identity(),
        runtime_identity=runtime_identity(), environment_identity=environment_identity())
    version = status['state']['versions'][current['Source_version']]
    assert version['runtime'] == identity['runtime_identity']
    assert version['mandate'] == ledger.mandate(status['state'])
    stage_output = Path(request['output_root'])
    failed = read(reference(stage_output/'failure.json'))
    assert failed['phase'] == 'same_mandate_technical_revision'
    cached_ref = reference(stage_output/'seven-steps-before-revision.json')
    cached = read(cached_ref)
    assert cached['status'] == 'passed' and cached['financial_replays'] == 0
    assert cached['full_original_NI_exact'] is cached['seven_tables_exact'] is True
    representative_ref = cached['representative_ref']
    session.validate_representative(representative_ref, ledger.workspace)
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    # These are the original remaining calls, using the same registered fixture
    # version and representative receipt. No revise or financial callback.
    session.prepare_session(ledger, run_id=u.RUN, resume=True)
    session.record_validation(ledger, representative_ref)
    final_status, final_body, final = u.point(ledger)
    assert final_status == status
    differences = sorted(key for key in set(original_body)|set(final_body)
                         if original_body.get(key) != final_body.get(key))
    assert set(differences) <= {'history_ref', 'runtime_location', 'mandate_sha256', 'validation_ref'}
    assert final_body['run_id'] == u.RUN and final_body['started_at'] == u.START
    assert final_body['timing_path'] == original_body['timing_path']
    delta = read(reference(stage_output/'explicit-runtime-only-delta.json'))
    original_clock = delta['old_timing_ref']
    with Path(final_body['timing_path']).open('rb') as stream:
        prefix = stream.read(original_clock['bytes'])
    assert len(prefix) == original_clock['bytes']
    assert hashlib.sha256(prefix).hexdigest() == original_clock['sha256']
    assert ledger._preflight(final_status['state'])['status'] == 'passed'
    guard.no_financial_process()
    final_body_ref = save(output/'after-stored-body.json', final_body)
    result = dict(status='passed_original_AER_same_mandate_cached_runtime_only', author='/root',
        before_checkpoint=before, after_checkpoint=final,
        old_runtime=delta['old_runtime'], current_runtime=identity['runtime_identity'],
        runtime_delta_ref=reference(stage_output/'explicit-runtime-only-delta.json'),
        representative_ref=representative_ref, original_full_NI=ctx.parameters['representative_account_id'],
        all_seven_original_tables_exact=True,
        current_runtime_request_ref=reference(stage_output/'current-runtime-request.json'),
        same_run_id=u.RUN, same_started_at=u.START, changed_mandate_fields=[],
        changed_session_fields=differences, original_timing_prefix_exact=True,
        financial_replays=0, new_research_Source_values=0, new_Pure=0, new_M_N_PUBLIC=0,
        gate_recoveries=0, provider_binding_repairs=0, automatic_retry=False,
        future_financial_authorized=False, after_head=final_status['sha256'],
        after_sequence=final_status['sequence'], after_body_ref=final_body_ref)
    result_ref = save(output/'result.json', result)
    save(output/'recovery-proof.json', dict(status='passed_original_remaining_calls_only',
        original_failure_ref=reference(stage_output/'failure.json'),
        retained_cached_validation_ref=cached_ref, technical_result_ref=result_ref,
        repeated_revisions=0, repeated_cached_seven_steps=0, financial_replays=0,
        fixture_ledger_workspace=str(ledger.workspace), production_writes=0))
    return result_ref


def runtime_pair(q):
    # Establish economic parent bindings before any frozen provider mount.
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.models import period_aer as baseline
    from quant_research.continuity.models import period_aer_source as candidate
    from quant_research.core.experiment import canonical_hash
    from benchmark_round13_stages import exact

    root = fixture_output_root(q['output_root'])
    resume = q.get('resume_stopped_fixture', False)
    assert root.exists() is resume and q['author'] == '/root'
    assert q['production_Central_writes_authorized'] is q['financial_replay_authorized'] is False
    template = read(q['binding_context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    assert reference(guard_ref['path']) == guard_ref
    from run_native_aer_batch import removed_external_process_guard
    guard = removed_external_process_guard(q['external_process_policy_ref'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    production = ReadOnlyProduction()
    if resume:
        store = NASFixtureStore.resume(root/'central', production=production)
        ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
            expected_head=q['resume_fixture_head'], expected_sequence=q['resume_fixture_sequence'])
        assert ledger.status()['state']['active_version'] == q['seed_Source']+1
    else:
        root.mkdir(parents=True)
        seed = read(q['seed_ref'])
        body, revision = production.get('research_session',
            seed['session']['lane']+'/'+seed['session']['run_id'], revision=q['historical_session_revision'])
        assert canonical_hash(body) == revision
        rows = seed['rows'][:q['seed_until_sequence']]
        assert rows[-1][0] == q['seed_until_sequence']
        del seed
        # Only explicit fixture output roots differ before the same input arms.
        save(root/'original-historical-session.json', body)
        body['timing_path'] = str(root/'fixture-task-clock.jsonl')
        Path(body['timing_path']).touch(exist_ok=False)
        store = NASFixtureStore(root/'central', body, canonical_hash(body), production=production)
        ledger = NASFixtureLedger(body['lane'], workspace=Path.cwd(), store=store, seed_rows=rows)
        assert ledger.status()['state']['active_version'] == q['seed_Source']
    source_template = read(q['technical_context_template_ref'])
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
            technical_ref = (recover_technical_tail(source_template, store, ledger, q, root)
                             if resume else technical(source_template, store, ledger, q, root))
            request = dict(author='/root', actual_owner_PID=os.getpid(),
                financial_calls_authorized=False, automatic_retry=False,
                guard_receipt_ref=q['guard_receipt_ref'], technical_result_ref=technical_ref,
                old_binding_result_ref=q['old_binding_result_ref'], remaining_items=q['remaining_items'],
                financial_source_check_ref=q['financial_source_check_ref'],
                output_root=str(root/'canonical-binding-preparation'))
            request_ref = save(root/'same-input-binding-request.json', request)
            fixed = datetime(2026, 10, 22, 11, 20, 33, 514050,
                             tzinfo=datetime.now().astimezone().tzinfo)
            class FrozenDateTime(datetime):
                @classmethod
                def now(cls, tz=None):
                    return fixed.astimezone(tz) if tz is not None else fixed.replace(tzinfo=None)
            before = ledger.status(), deepcopy(store.body), store.revision
            records = []
            for arm, module in [('A', baseline), ('B', candidate)]:
                ctx = context(template, module, 'prepare_runtime_binding', request_ref, store,
                              root/('context-'+arm+'.json'))
                with patch.object(module, 'time', SimpleNamespace(perf_counter=lambda: 0.)), \
                     patch.object(module, 'datetime', FrozenDateTime):
                    tick = time.perf_counter()
                    ctx.callable()(ctx, read(request_ref))
                    seconds = time.perf_counter()-tick
                canonical = Path(request['output_root'])
                retained = root/('arm-'+arm)
                assert canonical.parent == root and retained.parent == root
                canonical.rename(retained)
                records.append(dict(arm=arm, wall_seconds=seconds,
                    module_ref=reference(module.__file__), actual_src_entry=True,
                    output_root=str(retained)))
                assert (ledger.status(), store.body, store.revision) == before
            left, right = root/'arm-A', root/'arm-B'
            paths = sorted(p.relative_to(left) for p in left.rglob('*') if p.is_file())
            assert paths == sorted(p.relative_to(right) for p in right.rglob('*') if p.is_file())
            counts = dict(nodes=0, leaves=0)
            for relative in paths:
                assert relative.suffix == '.json'
                exact(json.loads((left/relative).read_bytes()), json.loads((right/relative).read_bytes()), counts=counts)
            ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
            result = dict(schema='round13_runtime_binding_saved_migration_pair_v1',
                status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
                records=records, B_over_A=ratio, maximum_B_over_A=1.10,
                all_fields_including_nonfinancial_exact=True, comparison_counts=counts,
                seed_Source=q['seed_Source'], fixture_Source=q['seed_Source']+1,
                technical_result_ref=technical_ref, real_runtime_identity=True,
                production_writes=0, financial_replays=0, normal_samples_added=0,
                scope='Saved single-hop binding migration; multi-hop current-state chain remains separate.')
            save(root/'result.json', result)
            print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    q = read(json.loads(args.input.read_bytes()))
    assert q['mode'] == 'runtime_pair'
    from run_native_aer_batch import removed_process_guard_scope
    with removed_process_guard_scope(q['external_process_policy_ref']):
        runtime_pair(q)


if __name__ == '__main__':
    main()
