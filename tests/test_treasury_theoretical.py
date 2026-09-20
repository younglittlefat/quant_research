"""Independent economic fixtures for the explicitly theoretical Treasury reference."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quant_research.core.audit import audit_cash_account
from quant_research.adapters.storage import RunStore
from quant_research.core.experiment import EvidenceError
from quant_research.core.experiment import canonical_hash
from quant_research.core.source_audit import cash_sources
from quant_research.markets.book import CashMarket
from quant_research.markets.cash_account import replay
from quant_research.markets.trading_units import BOARD
from quant_research.runner import account_identity, execute_account


CODE = '511010.SH'
THEORY = 'theoretical_treasury'


class BuyOnce:
    """A predetermined opening allocation; subsequent dividends stay in cash."""
    slot_limit = 1

    def __init__(self, code=CODE):
        self.code = code
        self.started = False

    def requests(self, formation, day, quantities):
        if self.started:
            return {}
        self.started = True
        return {self.code: {'target_weight': 1., 'reason': 'initial_buy_hold'}}

    def on_fill(self, *_):
        pass


def fixture_market(*, code=CODE, periods=9, adv20=2_000_000., dividend=False):
    dates = pd.bdate_range('2024-01-25', periods=periods)
    price = np.full((periods, 1), 100.)
    if dividend:
        price[4:] = 99.
    arrays = {name: price.copy() for name in ('open', 'close', 'pre_close')}
    arrays.update(volume=np.full_like(price, 20_000.), adv20=np.full_like(price, adv20),
                  up_limit=price*1.1, down_limit=price*.9)
    actions = []
    if dividend:
        actions = [{'event_id': 'treasury-cash-dividend', 'ts_code': code,
                    'record_date': dates[3], 'ex_date': dates[4], 'pay_date': dates[6],
                    'pay_session': dates[6], 'cash_per_share': 1., 'share_ratio': 0.,
                    'share_available_date': dates[4], 'taxable_bonus_per_share': 0.}]
    return CashMarket(dates, [code], set(), arrays, actions, [], set(), {}, {})


def run(market, *, mode=THEORY, withdrawal=False, cost=1., delay=1):
    return replay(market, BuyOnce(market.codes[0]), initial_cash=1_000_000.,
                  start=market.calendar[2], end=market.calendar[-1],
                  execution_units=BOARD, liquidity_mode=mode,
                  cost_multiple=cost, delay=delay, withdrawal=withdrawal)


def test_default_capacity_is_unchanged_and_theory_buys_maximum_affordable_lot():
    market = fixture_market()
    kwargs = dict(initial_cash=1_000_000., start=market.calendar[2],
                  end=market.calendar[-1], execution_units=BOARD)
    original = replay(market, BuyOnce(), **kwargs)
    explicit = run(market, mode='adv20_1pct')
    for table in original:
        pd.testing.assert_frame_equal(original[table], explicit[table], check_exact=True)
    assert original['orders'].fill_quantity.tolist() == [200]
    assert cash_sources(original, market)['status'] == 'passed'
    theory = run(market)
    first = theory['orders'].iloc[0]
    assert first.fill_quantity == 9900
    assert first.execution_price == 100.
    assert first.fee_cny == 990.
    assert first.adv20_cny == 2_000_000.
    assert first.cash_after == 9010.
    assert theory['daily_equity'].cash_cny.ge(0).all()
    assert audit_cash_account(theory, initial_cash=1_000_000., execution_units=BOARD)['status'] == 'passed'
    assert cash_sources(theory, market, liquidity_mode=THEORY)['status'] == 'passed'
    with pytest.raises(EvidenceError, match='capacity'):
        cash_sources(theory, market)


@pytest.mark.parametrize('cost,quantity,fee', [(1., 9900, 990.), (2., 9900, 1980.)])
def test_initial_whole_lot_fees_and_remaining_cash_are_actual(cost, quantity, fee):
    result = run(fixture_market(), cost=cost)
    order = result['orders'].iloc[0]
    assert order.fill_quantity == quantity and order.fill_quantity % 100 == 0
    assert order.fee_cny == fee
    assert order.cash_after == 1_000_000. - quantity*100 - fee
    # Another whole lot is unaffordable after accounting for its full order fee.
    assert (quantity+100)*100*(1+.001*cost) > 1_000_000.


def test_cash_dividend_preserves_entitlement_payment_dates_and_is_not_reinvested():
    market = fixture_market(dividend=True)
    result = run(market)
    daily = result['daily_equity'].set_index('trade_date')
    assert result['orders'].query('fill_quantity > 0').fill_quantity.tolist() == [9900]
    assert result['positions'].position_after.eq(9900).all()
    assert daily.loc[market.calendar[4], 'receivable_cny'] == 9900.
    assert daily.loc[market.calendar[5], 'cash_cny'] == 9010.
    assert daily.loc[market.calendar[6], 'receivable_cny'] == 0.
    assert daily.loc[market.calendar[6], 'cash_cny'] == 18910.
    assert daily.nav_cny.eq(999010.).all()
    assert cash_sources(result, market, liquidity_mode=THEORY)['status'] == 'passed'
    bad = deepcopy(result)
    bad['orders'].loc[0, 'execution_price'] += 1
    with pytest.raises(EvidenceError, match='source open'):
        cash_sources(bad, market, liquidity_mode=THEORY)
    bad = deepcopy(result)
    bad['orders'].loc[0, 'fee_cny'] += 1
    with pytest.raises(EvidenceError, match='fee differs'):
        cash_sources(bad, market, liquidity_mode=THEORY)
    bad = deepcopy(result)
    bad['corporate_actions'].loc[0, 'cash'] += 1
    with pytest.raises(EvidenceError, match='entitlement differs'):
        cash_sources(bad, market, liquidity_mode=THEORY)


def test_withdrawal_reference_preserves_reserve_spending_and_uncapped_forced_sales():
    market = fixture_market(periods=65, adv20=100.)
    result = run(market, withdrawal=True)
    orders = result['orders']
    first = orders.iloc[0]
    assert first.fill_quantity == 9100
    assert first.cash_after == 89090.
    assert first.cash_after >= 80_000.
    assert first.fill_quantity*first.execution_price+first.fee_cny <= 920_000.
    assert orders.query('fill_quantity > 0').shape[0] == 1
    sales = orders.query('fill_quantity < 0')
    assert len(sales) > 0 and sales.reason.eq('reserve_refill').all()
    assert sales.fill_quantity.mod(100).eq(0).all()
    assert (sales.fill_quantity.abs()*sales.execution_price > sales.adv20_cny*.01).all()
    daily = result['daily_equity']
    months = daily.trade_date.dt.to_period('M').nunique()
    assert daily.withdrawal_cny.sum() == pytest.approx(months*40_000./12)
    assert daily.unmet_withdrawal_cny.sum() == 0
    assert daily.cash_cny.ge(0).all()
    assert audit_cash_account(result, initial_cash=1_000_000., execution_units=BOARD)['status'] == 'passed'
    assert cash_sources(result, market, liquidity_mode=THEORY)['status'] == 'passed'


@pytest.mark.parametrize('block', ['suspended', 'missing_execution_quote', 'zero_volume', 'missing_prior_liquidity'])
def test_theory_does_not_bypass_other_execution_blocks(block):
    market = fixture_market()
    day = market.calendar[2]
    if block == 'suspended':
        market.suspensions.add((day, CODE))
    else:
        name, value = {'missing_execution_quote': ('open', np.nan),
                       'zero_volume': ('volume', 0.),
                       'missing_prior_liquidity': ('adv20', np.nan)}[block]
        market.arrays[name][2, 0] = value
    result = run(market)
    assert result['orders'].iloc[0].status == block
    assert result['orders'].fill_quantity.eq(0).all()


def test_theoretical_mode_cannot_be_used_for_another_security_or_unknown_mode():
    other = fixture_market(code='511260.SH')
    with pytest.raises((ValueError, EvidenceError)):
        run(other)
    market = fixture_market()
    with pytest.raises((ValueError, EvidenceError)):
        run(market, mode='skip_any_check')
    normal_other = run(other, mode='adv20_1pct')
    with pytest.raises((ValueError, EvidenceError)):
        cash_sources(normal_other, other, liquidity_mode=THEORY)
    normal = run(market, mode='adv20_1pct')
    with pytest.raises((ValueError, EvidenceError)):
        cash_sources(normal, market, liquidity_mode='skip_any_check')


def test_static_initial_allocation_delay_changes_formation_clock_not_buy_day():
    market = fixture_market()
    ordinary = run(market, delay=1)
    delayed = run(market, delay=2)
    a, b = ordinary['orders'].iloc[0], delayed['orders'].iloc[0]
    assert a.trade_date == b.trade_date == market.calendar[2]
    assert a.formation == market.calendar[1] and b.formation == market.calendar[0]
    pd.testing.assert_frame_equal(ordinary['daily_equity'], delayed['daily_equity'], check_exact=True)


def test_theoretical_adapter_saved_account_can_be_reused_with_theoretical_audit(tmp_path, monkeypatch):
    from quant_research.lanes.treasury_reference import TheoreticalTreasuryReference

    market = fixture_market(dividend=True)

    class FixtureContext:
        def capital_for(self, _):
            return 1_000_000.

        def snapshot(self, _):
            return SimpleNamespace(identity='fixture-native-treasury-market')

        def get(self, *_):
            return market

    adapter = TheoreticalTreasuryReference(FixtureContext(), start=str(market.calendar[2].date()),
        end=str(market.calendar[-1].date()), definition_sha256='a'*64)
    targets, details = adapter.base_targets()
    scenario = dict(cost=1., delay=1, withdrawal=False)
    identity = account_identity(adapter, targets, details, **scenario, computation_files={'fixture': 'b'*64})
    assert identity['execution_session']['strategy_id'] == '511010_theoretical_initial_buy_hold_v1'
    assert identity['execution_session']['definition_sha256'] == 'a'*64
    assert identity['execution_session']['liquidity_mode'] == THEORY
    assert identity['execution_session']['executable'] is False
    aid = canonical_hash(identity)
    store = RunStore(tmp_path)
    first, ref = execute_account(adapter, store, store, aid, identity, targets, details, **scenario)

    def must_not_replay(*args, **kwargs):
        raise AssertionError('A complete identical account must be read and audited, not replayed.')

    monkeypatch.setattr(adapter, 'replay', must_not_replay)
    restored, reused_ref = execute_account(adapter, store, store, aid, identity, targets, details, **scenario)
    assert reused_ref['account_id'] == ref['account_id'] == aid
    pd.testing.assert_frame_equal(first['daily_equity'], restored['daily_equity'], check_exact=True)


def test_old_accounts_cannot_be_relabelled_as_a_theoretical_reference(tmp_path):
    from quant_research.adapters.storage import read_json, write_json
    from quant_research.continuity import reference_delivery, session
    from test_reference_delivery import make_matrix, register
    from test_round_delivery import native_round, run_candidate

    ledger, dates = native_round(tmp_path)
    run_candidate(ledger, dates, 0)
    folder, plan, result = make_matrix(ledger)
    register(ledger, folder, result, 'original')
    body, _, _ = session.load_session(ledger)
    state = ledger.status()['state']
    assert reference_delivery.progress(body, state, tmp_path)[0]['ready']
    # Keep the actual account IDs and target tables, but claim a new policy.
    # It must fail even though all ordinary account and target checks pass.
    definition = read_json(folder/'definition.json')
    definition['liquidity_mode'] = THEORY
    write_json(folder/'theory-definition.json', definition)
    plan['strategies'][0]['definition_ref'] = session.reference(folder/'theory-definition.json')
    write_json(folder/'theory-plan.json', plan)
    plan_ref = session.reference(folder/'theory-plan.json')
    state['versions'][state['active_version']]['mandate']['reference_matrix_ref'] = plan_ref
    result['plan_sha256'] = plan_ref['sha256']
    write_json(folder/'theory-result.json', result)
    body['deliveries'][-1]['result_ref'] = session.reference(folder/'theory-result.json')
    observed, _ = reference_delivery.progress(body, state, tmp_path)
    assert not observed['ready'] and observed['completed'] == 0
    assert len(observed['errors']) == 2
    assert all('liquidity policy' in row['reason'] for row in observed['errors'])
