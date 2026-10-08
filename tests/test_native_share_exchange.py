"""C35 finite native lot and original-formation exchange fixtures (no campaigns)."""
from collections import defaultdict
from copy import deepcopy
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError
from quant_research.core.source_audit import cash_sources
from quant_research.markets.book import CashMarket, NativeShareExchange, TargetPolicy
from quant_research.markets.cash_account import Lot, exchange_lots, replay, transaction_cost
from quant_research.markets.trading_units import BOARD

OLD, NEW, OTHER = '600837.SH', '601211.SH', '000001.SZ'
PARENT = Path('D:/git/quant-research-period-coverage-20261006')


def event(**changes):
    base = NativeShareExchange('haitong-native-2025', OLD, NEW, '2025-03-04', '2025-03-17',
                               '.62', 10.41, '2025-02-25', '2025-03-14',
                               '2d902c32c4164a82e7e0abce6c2c9915f4b3c6f64bd9e109772ebf0f04fcedef',
                               'explicit_inherit_acquired_and_total_taxable_v1')
    return replace(base, **changes)


def fixture_market(enabled=True, pending_cash=False):
    days = pd.bdate_range('2024-06-28', '2025-04-01')
    close = np.tile([10.41, 17.2, 10.], (len(days), 1))
    close[days >= pd.Timestamp('2025-03-04'), 0] = np.nan
    arrays = {k: close.copy() for k in ('open', 'close', 'pre_close')}
    arrays['open'][days == pd.Timestamp('2024-07-01'), 0] = 8.5
    arrays['close'][days == pd.Timestamp('2024-07-01'), 0] = 8.53
    arrays['open'][days == pd.Timestamp('2024-12-25'), 0] = 11.5
    arrays['close'][days == pd.Timestamp('2024-12-25'), 0] = 11.42
    arrays.update(volume=np.full_like(close, 1e7), adv20=np.full_like(close, 1e9),
                  up_limit=np.tile([12., 20., 12.], (len(days), 1)),
                  down_limit=np.tile([7., 15., 8.], (len(days), 1)))
    actions = []
    for record, ex, pay, amount in [('2024-08-07', '2024-08-08', '2024-08-08', .1),
                                     ('2024-10-17', '2024-10-18', '2024-10-18', .03)]:
        actions.append(dict(event_id=record, ts_code=OLD, record_date=pd.Timestamp(record),
                            ex_date=pd.Timestamp(ex), pay_date=pd.Timestamp(pay), pay_session=pd.Timestamp(pay),
                            cash_per_share=amount, share_ratio=0., taxable_bonus_per_share=0.,
                            share_available_date=pd.Timestamp(ex)))
    if pending_cash:
        actions[-1]['pay_date'] = actions[-1]['pay_session'] = pd.Timestamp('2025-03-20')
    return CashMarket(days, [OLD, NEW, OTHER], {OLD, NEW, OTHER}, arrays, actions, [], set(),
                      {OLD: pd.Timestamp('2025-03-04')}, {}, (event(),) if enabled else ())


def targets(positive_old=False):
    initial_fee = transaction_cost(9100 * 8.5, pd.Timestamp('2024-07-01'), True, False)
    prior_nav = 1e6 - initial_fee + 9100 * (.13 + 10.41 - 8.5)
    allocation = 7500 * 11.5 + transaction_cost(7500 * 11.5, pd.Timestamp('2024-12-25'), True, False) + .01
    rows = [('2024-06-28', OLD, .078), ('2024-12-24', OLD, allocation / prior_nav),
            ('2025-03-27', OTHER, 0.)]
    if positive_old:
        rows += [('2025-03-06', OLD, .2), ('2025-03-20', OLD, .2)]
    return pd.DataFrame(rows, columns=['formation_date', 'ts_code', 'target_weight'])


def run(market=None, **kwargs):
    market = market or fixture_market()
    return replay(market, TargetPolicy(targets(**kwargs)), initial_cash=1e6,
                  start=market.calendar[0], end=market.calendar[-1], execution_units=BOARD)


