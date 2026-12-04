"""Portable generated-input checks; no NAS, account, or research service."""

from copy import deepcopy

import numpy as np
import pandas as pd
from pandas.tseries.offsets import BDay

from quant_research_signals import trend_opportunity_followup as followup
from quant_research_signals import trend_listed_industries as listed
from quant_research_signals.trend_drawdown import trend_drawdown_gold_full


def _values():
    dates = pd.bdate_range('2024-01-02', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    nav = pd.DataFrame({'ann_date': dates + BDay(1), 'adj_nav': 10.}, index=dates)
    nav.index.name = 'nav_date'
    return {'prices': prices, 'amount': pd.DataFrame(100., index=dates, columns=listed.SYMBOLS),
            'observed': prices.notna(), 'sessions': dates[399:401],
            'decision_dates': dates[399:400],
            'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()},
            'published_nav': nav}


def _slope(values, code, daily, *, last20=None):
    t = np.arange(len(values['prices']), dtype=float)
    logp = daily * t
    if last20 is not None:
        logp[380:] = logp[379] + last20 * (t[380:] - 379)
    values['prices'][code] = 10 * np.exp(logp)


def _target(function, values):
    row = function(values, role='probe').targets['probe'].loc[values['decision_dates']].iloc[0]
    assert row.index.tolist() == list(listed.SYMBOLS)
    assert np.isfinite(row).all() and row.ge(0).all() and row.sum() <= 1 + 1e-12
    return row


def test_disjoint_nonindustrial_challenger_and_future_invariance():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .003)
    _slope(values, '513500.SH', .005)
    candidate = _target(followup.trend_full_nonindustrial_challenger, values)
    assert candidate['513500.SH'] == 1
    future = deepcopy(values)
    future['prices'].iloc[400:] *= 3
    future['amount'].iloc[400:] *= 4
    future['published_nav'].loc[future['published_nav'].index[400]:, 'adj_nav'] *= 5
    for function in followup.FOLLOWUP_RULES:
        pd.testing.assert_series_equal(_target(function, values), _target(function, future))


def test_actual_holding_close_break_rotates_to_rising_defensive_carrier():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .006, last20=-.010)
    _slope(values, followup.GOLD, .002)
    assert _target(listed.trend_listed_metal_equity, values)[listed.FUTURE_CHEMICAL] == 1
    candidate = _target(followup.trend_held_downside_breakout, values)
    cash = _target(followup.trend_held_breakout_cash_control, values)
    assert candidate[followup.GOLD] == 1 and cash.sum() == 0


def test_observed_cny_amount_confirms_22_unit_market_leader():
    values = _values()
    _slope(values, '513500.SH', .006)
    values['amount'].loc[values['amount'].index[380:400], '513500.SH'] = 1000.
    assert _target(followup.trend_market_liquidity_participation, values)['513500.SH'] == 1
    no_flow = deepcopy(values)
    no_flow['amount'].loc[no_flow['amount'].index[380:400], '513500.SH'] = 50.
    assert _target(followup.trend_market_liquidity_participation, no_flow).sum() == 0
    assert _target(followup.trend_market_price_leader_control, no_flow)['513500.SH'] == 1


def test_published_nav_premium_gate_requires_release_and_nav_growth():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .002)
    _slope(values, followup.GROWTH, .006)
    t = np.arange(len(values['published_nav']), dtype=float)
    values['published_nav']['adj_nav'] = 10 * np.exp(.007 * t)
    assert _target(followup.trend_nasdaq_nav_premium_challenger, values)[followup.GROWTH] == 1
    inflated = deepcopy(values)
    inflated['published_nav']['adj_nav'] = 10 * np.exp(.003 * t)
    assert _target(followup.trend_nasdaq_nav_premium_challenger, inflated)[followup.GROWTH] == 0
    assert _target(followup.trend_nasdaq_nav_only_control, inflated)[followup.GROWTH] == 1
    unreleased = deepcopy(values)
    unreleased['published_nav']['ann_date'] += BDay(10)
    assert _target(followup.trend_nasdaq_nav_premium_challenger, unreleased)[followup.GROWTH] == 0


def test_exhaustion_is_subset_of_existing_full_gold_trigger():
    values = _values()
    _slope(values, listed.FUTURE_CHEMICAL, .006, last20=-.010)
    _slope(values, followup.GOLD, .002)
    candidate = _target(followup.trend_commodity_surge_exhaustion, values)
    existing = _target(trend_drawdown_gold_full, values)
    assert candidate[followup.GOLD] == existing[followup.GOLD] == 1
    no_surge = deepcopy(values)
    _slope(no_surge, listed.FUTURE_CHEMICAL, .001, last20=-.001)
    # The existing gold trigger can remain eligible when the half-surge gate is not.
    candidate = _target(followup.trend_commodity_surge_exhaustion, no_surge)
    existing = _target(trend_drawdown_gold_full, no_surge)
    assert candidate[followup.GOLD] <= existing[followup.GOLD]
