"""Recompute the unfunded deployed trend scans from the pinned market inputs."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
from time import perf_counter
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_backtest_service.historical_trend_legacy import LegacyTrendCampaign, _deny_network, _module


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


def _initialize(runtime, boundary_path, output):
    global _WORKER
    from os import getpid

    boundary = _module('_frozen_trend_base_scan', boundary_path)
    scratch = output / 'scan-workers' / str(getpid())
    scratch.mkdir(parents=True, exist_ok=False)
    with _offline():
        run = boundary.load_engine(runtime)
        configuration = boundary.config_for(runtime, scratch, 'new')
    _WORKER = boundary, run, configuration, scratch / 'portfolio.json', runtime['initial_cash']


def _scan_batch(sessions):
    from etf_trend_following_v2.src.signal_pipeline.core_ops import CoreOpsMixin

    boundary, run, configuration, snapshot, initial_cash = _WORKER
    original = CoreOpsMixin.scan_signals
    rows = []
    for day in sessions:
        scans = {}

        def capture(self, as_of_date):
            require(str(as_of_date) == day, 'native scanner requested a mismatched as-of date', day=day)
            result = original(self, as_of_date)
            key = boundary.signature(self.strategy_generator)
            require(key not in scans or scans[key] == result, 'native scanner is inconsistent within day', day=day)
            scans[key] = result
            return result

        write_json(snapshot, boundary.flat_portfolio(day, initial_cash))
        with _offline(), patch.object(CoreOpsMixin, 'scan_signals', capture):
            boundary.normalize(run(config_path=str(configuration), as_of_date=day, portfolio_snapshot=str(snapshot),
                                   dry_run=True, strategy_id=boundary.STRATEGY))
        require(scans, 'native decision did not request a scan', day=day)
        rows.append({'formation_date': day, 'scans_json': json.dumps(scans, sort_keys=True)})
    return rows


def _write_full_batch(path, rows):
    temp = path.with_suffix('.pending')
    pd.DataFrame(rows).to_parquet(temp, index=False)
    temp.replace(path)


def _compute(runtime, boundary_path, out, scratch, days, workers, binding):
    batches = [days[start:start + 12] for start in range(0, len(days), 12)]
    inputs = out / 'scans-frozen-inputs.json'
    if inputs.exists():
        require(read_json(inputs) == binding, 'unfunded scan restore has different frozen inputs')
    else:
        write_json(inputs, binding)
    if workers == 1:
        _initialize(runtime, boundary_path, scratch)
        for batch in batches:
            destination = out / f'raw-scans-{batch[0]}.parquet'
            if not destination.exists():
                _write_full_batch(destination, _scan_batch(batch))
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=_initialize,
                                 initargs=(runtime, boundary_path, scratch)) as pool:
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
    require(document['runner'] == 'historical' and document['definition_sha256'] == _DEFINITION
            and document['execution']['cohort'] == 'continuous', 'expected exact T43 continuous plan')
    execution = document['execution']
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
    parser.add_argument('--probe', action='store_true', help='Time three representative native scans without funding')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    scratch = (args.scratch or output).resolve()
    begin = perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    execution, protocol, runtime, boundary_path, dates = _resolve_source(args.plan, scratch)
    staged = perf_counter()
    if args.probe:
        dates = [dates[0], dates[len(dates) // 2], dates[-1]]
    binding = {'schema': 'trend_unfunded_native_scan_inputs_v1', 'definition_sha256': _DEFINITION,
               'runtime_ref': protocol['runtime_ref'], 'boundary_ref': protocol['stateful_boundary_ref'],
               'code_ref': _ref(Path(__file__)), 'formation_dates': dates, 'initial_cash_for_scan_snapshot': 100000.}
    assert not (output / 'fresh-scan-descriptor.json').exists()
    fresh = _compute(runtime, boundary_path, output, scratch, dates, args.workers, binding)
    scan_path = output / 'new-scans.parquet'
    _write_full_batch(scan_path, fresh.to_dict('records'))
    scan = _ref(scan_path)
    pd.testing.assert_frame_equal(fresh, pd.read_parquet(scan_path), check_exact=True)
    computed = perf_counter()
    comparison = _opening_archive_comparison(execution, protocol, fresh, dates)
    comparison.update({'before_comparison_sha256': scan['sha256'], 'started_at': started,
                       'finished_at': datetime.now(timezone.utc).isoformat(), 'workers': args.workers,
                       'source_staging_seconds': staged - begin,
                       'new_scan_seconds': computed - staged, 'financial_accounts_computed': 0})
    comparison_path = output / 'fresh-comparison.json'
    write_json(comparison_path, comparison)
    if args.probe:
        print(json.dumps(comparison), flush=True)
        return
    require(not comparison['differing_dates'], 'fresh native scan content differs from frozen comparator')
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
