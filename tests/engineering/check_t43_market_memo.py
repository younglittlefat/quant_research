"""Compare the deployed callback with and without the bounded native market memo, unfunded."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_backtest_service.historical_trend_legacy import _deny_network, _memoized_market
from quant_research_backtest_service.t43_reconstruction import CLASSIC, _source


def reference(path):
    return {'path': str(path.resolve(strict=True)), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def portfolios(boundary, quotes, day):
    flat = boundary.flat_portfolio(day, 100000.)
    rows = quotes.loc[quotes.trade_date.eq(pd.Timestamp(day))].sort_values('ts_code').head(2)
    require(len(rows) > 0, 'native callback probe lacks observable holdings', day=day)
    holdings = {row.ts_code: {'shares': 1800, 'cost_basis': float(row.close) * (.85 if index == 0 else 1.15),
                              'entry_date': '2019-12-31', 'value': float(row.close) * 1800.}
                for index, row in enumerate(rows.itertuples())}
    invested = sum(item['value'] for item in holdings.values())
    return flat, {**flat, 'cash': 94000. - invested, 'total_value': 94000., 'holdings': holdings}


def compare(args):
    plan = read_json(args.plan)
    execution = {**plan['execution'], 't43_opening_policy': CLASSIC}
    stage = args.scratch / 'attempt'
    stage.mkdir()
    proof = reference(args.scans)
    identity = stage / 'scan-identity.json'
    write_json(identity, {'sha256': proof['sha256']})
    with historical_catalog_scope(execution):
        source, _ = _source(execution, stage)
        runtime, boundary, quotes, _, sessions = source._runtime(fresh_scans={
            'new-scans.parquet': proof, 'new-scans-identity.json': reference(identity)})
    days = pd.read_parquet(args.scans, columns=['formation_date']).formation_date.tolist()
    require(days == [sessions[0], sessions[len(sessions) // 2 - 1], sessions[-2]], 'unexpected T43 callback sample')
    observations = []
    history = {}
    with (patch.object(socket.socket, 'connect', _deny_network),
          patch.object(socket.socket, 'connect_ex', _deny_network),
          patch.object(socket, 'create_connection', _deny_network)):
        native = boundary.load_engine(runtime)
        configuration = boundary.config_for(runtime, stage, 'new')
        with boundary.cached_scans(runtime, 'new'):
            for index, day in enumerate(days):
                for state, portfolio in zip(('flat', 'held'), portfolios(boundary, quotes, day), strict=True):
                    snapshot = stage / 'portfolio.json'
                    write_json(snapshot, portfolio)
                    results, times = {}, {}
                    order = ('original', 'memo') if index % 2 == 0 else ('memo', 'original')
                    for side in order:
                        before = perf_counter()
                        with _memoized_market(runtime, history) if side == 'memo' else nullcontext():
                            results[side] = boundary.normalize(native(config_path=str(configuration), as_of_date=day,
                                portfolio_snapshot=str(snapshot), dry_run=True, strategy_id=boundary.STRATEGY))['result']
                        times[side] = perf_counter() - before
                    result = results['memo']
                    original = results['original']
                    different = sorted(key for key in (result.keys() | original.keys())
                                       if key not in result or key not in original or result[key] != original[key])
                    require(not different, 'T43 cached market changed the native callback', day=day, state=state, fields=different)
                    observations.append({'day': day, 'state': state, 'orders': len(result['orders']),
                                         'portfolio_sha256': canonical_hash(portfolio),
                                         'callback_sha256': canonical_hash(results['memo']), 'wall_seconds': times})
    write_json(args.output, {'schema': 't43_native_market_memo_ab_v1', 'plan_ref': reference(args.plan),
                            'fresh_sample_scans_ref': proof, 'engine_sha256': runtime['engine_sha256'],
                            'memo_code_ref': reference(Path(_memoized_market.__wrapped__.__code__.co_filename)),
                            'accounts_computed': 0, 'observations': observations, 'unique_market_views': len(history)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('scans', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--scratch', type=Path)
    args = parser.parse_args()
    if args.scratch:
        compare(args)
    else:
        # The child releases the Windows zip loader before this parent removes scratch.
        with TemporaryDirectory(prefix='t43-market-memo-ab-') as scratch:
            subprocess.run([sys.executable, '-s', '-B', __file__, str(args.plan), str(args.scans),
                            str(args.output), '--scratch', scratch], check=True)


if __name__ == '__main__':
    main()
