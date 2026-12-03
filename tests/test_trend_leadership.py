"""Synthetic counterexamples for the frozen Round 78 pure leadership rules."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_leadership as leadership
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS


SYMBOLS = (*EIGHT_SYMBOLS,
           '159870.SZ', '159851.SZ', '159807.SZ', '159994.SZ', '159819.SZ',
           '159901.SZ', '159998.SZ', '159842.SZ', '159747.SZ', '159735.SZ',
           '159996.SZ', '159852.SZ', '159869.SZ', '159845.SZ', '159740.SZ',
           '159866.SZ', '159841.SZ', '159993.SZ', '159741.SZ', '159742.SZ')
CN, HK, JP, US, GOLD = '510300.SH', '159920.SZ', '513520.SH', '513500.SH', '518880.SH'
A, B, C, D = '159870.SZ', '159851.SZ', '159807.SZ', '159994.SZ'


def _values(n=401, formation=399):
    dates = pd.bdate_range('2024-01-02', periods=n)
    prices = pd.DataFrame(10., index=dates, columns=SYMBOLS)
    return {'prices': prices, 'amount': pd.DataFrame(100., index=dates, columns=SYMBOLS),
            'observed': pd.DataFrame(True, index=dates, columns=SYMBOLS),
            'sessions': dates[formation:formation + 2],
            'decision_dates': dates[formation:formation + 1],
            'industry_groups': {'A': {'members': [A], 'region_reference': CN},
                                'B': {'members': [B], 'region_reference': CN},
                                'C': {'members': [C], 'region_reference': HK},
                                'D': {'members': [D], 'region_reference': CN}}}


def _slope(values, code, rate):
    values['prices'][code] = 10. * np.exp(rate * np.arange(len(values['prices'])))


def _held(fn, values):
    result = fn(values, role='probe')
    return [row[row.gt(0)].to_dict() for _, row in result.targets['probe'].loc[values['decision_dates']].iterrows()]


def test_named_roles_and_original_twenty_session_clock():
    names = {fn.__name__ for fn in leadership.LEADERSHIP_RULES}
    assert len(names) == len(leadership.LEADERSHIP_RULES) == 12
    assert names == {f'trend_leadership_{slug}' for slug in (
        'equity_satellite', 'satellite_index', 'class_core', 'rank_residence',
        'rank_immediate', 'rank_same_dates', 'pullback_recovery', 'pullback_hot',
        'class_trail', 'trail_cash', 'channel_residence', 'channel_same_dates')}
    values = _values()
    values['decision_dates'] = values['sessions'][1:]
    with pytest.raises(ValueError, match='formation dates'):
        _held(leadership.trend_leadership_class_core, values)


def test_equity_satellite_and_same_day_index_control():
    values = _values()
    _slope(values, CN, .002)
    _slope(values, A, .004)
    assert _held(leadership.trend_leadership_class_core, values) == [{CN: 1.}]
    assert _held(leadership.trend_leadership_equity_satellite, values) == [{CN: .5, A: .5}]
    assert _held(leadership.trend_leadership_satellite_index, values) == [{CN: 1.}]
    _slope(values, GOLD, .01)
    assert _held(leadership.trend_leadership_equity_satellite, values) == [{GOLD: 1.}]


def test_satellite_requires_positive_industry_and_mature_parent_region():
    values = _values()
    _slope(values, CN, .002)
    _slope(values, A, .003)
    values['prices'].loc[values['decision_dates'][0], A] = 1.
    assert _held(leadership.trend_leadership_equity_satellite, values) == [{CN: 1.}]
    _slope(values, A, .003)
    values['observed'].loc[values['prices'].index[-50], CN] = False
    assert _held(leadership.trend_leadership_equity_satellite, values) == [{}]


def test_fraction_class_tie_uses_original_order():
    values = _values()
    for code in (CN, HK, JP, US, GOLD):
        _slope(values, code, .002)
    assert _held(leadership.trend_leadership_class_core, values) == [
        {CN: .25, HK: .25, JP: .25, US: .25}]


def test_rank_residence_waits_then_keeps_second_and_same_dates_switches():
    values = _values(n=401, formation=340)
    dates = values['prices'].index
    values['sessions'] = dates[340:401]
    values['decision_dates'] = dates[[340, 360, 380]]
    _slope(values, GOLD, .001)
    _slope(values, A, .003)
    _slope(values, B, .002)
    values['prices'].loc[dates[380:], B] *= 1.3
    assert _held(leadership.trend_leadership_rank_residence, values) == [
        {GOLD: 1.}, {A: 1.}, {A: 1.}]
    assert _held(leadership.trend_leadership_rank_immediate, values) == [
        {A: 1.}, {A: 1.}, {B: 1.}]
    assert _held(leadership.trend_leadership_rank_same_dates, values) == [
        {GOLD: 1.}, {A: 1.}, {B: 1.}]
    # A separate cohort starts without a prior leader, even with the same warmup.
    values['sessions'] = dates[380:401]
    values['decision_dates'] = dates[380:381]
    assert _held(leadership.trend_leadership_rank_residence, values) == [{GOLD: 1.}]


def test_pullback_uses_nonoverlap_old_top_then_rebound_and_same_day_hot():
    values = _values()
    for code, rate in ((A, .005), (B, .004), (C, .003), (D, .002), (CN, .001)):
        _slope(values, code, rate)
    t = values['prices'].index.get_loc(values['decision_dates'][0])
    old = values['prices'].at[values['prices'].index[t - 20], A]
    values['prices'].iloc[t - 19:t - 4, values['prices'].columns.get_loc(A)] = old * np.exp(
        -.01 * np.arange(1, 16))
    values['prices'].iloc[t - 4:t + 1, values['prices'].columns.get_loc(A)] = old * np.exp(
        -.15 + .01 * np.arange(1, 6))
    assert _held(leadership.trend_leadership_pullback_recovery, values) == [{A: 1.}]
    assert _held(leadership.trend_leadership_pullback_hot, values) == [{B: 1.}]
    values['prices'].iloc[t - 4:t + 1, values['prices'].columns.get_loc(A)] = old * .8
    assert _held(leadership.trend_leadership_pullback_recovery, values) != [{A: 1.}]


def test_class_trail_rotates_only_after_strict_volatility_break():
    values = _values()
    _slope(values, CN, .001)
    _slope(values, GOLD, .004)
    t = values['prices'].index.get_loc(values['decision_dates'][0])
    anchor = values['prices'].at[values['prices'].index[t - 63], GOLD]
    values['prices'].iloc[t - 62:t + 1, values['prices'].columns.get_loc(GOLD)] = anchor * np.exp(
        -.003 * np.arange(1, 64))
    assert _held(leadership.trend_leadership_class_core, values) == [{GOLD: 1.}]
    assert _held(leadership.trend_leadership_class_trail, values) == [{CN: 1.}]
    assert _held(leadership.trend_leadership_trail_cash, values) == [{}]
    _slope(values, GOLD, .004)
    assert _held(leadership.trend_leadership_class_trail, values) == [{GOLD: 1.}]


def test_channel_mature_event_lives_beyond_twenty_and_same_day_momentum_control():
    values = _values()
    t = values['prices'].index.get_loc(values['decision_dates'][0])
    values['prices'].iloc[t - 30:t + 1, values['prices'].columns.get_loc(A)] = 12.
    values['prices'].iloc[t - 50, values['prices'].columns.get_loc(B)] = 20.
    values['prices'].iloc[t - 20, values['prices'].columns.get_loc(B)] = 2.
    values['prices'].at[values['decision_dates'][0], B] = 15.
    assert _held(leadership.trend_leadership_channel_residence, values) == [{A: 1.}]
    assert _held(leadership.trend_leadership_channel_same_dates, values) == [{B: 1.}]


def test_channel_missing_clears_pending_and_exit_needs_fresh_confirmed_breakout():
    values = _values()
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    values['prices'].iloc[t - 25:t + 1, values['prices'].columns.get_loc(A)] = 12.
    assert _held(leadership.trend_leadership_channel_residence, values) == [{A: 1.}]
    values['observed'].iloc[t - 2, values['observed'].columns.get_loc(A)] = False
    assert _held(leadership.trend_leadership_channel_residence, values) == [{}]
    values['observed'].iloc[t - 2, values['observed'].columns.get_loc(A)] = True
    values['prices'].iloc[t - 1, values['prices'].columns.get_loc(A)] = 9.
    values['prices'].at[day, A] = 13.
    assert _held(leadership.trend_leadership_channel_residence, values) == [{}]


def test_new_high_does_not_replace_an_earlier_pending_breakout():
    values = _values(formation=397)
    t = values['prices'].index.get_loc(values['decision_dates'][0])
    values['prices'].iloc[t - 3:t, values['prices'].columns.get_loc(A)] = [12., 13., 13.]
    values['prices'].at[values['decision_dates'][0], A] = 13.
    # The 12 breakout has three confirmations; the later 13 breakout has only two.
    assert _held(leadership.trend_leadership_channel_residence, values) == [{A: 1.}]


def test_channel_exit_clears_state_until_a_new_breakout_is_confirmed():
    values = _values(n=421, formation=340)
    dates = values['prices'].index
    values['sessions'] = dates[340:401]
    values['decision_dates'] = dates[[340, 360, 380]]
    values['prices'].iloc[320:361, values['prices'].columns.get_loc(A)] = 12.
    values['prices'].iloc[361:371, values['prices'].columns.get_loc(A)] = 9.
    assert _held(leadership.trend_leadership_channel_residence, values) == [
        {A: 1.}, {A: 1.}, {}]
    values['prices'].iloc[374:401, values['prices'].columns.get_loc(A)] = 13.
    assert _held(leadership.trend_leadership_channel_residence, values) == [
        {A: 1.}, {A: 1.}, {A: 1.}]


@pytest.mark.parametrize('rule', leadership.LEADERSHIP_RULES, ids=lambda fn: fn.__name__)
def test_future_quote_and_amount_cannot_change_earlier_formation(rule):
    values = _values()
    _slope(values, CN, .002)
    _slope(values, A, .003)
    before = _held(rule, values)
    changed = deepcopy(values)
    changed['prices'].iloc[-1] *= 3.
    changed['amount'].iloc[-1] *= 7.
    changed['observed'].iloc[-1] = False
    assert _held(rule, changed) == before
