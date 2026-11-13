"""Isolated old-oracle comparison; never imported by a research provider.

Run ``capture`` once against one read transaction, then ``compare`` offline.
All query responses and used legacy source bytes stay in the engineering root.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import sys
import threading
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import verify_ref
from quant_research_signal_runtime import fire_deployed as runtime
from quant_research_signals import fire_deployed as signal


def reference(path):
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def capture(root, legacy, end):
    require_empty = not (root/'oracle-targets.parquet').exists()
    if not require_empty:
        raise ValueError('retained oracle already exists; use compare')
    root.mkdir(parents=True, exist_ok=True)
    sys.path.append(str(legacy))
    from scripts.research.bank_fire_cashflow.smoke import bank_fire_iter09_same_risk_return_frontier_round as old
    from web_api.services.research_top1_signal_bank_fire import _expand_bank_fire_asset_weights
    sources = []
    for module in tuple(sys.modules.values()):
        value = getattr(module, '__file__', None)
        if value and Path(value).suffix == '.py' and Path(value).resolve().is_relative_to(legacy.resolve()):
            source = Path(value).resolve()
            destination = root/'oracle-code'/source.relative_to(legacy.resolve())
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            sources.append({'original': reference(source), 'frozen': reference(destination)})
    write_json(root/'oracle-code.json', sources)
    queries = {}
    with CentralStore().connection() as connection:
        def query(sql, params):
            key = hashlib.sha256(json.dumps([sql, params], default=str).encode()).hexdigest()
            if key not in queries:
                start = time.perf_counter()
                with connection.cursor() as cursor:
                    cursor.execute(sql, params)
                    columns = [column[0] for column in cursor.description]
                    frame = pd.DataFrame(cursor.fetchall(), columns=columns)
                destination = root/'queries'/(key+'.parquet')
                destination.parent.mkdir(exist_ok=True)
                frame.to_parquet(destination, index=False)
                queries[key] = {'sql': sql, 'parameters': list(params), 'ref': reference(destination),
                                'rows': len(frame), 'seconds': time.perf_counter()-start}
                write_json(root/'queries.json', queries)
            return pd.read_parquet(queries[key]['ref']['path'])

        class Cursor:
            def execute(self, sql, params=()):
                if not sql.strip().upper().startswith('SELECT'):
                    raise ValueError('oracle attempted a non-read query')
                self.frame = query(sql, params)
            def fetchall(self):
                return self.frame.to_dict('records')
        class Connection:
            def cursor(self):
                return Cursor()
        class FrozenDB:
            @contextmanager
            def get_connection(self):
                yield Connection()
        source_ref = runtime.retain_sources(query, root/'native-sources', end=end)
        write_json(root/'source-ref.json', source_ref)
        started = time.perf_counter()
        context = old.load_current_context(FrozenDB(), start_date='20150101', end_date=pd.Timestamp(end).strftime('%Y%m%d'))
        maps, frames, ledger = old.build_current_iter09_maps(context)
        rows = []
        method = 'I9A3_exdiv_reentry_margin_veto'
        for day, allocation in frames[method].iterrows():
            rebalance = max(date for date in maps[method] if date <= day)
            weights = _expand_bank_fire_asset_weights(asset_weights=allocation.to_dict(),
                bank_weights=maps[method][rebalance].to_dict(), etf_codes=old.iter08.prev.ETF_CODES)
            rows.extend({'formation_date': day, 'ts_code': code, 'target_weight': value} for code, value in weights.items())
        elapsed = time.perf_counter()-started
        pd.DataFrame(rows).to_parquet(root/'oracle-targets.parquet', index=False)
        ledger.loc[ledger.method_id.eq(method)].to_parquet(root/'oracle-decisions.parquet', index=False)
    for entry in sources:
        if file_hash(entry['original']['path']) != entry['frozen']['sha256']:
            raise ValueError('legacy source changed during comparison')
    write_json(root/'capture.json', {'source_ref': source_ref, 'end': end,
        'oracle_seconds_including_query_and_snapshot_io': elapsed, 'queries': len(queries),
        'oracle_ref': reference(root/'oracle-targets.parquet'),
        'source_files': len(sources), 'status': 'retained_current_version_engineering_oracle'})


def compare(root, end):
    started, cpu = time.perf_counter(), time.process_time()
    source_ref = json.loads((root/'source-ref.json').read_bytes())
    targets, details = runtime.generate(source_ref, end=end)
    seconds, cpu_seconds = time.perf_counter()-started, time.process_time()-cpu
    expected = pd.read_parquet(root/'oracle-targets.parquet')
    columns = ['formation_date', 'ts_code']
    targets = targets.sort_values(columns).reset_index(drop=True)
    expected = expected.sort_values(columns).reset_index(drop=True)
    targets.to_parquet(root/'native-targets.parquet', index=False)
    details['receipt'].to_parquet(root/'native-decisions.parquet', index=False)
    result = {'end': end, 'native_seconds': seconds, 'native_cpu_seconds': cpu_seconds,
              'rows': len(targets), 'dates': int(targets.formation_date.nunique()),
              'first': str(targets.formation_date.min()), 'last': str(targets.formation_date.max())}
    try:
        pd.testing.assert_frame_equal(targets, expected, check_exact=True)
        result['exact'] = True
    except AssertionError as error:
        result.update(exact=False, error=str(error))
        joined = targets.merge(expected, on=columns, how='outer', suffixes=('_native', '_oracle'), indicator=True)
        joined.loc[joined.target_weight_native.ne(joined.target_weight_oracle)].to_parquet(root/'differences.parquet', index=False)
        raise
    finally:
        write_json(root/'comparison.json', result)
    print(json.dumps(result))


def benchmark(root, end, *, closure=False, row_responses=False):
    """ABBA x3, identical retained inputs; both sides include source preparation.

    Query responses are in memory on both sides. NAS read/verification and
    capture are excluded from this machine-only comparison and named as such.
    """
    from quant_research_signal_runtime.observation import ProcessMemory
    if closure and end != json.loads((root/'benchmark-plan.json').read_bytes())['end']:
        raise ValueError('closure cutoff must equal the frozen benchmark query cutoff, not the last observed row')
    sources = json.loads((root/'oracle-code.json').read_bytes())
    for entry in sources:
        if file_hash(entry['frozen']['path']) != entry['frozen']['sha256']:
            raise ValueError('frozen oracle changed')
    # Imported plotting initialization reads this package resource even though
    # the financial path never plots.  Keep it beside its frozen owner module.
    resource_index = root/'oracle-resources.json'
    if not resource_index.exists():
        owner = next(row for row in sources if Path(row['original']['path']).name == '_plotting.py')
        original = Path(owner['original']['path']).with_name('autoscale_cb.js')
        target = Path(owner['frozen']['path']).with_name('autoscale_cb.js')
        shutil.copyfile(original, target)
        write_json(resource_index, {'original': reference(original), 'frozen': reference(target),
                                   'purpose': 'legacy package import resource; outside timed financial computation'})
    verify_ref(json.loads(resource_index.read_bytes())['frozen'], Path.cwd())
    sys.path.insert(0, str(root/'oracle-code'))
    from scripts.research.bank_fire_cashflow.smoke import bank_fire_iter09_same_risk_return_frontier_round as old
    from web_api.services.research_top1_signal_bank_fire import _expand_bank_fire_asset_weights
    query_index = json.loads((root/'queries.json').read_bytes())
    cached = {key: pd.read_parquet(verify_ref(row['ref'], Path.cwd())) for key, row in query_index.items()}
    source_ref = json.loads((root/'source-ref.json').read_bytes())
    manifest = json.loads(verify_ref(source_ref, Path.cwd()).read_bytes())
    raw = {name: pd.read_parquet(verify_ref(row['ref'], Path.cwd())) for name, row in manifest['tables'].items()}
    # The original bridge reconstructed DB rows from a DataFrame inside A's
    # clock. Match DB-shaped row materialization on both arms instead: prepare
    # records before timing, include each side's DataFrame construction.
    cached_rows = {key: frame.to_dict('records') for key, frame in cached.items()} if row_responses else None
    native_rows = {key: frame.to_dict('records') for key, frame in raw.items()} if row_responses else None
    capture = json.loads((root/'capture.json').read_bytes())
    expected = pd.read_parquet(verify_ref(capture['oracle_ref'], Path.cwd())).sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
    class Cursor:
        def execute(self, sql, params=()):
            key = hashlib.sha256(json.dumps([sql, params], default=str).encode()).hexdigest()
            self.frame = cached_rows[key] if row_responses else cached[key]
        def fetchall(self):
            return self.frame if row_responses else self.frame.to_dict('records')
    class Connection:
        def cursor(self):
            return Cursor()
    class FrozenDB:
        @contextmanager
        def get_connection(self):
            yield Connection()
    def legacy_compute():
        context = old.load_current_context(FrozenDB(), start_date='20150101', end_date=pd.Timestamp(end).strftime('%Y%m%d'))
        maps, frames, _ = old.build_current_iter09_maps(context)
        method, rows = 'I9A3_exdiv_reentry_margin_veto', []
        for day, allocation in frames[method].iterrows():
            rebalance = max(date for date in maps[method] if date <= day)
            weights = _expand_bank_fire_asset_weights(asset_weights=allocation.to_dict(),
                bank_weights=maps[method][rebalance].to_dict(), etf_codes=old.iter08.prev.ETF_CODES)
            rows.extend({'formation_date': day, 'ts_code': code, 'target_weight': value} for code, value in weights.items())
        return pd.DataFrame(rows)
    def native_compute():
        tables = ({key: pd.DataFrame(rows, columns=raw[key].columns) for key, rows in native_rows.items()}
                  if row_responses else raw)
        return signal.i9a3_targets(**runtime.prepare(tables, end=end))[0]
    if closure:
        import ast
        import cProfile
        import pstats
        measured = {}
        for arm, compute in (('A', legacy_compute), ('B', native_compute)):
            profile = cProfile.Profile()
            result = profile.runcall(compute)
            pd.testing.assert_frame_equal(result.sort_values(['formation_date', 'ts_code']).reset_index(drop=True),
                                          expected, check_exact=True)
            paths = {}
            for (filename, first, name), stats in pstats.Stats(profile).stats.items():
                path = Path(filename)
                owned = (path.is_relative_to(root/'oracle-code') if arm == 'A' else
                         any(path.is_relative_to(Path(module.__file__).parent) for module in (runtime, signal)))
                if not owned or not path.is_file() or name == '<module>':
                    continue
                row = paths.setdefault(str(path), {'ref': reference(path), 'calls': [], 'lines': set()})
                row['calls'].append({'line': first, 'function': name, 'calls': stats[1]})
                tree = ast.parse(path.read_bytes())
                nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                         and min([n.lineno, *(d.lineno for d in n.decorator_list)]) == first]
                for node in nodes:
                    row['lines'].update(range(node.lineno, node.end_lineno+1))
            for row in paths.values():
                row['executed_function_source_lines'] = len(row.pop('lines'))
                row['file_lines'] = len(Path(row['ref']['path']).read_bytes().splitlines())
            measured[arm] = {'files': paths, 'exact': True,
                'executed_function_source_lines': sum(row['executed_function_source_lines'] for row in paths.values()),
                'file_lines': sum(row['file_lines'] for row in paths.values())}
        write_json(root/'called-source-closure.json', {'arms': measured,
            'scope': 'Actually called project functions; unique source spans per file, not executed-line coverage. '
                     'Third-party, engineering harness and inactive file bodies excluded from function count; '
                     'whole-file lines also reported. No claim that legacy files were deleted.'})
        return
    plan = {'order': list('ABBA'*3), 'A': 'frozen complete deployed context/maps/expansion',
        'B': 'native minimal preparation/I9A3/expansion', 'end': end,
        'timing_boundary': 'in-memory retained query responses to complete daily targets; excludes NAS IO and comparison',
        'source_ref': source_ref, 'native_code': {module.__name__: reference(Path(module.__file__)) for module in (runtime, signal)},
        'oracle_code_ref': reference(root/'oracle-code.json'), 'rss_limit': 8*2**30}
    measurement_root = root/'row-response-ab' if row_responses else root
    if row_responses:
        plan['timing_boundary'] = ('retained DB-shaped row dictionaries to complete daily targets; '
            'includes both arms DataFrame materialization/source preparation/computation; '
            'excludes NAS IO, record preparation and comparison')
        plan['supersedes_timing_boundary_ref'] = reference(root/'benchmark-plan.json')
        measurement_root.mkdir(exist_ok=True)
    if (measurement_root/'benchmark-plan.json').exists():
        raise ValueError('benchmark already started; preserve its attempt and use an explicit new root')
    write_json(measurement_root/'benchmark-plan.json', plan)
    records, monitor = [], ProcessMemory()
    for index, arm in enumerate(plan['order']):
        stop, peaks, observation_errors = threading.Event(), [monitor.read()[0]], []
        def sample():
            while not stop.is_set():
                try:
                    peaks.append(monitor.read()[0])
                except Exception as error:
                    observation_errors.append(str(error))
                    return
                stop.wait(.025)
        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        start, cpu = time.perf_counter(), time.process_time()
        try:
            result = {'A': legacy_compute, 'B': native_compute}[arm]()
            elapsed, cpu_seconds = time.perf_counter()-start, time.process_time()-cpu
        finally:
            stop.set(); sampler.join()
        record = {'index': index, 'arm': arm, 'seconds': elapsed, 'cpu_seconds': cpu_seconds,
                  'peak_tree_rss': max(peaks), 'samples': len(peaks), 'exact': False,
                  'observation_errors': observation_errors}
        records.append(record)
        try:
            pd.testing.assert_frame_equal(result.sort_values(['formation_date', 'ts_code']).reset_index(drop=True),
                                          expected, check_exact=True)
            record['exact'] = True
            if observation_errors:
                raise ValueError('benchmark memory observation failed')
            if record['peak_tree_rss'] > plan['rss_limit']:
                raise ValueError('benchmark exceeds the authorized 8 GiB process tree')
        finally:
            write_json(measurement_root/'benchmark-results.json', records)
        print(json.dumps(record), flush=True)


def public_base(root, *, resume=False, refreeze=False):
    """Native I9A3 through the shared provider and durable five-scenario runner.

    The frozen FIRE78 execution snapshot supplies the original 2022--2025
    engineering window. This does not admit its market for November 2026.
    """
    from quant_research.adapters.storage import RunStore, read_json
    from quant_research.continuity.execution import prepare
    from quant_research.core.experiment import canonical_hash
    from quant_research.runner import account_identity, execute_account
    from quant_research_signal_runtime import fire_provider
    from quant_research_signal_runtime.observation import observe_process
    previous = Path('//FNOS/backtesting_archive/quant_research/tests/three-lane-readiness-20261111/fire/cached-a3bbbaa37')
    out = root/'public-base'
    if not (out/'providers.json').exists():
        assert not resume and not out.exists()
        out.mkdir()
        benchmark_plan, results = read_json(root/'benchmark-plan.json'), read_json(root/'benchmark-results.json')
        code = {module.__name__: file_hash(module.__file__) for module in (runtime, signal)}
        assert len(results) == 12 and all(row['exact'] and not row['observation_errors'] for row in results)
        assert code == {name: ref['sha256'] for name, ref in benchmark_plan['native_code'].items()}
        validation = {'status': 'passed', 'code_files': code, 'source_ref': benchmark_plan['source_ref'],
            'comparison_ref': reference(root/'comparison.json'), 'benchmark_ref': reference(root/'benchmark-results.json'),
            'scope': 'All 1820 daily target grids exact against frozen original deployment on these retained inputs'}
        write_json(out/'validation.json', validation)
        config = read_json(previous/'provider-input.json')
        config.pop('source_release')
        config['scope']['process_tree_rss_bytes'] = 8*2**30
        config['scope']['budget_basis'] = 'User authorized 8 GiB, serial native Base household scenarios'
        config['cohorts']['original']['deployed_base'] = {'source_ref': benchmark_plan['source_ref'],
                                                        'validation_ref': reference(out/'validation.json')}
        write_json(out/'declaration.json', config)
        frozen = fire_provider.freeze_declaration(config, workspace=Path.cwd(), destination=out/'provider')
        write_json(out/'providers.json', frozen)
        request = read_json(previous/'request.json')
        request['implementation_checks'] = False  # Base has no candidate intervention obligation.
        write_json(out/'request.json', request)
    if refreeze:
        assert resume, 'runtime-only refreeze must prove no account replay'
        config = read_json(out/'declaration.json')
        frozen = fire_provider.freeze_declaration(config, workspace=Path.cwd(), destination=out/'provider-final')
        write_json(out/'providers-final.json', frozen)
    frozen = read_json(out/('providers-final.json' if refreeze else 'providers.json'))
    request = read_json(out/'request.json')
    with observe_process() as preparation:
        prepared = prepare(frozen['providers']['original']['base'], request, Path.cwd(), role='deployed')
    write_json(out/('resume-final-prepare.json' if refreeze else 'resume-prepare.json' if resume else 'prepare.json'), preparation)
    assert preparation['peak_process_tree_rss_bytes'] <= 8*2**30 and not preparation['observation_errors']
    target = prepared['targets']
    expected = pd.read_parquet(root/'oracle-targets.parquet')
    expected = expected[expected.formation_date <= request['window']['end']].reset_index(drop=True)
    pd.testing.assert_frame_equal(target, expected, check_exact=True)
    write_json(out/'target-comparison.json', {'exact': True, 'rows': len(target),
        'scope': 'Original complete target frame including values, dtypes, row and column order; no normalization.'})
    engine, details = prepared['adapter'], prepared['details']
    if resume:
        def forbidden(*args, **kwargs):
            raise AssertionError('successful household accounts must not replay on resume')
        engine.replay = forbidden
    cache, rows = RunStore(out/'accounts'), {}
    for variant, (cost, delay, withdrawal) in fire_provider.VARIANTS.items():
        identity = account_identity(engine, target, details, cost=cost, delay=delay, withdrawal=withdrawal)
        with observe_process() as measured:
            _, result = execute_account(engine, cache, cache, canonical_hash(identity), identity, target, details,
                                         cost=cost, delay=delay, withdrawal=withdrawal)
        assert result['audit']['status'] == 'passed'
        assert measured['peak_process_tree_rss_bytes'] <= 8*2**30 and not measured['observation_errors']
        if resume:
            assert result['reused']
        rows[variant] = {'account': result, 'resources': measured}
        write_json(out/('resume-final.json' if refreeze else 'resume.json' if resume else 'accounts.json'), rows)
        print(json.dumps({'variant': variant, 'reused': result['reused'], 'seconds': measured['wall_seconds']}), flush=True)
    return {'status': 'passed', 'accounts': len(rows), 'resume': resume}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['capture', 'compare', 'benchmark', 'closure', 'public', 'resume', 'refreeze-resume'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--legacy', type=Path, default=Path('D:/git/backtesting'))
    parser.add_argument('--end', default='2026-11-13')
    parser.add_argument('--row-responses', action='store_true')
    arguments = parser.parse_args()
    if arguments.phase == 'capture':
        capture(arguments.root, arguments.legacy, arguments.end)
    elif arguments.phase == 'compare':
        compare(arguments.root, arguments.end)
    elif arguments.phase in ('public', 'resume', 'refreeze-resume'):
        print(json.dumps(public_base(arguments.root, resume=arguments.phase != 'public',
                                     refreeze=arguments.phase == 'refreeze-resume')))
    else:
        benchmark(arguments.root, arguments.end, closure=arguments.phase == 'closure',
                  row_responses=arguments.row_responses)
