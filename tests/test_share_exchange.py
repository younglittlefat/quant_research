"""Frozen 601989 event fixtures plus independent default-engine equivalence."""
from collections import defaultdict
from dataclasses import FrozenInstanceError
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
from quant_research.markets import cash_account
from quant_research.markets.cash_account import Lot, replay
from quant_research.markets.book import CashMarket
from quant_research.markets.share_exchange import ShareExchange002013, ShareExchange601989, ShareExchangeState, LEDGER_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
_path = ROOT/'tools/research/all-lane-period-coverage-20261006/pilot-fire/c91/native_fixture_checks.py'
_spec = importlib.util.spec_from_file_location('c91_cash_fixture', _path)
fx = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = fx
_spec.loader.exec_module(fx)


def test_imports_use_this_checkout():
    assert Path(cash_account.__file__).resolve() == ROOT/'src/quant_research/markets/cash_account.py'


@pytest.mark.parametrize('daily_carry', [False, True])
def test_fire_adapters_preserve_all_tables_and_run_complete_exchange_audit(daily_carry):
    from quant_research.core.admission import DecisionClock
    from quant_research.lanes.fire_reference import FIREReference
    from quant_research.lanes.fire_complements import FIRERound6
    cls = FIREReference if daily_carry else FIRERound6
    adapter = object.__new__(cls)
    adapter.market = fx.market()
    adapter.initial_cash = 100000.
    adapter.start, adapter.end = '2025-09-02', fx.END
    adapter.execution_units = 'round_lot_100'
    adapter.clock = DecisionClock()
    adapter.required_instruments = ()
    adapter.share_exchange = ShareExchange601989()
    exit_signal = '2025-09-04' if daily_carry else '2025-09-18'
    targets = pd.DataFrame([('2025-09-01', fx.OLD, .261), (exit_signal, fx.OLD, 0.)],
                           columns=['formation_date', 'ts_code', 'target_weight'])
    details = {'receipt': pd.DataFrame({'formation_date': pd.to_datetime(targets.formation_date)})}
    result, audit = adapter.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='fixture')
    assert set(result) == set(FIREReference.account_tables) | {'share_exchange_ledger'}
    assert audit['share_exchange']['old_quantity'] == 2600
    assert audit['share_exchange']['selected_units'] == 348
    assert 'sources' in audit
    exits = result['orders'].query('ts_code == @fx.NEW and fill_quantity < 0')
    assert len(exits) == 1 and exits.fill_quantity.iloc[0] == -348
    assert exits.trade_date.iloc[0] == pd.Timestamp('2025-09-16' if daily_carry else '2025-09-19')


@pytest.mark.parametrize('cost,withdrawal,delay,execution_units', [
    (1., False, 1, 'round_lot_100'), (2., True, 1, 'round_lot_100'),
    (1., False, 2, 'a_share_board_v1'), (2., True, 2, 'a_share_board_v1')])
def test_default_seven_tables_exact_against_frozen_independent_source(cost, withdrawal, delay, execution_units):
    m = fx.market([fx.div(record='2025-09-03', ex='2025-09-04', pay='2025-09-05')])
    rows = [('2025-09-01', fx.OLD, .5), ('2025-09-05', fx.OLD, 0.)]
    params = dict(initial_cash=100000., start=fx.START, end=fx.END,
                  cost_multiple=cost, withdrawal=withdrawal, delay=delay, execution_units=execution_units)
    expected = fx.original(m, fx.policy(rows), **params)
    actual = replay(m, fx.policy(rows), **params)
    assert list(actual) == fx.TABLES
    for table in fx.TABLES:
        assert_frame_equal(expected[table], actual[table], check_exact=True)
    assert actual['tax_ledger'].tax_cny.sum() > 0
    assert actual['corporate_actions'].phase.eq('pay_close').any()
    assert actual['orders'].fee_cny.sum() > 0
    if withdrawal:
        assert actual['daily_equity'].withdrawal_cny.sum() > 0
    audit_cash_account(actual, initial_cash=100000., execution_units=execution_units)
    cash_sources(actual, m, cost)


