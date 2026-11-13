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


def benchmark(root, end):
    """ABBA x3, identical retained inputs; both sides include source preparation.

    Query responses are in memory on both sides. NAS read/verification and
    capture are excluded from this machine-only comparison and named as such.
    """
    from quant_research_signal_runtime.observation import ProcessMemory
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
    capture = json.loads((root/'capture.json').read_bytes())
    expected = pd.read_parquet(verify_ref(capture['oracle_ref'], Path.cwd())).sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
    class Cursor:
        def execute(self, sql, params=()):
            key = hashlib.sha256(json.dumps([sql, params], default=str).encode()).hexdigest()
            self.frame = cached[key]
        def fetchall(self):
            return self.frame.to_dict('records')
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
        return signal.i9a3_targets(**runtime.prepare(raw, end=end))[0]
    plan = {'order': list('ABBA'*3), 'A': 'frozen complete deployed context/maps/expansion',
        'B': 'native minimal preparation/I9A3/expansion', 'end': end,
        'timing_boundary': 'in-memory retained query responses to complete daily targets; excludes NAS IO and comparison',
        'source_ref': source_ref, 'native_code': {module.__name__: reference(Path(module.__file__)) for module in (runtime, signal)},
        'oracle_code_ref': reference(root/'oracle-code.json'), 'rss_limit': 8*2**30}
    if (root/'benchmark-plan.json').exists():
        raise ValueError('benchmark already started; preserve its attempt and use an explicit new root')
    write_json(root/'benchmark-plan.json', plan)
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
            write_json(root/'benchmark-results.json', records)
        print(json.dumps(record), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['capture', 'compare', 'benchmark'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--legacy', type=Path, default=Path('D:/git/backtesting'))
    parser.add_argument('--end', default='2026-11-13')
    arguments = parser.parse_args()
    if arguments.phase == 'capture':
        capture(arguments.root, arguments.legacy, arguments.end)
    elif arguments.phase == 'compare':
        compare(arguments.root, arguments.end)
    else:
        benchmark(arguments.root, arguments.end)
