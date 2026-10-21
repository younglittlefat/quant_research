"""Fresh-process, NAS-only Round13 arms; never runs a financial stage or PUBLIC.

The PowerShell caller supplies AB/BA/AB order and an actual waiting owner.
Spec arms freeze requests only. Saved-book validation is reported separately
from spec preparation and retains all financial payloads for exact comparison.
"""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def ref(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def read(reference):
    assert set(reference) == {'path', 'sha256', 'bytes'}
    assert ref(reference['path']) == reference
    return json.loads(Path(reference['path']).read_bytes())


def save(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    return ref(path)


def same(a, b):
    assert type(a) is type(b)
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for key in a:
            same(a[key], b[key])
    elif isinstance(a, list):
        assert len(a) == len(b)
        for left, right in zip(a, b):
            same(left, right)
    else:
        assert a == b


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False, separators=(',', ':')).encode('utf-8')).hexdigest()


def verify_cases(cases):
    from quant_research.adapters.storage import RunStore
    from quant_research import runner
    import pandas as pd
    rows = []
    for case in cases:
        money, numeric = read(case['M_ref']), read(case['N_ref'])
        summary = read(money['summary_ref'])
        spec = read(summary['comparison_spec_ref'])
        assert len(spec['accounts']) == 12 and len(numeric['unique_accounts']) == 9
        count, tables = 0, {}
        for role, account in spec['accounts'].items():
            aid = account['account_id']
            assert numeric['role_to_account'][role] == aid
            original = numeric['unique_accounts'][aid]
            same(account['identity'], original['identity'])
            assert runner.canonical_hash(account['identity']) == aid
            if aid in tables:
                continue
            books, manifest = RunStore(spec['account_root']).load_account(aid, account['identity'], required=True)
            same(manifest['audit'], read(original['manifest_ref'])['audit'])
            same(manifest['identity'], original['identity'])
            assert set(books) == set(original['schemas']) and len(books) == 7
            for name, frame in books.items():
                pd.testing.assert_frame_equal(frame, pd.read_parquet(read_path(original['raw_seven_table_refs'][name])), check_exact=True)
                schema = original['schemas'][name]
                assert list(frame.columns) == schema['columns']
                assert {str(k): str(v) for k, v in frame.dtypes.items()} == schema['dtypes']
                assert len(frame) == schema['rows'] and runner.frame_identity(frame) == schema['frame_identity']
                count += 1
            tables[aid] = {'identity': account['identity'], 'audit': manifest['audit'],
                           'schemas': original['schemas'], 'raw_refs': original['raw_seven_table_refs'],
                           'numeric': read(original['numeric_ref'])}
        pure = read(case['pure_review_ref'])
        actual = read(case['actual_review_ref'])
        pure.pop('evidence_refs')
        actual.pop('evidence_refs')
        same(pure, actual)
        assert count == 63
        rows.append({'item': case['item'], 'complete_NI': len(tables), 'tables': count,
                     'all_books_NI_audit_numeric_sha256': digest(tables),
                     'financial_PUBLIC_payload_sha256': digest(pure), 'differences': []})
    return rows


def read_path(reference):
    assert ref(reference['path']) == reference
    return Path(reference['path'])


def child_cpu(process):
    values = [ctypes.c_ulonglong() for _ in range(4)]
    result = ctypes.windll.kernel32.GetProcessTimes(
        ctypes.c_void_p(int(process._handle)), *(ctypes.byref(x) for x in values))
    assert result, 'direct child CPU unavailable'
    return (values[2].value + values[3].value) / 10_000_000


