"""Generated-input checks for the separately specified post-R84 supplement."""

from copy import deepcopy

import numpy as np
import pandas as pd

from quant_research_signals import trend_industrial_opportunity as supplement
from quant_research_signals import trend_listed_industries as listed
from quant_research_signals.trend_market_confirmation import trend_commodity_conditional_hedge


def _values():
    dates = pd.bdate_range('2024-01-02', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    return {'prices': prices, 'amount': pd.DataFrame(100., index=dates, columns=listed.SYMBOLS),
            'observed': prices.notna(), 'sessions': dates[399:401],
            'decision_dates': dates[399:400],
            'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()}}


def _log_price(values, code, daily, *, last20=None):
    t = np.arange(len(values['prices']), dtype=float)
    logp = daily * t
    if last20 is not None:
        logp[380:] = logp[379] + last20 * (t[380:] - 379)
    values['prices'][code] = 10 * np.exp(logp)


def _target(function, values):
    result = function(values, role='probe')
    row = result.targets['probe'].loc[values['decision_dates']].iloc[0]
    assert row.index.tolist() == list(listed.SYMBOLS)
    assert np.isfinite(row).all() and row.ge(0).all() and row.sum() <= 1 + 1e-12
    return row


def test_downside_expansion_is_an_exact_subgate_of_R84_03():
    values = _values()
    _log_price(values, listed.FUTURE_CHEMICAL, .005, last20=-.008)
    _log_price(values, '513500.SH', .002)
    candidate = _target(supplement.trend_conditional_hedge_risk_expansion, values)
    old_hedge = _target(trend_commodity_conditional_hedge, values)
    pd.testing.assert_series_equal(candidate, old_hedge)
    no_expansion = _values()
    t = np.arange(len(no_expansion['prices']), dtype=float)
    daily = np.full(len(t), .003)
    daily[317:380:2] = -.020
    daily[318:380:2] = .030
    daily[380:400] = .001
    no_expansion['prices'][listed.FUTURE_CHEMICAL] = 10 * np.exp(np.cumsum(daily))
    _log_price(no_expansion, '513500.SH', .002)
    assert _target(trend_commodity_conditional_hedge, no_expansion)['513500.SH'] == .5
    pd.testing.assert_series_equal(
        _target(supplement.trend_conditional_hedge_risk_expansion, no_expansion),
        _target(listed.trend_listed_metal_equity, no_expansion))


def test_joint_industrial_retreat_uses_stronger_nonindustrial_trend_or_cash():
    values = _values()
    _log_price(values, listed.FUTURE_CHEMICAL, .006, last20=-.010)
    _log_price(values, listed.FUTURE_METAL, .005, last20=-.009)
    _log_price(values, '513500.SH', .003)
    candidate = _target(supplement.trend_joint_industrial_reversal, values)
    cash = _target(supplement.trend_joint_industrial_cash_control, values)
    assert candidate['513500.SH'] == 1 and cash.sum() == 0
    future = deepcopy(values)
    future['prices'].iloc[400:] *= 2
    for function in supplement.INDUSTRIAL_OPPORTUNITY_RULES:
        pd.testing.assert_series_equal(_target(function, values), _target(function, future))


def test_growth_fallback_and_two_exact_ablations():
    values = _values()
    _log_price(values, '159941.SZ', .006)
    _log_price(values, '518880.SH', .002)
    candidate = _target(supplement.trend_industrial_protection_and_growth, values)
    protected = _target(supplement.trend_industrial_protection_only_control, values)
    unhedged = _target(supplement.trend_nonindustrial_growth_only_control, values)
    old = _target(trend_commodity_conditional_hedge, values)
    assert candidate['159941.SZ'] == unhedged['159941.SZ'] == 1
    pd.testing.assert_series_equal(protected, old)
    industrial = _values()
    _log_price(industrial, listed.FUTURE_CHEMICAL, .006, last20=-.010)
    _log_price(industrial, '513500.SH', .002)
    pd.testing.assert_series_equal(
        _target(supplement.trend_industrial_protection_and_growth, industrial),
        _target(trend_commodity_conditional_hedge, industrial))
    pd.testing.assert_series_equal(
        _target(supplement.trend_nonindustrial_growth_only_control, industrial),
        _target(listed.trend_listed_metal_equity, industrial))
