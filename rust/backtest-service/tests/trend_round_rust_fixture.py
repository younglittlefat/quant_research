"""Read-only signed trend round conformance check. Python forms signals; Rust trades."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from time import perf_counter

import pandas as pd

from ops.backtest_service.compare_trend_execution_cost import issued_round
from ops.backtest_service.form_trend_orders import market, run_live
from quant_research.adapters.central import CentralStore
from quant_research.core.evaluation import paired_metrics, session_returns
from quant_research_backtest_service import trend_round
from quant_research_signal_runtime.trend_deployed import family_mix_market_scope
from trend_formed_orders_fixture import formed_orders
from trend_replay_fixture import compare_table


def check(condition, message):
    if not condition:
        raise ValueError(message)


def json_bytes(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def frozen_input(path, data):
    raw = json_bytes(data)
    with path.open('xb') as handle:
        handle.write(raw)
    return sha256(raw).hexdigest()


def compare_ledger(name, rows, expected):
    # The persisted Rust schema writes market_value as Int64 on all-cash
    # accounts, just like the original engine. The diagnostic JSON is f64.
    if name == 'daily_account' and all(row['position_count'] == 0 for row in rows):
        rows = [dict(row, market_value=0) if row['market_value'] == 0.0 else row for row in rows]
    return compare_table(rows, expected)


@family_mix_market_scope('replay')
def verify_round(args):
    started = perf_counter()
    plan, signed, paths = issued_round(args.release, args.run)
    execution = plan['execution']
    trend_round.check_cost_attestation(execution, signed)
    settings = json.loads((args.release / 'installation.json').read_bytes())
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    _, _, formed = trend_round._prepare(execution, store)
    accounts = {f"{row['role']}/{row['scenario']}": row for row in signed['accounts']}
    check(set(accounts) == {f'{role}/{scenario}' for role in formed for scenario in trend_round.SCENARIOS},
          'roles or scenarios differ from signed plan')
    output = {'run_id': args.run, 'artifact': signed['artifact_ref'], 'build': signed['build_sha256'],
              'rust_build': sha256(args.rust.read_bytes()).hexdigest(), 'cohort': execution['cohort'], 'rows': {}}
    args.output.mkdir()
    returns = {}
    inputs = {}
    for role, (account, targets, details) in formed.items():
        if args.role and role not in args.role:
            continue
        for label, frame in [('targets', targets.reset_index()), ('receipt', details['receipt'])]:
            pd.testing.assert_frame_equal(frame, pd.read_parquet(paths[f'formations/{role}-{label}.parquet']),
                                          check_exact=True)
        decide = account._decision(targets)
        for scenario in trend_round.SCENARIOS:
            clock = perf_counter()
            key = f'{role}/{scenario}'
            base = f"accounts/{accounts[key]['computation_id']}"
            names = ('daily_account', 'fills', 'positions', 'corporate_actions', 'execution_contract',
                     'daily_equity', 'decisions', 'targets')
            old = {name: pd.read_parquet(paths[f'{base}/{name}.parquet']) for name in names}
            data = market(account, scenario)
            wrapper = {'schema': 'qr-trend-orders-v1',
                       'account': dict(data, schema='qr-trend-v2-close-targets-v1', targets={})}
            digest = sha256(json_bytes(wrapper)).hexdigest()
            input_path = args.output / f'input-{digest}.json'
            if digest not in inputs:
                inputs[digest] = frozen_input(input_path, wrapper)
            new = run_live(args.rust, input_path, digest, decide)
            if args.original_orders:
                original = formed_orders(old['decisions'].to_dict('records'), data['sessions'], data['delay'])
                path = args.output / f'{role}-{scenario}.original.json'
                original_digest = frozen_input(path, dict(data, schema='qr-trend-v2-formed-orders-v1', orders=original))
                raw_replay = json.loads(subprocess.check_output([args.rust, 'replay-trend', path, original_digest],
                                                                creationflags=subprocess.CREATE_NO_WINDOW))
                original_comparison = {name: compare_ledger(name, raw_replay[name], old[name]) for name in raw_replay}
            else:
                original_comparison = None
            new['targets'] = new.pop('native_targets')
            tables = {name: compare_ledger(name, new[name], old[name]) for name in names}
            equity = pd.DataFrame(new['daily_equity'])
            equity['trade_date'] = pd.to_datetime(equity['trade_date'])
            returns[role, scenario] = session_returns(equity, account.sessions)
            info = {'input_sha256': digest, 'tables': tables, 'orders': len(new['fills']),
                    'original_order_comparison': original_comparison, 'wall_seconds': perf_counter() - clock}
            output['rows'][key] = info
            print(key, info['orders'], {k: v['mismatches'] for k, v in tables.items()}, flush=True)
            (args.output / 'evidence.json').write_bytes(json_bytes(output))
    if not args.role:
        for item, blocks in signed['evaluation']['comparisons'].items():
            for key, expected in blocks.items():
                peer, scenario = key.split('/')
                candidate = signed['evaluation']['candidates'][item]
                check(paired_metrics(returns[candidate, scenario], returns[peer, scenario]) == expected,
                      f'{item}/{key} signed evaluation differs')
        output['signed_comparisons_matched'] = sum(map(len, signed['evaluation']['comparisons'].values()))
    output['wall_seconds'] = perf_counter() - started
    (args.output / 'evidence.json').write_bytes(json_bytes(output))
    check(all(not table['mismatches'] for row in output['rows'].values() for name in
              ['tables', 'original_order_comparison'] for table in (row[name] or {}).values()), 'ledger differences')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--rust', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--role', action='append')
    parser.add_argument('--original-orders', action='store_true')
    verify_round(parser.parse_args())
