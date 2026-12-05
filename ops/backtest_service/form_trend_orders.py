"""Form a frozen trend round's standard orders from each Rust account's close."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research_backtest_service import trend_round
from quant_research_backtest_service.protocol import canonical_bytes, parse_json
from quant_research_signal_runtime.trend_deployed import family_mix_market_scope


QUOTE_FIELDS = ('open', 'close', 'high', 'low', 'pre_close', 'up_limit', 'down_limit',
                'observed_open', 'opening_halt', 'full_session_halt', 'valuation_only')


def market(account, scenario):
    quotes = {}
    for day, rows in account._prepared().by_date.items():
        quotes[day] = {}
        for symbol, row in rows.items():
            quotes[day][symbol] = {field: None if pd.isna(row[field]) else row[field] for field in QUOTE_FIELDS}
            quotes[day][symbol]['volume'] = row.get('volume_shares', row.get('volume'))
    events = []
    for row in account.events:
        if row['kind'] == 'opening_hour':
            # Session metadata is already reflected in the admitted opening quote.
            continue
        event = {key: row[key] for key in ('kind', 'symbol', 'ex_date')}
        if row['kind'] == 'split':
            event['basis'] = {'ratio': str(row['share_ratio']), 'rounding': row['rounding']}
        elif row['kind'] == 'cash_dividend':
            event.update({key: row[key] for key in ('record_date', 'pay_date', 'cash_per_share')})
            basis = row.get('entitlement_basis')
            if basis is not None:
                if basis['status'] != 'confirmed' or basis['effective_date'] != row['ex_date']:
                    raise ValueError('Unconfirmed entitlement basis')
                event['entitlement_basis'] = {'ratio': str(basis['ratio']), 'rounding': basis['rounding']}
        else:
            raise ValueError(f"Unsupported trend event {row['kind']}")
        events.append(event)
    return {'initial_cash': account.initial_cash, 'delay': trend_round.SCENARIOS[scenario][1],
            'slippage_bps': trend_round.LIVE_DAILY_SLIPPAGE[scenario],
            'sessions': account.sessions.strftime('%Y-%m-%d').tolist(),
            'opening_policy': 'trend_observed_open_v1', 'quotes': quotes, 'corporate_actions': events}


def freeze(path, value):
    raw = canonical_bytes(value)
    with path.open('xb') as handle:
        handle.write(raw)
    return {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def run_live(binary, path, digest, decide, trace=None):
    last_day = None
    with subprocess.Popen([binary, 'replay-trend-days', path, digest], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
        try:
            for line in proc.stdout:
                message = json.loads(line)
                if message['type'] == 'completed':
                    proc.stdin.close()
                    if message['input_sha256'] != digest or proc.wait(timeout=30) != 0:
                        raise ValueError('Rust account completion differs from frozen input')
                    return message['book']
                if message['type'] != 'close':
                    raise ValueError('Unexpected Rust account frame')
                portfolio = message['portfolio']
                day = portfolio['as_of_date']
                if last_day is not None and last_day >= day:
                    raise ValueError('Rust closes are out of order')
                last_day = day
                decision = decide(day, portfolio)
                reply = {'decision': decision, 'target_order': list(decision['target_portfolio']['target_positions'])}
                if trace is not None:
                    trace[day] = reply
                proc.stdin.write(canonical_bytes(reply) + b'\n')
                proc.stdin.flush()
            raise RuntimeError(f'Rust account exited before completion, last close {last_day}')
        finally:
            if proc.poll() is None:
                proc.kill()


def standard_orders(trace, sessions, delay):
    return [{'trade_date': sessions[i+delay], 'ts_code': order['symbol'], 'side': order['action'],
             'quantity': order['shares'], 'price': {'rule': 'market_open'}}
            for i, day in enumerate(sessions[:-delay]) for order in trace[day]['decision']['orders']]


@family_mix_market_scope('replay')
def form(execution, archive, binary, destination, *, task, trial):
    if execution.get('cost_policy') != trend_round.LIVE_DAILY_COST or 'minimum_rebalance_notional' in execution:
        raise ValueError('The Rust order contract requires the frozen 25/50/25 bps round without a notional floor')
    _, definition, formed = trend_round._prepare(execution, archive)
    destination.mkdir()
    formations = trend_round._formations(destination, formed, verify=False)
    traces, accounts, bindings = {}, [], []
    inputs = {}
    files = trend_round.computation_files()
    for row in trend_round.matrix(execution, definition):
        role, cohort, scenario = (row[name] for name in ('role', 'cohort', 'scenario'))
        account, targets, _ = formed[role]
        identity = trend_round._identity(scenario, *formed[role], files=files, execution=execution)
        data = market(account, scenario)
        wrapper = {'schema': 'qr-trend-orders-v1',
                   'account': dict(data, schema='qr-trend-v2-close-targets-v1', targets={})}
        raw = canonical_bytes(wrapper)
        digest = sha256(raw).hexdigest()
        if digest not in inputs:
            path = destination / f'input-{digest}.json'
            inputs[digest] = path, freeze(path, wrapper)
        path, input_ref = inputs[digest]
        trace = {}
        run_live(binary, path, digest, account._decision(targets), trace)
        orders = standard_orders(trace, data['sessions'], data['delay'])
        traces[f'{role}/{cohort}/{scenario}'] = trace
        account_identity = {'identity': identity, 'account_id': sha256(canonical_bytes(identity)).hexdigest()}
        accounts.append(dict(row, input_file=path.name, input_sha256=digest, orders=orders,
                             account_identity=account_identity))
        order_bytes = canonical_bytes(orders)
        bindings.append(dict(row, input_ref=input_ref,
                             orders_ref={'sha256': sha256(order_bytes).hexdigest(), 'bytes': len(order_bytes)},
                             account_rule='trend_observed_open_v1', account_identity=account_identity))
        print(cohort, role, scenario, len(orders), flush=True)
    members = {}
    for role in formations.values():
        for ref in role['files'].values():
            path = destination / ref['path']
            members[path.name] = {'sha256': ref['sha256'], 'bytes': path.stat().st_size}
    freeze(destination / 'formation.json', {'schema': 'qr-order-formation-v1', 'accounts': traces,
                                            'signal_tables': formations, 'members': members})
    freeze(destination / 'bindings.json', bindings)
    freeze(destination / 'spec.json', {'trial_id': trial, 'task_id': task, 'lane': 'trend_following',
                                      'accounts': accounts})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--source-release', type=Path, required=True)
    parser.add_argument('--rust', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--trial', required=True)
    args = parser.parse_args()
    plan = parse_json(args.plan.read_bytes())
    settings = parse_json((args.source_release / 'installation.json').read_bytes())
    if settings['environment'] != 'engineering' or plan['runner'] != 'trend_round':
        parser.error('Expected an engineering trend round plan')
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    form(plan['execution'], store, args.rust, args.output, task=plan['task_id'], trial=args.trial)


if __name__ == '__main__':
    main()