def spec_arm(protocol, arm, output):
    import unittest.mock
    direct_cpu, seen = [], set()
    original_popen = subprocess.Popen

    class MeasuredProcess(original_popen):
        def wait(self, *args, **kwargs):
            result = super().wait(*args, **kwargs)
            if self.pid not in seen:
                direct_cpu.append(child_cpu(self))
                seen.add(self.pid)
            return result

    tick, cpu = time.perf_counter(), time.process_time()
    produced = []
    with unittest.mock.patch.object(subprocess, 'Popen', MeasuredProcess):
        for index, case in enumerate(protocol['cases']):
            case_root = output / case['item']
            if arm == 'A':
                case_root.mkdir()
                template = case_root/'AER24305-current185-owner76412.spec.json'
                template.write_bytes(Path(protocol['template_spec_ref']['path']).read_bytes())
                assert ref(template)['sha256'] == protocol['template_spec_ref']['sha256']
                command = [protocol['powershell'], '-NoProfile', '-File', protocol['legacy_preparer_ref']['path'],
                           '-BindingResult', protocol['binding_result_ref']['path'],
                           '-CurrentStageProfiles', protocol['stage_profiles'], '-NASRoot', str(case_root),
                           '-Item', case['item'], '-ActualMOwnerPID', str(protocol['owner_PID']),
                           '-RootInspectedGuardReceipt', protocol['guard_receipt_ref']['path']]
                if index:
                    command += ['-FirstFamilyClosure', protocol['first_family_closure_ref']['path']]
                raw = subprocess.check_output(command, text=True, encoding='utf-8')
            else:
                from quant_research.continuity.stage_context import StageContext
                from quant_research.continuity.cell_spec import load_spec
                spec = deepcopy(read(protocol['context_spec_ref']))
                stage = spec['cells'][0]['stages'][0]
                request = {'phase': 'M', 'item': case['item'], 'actual_owner_PID': protocol['owner_PID'],
                           'binding_result_ref': protocol['binding_result_ref'], 'identity_ref': protocol['identity_ref'],
                           'guard_receipt_ref': protocol['guard_receipt_ref'],
                           'first_family_closure_ref': protocol['first_family_closure_ref'] if index else None,
                           'template_spec_ref': protocol['template_spec_ref'], 'output_root': str(case_root),
                           'saved_stage_profile_refs': protocol['saved_stage_profile_refs']}
                request_ref = save(output/(case['item']+'-preparation-request.json'), request)
                stage['request_ref'] = request_ref
                config_ref = save(output/(case['item']+'-preparation-context.json'), spec)
                accepted = load_spec(config_ref)
                ctx = StageContext(accepted, accepted['cells'][0], accepted['cells'][0]['stages'][0])
                raw = json.dumps(ctx.callable()(ctx, request), ensure_ascii=False)
            (output/(case['item']+'-stdout.json')).write_text(raw, 'utf-8')
            produced.append(json.loads(raw))
    wall, process_cpu = time.perf_counter()-tick, time.process_time()-cpu
    projections = []
    for case, produced_case in zip(protocol['cases'], produced):
        spec = read(produced_case['spec_ref'])
        q = read(produced_case['request_ref'])
        # Exclusive output directories are the only request difference.
        assert 'Round12' in q['output_root'] if arm == 'A' else 'Round13' in q['output_root']
        q.pop('output_root')
        cell = spec['cells'][0]
        actual = read(read(case['M_ref'])['summary_ref'])['full_role_NI']
        same(cell['roles'], actual)
        projections.append({'item': case['item'], 'request': q, 'roles': cell['roles'],
                            'definition_ref': cell['definition_ref'], 'base_lineage_ref': cell['base_lineage_ref']})
    return {'wall_seconds': wall, 'process_CPU_seconds': process_cpu,
            'direct_children_CPU_seconds': sum(direct_cpu), 'direct_children_count': len(seen),
            'CPU_scope': 'arm Python plus direct PowerShell children; excludes shared OS services',
            'produced': produced, 'complete_request_and_NI_projection_sha256': digest(projections),
            'projections': projections, 'financial_calls': 0, 'PUBLIC_calls': 0}


