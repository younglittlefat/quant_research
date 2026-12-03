"""Synthetic R72 support/allocation boundaries; no frozen ETF prices or accounts."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_support_allocation as support
from quant_research_signals import trend_spiral as spiral
from quant_research_signals import trend_horizon_allocation as horizon
from quant_research_signals.operators import covariance_sigma


def market():
    dates = pd.bdate_range('2018-01-01', periods=560)
    t = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for k, code in enumerate(spiral.SYMBOLS):
        r = .00035 + .0015*np.sin(t/(5.+k)+k)
        prices[code] = 10.*np.cumprod(1.+r)
    amount = pd.DataFrame(1_000_000., index=dates, columns=spiral.SYMBOLS)
    sessions = dates[-42:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': amount, 'observed': prices.notna()}


def first(function, values):
    result = function(values)
    role = next(iter(result.targets))
    day = values['decision_dates'][0]
    trace = result.details[role]['formation_trace'].set_index('formation_date').loc[day]
    return result.targets[role].loc[day], trace, result


def parent_as(monkeypatch, weights):
    p = pd.Series(weights, index=spiral.SYMBOLS, dtype=float)

    def fixed(view, day):
        selected = p.gt(0)
        return p.copy(), selected, selected.copy(), pd.Series(0., index=p.index)

    monkeypatch.setattr(support, 'trend58_parent', fixed)
    return p


def test_union_adds_only_mature_positive_t43_and_preserves_true_parent(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.1875, 0, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    # One positive long path, one negative long path, and one immature leg.
    values['prices'].iloc[:t+1, 1] = 10.*1.001**np.arange(t+1)
    values['prices'].iloc[:t+1, 2] = 10.*0.999**np.arange(t+1)
    values['prices'].iloc[t-252, 3] = np.nan
    values['observed'] = values['prices'].notna()
    candidate, facts, _ = first(support.trend_union_minimum_variance, values)
    mature, control, _ = first(support.trend_mature_universe_minimum_variance, values)
    assert '159920.SZ' in facts['extra_symbols']
    assert '513520.SH' not in facts['extra_symbols']
    assert '513520.SH' in control['extra_symbols']
    assert spiral.SYMBOLS[3] not in control['extra_symbols']
    assert candidate.sum() == pytest.approx(p.sum())
    assert mature.sum() == pytest.approx(p.sum())
    assert candidate[spiral.SYMBOLS[1]] > 0
    assert facts['mature_total_count'] == 6
    assert facts['mature_extra_count'] == 5
    assert facts['realized_positive_extra_count'] <= facts['qp_positive_extra_count']
    assert candidate.ge(0).all() and candidate.le(.1875+1e-12).all()
    assert 0 <= facts['risk_step'] <= 1.


def test_union_keeps_capped_one_leg_parent_and_cash_parent(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.1875, 0, 0, 0, 0, 0, 0])
    candidate, facts, _ = first(support.trend_union_minimum_variance, values)
    assert facts['held_count'] == 1 and candidate.sum() == pytest.approx(.1875)
    assert p.iloc[0] == .1875
    parent_as(monkeypatch, [0.]*7)
    for function in (support.trend_union_minimum_variance,
                     support.trend_mature_universe_minimum_variance):
        target, facts, _ = first(function, values)
        assert target.eq(0).all() and facts['risk_step'] == 0


def test_union_253_positive_close_boundary_and_parent_63_guard(monkeypatch):
    values = market()
    parent_as(monkeypatch, [.15, 0, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    view = spiral._inputs(values)
    assert support._mature_extra(view, day).all()
    short = {**values, 'prices': values['prices'].copy()}
    short['prices'].iloc[t-252, 1] = np.nan
    short['observed'] = short['prices'].notna()
    assert not support._mature_extra(spiral._inputs(short), day).iloc[1]
    # Even when only a single original parent leg is held, its risk history
    # cannot be silently discarded from the optimizer.
    broken = {**values, 'prices': values['prices'].copy()}
    broken['prices'].iloc[t-20, 0] = np.nan
    broken['observed'] = broken['prices'].notna()
    with pytest.raises(Exception, match='selected leg return history incomplete'):
        first(support.trend_mature_universe_minimum_variance, broken)


def test_union_uses_actual_positive_t43_target_not_only_signal(monkeypatch):
    values = market()
    parent_as(monkeypatch, [.15, 0, 0, 0, 0, 0, 0])
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    mature = support._mature_extra(view, day)
    assert support._positive_t43(view, day, mature).any()
    monkeypatch.setattr(support, 'allocate_trend_weights',
                        lambda view, day, selected: pd.Series(0., index=spiral.SYMBOLS))
    assert not support._positive_t43(view, day, mature).any()
    target, facts, _ = first(support.trend_union_minimum_variance, values)
    assert facts['extra_count'] == 0 and target.iloc[0] == pytest.approx(.15)


def test_holding_twenty_day_matrix_is_all_221_completed_overlapping_sums():
    rng = np.random.default_rng(23)
    history = pd.DataFrame(rng.normal(0., .01, (240, 3)))
    daily = history.cov().to_numpy()
    actual, n = support._twenty_day_matrix(history, daily)
    manual = np.stack([history.iloc[i:i+20].sum(axis=0).to_numpy()
                       for i in range(221)])
    held = np.cov(manual, rowvar=False, ddof=1)/20.
    expected = .5*(held+np.diag(np.diag(daily)))
    assert n == 221
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-16)
    assert not np.allclose(actual, support._daily_matrix(history, daily)[0])


def test_holding_missing_240_return_reverts_both_arms_to_parent(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    values['prices'].iloc[t-120, 0] = np.nan
    values['observed'] = values['prices'].notna()
    for function in (support.trend_holding_horizon_minimum_variance,
                     support.trend_long_daily_minimum_variance):
        target, facts, _ = first(function, values)
        assert target.equals(p)
        assert facts['history_ready'] == False
    values = market()
    for function in (support.trend_holding_horizon_minimum_variance,
                     support.trend_long_daily_minimum_variance):
        target, facts, _ = first(function, values)
        expected_windows = 221 if function is support.trend_holding_horizon_minimum_variance else 0
        assert facts['history_ready'] == True and facts['history_sessions'] == 240
        assert facts['twenty_day_windows_used'] == expected_windows
        assert target.sum() == pytest.approx(p.sum())


def test_holding_one_leg_and_original_63_risk_are_preserved(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.15, 0, 0, 0, 0, 0, 0])
    for function in (support.trend_holding_horizon_minimum_variance,
                     support.trend_long_daily_minimum_variance):
        target, facts, _ = first(function, values)
        assert target.sum() == pytest.approx(p.sum())
        assert target.iloc[0] == pytest.approx(.15)
        assert facts['held_count'] == 1
    parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    target, _, _ = first(support.trend_holding_horizon_minimum_variance, values)
    view = spiral._inputs(values)
    covariance = view['returns'].loc[:values['decision_dates'][0], list(spiral.SYMBOLS[:2])].tail(63).cov().to_numpy()*252
    assert covariance_sigma(target.iloc[:2].to_numpy(), covariance) <= .045+1e-10


def test_holding_239_returns_is_not_promoted_to_240(monkeypatch):
    values = market()
    parent = parent_as(monkeypatch, [.12, .12, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    # Missing P_(t-240) removes only the oldest return from the required 240.
    broken = {**values, 'prices': values['prices'].copy()}
    broken['prices'].iloc[t-240, 0] = np.nan
    broken['observed'] = broken['prices'].notna()
    for fn in (support.trend_holding_horizon_minimum_variance,
               support.trend_long_daily_minimum_variance):
        target, facts, _ = first(fn, broken)
        assert target.equals(parent) and not facts['history_ready']


def test_variable_capacity_waterfill_redistributes_exactly_and_full_saturation():
    result = support._variable_capacity_waterfill([3., 1., 1.],
                                                   [.1875, .375, .1875], .5)
    np.testing.assert_allclose(result, [.1875, .15625, .15625], rtol=0, atol=1e-15)
    full = support._variable_capacity_waterfill([3., 1., 1.],
                                                 [.1875, .375, .1875], .75)
    np.testing.assert_allclose(full, [.1875, .375, .1875], rtol=0, atol=1e-15)


def test_group_uses_all_ready_legs_even_negative_magnitude(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    # A negative constituent still belongs to the EQUITY mean and covariance.
    values['prices'].iloc[:t+1, 2] = 10.*0.999**np.arange(t+1)
    values['observed'] = values['prices'].notna()
    view = spiral._inputs(values)
    evidence, returns, _, ready = support._group_evidence(view, day)
    assert ready[spiral.SYMBOLS[2]]
    equity = evidence['EQUITY']
    assert equity['ready_symbols'] == list(spiral.SYMBOLS[:3])
    expected = (returns.loc[:, list(spiral.SYMBOLS[:3])].mean().mean())
    assert equity['mean_magnitude'] == pytest.approx(expected)
    target, facts, _ = first(support.trend_group_strength_allocation, values)
    assert facts['parent_gross'] == pytest.approx(p.sum())
    assert target.sum() <= p.sum()+1e-12


def test_group_mapping_reuses_prior_economic_bucket_constants():
    assert support.GROUPS == (
        ('EQUITY', horizon.EQUITY), ('GOLD', horizon.GOLD),
        ('INDUSTRIAL', horizon.INDUSTRIAL),
        ('AGRICULTURE', horizon.AGRICULTURE))


def test_group_exact_constant_nonzero_daily_path_has_zero_sigma(monkeypatch):
    values = market()
    parent_as(monkeypatch, [.15, 0, 0, 0, 0, 0, 0])
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    history = view['returns'].loc[:day].tail(63).index
    gold = spiral.SYMBOLS[3]
    constant = .12345678912345
    view['returns'].loc[history, gold] = constant
    view['sigma'].loc[day, gold] = .1
    evidence, _, _, ready = support._group_evidence(view, day)
    assert ready[gold] and evidence['GOLD']['mean_magnitude'] > 0
    assert evidence['GOLD']['group_sigma'] == 0.
    assert not evidence['GOLD']['positive']
    # Other genuinely changing groups retain the ordinary sample std value.
    industrial = evidence['INDUSTRIAL']
    actual = view['returns'].loc[history, list(horizon.INDUSTRIAL)].mean(axis=1)
    assert industrial['group_sigma'] == pytest.approx(float(actual.std(ddof=1)*np.sqrt(252)))


def test_group_controls_share_budget_and_budgeted_parent_preserves_cash(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    candidate, facts, _ = first(support.trend_group_strength_allocation, values)
    inverse, inverse_facts, _ = first(support.trend_group_inverse_risk, values)
    diagonal, diagonal_facts, _ = first(support.trend_group_diagonal_legs, values)
    budgeted, control_facts, _ = first(support.trend_group_budgeted_parent, values)
    assert facts['budget_before_risk'] == inverse_facts['budget_before_risk']
    assert facts['budget_before_risk'] == diagonal_facts['budget_before_risk']
    assert facts['included_groups'] == inverse_facts['included_groups'] == diagonal_facts['included_groups']
    assert budgeted.sum() == pytest.approx(candidate.sum())
    assert control_facts['gross_residual'] == pytest.approx(0.)
    assert budgeted.loc[p.gt(0)].to_numpy() == pytest.approx(
        (p.loc[p.gt(0)]*candidate.sum()/p.sum()).to_numpy())
    for target in (candidate, inverse, diagonal, budgeted):
        assert target.ge(0).all() and target.le(.1875+1e-12).all()


def test_group_strength_inverse_and_diagonal_controls_are_distinct_when_evidence_differs():
    values = market()
    candidate, candidate_facts, _ = first(support.trend_group_strength_allocation, values)
    inverse, inverse_facts, _ = first(support.trend_group_inverse_risk, values)
    diagonal, diagonal_facts, _ = first(support.trend_group_diagonal_legs, values)
    assert candidate_facts['included_groups'] == inverse_facts['included_groups']
    assert candidate_facts['budget_before_risk'] == inverse_facts['budget_before_risk']
    assert candidate_facts['groups']['GOLD']['budget'] != pytest.approx(
        inverse_facts['groups']['GOLD']['budget'])
    assert diagonal_facts['groups']['GOLD']['budget'] == pytest.approx(
        candidate_facts['groups']['GOLD']['budget'])
    assert not candidate.equals(inverse) and not candidate.equals(diagonal)


def test_group_full_saturation_and_single_leg_equivalence(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.1875, 0, 0, .1875, .1875, 0, .1875])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    for code in (spiral.SYMBOLS[1], spiral.SYMBOLS[2], spiral.SYMBOLS[5]):
        values['amount'].loc[values['amount'].index[t-62:t+1], code] = 0.
    for fn in (support.trend_group_strength_allocation,
               support.trend_group_inverse_risk,
               support.trend_group_diagonal_legs):
        target, facts, _ = first(fn, values)
        assert facts['budget_before_risk'] == pytest.approx(.75)
        assert all(group['budget'] == pytest.approx(group['capacity'])
                   for group in facts['groups'].values() if group['positive'])
        pd.testing.assert_series_equal(target, p, check_names=False)
    parent_as(monkeypatch, [.1875, 0, 0, 0, 0, 0, 0])
    values['amount'].loc[values['amount'].index[t-62:t+1], list(spiral.SYMBOLS[3:])] = 0.
    for fn in (support.trend_group_strength_allocation,
               support.trend_group_inverse_risk,
               support.trend_group_diagonal_legs,
               support.trend_group_budgeted_parent):
        target, facts, _ = first(fn, values)
        assert facts['budget_before_risk'] == pytest.approx(.1875)
        assert target.iloc[0] == pytest.approx(.1875)
        assert target.iloc[1:].eq(0).all()


def test_group_final_original_63_risk_cap_only_shrinks(monkeypatch):
    values = market()
    p = parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    t = np.arange(len(values['prices']), dtype=float)
    for k, code in enumerate(spiral.SYMBOLS):
        values['prices'][code] = 10.*np.cumprod(1.+.001+.025*np.sin(t/3.+k))
    values['observed'] = values['prices'].notna()
    target, facts, _ = first(support.trend_group_strength_allocation, values)
    assert facts['risk_scale'] < 1.
    assert target.sum() < facts['gross_before_risk'] <= p.sum()+1e-12
    view = spiral._inputs(values)
    active = target.index[target.gt(0)]
    sample = view['returns'].loc[:values['decision_dates'][0], active].tail(63).cov().to_numpy()*252
    assert covariance_sigma(target.loc[active].to_numpy(), sample) <= .045+1e-10


def test_group_nonpositive_or_zero_amount_yields_cash(monkeypatch):
    values = market()
    parent_as(monkeypatch, [0.]*7)
    for function in (support.trend_group_strength_allocation,
                     support.trend_group_inverse_risk,
                     support.trend_group_diagonal_legs,
                     support.trend_group_budgeted_parent):
        target, _, _ = first(function, values)
        assert target.eq(0).all()
    parent_as(monkeypatch, [.15, 0, 0, 0, 0, 0, 0])
    broken = market()
    broken['amount'].loc[:broken['decision_dates'][0], :] = 0.
    for function in (support.trend_group_strength_allocation,
                     support.trend_group_inverse_risk,
                     support.trend_group_diagonal_legs,
                     support.trend_group_budgeted_parent):
        target, facts, _ = first(function, broken)
        assert target.eq(0).all() and facts['ready_count'] == 0
    negative = market()
    t = np.arange(len(negative['prices']), dtype=float)
    for k, code in enumerate(spiral.SYMBOLS):
        negative['prices'][code] = 10.*np.cumprod(1.-.001+.0002*np.sin(t/7.+k))
    negative['observed'] = negative['prices'].notna()
    target, facts, _ = first(support.trend_group_strength_allocation, negative)
    assert target.eq(0).all() and facts['ready_count'] == 7
    assert facts['included_groups'] == [] and facts['budget_before_risk'] == 0.


def test_group_excludes_zero_sum_negative_or_missing_amount_without_changing_clock(monkeypatch):
    values = market()
    parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    trial = {**values, 'amount': values['amount'].copy()}
    trial['amount'].iloc[t-62:t+1, 0] = 0.
    trial['amount'].iloc[t-20, 1] = -1.
    trial['amount'].iloc[t-10, 2] = np.nan
    view = spiral._inputs(trial)
    evidence, _, _, ready = support._group_evidence(view, day)
    assert not ready.iloc[:3].any() and evidence['EQUITY']['ready_count'] == 0
    target, facts, _ = first(support.trend_group_strength_allocation, trial)
    assert target.sum() <= .3+1e-12 and facts['ready_count'] == 4


def test_group_63_day_return_boundary_and_single_member_capacity(monkeypatch):
    values = market()
    parent_as(monkeypatch, [.1875, 0, 0, 0, 0, 0, 0])
    day = values['decision_dates'][0]
    t = values['prices'].index.get_loc(day)
    broken = {**values, 'prices': values['prices'].copy()}
    broken['prices'].iloc[t-63, 3] = np.nan
    broken['observed'] = broken['prices'].notna()
    evidence, _, _, ready = support._group_evidence(spiral._inputs(broken), day)
    assert not ready[spiral.SYMBOLS[3]] and evidence['GOLD']['ready_count'] == 0
    # A single ready member cannot receive more than one original leg cap.
    target, facts, _ = first(support.trend_group_strength_allocation, values)
    for label, group in facts['groups'].items():
        assert group['budget'] <= group['capacity']+1e-12
        if group['ready_count'] == 1 and group['positive']:
            assert group['capacity'] == .1875
    assert target.le(.1875+1e-12).all()


def test_all_three_directions_ignore_future_price_and_amount(monkeypatch):
    values = market()
    values['sessions'] = values['sessions'][:21]
    values['decision_dates'] = values['sessions'][:-1:20]
    parent_as(monkeypatch, [.15, .15, 0, 0, 0, 0, 0])
    functions = (support.trend_union_minimum_variance,
                 support.trend_holding_horizon_minimum_variance,
                 support.trend_group_strength_allocation)
    before = [first(fn, values)[0] for fn in functions]
    future = {**values, 'prices': values['prices'].copy(),
              'amount': values['amount'].copy()}
    day = values['decision_dates'][0]
    future['prices'].loc[future['prices'].index > day] *= 1.3
    future['amount'].loc[future['amount'].index > day] *= 7.
    future['observed'] = future['prices'].notna()
    after = [first(fn, future)[0] for fn in functions]
    for a, b in zip(before, after):
        pd.testing.assert_series_equal(a, b)
