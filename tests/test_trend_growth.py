"""Independent synthetic counterexamples for the frozen Round 79 growth rules."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_growth as growth
from quant_research_signal_runtime import trend_growth_sources


CN, GOLD, US, NDX = '510300.SH', '518880.SH', '513500.SH', '159941.SZ'


def _values(n=420, formation=399):
    dates = pd.bdate_range('2024-01-02', periods=n)
    symbols = growth.NINE_SYMBOLS
    prices = pd.DataFrame(10., index=dates, columns=symbols)
    nav_dates = pd.DatetimeIndex(dates, name='nav_date')
    nav = pd.DataFrame({'ann_date': pd.Series(dates, index=nav_dates).shift(-1).values,
                        'adj_nav': 10. * np.ones(n)}, index=nav_dates)
    return {'prices': prices, 'amount': pd.DataFrame(100., index=dates, columns=symbols),
            'observed': pd.DataFrame(True, index=dates, columns=symbols),
            'opening_halts': pd.DataFrame(False, index=dates, columns=symbols, dtype='boolean'),
            'published_nav': nav,
            'sessions': dates[formation:formation + 2],
            'decision_dates': dates[formation:formation + 1]}


def _slope(values, code, daily):
    values['prices'][code] = 10. * np.exp(daily * np.arange(len(values['prices'])))


def _held(fn, values):
    result = fn(values, role='probe')
    return [row[row.gt(0)].to_dict() for _, row in
            result.targets['probe'].loc[values['decision_dates']].iterrows()]


def test_exported_roles_and_exact_20_session_clock():
    names = {fn.__name__ for fn in growth.GROWTH_RULES}
    assert len(growth.GROWTH_RULES) == len(names) == 14
    assert names == {f'trend_growth_{slug}' for slug in (
        'separate_growth', 'growth_in_equity', 'growth_gold', 'pair_equal',
        'growth_hold', 'gold_hold', 'bear_repair', 'repair_sp500',
        'opening_access', 'access_cash', 'price_leader9', 'published_nav',
        'released_market_rank', 'passive9')}
    values = _values()
    values['decision_dates'] = values['sessions'][1:]
    with pytest.raises(ValueError, match='formation dates'):
        _held(growth.trend_growth_passive9, values)


def test_growth_as_fifth_class_vs_diluted_equity_and_missing_member():
    values = _values()
    for code in (CN, '159920.SZ', '513520.SH', US):
        _slope(values, code, .001)
    _slope(values, GOLD, .002)
    _slope(values, NDX, .004)
    assert _held(growth.trend_growth_separate_growth, values) == [{NDX: 1.}]
    assert _held(growth.trend_growth_growth_in_equity, values) == [{GOLD: 1.}]
    values['observed'].loc[values['decision_dates'][0], NDX] = False
    assert _held(growth.trend_growth_separate_growth, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_growth_in_equity, values) == [{GOLD: 1.}]


def test_class_tie_uses_frozen_order_and_equal_positive_members_only():
    values = _values()
    for code in (CN, '159920.SZ', '513520.SH', US, GOLD, NDX):
        _slope(values, code, .002)
    assert _held(growth.trend_growth_separate_growth, values) == [
        {CN: .25, '159920.SZ': .25, '513520.SH': .25, US: .25}]
    # A negative equity constituent dilutes its class score, but is not held.
    _slope(values, CN, -.001)
    assert _held(growth.trend_growth_growth_in_equity, values) == [{GOLD: 1.}]


def test_growth_gold_rank_equal_set_and_first_visible_hold():
    values = _values()
    _slope(values, GOLD, .001)
    _slope(values, NDX, .003)
    assert _held(growth.trend_growth_growth_gold, values) == [{NDX: 1.}]
    assert _held(growth.trend_growth_pair_equal, values) == [{NDX: .5, GOLD: .5}]
    values['observed'].loc[values['prices'].index[300], NDX] = False
    assert _held(growth.trend_growth_growth_gold, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_pair_equal, values) == [{GOLD: 1.}]
    values['observed'].loc[values['decision_dates'][0], NDX] = False
    assert _held(growth.trend_growth_growth_hold, values) == [{}]
    assert _held(growth.trend_growth_gold_hold, values) == [{GOLD: 1.}]
    values['observed'].loc[values['decision_dates'][0], NDX] = True
    assert _held(growth.trend_growth_growth_hold, values) == [{NDX: 1.}]


def test_hold_intention_persists_within_cohort_but_resets_for_independent_cohort():
    values = _values()
    dates = values['prices'].index
    values['sessions'] = dates[380:420]
    values['decision_dates'] = dates[[380, 400]]
    values['observed'].at[dates[400], NDX] = False
    assert _held(growth.trend_growth_growth_hold, values) == [{NDX: 1.}, {NDX: 1.}]
    values['sessions'] = dates[400:420]
    values['decision_dates'] = dates[400:401]
    assert _held(growth.trend_growth_growth_hold, values) == [{}]


def test_repair_and_sp500_control_share_trigger_even_with_negative_sp500_trend():
    values = _values()
    dates = values['prices'].index
    _slope(values, GOLD, .001)
    _slope(values, US, -.001)
    _slope(values, NDX, -.004)
    t = dates.get_loc(values['decision_dates'][0])
    base = values['prices'].iat[t - 63, values['prices'].columns.get_loc(NDX)]
    values['prices'].iloc[t - 62:t + 1, values['prices'].columns.get_loc(NDX)] = (
        base * np.exp(.006 * np.arange(1, 64)))
    assert _held(growth.trend_growth_bear_repair, values) == [{NDX: 1.}]
    assert _held(growth.trend_growth_repair_sp500, values) == [{US: 1.}]
    values['observed'].loc[dates[t - 32], US] = False
    assert _held(growth.trend_growth_bear_repair, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_repair_sp500, values) == [{GOLD: 1.}]


def test_opening_access_uses_only_known_last_20_and_preserves_price_benchmark():
    values = _values()
    _slope(values, NDX, .005)
    _slope(values, GOLD, .003)
    t = values['decision_dates'][0]
    dates = values['prices'].index
    values['opening_halts'].loc[dates[380:383], NDX] = True
    assert _held(growth.trend_growth_price_leader9, values) == [{NDX: 1.}]
    assert _held(growth.trend_growth_opening_access, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_access_cash, values) == [{}]
    values['opening_halts'].at[dates[390], GOLD] = np.nan
    assert _held(growth.trend_growth_opening_access, values) == [{}]
    values['opening_halts'].loc[dates[380:383], NDX] = False
    values['opening_halts'].at[dates[390], GOLD] = False
    values['opening_halts'].at[dates[390], NDX] = np.nan
    assert _held(growth.trend_growth_opening_access, values) == [{GOLD: 1.}]
    # A halt at the next open is an execution matter, never a T-close feature.
    values['opening_halts'].at[dates[400], NDX] = True
    assert _held(growth.trend_growth_opening_access, values) == [{GOLD: 1.}]
    assert t == dates[399]


def test_nav_and_same_released_price_rank_with_split_and_future_disclosure():
    values = _values()
    dates = values['prices'].index
    _slope(values, GOLD, .003)
    _slope(values, NDX, .004)
    values['published_nav']['adj_nav'] = 10. * np.exp(.002 * np.arange(len(dates)))
    # Unit NAV may split fourfold; the published adjusted series remains smooth.
    values['published_nav']['unit_nav'] = values['published_nav']['adj_nav']
    values['published_nav'].loc[dates[200]:, 'unit_nav'] /= 4
    assert _held(growth.trend_growth_published_nav, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_released_market_rank, values) == [{NDX: 1.}]
    assert _held(growth.trend_growth_price_leader9, values) == [{NDX: 1.}]
    # A large future disclosure and an off-calendar quarter-end cannot leak.
    values['published_nav'].at[dates[400], 'adj_nav'] = 1e8
    values['published_nav'].loc[pd.Timestamp('2025-06-29')] = [dates[100], 1e8, 1e8]
    values['published_nav'].sort_index(inplace=True)
    assert _held(growth.trend_growth_published_nav, values) == [{GOLD: 1.}]


def test_nav_latest_missing_does_not_fall_back_and_anchor_gates_both_arms():
    values = _values()
    dates = values['prices'].index
    _slope(values, NDX, .005)
    _slope(values, GOLD, .001)
    values['published_nav']['adj_nav'] = 10. * np.exp(.006 * np.arange(len(dates)))
    assert _held(growth.trend_growth_published_nav, values) == [{NDX: 1.}]
    # The last announced row is t-2: t-1 is announced on t and is invisible.
    latest = dates[397]
    values['published_nav'].at[latest, 'adj_nav'] = np.nan
    assert _held(growth.trend_growth_published_nav, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_released_market_rank, values) == [{GOLD: 1.}]
    values['published_nav'].at[latest, 'adj_nav'] = 10. * np.exp(.006 * 397)
    anchor = dates[397 - 126]
    values['observed'].at[anchor, NDX] = False
    assert _held(growth.trend_growth_published_nav, values) == [{GOLD: 1.}]
    assert _held(growth.trend_growth_released_market_rank, values) == [{GOLD: 1.}]
    values['observed'].at[anchor, NDX] = True
    values['published_nav'].at[anchor, 'ann_date'] = dates[399]
    assert _held(growth.trend_growth_published_nav, values) == [{GOLD: 1.}]


def test_passive9_keeps_unlisted_slot_cash_and_future_data_cannot_change_targets():
    values = _values()
    values['observed'].loc[values['decision_dates'][0], NDX] = False
    assert _held(growth.trend_growth_passive9, values) == [
        {code: 1 / 9 for code in growth.EIGHT_SYMBOLS}]
    values = _values()
    _slope(values, NDX, .004)
    _slope(values, GOLD, .002)
    baseline = {fn.__name__: _held(fn, values) for fn in growth.GROWTH_RULES}
    later = deepcopy(values)
    later['prices'].loc[later['prices'].index[400]:] *= 100.
    later['opening_halts'].loc[later['prices'].index[400]:] = True
    later['published_nav'].loc[later['prices'].index[400]:, 'adj_nav'] = 1e9
    assert {fn.__name__: _held(fn, later) for fn in growth.GROWTH_RULES} == baseline


def test_wide_growth_formation_projects_exact_earlier_ordered_pool():
    dates = pd.bdate_range('2024-01-02', periods=3)
    symbols = ('A', 'B', 'C')
    quotes = pd.DataFrame([
        {'trade_date': day, 'ts_code': code, 'observed_close': float(i + 1),
         'observed_adj_factor': 2., 'adjusted_close': 2. * (i + 1),
         'opening_halt': False, 'full_session_halt': False,
         'observed_amount': 3., 'amount_cny': 3000.}
        for day in dates for i, code in enumerate(symbols)])
    nav = pd.DataFrame({'adj_nav': [1.]})
    wide = trend_growth_sources.formation_values(quotes, nav, dates[:2], dates, symbols=symbols)
    projected = trend_growth_sources.narrow_formation_values(wide, ('C', 'A'))
    direct = trend_growth_sources.formation_values(quotes, nav, dates[:2], dates, symbols=('C', 'A'))
    for key in ('prices', 'amount', 'observed', 'opening_halts'):
        pd.testing.assert_frame_equal(projected[key], direct[key], check_exact=True)
    assert projected['published_nav'] is nav
    assert projected['sessions'].equals(direct['sessions'])