def clock_arm(protocol, arm, output):
    """Original saved-N reader and full session materialization, with/without spans."""
    import importlib.util
    from contextlib import nullcontext
    from quant_research.adapters.storage import Snapshot
    from quant_research.continuity import session
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.cell_clock import CellClock
    from quant_research.core.experiment import canonical_hash
    from unittest.mock import patch
    from quant_research import runner
    reference = protocol['reader_ref']
    read_path(reference)
    module_spec = importlib.util.spec_from_file_location('_round13_original_saved_reader', reference['path'])
    reader = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(reader)
    guard_spec = importlib.util.spec_from_file_location('_round13_unchanged_guard', protocol['guard_ref']['path'])
    guard_module = importlib.util.module_from_spec(guard_spec)
    guard_spec.loader.exec_module(guard_module)
    guard_module.configure_inspected_receipt(protocol['guard_receipt_ref'])
    guard = guard_module.no_financial_process
    guard()
    preparation_tick = time.perf_counter()
    inputs = []
    with Snapshot.reuse_scope():
        for case in protocol['cases']:
            money, numeric = read(case['M_ref']), read(case['N_ref'])
            summary = read(money['summary_ref'])
            spec, observed = read(summary['comparison_spec_ref']), read(summary['observed_ref'])
            binding = read(money['binding_ref'])
            job = read(read(binding['jobs_ref'])['comparisons'][money['comparison_id']]['jobs']['candidate'])
            prepared = prepare(job['provider'], job['request'], Path.cwd(), role='deployed')
            adapter = prepared['adapter']
            assert type(adapter).__name__ == 'PeriodAER' and adapter.item_id == case['item']
            assert adapter.initial_cash == 50000 and len(adapter.sessions) == 242
            inputs.append((case, numeric, spec, observed, adapter))
    preparation_seconds = time.perf_counter()-preparation_tick
    rules = [{**row, 'path': row['module_ref']['path']} for row in protocol['rules']]
    for row in protocol['rules']:
        read_path(row['module_ref'])
        if row.get('returned_function'):
            read_path(row['returned_function']['module_ref'])
    clock_root = output/'clock'
    clock_root.mkdir()
    clock = CellClock('fixture', clock_root)
    generated = []
    cpu, tick = time.process_time(), time.perf_counter()
    observe = clock.observe(rules, collect_calls=True) if arm == 'B' else nullcontext()
    no_funds = AssertionError('engineering saved-clock arm cannot replay funds or PUBLIC')
    with patch.object(runner, 'execute_account', side_effect=no_funds), \
         patch.object(runner, 'run_campaign', side_effect=no_funds), \
         patch.object(session, 'record_deliveries', side_effect=no_funds), observe as instrument:
        if arm == 'B':
            instrument(reader)
            instrument(guard_module)
            guard = guard_module.no_financial_process
        for case, numeric, spec, observed, adapter in inputs:
            numeric_root = output/case['item']
            numeric_root.mkdir()
            scope = clock.span('n') if arm == 'B' else nullcontext()
            with scope:
                unique, roles, evidence = reader.read_original_books(adapter, spec, observed,
                    Path(spec['account_root']), reader.original_numeric(), numeric_root, guard)
            same(roles, numeric['role_to_account'])
            for aid, row in unique.items():
                old = numeric['unique_accounts'][aid]
                for key in ('identity', 'schemas', 'raw_seven_table_refs'):
                    same(row[key], old[key])
                same(read(row['numeric_ref']), read(old['numeric_ref']))
                assert row['numeric_ref']['sha256'] == old['numeric_ref']['sha256']
            generated.append({'item': case['item'], 'NI_count': len(unique),
                              'numeric_hashes': {aid: row['numeric_ref']['sha256'] for aid, row in unique.items()}})
        compact = read(protocol['compact_body_ref'])
        scope = clock.span('public') if arm == 'B' else nullcontext()
        with scope:
            full = session.materialize_session_body(compact, Path.cwd())
        materialized_hash = canonical_hash(full)
    seconds, cpu_seconds = time.perf_counter()-tick, time.process_time()-cpu
    return {'wall_seconds': seconds, 'process_CPU_seconds': cpu_seconds,
            'preparation_seconds_outside_AB': preparation_seconds,
            'generated_numeric': generated, 'complete_materialized_session_sha256': materialized_hash,
            'comparison_count': len(full['comparisons']), 'clock_root': str(clock_root),
            'journal_write_seconds': clock.write_seconds, 'journal_bytes': clock.bytes_written,
            'financial_calls': 0, 'PUBLIC_calls': 0,
            'boundary': 'Two original saved-N read_original_books calls plus one original full-session materialization; no M, audit, Gate reserve, Central PUBLIC, Root wait or full cell'}


