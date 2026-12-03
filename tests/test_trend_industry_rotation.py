"""Synthetic formation checks for the frozen 28-slot industry mechanisms."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_industry_rotation as industry


SYMBOLS = (*industry.EIGHT_SYMBOLS,
           '159870.SZ', '159851.SZ', '159807.SZ', '159994.SZ', '159819.SZ',
           '159901.SZ', '159998.SZ', '159842.SZ', '159747.SZ', '159735.SZ',
           '159996.SZ', '159852.SZ', '159869.SZ', '159845.SZ', '159740.SZ',
           '159866.SZ', '159841.SZ', '159993.SZ', '159741.SZ', '159742.SZ')
A, A2, B, C = '159870.SZ', '159851.SZ', '159807.SZ', '159994.SZ'
CN, HK = '510300.SH', '159920.SZ'


def _values():
    dates = pd.bdate_range('2025-01-02', periods=152)
    prices = pd.DataFrame(10., index=dates, columns=SYMBOLS)
    amount = pd.DataFrame(100., index=dates, columns=SYMBOLS)
    groups = {'A': {'members': [A, A2], 'region_reference': CN},
              'B': {'members': [B], 'region_reference': CN},
              'C': {'members': [C], 'region_reference': HK}}
    return {'prices': prices, 'amount': amount,
            'observed': prices.notna(), 'sessions': dates[-2:],
            'decision_dates': dates[-2:-1], 'industry_groups': groups}


def _path(values, code, rate):
    values['prices'][code] = 10. * np.exp(rate * np.arange(len(values['prices'])))


def _hold(fn, values):
    result = fn(values, role='test')
    day = values['decision_dates'][0]
    target = result.targets['test'].loc[day]
    trace = result.details['test']['formation_trace'].iloc[0]
    return target[target.gt(0)].to_dict(), trace


def test_frozen_named_rules_and_passive_reserved_slots():
    expected = {'trend_industry_breadth', 'trend_industry_regional',
                'trend_industry_turnover', 'trend_industry_downmarket',
                'trend_industry_mature_event', 'trend_industry_no_breadth',
                'trend_industry_regional_index', 'trend_industry_regional_absolute',
                'trend_industry_turn_no_gate', 'trend_industry_turn_reverse',
                'trend_industry_upmarket', 'trend_industry_region_residual',
                'trend_industry_latest_event', 'trend_industry_immediate_event',
                'trend_industry_event_gross_m20', 'trend_industry_passive28',
                'trend_industry_leader28', 'trend_industry_leader8'}
    assert {rule.__name__ for rule in industry.INDUSTRY_RULES} == expected
    assert len(industry.INDUSTRY_RULES) == len(expected)
    values = _values()
    values['observed'].loc[values['decision_dates'][0], C] = False
    held, _ = _hold(industry.trend_industry_passive28, values)
    assert len(held) == 27 and C not in held
    assert set(held.values()) == {1. / 28.}


def test_leaders_need_all_127_observed_prices():
    values = _values()
    _path(values, A, .003)
    _path(values, CN, .002)
    dates = values['prices'].index
    values['sessions'] = dates[125:127]
    values['decision_dates'] = dates[125:126]
    assert _hold(industry.trend_industry_leader28, values)[0] == {}
    assert _hold(industry.trend_industry_leader8, values)[0] == {}


def test_breadth_gate_group_equal_weights_macro_fallback_and_pool_leaders():
    values = _values()
    for code in (A, A2): _path(values, code, .003)
    _path(values, B, .002)
    _path(values, C, -.001)
    _path(values, CN, .0005)
    assert _hold(industry.trend_industry_breadth, values)[0] == {A: .5, A2: .5}
    assert _hold(industry.trend_industry_leader28, values)[0] == {A2: 1.}
    assert _hold(industry.trend_industry_leader8, values)[0] == {CN: 1.}
    _path(values, B, -.002)
    assert _hold(industry.trend_industry_breadth, values)[0] == {CN: 1.}
    assert _hold(industry.trend_industry_no_breadth, values)[0] == {A: .5, A2: .5}
    values['prices'].loc[values['decision_dates'][0], A] = np.nan
    values['observed'] = values['prices'].notna()
    assert _hold(industry.trend_industry_no_breadth, values)[0] == {A2: 1.}


def test_regional_candidates_and_controls_share_trigger_and_fallback():
    values = _values()
    _path(values, CN, .001)
    _path(values, HK, .004)
    for code in (A, A2): _path(values, code, .002)
    _path(values, B, .0015)
    _path(values, C, .003)
    assert _hold(industry.trend_industry_regional, values)[0] == {A: .5, A2: .5}
    assert _hold(industry.trend_industry_regional_index, values)[0] == {CN: 1.}
    assert _hold(industry.trend_industry_regional_absolute, values)[0] == {C: 1.}
    _path(values, CN, .005)
    assert _hold(industry.trend_industry_regional, values)[0] == {CN: 1.}
    assert _hold(industry.trend_industry_regional_index, values)[0] == {CN: 1.}
    assert _hold(industry.trend_industry_regional_absolute, values)[0] == {CN: 1.}


def test_turnover_uses_83_real_positive_amounts_for_all_three_rules():
    values = _values()
    _path(values, A, .003)
    _path(values, A2, .003)
    _path(values, B, .002)
    values['amount'].loc[values['amount'].index[-21:-1], [A, A2]] = 200.
    values['amount'].loc[values['amount'].index[-21:-1], B] = 50.
    assert _hold(industry.trend_industry_turnover, values)[0] == {A: .5, A2: .5}
    assert _hold(industry.trend_industry_turn_no_gate, values)[0] == {A: .5, A2: .5}
    assert _hold(industry.trend_industry_turn_reverse, values)[0] == {B: 1.}
    values['amount'].loc[values['amount'].index[-30], B] = np.nan
    assert _hold(industry.trend_industry_turn_reverse, values)[0] == {}
    values['amount'].loc[values['amount'].index[-30], B] = 0.
    assert _hold(industry.trend_industry_turn_reverse, values)[0] == {}


def test_down_and_up_days_exclude_zero_and_residual_uses_centered_beta():
    values = _values()
    n = len(values['prices'])
    region = np.where(np.arange(n) % 2 == 0, -.01, .012)
    down = np.where(region < 0, .01, -.008)
    up = np.where(region < 0, -.001, .008)
    for code, increments in ((CN, region), (A, down), (A2, down), (B, up)):
        values['prices'][code] = 10. * np.exp(np.cumsum(increments))
    assert _hold(industry.trend_industry_downmarket, values)[0] == {A: .5, A2: .5}
    assert _hold(industry.trend_industry_upmarket, values)[0] == {B: 1.}
    assert _hold(industry.trend_industry_region_residual, values)[0] == {B: 1.}
    values['prices'].loc[values['prices'].index[-40], CN] = np.nan
    values['observed'] = values['prices'].notna()
    assert _hold(industry.trend_industry_downmarket, values)[0] == {}


def test_market_zero_days_do_not_satisfy_ten_up_days():
    values = _values()
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    increments = np.zeros(len(values['prices']))
    increments[t - 62:t - 52] = -.01
    increments[t - 52:t - 43] = .009
    values['prices'][CN] = 10. * np.exp(np.cumsum(increments))
    _path(values, A, .002)
    assert _hold(industry.trend_industry_downmarket, values)[0] == {}
    assert _hold(industry.trend_industry_upmarket, values)[0] == {}


def test_mature_breakout_retains_old_event_when_new_high_resets_latest():
    values = _values()
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    values['prices'][A] = 10.
    values['prices'].iloc[t - 10:t, values['prices'].columns.get_loc(A)] = 12.
    values['prices'].at[day, A] = 13.
    assert _hold(industry.trend_industry_mature_event, values)[0] == {A: 1.}
    assert _hold(industry.trend_industry_latest_event, values)[0] == {}
    assert _hold(industry.trend_industry_immediate_event, values)[0] == {A: 1.}
    assert _hold(industry.trend_industry_event_gross_m20, values)[0] == {A: 1.}
    values['prices'].iloc[t - 4, values['prices'].columns.get_loc(A)] = 11.
    assert _hold(industry.trend_industry_mature_event, values)[0] == {}
    assert _hold(industry.trend_industry_event_gross_m20, values)[0] == {}


def test_event_gross_control_ranks_all_mature_positive_legs_by_m20():
    values = _values()
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    values['prices'].iloc[t - 10:t + 1, values['prices'].columns.get_loc(A)] = 20.
    values['prices'].iloc[t - 55, values['prices'].columns.get_loc(B)] = 20.
    values['prices'].iloc[t - 20, values['prices'].columns.get_loc(B)] = 2.
    values['prices'].at[day, B] = 15.
    assert np.log(20. / 10.) > np.log(15. / 10.)
    assert np.log(15. / 2.) > np.log(20. / 10.)
    assert _hold(industry.trend_industry_mature_event, values)[0] == {A: 1.}
    assert _hold(industry.trend_industry_event_gross_m20, values)[0] == {B: 1.}


def test_breakout_event_expires_after_twenty_sessions():
    values = _values()
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    values['prices'].iloc[t - 20:, values['prices'].columns.get_loc(A)] = 12.
    assert _hold(industry.trend_industry_mature_event, values)[0] == {}
    assert _hold(industry.trend_industry_latest_event, values)[0] == {}
    assert _hold(industry.trend_industry_immediate_event, values)[0] == {}


@pytest.mark.parametrize('rule', industry.INDUSTRY_RULES, ids=lambda rule: rule.__name__)
def test_future_price_and_amount_changes_do_not_rewrite_formation(rule):
    values = _values()
    for code in (A, A2, B, CN): _path(values, code, .002)
    before = _hold(rule, values)[0]
    changed = deepcopy(values)
    changed['prices'].iloc[-1] *= 3.
    changed['amount'].iloc[-1] *= 7.
    changed['observed'].iloc[-1] = False
    assert _hold(rule, changed)[0] == before
