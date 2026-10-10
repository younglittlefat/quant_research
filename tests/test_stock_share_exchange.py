"""C287 finite integer Stock fixtures; no campaign, real account, or saving."""
from collections import defaultdict
from pathlib import Path
import importlib.util
import sys

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
import pytest

from quant_research.core.audit import audit_cash_account
from quant_research.core.source_audit import cash_sources
from quant_research.core.share_exchange_audit import audit_share_exchange
from quant_research.markets.book import CashMarket, TargetPolicy
from quant_research.markets.cash_account import Lot, replay
from quant_research.markets.share_exchange import (
    ShareExchange601989, StockShareExchange601989, ShareExchangeState)

ROOT = Path(__file__).resolve().parents[1]
OLD, NEW = '601989.SH', '600150.SH'
START, END = '2025-08-25', '2025-09-22'
TABLES = ['daily_equity', 'orders', 'positions', 'corporate_actions',
          'tax_ledger', 'accounting', 'targets']
BASELINE = ROOT / 'tools/research/all-lane-period-coverage-20261006/pilot-fire/c87/cash_account_original.py'
spec = importlib.util.spec_from_file_location('c287_independent_original_cash', BASELINE)
original = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = original
spec.loader.exec_module(original)
provider_path = ROOT / 'tools/research/all-lane-period-coverage-20261006/pilot-stock/c287/stock_exchange_provider.py'
provider_spec = importlib.util.spec_from_file_location('c287_stock_test_provider', provider_path)
carrier = importlib.util.module_from_spec(provider_spec)
sys.modules[provider_spec.name] = carrier
provider_spec.loader.exec_module(carrier)


def market(actions=()):
    days = pd.bdate_range(START, END)
    close = np.column_stack([np.full(len(days), 10.), 20 + np.arange(len(days)) * .25])
    op = close - .05
    op[:, 0] = 10.
    arrays = {'open': op, 'close': close, 'pre_close': close.copy(),
              'volume': np.full(close.shape, 1e7), 'adv20': np.full(close.shape, 1e9),
              'up_limit': close * 1.2, 'down_limit': close * .8}
    return CashMarket(days, [OLD, NEW], {OLD, NEW}, arrays, list(actions), [], set(), {}, {})


def policy(rows):
    return TargetPolicy(pd.DataFrame(rows, columns=['formation_date', 'ts_code', 'target_weight']), slot_limit=50)


def rows(closed_history=False):
    prefix = [('2025-08-25', OLD, .1), ('2025-08-27', OLD, 0.)] if closed_history else []
    return prefix + [('2025-09-01', OLD, .261), ('2025-09-01', NEW, .021),
                     ('2025-09-05', NEW, 0.), ('2025-09-09', OLD, .1), ('2025-09-18', OLD, 0.)]


def params(cost=1., delay=1):
    return dict(initial_cash=1_000_000., start=START, end=END, cost_multiple=cost,
                delay=delay, withdrawal=False, execution_units='a_share_board_v1')


def audits(result, m, event, cost=1.):
    audit_cash_account(result, initial_cash=1_000_000., execution_units='a_share_board_v1')
    cash_sources(result, m, cost)
    return audit_share_exchange(result, m, event)


@pytest.mark.parametrize('endpoint', ['floor', 'ceil'])
@pytest.mark.parametrize('cost,delay', [(1., 1), (2., 1), (1., 2)])
def test_stock_scenarios_closed_history_prefix_rights_existing_inventory_and_odd_exit(endpoint, cost, delay):
    m, event = market(), StockShareExchange601989(endpoint)
    target = rows(closed_history=True)
    result = replay(m, policy(target), share_exchange=event, **params(cost, delay))
    before = original.replay(m, policy(target), **params(cost, delay))
    for table in TABLES:
        left, right = before[table], result[table]
        if len(left):
            left = left[left.trade_date <= event.record_date]
            right = right[right.trade_date <= event.record_date]
        assert_frame_equal(left.reset_index(drop=True), right[left.columns].reset_index(drop=True), check_exact=True)
    checked = audits(result, m, event, cost)
    ledger = result['share_exchange_ledger']
    q, k = checked['old_quantity'], checked['selected_units']
    f, rem = divmod(q * 1339, 10000)
    assert k == f + int(endpoint == 'ceil' and rem > 0)
    assert ledger.cash_delta.eq(0).all() and ledger.fee_cny.eq(0).all()
    assert ledger.noncash_transfer_net_cny.eq(0).all()
    old_orders = result['orders'][result['orders'].ts_code.eq(OLD)]
    assert old_orders.fill_quantity.gt(0).sum() == 2  # first lot fully closed
    assert old_orders[old_orders.trade_date >= event.effective_date].fill_quantity.eq(0).all()
    new_orders = result['orders'][result['orders'].ts_code.eq(NEW)]
    assert new_orders.loc[new_orders.fill_quantity.gt(0), 'fill_quantity'].mod(100).eq(0).all()
    assert new_orders[(new_orders.trade_date < event.release_date) & new_orders.fill_quantity.lt(0)].shape[0] == 1
    released = new_orders[(new_orders.trade_date >= event.release_date) & new_orders.fill_quantity.lt(0)]
    assert len(released) == 1 and released.fill_quantity.iloc[0] == -k
    assert released.reason.iloc[0] == 'target_out_exit'
    assert released.trade_date.iloc[0] == pd.Timestamp('2025-09-19' if delay == 1 else '2025-09-22')
    final = result['positions'][result['positions'].trade_date.eq(pd.Timestamp(END))]
    assert not final[final.ts_code.isin([OLD, NEW, 'RIGHTS:' + event.event_id])].position_after.ne(0).any()
    assert result['daily_equity'].withdrawal_cny.eq(0).all()


