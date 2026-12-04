"""Independent funded-target checks for the first drawdown batch."""

from copy import deepcopy

import numpy as np
import pandas as pd

from quant_research_signal_runtime.trend_spiral import MECHANISMS
from quant_research_signals import trend_drawdown as dd
from quant_research_signals import trend_listed_industries as listed


def _values():
    dates = pd.bdate_range('2024-01-02', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    return {'prices': prices, 'amount': prices.copy(), 'observed': prices.notna(),
            'sessions': dates[399:401], 'decision_dates': dates[399:400],
            'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()}}


def _slope(values, code, old, recent=None):
    t = np.arange(len(values['prices']))
    log = old * t.astype(float)
    if recent is not None:
        log[380:] = log[379] + recent * (t[380:] - 379)
    values['prices'][code] = 10. * np.exp(log)


def _target(function, values):
    return function(values, role='probe').targets['probe'].loc[values['decision_dates']].iloc[0]


def test_registry_and_frozen_opponent_reproduction():
    assert all(MECHANISMS[fn.__name__] is fn for fn in dd.DRAWDOWN_RULES)
    values = _values()
    _slope(values, listed.FUTURE_METAL, .004)
    _slope(values, listed.FUTURE_CHEMICAL, .001)
    _slope(values, listed.METAL, .005)
    state = listed._prepare(values)
    day = values['decision_dates'][0]
    for equity_old, equity_recent, future_chemical in ((.005, None, .001),
                                                         (.005, -.001, .001),
                                                         (.005, -.001, .006)):
        _slope(values, listed.METAL, equity_old, equity_recent)
        _slope(values, listed.FUTURE_CHEMICAL, future_chemical)
        state = listed._prepare(values)
        frozen = _target(listed.trend_listed_metal_equity, values)
        pd.testing.assert_series_equal(dd._opponent(state, day)[0], frozen, check_names=False)
    future = deepcopy(values)
    future['prices'].iloc[400:] *= 100
    for function in dd.DRAWDOWN_RULES:
        pd.testing.assert_series_equal(_target(function, values), _target(function, future))


def test_same_chain_half_and_recent_divergence_have_distinct_funded_targets():
    values = _values()
    _slope(values, listed.FUTURE_METAL, .004)
    _slope(values, listed.FUTURE_CHEMICAL, .001)
    _slope(values, listed.METAL, .005)
    half = _target(dd.trend_drawdown_metal_half, values)
    assert half[listed.METAL] == .5 and half[listed.FUTURE_METAL] == .5
    assert _target(listed.trend_listed_metal_equity, values)[listed.METAL] == 1
    _slope(values, listed.FUTURE_METAL, .004, -.001)
    _slope(values, listed.METAL, .003, .001)
    assert _target(dd.trend_drawdown_metal_divergence, values)[listed.METAL] == 1
    assert _target(listed.trend_listed_cyclical_parent, values)[listed.FUTURE_METAL] == 1
    assert _target(listed.trend_listed_metal_equity, values)[listed.FUTURE_METAL] == 1


def test_independent_market_pair_and_class_breadth_controls():
    values = _values()
    _slope(values, '510300.SH', .005)
    _slope(values, '513500.SH', .006)
    _slope(values, '518880.SH', .002)
    _slope(values, listed.FUTURE_METAL, .001)
    pair = _target(dd.trend_drawdown_cross_market_pair, values)
    single = _target(dd.trend_drawdown_cross_market_single, values)
    assert pair['513500.SH'] == pair['518880.SH'] == .5
    assert single['513500.SH'] == 1
    breadth = _target(dd.trend_drawdown_cross_market_breadth, values)
    one = _target(dd.trend_drawdown_cross_market_one_class, values)
    assert breadth['510300.SH'] == breadth['513500.SH'] == .25
    assert breadth['518880.SH'] == .5
    assert one['510300.SH'] == one['513500.SH'] == .5
    assert breadth.sum() == one.sum() == pair.sum() == single.sum() == 1
    # A missing price inside a required window invalidates that class's mean.
    values['prices'].iat[350, values['prices'].columns.get_loc('513500.SH')] = np.nan
    invalidated = _target(dd.trend_drawdown_cross_market_breadth, values)
    assert invalidated['510300.SH'] == invalidated['513500.SH'] == 0
    assert invalidated['518880.SH'] == invalidated[listed.FUTURE_METAL] == .5


def test_gold_break_retains_half_commodity_and_matches_full_gold_control():
    values = _values()
    _slope(values, listed.FUTURE_METAL, .004, -.001)
    _slope(values, listed.FUTURE_CHEMICAL, .001)
    _slope(values, '518880.SH', .002)
    half = _target(dd.trend_drawdown_gold_break, values)
    full = _target(dd.trend_drawdown_gold_full, values)
    assert half[listed.FUTURE_METAL] == half['518880.SH'] == .5
    assert full['518880.SH'] == 1
    assert _target(listed.trend_listed_metal_equity, values)[listed.FUTURE_METAL] == 1
