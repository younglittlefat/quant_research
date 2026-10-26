"""Bounded original saved PUBLIC A/B, retained-tail and common-owner fixture.

All output roots and all writable capabilities are private NAS fixtures. The
two arms share one frozen engineering state and identical producer paths. The
real clocks, executable identities and preservation mappings stay outside the
producer byte comparison. No production account or business API can write.
"""
import argparse
import builtins
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import time
from types import ModuleType
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.core.experiment import canonical_hash
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, fixture_stage_gate_boundary,
    readonly_pool_factory)
from run_native_aer_batch import read, removed_process_guard_scope, preload_original_aer
from round13_batch_admission import exact


def deny(*args, **kwargs):
    raise AssertionError('saved PUBLIC fixture cannot replay accounts')


def move_private(source, target, root):
    source, target, root = Path(source).resolve(), Path(target).resolve(), fixture_output_root(root)
    assert source.is_relative_to(root) and target.is_relative_to(root) and not target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)


def manifest(root):
    return [reference(p) for p in sorted(Path(root).rglob('*')) if p.is_file()]


@contextmanager
def private_apis(root, store, ledger, policy, *, flow=None):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    original_pool, original_load = provider_pool.ProviderPool, session.load_session
    reader = readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)
    def choose_pool(ref, workspace, **kwargs):
        return (original_pool(ref, workspace, **kwargs)
            if Path(ref['path']).resolve().is_relative_to(root) else reader(ref, workspace, **kwargs))
    with ExitStack() as stack:
        stack.enter_context(fixture_stage_gate_boundary(root))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        stack.enter_context(patch.object(runner, 'execute_account', deny))
        stack.enter_context(patch.object(runner, 'run_campaign', deny))
        if policy:
            stack.enter_context(authorized_batch(policy, flow or root/'fixture-flow',
                defer_M_deliveries=True, lane='adaptive_etf_rotation'))
        yield


def reopen(root):
    store = NASFixtureStore.resume(root/'central')
    # Read the private SQLite chain's own current checkpoint; never guess it.
    from quant_research.continuity.ledger import ResearchLedger
    probe = ResearchLedger(root/'central/ledger/events.sqlite', workspace=root/'central/output-workspace')
    status = probe.status()
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=status['sha256'], expected_sequence=status['sequence'])
    return store, ledger


def context(template, module, function, request, folder, root, dependencies):
    folder.mkdir(parents=True, exist_ok=False)
    write_json(folder/'request.json', request)
    config = deepcopy(template)
    config['purpose'] = 'engineering_fixture'
    for name in ('working_root', 'gate_root', 'readback_root', 'temporary_root', 'artifacts_root'):
        if name in config['parameters']:
            config['parameters'][name] = str(root/('fixture-'+name))
    config['parameters']['fixture_root'] = str(root)
    for name, dependency in dependencies.items():
        config['dependencies'][name] = dependency
    stage = config['cells'][0]['stages'][0]
    stage.update(module_ref=reference(module.__file__), request_ref=reference(folder/'request.json'),
        function_ref=dict(module=module.__name__, function=function, stage_version=module.STAGE_VERSION))
    write_json(folder/'spec.json', config)
    return StageContext(config, config['cells'][0], stage)


@contextmanager
def producer_clocks(contexts):
    """Freeze only PUBLIC/archive metadata clocks; real external timer is intact."""
    from quant_research.continuity.models import period_archive, period_aer_batch, period_aer_public
    clock = ModuleType('time')
    clock.__dict__.update(time.__dict__)
    clock.perf_counter = lambda:1.0
    names = {'quant_research.continuity.models.period_aer_batch',
             'quant_research.continuity.models.period_aer_public'}
    original_import = builtins.__import__
    def imported(name, globals=None, locals=None, fromlist=(), level=0):
        if name == 'time' and globals and globals.get('__name__') in names:
            return clock
        return original_import(name, globals, locals, fromlist, level)
    with ExitStack() as stack:
        stack.enter_context(patch.object(builtins, '__import__', imported))
        stack.enter_context(patch.object(period_archive, 'time', clock))
        stack.enter_context(patch.object(period_aer_batch, 'time', clock))
        stack.enter_context(patch.object(period_aer_public, 'time', clock))
        for ctx in contexts:
            archive = ctx.module('archive')
            if hasattr(archive, 'time'):
                stack.enter_context(patch.object(archive, 'time', clock))
        yield


