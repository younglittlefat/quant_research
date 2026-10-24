"""Compare frozen and src M on saved books with real current fixture state.

The complete M wrapper and original runner/worker/audit/delivery path execute.
Worker transport is one in-process fixture executor, and replay is forbidden:
each worker receives verified saved accounts. This is migration regression,
never fresh-compute calibration, production authority or a normal sample.
"""
import argparse
import ast
from concurrent.futures import Future
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import json
import itertools
import os
from pathlib import Path
import shutil
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch
import uuid

from benchmark_round13_stages import bind_fixture_catalog_operation, exact, fixture_time_module
from round13_fixture_storage import (
    NASFixtureLedger, NASFixtureStore, fixture_output_root, fixture_session_loader,
)
from validate_round13_aer_preparation import load, read, reference, save
from validate_round13_dispatch_chain import context


def run(config_ref):
    from quant_research.lanes import aer_actual
    from quant_research import runner
    from quant_research.adapters import central, performance_gate, storage
    # Load the delivery writer before binding fixture clocks/capabilities. If
    # first imported inside A, its real clock survives A and gets patched only
    # in B, making the saved Gate observations incomparable.
    from quant_research.continuity import (
        campaign_delivery, central_ledger, provider_binding, provider_pool, session,
    )
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research.continuity.models import period_aer as candidate

    q = read(config_ref)
    assert q['author'] == '/root' and q['automatic_retry'] is False
    assert q['production_writes_authorized'] is q['financial_replay_authorized'] is False
    chain_root = fixture_output_root(q['runtime_fixture_root'])
    output = fixture_output_root(q['output_root'])
    assert not output.exists() and not chain_root.is_relative_to(output)
    output.mkdir(parents=True)
    save(output/'input-reference.json', config_ref)
    (output/'executed-migration-driver.py').write_bytes(Path(__file__).read_bytes())
    old_tree = ast.parse(Path(q['pre_M_src_ref']['path']).read_bytes())
    assert reference(q['pre_M_src_ref']['path']) == q['pre_M_src_ref']
    new_tree = ast.parse(Path(candidate.__file__).read_bytes())
    old_functions = {n.name: ast.dump(n, include_attributes=False) for n in old_tree.body
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    new_functions = {n.name: ast.dump(n, include_attributes=False) for n in new_tree.body
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert set(new_functions)-set(old_functions) == {'run_m'}
    changed_functions = [name for name, value in old_functions.items() if new_functions[name] != value]
    assert set(changed_functions) <= {
        'prepare_spec', 'read_saved_books', 'run_n', 'bind_public', 'prepare_saved_spec',
        'install_runtime_binding', 'prepare_saved_M_context', 'close'}
    save(output/'unchanged_preexisting_src_functions.json', dict(
        status='passed_unchanged_functions_AST_exact_changed_compatibility_list_explicit',
        compared_function_count=len(old_functions), changed_compatibility_functions=changed_functions,
        baseline_src_ref=q['pre_M_src_ref'], current_src_ref=reference(candidate.__file__),
        unchanged_functions=[name for name in old_functions if name not in changed_functions],
        scope='Structural evidence only; does not substitute for the M execution regression.'))
    chain = read(reference(chain_root/'result.json'))
    assert chain['status'] == 'passed_saved_M_current_runtime_binding_fixture_only'
    binding_ref = chain['binding_result_ref']
    binding = read(binding_ref)
    original_bootstrap = read(q['bootstrap_template_ref'])
    original_M = read(q['original_M_result_ref'])
    summary = read(original_M['summary_ref'])
    saved_spec = read(summary['comparison_spec_ref'])
    original_store_type = storage.RunStore
    saved_store = original_store_type.__new__(original_store_type)
    saved_store.root = Path(saved_spec['account_root'])
    identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                    environment_identity=environment_identity())
    fixed = datetime.now(timezone.utc)

    class MetadataDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)
        @classmethod
        def utcnow(cls):
            return fixed.replace(tzinfo=None)

    signature_stamp = []
    class SignatureDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if not signature_stamp:
                signature_stamp.append(datetime.now(timezone.utc))
            stamp = signature_stamp[0]
            return stamp.astimezone(tz) if tz else stamp.replace(tzinfo=None)

    # Frozen producer metadata is distinct from the real external timer. The
    # actual process guard and real process identity are never mocked.
    def metadata_clock():
        clock = fixture_time_module()
        perf, cpu = itertools.count(1., .001), itertools.count(1., .001)
        clock.perf_counter = lambda: next(perf)
        clock.process_time = lambda: next(cpu)
        return clock

    class FixtureExecutor:
        """Execute original saved-only jobs in deterministic fixture order."""
        def __init__(self, *a, **k):
            self.sequence = itertools.count(1)
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def submit(self, function, *a, **k):
            ordinal = next(self.sequence)
            class FixtureFuture(Future):
                def __hash__(self):
                    return ordinal
            future = FixtureFuture()
            try:
                future.set_result(function(*a, **k))
            except BaseException as error:
                future.set_exception(error)
            return future
    baseline = output/'baseline-input'
    shutil.copytree(chain_root, baseline)
    helper = Path(q['legacy_m_ref']['path']).parent
    assert str(helper) not in sys.path
    sys.path.insert(0, str(helper))
    template_input = read(q['M_context_template_ref'])
    provider_ref = template_input['dependencies']['original_aer_provider']['module_ref']
    assert reference(provider_ref['path']) == provider_ref
    provider_parent = str(Path(provider_ref['path']).parent)
    if provider_parent not in sys.path:
        sys.path.insert(0, provider_parent)
    legacy = load('_round13_original_M_migration', q['legacy_m_ref']['path'])
    original_gate = performance_gate.PerformanceGate
    original_execute = provider_pool.execute_account
    original_load = session.load_session
    original_write_json = storage.write_json
    legacy_utility = load('_round13_saved_M_utility', q['utility_ref']['path'])
    legacy_utility.W = chain_root/'working'
    legacy_utility.W.mkdir(exist_ok=True)
    records, outputs = [], []
    for arm in ('A', 'B'):
        if arm == 'B':
            assert not chain_root.exists()
            shutil.copytree(baseline, chain_root)
        store = NASFixtureStore.resume(chain_root/'central')
        cp = binding['checkpoint_after']
        ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
            expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
        assert store.revision == cp['session_revision']
        run_root = chain_root/'working/saved-M-migration'
        bootstrap = deepcopy(original_bootstrap)
        bootstrap.update(actual_owner_PID=os.getpid(), helper_ref=q['legacy_m_ref'],
            utility_ref=q['utility_ref'], identity_ref=save(chain_root/'M-identity.json', identity),
            binding_result_ref=binding_ref, Pure_ref=binding['Pure_ref'],
            Root_Pure_adoption_ref=binding['Root_Pure_adoption_ref'],
            guard_receipt_ref=q['guard_receipt_ref'], output_root=str(run_root),
            saved_stage_profile_refs=q['saved_stage_profile_refs'])
        bootstrap_ref = save(chain_root/'M-bootstrap.json', bootstrap)
        template = deepcopy(template_input)
        template['dependencies']['legacy_m'] = dict(module_ref=q['legacy_m_ref'], function='main')
        template['dependencies']['m_preparation'] = dict(module_ref=q['m_preparation_ref'], function='prepare_cell')
        assert reference(q['m_archive_ref']['path']) == q['m_archive_ref']
        template['dependencies']['m_archive'] = dict(module_ref=q['m_archive_ref'], function='archive')
        template.setdefault('parameters', {})['saved_output_identity_refs'] = {'M': q['legacy_m_ref']}
        if q.get('m_preparation_call_style') == 'src_context':
            template['parameters']['m_preparation_call_style'] = 'src_context'
        ctx = context(template, candidate, 'run_m', bootstrap_ref, store, output/('context-'+arm+'.json'))
        ctx._modules['utility'] = legacy_utility
        ctx.stage['name'] = 'M'

        class ReadOnlyRunStore(original_store_type):
            def forbidden(self, *a, **k):
                raise AssertionError('Production account storage is read-only in M fixture')
            freeze = save_account = copy_account_from = forbidden

        class IsolatedRunStore(original_store_type):
            def __new__(cls, root):
                path = Path(root).resolve()
                namespace = Path(os.environ['BT_ARCHIVE_ROOT'])/'quant_research/tests/round13'
                if not path.is_relative_to(namespace.resolve()):
                    value = ReadOnlyRunStore.__new__(ReadOnlyRunStore)
                    value.root = path
                    assert path.is_dir(), 'Missing production input cannot be created'
                    return value
                return super().__new__(cls)
            def __init__(self, root):
                fixture_output_root(root)
                super().__init__(root)

        def cached_only(adapter, cache, events, aid, ni, targets, details, **options):
            fixture_output_root(cache.root)
            books, manifest = saved_store.load_account(aid, ni, required=True)
            assert manifest['audit']['status'] == 'passed'
            cache.copy_account_from(saved_store, aid, ni)
            original_replay = adapter.replay
            def forbidden(*a, **k):
                raise AssertionError('Saved M migration forbids any financial replay')
            adapter.replay = forbidden
            try:
                options['shared_cache'] = None
                value = original_execute(adapter, cache, events, aid, ni, targets, details, **options)
            finally:
                adapter.replay = original_replay
            actual, actual_manifest = cache.load_account(aid, ni, required=True)
            assert actual_manifest['identity'] == ni and actual_manifest['audit']['status'] == 'passed'
            import pandas as pd
            assert actual.keys() == books.keys()
            for name in books:
                pd.testing.assert_frame_equal(actual[name], books[name], check_exact=True)
            assert value[1]['reused'] is True and value[1]['cache_origin'] == 'run'
            return value

        def isolated_gate(path, **kwargs):
            selected = q['gate_roots'].get(str(Path(path).resolve()), str(path))
            fixture_output_root(selected)
            return original_gate(selected, **kwargs)

        class FixturePool(provider_pool.ProviderPool):
            def __init__(self, profile_ref, workspace, **options):
                profile = read(profile_ref)
                fixture_output_root(profile['gate_root'])
                fixture_output_root(profile['output_root'])
                super().__init__(profile_ref, workspace, **options)

        old_spec = __import__('importlib.util', fromlist=['spec_from_file_location']).spec_from_file_location
        def utility_spec(name, location, *a, **k):
            description = old_spec(name, location, *a, **k)
            is_utility = Path(location).resolve() == Path(q['utility_ref']['path']).resolve()
            is_guard = Path(location).resolve() == Path(template['dependencies']['guard']['module_ref']['path']).resolve()
            if description.loader is not None:
                real_loader = description.loader
                class UtilityLoader:
                    def create_module(self, spec):
                        return real_loader.create_module(spec)
                    def exec_module(self, module):
                        real_loader.exec_module(module)
                        if is_utility:
                            module.W = legacy_utility.W
                        if is_guard:
                            original_guard = module.no_financial_process
                            def actual_guard():
                                while True:
                                    try:
                                        value = original_guard()
                                        break
                                    except Exception as error:
                                        if (type(error).__name__ != 'UnexpectedPythonProcessError' or
                                                not q.get('Root_manual_fixture_guard_recovery_only_before_funds', False) or
                                                (run_root/'financial-call-started.json').exists()):
                                            raise
                                        # STOP is retained outside the compared producer trees.
                                        # Only a separately pinned Root instruction can recheck
                                        # the unchanged guard, with the same PID/CP and no funds.
                                        assert legacy_utility.point(ledger)[2] == cp
                                        leaf = output/'guard-recoveries'/(arm+'-'+str(len(guard_recovery_refs)+1))
                                        leaf.mkdir(parents=True, exist_ok=False)
                                        stop_ref = save(leaf/'STOP.json', dict(
                                            status='STOP_before_funds_waiting_for_Root_process_inspection',
                                            actual_owner_PID=os.getpid(), arm=arm, checkpoint=cp,
                                            guard_receipt_ref=q['guard_receipt_ref'],
                                            original_guard_ref=template['dependencies']['guard']['module_ref'],
                                            original_error_class=type(error).__name__, original_error=str(error),
                                            observed_UTC=datetime.now(timezone.utc).isoformat(),
                                            financial_calls=0, production_writes=0, automatic_retry=False))
                                        print(json.dumps(dict(STOP_FOR_Root_fixture_guard_recovery=True,
                                            stop_ref=stop_ref, actual_owner_PID=os.getpid(),
                                            financial_calls=0, automatic_retry=False)), flush=True)
                                        wait = time.perf_counter()
                                        incoming = json.loads(original_input())
                                        root_wait.append(time.perf_counter()-wait)
                                        assert set(incoming) == {'Root_fixture_guard_recovery_ref'}
                                        authority_ref = incoming['Root_fixture_guard_recovery_ref']
                                        assert Path(authority_ref['path']).resolve().is_relative_to(output.resolve())
                                        authority = read(authority_ref)
                                        preflight_ref = authority['process_preflight_ref']
                                        preflight = read(preflight_ref)
                                        assert preflight['passed'] is True and preflight['unknown_count'] == 0
                                        assert preflight['owner_PID'] == os.getpid()
                                        assert preflight['receipt_ref'] == q['guard_receipt_ref']
                                        assert preflight['guard_modified'] is False
                                        preflight_age = (datetime.now(timezone.utc)-datetime.fromisoformat(
                                            preflight['observed_at'])).total_seconds()
                                        assert 0 <= preflight_age <= 60, 'Root process reinspection expired'
                                        assert authority == dict(
                                            schema='Root_round13_fixture_pre_money_guard_recovery_v1',
                                            author='/root', actual_owner_PID=os.getpid(), stop_ref=stop_ref,
                                            checkpoint=cp, guard_receipt_ref=q['guard_receipt_ref'],
                                            process_preflight_ref=preflight_ref,
                                            actual_current_process_preflight_passed=True,
                                            one_recheck_of_unchanged_guard_authorized=True,
                                            new_process_exceptions_authorized=False, automatic_retry=False,
                                            production_writes_authorized=False, financial_calls_started=False)
                                        assert not (run_root/'financial-call-started.json').exists()
                                        assert legacy_utility.point(ledger)[2] == cp
                                        guard_recovery_refs.append(save(leaf/'Root-recovery-read.json', dict(
                                            status='Root_authorized_one_original_guard_recheck_not_success',
                                            stop_ref=stop_ref, authority_ref=authority_ref,
                                            actual_owner_PID=os.getpid(), checkpoint_unchanged=True,
                                            guard_modified=False, new_process_exceptions=0, automatic_retry=False)))
                                if signature_received and not (run_root/'financial-call-started.json').exists():
                                    age = time.monotonic()-real_context_observed[0]
                                    assert 0 <= age <= 600, 'Real final pre-M fixture CP expired'
                                    real_freshness_checks.append(dict(real_CP_age_seconds=age,
                                        limit_seconds=600, phase='original guard before M'))
                                return value
                            module.no_financial_process = actual_guard
                        elif getattr(module, 'time', None) is time:
                            module.time = metadata_clock()
                        if not is_guard and getattr(module, 'datetime', None) is datetime:
                            module.datetime = MetadataDateTime
                description.loader = UtilityLoader()
            return description

        root_wait = []
        guard_recovery_refs = []
        signature_received = []
        real_context_observed = []
        real_freshness_checks = []
        def clocked_write_json(path, value):
            result = original_write_json(path, value)
            if Path(path) == run_root/'actual-context-before-Root-money-signature.json':
                assert not real_context_observed
                real_context_observed.append(time.monotonic())
            return result

        original_input = __import__('builtins').input
        def signed_input(prompt=''):
            began = time.perf_counter()
            value = original_input(prompt)
            root_wait.append(time.perf_counter()-began)
            current_context = read(reference(run_root/'actual-context-before-Root-money-signature.json'))
            assert real_context_observed and current_context['actual_owner_PID'] == os.getpid()
            age = time.monotonic()-real_context_observed[0]
            assert 0 <= age <= 600, 'Real fixture Root money CP expired'
            real_freshness_checks.append(dict(real_CP_age_seconds=age, limit_seconds=600,
                method='real monotonic age since actual context write; producer fixture UTC is metadata only'))
            signature_received.append(True)
            return value

        serial_uuid = iter(range(1, 1000000))
        fixture_uuid = SimpleNamespace(uuid4=lambda: uuid.UUID(int=next(serial_uuid)))
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys, 'path', [str(helper), *sys.path]))
            stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
            stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
            stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
            stack.enter_context(patch.object(performance_gate, 'PerformanceGate', isolated_gate))
            stack.enter_context(patch.object(provider_pool, 'PerformanceGate', isolated_gate))
            stack.enter_context(patch.object(provider_pool, 'ProviderPool', FixturePool))
            stack.enter_context(patch.object(provider_pool, 'ProcessPoolExecutor',
                                             FixtureExecutor))
            stack.enter_context(patch.object(provider_pool, 'execute_account', cached_only))
            stack.enter_context(patch.object(storage, 'write_json', clocked_write_json))
            stack.enter_context(patch('builtins.input', signed_input))
            stack.enter_context(patch('importlib.util.spec_from_file_location', utility_spec))
            # Every RunStore writing capability is restricted at construction.
            # The saved source above was explicitly constructed read-only and
            # is never returned as a writer or used as an account-cache output.
            for name, module in list(sys.modules.items()):
                if module is None or not name.startswith('quant_research'):
                    continue
                if getattr(module, 'RunStore', None) is original_store_type:
                    stack.enter_context(patch.object(module, 'RunStore', IsolatedRunStore))
                if getattr(module, 'datetime', None) is datetime:
                    stack.enter_context(patch.object(module, 'datetime', MetadataDateTime))
                if getattr(module, 'time', None) is time:
                    stack.enter_context(patch.object(module, 'time', metadata_clock()))
                if getattr(module, 'uuid', None) is uuid:
                    stack.enter_context(patch.object(module, 'uuid', fixture_uuid))
            for module in (legacy, candidate):
                stack.enter_context(patch.object(module, 'datetime', SignatureDateTime))
                stack.enter_context(patch.object(module, 'time', metadata_clock()))
            assert provider_binding.datetime is MetadataDateTime
            assert provider_binding.time is not time
            assert provider_binding.RunStore is IsolatedRunStore
            save(output/('writer-clock-preflight-'+arm+'.json'), dict(
                status='passed', arm=arm, delivery_writer_preloaded=True,
                producer_metadata_clock_bound=True, output_RunStore_isolated=True,
                real_guard_unmodified=True, real_CP_freshness_limit_seconds=600))
            bind_fixture_catalog_operation(stack, session, store)
            print(json.dumps(dict(arm=arm, author='/root', scope='fixture only',
                bootstrap_ref=bootstrap_ref, expected_context=str(run_root/'actual-context-before-Root-money-signature.json'))), flush=True)
            tick = time.perf_counter()
            if arm == 'A':
                legacy.main(bootstrap_ref)
            else:
                ctx.callable()(ctx, read(bootstrap_ref))
            elapsed = time.perf_counter()-tick
        result = read(reference(run_root/'result.json'))
        assert result['financial_stage_calls'] == 1 and result['N_calls'] == result['PUBLIC_calls'] == 0
        retained = output/('arm-'+arm)
        chain_root.rename(retained)
        outputs.append(retained)
        records.append(dict(arm=arm, actual_src_entry=arm == 'B', wall_seconds=elapsed-sum(root_wait),
            external_wall_seconds_including_Root_wait=elapsed, Root_wait_seconds=sum(root_wait),
            guard_recovery_refs=guard_recovery_refs,
            real_freshness_checks=real_freshness_checks,
            entry_ref=q['legacy_m_ref'] if arm == 'A' else reference(candidate.__file__),
            retained_root=str(retained), result_relative_path='working/saved-M-migration/result.json'))
        save(output/('measurement-'+arm+'.json'), records[-1])
    counts = dict(nodes=0, leaves=0)
    suffixes = {'.json', '.jsonl', '.csv', '.parquet', '.log', '.err'}
    paths = sorted(p.relative_to(outputs[0]) for p in outputs[0].rglob('*')
                   if p.is_file() and p.suffix in suffixes)
    assert paths == sorted(p.relative_to(outputs[1]) for p in outputs[1].rglob('*')
                           if p.is_file() and p.suffix in suffixes)
    for relative in paths:
        left, right = (outputs[0]/relative).read_bytes(), (outputs[1]/relative).read_bytes()
        if relative.suffix == '.json':
            exact(json.loads(left), json.loads(right), path=str(relative), counts=counts)
        elif relative.suffix == '.jsonl':
            exact([json.loads(row) for row in left.splitlines() if row],
                  [json.loads(row) for row in right.splitlines() if row],
                  path=str(relative), counts=counts)
        else:
            assert left == right, str(relative)+': bytes'
    ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
    proof = dict(status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
        records=records, B_over_A=ratio, all_fields_including_nonfinancial_exact=True,
        comparison_counts=counts, financial_replays=0, production_writes=0,
        fixture_worker_transport='deterministic synchronous executor; original worker implementation; saved books only',
        fresh_compute_calibrated=False, production_adopted=False, new_closed_cells=0)
    save(output/'result.json', proof)
    print(json.dumps(proof), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    run(reference(args.input))
