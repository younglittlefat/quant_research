"""Bounded read-only timing of the 2020 TREND62-CONFLICT-PRICE service preparation."""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from functools import wraps
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter, process_time
from unittest.mock import patch


SCRIPT = Path(__file__).resolve()
CELL = ('TREND62-CONFLICT-PRICE', 'cash_start_2020')


def write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=False)
        stream.write('\n')


def assert_only_cell(row):
    if (row['item_id'], row['cohort']) != CELL or row['state'] != 'descriptor_ready':
        raise ValueError('Only the frozen original 2020 TREND62-CONFLICT-PRICE cell is admitted')


class Observations:
    def __init__(self):
        self.spans = defaultdict(list)
        self.paths = defaultdict(list)

    @contextmanager
    def span(self, name, path=None):
        start = perf_counter()
        try:
            yield
        finally:
            end = perf_counter() - start
            self.spans[name].append(end)
            if path is not None:
                self.paths[name].append((str(path), end))

    def wrap(self, original, name, *, path_arg=False):
        @wraps(original)
        def measured(*args, **kwargs):
            target = args[0] if path_arg and args and isinstance(args[0], (str, Path)) else None
            with self.span(name, target):
                return original(*args, **kwargs)
        return measured

    def timing(self):
        top = {}
        for name, calls in self.paths.items():
            waiting, counts = Counter(), Counter()
            for path, elapsed in calls:
                waiting[path] += elapsed
                counts[path] += 1
            top[name] = {'distinct_paths': len(counts), 'repeated_reads': len(calls) - len(counts),
                         'highest_wall_paths': [{ 'path': path, 'reads': counts[path], 'total_seconds': duration,
                             'nas': path.startswith(('\\\\', '//'))} for path, duration in waiting.most_common(12)]}
        return {'observations': {phase: {'calls': len(parts), 'seconds': sum(parts)}
                                 for phase, parts in self.spans.items()}, 'paths': top}


