"""Independent read-only checks of the new156 accounts and unchanged1716 identities."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import math

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash, json_value
from quant_research.core.audit import audit_cash_account
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.core.source_audit import cash_sources
from quant_research.lanes.adapters import Context
from quant_research.lanes.treasury_reference import TheoreticalTreasuryReference
from quant_research.runner import computation_identity, frame_identity


ROOT = Path(__file__).resolve().parents[3]
MAIN = Path('D:/git/quant-research')
ART = MAIN/'artifacts/round7-treasury'
R6 = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
R7 = Path('D:/bt_shared_data/quant_research/round7-fire-archive-readback/final-artifacts-5d04c688ab9fd6b7')
OUT = ROOT/'artifacts/round7-treasury-qa'
SID = '511010_theoretical_initial_buy_hold_v1'
OLD_SID = '511010_initial_buy_hold'
CODE = '511010.SH'


def main():
    destination = OUT/'account-verification.json'
    assert not destination.exists(), 'Preserve an existing completed verification.'
    plan = read_json(ART/'plan.json')
    matrix = read_json(ART/'reference-matrix/plan.json')
    previous = read_json(R7/'reference-matrix/plan.json')
    assert file_hash(R7/'reference-matrix/plan.json') == '7ea53acb74105e1a0f45fc5e88639331299132fc3efbf7495681709f333e8bb0'
    for name in ('cohorts', 'scenarios', 'required_tables', 'initial_cash', 'calendar_ref', 'calendar_source_ref'):
        assert matrix[name] == previous[name], name
    inherited = [c for c in matrix['cells'] if c['strategy_id'] != SID]
    assert inherited == [c for c in previous['cells'] if c['strategy_id'] != OLD_SID]
    assert len(inherited) == 1716
    assert [s for s in matrix['strategies'] if s['strategy_id'] != SID] == [s for s in previous['strategies'] if s['strategy_id'] != OLD_SID]
    assert len(matrix['cells']) == 1872 and len(matrix['strategies']) == 12
    old_treasury = {(r['cohort']['cohort_id'], r['scenario']): r for r in read_json(R6/'treasury-matrix/results.json')}
    old_success = {r['account']['account_id'] for r in old_treasury.values() if r['status'] == 'completed'}
    assert len(old_success) == 96 and len(old_treasury)-len(old_success) == 60
    expected = {(c['cohort_id'], c['scenario']): c for c in plan['cells']}
    assert len(expected) == 156
    assert not old_success.intersection(c['account_id'] for c in expected.values())
    rows = read_json(ART/'results.json')
    assert len(rows) == 156 and all(r['status'] == 'completed' for r in rows)
    assert {(r['cohort_id'], r['scenario']) for r in rows} == set(expected)
    assert Counter(r['scenario'] for r in rows) == dict.fromkeys(plan['scenarios'], 26)
    cohorts = {c['cohort_id']: c for c in plan['cohorts']}
    calendars = {c['cohort_id']: pd.DatetimeIndex(c['sessions']) for c in matrix['cohorts']}
    definition = read_json(ART/'definition/definition.json')
    context = Context(R6/'reference-snapshot-v2')
    cache = RunStore(ART)
    proofs = []; old_success_unchanged = 0; above_capacity = 0
    for row in rows:
        key = (row['cohort_id'], row['scenario'])
        cohort, setting = cohorts[key[0]], plan['scenarios'][key[1]]
        cell = expected[key]; aid = cell['account_id']
        assert row['account_id'] == aid
        account, manifest = cache.load_account(aid, required=True)
        manifest_path = ART/'accounts'/aid/'manifest.json'
        assert file_hash(manifest_path) == row['manifest_ref']['sha256']
        identity = manifest['identity']; execution = identity['execution_session']
        assert canonical_hash(identity) == aid and identity['initial_cash'] == 1_000_000
        assert all(identity[k] == v for k, v in setting.items())
        assert execution['strategy_id'] == SID and execution['liquidity_mode'] == 'theoretical_treasury'
        assert execution['definition_sha256'] == file_hash(ART/'definition/definition.json')
        assert execution['executable'] is False and identity['engine'] == 'TheoreticalTreasuryReference'
        adapter = TheoreticalTreasuryReference(context, start=cohort['actual_start'], end=cohort['actual_end'], definition_sha256=execution['definition_sha256'])
        assert computation_identity(adapter) == identity['computation_files'] == plan['computation_files']
        targets = pd.read_parquet(definition['targets_by_cohort'][key[0]]['targets_ref']['path'])
        assert frame_identity(targets) == frame_identity(account['frozen_targets']) == identity['targets']
        assert audit_cash_account(account, initial_cash=1_000_000, execution_units='a_share_board_v1')['status'] == 'passed'
        assert cash_sources(account, adapter.market, cost_multiple=setting['cost'], liquidity_mode='theoretical_treasury')['status'] == 'passed'
        assert manifest['audit']['sources']['liquidity_mode'] == 'theoretical_treasury'
        daily, orders, positions = account['daily_equity'], account['orders'], account['positions']
        assert pd.DatetimeIndex(daily.trade_date).equals(calendars[key[0]])
        assert set(orders.ts_code) == set(positions.ts_code) == {CODE}
        assert daily.cash_cny.ge(0).all() and daily.daily_return.gt(-1).all()
        first = orders.iloc[0]; day = pd.Timestamp(cohort['actual_start'])
        assert first.trade_date == day and first.formation == adapter.market.prior_session(day, setting['delay'])
        quote = adapter.market.quote(day, CODE)
        assert not adapter.market.execution_block(day, CODE, quote)
        assert first.execution_price == quote['open'] and first.adv20_cny == quote['adv20']
        budget = 920_000. if setting['withdrawal'] else 1_000_000.
        required = math.floor(budget/quote['open']/100)*100
        while required*quote['open']+setting['cost']*max(5., required*quote['open']*.001) > budget+1e-8:
            required -= 100
        assert first.fill_quantity == required and required > 0
        buys = orders[orders.fill_quantity > 0]; sells = orders[orders.fill_quantity < 0]
        assert len(buys) == 1 and orders.fill_quantity.mod(100).eq(0).all()
        assert sells.empty or (setting['withdrawal'] and sells.reason.eq('reserve_refill').all())
        if not setting['withdrawal']:
            assert len(orders) == 1 and daily.withdrawal_cny.sum() == 0
        assert json_value(metrics(daily.daily_return)) == row['metrics']
        fee = float(orders.fee_cny.sum()); tax = float(orders.dividend_tax_cny.sum())
        assert tax == 0 and math.isclose(fee+tax, daily.cost_cny.sum(), abs_tol=1e-7)
        assert math.isclose(fee+tax, row['cost_cny'], abs_tol=1e-7)
        net = float(daily.nav_cny.iloc[-1]-1_000_000+daily.withdrawal_cny.sum())
        assert math.isclose(positions.pnl_contribution_cny.sum(), net, abs_tol=1e-5)
        old = old_treasury[key]
        breaches = first.fill_quantity*first.execution_price > first.adv20_cny*.01+1e-5
        above_capacity += int(breaches)
        if old['status'] == 'blocked':
            assert breaches
        else:
            old_success_unchanged += int(old['metrics'] == row['metrics'])
        proofs.append({'cohort_id': key[0], 'scenario': key[1], 'account_id': aid,
            'manifest_ref': row['manifest_ref'], 'metrics': row['metrics'], 'old_status': old['status'],
            'initial_shares': int(first.fill_quantity), 'initial_cost_cny': float(first.fee_cny),
            'initial_trade_cny': float(first.fill_quantity*first.execution_price),
            'original_capacity_cny': float(first.adv20_cny*.01), 'above_original_capacity': bool(breaches),
            'fills': int(orders.fill_quantity.ne(0).sum()), 'cost_cny': fee+tax,
            'withdrawn_cny': float(daily.withdrawal_cny.sum()), 'unmet_withdrawal_cny': float(daily.unmet_withdrawal_cny.sum()),
            'terminal_nav_cny': float(daily.nav_cny.iloc[-1]), 'net_pnl_cny': net})
        if len(proofs) % 26 == 0:
            print({'audited': len(proofs), 'planned': 156}, flush=True)
    record = {'verified_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Read saved native accounts; independent source, cash, first fill, identity checks; no replay or FIRE state mutation.',
        'status': 'passed', 'accounts': 156, 'reused_reference_bindings': 1716,
        'old_treasury_completed_not_relabelled': 96, 'old_blocked_cohort_scenarios_now_computed': 60,
        'first_entries_exceeding_original_capacity': above_capacity,
        'old96_economic_metrics_equal': old_success_unchanged,
        'source_plan_sha256': file_hash(ART/'plan.json'), 'reference_plan_sha256': file_hash(ART/'reference-matrix/plan.json'),
        'actual_computation_files': plan['computation_files'], 'rows': proofs}
    write_json(destination, record)
    print({k: v for k, v in record.items() if k not in ('rows', 'actual_computation_files')}, flush=True)


if __name__ == '__main__':
    main()
