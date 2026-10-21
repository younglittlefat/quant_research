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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol-ref', type=Path, required=True)
    parser.add_argument('--arm', choices=['A', 'B'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    from quant_research.continuity.cell_spec import nas_output
    protocol_ref = json.loads(args.protocol_ref.read_bytes())
    protocol = read(protocol_ref)
    assert protocol['kind'] in ('spec_preparation', 'clock_observation')
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    assert sys.flags.dont_write_bytecode and not sys.flags.optimize
    required = ('legacy_preparer_ref', 'template_spec_ref', 'binding_result_ref', 'identity_ref') if protocol['kind'] == 'spec_preparation' else ('reader_ref', 'guard_ref', 'compact_body_ref')
    for name in required:
        read_path(protocol[name])
    output = nas_output(args.out)
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    try:
        result = (spec_arm if protocol['kind'] == 'spec_preparation' else clock_arm)(protocol, args.arm, output)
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
