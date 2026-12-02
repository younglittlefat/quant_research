"""Synthetic-only checks of the conditional original-target prototype."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_equity_state_switch as switch
from quant_research_signals import trend_spiral as spiral
from quant_research_signals.operators import covariance_sigma


def market():
    dates = pd.bdate_range('2018-01-01', periods=560)
    t = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, symbol in enumerate(spiral.SYMBOLS):
        prices[symbol] = 10. * np.cumprod(1. + .00045 + .001 * np.sin(t / (8 + i) + i))
    sessions = dates[-141:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': pd.DataFrame(1_000_000., index=dates,
                                                   columns=spiral.SYMBOLS),
            'observed': prices.notna()}


def target(result, role, day):
    return result.targets[role].loc[day]


def trace(result, role):
    return result.details[role]['formation_trace']


def fake_originals(monkeypatch, values):
    tail = pd.DataFrame(0., index=values['sessions'], columns=spiral.SYMBOLS)
    minimum = tail.copy()
    tail.loc[:, spiral.SYMBOLS[2:4]] = .1875
    minimum.loc[:, spiral.SYMBOLS[4]] = .1875
    monkeypatch.setattr(switch, '_original_arms', lambda _: (tail, minimum))
    return tail, minimum


@pytest.mark.parametrize('slope,expected,reverse', [
    (.001, 'r70', 'r64'), (-.001, 'r64', 'r70'), (0., 'r70', 'r64'),
])
def test_q_sign_zero_and_reverse_select_original_targets(monkeypatch, slope, expected, reverse):
    values = market()
    dates = values['prices'].index
    for symbol in switch._EQUITIES:
        values['prices'].loc[:, symbol] = 10. * np.exp(slope * np.arange(len(dates)))
    fake_originals(monkeypatch, values)
    day = values['decision_dates'][0]
    q = switch._equity_q(spiral._inputs(values), day)
    assert (q < 0) == (slope < 0)
    assert (q == 0) == (slope == 0)
    forward = switch.trend_equity_state_switch(values)
    mirror = switch.trend_equity_state_reverse(values)
    arm = switch._original_arms(values)
    pd.testing.assert_series_equal(target(forward, 'candidate', day),
                                   arm[0 if expected == 'r64' else 1].loc[day],
                                   check_names=False)
    pd.testing.assert_series_equal(target(mirror, 'control', day),
                                   arm[0 if reverse == 'r64' else 1].loc[day],
                                   check_names=False)
    assert trace(forward, 'candidate').iloc[0]['selected_original'] == expected


def test_missing_q_falls_back_both_directions_and_budget_but_half_stays_fixed(monkeypatch):
    values = market()
    day = values['decision_dates'][0]
    values['prices'].loc[values['prices'].index[-300], switch._EQUITIES[1]] = np.nan
    values['observed'] = values['prices'].notna()
    tail, minimum = fake_originals(monkeypatch, values)
    for fn, role in [(switch.trend_equity_state_switch, 'candidate'),
                     (switch.trend_equity_state_reverse, 'control'),
                     (switch.trend_equity_state_budgeted_minimum, 'control')]:
        result = fn(values)
        pd.testing.assert_series_equal(target(result, role, day), minimum.loc[day],
                                       check_names=False)
        assert not trace(result, role).iloc[0]['q_ready']
    half = switch.trend_equity_state_half(values)
    pd.testing.assert_series_equal(target(half, 'control', day),
                                   .5 * (tail.loc[day] + minimum.loc[day]),
                                   check_names=False)
    assert trace(half, 'control').iloc[0]['selected_original'] == 'half_original_arms'


def test_q_requires_all_253_positive_finite_quotes_and_252_session_return():
    values = market()
    view = spiral._inputs(values)
    early = view['prices'].index[251]
    assert switch._equity_q(view, early) is None
    ready = view['prices'].index[252]
    assert switch._equity_q(view, ready) is not None
    for invalid in [np.nan, 0., np.inf]:
        broken = {**values, 'prices': values['prices'].copy()}
        broken['prices'].loc[view['prices'].index[123], switch._EQUITIES[0]] = invalid
        broken['observed'] = broken['prices'].notna()
        assert switch._equity_q(spiral._inputs(broken), ready) is None


def test_fixed_half_is_convex_and_original_rule_targets_exact():
    values = market()
    day = values['decision_dates'][0]
    original_tail = spiral.portfolio_tail_budget(values, role='original_r64')
    from quant_research_signals import trend_forecast_allocation as forecast
    original_minimum = forecast.trend_held_minimum_variance(values, role='original_r70')
    tail, minimum = switch._original_arms(values)
    pd.testing.assert_frame_equal(tail, original_tail.targets['original_r64'])
    pd.testing.assert_frame_equal(minimum, original_minimum.targets['original_r70'])
    result = switch.trend_equity_state_half(values)
    pd.testing.assert_frame_equal(result.targets['control'], .5 * (tail + minimum))
    expected = .5 * (tail.loc[day] + minimum.loc[day])
    pd.testing.assert_series_equal(target(result, 'control', day), expected,
                                   check_names=False)
    view = spiral._inputs(values)
    history = view['returns'].loc[:day].tail(63)
    live = expected.index[expected.gt(0)]
    if len(live):
        risk = covariance_sigma(expected.loc[live].to_numpy(),
                                history.loc[:, live].cov().to_numpy() * 252)
        assert risk <= .045 + 1e-12
    assert expected.between(0., .1875).all()
    assert expected.sum() <= .75 + 1e-12


def test_budgeted_minimum_preserves_leg_cap_and_reports_cash_residual(monkeypatch):
    values = market()
    dates = values['prices'].index
    for symbol in switch._EQUITIES:
        values['prices'].loc[:, symbol] = 10. * np.exp(-.0001 * np.arange(len(dates)))
    fake_originals(monkeypatch, values)
    result = switch.trend_equity_state_budgeted_minimum(values)
    day = values['decision_dates'][0]
    row = trace(result, 'control').iloc[0]
    actual = target(result, 'control', day)
    assert row['requested_candidate_gross'] == pytest.approx(.375)
    assert row['realized_target_gross'] == pytest.approx(float(actual.sum()))
    assert row['gross_residual'] == pytest.approx(.375 - float(actual.sum()))
    assert row['gross_residual'] >= .1875 - 1e-12
    assert actual.le(.1875 + 1e-12).all()
    ordinary = switch.trend_equity_state_switch(values)
    assert 'gross_residual' not in trace(ordinary, 'candidate').columns


def test_budgeted_minimum_matches_candidate_gross_when_proportional_path_is_feasible(monkeypatch):
    values = market()
    dates = values['prices'].index
    for symbol in switch._EQUITIES:
        values['prices'].loc[:, symbol] = 10. * np.exp(-.0001 * np.arange(len(dates)))
    tail, minimum = fake_originals(monkeypatch, values)
    tail.loc[:, :] = 0.
    tail.loc[:, spiral.SYMBOLS[2]] = .15
    minimum.loc[:, :] = 0.
    minimum.loc[:, spiral.SYMBOLS[4:6]] = .10
    day = values['decision_dates'][0]
    result = switch.trend_equity_state_budgeted_minimum(values)
    actual = target(result, 'control', day)
    expected = minimum.loc[day] * (.15 / .20)
    pd.testing.assert_series_equal(actual, expected, check_names=False,
                                   atol=1e-12, rtol=0)
    assert trace(result, 'control').iloc[0]['gross_residual'] == pytest.approx(0.)


def test_future_prices_do_not_change_prior_q_or_target():
    values = market()
    day = values['decision_dates'][0]
    original = switch.trend_equity_state_switch(values)
    altered = {**values, 'prices': values['prices'].copy()}
    altered['prices'].loc[altered['prices'].index > day, switch._EQUITIES] *= 8.
    altered['observed'] = altered['prices'].notna()
    changed = switch.trend_equity_state_switch(altered)
    pd.testing.assert_series_equal(target(original, 'candidate', day),
                                   target(changed, 'candidate', day))
    assert trace(original, 'candidate').iloc[0]['equity_q'] == pytest.approx(
        trace(changed, 'candidate').iloc[0]['equity_q'])