@pytest.mark.parametrize('short_start,successor_missing', [(False, False), (True, False), (False, True)])
def test_zero_old_exposure_is_empty_event_without_requiring_successor_quotes(short_start, successor_missing):
    m = fx.market()
    if successor_missing:
        m = CashMarket(m.calendar, [fx.OLD], {fx.OLD},
                       {key: value[:, :1] for key, value in m.arrays.items()}, [], [], set(), {}, {})
        rows = [('2025-09-01', fx.OLD, 0.)]
    else:
        rows = [('2025-09-04' if short_start else '2025-09-01', fx.NEW, .3),
                ('2025-09-18', fx.NEW, 0.)]
    start = '2025-09-05' if short_start else fx.START
    params = dict(initial_cash=100000., start=start, end=fx.END)
    original = fx.original(m, fx.policy(rows), **params)
    result = replay(m, fx.policy(rows), share_exchange=ShareExchange601989(), **params)
    for table in fx.TABLES:
        assert_frame_equal(original[table], result[table][original[table].columns], check_exact=True)
    assert result['share_exchange_ledger'].empty
    assert list(result['share_exchange_ledger']) == LEDGER_COLUMNS
    assert result['daily_equity'].rights_market_value_cny.eq(0).all()
    audit_cash_account(result, initial_cash=100000.)
    cash_sources(result, m)
    assert audit_share_exchange(result, m, ShareExchange601989())['old_quantity'] == 0


@pytest.mark.parametrize('date,reason', [
    ('2025-09-04', 'EXCHANGE_RECORD_NOT_CAPTURED'),
    ('2025-09-05', 'EXCHANGE_EFFECTIVE_SESSION_MISSING'),
    ('2025-09-16', 'EXCHANGE_RELEASE_SESSION_MISSING')])
def test_positive_event_rejects_missing_clock_session(date, reason):
    m = fx.market()
    selected = m.calendar != pd.Timestamp(date)
    m = CashMarket(m.calendar[selected], m.codes, m.stocks,
                   {key: value[selected] for key, value in m.arrays.items()}, [], [], set(), {}, {})
    with pytest.raises(ValueError, match=reason):
        fx.run(m, [('2025-09-01', fx.OLD, .261)], ShareExchange601989())


def test_only_endpoint_is_constructor_selectable_and_state_revalidates_identity():
    with pytest.raises(TypeError):
        ShareExchange601989(release_date=pd.Timestamp('2025-09-15'))
    event = ShareExchange601989()
    with pytest.raises(FrozenInstanceError):
        event.endpoint = 'ceil'
    object.__setattr__(event, 'source_sha', '0'*64)
    with pytest.raises(ValueError, match='FROZEN_SOURCE_IDENTITY'):
        ShareExchangeState(event, fx.market())
    with pytest.raises(ValueError, match='ENDPOINT_UNSUPPORTED'):
        ShareExchangeState(ShareExchange601989('nearest'), fx.market())
    class ChangedEvent(ShareExchange601989):
        def validate(self):
            pass
    with pytest.raises(ValueError, match='EVENT_UNSUPPORTED'):
        ShareExchangeState(ChangedEvent(), fx.market())


@pytest.mark.parametrize('endpoint,units', [('floor', 2060), ('ceil', 2061)])
def test_aviation_exchange_preserves_its_own_integer_ratio_and_release(endpoint, units):
    event = ShareExchange002013(endpoint)
    dates = pd.DatetimeIndex(['2023-03-14', '2023-03-15', '2023-03-16', '2023-03-17',
                              '2023-03-20', '2023-04-19', '2023-04-20'])
    codes = [event.old_code, event.new_code]
    example = fx.market()
    market = CashMarket(dates, codes, set(codes),
                        {key: value[:len(dates)] for key, value in example.arrays.items()}, [], [], set(), {}, {})
    targets = [('2023-03-14', event.old_code, .311), ('2023-03-16', event.old_code, 0.)]
    accounts = replay(
        market, fx.policy(targets), start='2023-03-15', end='2023-04-20',
        initial_cash=100_000., share_exchange=event,
    )
    observed = audit_share_exchange(accounts, market, event)
    assert observed['old_quantity'] == 3100 and observed['selected_units'] == units
    phases = accounts['share_exchange_ledger']
    locked = phases[phases.phase.eq('lock')].iloc[0]
    released = phases[phases.phase.eq('release')].iloc[0]
    assert locked.old_share_adjustment == -3100 and locked.rights_after == units
    assert released.trade_date == event.release_date and released.new_share_adjustment == units
    assert phases.cash_delta.eq(0).all()