def test_fire_historical_one_buy_rule_retained_stock_only_uses_remaining_fifo():
    m, event = market(), ShareExchange601989()
    result = replay(m, policy(rows(closed_history=True)), share_exchange=event, **params())
    with pytest.raises(Exception, match='historical old acquisition ancestry unsupported'):
        audit_share_exchange(result, m, event)


@pytest.mark.parametrize('change', [
    {'initial_cash': 100_000.}, {'withdrawal': True}, {'execution_units': 'round_lot_100'},
    {'cost_multiple': 4.}, {'delay': 3},
])
def test_stock_event_does_not_admit_another_lane_contract(change):
    setting = {**params(), **change}
    with pytest.raises(ValueError, match='STOCK_ACCOUNT_CONTRACT_REQUIRED'):
        replay(market(), policy(rows()), share_exchange=StockShareExchange601989(), **setting)


@pytest.mark.parametrize('field,value', [
    ('protocol_sha', ShareExchange601989.protocol_sha), ('source_sha', '0' * 64),
    ('release_date', pd.Timestamp('2025-09-15')), ('endpoint', 'nearest'),
])
def test_stock_protocol_cannot_be_relaxed_by_config(field, value):
    event = StockShareExchange601989()
    object.__setattr__(event, field, value)
    with pytest.raises(ValueError):
        ShareExchangeState(event, market())


def dividend(code=OLD, record='2025-09-03', ex='2025-09-04', pay='2025-09-05'):
    return dict(event_id='fixture-div-' + code, ts_code=code, record_date=pd.Timestamp(record),
                ex_date=pd.Timestamp(ex), pay_date=pd.Timestamp(pay), pay_session=pd.Timestamp(pay),
                cash_per_share=1., share_ratio=0., share_available_date=pd.Timestamp(ex), taxable_bonus_per_share=0.)


@pytest.mark.parametrize('kind,expected', [
    ('tax', 'NONZERO_TAX_BASIS'), ('pending', 'PENDING_ENTITLEMENT'),
    ('multiple', 'MULTIPLE_LOTS'),
])
def test_live_unsupported_lots_fail_closed(kind, expected):
    m = market([dividend()] if kind == 'tax' else
               [dividend(record='2025-09-02', ex='2025-09-05', pay='2025-09-08')] if kind == 'pending' else [])
    target = rows()
    if kind == 'multiple':
        target = [('2025-08-25', OLD, .1), *target]
    with pytest.raises(ValueError, match=expected):
        replay(m, policy(target), share_exchange=StockShareExchange601989(), **params())


def test_release_new_dividend_preserves_original_stock_tax_acquisition():
    m = market([dividend(NEW, '2025-09-16', '2025-09-17', '2025-09-18')])
    event = StockShareExchange601989()
    target = [('2025-09-01', OLD, .261), ('2025-09-18', OLD, 0.)]
    result = replay(m, policy(target), share_exchange=event, **params())
    k = audits(result, m, event)['selected_units']
    tax = result['tax_ledger'][result['tax_ledger'].ts_code.eq(NEW)]
    assert len(tax) == 1 and tax.quantity.iloc[0] == k
    assert tax.acquired.iloc[0] == pd.Timestamp('2025-09-02')
    assert tax.rate.iloc[0] == .2 and tax.tax_cny.iloc[0] == pytest.approx(k * .2)


def test_stock_q0_and_positive_floor0_are_distinct():
    m, event = market(), StockShareExchange601989()
    result = replay(m, policy([('2025-09-01', NEW, .1), ('2025-09-18', NEW, 0.)]),
                    share_exchange=event, **params())
    assert result['share_exchange_ledger'].empty and audits(result, m, event)['old_quantity'] == 0
    state = ShareExchangeState(event, m)
    lots = defaultdict(list)
    lots[OLD] = [Lot(OLD, 7, pd.Timestamp('2025-09-02'), pd.Timestamp('2025-09-03'))]
    with pytest.raises(ValueError, match='ZERO_SELECTED_UNITS'):
        state.capture(event.record_date, lots, {})


