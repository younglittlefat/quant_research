"""Synthetic-only checks for incremental dual-confirmed risk use."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_dual_confirmation as dual
from quant_research_signals import trend_spiral as spiral
from quant_research_signals import trend_forecast_allocation as forecast
from quant_research_signals.operators import covariance_sigma


def unit_view(daily=.001):
    dates = pd.bdate_range('2018-01-01', periods=253)
    symbols = spiral.SYMBOLS
    prices = pd.DataFrame(10., index=dates, columns=symbols)
    returns = pd.DataFrame(0., index=dates, columns=symbols)
    returns.loc[dates[-63:]] = (daily * np.where(np.arange(63) % 2, 1., -1.))[:, None]
    sigma = pd.DataFrame(1., index=dates, columns=symbols)
    sigma.loc[dates[-1], symbols[1]] = 2.
    return {'prices': prices, 'returns': returns, 'sigma': sigma}, dates[-1]


def weights(first=.1874, second=.01):
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.iloc[0], parent.iloc[1] = first, second
    trend58 = pd.Series(0., index=spiral.SYMBOLS)
    trend58.iloc[0:2] = .1
    t43 = trend58.copy()
    return parent, trend58, t43


def market():
    dates = pd.bdate_range('2018-01-01', periods=560)
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        prices[code] = 10. * np.cumprod(1. + .0004 + .001 *
                                         np.sin(step / (7 + i) + i))
    sessions = dates[-141:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': pd.DataFrame(1_000_000., index=dates,
                                                   columns=spiral.SYMBOLS),
            'observed': prices.notna()}


def risk(view, day, target):
    active = target.index[target.gt(0)]
    if active.empty:
        return 0.
    history = view['returns'].loc[:day, active].tail(63)
    return covariance_sigma(target.loc[active].to_numpy(),
                            history.cov().to_numpy() * 252)


def test_original_public_targets_exact_and_same_cohort_phase():
    values = market()
    parent, trend58, t43 = dual._original_targets(values)
    pd.testing.assert_frame_equal(parent,
        forecast.trend_held_minimum_variance(values, role='original_r70').targets['original_r70'])
    pd.testing.assert_frame_equal(trend58,
        spiral.trend58_reference(values, role='original_t58').targets['original_t58'])
    pd.testing.assert_frame_equal(t43,
        spiral.t43_reference(values, role='original_t43').targets['original_t43'])
    assert list(values['decision_dates']) == list(values['sessions'][:-1:20])


def test_public_candidate_and_three_controls_use_original_cohort_clock():
    values = market()
    original_parent, _, _ = dual._original_targets(values)
    for fn in (dual.trend_dual_confirmed_reinvestment,
               dual.trend_parent_leg_reinvestment,
               dual.trend_t43_disagreed_reinvestment,
               dual.trend_r70_budgeted_reinvestment):
        result = fn(values)
        role = next(iter(result.targets))
        assert result.decisions.equals(values['decision_dates'])
        target = result.targets[role].loc[result.decisions]
        assert target.ge(0.).all().all()
        assert target.le(.1875 + 1e-12).all().all()
        assert target.sum(axis=1).le(.75 + 1e-12).all()
        if fn is not dual.trend_r70_budgeted_reinvestment:
            assert target.ge(original_parent.loc[result.decisions] - 1e-12).all().all()


def test_cross_first_tiny_leg_cap_and_continue_next_segment():
    view, day = unit_view()
    parent, trend58, t43 = weights()
    target, facts = dual._augment(view, day, parent, trend58, t43,
                                  dual._double_confirmed)
    assert target.iloc[0] == pytest.approx(.1875, abs=1e-12)
    assert target.iloc[1] == pytest.approx(.1875, abs=1e-12)
    assert target.ge(parent).all()
    assert facts['stop'] == 'all_eligible_at_cap'
    assert len(facts['lambda_segments']) == 2
    assert facts['lambda_segments'][0]['actual_step'] == pytest.approx(.0001)
    assert risk(view, day, target) <= .045 + 1e-10


def test_later_segment_stops_at_original_risk_cap():
    view, day = unit_view(.0127)
    parent, trend58, t43 = weights()
    assert risk(view, day, parent) < .045
    target, facts = dual._augment(view, day, parent, trend58, t43,
                                  dual._double_confirmed)
    assert target.iloc[0] == pytest.approx(.1875, abs=1e-12)
    assert .01 < target.iloc[1] < .1875
    assert facts['stop'] == 'risk_cap'
    assert len(facts['lambda_segments']) == 2
    assert risk(view, day, target) <= .045 + 1e-10


def test_gross_cap_stops_before_eligible_leg_cap():
    view, day = unit_view()
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.iloc[:3] = .1875
    parent.iloc[3] = .17
    trend58 = pd.Series(0., index=spiral.SYMBOLS)
    trend58.iloc[4] = .1
    t43 = trend58.copy()
    target, facts = dual._augment(view, day, parent, trend58, t43,
                                  dual._double_confirmed)
    assert target.iloc[4] == pytest.approx(.0175, abs=1e-12)
    assert target.sum() == pytest.approx(.75, abs=1e-12)
    assert facts['stop'] == 'gross_cap'
    assert risk(view, day, target) <= .045 + 1e-10


def test_negative_marginal_covariance_allows_risk_saving_step():
    view, day = unit_view(.018)
    view['returns'].loc[view['returns'].index[-63:], spiral.SYMBOLS[1]] *= -1.
    parent, trend58, t43 = weights(first=.15, second=0.)
    trend58.iloc[0] = t43.iloc[0] = 0.
    covariance = view['returns'].loc[:day, list(spiral.SYMBOLS[:2])].tail(63).cov()
    assert float(parent.iloc[:2].to_numpy() @ covariance.iloc[:, 1].to_numpy()) < 0.
    target, facts = dual._augment(view, day, parent, trend58, t43,
                                  dual._double_confirmed)
    assert target.iloc[0] == parent.iloc[0]
    assert target.iloc[1] > 0.
    assert risk(view, day, target) < risk(view, day, parent)
    assert facts['added_gross'] > 0.


def test_empty_parent_and_missing_maturity_do_not_invent_additions():
    view, day = unit_view()
    empty = pd.Series(0., index=spiral.SYMBOLS)
    target, facts = dual._augment(view, day, empty, empty, empty,
                                  dual._double_confirmed)
    pd.testing.assert_series_equal(target, empty)
    assert facts['eligible_count'] == 0
    parent, trend58, t43 = weights(first=.1, second=0.)
    trend58.iloc[0] = t43.iloc[0] = 0.
    view['prices'].iloc[-15, 1] = np.nan
    target, facts = dual._augment(view, day, parent, trend58, t43,
                                  dual._double_confirmed)
    pd.testing.assert_series_equal(target, parent)
    assert facts['eligible_count'] == 0
    view['prices'].iloc[-15, 1] = 10.
    early = view['prices'].index[251]
    assert not dual._mature(view, early).any()


def test_t43_confirmation_and_both_controls_partition_parent_legs():
    view, day = unit_view()
    parent, trend58, t43 = weights(first=.1, second=.05)
    t43.iloc[1] = 0.
    candidate, _ = dual._augment(view, day, parent, trend58, t43,
                                 dual._double_confirmed)
    all_legs, _ = dual._augment(view, day, parent, trend58, t43,
                               dual._all_parent_legs)
    disagreed, _ = dual._augment(view, day, parent, trend58, t43,
                                dual._t43_disagreed)
    assert candidate.iloc[0] > parent.iloc[0] and candidate.iloc[1] == parent.iloc[1]
    assert disagreed.iloc[0] == parent.iloc[0] and disagreed.iloc[1] > parent.iloc[1]
    assert all_legs.iloc[0] >= candidate.iloc[0] and all_legs.iloc[1] >= disagreed.iloc[1]


def test_budgeted_original_parent_exposes_unmatched_gross(monkeypatch):
    values = market()
    parent = pd.DataFrame(0., index=values['sessions'], columns=spiral.SYMBOLS)
    trend58 = parent.copy()
    t43 = parent.copy()
    parent.loc[:, spiral.SYMBOLS[0]] = .1875
    trend58.loc[:, spiral.SYMBOLS[1]] = .1
    t43.loc[:, spiral.SYMBOLS[1]] = .1
    monkeypatch.setattr(dual, '_original_targets', lambda _: (parent, trend58, t43))
    result = dual.trend_r70_budgeted_reinvestment(values)
    row = result.details['control']['formation_trace'].iloc[0]
    assert row['requested_candidate_gross'] > row['realized_target_gross']
    assert row['gross_residual'] > 0.
    assert result.targets['control'].loc[values['decision_dates'][0]].iloc[0] <= .1875


def test_later_quotes_cannot_change_earlier_candidate_target():
    values = market()
    day = values['decision_dates'][0]
    original = dual.trend_dual_confirmed_reinvestment(values)
    future = {**values, 'prices': values['prices'].copy()}
    future['prices'].loc[future['prices'].index > day] *= 5.
    future['observed'] = future['prices'].notna()
    changed = dual.trend_dual_confirmed_reinvestment(future)
    pd.testing.assert_series_equal(original.targets['candidate'].loc[day],
                                   changed.targets['candidate'].loc[day])