def technical_arm(protocol, arm, output):
    """Real cached seven-step path, ending at a read-only revision barrier.

    Both arms use the original guards, SQL reads, complete representative,
    archives and NI checks. Only the final ledger write is forbidden. This
    measures the migrated preparation path, not a completed Source revision.
    """
    from contextlib import contextmanager
    from unittest.mock import patch
    import importlib.util
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.cell_clock import CellClock
    from quant_research.continuity.cell_spec import load_spec
    q = deepcopy(read(protocol['request_template_ref']))
    q.update(actual_owner_PID=os.getpid(),
             output_root=str(Path(protocol['working_root'])/(output.parent.name+'-'+output.name)))
    helper = protocol['legacy_technical_ref'] if arm == 'A' else protocol['model_ref']
    q['helper_ref'] = helper
    qref = save(output/'request.json', q)
    original_scope = session._session_timing_scope
    reached = []

    class RevisionBarrier(Exception):
        pass

    def readonly_revision(ledger, payload):
        assert payload['mandate'] == read(protocol['old_runtime_request_ref'])['mandate']
        reached.append(payload)
        raise RevisionBarrier('Engineering barrier: no formal Source revision')

    @contextmanager
    def fixture_timing(body, path):
        # Preserve the formal task timer; identical timing-only redirection in
        # both arms delegates to the unchanged original scope.
        with original_scope({**body, 'timing_path': str(output/'engineering-task-clock.jsonl')}, path) as timer:
            yield timer

    clock_root = output/'clock'
    clock_root.mkdir()
    clock = CellClock('technical-fixture', clock_root)
    tick, cpu = time.perf_counter(), time.process_time()
    with patch.object(MySQLResearchLedger, 'revise', readonly_revision), \
         patch.object(session, '_session_timing_scope', fixture_timing), clock.span('prep'):
        try:
            if arm == 'A':
                definition = importlib.util.spec_from_file_location('_round13_original_technical', helper['path'])
                module = importlib.util.module_from_spec(definition)
                definition.loader.exec_module(module)
                module.run(qref['path'], qref['sha256'], qref['bytes'])
            else:
                spec = deepcopy(read(protocol['context_spec_ref']))
                stage = spec['cells'][0]['stages'][0]
                stage.update(module_ref=helper, request_ref=qref)
                stage['function_ref'].update(function='technical_continue', stage_version=protocol['stage_version'])
                accepted = load_spec(save(output/'context.json', spec))
                ctx = StageContext(accepted, accepted['cells'][0], accepted['cells'][0]['stages'][0])
                ctx.callable()(ctx, q)
        except RevisionBarrier:
            pass
        else:
            raise AssertionError('Technical arm did not reach the original revision boundary')
    elapsed, process_cpu = time.perf_counter()-tick, time.process_time()-cpu
    assert len(reached) == 1
    generated = Path(q['output_root'])
    seven = json.loads((generated/'seven-steps-before-revision.json').read_bytes())
    assert seven['full_original_NI_exact'] and seven['seven_tables_exact'] and seven['financial_replays'] == 0
    representative = json.loads(Path(seven['representative_ref']['path']).read_bytes())
    assert representative['account_refs'][0]['reused'] is True and representative['account_refs'][0]['cache_origin'] == 'run'
    return dict(wall_seconds=elapsed, process_CPU_seconds=process_cpu, original_seven_steps_passed=True,
        original_NI_and_seven_tables_exact=True, original_manifest=seven['original_manifest'],
        independent_manifest=seven['independent_manifest'],
        proposed_mandate_sha256=digest(reached[0]['mandate']),
        output_root=str(generated), journal_write_seconds=clock.write_seconds,
        Source_changes=0, financial_calls=0, PUBLIC_calls=0, clock_root=str(clock_root),
        boundary='Original cached seven-step technical path through the pre-revise barrier; post-revision SQL tail not measured')