def test_stock_independent_fifo_rejects_corrupted_acquisition_or_transfers():
    m, event = market(), StockShareExchange601989()
    result = replay(m, policy(rows(closed_history=True)), share_exchange=event, **params())
    audits(result, m, event)
    bad = {key: value.copy(deep=True) for key, value in result.items()}
    bad['share_exchange_ledger']['acquired'] = pd.Timestamp('2025-08-26')
    with pytest.raises(Exception, match='acquired ancestry changed'):
        audit_share_exchange(bad, m, event)
    bad = {key: value.copy(deep=True) for key, value in result.items()}
    i = bad['share_exchange_ledger'].index[bad['share_exchange_ledger'].phase.eq('lock')][0]
    bad['share_exchange_ledger'].loc[i, 'noncash_transfers'] = '{}'
    with pytest.raises(Exception, match='transfer'):
        audit_share_exchange(bad, m, event)


def test_private_carrier_never_audits_an_old_missing_event_as_current_book():
    obj = object.__new__(carrier.StockExchangeMixin)
    with pytest.raises(ValueError, match='CURRENT_LEDGER_REQUIRED'):
        obj.audit({}, pd.DataFrame())


def test_private_carrier_cannot_disguise_the_known_positive_control_as_q0(monkeypatch):
    target = pd.DataFrame({'formation_date': [pd.Timestamp('2025-09-01')],
                           'ts_code': [OLD], 'target_weight': [.1]})
    class Original:
        def targets(self, key, direction):
            return target, {}
    class Instance(carrier.StockExchangeMixin, Original):
        pass
    obj = Instance()
    obj.keys, obj.target_directions = ['fixture'], {'control': 0}
    obj.initial_cash, obj.execution_units = 1_000_000., 'a_share_board_v1'
    obj.market, obj.stock_event = market(), StockShareExchange601989()
    obj.stock_binding = {'old_quantity': 22900}
    monkeypatch.setattr(carrier, 'audit_cash_account', lambda *args, **kw: {})
    monkeypatch.setattr(carrier, 'cash_sources', lambda *args, **kw: {})
    monkeypatch.setattr(carrier, 'audit_share_exchange', lambda *args, **kw: {'old_quantity': 0})
    with pytest.raises(AssertionError):
        obj.audit({'share_exchange_ledger': pd.DataFrame()}, target)


def test_private_carrier_pending_source_and_changed_direction_stop_before_cash_replay(monkeypatch):
    class Original:
        def targets(self, key, direction):
            return target, details
    class Instance(carrier.StockExchangeMixin, Original):
        pass
    target = pd.DataFrame([('2025-09-01', OLD, .1)],
                          columns=['formation_date', 'ts_code', 'target_weight'])
    details = {'receipt': pd.DataFrame({'formation_date': [pd.Timestamp('2025-09-01')]}),
               'decisions': pd.DatetimeIndex(['2025-09-01'])}
    obj = Instance()
    obj.keys, obj.target_directions = ['test'], {'control': 0}
    obj.stock_config = {'role': 'control', 'parent_source_admission_ref': None}
    def forbidden(*args, **kwargs):
        raise AssertionError('cash replay must not run before source gate')
    monkeypatch.setattr(carrier.cash_account, 'replay', forbidden)
    with pytest.raises(ValueError, match='SOURCE_PENDING_STOP'):
        obj.replay(target, details, cost=1., delay=1, withdrawal=False, account_id='fixture')
    changed = target.copy()
    changed.target_weight = .2
    with pytest.raises(AssertionError):
        obj.replay(changed, details, cost=1., delay=1, withdrawal=False, account_id='fixture')
    with pytest.raises(ValueError, match='SIX_ROLE_ONLY'):
        obj.replay(target, details, cost=2., delay=1, withdrawal=False, account_id='fixture')


def test_private_source_projection_binds_successor_even_without_positive_target():
    m = market([dividend(NEW, '2025-09-16', '2025-09-17', '2025-09-18')])
    class Original:
        def source_projection(self, key):
            values = {'execution/' + name: pd.DataFrame(array[:, :1], index=m.calendar, columns=[OLD])
                      for name, array in m.arrays.items()}
            values.update({'execution/stocks': [OLD], 'execution/actions': [],
                           'execution/suspensions': [], 'execution/delisted': {}, 'execution/pauses': {}})
            return values, m.calendar
    class Instance(carrier.StockExchangeMixin, Original):
        pass
    obj = Instance()
    obj.market, obj.stock_event, obj.stock_descriptor = m, StockShareExchange601989(), {'fixture': True}
    obj.start, obj.end = START, END
    result, _ = obj.source_projection('fixture')
    assert NEW in result['execution/open'] and result['execution/actions'] == m.actions
    for name, array in m.arrays.items():
        np.testing.assert_array_equal(result['execution/' + name][OLD], array[:, 0])
        np.testing.assert_array_equal(result['execution/' + name][NEW], array[:, 1])
