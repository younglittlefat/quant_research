"""Run the pinned production decision function through the audited account."""
import argparse
import io
import json
from pathlib import Path
import time
import zipfile

import pandas as pd

from trend_account import replay
import trend_native_runtime
from quant_research.lanes.capital import initial_cash_for
from quant_research_signal_runtime.trend_native_callback import native_decisions
from trend_native_runtime import read, write


def inputs(runtime, vintage, recovery, *, base_only=True):
    recovery = Path(recovery)
    if vintage == 'old':
        with zipfile.ZipFile(recovery/'frozen_inputs.zip') as archive:
            name = next(n for n in archive.namelist() if n.startswith('inputs/quotes/') and n.endswith('.parquet'))
            quotes = pd.read_parquet(io.BytesIO(archive.read(name)))
        events = read(recovery/'corporate_actions.json')
    else:
        quotes = pd.read_parquet(runtime['sources']['quotes']['path'])
        quotes = quotes[quotes.source_admitted].copy()
        if base_only:
            quotes = quotes[quotes.ts_code.isin(pd.read_csv(runtime['pool']).ts_code)]
        events = read(runtime['sources']['events']['path'])
        events = [e for e in events if e['symbol'] in set(quotes.ts_code)]
    quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
    return quotes, events


def run(runtime_path, output, recovery, vintage, cost, delay):
    runtime = read(runtime_path)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    scratch = output/'native-scratch'
    quotes, events = inputs(runtime, vintage, recovery)
    start = time.perf_counter()
    def progress(day, count, total):
        print(json.dumps({'phase': 'stateful_account', 'vintage': vintage, 'cost': cost, 'delay': delay,
            'day': day, 'completed': count, 'total': total, 'seconds': time.perf_counter()-start}), flush=True)
    with native_decisions(runtime, trend_native_runtime, scratch, vintage, sort_snapshot_keys=False) as decide:
        tables, audit = replay(quotes, events, runtime['dates'], decide, cost=cost, delay=delay,
            initial_cash=initial_cash_for('trend_following',runtime.get('initial_cash')),progress=progress)
    for name, frame in tables.items():
        frame.to_parquet(output/(name+'.parquet'), index=False, compression='zstd')
        pd.testing.assert_frame_equal(pd.read_parquet(output/(name+'.parquet')), frame, check_exact=True)
    write(output/'audit.json', audit)
    write(output/'completion.json', {'status': 'passed', 'seconds': time.perf_counter()-start,
        'vintage': vintage, 'cost': cost, 'delay': delay, 'audit': audit})
    print(json.dumps({'completed': output.name, 'audit': audit}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--recovery', type=Path, required=True)
    parser.add_argument('--vintage', choices=['old', 'new'], required=True)
    parser.add_argument('--cost', type=float, default=1.)
    parser.add_argument('--delay', type=int, default=1)
    args = parser.parse_args()
    run(args.runtime, args.output, args.recovery, args.vintage, args.cost, args.delay)
