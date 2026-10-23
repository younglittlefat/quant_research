"""Saved AER stage migration fixtures; formal session writes are forbidden.

The collector reads exact historical Central revisions. Arms use an isolated
session store and keep all original validation code. Large inputs stay on NAS.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from contextlib import ExitStack, contextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import patch


def reference(path):
    path = Path(path).resolve(strict=True)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return dict(path=str(path), sha256=digest.hexdigest(), bytes=path.stat().st_size)


def read(ref):
    assert set(ref) == {'path', 'sha256', 'bytes'} and reference(ref['path']) == ref
    return json.loads(Path(ref['path']).read_bytes())


def saved_read(ref):
    assert set(ref) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
    actual = reference(ref['path'])
    assert actual['sha256'] == ref['sha256'] and ref.get('bytes', actual['bytes']) == actual['bytes']
    return json.loads(Path(ref['path']).read_bytes())


def save(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    return reference(path)


def isolate_json_writers(stack, original, replacement):
    """Intercept already imported aliases as well as future storage imports."""
    patched = []
    for name, module in list(sys.modules.items()):
        if module is not None and name.startswith('quant_research') and getattr(module, 'write_json', None) is original:
            stack.enter_context(patch.object(module, 'write_json', replacement))
            patched.append(name)
    assert 'quant_research.continuity.session' in patched
    assert 'quant_research.adapters.storage' in patched
    return patched


def bind_imported_fixture_clock(stack, module_name, module_ref, producer_clock):
    """Bind deterministic producer metadata for an ordinary Python import.

    The original PUBLIC imports its binder instead of using its load helper.
    Patch that module's clock, never the interpreter's real measurement clock.
    All code references and all producer fields remain strictly checked.
    """
    import builtins
    original_import = builtins.__import__

    def imported(name, globals=None, locals=None, fromlist=(), level=0):
        result = original_import(name, globals, locals, fromlist, level)
        if name == module_name:
            module = sys.modules[module_name]
            assert reference(module.__file__) == module_ref
            stack.enter_context(patch.object(module, 'time', producer_clock))
        return result

    stack.enter_context(patch.object(builtins, '__import__', imported))


def bind_fixture_catalog_operation(stack, session_module, backend):
    """Scope existing connection reuse to one read-only materialization.

    No object or session is cached. Each original SQL method still commits or
    rolls back. The connection closes before the next call, Root wait, archive
    or API transaction. This is common engineering-fixture transport, not a
    production optimization or a change to the original entrypoint.
    """
    import functools
    original = session_module.materialize_session_body
    records = []

    @functools.wraps(original)
    def materialize(*args, **kwargs):
        before = dict(backend.measurements)
        tick = time.perf_counter()
        status = 'failed'
        try:
            with (nullcontext(backend) if backend.batch_connections_active else backend.batch_connections()):
                result = original(*args, **kwargs)
            status = 'completed'
            return result
        finally:
            records.append(dict(status=status, wall_seconds=time.perf_counter()-tick,
                connections=backend.measurements['connections']-before['connections'],
                catalog_queries=backend.measurements['catalog_queries']-before['catalog_queries']))

    stack.enter_context(patch.object(session_module, 'materialize_session_body', materialize))
    return records


def exact(left, right, path='$', counts=None):
    if counts is None:
        counts = {'nodes': 0, 'leaves': 0}
    counts['nodes'] += 1
    assert type(left) is type(right), path + ': type'
    if isinstance(left, dict):
        assert left.keys() == right.keys(), path + ': keys'
        for key in left:
            exact(left[key], right[key], path + '.' + key, counts)
    elif isinstance(left, list):
        assert len(left) == len(right), path + ': length'
        for index, (a, b) in enumerate(zip(left, right)):
            exact(a, b, path + '[' + str(index) + ']', counts)
    else:
        counts['leaves'] += 1
        assert left == right, path + ': value'
    return counts


def verify_historical_review(actual_ref, original_ref, expected_report_ref):
    """Financial fields exact; explicitly verify and retain relocated provenance.

    The AB comparator separately compares *all* actual producer bytes at the
    same fixture paths, including report_ref and evidence_refs.
    """
    actual, original = saved_read(actual_ref), saved_read(original_ref)
    provenance = {}
    for key in ('evidence_refs', 'report_ref'):
        assert key in actual and key in original
        provenance[key] = dict(actual=deepcopy(actual[key]), original=deepcopy(original[key]))
    report = reference(provenance['report_ref']['actual']['path'])
    assert report == expected_report_ref
    assert report['sha256'] == provenance['report_ref']['actual']['sha256']
    original_report = reference(provenance['report_ref']['original']['path'])
    assert original_report['sha256'] == provenance['report_ref']['original']['sha256']
    for rows in (provenance['evidence_refs']['actual'], provenance['evidence_refs']['original']):
        for row in rows:
            actual_ref = reference(row['path'])
            assert actual_ref['sha256'] == row['sha256']
            assert row.get('bytes', actual_ref['bytes']) == actual_ref['bytes']
    expected = {**original, 'evidence_refs': actual['evidence_refs'], 'report_ref': actual['report_ref']}
    counts = exact(actual, expected)
    return counts, provenance


def collect(output, source_protocol, status_path, source_cells):
    from quant_research.adapters.central import CentralStore
    from quant_research.core.experiment import canonical_hash
    from quant_research.continuity import session
    output.mkdir(exist_ok=False)
    store = CentralStore()
    source = read(reference(source_protocol))
    status_ref = reference(status_path)
    cases = []
    for case in source['cases']:
        money, numeric = read(case['M_ref']), read(case['N_ref'])
        cp = numeric['before_checkpoint']
        body, revision = store.get('research_session',
            'adaptive_etf_rotation/' + cp['run_id'], revision=cp['session_revision'])
        assert canonical_hash(body) == revision == cp['metadata_body_sha256']
        assert len(body['comparisons']) == cp['comparisons'] and len(body['deliveries']) == cp['deliveries']
        body_ref = save(output/(case['item']+'-original-session-body.json'), body)
        root = source_cells/case['item']
        closure = saved_read(reference(root/'final-closure/closed-real-financial-proof.json'))
        public_root = Path(closure['PUBLIC_ref']['path']).parent
        public = read(closure['PUBLIC_ref'])
        archive = saved_read(reference(public_root/'adoption-archive.json'))
        requests = list(Path(archive['readback']).glob('0-*'))
        assert len(requests) == 1
        public_request_ref = reference(requests[0])
        public_request = read(public_request_ref)
        assert public_request['schema'] == 'Root_AER_original2024_one_saved_review_PUBLIC_solo_bootstrap_v1'
        n_request_ref = numeric['seven_table_original_refs'][0]
        n_request = read(n_request_ref)
        assert n_request['schema'] == 'Root_AER_original2024_one_saved_N_v1'
        assert n_request['money_result_ref'] == public_request['M_ref'] == case['M_ref']
        n_clock = saved_read(reference(Path(case['N_ref']['path']).parent/'clock.json'))
        public_clock = saved_read(reference(public_root/'performance-clock.json'))
        frozen_logs = {}
        for phase, cutoff in [('N', n_clock['saved_N_stage_started_UTC']),
                              ('PUBLIC', public_clock['started_UTC'])]:
            phase_paths = []
            for index, name in enumerate(session.task_logs(body, public_root/'fixture-local-pointer.json')):
                original = Path(name)
                if not original.is_file():
                    phase_paths.append(dict(original_path=str(original), missing=True))
                    continue
                target = output/(case['item']+'-'+phase+'-task-prefix-'+str(index)+'.jsonl')
                lines, included = original.read_bytes().splitlines(), []
                boundary = datetime.fromisoformat(cutoff)
                for line in lines:
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    at = row.get('finished_at') or row.get('at') or row.get('started_at')
                    if at is None or datetime.fromisoformat(at) <= boundary:
                        included.append(line)
                with target.open('xb') as stream:
                    stream.write(b'\n'.join(included)+(b'\n' if included else b''))
                phase_paths.append(dict(original_ref=reference(original), original_path=str(original),
                    prefix_ref=reference(target), cutoff_UTC=cutoff,
                    original_lines=len(lines), included_lines=len(included)))
            frozen_logs[phase] = phase_paths
        cases.append({**case, 'session_body_ref': body_ref,
            'N_request_ref': n_request_ref, 'PUBLIC_request_ref': public_request_ref,
            'Root_packet_ref': reference(root/'Root-review/complete-financial-packet.json'),
            'Root_analysis_ref': public_request['Root_analysis_ref'],
            'Root_policy_root': str(Path(public_request['review_policy_ref']['path']).parent),
            'historical_public_ref': closure['PUBLIC_ref'],
            'frozen_N_UTC': n_clock['saved_N_stage_started_UTC'],
            'frozen_PUBLIC_UTC': public_clock['started_UTC'], 'task_log_prefixes': frozen_logs})
    protocol = dict(schema='round13_full_saved_stage_fixture_v1', author='/root',
        cases=cases, historical_status_ref=status_ref, source_protocol_ref=reference(source_protocol),
        formal_PUBLIC_calls=0, purpose='engineering_fixture',
        original_inputs_unchanged=True, created_UTC=datetime.now(timezone.utc).isoformat())
    return save(output/'protocol.json', protocol)


class FixtureGate:
    """Protocol recorder only; never opens a formal Gate directory."""
    calls = []

    def __init__(self, root, **kwargs):
        self.root = str(root)

    def decision(self, stage=None):
        return dict(allowed=True, reason=None, stage=stage, baseline_median_seconds=None,
                    pilot_only=True, pending_count=0, successful_cells=0,
                    failed_attempts=0, unknown_attempts=0, block=None)

    def register(self, lane, key, version, acceptance, **kwargs):
        self.calls.append(dict(operation='register', lane=lane, key=key, version=version,
                               acceptance_ref=acceptance, **kwargs))
        return self.decision(kwargs.get('stage'))

    def reserve(self, lane, key, task_id, version, **kwargs):
        self.calls.append(dict(operation='reserve', lane=lane, key=key, task_id=task_id,
                               version=version, **kwargs))
        token = hashlib.sha256((lane+key+task_id).encode()).hexdigest()[:32]
        return dict(lane=lane, comparable_key=key, task_id=task_id,
                    cell_id=kwargs['cell_id'], token=token)

    def observe(self, reservation, **kwargs):
        self.calls.append(dict(operation='observe', reservation=reservation, **kwargs))
        return self.decision()


class IsolatedSessionStore:
    formal_writes_forbidden = True

    def __init__(self, backend, body, revision):
        self.backend, self.body, self.revision = backend, body, revision
        self.business_write_barriers = []

    def __getattr__(self, name):
        assert name not in ('put', 'seed', 'stream', 'append_event', 'stream_rows')
        return getattr(self.backend, name)

    def get(self, kind, key, revision=None):
        if kind == 'research_session':
            assert key == self.body['lane']+'/'+self.body['run_id']
            assert revision is None or revision == self.revision
            return deepcopy(self.body), self.revision
        return self.backend.get(kind, key, revision=revision)

    def put(self, kind, key, body, *, expected=None):
        from quant_research.core.experiment import canonical_hash
        assert kind == 'research_session' and expected == self.revision
        assert key == self.body['lane']+'/'+self.body['run_id']
        self.business_write_barriers.append(deepcopy(body))
        # This is the formal write barrier. Only the isolated object changes.
        self.body, self.revision = deepcopy(body), canonical_hash(body)
        return self.revision


def import_file(name, ref):
    assert reference(ref['path']) == ref
    description = importlib.util.spec_from_file_location(name, ref['path'])
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


def require_fixture_guard(guard_ref, receipt_ref):
    guard = import_file('_R13_fixture_early_original_guard', guard_ref)
    guard.configure_inspected_receipt(receipt_ref)
    guard.no_financial_process()


def frozen_time(utc):
    stamp = datetime.fromisoformat(utc)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return stamp.astimezone(tz) if tz else stamp.replace(tzinfo=None)

    return FrozenDateTime


def fixture_time_module():
    import types
    module = types.ModuleType('time')
    module.__dict__.update(time.__dict__)
    module.perf_counter = lambda: 1.0
    module.process_time = lambda: 1.0
    return module


def producer_manifest(roots):
    """Compare every producer byte; actual measurement journals stay separate."""
    rows = []
    for root in roots:
        root = Path(root).resolve(strict=True)
        paths = [root] if root.is_file() else sorted(root.rglob('*'))
        for path in paths:
            if path.is_file():
                rows.append(reference(path))
    assert len({row['path'] for row in rows}) == len(rows)
    return sorted(rows, key=lambda row: row['path'])


def timing_rules(phase, model, original, dependencies):
    """The same declared function-boundary observer is used in both arms."""
    from quant_research.adapters import storage
    from quant_research.continuity import session
    rules = []
    def add(path, function, span, **extra):
        rules.append(dict(path=str(Path(path).resolve()), function=function, span=span, **extra))
    if phase == 'N':
        factory = '_original_numeric' if original is model else 'original_numeric'
        add(original.__file__, factory, 'n.numeric_factory', returned_function=dict(
            path=dependencies['numeric']['module_ref']['path'], function='numeric', span='n.numeric',
            counter='numeric_calls'))
        add(storage.__file__, 'load_account', 'n.readback', counter='account_reads')
        add(dependencies['archive']['module_ref']['path'], 'archive', 'n.archive', counter='archives')
    else:
        if hasattr(session, '_materialize_session_body_uncached'):
            add(session.__file__, 'materialize_session_body', 'public.session_materialize_request',
                counter='session_materialization_requests', count_comparisons=True)
            add(session.__file__, '_materialize_session_body_uncached', 'public.session_materialize',
                counter='session_materializations', count_comparisons=True)
        else:
            add(session.__file__, 'materialize_session_body', 'public.session_materialize',
                counter='session_materializations', count_comparisons=True)
        add(session.__file__, 'require_session', 'public.context', counter='session_checks')
        add(dependencies['binder']['module_ref']['path'], 'bind', 'public.binder_read', counter='binder_calls')
        add(session.__file__, 'record_deliveries', 'public.record_deliveries', counter='PUBLIC_validation_calls')
        add(dependencies['public_archive']['module_ref']['path'], 'archive', 'public.archive', counter='archives')
        from quant_research.adapters import central
        add(central.__file__, 'resolve_many', 'public.readback', counter='CAS_readback_batches')
    return rules


def bind_historical_identity(value, status, runtime, code):
    """Bind every technical identity field, not just the runtime half."""
    result = deepcopy(value)
    for key in ('Source_version', 'current_Source_version'):
        if key in result:
            result[key] = status['state']['active_version']
    for key in ('runtime_identity', 'current_runtime_identity'):
        if key in result:
            result[key] = runtime
    for key in ('code_identity', 'current_code_identity'):
        if key in result:
            result[key] = code
    return result


def saved_n_arm(protocol, arm, output, item, guard_ref, current_profiles, *, structural_root=None,
                real_producer_clocks=False, producer_attempt=None):
    """Run the complete original/new saved-N entry against exact old Central data."""
    from quant_research.adapters import central, performance_gate, storage
    from quant_research.continuity import contracts, execution, ledger as ledger_module, session
    from quant_research.continuity import central_ledger
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.cell_clock import CellClock
    from quant_research import runner
    from round13_fixture_storage import NASFixtureStore, fixture_output_root, fixture_session_loader
    if structural_root is not None:
        structural_root = fixture_output_root(structural_root)
        assert output.resolve().is_relative_to(structural_root)
    output.mkdir(exist_ok=False)
    case = next(row for row in protocol['cases'] if row['item'] == item)
    numeric = read(case['N_ref'])
    q = deepcopy(read(case['N_request_ref']))
    require_fixture_guard(q['guard31_ref'], guard_ref)
    actual_code = runner.code_identity()
    financial = json.loads((current_profiles.parent/'financial-source-check.json').read_bytes())
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    historical_code = read(q['current_code_fact_ref'])['code_identity']
    status = read(protocol['historical_status_ref'])
    assert status['sha256'] == numeric['before_checkpoint']['ledger_sha256']
    assert status['sequence'] == numeric['before_checkpoint']['ledger_sequence']
    assert runner.canonical_hash(status['state']) == numeric['before_checkpoint']['full_state_sha256']
    body = read(case['session_body_ref'])
    assert runner.canonical_hash(body) == numeric['before_checkpoint']['session_revision']
    current_profile = json.loads((current_profiles/'saved_numeric-profile.json').read_bytes())
    current_reader_ref = current_profile['reader_ref']
    old_n = import_file('_R13_complete_original_N', current_reader_ref)
    helper = Path(current_reader_ref['path']).parent
    common = Path(q['guard31_ref']['path']).parent.parent
    runtime = status['state']['versions'][status['state']['active_version']]['runtime']
    profile = bind_historical_identity(current_profile, status, runtime, historical_code)
    if structural_root is not None:
        profile['gate_root'] = str(structural_root/'gates')
    acceptance = bind_historical_identity(read(profile['acceptance_ref']), status, runtime, historical_code)
    profile['acceptance_ref'] = save(output/'N-fixture-acceptance.json', acceptance)
    q['reader_ref'] = current_reader_ref
    q['performance_profile_ref'] = save(output/'N-fixture-profile.json', profile)
    public_q = read(case['PUBLIC_request_ref'])
    dependencies = {
        'numeric': dict(module_ref=q['original_numeric_ref'], function='numeric'),
        'legacy_n': dict(module_ref=q['reader_ref'], function='main'),
        'legacy_public': dict(module_ref=public_q['helper_ref'], function='main'),
        'guard': dict(module_ref=q['guard31_ref'], function='no_financial_process'),
        'metadata_validator': dict(module_ref=acceptance['metadata_validator_ref'], function='validate'),
        'archive': dict(module_ref=reference(common/'archive_exact_batch_catalog_parallel_io_v2.py'), function='archive'),
        'native_utility': dict(module_ref=reference(helper/'aer_original_native_pool_Root_only.py'), function='native_provider'),
        'selector': dict(module_ref=reference(helper/'prepare_original_PeriodAER_native_adapter.py'), function='prepare')}
    working = Path(old_n.WORK)
    stage_output = working/('Root-AER-R13completefixture-'+item.replace('-', '')+'-N')
    auxiliary_root = None
    if structural_root is not None:
        # The immutable request fixes account_cache below the original WORK.
        # Keep that read-only input exactly; only the N result writer needs an
        # empty dedicated NAS test directory there. Central, gate, projection,
        # clock, pointer and archive writers stay in the standard test root.
        auxiliary_root = working/'round13-engineering-fixtures'/structural_root.name
        if producer_attempt is None:
            assert not auxiliary_root.exists()
            stage_output = auxiliary_root/'saved-N'
        else:
            assert producer_attempt == 'readback-parent-recovery'
            prior_failure = read(reference(auxiliary_root/'saved-N/failure.json'))
            assert prior_failure['financial_calls'] == prior_failure['new_audit_calls'] == 0
            assert prior_failure['automatic_retry'] is False
            assert 'FileNotFoundError' in prior_failure['traceback']
            assert 'archive_exact_batch_catalog_parallel_io_v2.py' in prior_failure['traceback']
            stage_output = auxiliary_root/producer_attempt/'saved-N'
    else:
        assert producer_attempt is None
    assert not stage_output.exists(), 'Preserve the previous fixture before another arm'
    local_pointer = ((structural_root/'pointers') if structural_root is not None else
                     Path.cwd()/'artifacts/round13-stage-fixture')/('fixture-'+item+'-N.ref.json')
    local_pointer.parent.mkdir(parents=True, exist_ok=True)
    assert not local_pointer.exists()
    q.update(output_root=str(stage_output), local_result_ref_path=str(local_pointer),
             guard31_receipt_ref=guard_ref)
    qref = save(output/'N-request.json', q)
    backend = central.CentralStore()
    isolated = (NASFixtureStore(structural_root/'catalog', body, runner.canonical_hash(body))
                if structural_root is not None else
                IsolatedSessionStore(backend, body, runner.canonical_hash(body)))
    real_class = central_ledger.MySQLResearchLedger

    class HistoricalLedger(real_class):
        def __init__(self, lane, *, workspace='.', store=None, **kwargs):
            super().__init__(lane, workspace=workspace, store=isolated)

        def status(self):
            return status

        @contextmanager
        def _transaction(self):
            raise AssertionError('A saved-stage fixture cannot mutate the formal ledger')
            yield

    fake_time = time if real_producer_clocks else fixture_time_module()
    fake_os = SimpleNamespace(getpid=lambda: q['Root_actual_single_research_PID'],
                              environ=os.environ)
    model_ref = reference(model.__file__)
    parameters = dict(working_root=str(working), readback_root=str(old_n.READBACK),
        gate_root=str(old_n.GATE_ROOT), run_id=old_n.RUN, started_at=old_n.START,
        numeric_function_bounds=[20, 114], account_tables=list(old_n.TABLES),
        saved_output_identity_refs={'N': q['reader_ref']})
    if structural_root is not None:
        parameters.update(readback_root=str(structural_root/'readback'),
                          gate_root=str(structural_root/'gates'))
        assert stage_output.is_relative_to(auxiliary_root) and not stage_output.exists()
        assert all(Path(value).resolve().is_relative_to(structural_root) for value in
            (str(local_pointer), profile['gate_root'], parameters['readback_root'], parameters['gate_root']))
    stage = dict(name='N', module_ref=model_ref, request_ref=qref,
        function_ref=dict(module=model.__name__, function='run_n', stage_version=model.STAGE_VERSION),
        python_paths=[str(helper), str(common)])
    spec = dict(schema='research_cell_batch_v2', purpose='engineering_fixture',
                parameters=parameters, dependencies=dependencies)
    cell = dict(lane='adaptive_etf_rotation')
    class FixtureContext(StageContext):
        def module(self, name):
            module = super().module(name)
            if name == 'archive':
                module.time = fake_time
            return module

    ctx = FixtureContext(spec, cell, stage)
    ctx.isolated_backend = isolated
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(guard_ref)
    guard.no_financial_process()
    log_paths = [row['prefix_ref']['path'] for row in case['task_log_prefixes']['N'] if not row.get('missing')]
    assert log_paths
    clock_root = output/'clock'
    clock_root.mkdir()
    clock = CellClock(item, clock_root)
    FixtureGate.calls = []
    original_task_logs = session.task_logs
    no_funds = AssertionError('Engineering saved stage cannot replay funds')
    tick, cpu = time.perf_counter(), time.process_time()
    with ExitStack() as stack:
        if structural_root is not None:
            stack.enter_context(patch.object(session, 'load_session',
                fixture_session_loader(session.load_session, isolated)))
            real_scope = session._session_timing_scope
            @contextmanager
            def fixture_scope(current_body, path):
                with real_scope({**current_body, 'timing_path': str(output/'engineering-task-clock.jsonl')},
                                output/'isolated-session-projection.json') as timer:
                    yield timer
            stack.enter_context(patch.object(session, '_session_timing_scope', fixture_scope))
        for module in (contracts, execution, ledger_module):
            stack.enter_context(patch.object(module, 'runtime_identity', lambda: runtime))
        stack.enter_context(patch.object(central, 'CentralStore', lambda **kwargs: isolated))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', HistoricalLedger))
        stack.enter_context(patch.object(performance_gate, 'PerformanceGate', FixtureGate))
        stack.enter_context(patch.object(session, 'task_logs', lambda *args, **kwargs: log_paths))
        # The exact historical technical identity is fixture input. Executing
        # model bytes and all 38 actual financial files are checked separately.
        stack.enter_context(patch.object(runner, 'code_identity', lambda: historical_code))
        stack.enter_context(patch.object(runner, 'execute_account', side_effect=no_funds))
        stack.enter_context(patch.object(runner, 'run_campaign', side_effect=no_funds))
        stack.enter_context(patch.object(session, 'record_deliveries', side_effect=no_funds))
        original_archive = import_file('archive_exact_batch_catalog_parallel_io_v2',
                                      dependencies['archive']['module_ref'])
        original_archive.time = fake_time
        stack.enter_context(patch.dict(sys.modules,
            {'archive_exact_batch_catalog_parallel_io_v2': original_archive}))
        for module in (old_n, model):
            stack.enter_context(patch.object(module, 'time', fake_time))
            if not real_producer_clocks:
                stack.enter_context(patch.object(module, 'datetime', frozen_time(case['frozen_N_UTC'])))
            stack.enter_context(patch.object(module, 'os', fake_os))
        with clock.span('n'), ctx.import_paths(stage['python_paths']), clock.observe(
                timing_rules('N', model, old_n if arm == 'A' else model, dependencies),
                collect_calls=True) as instrument:
            instrument(old_n)
            instrument(original_archive)
            if arm == 'A':
                old_n.main(qref)
            else:
                ctx.callable()(ctx, q)
    elapsed, cpu_seconds = time.perf_counter()-tick, time.process_time()-cpu
    result_ref = reference(stage_output/'result.json')
    result = read(result_ref)
    numeric_counts = {'nodes': 0, 'leaves': 0}
    for aid, row in result['unique_accounts'].items():
        old = numeric['unique_accounts'][aid]
        for key in ('identity', 'manifest_ref', 'raw_seven_table_refs', 'schemas'):
            exact(row[key], old[key], '$.'+aid+'.'+key, numeric_counts)
        exact(read(row['numeric_ref']), read(old['numeric_ref']), '$.numeric.'+aid, numeric_counts)
        assert row['numeric_ref']['sha256'] == old['numeric_ref']['sha256']
    exact(result['role_to_account'], numeric['role_to_account'])
    assert result['unique_account_count'] == 9 and result['physical_table_count'] == 63
    assert not isolated.business_write_barriers
    assert reference(model.__file__) == model_ref
    assert runner.code_identity() == actual_code
    assert runner.canonical_hash(status['state']) == numeric['before_checkpoint']['full_state_sha256']
    return dict(status='passed_complete_saved_N_entry', item=item, arm=arm,
        wall_seconds=elapsed, CPU_seconds=cpu_seconds, result_ref=result_ref,
        numeric_typed_counts=numeric_counts, gate_protocol=FixtureGate.calls,
        model_ref=model_ref, original_n_ref=q['reader_ref'],
        actual_executed_code_identity=actual_code, financial_source_files_checked=38,
        historical_technical_identity_is_fixture_input=True,
        historical_metadata_PID_is_fixture_only=True,
        producer_clocks_are_deterministic_fixture_data=not real_producer_clocks,
        actual_timing_clock_root=str(clock_root), local_pointer_ref=reference(local_pointer),
        producer_roots=[str(stage_output), str(local_pointer)],
        structural_test_root=str(structural_root) if structural_root is not None else None,
        dedicated_auxiliary_N_test_root=str(auxiliary_root) if auxiliary_root is not None else None,
        formal_PUBLIC_calls=0, financial_replays=0, historical_Gate_writes=0,
        scope='Complete original/new N entry with exact historical Central state and logs; isolated Gate recorder; excludes fixture preparation and real SQL state latency')


def saved_public_arm(protocol, arm, output, item, guard_ref, current_profiles, n_arm_result_ref,
                     previous_review_handoff_ref=None, *, structural_root=None):
    """Consume the generated N, then exercise original review and full PUBLIC.

    The original record_deliveries runs all validation. Its CAS is intercepted
    by IsolatedSessionStore; no formal session/ledger/Gate can be written.
    """
    import builtins
    import contextlib
    import runpy
    import types
    from quant_research import runner
    from quant_research.adapters import central, performance_gate, storage
    from quant_research.continuity import contracts, execution, ledger as ledger_module, session
    from quant_research.continuity import central_ledger, provider_binding, provider_pool
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.cell_clock import CellClock
    output.mkdir(exist_ok=False)
    assert structural_root is not None, 'New fixtures require independent NAS output roots'
    from round13_fixture_storage import (NASFixtureStore, fixture_output_root,
                                        fixture_session_loader, readonly_pool_factory)
    structural_root = fixture_output_root(structural_root)
    assert output.resolve().is_relative_to(structural_root)
    case = next(row for row in protocol['cases'] if row['item'] == item)
    n_arm = read(n_arm_result_ref)
    numeric_ref = n_arm['result_ref']
    numeric = read(numeric_ref)
    q = deepcopy(read(case['PUBLIC_request_ref']))
    historical_helper = import_file('_R13_fixture_original_PUBLIC_contract', q['helper_ref'])
    require_fixture_guard(reference(historical_helper.GUARD), guard_ref)
    current_profile = json.loads((current_profiles/'saved_economic_PUBLIC-profile.json').read_bytes())
    q['helper_ref'] = current_profile['reader_ref']
    old_public = import_file('_R13_complete_original_PUBLIC', q['helper_ref'])
    status = read(protocol['historical_status_ref'])
    body = read(case['session_body_ref'])
    historical_code = read(q['identity_ref'])['code_identity']
    actual_code = runner.code_identity()
    runtime = status['state']['versions'][status['state']['active_version']]['runtime']
    model_ref = reference(model.__file__)
    pointer = json.loads((Path.cwd()/'artifacts/research-sessions/active-adaptive_etf_rotation.json').read_bytes())
    live_projection_before = reference(pointer['path'])
    isolated = NASFixtureStore(structural_root/'catalog', body, runner.canonical_hash(body))
    backend = isolated
    helper = Path(q['helper_ref']['path']).parent
    common = Path(old_public.BINDER).parent
    n_request = read(numeric['seven_table_original_refs'][0])
    n_profile = read(numeric['performance_profile_ref'])
    n_acceptance = read(n_profile['acceptance_ref'])
    working = structural_root/'working'
    working.mkdir()
    leaf = 'Root-AER-R13completefixture-'+item.replace('-', '')+'-PUBLIC'
    material_leaf = 'Root-AER-R13completefixture-'+item.replace('-', '')+'-material'
    stage_output = working/leaf
    material_output = working/'storage-nas-first-20261018'/material_leaf
    assert not stage_output.exists() and not material_output.exists()
    material_output.parent.mkdir(parents=True, exist_ok=True)
    fixture_root = output/'fixture'
    review_root = fixture_root/'cells'/item/'Root-review'
    review_root.mkdir(parents=True)
    policy_root = output/'policy'
    policy_root.mkdir()
    for name in ('solo-contract-inverse-proof.json', 'solo-PUBLIC-original-Gate-transition-result.json'):
        original = Path(case['Root_policy_root'])/name
        (policy_root/name).write_bytes(original.read_bytes())
    policy = deepcopy(read(q['review_policy_ref']))
    if q['first_family_closure_ref'] is not None:
        first = read(q['first_family_closure_ref'])
        policy['previous_PUBLIC_profile_ref'] = first['PUBLIC_performance_profile_ref']
        policy['previous_PUBLIC_helper_ref'] = read(first['PUBLIC_performance_profile_ref'])['reader_ref']
        policy['same_PUBLIC_comparable_key'] = old_public.PUBLIC_KEY
    save(policy_root/'solo-review-policy.json', policy)
    packet = deepcopy(read(case['Root_packet_ref']))
    packet['N_ref'] = numeric_ref
    for aid, entry in numeric['unique_accounts'].items():
        exact(packet['all_numeric_records'][aid], read(entry['numeric_ref']))
    save(review_root/'complete-financial-packet.json', packet)
    current_profile = bind_historical_identity(current_profile, status, runtime, historical_code)
    acceptance = bind_historical_identity(read(current_profile['acceptance_ref']), status, runtime, historical_code)
    current_profile['gate_root'] = str(structural_root/'gates')
    current_profile['acceptance_ref'] = save(output/'PUBLIC-fixture-acceptance.json', acceptance)
    profile_ref = save(output/'PUBLIC-fixture-profile.json', current_profile)
    dependencies = {
        'numeric': dict(module_ref=n_request['original_numeric_ref'], function='numeric'),
        'legacy_n': dict(module_ref=n_request['reader_ref'], function='main'),
        'legacy_public': dict(module_ref=q['helper_ref'], function='main'),
        'guard': dict(module_ref=reference(old_public.GUARD), function='no_financial_process'),
        'metadata_validator': dict(module_ref=n_acceptance['metadata_validator_ref'], function='validate'),
        'binder': dict(module_ref=reference(old_public.BINDER), function='bind'),
        'public_archive': dict(module_ref=reference(old_public.ARCHIVER), function='archive')}
    migrated_binder_ref = protocol.get('R13_3_migrated_binder_ref') if arm == 'B' else None
    if migrated_binder_ref is not None:
        assert protocol.get('src_PUBLIC_for_both_arms') is True
        dependencies['binder'] = dict(module_ref=migrated_binder_ref, function='bind')
    parameters = dict(working_root=str(working), gate_root=current_profile['gate_root'],
        run_id=old_public.RUN, started_at=old_public.START,
        python_executable=str(Path(sys.executable)), public_comparable_key=old_public.PUBLIC_KEY,
        saved_output_identity_refs={'PUBLIC': q['helper_ref']})
    if migrated_binder_ref is not None:
        parameters['saved_binder_output_identity_ref'] = reference(old_public.BINDER)
    fake_time = fixture_time_module()
    fake_os = SimpleNamespace(getpid=lambda: q['actual_owner_PID'], environ=os.environ)
    frozen_datetime = frozen_time(case['frozen_PUBLIC_UTC'])
    real_class = central_ledger.MySQLResearchLedger
    original_write = storage.write_json
    protected_writes = []
    clock_root = output/'clock'
    clock_root.mkdir()
    clock = CellClock(item, clock_root)
    log_paths = [row['prefix_ref']['path'] for row in case['task_log_prefixes']['PUBLIC'] if not row.get('missing')]
    assert log_paths

    class HistoricalLedger(real_class):
        def __init__(self, lane, *, workspace='.', store=None, **kwargs):
            super().__init__(lane, workspace=workspace, store=isolated)
            self.path = structural_root/'ledger'/lane/'central'

        def status(self):
            return status

        @contextmanager
        def _transaction(self):
            raise AssertionError('Formal ledger write is forbidden in a saved-stage fixture')
            yield

    class FixtureContext(StageContext):
        def module(self, name):
            module = super().module(name)
            if name in ('binder', 'public_archive') and hasattr(module, 'time'):
                module.time = fake_time
            return module

    allowed = (output.resolve(), stage_output.resolve(), material_output.resolve())
    public_back = Path(backend.archive_root)/'quant_research/period_readbacks/all-lane-period-coverage-20261006'
    allowed += ((public_back/(leaf+'-adoption')).resolve(),
                (public_back/(leaf+'-PUBLIC-six')).resolve(),
                (public_back/(leaf+'-PUBLIC')).resolve(),
                (public_back/('R13fixture'+item.replace('-', '')+'-complete-binding')).resolve())

    # Supply actual fixture input/output locations. No write_json aliases are
    # intercepted: even the original session _save receives a test-only path.
    fixture_session = fixture_session_loader(session.load_session, isolated)

    original_binding = provider_binding.require_binding
    delivery_root = structural_root/'delivery-observations'
    def fixture_binding(*args, **kwargs):
        result = original_binding(*args, **kwargs)
        if result is None:
            return None
        binding, pool, inventory = result
        group = binding['closure_group']
        comparison_id = numeric['comparison_id']
        folder_name = runner.canonical_hash(comparison_id)
        source, destination = Path(group['output_root'])/folder_name, delivery_root/folder_name
        if not destination.exists():
            destination.mkdir(parents=True)
            for name in ('started.json', 'observation.json', 'gate-receipt.json'):
                original = source/name
                assert original.is_file(), 'Saved delivery must already be closed'
                (destination/name).write_bytes(original.read_bytes())
                assert reference(destination/name)['sha256'] == reference(original)['sha256']
        rebound = deepcopy(binding)
        rebound['closure_group']['output_root'] = str(delivery_root)
        return rebound, pool, inventory

    real_scope = session._session_timing_scope
    @contextmanager
    def fixture_scope(current_body, path):
        with real_scope({**current_body, 'timing_path': str(output/'engineering-task-clock.jsonl')},
                        output/'isolated-session-projection.json') as timer:
            yield timer

    FixtureGate.calls = []
    real_observe = FixtureGate.observe
    def observe(gate, reservation, **kwargs):
        evidence = kwargs.get('evidence_ref')
        if evidence is not None:
            historical_receipt = Path(evidence['path']).parent/'gate-receipt.json'
            if historical_receipt.is_file() and not any(
                    root == historical_receipt or root in historical_receipt.parents for root in allowed):
                return json.loads(historical_receipt.read_bytes())
        return real_observe(gate, reservation, **kwargs)

    no_funds = AssertionError('Saved-stage fixture cannot replay funds')
    with ExitStack() as stack:
        catalog_operations = bind_fixture_catalog_operation(stack, session, backend)
        stack.callback(lambda: original_write(output/'fixture-catalog-operations.json', dict(
            scope='Actual fixture measurements; not producer metadata or a production change',
            operations=catalog_operations, backend_measurements=dict(backend.measurements),
            data_cached=False, cross_call_connection=False, formal_PUBLIC_calls=0)))
        for module in (contracts, execution, ledger_module):
            stack.enter_context(patch.object(module, 'runtime_identity', lambda: runtime))
        stack.enter_context(patch.object(runner, 'code_identity', lambda: historical_code))
        stack.enter_context(patch.object(central, 'CentralStore', lambda **kwargs: isolated))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', HistoricalLedger))
        for module in (performance_gate, provider_binding, provider_pool):
            stack.enter_context(patch.object(module, 'PerformanceGate', FixtureGate))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, FixtureGate, structural_root)))
        stack.enter_context(patch.object(FixtureGate, 'observe', observe))
        intercepted_writer_modules = []
        stack.enter_context(patch.object(session, 'load_session', fixture_session))
        # Historical flow identity is a frozen input, just like the historical
        # runtime above. Actual executing library identities remain separately
        # recorded; this does not create a current production validation.
        frozen_flow = saved_read(body['validation_ref'])['flow_identity']
        stack.enter_context(patch.object(session, 'flow_identity', lambda: deepcopy(frozen_flow)))
        stack.enter_context(patch.object(provider_binding, 'require_binding', fixture_binding))
        stack.enter_context(patch.object(session, '_session_timing_scope', fixture_scope))
        stack.enter_context(patch.object(session, 'task_logs', lambda *args, **kwargs: log_paths))
        stack.enter_context(patch.object(runner, 'execute_account', side_effect=no_funds))
        stack.enter_context(patch.object(runner, 'run_campaign', side_effect=no_funds))
        original_load = old_public.load
        def load_deterministic_metadata(name, path):
            module = original_load(name, path)
            if Path(path).resolve() in (Path(old_public.ARCHIVER).resolve(),
                                        Path(old_public.BINDER).resolve()):
                module.time = fake_time
            return module
        stack.enter_context(patch.object(old_public, 'load', load_deterministic_metadata))
        bind_imported_fixture_clock(stack, Path(old_public.BINDER).stem,
                                    dependencies['binder']['module_ref'], fake_time)
        # The original adopter is unchanged. Only its clocks are deterministic
        # fixture inputs; real elapsed time is captured separately below.
        original_datetime_module = sys.modules['datetime']
        datetime_module = types.ModuleType('datetime')
        datetime_module.__dict__.update(original_datetime_module.__dict__)
        datetime_module.datetime = frozen_datetime
        common_archive = import_file('archive_exact_batch_catalog_v1', reference(old_public.ARCHIVER))
        stack.enter_context(patch.object(common_archive, 'time', fake_time))
        old_archive_module = sys.modules.get('archive_exact_batch_catalog_v1')
        stack.enter_context(patch.dict(sys.modules, {'archive_exact_batch_catalog_v1': common_archive}))
        adopter_ref = reference(helper/'adopt_saved_AER_solo_financial_review.py')
        adoption_tick = time.perf_counter()
        if previous_review_handoff_ref is None:
            with patch.dict(sys.modules, {'datetime': datetime_module, 'time': fake_time}), patch.object(sys, 'argv',
                    [adopter_ref['path'], str(fixture_root), item, numeric['seven_table_original_refs'][0]['path'],
                     case['Root_analysis_ref']['path'], str(policy_root), 'recovery']):
                runpy.run_path(adopter_ref['path'], run_name='_R13_original_saved_adopter')
            handoff = json.loads((review_root/'handoff.json').read_bytes())
        else:
            handoff = read(previous_review_handoff_ref)
            adopted = read(handoff['adoption_ref'])
            assert adopted['N_ref'] == numeric_ref and adopted['M_ref'] == q['M_ref']
            assert handoff['status'] == 'passed' and handoff['financial_differences'] == []
        adoption_seconds = time.perf_counter()-adoption_tick
        q.update(N_ref=numeric_ref, N_archive_ref=reference(Path(numeric_ref['path']).parent/'archive.json'),
                 guard_receipt_ref=guard_ref, performance_profile_ref=profile_ref,
                 output_leaf=leaf, material_leaf=material_leaf, tag='R13fixture'+item.replace('-', ''))
        for key in ('adoption_ref', 'adoption_archive_ref', 'Root_analysis_ref', 'Root_review_ref',
                    'Root_prior_seal_ref', 'Root_typed_verification_ref'):
            q[key] = handoff[key]
        q['review_policy_ref'] = read(handoff['adoption_ref'])['review_policy_ref']
        qref = save(output/'PUBLIC-request.json', q)
        stage = dict(name='PUBLIC', module_ref=model_ref, request_ref=qref,
            function_ref=dict(module=model.__name__, function='bind_public', stage_version=model.STAGE_VERSION),
            python_paths=[str(helper), str(common)])
        config = dict(schema='research_cell_batch_v2', purpose='engineering_fixture',
                      parameters=parameters, dependencies=dependencies)
        ctx = FixtureContext(config, dict(lane='adaptive_etf_rotation'), stage)
        ctx.isolated_backend = isolated
        actual_guard = ctx.module('guard')
        actual_guard.configure_inspected_receipt(guard_ref)
        actual_guard.no_financial_process()

        def signature_input():
            context_ref = reference(stage_output/'actual-context-before-Root-PUBLIC-signature.json')
            context = read(context_ref)
            exact(context['checkpoint'], numeric['after_checkpoint'])
            cp = save(stage_output/'fixture-fresh-CP10.json', dict(author='/root',
                actual_owner_PID=q['actual_owner_PID'], checkpoint=context['checkpoint'],
                observed_UTC=frozen_datetime.now(timezone.utc).isoformat()))
            authority = dict(schema='Root_AER_original2024_one_PUBLIC_dispatch_v1', author='/root',
                actual_owner_PID=q['actual_owner_PID'], helper_ref=q['helper_ref'], context_ref=context_ref,
                fresh_CP10_ref=cp, Root_actual_current_CP_hour_guard_read=True,
                one_original_PUBLIC_authorized=True, financial_calls_authorized=False,
                new_Source_Pure_M_N_authorized=False, automatic_retry=False,
                future_financial_authorized=False, scientific_promotion=False)
            return json.dumps({'Root_PUBLIC_authority_ref': save(stage_output/'fixture-one-PUBLIC-authority.json', authority)})

        for module in (old_public, model):
            stack.enter_context(patch.object(module, 'time', fake_time))
            stack.enter_context(patch.object(module, 'datetime', frozen_datetime))
            stack.enter_context(patch.object(module, 'os', fake_os))
        stack.enter_context(patch.object(builtins, 'input', signature_input))
        tick, cpu = time.perf_counter(), time.process_time()
        with clock.span('public'), ctx.import_paths(stage['python_paths']), clock.observe(
                timing_rules('PUBLIC', model, old_public if arm == 'A' and not protocol.get('src_PUBLIC_for_both_arms') else model, dependencies),
                collect_calls=True) as instrument:
            instrument(old_public)
            instrument(common_archive)
            if arm == 'A' and not protocol.get('src_PUBLIC_for_both_arms'):
                old_public.main(qref)
            else:
                ctx.callable()(ctx, q)
        elapsed, cpu_seconds = time.perf_counter()-tick, time.process_time()-cpu
    assert len(isolated.business_write_barriers) == 1
    assert len(isolated.body['deliveries']) == len(body['deliveries'])+1
    result_ref = reference(stage_output/'result.json')
    result = read(result_ref)
    assert result['actual_reviewed_comparisons'] == 1 and result['new_funds'] == 0
    published = read(result['PUBLIC_result_ref'])
    comparison, provenance = verify_historical_review(published['bindings'][0]['review_ref'],
        case['actual_review_ref'], q['Root_review_ref'])
    assert reference(model.__file__) == model_ref and runner.code_identity() == actual_code
    assert reference(live_projection_before['path']) == live_projection_before, 'Fixture changed the live projection'
    return dict(status='passed_complete_saved_PUBLIC_and_isolated_write_barrier', item=item, arm=arm,
        wall_seconds=elapsed, CPU_seconds=cpu_seconds, original_adopter_preparation_seconds=adoption_seconds,
        result_ref=result_ref, generated_N_ref=numeric_ref, model_ref=model_ref,
        actual_executed_code_identity=actual_code,
        original_public_ref=q['helper_ref'],
        formal_PUBLIC_calls=0, engineering_session_CAS_calls=1, financial_replays=0,
        financial_review_typed_counts=comparison, historical_provenance_comparison=provenance,
        gate_protocol=FixtureGate.calls,
        protected_write_interceptions=protected_writes,
        intercepted_writer_modules=intercepted_writer_modules,
        actual_live_projection_before_and_after_ref=live_projection_before,
        actual_timing_clock_root=str(clock_root), all_downstream_reached_formal_prewrite_barrier=True,
        structural_fixture_root=str(structural_root), fixture_archive_root=str(isolated.archive_root),
        fixture_projection_path=str(isolated.projection_path),
        production_SQL_read_only=True, production_write_methods_delegated=False,
        fixture_catalog_operations=catalog_operations,
        fixture_catalog_scope='One materialize call, original per-method transactions; no data cache or cross-call connection',
        producer_roots=[str(stage_output), str(material_output),
                        str(Path(handoff['Root_review_ref']['path']).parent)],
        scope='Original/new PUBLIC consumes generated N and original adopter; formal CAS intercepted into isolated session store; actual gates/clock/history not written')


def saved_chain_arm(protocol, arm, output, canonical_root, guard_ref, current_profiles):
    """One fresh process runs both saved cells, each through its write barrier.

    Every arm has the same producer paths and deterministic *fixture* metadata.
    Actual wall/CPU/observer journals are separate. Producer files are hashed in
    full, then moved to the unique NAS arm folder with an explicit path mapping.
    No historical production path can be selected by this preservation routine.
    """
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.adapters.central import CentralStore
    import shutil
    output = nas_output(output).resolve()
    canonical_root = nas_output(canonical_root).resolve()
    assert output.parent == canonical_root.parent
    assert canonical_root.name == 'combined-paired-canonical'
    assert not output.exists() and not canonical_root.exists()
    output.mkdir()
    canonical_root.mkdir()
    cases, roots = [], [canonical_root]
    tick, cpu = time.perf_counter(), time.process_time()
    for item in ('AER244-01', 'AER244-02'):
        cell = canonical_root/item
        cell.mkdir()
        n = saved_n_arm(protocol, arm, cell/'N', item, guard_ref, current_profiles)
        nref = save(output/(item+'-N-measurement.json'), n)
        public = saved_public_arm(protocol, arm, cell/'PUBLIC', item, guard_ref,
                                  current_profiles, nref)
        closure = saved_closure_arm(arm, cell/'PUBLIC', item, public, protocol)
        public['closure_validation'] = closure
        save(output/(item+'-PUBLIC-measurement.json'), public)
        nroots = [Path(name) for name in n['producer_roots']]
        proots = [Path(name) for name in public['producer_roots']]
        # Root-review is already beneath canonical_root; it must not be moved twice.
        roots.extend(root for root in nroots+proots
                     if root != canonical_root and canonical_root not in root.parents)
        nout = Path(n['result_ref']['path']).parent
        publicout = Path(public['result_ref']['path']).parent
        archive_root = Path(CentralStore().archive_root)
        readbacks = archive_root/'quant_research/period_readbacks/all-lane-period-coverage-20261006'
        roots.append(Path(read(reference(nout/'archive.json'))['readback']))
        roots.append(Path(read(reference(publicout/'adoption-archive.json'))['readback']))
        roots.append(Path(read(reference(publicout/'archive.json'))['readback']))
        roots.append(Path(read(read(public['result_ref'])['PUBLIC_archive_ref'])['readback']))
        # Every stage-produced file, including all technical/nonfinancial fields.
        producer_roots = [*nroots, *proots, cell/'N/N-request.json',
            cell/'N/N-fixture-profile.json', cell/'N/N-fixture-acceptance.json',
            cell/'PUBLIC/PUBLIC-request.json', cell/'PUBLIC/PUBLIC-fixture-profile.json',
            cell/'PUBLIC/PUBLIC-fixture-acceptance.json', cell/'PUBLIC/policy',
            cell/'PUBLIC/isolated-session-projection.json', cell/'PUBLIC/closure-request.json',
            cell/'PUBLIC/fixture/cells'/item/'final-closure',
            cell/'PUBLIC/fixture/cells'/item/'clock/begin.json']
        manifest = producer_manifest(producer_roots)
        manifest_ref = save(output/(item+'-all-producer-bytes.json'), manifest)
        cases.append(dict(item=item, N=n, PUBLIC=public, producer_manifest_ref=manifest_ref,
            all_downstream_prewrite_barrier=public['all_downstream_reached_formal_prewrite_barrier']))
    elapsed, cpuseconds = time.perf_counter()-tick, time.process_time()-cpu
    # Archive new engineering originals before moving them. Old evidence is read only.
    manifest_rows = producer_manifest([root for root in roots if root.exists()])
    store = CentralStore()
    archive = store.archive_evidence(manifest_rows, Path.cwd())
    preserved = output/'preserved'
    preserved.mkdir()
    mappings = []
    engineering_root = canonical_root.parent.resolve()
    for index, root in enumerate(roots):
        root = root.resolve(strict=True)
        target = (preserved/(str(index)+'-'+root.name)).resolve()
        assert target.parent == preserved.resolve() and not target.exists()
        if root == canonical_root:
            assert root.parent == engineering_root
        elif root.is_file():
            assert root.parent == (Path.cwd()/'artifacts/round13-stage-fixture').resolve()
            assert root.name in ('fixture-AER244-01-N.ref.json', 'fixture-AER244-02-N.ref.json')
        else:
            assert str(root).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\')
            assert ('R13completefixture-AER244' in root.name or
                    root.name.startswith('R13fixtureAER244'))
        # NAS directory moves are same-share renames. Only tiny local pointers
        # need a reversible move into the user-requested cleanup directory.
        if root.is_file():
            target = Path('D:/clean up/quant-research-round13-fixture-pointers')/output.name/root.name
            target.parent.mkdir(parents=True, exist_ok=True)
            assert not target.exists()
            shutil.move(str(root), str(target))
        else:
            root.rename(target)
        mappings.append(dict(original_path=str(root), preserved_path=str(target)))
    # Verify each moved file through the mapping, including actual timing journals.
    for row in manifest_rows:
        original = Path(row['path'])
        matches = [m for m in mappings if original == Path(m['original_path'])
                   or Path(m['original_path']) in original.parents]
        assert len(matches) == 1
        m = matches[0]
        target = Path(m['preserved_path'])/original.relative_to(Path(m['original_path']))
        actual = reference(target)
        assert (actual['sha256'], actual['bytes']) == (row['sha256'], row['bytes'])
    return dict(schema='round13_saved_full_chain_arm_v1', arm=arm, cases=cases,
        wall_seconds=elapsed, CPU_seconds=cpuseconds, model_ref=cases[0]['N']['model_ref'],
        producer_file_count=len(manifest_rows), preservation_archive=archive,
        path_mapping=mappings, financial_replays=0, formal_PUBLIC_calls=0,
        status='passed_complete_saved_chain_with_all_originals_preserved')


def saved_closure_arm(arm, public_fixture, item, public, protocol, *,
                      original_closure_ref=None, closure_io_workers=1, fixture_archive_root=None):
    """Exercise the unchanged/new six-archive closure in the isolated fixture."""
    import runpy
    import types
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.cell_clock import CellClock
    case = next(row for row in protocol['cases'] if row['item'] == item)
    qref = reference(public_fixture/'PUBLIC-request.json')
    q = read(qref)
    root = Path(q['Root_review_ref']['path']).parents[3]
    assert str(root).lower().startswith(str(public_fixture.parent.parent).lower())
    cell = root/'cells'/item
    clock_root = cell/'clock'
    clock_root.mkdir()
    save(clock_root/'begin.json', dict(request=dict(item=item), engineering_fixture=True))
    original_ref = (original_closure_ref if original_closure_ref is not None else
                    reference(Path(q['helper_ref']['path']).parent/'close_saved_AER_solo_financial_cell.py'))
    assert set(original_ref) == {'path', 'sha256', 'bytes'} and reference(original_ref['path']) == original_ref
    assert type(closure_io_workers) is int and 1 <= closure_io_workers <= 3
    request = dict(root=str(root), item=item, PUBLIC_request_ref=qref, mode='normal')
    request_ref = save(public_fixture/'closure-request.json', request)
    if fixture_archive_root is not None:
        # Original M/N archives are immutable read-only inputs. Copy their CAS
        # bytes into the independent test catalog so closure needs no SQL and
        # verifies all six archives against a single isolated object root.
        fixture_archive_root = Path(fixture_archive_root).resolve()
        assert 'tests' in fixture_archive_root.parts and 'round13' in fixture_archive_root.parts
        snapshot = CentralStore(archive_root=fixture_archive_root,
            connect=lambda: (_ for _ in ()).throw(AssertionError('No fixture SQL')))
        public_root = Path(public['result_ref']['path']).parent
        archives = [q['M_archive_ref'], q['N_archive_ref'], q['adoption_archive_ref'],
            reference(public_root/'adoption-archive.json'),
            read(public['result_ref'])['PUBLIC_archive_ref'], reference(public_root/'archive.json')]
        copied = set()
        for archive_ref in archives:
            receipt = read(archive_ref)
            for member in Path(receipt['readback']).iterdir():
                if member.is_file() and member.name.split('-', 1)[0].isdigit():
                    value = reference(member)
                    if value['sha256'] not in copied:
                        snapshot.stage_object(member, value['sha256'])
                        copied.add(value['sha256'])
        object_root = fixture_archive_root/'quant_research/objects/sha256'
    else:
        object_root = Path(CentralStore().archive_root)/'quant_research/objects/sha256'
    config = dict(schema='research_cell_batch_v2', purpose='engineering_fixture', dependencies={},
        parameters=dict(working_root=str(Path(public['result_ref']['path']).parent.parent),
            object_root=str(object_root),
            closure_io_workers=closure_io_workers))
    stage = dict(name='final_closure', module_ref=reference(model.__file__), request_ref=request_ref,
        function_ref=dict(module=model.__name__, function='close', stage_version=model.STAGE_VERSION))
    ctx = StageContext(config, dict(lane='adaptive_etf_rotation'), stage)
    fake_time = fixture_time_module()
    frozen_datetime = frozen_time(case['frozen_PUBLIC_UTC'])
    clock = CellClock(item, public_fixture/'clock')
    tick, cpu = time.perf_counter(), time.process_time()
    with ExitStack() as stack:
        with clock.span('final_closure'):
            if arm == 'A':
                datetime_module = types.ModuleType('datetime')
                datetime_module.__dict__.update(sys.modules['datetime'].__dict__)
                datetime_module.datetime = frozen_datetime
                with patch.dict(sys.modules, {'datetime': datetime_module, 'time': fake_time}), \
                     patch.object(sys, 'argv', [original_ref['path'], str(root), item, qref['path'], 'normal']):
                    runpy.run_path(original_ref['path'], run_name='__main__')
            else:
                stack.enter_context(patch.object(model, 'time', fake_time))
                stack.enter_context(patch.object(model, 'datetime', frozen_datetime))
                ctx.callable()(ctx, request)
    result_ref = reference(cell/'final-closure/closed-real-financial-proof.json')
    return dict(wall_seconds=time.perf_counter()-tick, CPU_seconds=time.process_time()-cpu,
        result_ref=result_ref, original_closure_ref=original_ref,
        scope='Engineering six-archive closure only; original normal schema is fixture data, no formal calibration sample')


def verify_existing_public(protocol, producer_root, item, output):
    """Read an already completed producer after a comparator-only failure."""
    from quant_research.continuity.cell_clock import events
    case = next(row for row in protocol['cases'] if row['item'] == item)
    q = read(reference(producer_root/'PUBLIC-request.json'))
    historical = read(case['PUBLIC_request_ref'])
    old_public = import_file('_R13_existing_PUBLIC_contract', historical['helper_ref'])
    result_ref = reference(Path(old_public.W)/q['output_leaf']/'result.json')
    result = read(result_ref)
    assert result['status'] == 'passed_actual_one_original2024_economic_PUBLIC_and_NAS'
    assert result['new_funds'] == result['new_Source_Pure_M_N'] == 0
    published = read(result['PUBLIC_result_ref'])
    counts, provenance = verify_historical_review(published['bindings'][0]['review_ref'],
        case['actual_review_ref'], q['Root_review_ref'])
    rows = events(producer_root/'clock')
    first = next(row for row in rows if row.get('event') == 'start' and row['name'] == 'public')
    last = next(row for row in rows if row.get('event') == 'end' and row['id'] == first['id'])
    assert last['status'] == 'completed'
    projection_path = producer_root/'isolated-session-projection.json'
    if not projection_path.exists():
        # Preserve the leaked mutable fixture projection; never treat it as
        # Central authority. The separate repair command restores Central's row.
        projection_path = Path.cwd()/'artifacts/research-sessions'/result['before']['run_id']/'session.json'
        assert projection_path.is_file()
    projection = json.loads(projection_path.read_bytes())
    assert projection['revision'] == result['after']['session_revision']
    assert len(projection['record']['deliveries']) == result['before']['deliveries']+1
    return dict(status='passed_read_only_verification_of_completed_PUBLIC_producer',
        original_wrapper_exit_code=1, original_failure='historical report_ref relocation comparator',
        result_ref=result_ref, historical_review_typed_counts=counts,
        all_historical_provenance_fields_compared_and_retained=provenance,
        wall_seconds=(last['qpc_ns']-first['qpc_ns'])/1e9,
        CPU_seconds=(last['cpu_ns']-first['cpu_ns'])/1e9,
        financial_replays=0, formal_PUBLIC_calls=0, producer_not_rerun=True,
        not_AB=True, production_adopted=False)


def repair_fixture_projection(output):
    """Restore only a mutable projection from unchanged authoritative Central."""
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.core.experiment import canonical_hash
    store = CentralStore()
    run_id = 'research-period-aer-20261006'
    body, revision = store.get('research_session', 'adaptive_etf_rotation/'+run_id)
    assert canonical_hash(body) == revision
    assert revision == '4fc43a610c81c96c61fa143a3cbe66e9f3fc1fc3a9b4d36ea39cc0a5a7cbd2cf'
    assert len(body['comparisons']) == 1384 and len(body['deliveries']) == 3633
    pointer = json.loads((Path.cwd()/'artifacts/research-sessions/active-adaptive_etf_rotation.json').read_bytes())
    target = Path(pointer['path']).resolve(strict=True)
    assert str(target).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\')
    old_ref = reference(target)
    old_bytes = target.read_bytes()
    old = json.loads(old_bytes)
    preserved = output/'fixture-mutated-session-projection-before-repair.json'
    with preserved.open('xb') as stream:
        stream.write(old_bytes)
    assert reference(preserved)['sha256'] == old_ref['sha256']
    archive = store.archive_evidence([reference(preserved)], Path.cwd())
    assert old['record']['run_id'] == run_id and old['record']['lane'] == body['lane']
    assert old['revision'] == '13ee58be4e44da57b1b6d5e34a7c72da2bc2ea494b2f4ddce2b73649df7e2c07'
    expected = dict(record=body, revision=revision)
    write_json(target, expected, compact=True)
    exact(json.loads(target.read_bytes()), expected)
    checked_body, checked_revision = store.get('research_session', 'adaptive_etf_rotation/'+run_id)
    exact(checked_body, body)
    assert checked_revision == revision
    return dict(status='repaired_mutable_projection_from_unchanged_Central',
        preserved_before_ref=reference(preserved), current_projection_ref=reference(target),
        preservation_archive=archive, Central_revision=revision, comparisons=1384, deliveries=3633,
        formal_session_put_calls=0, formal_ledger_writes=0,
        cause='Fixture patched storage.write_json but missed already imported session/provider aliases',
        mechanism='All loaded quant_research write_json aliases now intercepted; future imports use patched storage')


def preserve_smoke_outputs(producer_fixture, output):
    """Move only named engineering trees after CAS archive and full readback."""
    from quant_research.adapters.central import CentralStore
    import shutil
    q = read(reference(producer_fixture/'PUBLIC-request.json'))
    assert q['item'] == 'AER244-01'
    old = import_file('_R13_fixture_preservation_contract', q['helper_ref'])
    public_root = Path(old.W)/q['output_leaf']
    public = read(reference(public_root/'result.json'))
    nroot = Path(public['N_ref']['path']).parent
    roots = [nroot, public_root, Path(public['PUBLIC_result_ref']['path']).parent.parent]
    roots += [Path(read(reference(nroot/'archive.json'))['readback'])]
    readbacks = Path(CentralStore().archive_root)/'quant_research/period_readbacks/all-lane-period-coverage-20261006'
    roots += [Path(read(reference(public_root/'adoption-archive.json'))['readback'])]
    roots += [Path(read(reference(public_root/'archive.json'))['readback'])]
    roots += [Path(read(public['PUBLIC_archive_ref'])['readback'])]
    local = Path.cwd()/'artifacts/round13-stage-fixture'/('fixture-'+q['item']+'-N.ref.json')
    roots.append(local)
    rows = producer_manifest(roots)
    archive = CentralStore().archive_evidence(rows, Path.cwd())
    mapping = []
    destination = output/'preserved'
    destination.mkdir()
    for index, root in enumerate(roots):
        root = root.resolve(strict=True)
        if root == local.resolve(strict=True):
            target = Path('D:/clean up/quant-research-round13-fixture-pointers')/output.name/root.name
            assert target.parent.parent == Path('D:/clean up/quant-research-round13-fixture-pointers')
            target.parent.mkdir(parents=True, exist_ok=True)
            assert not target.exists() and root.is_file()
            shutil.move(str(root), str(target))
        else:
            assert str(root).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\')
            assert ('R13completefixture-AER24401' in root.name or root.name == 'R13fixtureAER24401-complete-binding')
            target = (destination/(str(index)+'-'+root.name)).resolve()
            assert target.parent == destination.resolve() and not target.exists()
            root.rename(target)
        mapping.append(dict(original_path=str(root), preserved_path=str(target)))
    for row in rows:
        original = Path(row['path'])
        selected = [m for m in mapping if original == Path(m['original_path']) or Path(m['original_path']) in original.parents]
        assert len(selected) == 1
        actual = reference(Path(selected[0]['preserved_path'])/original.relative_to(Path(selected[0]['original_path'])))
        assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
    return dict(status='passed_engineering_smoke_CAS_and_relocated_full_bytes', files=len(rows),
        original_refs=rows, archive=archive, path_mapping=mapping, deleted_files=0,
        formal_PUBLIC_calls=0, financial_replays=0)


def seal_phase(phase, fixture_root, measurement_path, output):
    """Seal a finished fresh-process stage, then free its canonical NAS paths."""
    from quant_research.adapters.central import CentralStore
    import shutil
    measurement_ref = reference(measurement_path)
    measurement = read(measurement_ref)
    item = measurement['item']
    assert item in ('AER244-01', 'AER244-02') and phase in ('N', 'PUBLIC')
    canonical = fixture_root.resolve(strict=True)
    assert canonical.parts[-3:] == ('combined-paired-canonical', item, phase)
    assert output.resolve().parent == canonical.parents[2]
    store = CentralStore()
    producers = [Path(name) for name in measurement['producer_roots']]
    roots = [canonical, *[root for root in producers if canonical not in root.resolve().parents]]
    if phase == 'N':
        for name in ('N-request.json', 'N-fixture-profile.json', 'N-fixture-acceptance.json'):
            producers.append(canonical/name)
        result_root = Path(measurement['result_ref']['path']).parent
        roots.append(Path(read(reference(result_root/'archive.json'))['readback']))
    else:
        for name in ('PUBLIC-request.json', 'PUBLIC-fixture-profile.json',
                     'PUBLIC-fixture-acceptance.json', 'policy', 'isolated-session-projection.json'):
            producers.append(canonical/name)
        result_root = Path(measurement['result_ref']['path']).parent
        roots.extend(Path(read(reference(result_root/name))['readback'])
                     for name in ('adoption-archive.json', 'archive.json'))
        public = read(measurement['result_ref'])
        roots.append(Path(read(public['PUBLIC_archive_ref'])['readback']))
        q = read(reference(canonical/'PUBLIC-request.json'))
        review = Path(q['Root_review_ref']['path']).parent
        if (review.parent/'final-closure').exists():
            producers.append(review.parent/'final-closure')
            producers += [canonical/'closure-request.json', review.parent/'clock/begin.json']
    manifest = producer_manifest(producers)
    manifest_ref = save(output/'all-producer-bytes.json', manifest)
    all_refs = producer_manifest(roots)
    archive = store.archive_evidence(all_refs, Path.cwd())
    preserved = output/'preserved'
    preserved.mkdir()
    mapping = []
    for index, original in enumerate(roots):
        original = original.resolve(strict=True)
        target = (preserved/(str(index)+'-'+original.name)).resolve()
        assert target.parent == preserved.resolve() and not target.exists()
        if original == canonical:
            assert original.parents[2] == output.resolve().parent
        elif original.is_file():
            assert original.parent == (Path.cwd()/'artifacts/round13-stage-fixture').resolve()
            assert original.name == 'fixture-'+item+'-N.ref.json'
        else:
            assert str(original).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\')
            assert ('R13completefixture-'+item.replace('-', '') in original.name or
                    original.name == 'R13fixture'+item.replace('-', '')+'-complete-binding')
        if original.is_file():
            target = Path('D:/clean up/quant-research-round13-fixture-pointers')/output.name/original.name
            target.parent.mkdir(parents=True, exist_ok=True)
            assert not target.exists()
            shutil.move(str(original), str(target))
        else:
            original.rename(target)
        mapping.append(dict(original_path=str(original), preserved_path=str(target)))
    for row in all_refs:
        original = Path(row['path'])
        selected = [m for m in mapping if original == Path(m['original_path']) or Path(m['original_path']) in original.parents]
        assert len(selected) == 1
        m = selected[0]
        actual = reference(Path(m['preserved_path'])/original.relative_to(Path(m['original_path'])))
        assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
    return dict(schema='round13_saved_fresh_stage_arm_v1', phase=phase, item=item,
        arm=measurement['arm'], measurement=measurement, producer_manifest_ref=manifest_ref,
        preservation_archive=archive, preserved_file_count=len(all_refs), path_mapping=mapping,
        formal_PUBLIC_calls=0, financial_replays=0, status='passed_full_bytes_and_relocation')


def compare_phase(paths):
    from statistics import median
    arms = [read(reference(path)) for path in paths]
    assert len(arms) in (2, 4, 6, 8, 10)
    expected = ['A', 'B', 'B', 'A', 'A', 'B', 'B', 'A', 'A', 'B'][:len(arms)]
    # A single pair is also checked immediately, including a standalone BA pair.
    if len(arms) == 2:
        assert {a['arm'] for a in arms} == {'A', 'B'}
    else:
        assert [a['arm'] for a in arms] == expected
    assert all((a['phase'], a['item']) == (arms[0]['phase'], arms[0]['item']) for a in arms)
    measurements = [a['measurement'] for a in arms]
    assert all(m['model_ref'] == measurements[0]['model_ref'] for m in measurements)
    assert all(m['benchmark_ref'] == measurements[0]['benchmark_ref'] for m in measurements)
    assert all(m['actual_executed_code_identity'] == measurements[0]['actual_executed_code_identity']
               for m in measurements)
    pairs, ratios, closure_ratios = [], [], []
    for offset in range(0, len(arms), 2):
        pair = {a['arm']: a for a in arms[offset:offset+2]}
        a, b = pair['A'], pair['B']
        left, right = read(a['producer_manifest_ref']), read(b['producer_manifest_ref'])
        if left != right:
            different = next(((x, y) for x, y in zip(left, right) if x != y), None)
            print(json.dumps(dict(first_producer_difference=different,
                                  A_files=len(left), B_files=len(right))), flush=True)
        exact(left, right, '$.all_producer_bytes')
        counts = {'nodes': 0, 'leaves': 0}
        for row in left:
            if Path(row['path']).suffix.lower() != '.json':
                continue
            values = []
            for arm in (a, b):
                original = Path(row['path'])
                matches = [m for m in arm['path_mapping'] if original == Path(m['original_path']) or Path(m['original_path']) in original.parents]
                assert len(matches) == 1
                m = matches[0]
                target = Path(m['preserved_path'])/original.relative_to(Path(m['original_path']))
                actual = reference(target)
                assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
                values.append(read(actual))
            exact(*values, path=row['path'], counts=counts)
        am, bm = a['measurement'], b['measurement']
        exact(am['gate_protocol'], bm['gate_protocol'])
        ratio = bm['wall_seconds']/am['wall_seconds']
        ratios.append(ratio)
        row = dict(pair=offset//2+1, order=''.join(x['arm'] for x in arms[offset:offset+2]),
            A_seconds=am['wall_seconds'], B_seconds=bm['wall_seconds'], B_over_A=ratio,
            A_CPU_seconds=am['CPU_seconds'], B_CPU_seconds=bm['CPU_seconds'],
            all_producer_files=len(left), typed_counts=counts,
            all_fields_including_nonfinancial_exact=True)
        if 'closure_validation' in am:
            ac, bc = am['closure_validation'], bm['closure_validation']
            cratio = bc['wall_seconds']/ac['wall_seconds']
            closure_ratios.append(cratio)
            row['closure'] = dict(A_seconds=ac['wall_seconds'], B_seconds=bc['wall_seconds'],
                B_over_A=cratio, A_CPU_seconds=ac['CPU_seconds'], B_CPU_seconds=bc['CPU_seconds'])
        pairs.append(row)
    worst = max(median(ratios), median(closure_ratios)) if closure_ratios else median(ratios)
    return dict(schema='round13_saved_stage_AB_v1', phase=arms[0]['phase'], item=arms[0]['item'],
        model_ref=measurements[0]['model_ref'], benchmark_ref=measurements[0]['benchmark_ref'],
        pair_count=len(pairs), pairs=pairs, paired_median_B_over_A=worst,
        stage_paired_median_B_over_A=median(ratios),
        closure_paired_median_B_over_A=median(closure_ratios) if closure_ratios else None,
        passed=len(pairs)>=3 and worst<=1.05, limit=1.05,
        performance_passed_for_observed_pairs=worst<=1.05,
        minimum_three_pairs_completed=len(pairs)>=3, all_fields_including_nonfinancial_exact=True,
        formal_PUBLIC_calls=0, financial_replays=0)


def compare_chain_arms(paths, output):
    """All producer fields are checked; no path/time/evidence field is removed."""
    from statistics import median
    arms = [read(reference(path)) for path in paths]
    expected = ['A', 'B', 'B', 'A', 'A', 'B']
    assert len(arms) in (6, 10)
    if len(arms) == 10:
        expected += ['B', 'A', 'A', 'B']
    assert [row['arm'] for row in arms] == expected
    assert all(row['model_ref'] == arms[0]['model_ref'] for row in arms)
    assert all(row['benchmark_ref'] == arms[0]['benchmark_ref'] for row in arms)
    executed_code = arms[0]['cases'][0]['N']['actual_executed_code_identity']
    assert all(case['N']['actual_executed_code_identity'] == executed_code
               for row in arms for case in row['cases']), 'Executing src changed between arms'
    pairs, ratios = [], {}
    for offset in range(0, len(arms), 2):
        pair = {row['arm']: row for row in arms[offset:offset+2]}
        a, b = pair['A'], pair['B']
        comparisons = []
        for acase, bcase in zip(a['cases'], b['cases']):
            assert acase['item'] == bcase['item']
            left, right = read(acase['producer_manifest_ref']), read(bcase['producer_manifest_ref'])
            exact(left, right, '$.'+acase['item']+'.all_producer_bytes')
            typed = {'nodes': 0, 'leaves': 0}
            for row in left:
                if Path(row['path']).suffix.lower() != '.json':
                    continue
                values = []
                for arm in (a, b):
                    original = Path(row['path'])
                    matches = [mapping for mapping in arm['path_mapping']
                        if original == Path(mapping['original_path'])
                        or Path(mapping['original_path']) in original.parents]
                    assert len(matches) == 1
                    mapping = matches[0]
                    relative = original.relative_to(Path(mapping['original_path']))
                    restored = Path(mapping['preserved_path'])/relative
                    actual = reference(restored)
                    assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
                    values.append(read(actual))
                exact(*values, path=row['path'], counts=typed)
            stages = {}
            for stage in ('N', 'PUBLIC'):
                astage, bstage = acase[stage], bcase[stage]
                exact(astage['gate_protocol'], bstage['gate_protocol'])
                ratio = bstage['wall_seconds']/astage['wall_seconds']
                ratios.setdefault(acase['item']+'/'+stage, []).append(ratio)
                stages[stage] = dict(A_seconds=astage['wall_seconds'], B_seconds=bstage['wall_seconds'],
                    B_over_A=ratio, A_CPU_seconds=astage['CPU_seconds'], B_CPU_seconds=bstage['CPU_seconds'])
            astage, bstage = acase['PUBLIC']['closure_validation'], bcase['PUBLIC']['closure_validation']
            ratio = bstage['wall_seconds']/astage['wall_seconds']
            ratios.setdefault(acase['item']+'/closure', []).append(ratio)
            stages['closure'] = dict(A_seconds=astage['wall_seconds'], B_seconds=bstage['wall_seconds'],
                B_over_A=ratio, A_CPU_seconds=astage['CPU_seconds'], B_CPU_seconds=bstage['CPU_seconds'])
            comparisons.append(dict(item=acase['item'], stages=stages, all_producer_files=len(left),
                typed_counts=typed, all_fields_including_nonfinancial_exact=True,
                complete_downstream_prewrite_barriers=acase['all_downstream_prewrite_barrier']
                    and bcase['all_downstream_prewrite_barrier']))
        pairs.append(dict(pair=offset//2+1, order=''.join(row['arm'] for row in arms[offset:offset+2]),
                          comparisons=comparisons))
    decisions = {key: dict(paired_median_B_over_A=median(values), limit=1.05,
                           passed=median(values)<=1.05) for key, values in ratios.items()}
    def p90(values):
        values = sorted(values)
        location = (len(values)-1)*0.9
        lower = int(location)
        upper = min(lower+1, len(values)-1)
        return values[lower]+(values[upper]-values[lower])*(location-lower)
    for key, decision in decisions.items():
        item, stage = key.split('/')
        for label in ('A', 'B'):
            selected = []
            for row in arms:
                if row['arm'] == label:
                    case = next(c for c in row['cases'] if c['item'] == item)
                    selected.append((case['PUBLIC']['closure_validation'] if stage == 'closure'
                                     else case[stage])['wall_seconds'])
            decision[label+'_median_seconds'] = median(selected)
            decision[label+'_p90_seconds'] = p90(selected)
    return dict(schema='round13_full_stage_migration_AB_v1',
        status='passed' if all(row['passed'] for row in decisions.values()) else 'rejected_performance',
        model_ref=arms[0]['model_ref'], pair_count=len(pairs), pairs=pairs, decisions=decisions,
        legacy_n_ref=arms[0]['cases'][0]['N']['original_n_ref'],
        legacy_public_ref=arms[0]['cases'][0]['PUBLIC']['original_public_ref'],
        paired_median_B_over_A=max(row['paired_median_B_over_A'] for row in decisions.values()),
        all_fields_including_nonfinancial_exact=True, all_downstream_prewrite_barriers_passed=True,
        financial_replays=0, formal_PUBLIC_calls=0,
        scope='Two saved cells, complete N and PUBLIC through isolated formal-write barrier; producer metadata clocks fixed as fixture inputs; real clocks reported separately; not whole-cell performance')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', action='store_true')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source-protocol', type=Path)
    parser.add_argument('--historical-status', type=Path)
    parser.add_argument('--source-cells', type=Path)
    parser.add_argument('--N-arm', choices=['A', 'B'])
    parser.add_argument('--protocol', type=Path)
    parser.add_argument('--guard-receipt', type=Path)
    parser.add_argument('--case')
    parser.add_argument('--current-profiles', type=Path)
    parser.add_argument('--PUBLIC-arm', choices=['A', 'B'])
    parser.add_argument('--N-arm-result', type=Path)
    parser.add_argument('--review-handoff', type=Path)
    parser.add_argument('--chain-arm', choices=['A', 'B'])
    parser.add_argument('--canonical-root', type=Path)
    parser.add_argument('--compare-chain', type=Path, nargs='+')
    parser.add_argument('--verify-PUBLIC-output', type=Path)
    parser.add_argument('--repair-fixture-projection', action='store_true')
    parser.add_argument('--closure-arm', choices=['A', 'B'])
    parser.add_argument('--PUBLIC-fixture-output', type=Path)
    parser.add_argument('--preserve-smoke-output', type=Path)
    parser.add_argument('--seal-phase', choices=['N', 'PUBLIC'])
    parser.add_argument('--phase-input', type=Path)
    parser.add_argument('--phase-measurement', type=Path)
    parser.add_argument('--compare-phase', type=Path, nargs='+')
    parser.add_argument('--include-closure', action='store_true')
    parser.add_argument('--read-reuse-arm', choices=['A', 'B'])
    args = parser.parse_args()
    if not any((args.collect, args.N_arm, args.PUBLIC_arm, args.chain_arm, args.compare_chain,
                args.verify_PUBLIC_output, args.repair_fixture_projection, args.closure_arm,
                args.preserve_smoke_output, args.seal_phase, args.compare_phase, args.read_reuse_arm)):
        print('DEFAULT STOP: no stage, funds, formal session write or PUBLIC')
        return
    assert not sys.flags.optimize and sys.flags.dont_write_bytecode
    assert str(args.output).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\')
    if args.read_reuse_arm:
        from benchmark_period_read_reuse import run_arm
        run_arm(args)
    elif args.seal_phase:
        args.output.mkdir(exist_ok=False)
        print(json.dumps(save(args.output/'result.json', seal_phase(args.seal_phase, args.phase_input,
            args.phase_measurement, args.output))), flush=True)
    elif args.compare_phase:
        args.output.mkdir(exist_ok=False)
        print(json.dumps(save(args.output/'result.json', compare_phase(args.compare_phase))), flush=True)
    elif args.preserve_smoke_output is not None:
        args.output.mkdir(exist_ok=False)
        print(json.dumps(save(args.output/'result.json', preserve_smoke_outputs(args.preserve_smoke_output, args.output))), flush=True)
    elif args.closure_arm is not None:
        args.output.mkdir(exist_ok=False)
        protocol = read(reference(args.protocol))
        q = read(reference(args.PUBLIC_fixture_output/'PUBLIC-request.json'))
        old = import_file('_R13_original_PUBLIC_for_closure', q['helper_ref'])
        public = dict(result_ref=reference(Path(old.W)/q['output_leaf']/'result.json'))
        result = saved_closure_arm(args.closure_arm, args.PUBLIC_fixture_output, args.case, public, protocol)
        print(json.dumps(save(args.output/'result.json', result)), flush=True)
    elif args.repair_fixture_projection:
        args.output.mkdir(exist_ok=False)
        print(json.dumps(save(args.output/'result.json', repair_fixture_projection(args.output))), flush=True)
    elif args.verify_PUBLIC_output:
        args.output.mkdir(exist_ok=False)
        protocol = read(reference(args.protocol))
        result = verify_existing_public(protocol, args.verify_PUBLIC_output, args.case, args.output)
        print(json.dumps(save(args.output/'result.json', result)), flush=True)
    elif args.compare_chain:
        args.output.mkdir(exist_ok=False)
        print(json.dumps(save(args.output/'result.json', compare_chain_arms(args.compare_chain, args.output))), flush=True)
    elif args.collect:
        print(json.dumps(collect(args.output, args.source_protocol,
                                args.historical_status, args.source_cells)), flush=True)
    else:
        tick = time.perf_counter()
        benchmark_ref = reference(__file__)
        protocol = read(reference(args.protocol))
        if args.chain_arm is not None:
            result = saved_chain_arm(protocol, args.chain_arm, args.output, args.canonical_root,
                                    reference(args.guard_receipt), args.current_profiles)
        elif args.N_arm is not None:
            result = saved_n_arm(protocol, args.N_arm, args.output, args.case,
                                 reference(args.guard_receipt), args.current_profiles)
        else:
            result = saved_public_arm(protocol, args.PUBLIC_arm, args.output, args.case,
                reference(args.guard_receipt), args.current_profiles, reference(args.N_arm_result),
                reference(args.review_handoff) if args.review_handoff else None)
            if args.include_closure:
                result['closure_validation'] = saved_closure_arm(args.PUBLIC_arm, args.output,
                    args.case, result, protocol)
        result['command_wall_seconds_including_preparation'] = time.perf_counter()-tick
        assert reference(__file__) == benchmark_ref, 'Benchmark changed during its arm'
        result['benchmark_ref'] = benchmark_ref
        print(json.dumps(save(args.output/'result.json', result)), flush=True)


if __name__ == '__main__':
    main()