def child(row, arm, attempt, cpu, *, formal=False):
    import pandas as pd
    from quant_research.adapters import central, storage
    from quant_research.continuity import contracts
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service import historical_replay as historical
    from quant_research_backtest_service import historical_replay_trend as trend
    from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
    from quant_research_backtest_service.child import isolated_profile
    from quant_research_backtest_service.worker import runtime_build_sha256
    from service_performance import _place

    assert_only_cell(row)
    if any(k.startswith(('MYSQL_', 'QR_BACKTEST_READ_', 'TUSHARE')) for k in os.environ):
        raise RuntimeError('Benchmark child inherited credentials')
    placement = _place(cpu)
    if row['environment'] != contracts.environment_identity():
        raise ValueError('Original process environment differs')
    records = Observations()
    real_hash = storage.file_hash
    ids, unique_ids = {}, set()
    build = runtime_build_sha256() if formal else None
    started, begin, cpu_begin = datetime.now(timezone.utc), perf_counter(), process_time()
    with ExitStack() as stack:
        stack.enter_context(isolated_profile(attempt))
        if not formal:
            hash_read = records.wrap(real_hash, 'verified_file_hash', path_arg=True)
            for module in tuple(sys.modules.values()):
                if (module is not None and getattr(module, '__name__', '').startswith('quant_research')
                        and getattr(module, 'file_hash', None) is real_hash):
                    stack.enter_context(patch.object(module, 'file_hash', hash_read))
            stack.enter_context(patch.object(pd, 'read_parquet', records.wrap(pd.read_parquet, 'parquet_read', path_arg=True)))
            stack.enter_context(patch.object(central, 'resolve_evidence', records.wrap(central.resolve_evidence, 'resolve_evidence')))
            stack.enter_context(patch.object(trend.FrozenTrend, '__init__', records.wrap(trend.FrozenTrend.__init__, 'frozen_trend_source_init')))
            stack.enter_context(patch.object(trend.FrozenTrend, '_base', records.wrap(trend.FrozenTrend._base, 'native_base_prepare')))
            stack.enter_context(patch.object(trend.FrozenTrend, '_weights', records.wrap(trend.FrozenTrend._weights, 'weight_adapter_prepare')))
            stack.enter_context(patch.object(historical.runner, 'account_identity', records.wrap(historical.runner.account_identity, 'full_original_account_identity')))
            stack.enter_context(patch.object(trend, 'verify_provider', records.wrap(trend.verify_provider, 'verify_provider')))
        stack.enter_context(historical_catalog_scope(row['execution']))
        if formal:
            from quant_research_backtest_service.historical_replay_catalog import current_read_only_catalog

            catalog = current_read_only_catalog()
            if catalog is None:
                raise ValueError('Formal arm requires the admitted read-only catalog')
            if arm == 'A':
                class SerialCatalog:
                    resolve = staticmethod(catalog.resolve)
                    resolve_many = staticmethod(catalog.resolve_many)

                central._EVIDENCE_READ.get()['store'] = SerialCatalog()
        with records.span('accounts_load'):
            accounts = historical._Accounts(row['execution'], attempt)
        alias_checks = []
        for name, original in accounts.gold.items():
            if original['account_id'] in unique_ids:
                alias_checks.append(name)
                continue
            with records.span('service_unique_by_name'):
                _, _, _, _, identity = accounts.by_name(name)
                ids[name] = canonical_hash(identity)
            unique_ids.add(original['account_id'])
        for name in alias_checks:
            with records.span('additional_full_alias_by_name'):
                _, _, _, _, identity = accounts.by_name(name)
                ids[name] = canonical_hash(identity)
    wall, cpu_seconds, ended = perf_counter() - begin, process_time() - cpu_begin, datetime.now(timezone.utc)
    if formal and runtime_build_sha256() != build:
        raise ValueError('Formal benchmark source changed during the arm')
    return {'arm': arm, 'started_at_utc': started.isoformat(), 'ended_at_utc': ended.isoformat(), 'source_build_sha256': build,
            'wall_seconds': wall, 'cpu_seconds': cpu_seconds, 'placement': placement,
            'distinct_original_accounts': len(unique_ids), 'verified_role_ni': ids, 'financial_replays': 0,
            'service_preparation_scope': 'unique original accounts in original service order, followed by every logical alias',
            **records.timing()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('descriptor', type=Path)
    parser.add_argument('release', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cpu', type=int, required=True)
    parser.add_argument('--order', choices=('A', 'ABBA'), default='A')
    parser.add_argument('--formal-src', type=Path, help='Compare the implemented operation-scoped resolver without function patches')
    parser.add_argument('--child', choices=('A', 'B'))
    args = parser.parse_args()
    if args.formal_src is None and (args.order == 'ABBA' or args.child == 'B'):
        parser.error('ABBA requires --formal-src')
    raw = args.descriptor.read_bytes()
    row = json.loads(raw)
    assert_only_cell(row)
    if args.child:
        print(json.dumps(child(row, args.child, args.output, args.cpu, formal=args.formal_src is not None),
                         sort_keys=True, ensure_ascii=False))
        return
    from quant_research.core.nas_paths import resolved_nas_unc
    from quant_research_backtest_service.child import _environment

    release = args.release.resolve(strict=True)
    src = args.formal_src.resolve(strict=True) if args.formal_src is not None else release / 'src'
    metadata = json.loads((release / 'installation.json').read_bytes())
    if metadata['environment'] != 'engineering' or resolved_nas_unc(args.output) is None or 'tests' not in args.output.parts:
        raise ValueError('Use a read-only engineering service release and a fresh NAS tests folder')
    args.output.mkdir(exist_ok=False)
    original_env = row['execution']['process_environment']
    env = _environment(original_env, False, src)
    timings = []
    for trial, arm in enumerate(args.order, 1):
        log = args.output / f'{trial}-{arm}.stderr.log'
        spot = args.output / f'{trial}-{arm}'
        spot.mkdir(exist_ok=False)
        command = [sys.executable, '-s', '-B', str(SCRIPT), str(args.descriptor), str(args.release), str(spot),
                   '--cpu', str(args.cpu), '--child', arm]
        if args.formal_src is not None:
            command.extend(('--formal-src', str(src)))
        with log.open('xb') as errors:
            result = subprocess.run(command, cwd=src, env=env, stdout=subprocess.PIPE, stderr=errors,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)
        if result.returncode:
            raise RuntimeError(f'Credential-free preparation child failed. See {log}')
        record = json.loads(result.stdout)
        if timings and record['verified_role_ni'] != timings[0]['verified_role_ni']:
            raise ValueError('Read-only trial differs on one or more full role NIs')
        if timings and record['source_build_sha256'] != timings[0]['source_build_sha256']:
            raise ValueError('Working service source changed between A/B arms')
        timings.append(record)
        write(spot / 'timing.json', record)
    def service_time(record):
        return sum(record['observations'][key]['seconds'] for key in ('accounts_load', 'service_unique_by_name'))

    median_seconds = {arm: median(service_time(rec) for rec in timings if rec['arm'] == arm) for arm in set(args.order)}
    result = {'schema': 'qr-historical-trend-read-only-preparation-v1', 'cell': list(CELL), 'order': args.order,
              'descriptor_sha256': sha256(raw).hexdigest(),
              'build_sha256': timings[0]['source_build_sha256'] if args.formal_src is not None else metadata['build_sha256'],
              'comparison': ('production resolver versus original owner-thread loop' if args.formal_src is not None
                             else 'installed release serial preparation probe'),
              'process_environment': original_env, 'os_nas_cache_policy': 'Normal OS/NAS caches retained, fresh Python process in each arm',
              'timings': timings, 'service_preparation_median_seconds': median_seconds,
              'funded_replays': 0, 'account_audits_invoked': 0, 'same_full_role_ni': True}
    path = args.output / 'summary.json'
    write(path, result)
    print(json.dumps({'summary': str(path), 'sha256': sha256(path.read_bytes()).hexdigest(), 'medians': median_seconds}))


if __name__ == '__main__':
    main()
