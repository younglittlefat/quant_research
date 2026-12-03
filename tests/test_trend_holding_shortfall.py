"""Synthetic 20-session tail, same-gross LP, and risk-line boundaries."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_holding_shortfall as shortfall
from quant_research_signals import trend_equity_state_switch as signed_parent
from quant_research_signals import trend_spiral as spiral
from quant_research_signals.model import SignalError


def market(rows=580, sessions=2):
    dates = pd.bdate_range('2018-01-01', periods=rows)
    t = np.arange(rows)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        r = .00045 + .002 * np.sin(t/(4. + i) + i)
        prices[code] = 10. * np.cumprod(1. + r)
    cohort = dates[-sessions:]
    return {'sessions': cohort, 'decision_dates': cohort[:-1:20],
            'prices': prices, 'amount': pd.DataFrame(1e6, index=dates, columns=spiral.SYMBOLS),
            'observed': prices.notna()}


def first(function, values):
    calculation = function(values)
    role, = calculation.targets
    day = values['decision_dates'][0]
    return calculation.targets[role].loc[day], calculation.details[role]['formation_trace'].iloc[0]


def test_two_leg_joint_lp_matches_independent_grid_and_13_worst():
    returns = np.full((126, 2), .01)
    returns[:13] = [-.10, .02]
    returns[13:26] = [.02, -.03]
    parent = np.array([.15, .15])
    optimum, facts = shortfall._solve_tail(returns, parent)
    assert optimum == pytest.approx([.1125, .1875], abs=2e-9)
    grid = np.linspace(.1125, .1875, 751)
    scores = [shortfall._expected_shortfall(returns, np.array([x, .3-x])) for x in grid]
    assert shortfall._expected_shortfall(returns, optimum) <= min(scores) + 1e-10
    assert facts['lp_optimum_es'] == pytest.approx(.0075)
    assert optimum.sum() == pytest.approx(parent.sum())


def test_all_positive_or_tied_tail_uses_parent_minimum_turnover():
    parent = np.array([.1875, .1125])
    for returns in (np.full((126, 2), .01), np.full((126, 2), -.01)):
        optimum, facts = shortfall._solve_tail(returns, parent)
        assert optimum == pytest.approx(parent, abs=1e-10)
        assert facts['lp_l1_turnover'] <= 1e-10
    assert shortfall._expected_shortfall(np.full((126, 2), .01), parent) == 0.


def test_joint_tail_and_separately_sorted_tails_can_choose_differently():
    returns = np.full((126, 2), .01)
    returns[:13] = [-.10, .05]
    returns[13:26] = [.05, -.10]
    parent = np.array([.1875, .1125])
    joint, _ = shortfall._solve_tail(returns, parent)
    marginal, _ = shortfall._solve_tail(np.sort(returns, axis=0), parent)
    assert joint == pytest.approx([.15, .15], abs=2e-9)
    assert marginal == pytest.approx(parent, abs=1e-10)
    assert shortfall._expected_shortfall(returns, joint) < shortfall._expected_shortfall(returns, parent)


def test_marginal_control_uses_nonnegative_losses_without_positive_offsets():
    windows = np.full((126, 2), .01)
    windows[:13] = [-.10, .05]
    weights = np.array([.1125, .1875])
    comonotonic = np.sort(np.minimum(windows, 0.), axis=0)
    each_tail = np.sort(np.maximum(0., -windows), axis=0)[-13:].mean(axis=0)
    assert shortfall._expected_shortfall(comonotonic, weights) == pytest.approx(
        float(weights @ each_tail))
    parent = pd.Series([.15, .15] + [0.]*5, index=spiral.SYMBOLS)
    sample = (pd.Index(spiral.SYMBOLS[:2]), windows, np.diag([.02, .02]))
    _, facts = shortfall._marginal(None, None, parent, sample)
    assert facts['lp_optimum_es'] == pytest.approx(.01125)


def test_original_risk_line_first_upper_boundary_and_singular_case():
    parent = np.array([.15, .15])
    optimum = np.array([.1875, .1125])
    for covariance, expected in ((np.diag([.01, .012]), 8./11.),
                                 (np.diag([.04, .05]), 8./9.),
                                 (np.ones((2, 2))*.01, 1.)):
        target, step, before, after = shortfall._risk_step(parent, optimum, covariance)
        assert step == pytest.approx(expected, abs=1e-10)
        assert target.sum() == pytest.approx(parent.sum())
        assert after <= before + 1e-12 and after <= .045**2 + 1e-12
    target, step, _, _ = shortfall._risk_step(parent, parent, np.diag([.04, .05]))
    assert step == 0 and np.array_equal(target, parent)
    near_cap = np.diag([.04, .05]) * (1. + 1e-13)
    target, step, _, actual = shortfall._risk_step(parent, optimum, near_cap)
    assert 0 < step < 1 and actual <= .045**2 + 1e-12
    with pytest.raises(SignalError, match='original risk cap'):
        shortfall._risk_step(parent, optimum, near_cap * 1.01)


def test_joint_candidate_and_variance_control_match_actual_risk_not_gross_only():
    returns = np.full((126, 2), .01)
    returns[:13] = [-.10, .02]
    parent = pd.Series([.15, .15] + [0.]*5, index=spiral.SYMBOLS)
    sample = (pd.Index(spiral.SYMBOLS[:2]), returns, np.diag([.03, .02]))
    candidate, cf = shortfall._joint(None, None, parent, sample)
    matched, mf = shortfall._risk_matched(None, None, parent, sample)
    assert candidate.sum() == pytest.approx(parent.sum())
    assert matched.sum() == pytest.approx(parent.sum())
    assert cf['actual_joint_es'] < cf['original_joint_es']
    assert mf['matched_actual_risk'] == pytest.approx(cf['actual_risk'], abs=1e-10)
    assert 0 < mf['variance_line_step'] < 1
    assert matched.iloc[:2].to_list() != pytest.approx(candidate.iloc[:2].to_list())
    singular = (sample[0], returns, np.ones((2, 2))*.01)
    singular_match, singular_facts = shortfall._risk_matched(None, None, parent, singular)
    pd.testing.assert_series_equal(singular_match, parent)
    assert singular_facts['variance_line_step'] == 0.


def test_history_146_positive_prices_and_original_63_risk_are_required():
    values = market()
    parent, _ = first(signed_parent.trend_equity_state_budgeted_minimum, values)
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    sample = shortfall._sample(view, day, parent)
    assert sample is not None and sample[1].shape[0] == 126
    held = parent.index[parent.gt(0)]
    assert len(held) >= 2
    damaged = market()
    row = damaged['prices'].index[damaged['prices'].index.get_loc(day)-145]
    damaged['prices'].loc[row, held[0]] = np.nan
    damaged['observed'] = damaged['prices'].notna()
    assert shortfall._sample(spiral._inputs(damaged), day, parent) is None
    damaged = market()
    damaged['prices'].loc[row, held[0]] = 0.
    damaged['observed'] = damaged['prices'].notna()
    assert shortfall._sample(spiral._inputs(damaged), day, parent) is None


def test_public_rules_reuse_actual_r73_parent_and_keep_its_support_and_gross():
    values = market()
    parent, _ = first(signed_parent.trend_equity_state_budgeted_minimum, values)
    for function in (shortfall.trend_joint_holding_shortfall,
                     shortfall.trend_marginal_holding_shortfall,
                     shortfall.trend_tail_risk_matched_variance):
        target, facts = first(function, values)
        assert facts['holding_history_ready']
        assert target.sum() == pytest.approx(parent.sum(), abs=1e-10)
        assert target[parent.eq(0)].eq(0).all()
        assert target.ge(0).all() and target.le(.1875+1e-12).all()
    short = market(rows=140)
    parent, _ = first(signed_parent.trend_equity_state_budgeted_minimum, short)
    for function in (shortfall.trend_joint_holding_shortfall,
                     shortfall.trend_marginal_holding_shortfall,
                     shortfall.trend_tail_risk_matched_variance):
        target, facts = first(function, short)
        assert not facts['holding_history_ready']
        pd.testing.assert_series_equal(target, parent)


def test_zero_and_single_held_parent_return_exact_original_state_target():
    for variant in ('cash', 'one'):
        values = market()
        for code in (spiral.SYMBOLS if variant == 'cash' else spiral.SYMBOLS[1:]):
            values['prices'][code] = 10.
        parent, _ = first(signed_parent.trend_equity_state_budgeted_minimum, values)
        assert int(parent.gt(0).sum()) == (0 if variant == 'cash' else 1)
        for function in (shortfall.trend_joint_holding_shortfall,
                         shortfall.trend_marginal_holding_shortfall,
                         shortfall.trend_tail_risk_matched_variance):
            target, facts = first(function, values)
            assert not facts['holding_history_ready']
            pd.testing.assert_series_equal(target, parent)


def test_failed_lp_is_explicit_not_a_parent_fallback(monkeypatch):
    class Failed:
        success = False
        message = 'synthetic failure'

    monkeypatch.setattr(shortfall, 'linprog', lambda *a, **k: Failed())
    with pytest.raises(SignalError, match='first LP failed'):
        shortfall._solve_tail(np.full((126, 2), -.01), np.array([.15, .15]))


def test_future_changes_cannot_change_earlier_signal():
    values = market(rows=600, sessions=22)
    day = values['decision_dates'][0]
    original, _ = first(shortfall.trend_joint_holding_shortfall, values)
    future = {**values, 'prices': values['prices'].copy(), 'amount': values['amount'].copy()}
    future['prices'].loc[future['prices'].index > day] *= 20.
    future['amount'].loc[future['amount'].index > day] *= 4.
    changed, _ = first(shortfall.trend_joint_holding_shortfall, future)
    pd.testing.assert_series_equal(original, changed)
