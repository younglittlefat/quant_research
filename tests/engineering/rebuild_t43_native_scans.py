"""Recompute the unfunded deployed trend scans from the pinned market inputs."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import socket
import sys
from time import perf_counter, process_time
from unittest.mock import patch

import pandas as pd

from quant_research.adapters import placement
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_backtest_service.historical_trend_legacy import LegacyTrendCampaign, _deny_network, _module
from quant_research_signal_runtime.observation import observe_process
from quant_research_signal_runtime.trend_native_scans import prepare_native_scanner, scan_code_identity


_DEFINITION = '4790ed9cd73f2aa59c750129e279cc79d2cd1c921787ef909ce8ad870199f6cd'
_WORKER = None


def _ref(path):
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


@contextmanager
def _offline():
    with (patch.object(socket.socket, 'connect', _deny_network),
          patch.object(socket.socket, 'connect_ex', _deny_network),
          patch.object(socket, 'create_connection', _deny_network)):
        yield


def _initialize(runtime, boundary_path, output, method):
    global _WORKER
    measure = placement.apply()
    started = perf_counter()
    cpu = process_time()
    boundary = _module('_frozen_trend_base_scan', boundary_path)
    scratch = output / 'scan-workers' / str(os.getpid())
    scratch.mkdir(parents=True, exist_ok=False)
    with _offline():
        run = boundary.load_engine(runtime)
        configuration = boundary.config_for(runtime, scratch, 'new')
        scanner = prepare_native_scanner(runtime, configuration, boundary.signature) if method == 'direct' else None
        require(method != 'direct' or scanner is not None, 'direct trend scanner is not compatible')
    write_json(scratch / 'initialization.json', {'placement': measure, 'method': method,
             'seconds': perf_counter() - started, 'cpu_seconds': process_time() - cpu,
             'prepared_symbol_count': len(scanner.frames) if scanner is not None else None,
             'terminal_macd': scanner.terminal_macd if scanner is not None else False})
    _WORKER = boundary, run, configuration, scratch / 'portfolio.json', runtime['initial_cash'], scanner


def _scan_batch(sessions):
    from etf_trend_following_v2.src.signal_pipeline.core_ops import CoreOpsMixin

    boundary, run, configuration, snapshot, initial_cash, scanner = _WORKER
    original = CoreOpsMixin.scan_signals
    rows = []
    started = perf_counter()
    cpu = process_time()
    for day in sessions:
        scans = {}

        def capture(self, as_of_date):
            require(str(as_of_date) == day, 'native scanner requested a mismatched as-of date', day=day)
            result = original(self, as_of_date)
            key = boundary.signature(self.strategy_generator)
            require(key not in scans or scans[key] == result, 'native scanner is inconsistent within day', day=day)
            scans[key] = result
            return result

        with _offline():
            if scanner is not None:
                scans = scanner.scan(day)
            else:
                write_json(snapshot, boundary.flat_portfolio(day, initial_cash))
                with patch.object(CoreOpsMixin, 'scan_signals', capture):
                    boundary.normalize(run(config_path=str(configuration), as_of_date=day,
                                           portfolio_snapshot=str(snapshot), dry_run=True, strategy_id=boundary.STRATEGY))
        require(scans, 'native decision did not request a scan', day=day)
        rows.append({'formation_date': day, 'scans_json': json.dumps(scans, sort_keys=True)})
    write_json(snapshot.with_name(f'scans-{sessions[0]}.json'),
               {'pid': os.getpid(), 'formation_dates': len(sessions), 'seconds': perf_counter() - started,
                'cpu_seconds': process_time() - cpu})
    return rows


def _write_full_batch(path, rows):
    temp = path.with_suffix('.pending')
    pd.DataFrame(rows).to_parquet(temp, index=False)
    temp.replace(path)


def _compute(runtime, boundary_path, out, scratch, days, workers, binding, method):
    batches = [days[start:start + 12] for start in range(0, len(days), 12)]
    inputs = out / 'scans-frozen-inputs.json'
    if inputs.exists():
        require(read_json(inputs) == binding, 'unfunded scan restore has different frozen inputs')
    else:
        write_json(inputs, binding)
    if workers == 1:
        _initialize(runtime, boundary_path, scratch, method)
        for batch in batches:
            destination = out / f'raw-scans-{batch[0]}.parquet'
            if not destination.exists():
                _write_full_batch(destination, _scan_batch(batch))
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=_initialize,
                                 initargs=(runtime, boundary_path, scratch, method)) as pool:
            pending = {pool.submit(_scan_batch, batch): batch for batch in batches
                       if not (out / f'raw-scans-{batch[0]}.parquet').exists()}
            for index, item in enumerate(as_completed(pending), 1):
                batch = pending[item]
                _write_full_batch(out / f'raw-scans-{batch[0]}.parquet', item.result())
                print(json.dumps({'finished_batches': len(batches) - len(pending) + index,
                                  'batches': len(batches), 'batch_end': batch[-1]}), flush=True)
    rows = pd.concat([pd.read_parquet(out / f'raw-scans-{batch[0]}.parquet') for batch in batches], ignore_index=True)
    require(rows.formation_date.tolist() == days, 'fresh scan date coverage differs from its frozen calendar')
    return rows


def _resolve_source(plan_path, out):
    document = read_json(plan_path)
    execution = document['execution']
    require(document['runner'] in ('historical', 't43_reconstruction') and document['definition_sha256'] == _DEFINITION
            and execution['cohort'] == 'continuous' and execution.get('t43_opening_policy', 'original') == 'original',
            'expected exact T43 continuous plan')
    with historical_catalog_scope(execution):
        archive = LegacyTrendCampaign(None, None, None, execution['workspace'], out / 'attempt' / 'replay.json')
        plan = archive.document(execution['plan_ref'])
        archive.cohort = 'continuous'
        provider = plan['delivery_contract']['base_provider']
        archive.catalog = archive.document(provider['config']['catalog_ref'])
        archive.protocol = archive.document(archive.catalog['base_protocol_ref'])
        require(provider['strategy_id'] == 'trend_current_default_family_mix'
                and archive.protocol['cohorts']['continuous'] == plan['delivery_contract']['sessions']
                and archive.protocol['initial_cash'] == plan['initial_cash'] == 100000.,
                'T43 authoritative deployed source or account contract differs')
        runtime, _, _, _, sessions = archive._runtime(include_archived_scans=False)
        boundary_path = archive.resolve(archive.protocol['stateful_boundary_ref'])
    return execution, archive.protocol, runtime, boundary_path, sessions[:-1]


def _opening_archive_comparison(execution, protocol, fresh, dates):
    with historical_catalog_scope(execution):
        archive = LegacyTrendCampaign(None, None, None, execution['workspace'], '.')
        original = pd.read_parquet(archive.resolve(protocol['scans_ref']))
    original = original[original.formation_date.isin(dates)].reset_index(drop=True)
    require(original.formation_date.tolist() == dates and original.columns.equals(fresh.columns)
            and original.dtypes.equals(fresh.dtypes), 'fresh scan table schema or session ordering differs')
    differences = fresh.formation_date[fresh.scans_json != original.scans_json].tolist()
    return {'source_scan_ref': protocol['scans_ref'], 'compared_dates': len(dates),
            'exact_scan_json_dates': len(dates) - len(differences), 'differing_dates': differences}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--scratch', type=Path, help='Local staging for the byte-verified market and native code')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--scan-method', choices=('original', 'direct'), default='direct')
    parser.add_argument('--dates', type=Path, help='Frozen formation date subset as a JSON list')
    parser.add_argument('--probe', action='store_true', help='Time three representative native scans without funding')
    args = parser.parse_args()
    require(1 <= args.workers <= min(8, placement.performance_cores()), 'invalid native scan worker count')
    parent_placement = placement.apply()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    scratch = (args.scratch or output).resolve()
    begin = perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    execution, protocol, runtime, boundary_path, dates = _resolve_source(args.plan, scratch)
    staged = perf_counter()
    require(not (args.probe and args.dates), 'choose either a probe or a frozen date subset')
    if args.dates:
        dates_spec = read_json(args.dates)
        require(dates_spec and dates_spec == sorted(set(dates_spec)) and set(dates_spec) <= set(dates),
                'date subset must contain increasing unique dates from the frozen calendar')
        dates = dates_spec
    elif args.probe:
        dates = [dates[0], dates[len(dates) // 2], dates[-1]]
    binding = {'schema': 'trend_unfunded_native_scan_inputs_v1', 'definition_sha256': _DEFINITION,
               'plan_ref': _ref(args.plan), 'date_subset_ref': _ref(args.dates) if args.dates else None,
               'runtime_ref': protocol['runtime_ref'], 'boundary_ref': protocol['stateful_boundary_ref'],
               'code_ref': _ref(Path(__file__)), 'formation_dates': dates, 'initial_cash_for_scan_snapshot': 100000.,
               'scan_method': args.scan_method, 'scan_code': scan_code_identity() if args.scan_method == 'direct' else None}
    assert not (output / 'fresh-scan-descriptor.json').exists()
    resumed_batches = len(list(output.glob('raw-scans-*.parquet')))
    with observe_process(output=output / 'scan-process-clock.json') as observations:
        fresh = _compute(runtime, boundary_path, output, scratch, dates, args.workers, binding, args.scan_method)
        scan_path = output / 'new-scans.parquet'
        _write_full_batch(scan_path, fresh.to_dict('records'))
        scan = _ref(scan_path)
        pd.testing.assert_frame_equal(fresh, pd.read_parquet(scan_path), check_exact=True)
    computed = perf_counter()
    comparison = _opening_archive_comparison(execution, protocol, fresh, dates)
    worker_root = scratch / 'scan-workers'
    batches = [read_json(path) for path in worker_root.glob('*/scans-*.json')]
    initializations = [read_json(path) for path in worker_root.glob('*/initialization.json')]
    packets = [json.loads(payload) for payload in fresh.scans_json]
    comparison.update({'before_comparison_sha256': scan['sha256'], 'started_at': started,
                       'finished_at': datetime.now(timezone.utc).isoformat(), 'workers': args.workers,
                       'source_staging_seconds': staged - begin,
                       'new_scan_seconds': computed - staged, 'financial_accounts_computed': 0,
                       'resumed_batches': resumed_batches,
                       'elapsed_before_report_seconds': perf_counter() - begin, 'scan_method': args.scan_method,
                       'component_packets': sum(len(packet) for packet in packets),
                       'symbol_signals': sum(len(signals) for packet in packets for signals in packet.values()),
                       'worker_initializations': initializations, 'worker_batches': batches,
                       'worker_scan_cpu_seconds': sum(batch['cpu_seconds'] for batch in batches),
                       'worker_initialization_cpu_seconds': sum(row['cpu_seconds'] for row in initializations),
                       'parent_placement': parent_placement, 'observation': observations,
                       'python': sys.executable, 'python_version': sys.version, 'pandas_version': pd.__version__,
                       'host': platform.node(), 'threads': {name: os.environ.get(name) for name in
                       ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMEXPR_NUM_THREADS')}})
    comparison_path = output / 'fresh-comparison.json'
    write_json(comparison_path, comparison)
    require(not comparison['differing_dates'], 'fresh native scan content differs from frozen comparator')
    if args.probe or args.dates:
        print(json.dumps(_ref(comparison_path)), flush=True)
        return
    identity_path = output / 'new-scans-identity.json'
    write_json(identity_path, {'runtime_sha256': protocol['runtime_ref']['sha256'], 'dates': len(dates),
                               'sha256': scan['sha256'], 'purpose': 'fresh portfolio-independent native scans'})
    descriptor = output / 'fresh-scan-descriptor.json'
    write_json(descriptor, {'schema': 'trend_fresh_native_scans_v1', 'runtime_ref': protocol['runtime_ref'],
                            'scan_ref': scan, 'scan_identity_ref': _ref(identity_path),
                            'comparison_ref': _ref(comparison_path)})
    print(json.dumps(_ref(descriptor)), flush=True)


if __name__ == '__main__':
    main()
