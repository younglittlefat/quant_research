"""Check FIRE74 human-review numbers against frozen native books, without replay."""
import argparse
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.delivery import inspect_accounts
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics
from quant_research.runner import frame_identity

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-7afc15b58d80462b8ad047f3257504db'
CHILD = Path('D:/git/quant-research-fire-ten-20261002-06')
OUT = CHILD / 'artifacts/research-sessions' / RUN


def check(items, name):
    target = ROOT / 'artifacts/fire-ten-rounds-20261002' / f'round-06-{name}-metric-check.json'
    assert not target.exists()
    store = CentralStore()
    body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    comparisons = {row['item_id']: row for row in body['comparisons']}
    records, native, refs = [], [], [reference(Path(__file__))]
    checks = read_json(OUT / 'target-preflight.json')
    for item in items:
        comp = comparisons[item]
        observed = inspect_accounts(comp)
        assert observed['complete'] and observed['backtested'] and not observed['errors'] and not observed['missing_roles']
        expected_roles = 31 if item in ('FIRE74-01', 'FIRE74-05') else 21
        assert len(observed['account_summary']['roles']) == expected_roles
        native.append({'comparison': comp, 'observed': observed})
        cache = RunStore(comp['account_root'])
        folder = OUT / 'analysis' / item
        report = read_json(folder / 'metrics.json')
        by_role = {row['role']: row for row in report['roles']}
        active = read_json(folder / 'active-window.json')['roles']
        source = read_json(folder / 'source-diagnostic.json')['roles']
        participation = read_json(folder / 'participation-audit.json')['records']
        reserves = read_json(folder / 'reserve-semantics.json')['roles']
        for role, account in comp['accounts'].items():
            tables, _ = cache.load_account(account['account_id'], account['identity'], required=True)
            daily, orders, positions = (tables[key] for key in ('daily_equity', 'orders', 'positions'))
            row = by_role[role]
            for key, value in metrics(daily.daily_return).items():
                assert abs(value - row[key]) < 1e-10, (item, role, key)
            for key, field in (('terminal_nav_cny', 'nav_cny'), ('total_wealth_cny', 'total_wealth_cny')):
                assert abs(row[key] - float(daily[field].iloc[-1])) < .01
            for key, field in (('cost_cny', 'cost_cny'), ('withdrawal_cny', 'withdrawal_cny'), ('unmet_withdrawal_cny', 'unmet_withdrawal_cny'), ('reserve_breaches', 'reserve_breach'), ('forced_sales', 'forced_sale_count')):
                assert abs(row[key] - float(daily[field].sum())) < .01
            assert abs(row['trade_fee_cny'] - orders.fee_cny.sum()) < .01
            assert abs(row['dividend_tax_cny'] - orders.dividend_tax_cny.sum()) < .01
            assert abs(positions.pnl_contribution_cny.sum() - (daily.total_wealth_cny.iloc[-1] - 1e6)) < .10
            held = positions.loc[positions.position_after.gt(0)]
            slots = int(held.groupby('trade_date').ts_code.nunique().max())
            assert slots == source[role]['max_positive_quantity_slots'] <= 14
            zeros = held.loc[held.market_value.eq(0)]
            assert len(zeros) == source[role]['zero_mark_positive_quantity_days']
            assert sorted(zeros.ts_code.unique()) == source[role]['zero_mark_codes']
            start = pd.Timestamp(active[role]['first_execution'])
            new = daily.loc[daily.trade_date.ge(start)]
            assert len(new) == active[role]['new_rule_sessions']
            for key, value in metrics(new.daily_return).items():
                assert abs(value - active[role]['new_rule_metrics'][key]) < 1e-10
            if not role.startswith('base:'):
                direction = role.split('_')[0]
                proof = checks[item]['implementation'][direction]
                assert frame_identity(tables['frozen_targets']) == proof['targets_sha256'] == account['identity']['targets']
                assert frame_identity(tables['formation_receipt']) == proof['receipt_sha256'] == account['identity']['formation_receipt']
                actual = inspect_participation(tables, proof, account['identity']['delay'])
                assert actual['status'] == 'passed' and actual == participation[role]['receipt']
            if role in reserves:
                reserve = reserves[role]
                assert reserve['native_flag_days'] == int(daily.reserve_breach.sum())
                assert reserve['literal_80000_cash_days'] == int(daily.cash_cny.lt(80000 - 1e-6).sum())
                cash = next(row for row in report['cash_bridges'] if row['role'] == role)
                actions = tables['corporate_actions']
                paid = float(actions.loc[actions.phase.isin(['pay_close', 'weekend_pay_open']), 'cash'].sum())
                assert abs(paid - cash['cash_paid_cny']) < .01
                assert abs((paid - orders.dividend_tax_cny.sum()) / daily.withdrawal_cny.sum() - cash['net_paid_coverage']) < 1e-12
                assert abs(cash['bridge_residual_cny']) < .02
            records.append({'item': item, 'role': role, 'account_id': account['account_id'], 'status': 'passed',
                            'positive_quantity_slots_max': slots, 'zero_mark_position_rows': len(zeros),
                            'first_execution': str(start.date()), 'new_rule_sessions': len(new),
                            'full_cohort_sessions': len(daily), 'cash_coverage_checked': role in reserves,
                            'nonBase_participation_checked': not role.startswith('base:')})
        refs.extend(reference(path) for path in folder.glob('*.json'))
        print(item, expected_roles, 'roles,', expected_roles * 2, 'period summaries,', expected_roles - 5, 'non-Base participation and', len(reserves), 'cash checks passed.', flush=True)
    write_json(target, {'run_id': RUN, 'session_revision': revision, 'status': 'passed', 'records': records,
                        'native_comparisons': native, 'refs': refs, 'parent_backtests': 0,
                        'scope': 'Read existing immutable native accounts and compare the actual review numbers, fees, positions, contribution, active-period metrics, participation and paid cash. Zero-mark counts are position rows, not distinct dates.'})
    refs.append(reference(target))
    store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    print('Raw review check archived and read back from NAS.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--name', choices=('first', 'remaining'), required=True)
    parser.add_argument('items', nargs='+')
    args = parser.parse_args()
    check(args.items, args.name)
