"""Read and reconcile the R105-D Rust receipts and compute nomination diagnostics."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import store_for
from ops.blind_oracle.r105d_aer255_reference import LIVE_MANIFEST
from ops.blind_oracle.r105d_nomination import END, LANE, START
from quant_research.continuity.account_summary import account_pnl
from quant_research.core import lookahead_diagnostics as diag
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.core.live_selection import nomination_decision_v2
from quant_research.core.visibility import prior_results_visible
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_blind_oracle.adapters.market import verified
from quant_research_signal_runtime.dynamic_etf_execution import FrozenMarketCache


SCENARIOS = ('normal', 'cost', 'delay')
FINALISTS = ('c5e6d94d', '62b1fc04')
TOP1 = 'top1_purged_and_clock_fixed'
LEDGERS = {'corporate_action_ledger', 'daily_equity', 'dividend_entitlements', 'holding_ledger', 'order_ledger'}
CENTRAL = {
    'normal': ('4634dabcca9208ecbc0f19ff356f2c96d0531715123e56b68ae722e9e3d54a8b',
               '73d86a269876dc9854cd16212cec36b573e51bef2fbdb38245408e9823769ab6', 1., 1),
    'cost_4x': ('5b09797b0bb45d306cea3eaad649c624e3def203b7ee09e0284c28cb3072daef',
                '8a9d72f2a4881b48959ea754220b7098783d9b21a615a86374ac06f5d79fa874', 4., 1),
    'delay': ('dd13073f4dcac8a1e793240c2fa33cd06f4ab4c1257b1aeece9446f3f013a4b8',
              '99fb53687bc23c153e1bad798b16870f057c6e920c2c1f7eef3844d1a48b2832', 1., 2),
}


def checked_bytes(path, digest, length=None):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != digest or (length is not None and len(raw) != length):
        raise ValueError(f'Archived bytes differ: {path}')
    return raw


def read_receipt(folder, expected):
    receipt = json.loads((folder / 'verified.json').read_bytes())
    selected = {(a['role'], a['scenario']): a for a in receipt['accounts'] if a['role'] in expected}
    rows = {(role, scenario) for role, scenarios in expected.items() for scenario in scenarios}
    if set(selected) != rows:
        raise ValueError(f'Receipt does not match the expected account matrix: {folder}')
    if folder.name != 'top1' and (not receipt['formation_authenticated'] or receipt['verified_accounts'] != len(rows)):
        raise ValueError(f'Expected a complete authenticated matrix: {folder}')
    tables, cache = {}, {}
    for key, account in selected.items():
        if account['cohort'] != 'continuous':
            raise ValueError('Expected a single continuous cohort')
        book = {}
        for table in account['tables']:
            name = Path(table['name']).stem
            if table['sha256'] not in cache:
                raw = checked_bytes(table['path'], table['sha256'], table['bytes'])
                cache[table['sha256']] = pd.read_parquet(BytesIO(raw))
            book[name] = cache[table['sha256']]
        if not (LEDGERS | {f'{key[0]}-{name}' for name in ('frozen_targets', 'formation_receipt')}) <= book.keys():
            raise ValueError(f'Missing ledger or formation table: {key}')
        tables[key] = book
    return receipt, tables


def read_central():
    live = json.loads(LIVE_MANIFEST.read_bytes())['accounts']['aer255_live_base'][0]
    directory = (Path(os.environ['BT_ARCHIVE_ROOT']) / live['path']).parent.parent
    books, refs = {}, {}
    for scenario, (computation, manifest_sha, cost, lag) in CENTRAL.items():
        folder = directory / computation
        manifest = json.loads(checked_bytes(folder / 'manifest.json', manifest_sha))
        identity = manifest['identity']
        if (identity['cost'], identity['delay'], identity['initial_cash'], identity['account_window']) != (
                cost, lag, 50000., {'start': START, 'end': live['end']}):
            raise ValueError('Archived AER255 account contract differs')
        if scenario == 'normal':
            normal = identity
            if manifest_sha != live['account_manifest_sha256'] or manifest['tables']['daily_equity']['sha256'] != live['daily_equity_sha256']:
                raise ValueError('AER255 normal published identity differs')
        elif any(identity[key] != normal[key] for key in ('targets', 'formation_receipt', 'execution_session', 'sources')):
            raise ValueError('AER255 stress account uses different formation or market evidence')
        book = {}
        for name, ref in manifest['tables'].items():
            table = pd.read_parquet(BytesIO(checked_bytes(folder / ref['file'], ref['sha256'])))
            if len(table) != ref['rows'] or list(table.columns) != ref['columns']:
                raise ValueError(f'AER255 table schema differs: {name}')
            book[name] = table
        books[('aer255', scenario)] = book
        refs[scenario] = dict(computation_id=computation, manifest_sha256=manifest_sha, tables=manifest['tables'])
    return books, refs


def read_book(book, *, start=START):
    daily = book['daily_equity'].set_index('trade_date')
    prior = daily.nav_cny.shift(fill_value=50000.)
    np.testing.assert_allclose(daily.daily_return, daily.nav_cny / prior - 1, atol=1e-12, rtol=0)
    if str(daily.index[0].date()) != start or tuple(daily.iloc[0][['cash_cny', 'position_count', 'receivable_cny']]) != (50000., 0, 0.):
        raise ValueError('Expected an independently funded cash start')
    holdings, orders, actions = (book[key] for key in ('holding_ledger', 'order_ledger', 'corporate_action_ledger'))
    def total(rows, field):
        return rows.groupby('trade_date')[field].sum().reindex(daily.index, fill_value=0.)
    filled = orders.loc[orders.filled_shares.ne(0)].copy()
    filled['notional'] = filled.filled_shares * filled.execution_price
    traded = total(filled, 'notional')
    gross_traded = total(filled.assign(notional=filled.notional.abs()), 'notional')
    fees = total(orders, 'commission_cny')
    marked = total(holdings, 'market_value_cny')
    ex = total(actions.loc[actions.phase.eq('ex_receivable')], 'entitlement_cny')
    paid = total(actions.loc[actions.phase.isin(['pay_close', 'pay_close_non_session'])]
                 .assign(trade_date=lambda rows: rows.posting_session), 'entitlement_cny')
    cash_error = (daily.cash_cny.diff().fillna(daily.cash_cny.iloc[0] - 50000.) + traded + fees - paid).abs().max()
    receivable_error = (daily.receivable_cny.diff().fillna(daily.receivable_cny.iloc[0]) - ex + paid).abs().max()
    nav_error = (daily.nav_cny - marked - daily.cash_cny - daily.receivable_cny).abs().max()
    if max(cash_error, receivable_error, nav_error) > 1e-6:
        raise ValueError(f'Cash, receivables or balance sheet differs: {(cash_error, receivable_error, nav_error)}')
    np.testing.assert_allclose(daily.commission_cny, fees, atol=1e-6, rtol=0)
    wealth = diag.c9_cashflow_conservation(pd.DataFrame({'trade_date': daily.index, 'prior_wealth': prior,
        'ending_wealth': daily.nav_cny, 'price_pnl': marked.diff().fillna(marked.iloc[0]) - traded,
        'etf_distribution': ex, 'fees': fees}))
    pnl = account_pnl(book)
    gross = marked / daily.nav_cny
    stats = metrics(daily.daily_return)
    stats.update(final_nav_cny=float(daily.nav_cny.iloc[-1]), mean_gross=float(gross.mean()),
                 fees_cny=float(fees.sum()), filled_orders=len(filled), formation_days=orders.signal_date.nunique(),
                 gross_notional_cny=float(gross_traded.sum()), order_reasons=orders.reason.value_counts().to_dict(),
                 first_fill=str(filled.trade_date.min().date()) if len(filled) else None,
                 paid_distributions_cny=float(paid.sum()), max_cash_error=float(cash_error),
                 max_receivable_error=float(receivable_error), max_nav_error=float(nav_error),
                 rows={name: len(frame) for name, frame in book.items()}, C9=wealth)
    return daily, gross, pnl, stats


def pair(candidate, control, role, control_role, *, cost='cost'):
    base = control[control_role, 'normal'][0].daily_return
    results = {}
    for scenario, control_scenario in (('normal', 'normal'), ('cost', cost), ('delay', 'delay')):
        if (control_role, control_scenario) not in control:
            continue
        a = candidate[role, scenario][0].daily_return
        b = control[control_role, control_scenario][0].daily_return
        if not a.index[:len(b)].equals(b.index) or not b.index.equals(base.index):
            raise ValueError('Expected the exact same-session prefix')
        results[scenario] = dict(candidate=metrics(a.iloc[:len(b)]), control=metrics(b))
    flags = diag.c3_margin_and_stress(candidate[role, 'normal'][0].daily_return.iloc[:len(base)], base,
                                     cost_2x=results.get('cost'), delay_1d=results.get('delay'))
    return dict(sessions=len(base), end=str(base.index[-1].date()), metrics=results, C3=flags)


def capacity_stats(amounts, book):
    adv = amounts.rolling(20, min_periods=20).mean().mul(1000.)
    holes, observed = [], []
    for order in book['order_ledger'].query('filled_shares != 0').itertuples():
        amount = adv.at[order.signal_date, order.ts_code]
        share = abs(order.filled_shares * order.execution_price) / amount if amount > 0 else None
        row = [order.signal_date.date().isoformat(), order.trade_date.date().isoformat(), order.ts_code, share]
        (observed if share is not None else holes).append(row)
    return dict(missing_adv=holes, over_1pct=[row for row in observed if row[3] > .01],
                max_observed=max(observed, key=lambda row: row[3], default=None))


def check_inputs(folder, books, market):
    spec = json.loads((folder / 'admitted-spec.json').read_bytes())
    inputs = {}
    for row in spec['accounts']:
        role, scenario = row['role'], row['scenario']
        raw = checked_bytes(folder / f'{role}-{scenario}.json', row['input_sha256'])
        account = json.loads(raw)['account']
        inputs[role, scenario] = account
        day = books[role, scenario]['daily_equity']
        if account['sessions'] != day.trade_date.dt.strftime('%Y-%m-%d').tolist() or account['initial_cash'] != 50000.:
            raise ValueError('Account book differs from frozen calendar or capital')
        lag = 2 if scenario == 'delay' else 1
        bps = 10 if scenario == 'cost' else 5
        if (account['opening_clock'], account['execution_lag'], account['cost_bps']) != ('pre_open_v2', lag, bps):
            raise ValueError('Frozen execution contract differs')
        orders = books[role, scenario]['order_ledger']
        session_index = pd.DatetimeIndex(day.trade_date)
        if (session_index.get_indexer(orders.trade_date) - session_index.get_indexer(orders.signal_date) != lag).any():
            raise ValueError('Order ledger differs from the declared trading-session lag')
        filled = orders.loc[orders.filled_shares.ne(0)]
        notional = filled.filled_shares.abs() * filled.execution_price
        rate, slip = (.0006, .0004) if scenario == 'cost' else (.0003, .0002)
        np.testing.assert_allclose(filled.commission_cny, (notional * rate).clip(lower=5.) + notional * slip,
                                   atol=1e-8, rtol=0)
    anchor = inputs['candidate', 'normal']
    shared_fields = ('quotes', 'session', 'codes', 'dividends', 'split_events', 'dividend_share_actions')
    for key, account in inputs.items():
        if any(account[field] != anchor[field] for field in shared_fields):
            raise ValueError('A role or scenario used different market adjudications')
        normal = inputs[key[0], 'normal']
        if any(account[key] != normal[key] for key in ('targets', 'target_event_dates')):
            raise ValueError('Scenario changed the frozen target stream')
    packet = FrozenMarketCache(verified(market['packet']['sha256']), market['packet'])
    fallback = []
    for i, code in enumerate(anchor['codes']):
        bars = packet.member(code, False)[0]
        for j, date in enumerate(anchor['sessions']):
            raw = bars.get(date.replace('-', ''), {})
            if raw.get('pre_close') is not None or anchor['quotes'][j][i]['pre_close'] is None:
                continue
            if raw.get('open') or raw.get('close') or anchor['session']['marks'][j][i]['eligible']:
                raise ValueError(f'Non-prior pre-close substitute: {code} {date}')
            fallback.append([code, date])
    return dict(checked_accounts=len(inputs), preclose_prior_mark_substitutions=fallback)


def job_history(store, receipt):
    run = receipt['run_id']
    jobs = MySQLJobs(store, receipt['scope'])
    job = jobs.get(run)
    if not job or job['state'] != 'succeeded':
        raise ValueError(f'Missing completed job {run}')
    with store.connection() as con, con.cursor() as cursor:
        cursor.execute(f'SELECT sha256,body FROM {jobs.event_table} WHERE environment=%s AND run_id=%s '
                       'ORDER BY event_no', (jobs.environment, run))
        events = []
        for digest, raw in cursor.fetchall():
            event = json.loads(raw)
            if canonical_hash(event) != digest:
                raise ValueError(f'Job event digest differs: {run}')
            events.append(event)
    return events


def flags_for(books, results, diagnostic, base, *, effective_count, shared_market):
    day, gross, pnl, summary = results['candidate', 'normal']
    placebo = results['no_switch', 'normal'][0].daily_return
    dates = day.index
    ready = books['candidate', 'normal']['candidate-formation_receipt'].set_index('formation_date').risk_ready
    formation = ready.index[ready]
    event_days = dates.get_indexer(formation) + 1
    effective = event_days < len(dates)
    switches = {}
    for name, values in {**diagnostic['trigger_days'], 'either': set().union(*diagnostic['trigger_days'].values())}.items():
        state = pd.Series(formation[effective].isin(pd.to_datetime(list(values))), index=dates[event_days[effective]])
        switches[name] = diag.c1_trigger_census(day.daily_return, placebo, triggers=state)
        switches[name]['active_formations'] = int(state.sum())
        switches[name]['state_changes'] = int(state.ne(state.shift()).sum() - 1)
    c1 = switches['either'].copy()
    c1.update(status='flagged' if any(x['status'] == 'flagged' for x in switches.values()) else 'observed',
              formation_days=len(formation), clauses=switches,
              jitter_target_dates_changed=diagnostic['jitter_target_dates_changed'], full_book_event_replay='unobserved',
              jitter_economic_results='unobserved')
    c2 = diag.c2_concentration(pnl_table=pnl)
    c2.update(year_pnl_cny=pnl.groupby(pnl.trade_date.dt.year).pnl_contribution_cny.sum().to_dict(),
              instrument_pnl_cny=pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict(), sector='unobserved')
    c4 = diag.c4_placebo_comparison(metrics(day.daily_return), {'no_switch': metrics(placebo)})
    c8 = diag.c8_equal_exposure_derisk(placebo, day.daily_return, gross.mean(), results['no_switch', 'normal'][1].mean())
    c8['parent'] = 'no_switch ablation, same score when offense is active'
    return diag.summarize_c1_to_c10(dict(C1=c1, C2=c2, C3=base['C3'], C4=c4,
        C5=dict(status='unobserved', historical_search_count=effective_count, full_window_dsr_pbo_spa='unobserved'),
        C6=dict(status='unobserved', reason='no verified prospective ancestor or frozen clause-scope lineage'),
        C7=diag.c7_prospective_shrinkage([]), C8=c8, C9=summary['C9'],
        C10=dict(status='observed', common_market_ref=shared_market, roles_and_scenarios=len(results),
                 scope='shared frozen adjudications for all continuous finalist accounts')), start=START, end=END,
        sessions=len(dates))


def review(root):
    receipts, books, results, capacity = {}, {}, {}, {}
    central, central_refs = read_central()
    books['aer255-central'] = central
    finalist_roles = dict(candidate=SCENARIOS, base=SCENARIOS, neighbor=('normal',), no_switch=('normal',))
    for name, roles in {**dict.fromkeys(FINALISTS, finalist_roles), 'aer255-matched': {'candidate': SCENARIOS},
                        'top1': {TOP1: SCENARIOS}}.items():
        receipts[name], books[name] = read_receipt(root / name, roles)
    for name, book in books.items():
        results[name] = {key: read_book(tables) for key, tables in book.items()}
    inputs = {}
    for name in (*FINALISTS, 'aer255-matched'):
        market_folder = root / ('aer255-matched' if name == 'aer255-matched' else '')
        market_plan = json.loads((market_folder / 'market.json').read_bytes())
        cap = market_plan['execution']['aer_inputs_ref']
        snapshot = json.loads(checked_bytes(cap['path'], cap['sha256'], cap['bytes']))
        cap_manifest = Path(snapshot['snapshot_root']) / 'manifest.json'
        fixed = json.loads(checked_bytes(cap_manifest, snapshot['snapshot_identity']))['entries']['capacity_amounts']
        amounts = pd.read_parquet(BytesIO(checked_bytes(market_folder / fixed['file'], fixed['sha256'])))
        amounts['trade_date'] = pd.to_datetime(amounts.trade_date, unit='ns')
        wide = amounts.pivot(index='trade_date', columns='ts_code', values='amount')
        capacity[name] = {'/'.join(key): capacity_stats(wide, book) for key, book in books[name].items()}
        inputs[name] = check_inputs(root / name, books[name], market_plan)
    for scenario in SCENARIOS:
        for ledger in LEDGERS:
            pd.testing.assert_frame_equal(books[FINALISTS[0]]['base', scenario][ledger],
                                          books[FINALISTS[1]]['base', scenario][ledger], check_exact=True)
    frozen = json.loads((root / 'freeze.json').read_bytes())
    source = {name: json.loads((root / name / 'result.json').read_bytes())['manifest'] for name in FINALISTS}
    market = [m['evaluation']['research_admission']['research/market_ref.json'] for m in source.values()]
    if market[0] != market[1]:
        raise ValueError('The finalist matrices use different adjudications')
    checked_bytes(root / 'market.json', market[0]['sha256'], market[0]['bytes'])
    release = daily_release()
    store = store_for(json.loads((release / 'installation.json').read_bytes()))
    visible = prior_results_visible(store, lane=LANE, freeze_ts=frozen['frozen_at'])
    if not {r['run_id'] for r in visible} <= {r['run_id'] for r in frozen['prior_results_visible']}:
        raise ValueError('The freeze omitted central publications')
    reports = {}
    for name in FINALISTS:
        acc = results[name]
        pairs = {'campaign_base': pair(acc, acc, 'candidate', 'base'),
                 'aer255_central': pair(acc, results['aer255-central'], 'candidate', 'aer255'),
                 'aer255_matched': pair(acc, results['aer255-matched'], 'candidate', 'candidate'),
                 'top1': pair(acc, results['top1'], 'candidate', TOP1)}
        diagnostic = json.loads((root / name / 'diagnostics.json').read_bytes())
        flags = flags_for(books[name], acc, diagnostic, pairs['campaign_base'], effective_count=frozen['historical_c5'],
                          shared_market=market[0]['sha256'])
        decisions = {}
        for reference, p in pairs.items():
            matched = diag.summarize_c1_to_c10({**flags['flags'], 'C3': p['C3']}, start=START, end=END,
                                              sessions=flags['sessions'])
            decisions[reference] = nomination_decision_v2(**{'candidate': p['metrics']['normal']['candidate'],
                'incumbent': p['metrics']['normal']['control']}, diagnostics_2020=matched,
                formation_authenticated=receipts[name]['formation_authenticated'])
        reports[name] = dict(diagnostics=flags, pairs=pairs, decisions=decisions)
    return dict(visibility={'frozen_count': len(frozen['prior_results_visible']), 'central_count': len(visible),
                            'central_at_freeze': visible}, central_archive=central_refs,
                accounts={name: {'/'.join(key): value[3] for key, value in matrix.items()} for name, matrix in results.items()},
                capacity=capacity, candidates=reports, inputs=inputs,
                job_events={name: job_history(store, receipts[name]) for name in (*FINALISTS, 'aer255-matched')},
                receipts={name: {key: receipt[key] for key in ('run_id', 'trial_id', 'artifact', 'accounts', 'build_sha256',
                         'formation_authenticated', 'scope')} for name, receipt in receipts.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='Directory containing verified receipts and frozen formation')
    root = parser.parse_args().output.resolve()
    (root / 'review.json').write_text(json.dumps(review(root), indent=2, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8')