def test_real_native_lot_shape_and_formation_clock_conserve_cash_tax_and_attribution():
    market = fixture_market()
    result = run(market)
    fills = result['orders'].query('fill_quantity != 0')
    assert fills.ts_code.tolist() == [OLD, OLD, NEW]
    assert fills.fill_quantity.tolist() == [9100, -1600, -4650]
    assert fills.trade_date.tolist() == list(pd.to_datetime(['2024-07-01', '2024-12-25', '2025-03-28']))
    assert fills.iloc[1].dividend_tax_cny == pytest.approx(20.8)
    assert fills.iloc[2].dividend_tax_cny == pytest.approx(97.5)  # Explicit unverified inheritance model.
    assert result['tax_ledger'].acquired.eq(pd.Timestamp('2024-07-01')).all()
    p = result['positions']; locked = p[p.ts_code.eq(OLD) & p.trade_date.between('2025-03-04', '2025-03-14')]
    assert locked.position_after.eq(7500).all() and locked.valuation_price.eq(10.41).all()
    assert not result['orders'].trade_date.eq(pd.Timestamp('2025-03-17')).any()
    transferred = result['corporate_actions'].query("phase.str.startswith('share_exchange')", engine='python')
    assert transferred.shares.tolist() == [-7500, 4650]
    assert transferred.cash.eq(0).all() and transferred.taxable_total_cny.tolist() == [-975., 975.]
    release = p[p.trade_date.eq(pd.Timestamp('2025-03-17'))].set_index('ts_code')
    assert release.loc[OLD, 'pnl_contribution_cny'] == 0
    assert release.loc[NEW, 'pnl_contribution_cny'] == pytest.approx(4650 * 17.2 - 7500 * 10.41)
    assert audit_cash_account(result, initial_cash=1e6, execution_units=BOARD)['status'] == 'passed'
    assert 'not certified' in cash_sources(result, market)['share_exchange_tax_qualification']


def test_no_future_new_price_backfill_and_lock_blocks_original_old_positive_target():
    m = fixture_market(); a = run(m, positive_old=True)
    changed = deepcopy(m); changed.arrays['close'][:, 1] *= 2
    b = run(changed, positive_old=True)
    for table in ('daily_equity', 'positions', 'orders', 'targets', 'accounting'):
        pd.testing.assert_frame_equal(a[table][a[table].trade_date.lt('2025-03-17')],
                                      b[table][b[table].trade_date.lt('2025-03-17')], check_exact=True)
    locked = a['orders'][a['orders'].ts_code.eq(OLD) & a['orders'].trade_date.ge('2025-03-04')]
    assert set(locked.status) == {'retired_old_positive_target'} and locked.fill_quantity.eq(0).all()
    assert set(a['targets'][a['targets'].ts_code.eq(OLD) & a['targets'].trade_date.ge('2025-03-04')].target_weight) == {.2}
    assert m.execution_block(pd.Timestamp('2025-03-04'), OLD, m.quote(pd.Timestamp('2025-03-04'), OLD)) == 'share_exchange_old_right_locked'


def test_pending_original_cash_receivable_is_paid_once_after_exchange():
    m = fixture_market(pending_cash=True); r = run(m)
    d = r['daily_equity'].set_index('trade_date')
    assert d.loc['2025-03-17', 'receivable_cny'] == 273.
    assert d.loc['2025-03-20', 'receivable_cny'] == 0.
    pay = r['corporate_actions'].query("event_id == '2024-10-17' and phase == 'pay_close'")
    assert pay.cash.tolist() == [273.]
    assert audit_cash_account(r, initial_cash=1e6, execution_units=BOARD)['status'] == 'passed'
    assert cash_sources(r, m)['status'] == 'passed'


def test_multi_lot_fifo_dates_total_basis_existing_new_and_unavailable_portion():
    e = event(); books = defaultdict(list)
    books[OLD] = [Lot(OLD, 5000, pd.Timestamp('2023-04-01'), pd.Timestamp('2023-04-03'), .1),
                  Lot(OLD, 2500, pd.Timestamp('2024-07-01'), pd.Timestamp('2025-03-20'), .19)]
    incumbent = Lot(NEW, 100, pd.Timestamp('2025-01-01'), pd.Timestamp('2025-01-02'), .2)
    books[NEW] = [incumbent]
    exchange_lots(books, e, e.release_date)
    assert books[NEW][0] is incumbent and incumbent.quantity == 100 and incumbent.taxable_per_share == .2
    assert [x.quantity for x in books[NEW]] == [100, 3100, 1550]
    assert sum(x.quantity * x.taxable_per_share for x in books[NEW]) == pytest.approx(995.)
    assert books[NEW][1].acquired == pd.Timestamp('2023-04-01')
    assert books[NEW][2].available == pd.Timestamp('2025-03-20')
    assert sum(x.quantity for x in books[OLD]) == 0
    assert exchange_lots(books, e, e.release_date) == []  # No duplicate allocation after consumption.


