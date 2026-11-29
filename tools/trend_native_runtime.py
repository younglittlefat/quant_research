"""Offline process boundary for the pinned deployed trend function.

Only portfolio-independent native scans are memoized. Every account decision
still invokes the actual function using its own cash, shares and entry costs.
"""
import argparse
import copy
from contextlib import contextmanager
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, is_dataclass
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch
import zipfile

import numpy as np
import pandas as pd
from quant_research.lanes.capital import initial_cash_for
from quant_research_signal_runtime.trend_native_scans import offline_scan, prepare_native_scanner, scan_code_identity

STRATEGY = 'trend_current_default_family_mix'
SUPPORT = ['common/daily_signal_execution_policy.py', 'common/execution_price_provider.py',
           'common/market_data_provider.py', 'common/text_io.py']


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(normalize(value), ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normalize(value):
    if is_dataclass(value):
        return normalize(asdict(value))
    if isinstance(value, pd.DataFrame):
        return normalize(value.to_dict('records'))
    if isinstance(value, dict):
        return {str(k): normalize(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [normalize(v) for v in value]
    if isinstance(value, np.generic):
        return normalize(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def extract_verified(archive, destination, names=None):
    destination = Path(destination).resolve()
    with zipfile.ZipFile(archive) as z:
        for name in names or z.namelist():
            if name.endswith('/'):
                continue
            target = (destination/name).resolve()
            assert target.is_relative_to(destination)
            data = z.read(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                assert target.read_bytes() == data, 'staged input changed'
            else:
                target.write_bytes(data)


def stage(root, recovery, admission):
    """Materialize only frozen bytes and an explicit new-source CSV projection."""
    from quant_research.adapters.central import CentralStore
    root, recovery = Path(root), Path(recovery)
    store = CentralStore()
    with zipfile.ZipFile(recovery/'frozen_inputs.zip') as z:
        old_identity = json.loads(z.read('inputs/signal_scan_identity.json'))
        config = json.loads(z.read('inputs/effective_config.original.json'))
        name = next(n for n in z.namelist() if n.startswith('inputs/signal_scans/') and n.endswith('.parquet'))
        (root/'old-scans.parquet').write_bytes(z.read(name))
    parent_hash = next(v for k, v in old_identity['inputs'].items() if k.endswith('repository_source.zip'))
    parent = store.resolve(parent_hash)
    with zipfile.ZipFile(recovery/'repository_source.zip') as current, zipfile.ZipFile(parent) as previous:
        support = SUPPORT+[n for n in previous.namelist() if not n.endswith('/') and
            ((n.startswith('backtesting/') and not n.startswith('backtesting/test/')) or n.startswith('strategies/'))]
        assert all(current.read(n) == previous.read(n) for n in support), 'production support differs from original Base'
    extract_verified(parent, root/'support', support)
    engine = recovery/'legacy_engine.zip'
    assert digest(engine) == next(v for k, v in old_identity['inputs'].items() if k.endswith('legacy_engine.zip'))
    old_market = store.resolve(old_identity['inputs']['repaired_market_input.zip'])
    extract_verified(old_market, root/'old-market')
    source = read(admission)
    quotes = pd.read_parquet(source['data_refs']['quotes']['path'])
    assert digest(source['data_refs']['quotes']['path']) == source['data_refs']['quotes']['sha256']
    quotes = quotes[quotes.source_admitted].copy()
    for symbol, frame in quotes.groupby('ts_code'):
        csv = frame.sort_values('trade_date').copy()
        csv['trade_date'] = csv.trade_date.dt.strftime('%Y%m%d')
        csv['volume'], csv['amount'] = csv.volume_shares, csv.amount_cny
        for column in ['open', 'high', 'low', 'close']:
            csv['adj_'+column] = csv[column]*csv.adj_factor
        path = root/'new-market/etf'/f'{symbol}.csv'
        path.parent.mkdir(parents=True, exist_ok=True)
        csv.to_csv(path, index=False, encoding='utf-8')
    pool = recovery/'compatible_pool.csv'
    assert set(pd.read_csv(pool).ts_code) <= set(source['ready_symbols'])
    dates = pd.read_parquet(recovery/'normal-daily_account.parquet').trade_date.astype(str).tolist()
    write(root/'configuration.json', config)
    runtime = {'engine': str(engine.resolve()), 'engine_sha256': digest(engine),
        'support': str((root/'support').resolve()),
        'support_identity': {n: digest(root/'support'/n) for n in support},
        'pool': str(pool.resolve()), 'pool_sha256': digest(pool),
        'configuration': str((root/'configuration.json').resolve()),
        'configuration_sha256': digest(root/'configuration.json'),
        'sources': source['data_refs'], 'admission_sha256': digest(admission), 'dates': dates,
        'new_market_identity': {p.name: digest(p) for p in sorted((root/'new-market/etf').glob('*.csv'))},
        'old_market_sha256': digest(old_market), 'old_scans_sha256': digest(root/'old-scans.parquet'),
        'scan_code_sha256': digest(__file__), 'scan_implementation': scan_code_identity(), 'root': str(root.resolve()),
        'information_boundary': 'Current revision historical series; end-of-day prefix; no historical first-release certification.'}
    write(root/'runtime.json', runtime)
    return runtime


def load_engine(runtime):
    assert digest(runtime['engine']) == runtime['engine_sha256']
    for name, expected in runtime['support_identity'].items():
        assert digest(Path(runtime['support'])/name) == expected
    for key in ['pool', 'configuration']:
        assert digest(runtime[key]) == runtime[key+'_sha256']
    os.environ['BT_DAILY_SIGNAL_STATE_MYSQL_READ'] = '0'
    os.environ['BT_DAILY_SIGNAL_STATE_MYSQL_SYNC'] = '0'
    sys.path[:0] = [runtime['support'], runtime['engine']]
    # Warnings about pre-listing empty data are expected; errors must fail.
    logging.disable(logging.WARNING)
    class FailOnError(logging.Handler):
        def emit(self, record):
            raise RuntimeError('Native production error in '+record.name)
    logging.getLogger().addHandler(FailOnError(logging.ERROR))
    import backtesting.backtesting as bt
    bt._tqdm = lambda iterable, **kwargs: iterable
    from etf_trend_following_v2.src.signal_pipeline import run_daily_signal
    return run_daily_signal


def config_for(runtime, scratch, vintage):
    config = read(runtime['configuration'])
    config['env'] = {'root_dir': str(scratch), 'data_dir': str(Path(runtime['root'])/(vintage+'-market'))}
    config['universe']['pool_file'] = runtime['pool']
    write(scratch/'config.json', config)
    return scratch/'config.json'


def signature(generator):
    parameters = {k: v for k, v in vars(generator).items() if not isinstance(v, type)}
    return json.dumps([type(generator).__module__, type(generator).__name__, parameters], sort_keys=True, default=str)


def flat_portfolio(day,initial_cash=None):
    capital=initial_cash_for('trend_following',initial_cash)
    return {'as_of_date': day, 'cash': capital, 'total_value': capital, 'holdings': {},
        'cluster_assignments': {}, 'metadata': {'initial_capital': capital,
        'cash_source': 'trade_history_ledger', 'ledger_scope': STRATEGY}}


_WORKER = None


def initialize_worker(runtime):
    global _WORKER
    root = Path(runtime['root'])
    scratch = root/'scan-workers'/str(os.getpid())
    initial_cash_for('trend_following', runtime.get('initial_cash'))
    with offline_scan():
        run = load_engine(runtime)
        config = config_for(runtime, scratch, 'new')
        scanner = prepare_native_scanner(runtime, config, signature)
    _WORKER = (runtime, scratch, run, config, scanner)


def scan_day(day):
    runtime, scratch, run, config, scanner = _WORKER
    with offline_scan():
        scans = scanner.scan(day) if scanner is not None else _original_scans(day, runtime, scratch, run, config)
    assert scans, 'native decision requested no scans'
    write(Path(runtime['root'])/'scan-packets'/(day+'.json'), {'formation_date': day, 'scans': scans})
    return day


def _original_scans(day, runtime, scratch, run, config):
    from etf_trend_following_v2.src.signal_pipeline.core_ops import CoreOpsMixin
    scans = {}
    original = CoreOpsMixin.scan_signals
    def capture(self, as_of_date):
        result = original(self, as_of_date)
        key = signature(self.strategy_generator)
        assert key not in scans or scans[key] == result
        scans[key] = result
        return result
    write(scratch/'portfolio.json', flat_portfolio(day,runtime.get('initial_cash')))
    with patch.object(CoreOpsMixin, 'scan_signals', capture):
        normalize(run(config_path=str(config), as_of_date=day, portfolio_snapshot=str(scratch/'portfolio.json'),
                      dry_run=True, strategy_id=STRATEGY))
    return scans


def build_scans(runtime, workers=4):
    root = Path(runtime['root'])
    assert digest(__file__) == runtime['scan_code_sha256']
    for name, expected in runtime['new_market_identity'].items():
        assert digest(root/'new-market/etf'/name) == expected
    implementation = scan_code_identity()
    assert runtime.get('scan_implementation', implementation) == implementation
    identity = {'runtime_sha256': digest(root/'runtime.json'), 'purpose': 'new native portfolio-independent scans',
                'scan_code': implementation}
    marker = root/'scan-packets/identity.json'
    if marker.exists():
        assert read(marker) == identity
    else:
        write(marker, identity)
    days = runtime['dates'][:-1]
    pending = [d for d in days if not (root/'scan-packets'/(d+'.json')).exists()]
    start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker, initargs=(runtime,)) as executor:
        futures = [executor.submit(scan_day, d) for d in pending]
        for i, future in enumerate(as_completed(futures), 1):
            day = future.result()
            if i % 25 == 0 or i == len(pending):
                print(json.dumps({'phase': 'fresh_native_scans', 'completed': len(days)-len(pending)+i,
                    'total': len(days), 'last_date': day, 'seconds': time.perf_counter()-start}), flush=True)
    rows = [read(root/'scan-packets'/(d+'.json')) for d in days]
    pd.DataFrame([{'formation_date': r['formation_date'], 'scans_json': json.dumps(r['scans'], sort_keys=True)}
                  for r in rows]).to_parquet(root/'new-scans.parquet', index=False)
    write(root/'new-scans-identity.json', {**identity, 'sha256': digest(root/'new-scans.parquet'), 'dates': len(days)})


@contextmanager
def cached_scans(runtime, vintage):
    from etf_trend_following_v2.src.signal_pipeline.core_ops import CoreOpsMixin
    root = Path(runtime['root'])
    expected = runtime['old_scans_sha256'] if vintage == 'old' else read(root/'new-scans-identity.json')['sha256']
    assert digest(root/(vintage+'-scans.parquet')) == expected
    frame = pd.read_parquet(root/(vintage+'-scans.parquet'))
    lookup = {str(r.formation_date): json.loads(r.scans_json) for r in frame.itertuples()}
    def lookup_scan(self, as_of_date):
        result = copy.deepcopy(lookup[str(as_of_date)][signature(self.strategy_generator)])
        assert set(result) == set(self.data_dict), 'source universe differs from memoized native scan'
        return result
    with patch.object(CoreOpsMixin, 'scan_signals', lookup_scan):
        yield


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    build_scans(read(args.runtime), args.workers)
