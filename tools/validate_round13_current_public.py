"""Exercise current saved PUBLIC and its consumers in a NAS-only Central.

Actual production code, runtime, acceptances, Gate prefixes and saved M/N are
retained. Production SQL exposes reads only; no financial dispatch is present.
Root still reads and signs the real same-owner PUBLIC context.
"""
import argparse
from contextlib import ExitStack, contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import central_ledger, provider_binding, provider_pool, session
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import pinned
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext
    from round13_fixture_storage import (ReadOnlyProduction, NASFixtureStore,
        fixture_output_root, fixture_session_loader, readonly_pool_factory)
    from benchmark_round13_stages import bind_fixture_catalog_operation

    def read(ref):
        return json.loads(pinned(ref).read_bytes())

    q = read(json.loads(args.input.read_bytes()))
    assert q['author'] == '/root' and q['mode'] == 'current_saved_PUBLIC_prewrite'
    assert q['production_writes_authorized'] is q['financial_replay_authorized'] is False
    from run_frozen_cells_owner import check_saved_profile
    check_saved_profile('PUBLIC', read(q['PUBLIC_profile_ref']))
    root = fixture_output_root(q['output_root'])
    root.mkdir(exist_ok=False)

    def save(name, value):
        path = root/name
        assert not path.exists()
        write_json(path, value)
        return reference(path)

    original_class = central_ledger.MySQLResearchLedger
    production = ReadOnlyProduction()
    workspace = Path.cwd().resolve()
    assert Path(os.environ['PYTHONPATH']).resolve() == workspace/'src'

    class ReadLedger(original_class):
        @contextmanager
        def _transaction(self):
            # status() needs only SELECTs; the real stream context also admits
            # writes and is deliberately absent from ReadOnlyProduction.
            with self.store.connection() as connection, connection.cursor() as cursor:
                yield cursor

        def _save(self, *args, **kwargs):
            raise AssertionError('Production status reader cannot save')

    ledger = ReadLedger('adaptive_etf_rotation', workspace=workspace, store=production)
    status = ledger.status()
    body, revision = production.get('research_session', 'adaptive_etf_rotation/'+q['run_id'])
    money = read(read(q['M_handoff_ref'])['money_result_ref'])
    numeric = read(q['N_result_ref'])
    assert numeric['money_result_ref'] == read(q['M_handoff_ref'])['money_result_ref']
    assert status['sha256'] == numeric['after_checkpoint']['ledger_sha256']
    assert status['sequence'] == numeric['after_checkpoint']['ledger_sequence']
    assert revision == numeric['after_checkpoint']['session_revision']
    save('production-status-readonly.json', status)
    save('production-session-readonly.json', body)
    isolated = NASFixtureStore(root/'catalog', body, revision, production=production)
    config = deepcopy(read(q['context_spec_ref']))
    config['purpose'] = 'engineering_fixture'
    parameters = config['parameters']
    profile = deepcopy(read(q['PUBLIC_profile_ref']))
    original_gate = PerformanceGate(profile['gate_root'], require_nas=True)
    test_gate = PerformanceGate(root/'gates', require_nas=True)
    binding = read(money['binding_ref'])
    pool_profile = read(binding['profile_ref'])
    groups = [*pool_profile['groups'].values(), binding['closure_group'], profile]
    copied = {}
    for group in groups:
        source = original_gate._folder(group['lane'], group['comparable_key'])
        if str(source) in copied:
            continue
        gate_state = original_gate._load(source)['state']
        assert not gate_state['pending'] and gate_state['block'] is None
        target = test_gate._folder(group['lane'], group['comparable_key'])
        target.mkdir(parents=True, exist_ok=False)
        members = []
        for name in ('state.json', 'events.jsonl', 'completed.jsonl'):
            before = reference(source/name)
            data = (source/name).read_bytes()
            (target/name).write_bytes(data)
            assert reference(source/name) == before
            assert (target/name).read_bytes() == data
            members.append(before)
        assert test_gate._load(target)['state'] == gate_state
        copied[str(source)] = members
    save('original-gate-prefixes-readonly.json', copied)
    profile['gate_root'] = str(root/'gates')
    profile_ref = save('PUBLIC-profile.json', profile)
    working = root/'working'
    working.mkdir()
    (working/'storage-nas-first-20261018').mkdir()
    parameters.update(working_root=str(working), gate_root=str(root/'gates'),
        python_executable=sys.executable,
        owner_command_marker='tools/validate_round13_current_public.py',
        public_comparable_key=profile['comparable_key'])
    common = workspace/'tools/research/all-lane-period-coverage-20261006'
    for name, filename, function in (
            ('binder', 'bind_adopted_period_reviews_batch_catalog_v1.py', 'bind'),
            ('public_archive', 'archive_exact_batch_catalog_v1.py', 'archive')):
        config['dependencies'][name] = dict(module_ref=reference(common/filename), function=function)
    stage = dict(name='PUBLIC', module_ref=reference(model.__file__),
        function_ref=dict(module=model.__name__, function='bind_public', stage_version=model.STAGE_VERSION),
        python_paths=[str(common)])
    cell = deepcopy(config['cells'][0])
    cell['stages'] = [stage]
    config['cells'] = [cell]
    ctx = StageContext(config, cell, stage)
    ctx.isolated_backend = isolated

    class IsolatedLedger(original_class):
        def __init__(self, lane, *, workspace='.', store=None, **kwargs):
            super().__init__(lane, workspace=workspace, store=isolated)
            self.path = root/'ledger'/lane/'central'

        def status(self):
            return deepcopy(status)

        @contextmanager
        def _transaction(self):
            raise AssertionError('PUBLIC fixture cannot write a formal ledger')
            yield

    original_binding = provider_binding.require_binding
    closure_output = root/'delivery-observations'
    closure_output.mkdir()
    closed_evidence = {}
    replay_reads = []

    def fixture_binding(*args, **kwargs):
        result = original_binding(*args, **kwargs)
        if result is None:
            return None
        value, pool, inventory = result
        value = deepcopy(value)
        original = Path(value['closure_group']['output_root'])
        folder = runner.canonical_hash(money['comparison_id'])
        target = closure_output/folder
        if not target.exists():
            target.mkdir()
            for name in ('started.json', 'observation.json', 'gate-receipt.json'):
                data = (original/folder/name).read_bytes()
                (target/name).write_bytes(data)
        closed_evidence[str((target/'observation.json').resolve())] = reference(original/folder/'observation.json')
        value['closure_group']['output_root'] = str(closure_output)
        return value, pool, inventory

    original_observe = PerformanceGate.observe

    def fixture_observe(gate, reservation, **kwargs):
        fixture_output_root(gate.root)
        incoming = kwargs.get('evidence_ref')
        old_ref = closed_evidence.get(incoming['path']) if incoming is not None else None
        if old_ref is not None:
            # A closed observation is an immutable input, including its path.
            # Keep that identity when asking the unchanged Gate to replay it;
            # only the receipt destination is the independent fixture copy.
            assert reference(incoming['path']) == incoming
            assert reference(old_ref['path']) == old_ref
            assert Path(incoming['path']).read_bytes() == Path(old_ref['path']).read_bytes()
            replay_reads.append(dict(fixture_readback_ref=incoming, original_readonly_ref=old_ref,
                unchanged_Gate_observe_executed=True, new_sample_or_counter_reset=False))
            kwargs = {**kwargs, 'evidence_ref': old_ref}
        return original_observe(gate, reservation, **kwargs)

    real_scope = session._session_timing_scope

    @contextmanager
    def fixture_scope(current, path):
        with real_scope({**current, 'timing_path': str(root/'task-clock.jsonl')}, isolated.projection_path) as timer:
            yield timer

    started = time.perf_counter()
    with ExitStack() as stack:
        catalog_operations = bind_fixture_catalog_operation(stack, session, isolated)
        stack.enter_context(patch.object(central, 'CentralStore', lambda **kwargs: isolated))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', IsolatedLedger))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, PerformanceGate, root)))
        stack.enter_context(patch.object(provider_binding, 'require_binding', fixture_binding))
        stack.enter_context(patch.object(PerformanceGate, 'observe', fixture_observe))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(session.load_session, isolated)))
        stack.enter_context(patch.object(session, '_session_timing_scope', fixture_scope))
        for name in ('execute_account', 'run_campaign'):
            stack.enter_context(patch.object(runner, name, side_effect=AssertionError('No financial replay')))
        prep = dict(author='/root', actual_owner_PID=os.getpid(), phase='PUBLIC',
            funding_authorized=False, automatic_retry=False, guard_receipt_ref=q['guard_receipt_ref'],
            M_owner_spec_ref=q['M_owner_spec_ref'], M_handoff_ref=q['M_handoff_ref'],
            performance_profile_ref=profile_ref, identity_ref=q['identity_ref'],
            output_root=str(root/'prepared'), template_request_ref=q['template_request_ref'],
            N_result_ref=q['N_result_ref'], N_archive_ref=q['N_archive_ref'],
            review_handoff_ref=q['review_handoff_ref'],
            output_leaf='Root-AER24501-current190-fixture-PUBLIC',
            material_leaf='Root-AER24501-current190-fixture-material', tag='AER24501R13CurrentFixture')
        prepared = model.prepare_saved_spec(ctx, prep)
        public_spec = read(prepared['spec_ref'])
        public_cell = public_spec['cells'][0]
        public_ctx = StageContext(public_spec, public_cell, public_cell['stages'][0])
        public_ctx.isolated_backend = isolated
        public = public_ctx.callable()(public_ctx, read(prepared['request_ref']))
        assert len(isolated.business_write_barriers) == 1
        assert len(isolated.body['deliveries']) == len(body['deliveries'])+1
        published = read(public['PUBLIC_result_ref'])
        from quant_research.continuity.delivery import verify_review
        summary = read(money['summary_ref'])
        spec = read(summary['comparison_spec_ref'])
        observed = read(summary['observed_ref'])
        verify_review(published['bindings'][0]['review_ref'], spec, observed, workspace)
        closure_request = dict(root=str(root/'closure'), item=q['item'], mode='normal',
            PUBLIC_request_ref=prepared['request_ref'], original_failed_clock_ref=None)
        closure_cell = root/'closure/cells'/q['item']
        closure_cell.mkdir(parents=True)
        shutil.copytree(Path(q['review_handoff_ref']['path']).parent, closure_cell/'Root-review')
        (closure_cell/'clock').mkdir()
        shutil.copyfile(Path(q['original_cell_clock_root'])/'begin.json', closure_cell/'clock/begin.json')
        close_ref = save('closure-request.json', closure_request)
        close_stage = {**deepcopy(public_ctx.stage), 'name': 'close', 'request_ref': close_ref,
            'function_ref': dict(module=model.__name__, function='close', stage_version=model.STAGE_VERSION)}
        close_ctx = StageContext(public_spec, public_cell, close_stage)
        close_ctx.isolated_backend = isolated
        model.close(close_ctx, closure_request)
    for refs in copied.values():
        assert all(reference(row['path']) == row for row in refs)
    assert production.get('research_session', 'adaptive_etf_rotation/'+q['run_id'])[1] == revision
    save('result.json', dict(status='passed_current_PUBLIC_complete_isolated_chain',
        Source_version=status['state']['active_version'], actual_owner_PID=os.getpid(),
        prepared_spec_ref=prepared['spec_ref'], PUBLIC_result_ref=reference(Path(prepared['result_path'])),
        original_gates_copied_exact=True, production_Gate_mutations=0,
        original_all_downstream_review_verified=True, isolated_session_CAS_calls=1,
        production_SQL_read_only=True, production_writes=0, financial_replays=0,
        new_subagents=0, wall_seconds=time.perf_counter()-started,
        catalog_operations=catalog_operations, is_performance_AB=False,
        closed_observation_readonly_replays=replay_reads,
        closure_proof_ref=reference(root/'closure/cells'/q['item']/'final-closure/closed-real-financial-proof.json')))
    print(json.dumps(reference(root/'result.json')), flush=True)


if __name__ == '__main__':
    try:
        main()
    except BaseException:
        if '--input' in sys.argv:
            from round13_fixture_storage import fixture_output_root
            ref = json.loads(Path(sys.argv[sys.argv.index('--input')+1]).read_bytes())
            description = json.loads(Path(ref['path']).read_bytes())
            failed_root = fixture_output_root(description['output_root'])
            if failed_root.is_dir() and not (failed_root/'failure.json').exists():
                (failed_root/'failure.json').write_text(json.dumps(dict(
                    traceback=traceback.format_exc(), automatic_retry=False,
                    production_writes=0, financial_replays=0)), encoding='utf-8')
        raise