def test_tail_block_is_atomic_and_empty_account_creates_no_rights():
    books = defaultdict(list); e = event()
    books[OLD] = [Lot(OLD, 5000, e.lock_start, e.lock_start), Lot(OLD, 1, e.lock_start, e.lock_start)]
    with pytest.raises(EvidenceError, match='fractional lot'):
        exchange_lots(books, e, e.release_date)
    assert [x.quantity for x in books[OLD]] == [5000, 1] and not books[NEW]
    assert exchange_lots(defaultdict(list), e, e.release_date) == []
    with pytest.raises(EvidenceError, match='clock'):
        exchange_lots(books, e, e.lock_start)


@pytest.mark.parametrize('change', [dict(tax_model=''), dict(release_known_at='2025-03-18'), dict(last_old_price=0), dict(ratio='0')])
def test_unfrozen_or_future_event_is_rejected(change):
    with pytest.raises(EvidenceError):
        event(**change)


def test_duplicate_events_and_fake_old_carry_rejected():
    m = fixture_market(); m.share_exchanges = (event(), event())
    with pytest.raises(EvidenceError, match='duplicate'):
        m.__post_init__()
    m = fixture_market(); m.share_exchanges = (event(last_old_price=10.),)
    with pytest.raises(EvidenceError, match='then-known'):
        run(m)


def test_missing_release_quote_and_unrecognized_cross_right_are_rejected():
    m = fixture_market(); m.arrays['close'][m.day_index[event().release_date], 1] = np.nan
    with pytest.raises(EvidenceError, match='release-day close'):
        run(m)
    m = fixture_market(); m.actions[-1]['record_date'] = pd.Timestamp('2025-03-14')
    m.actions[-1]['ex_date'] = m.actions[-1]['share_available_date'] = pd.Timestamp('2025-03-18')
    m.actions[-1]['pay_date'] = m.actions[-1]['pay_session'] = pd.Timestamp('2025-03-20')
    with pytest.raises(EvidenceError, match='cross-exchange entitlement'):
        run(m)


def test_no_old_position_does_not_create_an_exchange_allocation():
    m = fixture_market()
    t = pd.DataFrame([['2024-06-28', OTHER, 0.]], columns=['formation_date','ts_code','target_weight'])
    r = replay(m, TargetPolicy(t), initial_cash=1e6, start=m.calendar[0], end=m.calendar[-1], execution_units=BOARD)
    assert r['corporate_actions'].empty and r['tax_ledger'].empty and r['positions'].empty
    assert r['daily_equity'].nav_cny.eq(1e6).all()
    assert cash_sources(r, m)['status'] == 'passed'


def test_independent_source_audit_rejects_modified_transfer_and_tax_basis():
    m = fixture_market(); r = run(m)
    for field, value in [('shares', 4600), ('taxable_total_cny', 0.), ('cash', 975.), ('acquired', pd.Timestamp('2025-03-17'))]:
        bad = deepcopy(r); rows = bad['corporate_actions']; rows.loc[rows.phase.eq('share_exchange_in'), field] = value
        with pytest.raises(EvidenceError):
            cash_sources(bad, m)


def test_no_events_all_seven_tables_exact_against_parent_unmodified_cash_engine():
    path = PARENT / 'src/quant_research/markets/cash_account.py'
    spec = importlib.util.spec_from_file_location('c35_parent_cash_baseline', path)
    baseline = importlib.util.module_from_spec(spec); sys.modules[spec.name] = baseline; spec.loader.exec_module(baseline)
    m = fixture_market(enabled=False)
    actual = run(m)
    expected = baseline.replay(m, TargetPolicy(targets()), initial_cash=1e6, start=m.calendar[0], end=m.calendar[-1], execution_units=BOARD)
    assert set(actual) == set(expected)
    for table in actual:
        pd.testing.assert_frame_equal(actual[table], expected[table], check_exact=True)


def test_existing_daily_policy_keeps_daily_requests_and_default_exact_tables():
    from quant_research.lanes.fire_reference import DailyCarryPolicy
    m = fixture_market(enabled=False)
    baseline = sys.modules.get('c35_parent_cash_baseline')
    if baseline is None:
        spec = importlib.util.spec_from_file_location('c35_parent_cash_baseline', PARENT / 'src/quant_research/markets/cash_account.py')
        baseline = importlib.util.module_from_spec(spec); sys.modules[spec.name] = baseline; spec.loader.exec_module(baseline)
    kwargs = dict(initial_cash=1e6, start='2024-07-01', end=m.calendar[-1], execution_units=BOARD)
    actual = replay(m, DailyCarryPolicy(targets()), **kwargs)
    expected = baseline.replay(m, DailyCarryPolicy(targets()), **kwargs)
    for table in actual:
        pd.testing.assert_frame_equal(actual[table], expected[table], check_exact=True)
    request_days = set(actual['orders'].trade_date)
    assert request_days == set(actual['daily_equity'].trade_date)
