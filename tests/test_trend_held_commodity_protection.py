"""Portable exact-policy and false-holding checks for the ninth rule."""

from copy import deepcopy

import numpy as np
import pandas as pd

from quant_research_signals import trend_held_commodity_protection as ninth
from quant_research_signals import trend_listed_industries as listed
from quant_research_signals.trend_market_confirmation import trend_commodity_conditional_hedge


def _values():
    dates = pd.bdate_range('2024-01-02', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    return {'prices': prices, 'amount': pd.DataFrame(100., index=dates, columns=listed.SYMBOLS),
            'observed': prices.notna(), 'sessions': dates[399:401],
            'decision_dates': dates[399:400],
            'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()}}


def _slope(values, code, daily, *, wave=0.):
    t = np.arange(len(values['prices']))
    values['prices'][code] = 10 * np.exp(daily * t + wave * np.sin(.8 * t))


def _target(function, values):
    return function(values, role='probe').targets['probe'].loc[values['decision_dates']].iloc[0]


def test_held_positive_Q_commodity_reuses_exact_R84_03_hedge():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .006, wave=.08)
    _slope(values, listed.FUTURE_METAL, .001)
    _slope(values, '513500.SH', .002)
    incumbent = _target(listed.trend_listed_metal_equity, values)
    assert incumbent[listed.FUTURE_CHEMICAL] == 1
    candidate = _target(ninth.trend_held_commodity_protection, values)
    existing = _target(trend_commodity_conditional_hedge, values)
    pd.testing.assert_series_equal(candidate, existing)
    assert candidate['513500.SH'] == .5
    future = deepcopy(values)
    future['prices'].iloc[400:] *= 3
    pd.testing.assert_series_equal(candidate, _target(ninth.trend_held_commodity_protection, future))


def test_metal_equity_substitution_keeps_exact_incumbent():
    values = _values()
    _slope(values, listed.FUTURE_METAL, .004, wave=.08)
    _slope(values, listed.FUTURE_CHEMICAL, .001)
    _slope(values, listed.METAL, .006)
    _slope(values, '513500.SH', .002)
    incumbent = _target(listed.trend_listed_metal_equity, values)
    assert incumbent[listed.METAL] == 1
    pd.testing.assert_series_equal(_target(ninth.trend_held_commodity_protection, values), incumbent)


def test_fallback_holding_same_symbol_without_Q_winner_does_not_call_hedge(monkeypatch):
    fallback = listed._single(listed.FUTURE_CHEMICAL)
    monkeypatch.setattr(ninth, 'metal_equity_decision',
                        lambda _state, _day: (fallback, {}, None, (fallback, {}), False))
    def forbidden(*_args, **_kwargs):
        raise AssertionError('hedge reached without a ranked Q winner')
    monkeypatch.setattr(ninth, '_hedge', forbidden)
    target, facts = ninth._held_commodity_protection({}, pd.Timestamp('2024-01-02'))
    pd.testing.assert_series_equal(target, fallback)
    assert facts['actual_q_holding'] is False