def whole_clock_arm(protocol, arm, output):
    """Original closure verification, isolated Gate recorder, no normal credit."""
    import importlib.util
    from types import SimpleNamespace
    from unittest.mock import patch
    from quant_research.adapters import performance_gate
    helper = protocol['original_clock_ref'] if arm == 'A' else protocol['new_clock_ref']
    description = importlib.util.spec_from_file_location('_round13_clock_driver', helper['path'])
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    q = deepcopy(read(protocol['whole_request_ref']))
    # The only Gate used here is an in-memory engineering recorder. The real
    # original closure validator still verifies its immutable saved evidence.
    acceptance = save(output/'fixture-acceptance.json', dict(entry_version=helper['sha256'], stage='whole_workflow'))
    q['acceptance_ref'] = acceptance
    qref = save(output/'fixture-request.json', q)
    calls = []

    class GateRecorder:
        def __init__(self, root):
            assert root == q['gate_root']
        def register(self, *args, **kwargs):
            calls.append(dict(operation='register', args=args, kwargs=kwargs))
            return dict(allowed=True, pilot_only=True)
        def reserve(self, *args, **kwargs):
            calls.append(dict(operation='reserve', args=args, kwargs=kwargs))
            return dict(reservation_id='engineering-only-never-production')
        def observe(self, reservation, **kwargs):
            calls.append(dict(operation='observe', reservation=reservation, kwargs=kwargs))
            return dict(allowed=True, reason=None, block=None)

    clockroot = output/'whole-clock'
    tick, cpu = time.perf_counter(), time.process_time()
    with patch.object(performance_gate, 'PerformanceGate', GateRecorder):
        module.run(SimpleNamespace(phase='begin', root=clockroot, request=Path(qref['path']), proof=None))
        module.run(SimpleNamespace(phase='finish', root=clockroot, request=None,
                                   proof=Path(protocol['closure_ref']['path'])))
    elapsed, process_cpu = time.perf_counter()-tick, time.process_time()-cpu
    assert [row['operation'] for row in calls] == ['register', 'reserve', 'observe']
    registration, reservation, observation = calls
    assert registration['args'][:2] == (q['lane'], q['comparable_key'])
    assert reservation['args'] == (q['lane'], q['comparable_key'], q['item'], helper['sha256'])
    assert reservation['kwargs'] == dict(cell_id=q['item'], pilot=True, max_inflight=1)
    assert observation['kwargs']['status'] == 'completed' and observation['kwargs']['failure_code'] is None
    assert observation['kwargs']['correctness_passed'] and observation['kwargs']['observation_complete']
    save(output/'original-Gate-call-protocol.json', calls)
    return dict(wall_seconds=elapsed, process_CPU_seconds=process_cpu, original_closure_checks_passed=True,
        original_Gate_protocol_exact=True, formal_Gate_mutations=0, financial_calls=0, PUBLIC_calls=0,
        observed_fixture_interval_seconds=observation['kwargs']['wall_seconds'],
        boundary='Driver begin/finish plus original saved normal closure verification; isolated Gate recorder, no financial execution or production sample')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol-ref', type=Path, required=True)
    parser.add_argument('--arm', choices=['A', 'B'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    from quant_research.continuity.cell_spec import nas_output
    protocol_ref = json.loads(args.protocol_ref.read_bytes())
    protocol = read(protocol_ref)
    assert protocol['kind'] in ('spec_preparation', 'clock_observation', 'technical_preparation', 'whole_clock_driver')
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    assert sys.flags.dont_write_bytecode and not sys.flags.optimize
    required = {'spec_preparation': ('legacy_preparer_ref', 'template_spec_ref', 'binding_result_ref', 'identity_ref'),
                'clock_observation': ('reader_ref', 'guard_ref', 'compact_body_ref'),
                'technical_preparation': ('legacy_technical_ref', 'model_ref', 'request_template_ref', 'context_spec_ref'),
                'whole_clock_driver': ('original_clock_ref', 'new_clock_ref', 'whole_request_ref', 'closure_ref')}[protocol['kind']]
    for name in required:
        read_path(protocol[name])
    output = nas_output(args.out)
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    try:
        result = {'spec_preparation': spec_arm, 'clock_observation': clock_arm,
                  'technical_preparation': technical_arm, 'whole_clock_driver': whole_clock_arm}[protocol['kind']](protocol, args.arm, output)
        validation_tick = time.perf_counter()
        exact = verify_cases(protocol['cases'])
        result.update(status='passed', arm=args.arm, protocol_ref=protocol_ref,
                      saved_case_exact=exact, correctness_validation_seconds=time.perf_counter()-validation_tick,
                      total_arm_including_correctness_seconds=time.perf_counter()-started,
                      whole_cell_multiplier_claimed=False, normal_samples_added=0)
        result_ref = save(output/'result.json', result)
        print(json.dumps({'status': result['status'], 'result_ref': result_ref,
                          'wall_seconds': result['wall_seconds'], 'validation_seconds': result['correctness_validation_seconds']}), flush=True)
    except BaseException:
        import traceback
        save(output/'failure.json', {'status': 'failed', 'traceback': traceback.format_exc(),
                                    'elapsed_seconds': time.perf_counter()-started,
                                    'financial_calls': 0, 'PUBLIC_calls': 0, 'automatic_retry': False})
        raise


if __name__ == '__main__':
    main()
