"""Form the recent cash-start account using the repaired bank policy and Rust opening states."""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

from quant_research_backtest_service.daily import daily_release


MARKET_SHA = '3aad3e29fad489bec78a1a09ddeebe0e547c95cd6d0254b02060ab9cd766ac76'
POLICY_SHA = '8cc1619688f55315f8199b4056568b506e02adb0700174900ca82219c72c7889'
STRATEGY = 'bank_income_v2_equal_weight'


def prepare(folder, policy_path):
    root = Path(os.environ['BT_ARCHIVE_ROOT']) / 'quant_research/research/four-lane-rust/quant_research/objects/sha256'
    raw = (root / MARKET_SHA[:2] / MARKET_SHA[2:4] / MARKET_SHA).read_bytes()
    if len(raw) != 329087 or sha256(raw).hexdigest() != MARKET_SHA:
        raise ValueError('Repaired bank input differs')
    if sha256(policy_path.read_bytes()).hexdigest() != POLICY_SHA:
        raise ValueError('Bank execution policy differs')
    module = importlib.util.spec_from_file_location('bank_policy', policy_path)
    policy = importlib.util.module_from_spec(module)
    sys.modules[module.name] = policy
    module.loader.exec_module(policy)
    market = json.loads(raw)
    market['start'] = '2025-01-02'
    dates = market['sessions']
    indices = {date: i for i, date in enumerate(dates)}
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'input.json'
    path.write_bytes(json.dumps(market, separators=(',', ':')).encode())
    digest = sha256(path.read_bytes()).hexdigest()
    executable = daily_release() / 'qr-backtest.exe'
    command = [executable, 'replay-order-days', path, digest]
    orders, history = [], []
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                          creationflags=subprocess.CREATE_NO_WINDOW) as process:
        for line in process.stdout:
            frame = json.loads(line)
            if frame['type'] == 'completed':
                if frame['input_sha256'] != digest:
                    raise ValueError('Unexpected Rust replay input')
                break
            state = frame['state']
            day = state['trade_date']
            i = indices[day]
            asof = dates[i - 1]
            held = {h['ts_code']: h['quantity'] for h in state['holdings']}
            nav = (state['prior_close_equity'] or {}).get('nav_cny', market['initial_cash'])
            requested = []
            for symbol, quote in zip(market['codes'], market['quotes'][i - 1]):
                price = quote['close']
                if price is None:
                    continue
                delta = int((nav * .95 / len(market['codes']) / price) // 100) * 100 - held.get(symbol, 0)
                if delta:
                    requested.append(dict(symbol=symbol, action='buy' if delta > 0 else 'sell',
                                          shares=abs(delta), estimated_value=abs(delta)*price, price=price,
                                          reason='bank_equal_weight_rebalance'))
            eligible = day[:7] != asof[:7] or any(dates[i-1-j][:7] != asof[:7] for j in (1, 2))
            rows = []
            if eligible:
                decision = policy.apply_daily_signal_execution_policy(
                    requested, as_of_date=asof, strategy_id=STRATEGY,
                    config=policy.ExecutionPolicyConfig(min_notional=500), history_orders=history)
                additions = policy.build_execution_policy_history_entries(
                    decision['orders'], as_of_date=asof, strategy_id=STRATEGY)
                additions += policy.build_execution_policy_history_entries(
                    decision['deferred_orders'], as_of_date=asof, strategy_id=STRATEGY, execution_status='deferred')
                history = policy.merge_execution_policy_history(history, additions)
                rows = [dict(trade_date=day, ts_code=r['symbol'], side=r['action'], quantity=r['shares'],
                             price={'rule': 'market_open'}) for r in sorted(decision['orders'], key=lambda r: r['action']=='buy')]
            orders.extend(rows)
            process.stdin.write(json.dumps(rows) + '\n')
            process.stdin.flush()
        else:
            raise RuntimeError('Incomplete opening-state replay')
        process.stdin.close()
        if process.wait():
            raise RuntimeError('Rust replay failed')
    spec = dict(trial_id='blind-live-bank-recent-20261210', task_id='blind-oracle-live-bases-20261210',
                lane='bank_dividend', accounts=[dict(role='two_banks', cohort='recent', scenario='normal',
                                                    input_file=str(path.resolve()), input_sha256=digest, orders=orders)])
    (folder / 'spec.json').write_text(json.dumps(spec), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('policy', type=Path)
    args = parser.parse_args()
    prepare(args.folder, args.policy)