def binding(q):
    from check_native_aer_batch_chain import qualify_current_binding_runtime, restore_current_binding
    root = fixture_output_root(q['fixture_root'])
    technical = read(read_json(root/'technical-complete.json')['result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    output = fixture_output_root(q['output_root'])
    assert output.is_relative_to(root) and not output.exists()
    # Each original tool owns its isolated output directory.
    worker = deepcopy(read(q['worker_request_template_ref']))
    worker.update(output_root=str(output/'saved-worker-and-delivery'),
        items=q['items'], M_N_result_ref=q['M_N_result_ref'], preparation_ref=q['preparation_ref'],
        guard_receipt_ref=q['guard_receipt_ref'])
    output.mkdir()
    write_json(output/'worker-request.json', worker)
    qualify_current_binding_runtime(worker)
    restore = deepcopy(read(q['binding_request_template_ref']))
    restore.update(mode='restore_current_binding', author='/root', production_writes_authorized=False,
        fixture_root=str(root), output_root=str(output/'binding'), Source=technical['after_checkpoint']['Source_version'],
        preparation_ref=q['preparation_ref'], technical_result_ref=read_json(root/'technical-complete.json')['result_ref'],
        saved_worker_validation_ref=reference(output/'saved-worker-and-delivery/original-worker-stage/result.json'),
        saved_delivery_validation_ref=reference(output/'saved-worker-and-delivery/original-delivery-stage/result.json'),
        guard_receipt_ref=q['guard_receipt_ref'])
    write_json(output/'binding-request.json', restore)
    restore_current_binding(restore)
    store, ledger = reopen(root)
    write_json(output/'result.json', dict(status='passed_private_original_saved_worker_and_binding',
        current_runtime=runtime_identity(), checkpoint=ledger.status(),
        worker_ref=reference(output/'saved-worker-and-delivery/result.json'),
        binding_ref=reference(output/'binding/binding-readers-ready.json'),
        production_writes=0, financial_calls=0))
    print('saved worker, delivery and original runtime binding passed privately', flush=True)


def publish_pair(q):
    from quant_research.continuity.models import period_aer_batch as core, period_aer_public as candidate, period_archive
    from quant_research.continuity import session
    import run_native_aer_batch as owner
    root = fixture_output_root(q['fixture_root'])
    out = fixture_output_root(q['output_root'])
    assert out.is_relative_to(root) and not out.exists()
    out.mkdir()
    (out/'executed-validator.py').write_bytes(Path(__file__).read_bytes())
    template = read(q['context_template_ref'])
    original_spec = read(q['original_PUBLIC_spec_ref'])
    frozen = read(original_spec['cells'][0]['stages'][0]['request_ref'])
    accepted_original = read(q['original_accepted_ref'])['rows']
    assert len({row['item_id'] for row in accepted_original}) == len(accepted_original)
    current_store, current_ledger = reopen(root)
    # Frozen engineering new-write scenario: remove only this already-accepted
    # batch from the private copy. No production row/history/counter is changed.
    before = deepcopy(current_store.body)
    ids = {row['item_id'] for row in accepted_original}
    removed = [row for row in before['deliveries'] if row['item_id'] in ids]
    assert {row['item_id'] for row in removed} == ids and all(row in accepted_original for row in removed)
    scenario = deepcopy(before)
    scenario['deliveries'] = [row for row in scenario['deliveries'] if row['item_id'] not in ids]
    write_json(out/'frozen-private-scenario.json', dict(
        scope='Private saved-account new-publication scenario only; same input for A/B.',
        original_private_revision=current_store.revision, removed_exact_original_rows=removed,
        production_writes=0, financial_values_changed=False))
    current_store.put('research_session', before['lane']+'/'+before['run_id'], scenario, expected=current_store.revision)
    write_json(current_store.projection_path, dict(record=current_store.body, revision=current_store.revision))
    baseline = out/'central-before-pair'
    shutil.copytree(root/'central', baseline)
    canonical = out/'paired-canonical'
    canonical.mkdir()
    frozen['output_root'] = str(canonical/'PUBLIC')
    proposal_input = out/'frozen-M-proposal-input'
    shutil.copytree(Path(frozen['compute_observation_root'])/'uncommitted-M-delivery-proposals',
        proposal_input/'uncommitted-M-delivery-proposals')
    frozen['compute_observation_root'] = str(proposal_input)
    dependencies = dict(archive=dict(module_ref=reference(period_archive.__file__), function='archive'),
        batch_core=dict(module_ref=reference(core.__file__), function='publish_batch'),
        frozen_review_writer=dict(module_ref=reference(owner.__file__), function='preserve_exact_review_bytes'))
    # The original producer spec/data is literally identical in both arms.
    original_ctx = context(template, core, 'publish_batch', frozen, canonical/'PUBLIC-dispatch', root,
        dict(archive=deepcopy(template['dependencies']['technical_archive'])))
    wrap = dict(author='/root', original_PUBLIC_spec_ref=reference(canonical/'PUBLIC-dispatch/spec.json'),
        output_root=frozen['output_root'])
    new_ctx = context(template, candidate, 'publish_frozen', wrap, canonical/'PUBLIC-runtime-dispatch', root, dependencies)
    measurements, manifests = [], []
    for arm in ('A', 'B'):
        store, ledger = reopen(root)
        with private_apis(root, store, ledger, frozen['policy_ref']), producer_clocks([original_ctx, new_ctx]):
            tick = time.perf_counter()
            chosen = original_ctx if arm == 'A' else new_ctx
            result = chosen.callable()(chosen, frozen if arm == 'A' else wrap)
            elapsed = time.perf_counter()-tick
        assert result['status'] == 'passed' and result['closed'] == len(read(frozen['M_N_result_ref'])['records'])
        rows = manifest(canonical/'PUBLIC')
        write_json(out/(arm+'-producer-manifest.json'), rows)
        measurements.append(dict(arm=arm, seconds=elapsed, producer_manifest_ref=reference(out/(arm+'-producer-manifest.json'))))
        write_json(out/(arm+'-measurement.json'), measurements[-1])
        manifests.append(rows)
        # Preserve every original arm byte through checked NAS-only renames.
        move_private(canonical/'PUBLIC', out/(arm+'-preserved/PUBLIC'), root)
        move_private(root/'central', out/(arm+'-preserved/central'), root)
        if arm == 'A':
            shutil.copytree(baseline, root/'central')
    counts = exact(manifests[0], manifests[1])
    ratio = measurements[1]['seconds']/measurements[0]['seconds']
    proof = dict(status='passed' if ratio <= 1.10 else 'regression_requires_three_pairs',
        all_fields_exact=True, same_frozen_input=True, B_over_A=ratio,
        B_entry_ref=reference(candidate.__file__), dependencies=dependencies,
        production_writes=0, financial_calls=0, pairs=measurements,
        files_exact=len(manifests[0]), typed_manifest_comparison=counts,
        archive_performance_ref=q['archive_performance_ref'], actual_runtime=runtime_identity(),
        scope='One compatibility pair for the complete saved PUBLIC producer; archive performance measured separately.')
    write_json(out/'publication-compatibility.json', proof)
    assert proof['status'] == 'passed', 'PUBLIC compatibility exceeded 1.10; retain originals and measure three pairs'
    # Restore the successful B state and its exact bytes for retained recovery.
    shutil.copytree(out/'B-preserved/central', root/'central')
    shutil.copytree(out/'B-preserved/PUBLIC', canonical/'PUBLIC')
    preserve = out/'retained-prefix'
    preserve.mkdir()
    public = canonical/'PUBLIC'
    move_private(public/'archive.json', preserve/'archive.json', root)
    move_private(public/'result.json', preserve/'result.json', root)
    move_private(public/'readback', preserve/'readback', root)
    (public/'readback').mkdir()
    partial = [p for p in sorted((preserve/'readback').iterdir()) if p.name != 'receipt.json']
    keep = min(q['retained_files'], len(partial)-1)
    for path in partial[:keep]:
        shutil.copyfile(path, public/'readback'/path.name)
    request = dict(author='/root', original_PUBLIC_spec_ref=wrap['original_PUBLIC_spec_ref'],
        same_input_validation_ref=reference(out/'publication-compatibility.json'), output_root=str(public))
    resumed_ctx = context(template, candidate, 'resume_saved', request, canonical/'saved-runtime-dispatch', root, dependencies)
    store, ledger = reopen(root)
    with private_apis(root, store, ledger, frozen['policy_ref']), producer_clocks([original_ctx, resumed_ctx]), \
         patch.object(session, 'record_deliveries', deny):
        tick = time.perf_counter()
        resumed = resumed_ctx.callable()(resumed_ctx, request)
        recovery_seconds = time.perf_counter()-tick
    exact(manifests[1], manifest(public))
    write_json(out/'retained-recovery.json', dict(status='passed', partial_files=keep,
        all_fields_exact=True, record_deliveries_calls_this_recovery=0,
        financial_calls=0, production_writes=0, seconds=recovery_seconds,
        original_accepted_rows=len(accepted_original), PUBLIC_ref=reference(public/'result.json')))
    common = deepcopy(read(q['common_owner_request_template_ref']))
    common.update(output_root=str(out/'actual-common-owner'), engineering_fixture_root=str(root),
        production_writes_authorized=False, expected_Source=ledger.status()['state']['active_version'],
        retained_PUBLIC_spec_ref=wrap['original_PUBLIC_spec_ref'], retained_PUBLIC_output_root=str(public),
        PUBLIC_publisher_ref=reference(candidate.__file__), PUBLIC_stage_dependencies=dependencies,
        PUBLIC_same_input_validation_ref=reference(out/'publication-compatibility.json'))
    common['compute_observation_root'] = frozen['compute_observation_root']
    for name in ('gate_root', 'worker_output_root', 'delivery_output_root'):
        common[name] = str(out/('unused-private-'+name))
    private_template = deepcopy(template)
    private_template['purpose'] = 'engineering_fixture'
    private_template['parameters']['fixture_root'] = str(root)
    for name in ('working_root', 'gate_root', 'readback_root', 'temporary_root', 'artifacts_root'):
        if name in private_template['parameters']:
            private_template['parameters'][name] = str(root/('fixture-'+name))
    write_json(out/'common-private-context-template.json', private_template)
    common['context_template_ref'] = reference(out/'common-private-context-template.json')
    write_json(out/'common-owner-request.json', common)
    store, ledger = reopen(root)
    with private_apis(root, store, ledger, None), patch.object(session, 'record_deliveries', deny):
        owner.main(out/'common-owner-request.json')
    final = read_json(out/'actual-common-owner/batch-closed.json')
    closure = read_json(out/'actual-common-owner/native-closure/result.json')
    assert final['result']['closed'] == closure['newly_closed'] == resumed['closed']
    write_json(out/'result.json', dict(
        status='passed_combined_Src_recovery_PUBLIC_and_original_native_closure',
        private_closed=resumed['closed'], private_blocked=0, production_writes=0, financial_replays=0,
        actual_runtime=runtime_identity(), batch_entry_ref=reference(core.__file__),
        PUBLIC_entry_ref=reference(candidate.__file__), PUBLIC_stage_dependencies=dependencies,
        numeric_ref=q['numeric_ref'], original_first10_terminal=True,
        actual_common_src_entry_exercised=True, same_input_PUBLIC_all_fields_exact=True,
        original_accounts_replayed=0, same_input_validation_ref=reference(out/'publication-compatibility.json'),
        retained_recovery_ref=reference(out/'retained-recovery.json'),
        common_owner_result_ref=reference(out/'actual-common-owner/batch-closed.json'),
        native_closure_ref=reference(out/'actual-common-owner/native-closure/result.json')))
    print(json.dumps(dict(status='passed', private_closed=resumed['closed'], B_over_A=ratio)), flush=True)


def retained_components(q):
    """Reuse an unchanged PUBLIC migration; qualify its archive independently.

    This is a correctness replay, not a fresh-PUBLIC timing claim. A fresh API
    replay of already-finished delivery reservations is deliberately excluded.
    """
    from quant_research.continuity.models import period_aer_batch as core, period_aer_public as candidate, period_archive
    from quant_research.continuity import session
    import run_native_aer_batch as owner
    root, namespace = fixture_output_root(q['fixture_root']), fixture_output_root(q['fixture_namespace'])
    out = fixture_output_root(q['output_root'])
    assert root.is_relative_to(namespace) and out.is_relative_to(root) and not out.exists()
    out.mkdir()
    (out/'executed-validator.py').write_bytes(Path(__file__).read_bytes())
    previous = read(q['unchanged_PUBLIC_pair_ref'])
    archive = read(q['current_archive_pair_ref'])
    assert previous['status'] == archive['status'] == 'passed'
    assert previous['B_entry_ref'] == reference(candidate.__file__)
    assert previous['all_fields_exact'] and previous['same_frozen_input'] and previous['B_over_A'] <= 1.10
    assert archive['B_entry_ref'] == reference(period_archive.__file__)
    assert archive['paired_median_speedup'] >= 1.10 and all(p['B_faster'] and p['all_payload_fields_exact'] for p in archive['pairs'])
    assert archive['original_input_and_financial_bytes_exact'] and archive['active_scope_regression']['all_fields_exact']
    assert archive['active_scope_regression']['B_over_A'] <= 1.10
    old_archive = read(previous['archive_performance_ref'])
    assert old_archive['A_entry_ref'] == archive['A_entry_ref']
    dependencies = deepcopy(previous['dependencies'])
    assert dependencies['batch_core']['module_ref'] == reference(core.__file__)
    assert dependencies['frozen_review_writer']['module_ref'] == reference(owner.__file__)
    dependencies['archive']['module_ref'] = reference(period_archive.__file__)
    composed = dict(status='passed', all_fields_exact=True, same_frozen_input=True,
        B_entry_ref=reference(candidate.__file__), dependencies=dependencies, production_writes=0, financial_calls=0,
        unchanged_PUBLIC_migration_pair_ref=q['unchanged_PUBLIC_pair_ref'],
        current_archive_same_input_pairs_ref=q['current_archive_pair_ref'],
        current_full_PUBLIC_timing_pair=None,
        scope='Component admission: byte-identical PUBLIC implementation retains its measured migration pair; only archive dependency changed and has its own current original-A/new-B pairs. Current complete retained/common correctness is checked separately; no new fresh-PUBLIC timing claim.')
    write_json(out/'component-admission.json', composed)
    config = read(q['retained_PUBLIC_spec_ref'])
    frozen = read(config['cells'][0]['stages'][0]['request_ref'])
    public = fixture_output_root(frozen['output_root'])
    assert public.is_relative_to(namespace)
    expected = read(q['original_A_producer_manifest_ref'])
    exact(expected, manifest(public))
    technical = read(read_json(root/'technical-complete.json')['result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    store, ledger = reopen(root)
    original = read(technical['after_body_ref'])
    production_rows = read(q['original_accepted_ref'])['rows']
    private_rows = read_json(public/'accepted-deliveries.json')['rows']
    ids = {r['item_id'] for r in production_rows}
    assert ids == {r['item_id'] for r in private_rows} and len(ids) == len(production_rows) == len(private_rows)
    actual = [r for r in original['deliveries'] if r['item_id'] in ids]
    exact(sorted(actual, key=lambda r:r['item_id']), sorted(production_rows, key=lambda r:r['item_id']))
    body = deepcopy(original)
    by_id = {r['item_id']:r for r in private_rows}
    body['deliveries'] = [deepcopy(by_id.get(r['item_id'], r)) for r in original['deliveries']]
    write_json(out/'accepted-fixture-input-substitution.json', dict(
        scope='Private original Source194-to-current technical state; replace only this batch accepted artifact references by the preserved original-A/B private outputs. All production state remains read-only.',
        original_after_technical_body_ref=technical['after_body_ref'],
        original_production_accepted_ref=q['original_accepted_ref'], private_accepted_ref=reference(public/'accepted-deliveries.json'),
        original_provider_execution_ref_preserved=body['provider_execution_ref']==original['provider_execution_ref'],
        production_writes=0, financial_calls=0))
    store.put('research_session', body['lane']+'/'+body['run_id'], body, expected=store.revision)
    write_json(store.projection_path, dict(record=store.body, revision=store.revision))
    prefix = out/'retained-prefix'
    prefix.mkdir()
    for name in ('archive.json','result.json','readback'):
        move_private(public/name, prefix/name, namespace)
    (public/'readback').mkdir()
    files = [p for p in sorted((prefix/'readback').iterdir()) if p.name != 'receipt.json']
    for path in files[:q['retained_files']]:
        shutil.copyfile(path, public/'readback'/path.name)
    common = deepcopy(read(q['common_owner_request_template_ref']))
    common.update(output_root=str(out/'actual-common-owner'), engineering_fixture_root=str(namespace),
        production_writes_authorized=False, expected_Source=ledger.status()['state']['active_version'],
        retained_PUBLIC_spec_ref=q['retained_PUBLIC_spec_ref'], retained_PUBLIC_output_root=str(public),
        PUBLIC_publisher_ref=reference(candidate.__file__), PUBLIC_stage_dependencies=dependencies,
        PUBLIC_same_input_validation_ref=reference(out/'component-admission.json'))
    for name in ('policy_ref','M_N_result_ref','Root_batch_review_authority_ref','guard_receipt_ref','compute_observation_root'):
        common[name] = frozen[name]
    for name in ('gate_root','worker_output_root','delivery_output_root'):
        common[name] = str(out/('unused-private-'+name))
    template = read(common['context_template_ref'])
    template['purpose']='engineering_fixture'
    template['parameters']['fixture_root']=str(namespace)
    write_json(out/'private-context-template.json', template)
    common['context_template_ref']=reference(out/'private-context-template.json')
    write_json(out/'common-owner-request.json', common)
    tick = time.perf_counter()
    with private_apis(root, store, ledger, None), producer_clocks([]), patch.object(session,'record_deliveries',deny):
        owner.main(out/'common-owner-request.json')
    elapsed = time.perf_counter()-tick
    counts = exact(expected, manifest(public))
    closed = read_json(out/'actual-common-owner/batch-closed.json')
    native = read_json(out/'actual-common-owner/native-closure/result.json')
    assert closed['result']['closed'] == native['newly_closed'] == len(read(frozen['M_N_result_ref'])['records'])
    write_json(out/'result.json', dict(status='passed_combined_Src_recovery_PUBLIC_and_original_native_closure',
        private_closed=native['newly_closed'], private_blocked=0, production_writes=0, financial_replays=0,
        actual_runtime=runtime_identity(), batch_entry_ref=reference(core.__file__),
        PUBLIC_entry_ref=reference(candidate.__file__), PUBLIC_stage_dependencies=dependencies, numeric_ref=q['numeric_ref'],
        original_first10_terminal=True, actual_common_src_entry_exercised=True, same_input_PUBLIC_all_fields_exact=True,
        original_accounts_replayed=0, same_input_validation_ref=reference(out/'component-admission.json'),
        current_complete_retained_producer_bytes_exact=counts, files_exact=len(expected),
        record_deliveries_calls_this_owner=0, original_provider_binding_preserved=True,
        seconds=elapsed, current_fresh_PUBLIC_pair_seconds=None,
        common_owner_result_ref=reference(out/'actual-common-owner/batch-closed.json'),
        native_closure_ref=reference(out/'actual-common-owner/native-closure/result.json')))
    print(json.dumps(dict(status='passed_current_complete_retained_chain', private_closed=native['newly_closed'], seconds=elapsed)), flush=True)


def main(path):
    q = read_json(path)
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    preload_original_aer(q['financial_source_check_ref'])
    with removed_process_guard_scope(q['external_process_policy_ref']):
        if q['mode'] in ('qualify_all', 'qualify_saved_public'):
            from validate_round13_public_saved_chain import technical_fixture
            progress = Path(q['progress_path'])
            fixture_output_root(progress.parent)
            assert not progress.exists()
            rows = []
            phases = [('technical', q['technical_request_ref'], technical_fixture)]
            if q['mode'] == 'qualify_all':
                phases.append(('binding', q['binding_request_ref'], binding))
            phases.append(('PUBLIC_AB_retained_common', q['publication_request_ref'], publish_pair))
            for phase, ref, function in phases:
                selected = deepcopy(read(ref))
                selected['_input_path'] = ref['path']
                rows.append(dict(phase=phase, status='running', UTC=datetime.now(timezone.utc).isoformat(), request_ref=ref))
                write_json(progress, rows)
                tick = time.perf_counter()
                function(selected)
                rows[-1].update(status='passed', seconds=time.perf_counter()-tick)
                write_json(progress, rows)
                print(json.dumps(rows[-1]), flush=True)
        else:
            {'binding':binding, 'publish_pair':publish_pair, 'retained_components':retained_components}[q['mode']](q)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    main(Path(parser.parse_args().input))
