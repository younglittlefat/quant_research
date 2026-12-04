"""Portable formation checks for the conditional market-confirmation rules."""

from copy import deepcopy

import numpy as np
import pandas as pd

from quant_research_signal_runtime.trend_spiral import (
    CALENDAR_CHECKED_RULES, LISTED_DOMAIN_RULES, MECHANISMS,
)
from quant_research_signals import trend_listed_industries as listed
from quant_research_signals import trend_market_confirmation as market


def _values():
    dates = pd.bdate_range('2024-01-02', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    return {'prices': prices, 'amount': prices.copy(),
            'observed': prices.notna(), 'sessions': dates[399:401],
            'decision_dates': dates[399:400],
            'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()}}


def _slope(values, code, old, recent=None, wave=0.):
    t = np.arange(len(values['prices']))
    logprice = old * t.astype(float) + wave * np.sin(.8 * t)
    if recent is not None:
        logprice[337:] = logprice[336] + recent * (t[337:] - 336)
    values['prices'][code] = 10 * np.exp(logprice)


def _target(function, values):
    return function(values, role='probe').targets['probe'].loc[values['decision_dates']].iloc[0]


def test_listed_role_routing_and_frozen_opponent_are_preserved():
    values = _values()
    _slope(values, listed.FUTURE_METAL, .004)
    _slope(values, listed.FUTURE_CHEMICAL, .001)
    _slope(values, listed.METAL, .005)
    day = values['decision_dates'][0]
    state = listed._prepare(values)
    opponent = _target(listed.trend_listed_metal_equity, values)
    pd.testing.assert_series_equal(listed.metal_equity_decision(state, day)[0], opponent,
                                   check_names=False)
    assert len(market.MARKET_CONFIRMATION_RULES) == 10
    for function in market.MARKET_CONFIRMATION_RULES:
        assert function in LISTED_DOMAIN_RULES and function in CALENDAR_CHECKED_RULES
        assert MECHANISMS[function.__name__] is function
        target = _target(function, values)
        assert target.index.tolist() == list(listed.SYMBOLS)
        assert target.ge(0).all() and target.sum() <= 1 + 1e-12
    future = deepcopy(values)
    future['prices'].iloc[400:] *= 2
    for function in market.MARKET_CONFIRMATION_RULES:
        pd.testing.assert_series_equal(_target(function, values), _target(function, future))


def test_commodity_participation_and_outside_metals_breadth_have_funded_controls():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .006, -.003)
    _slope(values, listed.FUTURE_METAL, .001)
    _slope(values, '518880.SH', .008)
    state = listed._prepare(values)
    day = values['decision_dates'][0]
    assert listed._cyclical(state, day)[0] == listed.FUTURE_CHEMICAL
    assert _target(market.trend_commodity_participation, values)['518880.SH'] == 1
    assert _target(listed.trend_listed_metal_equity, values)[listed.FUTURE_CHEMICAL] == 1

    groups = [key for key in sorted(listed.INDUSTRY_GROUPS) if key != market.METAL_GROUP]
    for key in groups[:6]:
        for code in listed.INDUSTRY_GROUPS[key]:
            _slope(values, code, .002)
    for key in groups[6:]:
        for code in listed.INDUSTRY_GROUPS[key]:
            _slope(values, code, -.002)
    for code in listed.INDUSTRY_GROUPS[market.METAL_GROUP]:
        _slope(values, code, .002)
    outside = _target(market.trend_industry_demand_confirmation, values)
    with_metals = _target(market.trend_industry_demand_all_control, values)
    assert outside['518880.SH'] == 1
    assert with_metals[listed.FUTURE_CHEMICAL] == 1


def test_loss_day_hedge_and_risk_budget_are_distinct_from_raw_controls():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .006, wave=.08)
    _slope(values, listed.FUTURE_METAL, .001)
    _slope(values, '518880.SH', .002)
    _slope(values, '513500.SH', .005, wave=.08)
    assert _target(listed.trend_listed_cyclical_parent, values)[listed.FUTURE_CHEMICAL] == 1
    hedge = _target(market.trend_commodity_conditional_hedge, values)
    raw = _target(market.trend_commodity_raw_hedge_control, values)
    assert hedge[listed.FUTURE_CHEMICAL] == raw[listed.FUTURE_CHEMICAL] == .5
    assert hedge['518880.SH'] == .5 and raw['513500.SH'] == .5
    budget = _target(market.trend_offensive_excess_downside_budget, values)
    total = _target(market.trend_offensive_total_rms_budget_control, values)
    assert .5 <= budget.sum() < 1 and .5 <= total.sum() <= 1
    assert budget.sum() != total.sum()


def test_sustained_market_selector_funds_valid_29_slot_targets():
    values = _values()
    _slope(values, '518880.SH', .003)
    _slope(values, '513500.SH', .004, wave=.08)
    for function in (market.trend_sustained_market_wealth,
                     market.trend_sustained_no_peak_control):
        target = _target(function, values)
        assert target.index.tolist() == list(listed.SYMBOLS)
        assert target.ge(0).all() and target.sum() in (0, 1)
