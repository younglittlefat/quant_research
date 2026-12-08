"""Form a frozen trend round's standard orders from each Rust account's close."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from collections import Counter
from contextlib import contextmanager, nullcontext
from quant_research.adapters.storage import ResearchTiming, timing_context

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


def market_input(account, scenario, destination, scopes, files):
    """Project one shared market adapter and scenario per formation operation."""
    scope = (account, scenario)
    if scope in scopes:
        return scopes[scope], True
    data = market(account, scenario)
    raw = canonical_bytes({'schema': 'qr-trend-orders-v1',
                           'account': dict(data, schema='qr-trend-v2-close-targets-v1', targets={})})
    digest = sha256(raw).hexdigest()
    if digest not in files:
        path = destination / f'input-{digest}.json'
        with path.open('xb') as handle:
            handle.write(raw)
        files[digest] = path, {'sha256': digest, 'bytes': len(raw)}
    path, reference = files[digest]
    entry = path, reference, data['sessions'], data['delay']
    scopes[scope] = entry
    return entry, False


def _exchange(proc, digest, decide, trace):
    last_day = None
    for line in proc.stdout:
        message = json.loads(line)
        if message['type'] == 'completed':
            if message['input_sha256'] != digest:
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


@contextmanager
def _formation_process(command):
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
        try:
            yield proc
            proc.stdin.close()
            if proc.wait(timeout=30) != 0:
                raise RuntimeError('Rust account formation failed')
        finally:
            if proc.poll() is None:
                proc.kill()


def run_live(binary, path, digest, decide, trace=None):
    with _formation_process([binary, 'replay-trend-days', path, digest]) as proc:
        return _exchange(proc, digest, decide, trace)


@contextmanager
def trend_batch(binary, directory):
    with _formation_process([binary, 'replay-trend-batch', directory]) as proc:
        def run(path, digest, decide, trace):
            proc.stdin.write(canonical_bytes({'file': path.name, 'sha256': digest}) + b'\n')
            proc.stdin.flush()
            return _exchange(proc, digest, decide, trace)
        def form_grid(path, digest, grid_ref):
            proc.stdin.write(canonical_bytes({'file': path.name, 'sha256': digest, 'grid': grid_ref}) + b'\n')
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError('Rust grid formation ended before account completion')
            result = json.loads(line)
            if result['input_sha256'] != digest or result['grid'] != grid_ref:
                raise ValueError('Rust grid completion differs from frozen account')
            return result['book'], result['orders']
        run.form_grid = form_grid
        yield run


def standard_orders(trace, sessions, delay):
    return [{'trade_date': sessions[i+delay], 'ts_code': order['symbol'], 'side': order['action'],
             'quantity': order['shares'], 'price': {'rule': 'market_open'}}
            for i, day in enumerate(sessions[:-delay]) for order in trace[day]['decision']['orders']]


def stress_orders(book, binary, path, digest, account, targets, *, run=None):
    fills = sorted((row['trade_date'],row['ts_code'],row['fill_quantity'] > 0) for row in book['fills'] if row['fill_quantity'])
    if not fills:
        return []
    def spread(values):
        return [values[i] for i in sorted({0,(len(values)-1)//2,len(values)-1})]
    days = spread(sorted({day for day, _, _ in fills}))
    buy_days, counts = {}, Counter()
    for day, symbol, buy in fills:
        if buy:
            buy_days.setdefault(day, [day,symbol])
            counts[symbol] += 1
    cases = [('miss_rebalances', days, lambda day, code, buy: day in days)]
    if counts:
        selected = spread(list(buy_days.values()))
        most = min(counts, key=lambda symbol: (-counts[symbol],symbol))
        cases.extend([('miss_buys', selected, lambda day, code, buy: buy and [day,code] in selected),
                      ('omit_instrument', [most], lambda day, code, buy: buy and code == most)])
    sessions = account.sessions.strftime('%Y-%m-%d').tolist()
    result = []
    for name, selection, omit in cases:
        suppressed, state, trace = set(), {}, {}
        decide = account._decision(targets)
        next_day = dict(zip(sessions, sessions[1:]))
        def stressed(day, portfolio):
            state[day] = sha256(canonical_bytes(portfolio)).hexdigest()
            decision = decide(day, portfolio)
            keep = []
            for order in decision['orders']:
                intent = (next_day[day],order['symbol'],order['action']=='buy')
                if omit(*intent):
                    suppressed.add(intent)
                else:
                    keep.append(order)
            return dict(decision, orders=keep)
        if run is None:
            run_live(binary, path, digest, stressed, trace)
        else:
            run(path, digest, stressed, trace)
        result.append({'case':name,'selection':selection,'suppressed':sorted(suppressed),
                       'orders':standard_orders(trace,sessions,1),'close_state_sha256':state})
    return result


@family_mix_market_scope('replay')
def form(execution, archive, binary, destination, *, task, trial):
    if execution.get('cost_policy') != trend_round.LIVE_DAILY_COST or 'minimum_rebalance_notional' in execution:
        raise ValueError('The Rust order contract requires the frozen 25/50/25 bps round without a notional floor')
    context = timing_context()
    timed = nullcontext
    if context.get('run_id') == task and context.get('timing_path'):
        timer = ResearchTiming(context['timing_path'], run_id=task, lane='trend_following', trial_id=trial)
        timed = timer.stage
    with timed('order_signals'):
        runtime, definition, formed = trend_round._prepare(execution, archive)
    destination.mkdir()
    formations = trend_round._formations(destination, formed, verify=False)
    traces, accounts, bindings, stress = {}, [], [], {}
    input_scopes, inputs = {}, {}
    files = trend_round.computation_files()
    for row in trend_round.matrix(execution, definition):
        role, cohort, scenario = (row[name] for name in ('role', 'cohort', 'scenario'))
        account, targets, _ = formed[role]
        identity = trend_round._identity(scenario, *formed[role], files=files, execution=execution)
        (path, input_ref, sessions, delay), reused = market_input(
            account, scenario, destination, input_scopes, inputs)
        digest = input_ref['sha256']
        trace = {}
        with timed('order_stateful_decisions') as counters:
            if counters is not None:
                counters['market_input_projected'] = int(not reused)
                counters['market_input_reused'] = int(reused)
            book = run_live(binary, path, digest, account._decision(targets), trace)
        if cohort == 'cash_start_2026' and scenario == 'normal':
            with timed('order_stress_samples'):
                stress[role] = stress_orders(book, binary, path, digest, account, targets)
        orders = standard_orders(trace, sessions, delay)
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
    # Frozen descriptive labels never enter the account or its decision callback.
    evaluation = {'assets': {role: sorted(account.assets) for role, (account, _, _) in formed.items()},
                  'opening_policy': execution['opening_policy'], 'execution_samples': stress}
    try:
        labels = trend_round._regimes(runtime, formed, archive)
    except trend_round.AttributionUnavailable as exc:
        evaluation['attribution_unavailable'] = str(exc)
    else:
        episodes = labels[['ts_code', 'episode_id', 'regime', 'episode_start',
                           'episode_end', 'ongoing']].drop_duplicates().copy()
        for key in ('episode_start', 'episode_end'):
            episodes[key] = pd.to_datetime(episodes[key]).dt.strftime('%Y-%m-%d')
        evaluation['episodes'] = episodes.sort_values(['ts_code', 'episode_start']).to_dict('records')
    freeze(destination / 'formation.json', {'schema': 'qr-order-formation-v1', 'accounts': traces,
                                            'signal_tables': formations, 'members': members,
                                            'evaluation_inputs': evaluation})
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
    if not Path(trend_round.__file__).resolve().is_relative_to((args.source_release / 'src').resolve()):
        parser.error('Load the registered trend formation source from the source release')
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    form(plan['execution'], store, args.rust, args.output, task=plan['task_id'], trial=args.trial)


if __name__ == '__main__':
    main()