def test_zero_selected_positive_lot_rejected_without_treating_no_holdings_as_error():
    state = ShareExchangeState(ShareExchange601989(), fx.market())
    lots = defaultdict(list)
    lots[fx.OLD] = [Lot(fx.OLD, 7, pd.Timestamp('2025-08-01'), pd.Timestamp('2025-08-04'), 0.)]
    with pytest.raises(ValueError, match='ZERO_SELECTED_UNITS'):
        state.capture(pd.Timestamp('2025-09-04'), lots, {})
    assert not state.ledger


def test_event_does_not_enable_theoretical_liquidity_mode():
    with pytest.raises(ValueError, match='real liquidity mode'):
        replay(fx.market(), fx.policy([('2025-09-01', fx.OLD, .261)]),
               start=fx.START, end=fx.END, share_exchange=ShareExchange601989(),
               liquidity_mode='theoretical_treasury')


def test_independent_audit_rejects_extra_phase_and_empty_event_asset_annotation():
    m = fx.market()
    result = fx.run(m, [('2025-09-01', fx.OLD, .261)], ShareExchange601989())
    result['share_exchange_ledger'] = pd.concat([
        result['share_exchange_ledger'], result['share_exchange_ledger'].iloc[[-1]]], ignore_index=True)
    with pytest.raises(Exception, match='release clock|ledger phase'):
        audit_share_exchange(result, m, ShareExchange601989())
    empty = fx.run(m, [('2025-09-01', fx.NEW, .3)], ShareExchange601989())
    empty['daily_equity'].loc[0, 'rights_market_value_cny'] = 1.
    with pytest.raises(Exception, match='empty event noncash value'):
        audit_share_exchange(empty, m, ShareExchange601989())


def test_security_exposure_is_not_a_sellability_claim():
    m = fx.market()
    result = fx.run(m, [('2025-09-01', fx.OLD, .261), ('2025-09-01', fx.NEW, .021)], ShareExchange601989())
    daily = result['daily_equity'].set_index('trade_date')
    # Newly bought successor stock is T+1 unavailable but contributes to securities exposure.
    assert daily.loc[pd.Timestamp('2025-09-02')].security_exposure > 0
    assert daily.loc[pd.Timestamp('2025-09-05')].security_exposure > 0
    assert daily.loc[pd.Timestamp('2025-09-05')].rights_market_value_cny > 0
    np.testing.assert_array_equal(daily.security_exposure,
                                  daily.security_market_value_cny/daily.nav_cny)


def test_release_is_sellable_on_release_day_at_real_open_not_rights_mark():
    m = fx.market()
    result = fx.run(m, [('2025-09-01', fx.OLD, .261), ('2025-09-15', fx.OLD, 0.)],
                    ShareExchange601989())
    sale = result['orders'][result['orders'].ts_code.eq(fx.NEW) & result['orders'].fill_quantity.lt(0)]
    assert len(sale) == 1 and sale.fill_quantity.iloc[0] == -348
    assert sale.trade_date.iloc[0] == pd.Timestamp('2025-09-16')
    assert sale.execution_price.iloc[0] == m.quote(pd.Timestamp('2025-09-16'), fx.NEW)['open']
    audit_cash_account(result, initial_cash=100000.)
    cash_sources(result, m)
    audit_share_exchange(result, m, ShareExchange601989())


def test_positive_event_needs_real_successor_even_when_not_in_targets():
    m = fx.market()
    m = CashMarket(m.calendar, [fx.OLD], {fx.OLD},
                   {key: value[:, :1] for key, value in m.arrays.items()}, [], [], set(), {}, {})
    with pytest.raises(ValueError, match='EXCHANGE_NEW_INSTRUMENT_MISSING'):
        fx.run(m, [('2025-09-01', fx.OLD, .261)], ShareExchange601989())
