from pathlib import Path

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service.historical_trend_legacy import _module
from quant_research_backtest_service.trend_opening_policy import corrected_engine, opening_policy, prepare_account_engine
from quant_research.markets import trend_account
from quant_research.continuity.period_coverage import opening_cash_start


DATES = ['2024-01-16', '2024-01-17']
CODE = '510300.SH'


def quotes(**updates):
    row = {'ts_code': CODE, 'open': 1.0, 'observed_open': 1.0, 'pre_close': 1.0,
           'close': 1.0, 'high': 1.01, 'low': .99, 'volume_shares': 10000,
           'up_limit': 1.1, 'down_limit': .90, 'opening_halt': False,
           'full_session_halt': False, 'valuation_only': False}
    return pd.DataFrame([dict(row, trade_date=DATES[0]), dict(row, trade_date=DATES[1], **updates)])


@pytest.mark.parametrize(('inputs', 'side', 'price', 'expect'), [
    ({'opening_halt': True, 'valuation_only': True, 'observed_open': 1.099}, 'buy', 1.0005, 'known_opening_halt'),
    ({'observed_open': float('nan')}, 'buy', 1.0005, 'observed_open_missing_or_mismatch'),
    ({'up_limit': float('nan')}, 'buy', 1.0005, 'opening_price_band_missing_or_invalid'),
    ({'open': 1.02, 'observed_open': 1.02, 'up_limit': 1.02}, 'buy', 1.02051, 'opening_price_at_directional_limit'),
    ({'open': 1.02, 'observed_open': 1.02, 'up_limit': 1.02}, 'sell', 1.01949, None),
    ({'up_limit': 1.00049}, 'buy', 1.0005, 'opening_model_price_outside_band'),
    ({'pre_close': .91}, 'buy', 1.0005, 'opening_gap_risk_guard'),
    ({'up_limit': .999}, 'sell', .9995, 'observed_open_outside_price_band'),
])
def test_observed_open_source_evidence_inputs(inputs, side, price, expect):
    source = quotes(**inputs)
    assert opening_policy(source, DATES)(source.iloc[1], side, price) == expect


def test_valuation_row_requires_independent_halt_flag():
    with pytest.raises(EvidenceError, match='valuation flags disagree'):
        opening_policy(quotes(valuation_only=True), DATES)


def test_later_same_day_volume_and_range_cannot_change_opening_orders():
    path = Path(__file__).resolve().parents[1] / 'tools' / 'trend_account.py'
    original = _module('_frozen_trend_account_test', path)

    def decide(day, portfolio):
        return {'orders': [{'symbol': CODE, 'action': 'buy', 'shares': 100}],
                'target_portfolio': {'target_positions': {CODE: {'target_weight': .1}}}}

    before = quotes()
    after = quotes(high=1.0, low=1.0, volume_shares=0)
    tables, _ = original.replay(after, [], DATES, decide, initial_cash=100000.)
    assert tables['fills'].reason.tolist() == ['conservative_daily_bar_guard']
    outcomes = []
    for market in (before, after):
        corrected = corrected_engine(original, opening_policy(market, DATES), market)
        tables, _ = corrected.replay(market, [], DATES, decide, initial_cash=100000.)
        assert corrected.audit(tables, market, [], cost=1., initial_cash=100000.)['status'] == 'passed'
        outcomes.append(tables)
    assert outcomes[0]['fills'].fill_quantity.tolist() == [100]
    for name, table in outcomes[0].items():
        pd.testing.assert_frame_equal(table, outcomes[1][name], check_exact=True)


def test_current_account_opening_guard_ignores_full_day_fields_and_audits_rejections():
    def decide(day, portfolio):
        return {'orders': [{'symbol': CODE, 'action': 'buy', 'shares': 100}],
                'target_portfolio': {'target_positions': {CODE: {'target_weight': .1}}}}

    outcomes = []
    for market in (quotes(), quotes(high=1.0, low=1.0, volume_shares=0)):
        guard = opening_policy(market, DATES)
        prepared = trend_account.PreparedQuotes(market, DATES)
        tables, review = trend_account.replay(market, [], DATES, decide, initial_cash=100000.,
                                              prepared=prepared, opening_rejection=guard)
        assert review['status'] == 'passed'
        assert tables['fills'].fill_quantity.tolist() == [100]
        outcomes.append(tables)
    for name in outcomes[0]:
        pd.testing.assert_frame_equal(outcomes[0][name], outcomes[1][name], check_exact=True)

    blocked = quotes(opening_halt=True, valuation_only=True)
    guard = opening_policy(blocked, DATES)
    books, _ = trend_account.replay(blocked, [], DATES, decide, initial_cash=100000., opening_rejection=guard)
    assert books['fills'].reason.tolist() == ['known_opening_halt']
    altered = {name: table.copy() for name, table in books.items()}
    altered['fills'].loc[0, 'reason'] = 'filled'
    with pytest.raises(AssertionError):
        trend_account.audit(altered, blocked, [], cost=1., initial_cash=100000., opening_rejection=guard)


def test_empty_first_signal_keeps_independently_funded_opening_cash():
    market = quotes()
    def empty(day, portfolio):
        return {'orders': [], 'target_portfolio': {'target_positions': {}}}
    books, review = trend_account.replay(market, [], DATES, empty, initial_cash=100000.,
                                         opening_rejection=opening_policy(market, DATES))
    assert review['status'] == 'passed'
    assert opening_cash_start(books, {'initial_cash': 100000.})


def test_prepared_frozen_market_preserves_frames_and_independent_audit():
    path = Path(__file__).resolve().parents[1] / 'tools' / 'trend_account.py'
    original = _module('_frozen_trend_prepared_test', path)
    first = quotes()
    second = quotes(close=1.01)
    prepared = prepare_account_engine(original, first, second)

    def decide(day, portfolio):
        return {'orders': [{'symbol': CODE, 'action': 'buy', 'shares': 100}],
                'target_portfolio': {'target_positions': {CODE: {'target_weight': .1}}}}

    for market in (first, second, first):
        expected, expected_audit = original.replay(market, [], DATES, decide, initial_cash=100000.)
        actual, actual_audit = prepared.replay(market, [], DATES, decide, initial_cash=100000.)
        for name, table in expected.items():
            pd.testing.assert_frame_equal(actual[name], table, check_exact=True)
        assert prepared.audit(actual, market, [], cost=1., initial_cash=100000.) == actual_audit == expected_audit
    with pytest.raises(AssertionError):
        prepared.audit(actual, second, [], cost=1., initial_cash=100000.)


def test_event_index_preserves_source_order_on_overlapping_dates():
    from quant_research.markets.trend_account import _event_days

    dates = ['2024-01-02', '2024-01-03', '2024-01-05']
    events = [
        dict(kind='cash_dividend', symbol='B', ex_date='2024-01-01', record_date=dates[1], pay_date='2024-01-06'),
        dict(kind='split', symbol='A', ex_date=dates[1]),
        dict(kind='cash_dividend', symbol='A', ex_date=dates[1], record_date=dates[0], pay_date=dates[1]),
    ]
    acting, closing, accruing = _event_days(events, dates)
    assert acting[dates[1]] == events[1:]
    assert [e for e, _ in closing[dates[0]]] == [events[0], events[2]]
    assert closing[dates[1]] == [(events[0], 'B_2024-01-01')]
    assert all(keys == ['B_2024-01-01'] for keys in accruing.values())
