import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_breakout_leadership as breakout
from quant_research_signals import trend_calendar_signals as monthly
from quant_research_signals.trend_spiral import SYMBOLS, calculate_trend_targets, _empty


def panel():
    index = pd.bdate_range('2019-01-02', '2021-03-31')
    t = np.arange(len(index), dtype=float)
    rates = np.array([.002, .0007, -.0008, -.001, -.0006, -.0016, -.0004])
    prices = pd.DataFrame(np.exp(t[:, None] * rates + .00005 * np.sin(t[:, None])),
                          index=index, columns=SYMBOLS)
    dates = index[index >= '2020-09-01']
    return {'prices': prices, 'amount': prices * 0 + 1e6, 'observed': prices.notna(),
            'sessions': dates, 'decision_dates': dates[:-1:20]}


def targets(function, data):
    return next(iter(function(data).targets.values()))


def test_full_budget_does_not_change_original_leg_limit():
    data = panel()
    def single(view, day):
        weights = _empty(view)
        weights.iloc[0] = 1.
        return weights, {}
    kwargs = dict(role='control', policy_config_sha256='', source_gate_sha256='')
    with pytest.raises(ValueError, match='oversized leg'):
        calculate_trend_targets(data, single, **kwargs)
    full = calculate_trend_targets(data, single, max_leg_weight=1., **kwargs).targets['control']
    assert full.iloc[:, 0].eq(1.).all()
    with pytest.raises(ValueError, match='invalid declared leg limit'):
        calculate_trend_targets(data, single, max_leg_weight=1.1, **kwargs)


def test_breakout_recovers_two_active_legs_and_concentrates_only_at_formation():
    data = panel()
    date = data['decision_dates'][0]
    a = targets(breakout.trend_breakout_leader, data)
    b = targets(breakout.trend_breakout_active_equal, data)
    c = targets(breakout.trend_breakout_gross_leader, data)
    np.testing.assert_array_equal(a.loc[date], [1, 0, 0, 0, 0, 0, 0])
    np.testing.assert_array_equal(b.loc[date], [.5, .5, 0, 0, 0, 0, 0])
    np.testing.assert_array_equal(c.loc[date], a.loc[date])
    pd.testing.assert_series_equal(a.sum(axis=1), b.sum(axis=1))
    changed = {**data, 'prices': data['prices'].copy()}
    changed['prices'].loc[changed['prices'].index > date] *= 3.
    np.testing.assert_array_equal(targets(breakout.trend_breakout_leader, changed).loc[date], a.loc[date])


def test_breakout_controls_differentiate_a_rebound_from_a_confirmed_breakout():
    score = pd.Series([.2, .2, .4, .01, -.2, -.3, -.1], index=SYMBOLS)
    active = pd.Series([True, True, False, False, False, False, False], index=SYMBOLS)
    ready = pd.Series(True, index=SYMBOLS)
    assert breakout._channel_leader(score, active, ready).iloc[0] == 1.
    assert breakout._unfiltered_leader(score, active, ready).iloc[2] == 1.
    assert breakout._unfiltered_leader(score, active & False, ready).sum() == 0.


def test_completed_up_reinvests_only_in_prior_month_winners():
    data = panel()
    first = data['decision_dates'][0]
    full = targets(monthly.trend_completed_up_full, data)
    matched = targets(monthly.trend_completed_ready_full, data)
    slots = targets(monthly.trend_completed_up_fixed_slots, data)
    capped = targets(monthly.trend_completed_up_risk_capped, data)
    np.testing.assert_array_equal(full.loc[first], [.5, .5, 0, 0, 0, 0, 0])
    np.testing.assert_allclose(matched.loc[first], [1 / 7] * 7)
    np.testing.assert_allclose(slots.loc[first], [1 / 7, 1 / 7, 0, 0, 0, 0, 0])
    assert capped.loc[first].max() <= .1875
    pd.testing.assert_series_equal(full.sum(axis=1), matched.sum(axis=1), check_exact=False)
    # A missing date for a single ETF in the oldest required month must still disable that leg.
    data['prices'].loc['2019-08-15', SYMBOLS[0]] = np.nan
    assert targets(monthly.trend_completed_up_full, data).loc[first, SYMBOLS[1]] == 1.


def test_month_gate_uses_last_completed_month_and_can_stay_entirely_in_cash():
    data = panel()
    first = data['decision_dates'][0]
    # No later price or current-month strength enters the completed-month up mask.
    expected = targets(monthly.trend_completed_up_full, data).loc[first]
    data['prices'].loc[first:, SYMBOLS[2]] *= 2
    pd.testing.assert_series_equal(targets(monthly.trend_completed_up_full, data).loc[first], expected)
    data['prices'].loc[:, list(SYMBOLS[:2])] = data['prices'].loc[:, [SYMBOLS[3], SYMBOLS[4]]].to_numpy()
    assert targets(monthly.trend_completed_up_full, data).loc[first].sum() == 0.
    assert targets(monthly.trend_completed_ready_full, data).loc[first].sum() == 0.
