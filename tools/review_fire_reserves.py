"""Read full signed FIRE reserve books and publish complete eight-cohort reviews."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from quant_research.continuity.session import record_deliveries
from quant_research.core.evaluation import metrics
from quant_research_backtest_service.historical_fire53 import account_activity
from quant_research_backtest_service.historical_fire_reserve import FRESH_SCHEMA, LANE, TASK
from quant_research_backtest_service.historical_replay_inventory import COHORTS
from quant_research_backtest_service.protocol import PlanRegistry
from tools.review_t43_reconstruction import book, ref, verified_cells


def funded_observation(tables, sessions, scenario):
    equity, cash, positions, orders = (tables[name] for name in ('daily_equity', 'accounting', 'positions', 'orders'))
    dates = pd.DatetimeIndex(equity.trade_date)
    first = positions.loc[pd.to_datetime(positions.trade_date).eq(sessions[0])]
    require(dates.equals(sessions) and dates.equals(pd.DatetimeIndex(cash.trade_date))
            and cash.cash_before.iloc[0] == 1e6 and first.position_before.eq(0).all(),
            'FIRE reserve initial account or exchange calendar differs')
    np.testing.assert_allclose(cash.cash_before.iloc[1:], cash.cash_after.iloc[:-1], rtol=0, atol=1e-8)
    np.testing.assert_allclose(cash.cash_after + cash.market_value + cash.receivables, equity.nav_cny, rtol=0, atol=1e-6)
    np.testing.assert_allclose(equity.total_wealth_cny, equity.nav_cny + equity.withdrawal_cny.cumsum(), rtol=0, atol=1e-6)
    np.testing.assert_allclose(equity.daily_return, (equity.nav_cny + equity.withdrawal_cny)
                               / equity.nav_cny.shift(fill_value=1e6) - 1, rtol=0, atol=1e-12)
    periods = dates.to_period('M')
    due = equity.withdrawal_cny + equity.unmet_withdrawal_cny
    expected_monthly = np.r_[True, periods[1:] != periods[:-1]]
    require(np.array_equal(due.gt(0), expected_monthly if scenario.startswith('withdrawal') else np.zeros(len(dates), dtype=bool)),
            'FIRE reserve payment calendar differs')
    breaks = []
    for i in np.flatnonzero(dates[1:].year != dates[:-1].year) + 1:
        before = positions.loc[positions.trade_date.eq(dates[i - 1])].set_index('ts_code').position_after
        after = positions.loc[positions.trade_date.eq(dates[i])].set_index('ts_code').position_before
        np.testing.assert_allclose(before.sub(after, fill_value=0), 0, atol=1e-9, rtol=0)
        breaks.append(str(dates[i].date()))
    fills = orders.loc[orders.fill_quantity.ne(0)]
    held = positions.loc[positions.position_before.ne(0) | positions.position_after.ne(0)]
    pnl = held.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
    terminal = held.loc[held.trade_date.eq(dates[-1]) & held.position_after.gt(0) & held.market_value.eq(0)]
    actions = tables.get('share_exchange_ledger', pd.DataFrame())
    exchange = []
    if len(actions):
        marks = actions.loc[actions.phase.isin(['capture', 'lock', 'release'])]
        keys = ['event_id', 'phase', 'endpoint', 'record_old_quantity', 'selected_integer_units', 'old_share_adjustment',
                'new_share_adjustment', 'rights_market_value', 'noncash_transfer_net_cny', 'cash_delta']
        exchange = [{**row, 'trade_date': str(day.date())} for day, row in
                    zip(pd.DatetimeIndex(marks.trade_date), marks[keys].to_dict('records'), strict=True)]
    return {**metrics(equity.daily_return), **account_activity(tables), 'tables': len(tables),
            'total_traded_notional_cny': float((fills.fill_quantity.abs() * fills.execution_price).sum()),
            'distinct_held_assets': int(held.ts_code.nunique()), 'worst_session': str(dates[equity.daily_return.argmin()].date()),
            'contribution_top': pnl.tail(5).to_dict(), 'contribution_bottom': pnl.head(5).to_dict(),
            'terminal_unvalued_positions': terminal.set_index('ts_code').position_after.to_dict(),
            'exchange_ledger_rows': len(actions),
            'exchange_boundaries': exchange,
            'year_boundaries_with_position_continuity': breaks}


def review_cell(plan, signed, accounts, paths, observation):
    execution = plan['execution']
    exact = signed['audit_version'] == 'historical_exact_native_v1'
    require(exact or signed['audit_version'] == FRESH_SCHEMA, 'FIRE reserve signed audit schema differs')
    source_ref = execution['independent_signal_source_ref' if exact else 'source_proof_ref']
    artifact = read_json(paths[signed['artifact_ref']['sha256']])
    proof = read_json(paths[artifact['files']['independent-signal-proof.json']['sha256']])
    require(artifact['files']['independent-signal-proof.json']['sha256'] == source_ref['sha256']
            and proof['definition_sha256'] == plan['definition_sha256'], 'FIRE reserve attestation binds another source')
    calendar = pd.DatetimeIndex(read_json(proof['calendar_ref']['path']))
    cohort = execution['cohort']
    sessions = calendar[calendar >= '2020-01-02'] if cohort == 'continuous' else calendar[calendar.year == int(cohort[-4:])]
    economics = {}
    for (role, scenario), account in accounts.items():
        require(account['cohort'] == cohort, 'FIRE reserve account has another cohort')
        value = funded_observation(book(account, paths), sessions, scenario)
        economics[role + '/' + scenario] = {**value, 'account_id': account['computation_id']}
    receipt = {key: observation[key] for key in ('run_id', 'trial_id', 'plan_sha256', 'artifact', 'definition_sha256')}
    gap = execution.get('original_contract_gap_ref')
    amendment = execution.get('share_exchange_amendment')
    contract = ('share_exchange_amendment' if amendment else 'independent_same_window' if gap else
                'original_exact' if exact else 'first_cash_start')
    return proof['item'], cohort, {'contract': contract, 'original_contract_gap_ref': gap,
                                  'share_exchange_amendment': amendment,
                                  'source_proof_ref': source_ref, 'receipt': receipt, 'environment': signed['environment'],
                                  'window': {'start': str(sessions[0].date()), 'end': str(sessions[-1].date()),
                                             'sessions': len(sessions)},
                                  'economics': economics, 'qualification': signed['evaluation']['qualification']}


def batch_release(root, batch):
    selection = read_json(batch / 'batch-selection.json')
    for release in sorted(root.parent.glob('fire-reserves-*')):
        if not (release / 'installation.json').is_file():
            continue
        settings = read_json(release / 'installation.json')
        if all(settings[key] == selection[key] for key in ('environment', 'build_sha256', 'key_id')):
            return PlanRegistry([], plan_dir=release / 'plans'), settings
    raise ValueError('FIRE reserve frozen batch does not match a retained installation')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--batch', type=Path, nargs='+', required=True)
    parser.add_argument('--item', nargs='+')
    parser.add_argument('--trial-id', action='append', help='Select a specific verified trial within supplied batches')
    parser.add_argument('--register', action='store_true')
    args = parser.parse_args()
    production = CentralStore()
    results = {}
    small_evidence = {}
    def selected(plan):
        item = plan['execution'].get('item') or plan['trial_id'].rsplit(':', 1)[-1]
        return (args.item is None or item in args.item) and (args.trial_id is None or plan['trial_id'] in args.trial_id)

    for batch in args.batch:
        registry, settings = batch_release(args.release, batch)
        engineering = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
        for plan, signed, accounts, paths, observation, evidence in verified_cells(registry, settings, batch, engineering,
                                                                                   include=selected, allow_pending=True):
            item, cohort, row = review_cell(plan, signed, accounts, paths, observation)
            rows = results.setdefault(item, {})
            require(cohort not in rows or rows[cohort] == row, 'More than one signed outcome selected for a FIRE reserve cell')
            rows[cohort] = row
            small_evidence.update({sha: item for sha, item in evidence.items()
                                   if Path(item['path']).suffix == '.json' and Path(item['path']).name != 'manifest.json'})
            print(item, cohort, row['receipt']['run_id'], len(accounts), flush=True)
    args.output.mkdir(parents=True, exist_ok=False)
    deliveries = []
    material = list(small_evidence.values())
    for item, rows in results.items():
        value = {'schema': 'historical-salvage-diagnostic-v1', 'environment': 'engineering', 'item_id': item,
                 'initial_cash_cny': 1e6, 'cohorts': rows}
        path = args.output / (item + '-result.json')
        write_json(path, value)
        require(read_json(path) == value, 'FIRE reserve economic readback differs')
        material.append(ref(path))
        if set(rows) == set(COHORTS):
            deliveries.append({'item_id': item, 'classification': 'inherited', 'status': 'completed', 'result_ref': ref(path)})
    if args.register:
        require(deliveries and len(results) == len(deliveries), 'Register only complete FIRE reserve matrices')
        key = LANE + '/' + TASK
        old, _ = production.get('research_session', key)
        require(old['status'] == 'active' and not old.get('pending'), 'FIRE reserve diagnostic task is not ready')
        archive_ref = production.archive_evidence(material, Path.cwd())
        record_deliveries(MySQLResearchLedger(LANE, workspace=Path.cwd()), deliveries=deliveries)
        latest, revision = production.get('research_session', key)
        require(all(row in latest['deliveries'] and production.resolve(row['result_ref']['sha256']).is_file() for row in deliveries),
                'FIRE reserve central delivery or archive is unavailable')
        write_json(args.output / 'central-delivery.json', {'revision': revision, 'archive': archive_ref, 'deliveries': deliveries})


if __name__ == '__main__':
    main()
