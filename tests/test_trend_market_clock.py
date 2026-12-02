"""Synthetic boundary checks for the two proposed R71 trend mechanisms."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_market_clock as clock
from quant_research_signals.trend_spiral import SYMBOLS, _inputs, _trend58_parent
from quant_research_signals.operators import covariance_sigma


def market(*, trends=None, noise=None, rows=600, sessions=82):
    dates = pd.bdate_range('2018-01-01', periods=rows)
    trends = trends or [.40, .35, .30, .25, .20, .15, .10]
    noise = noise or [.012, .011, .010, .009, .001, .0012, .0014]
    t = np.arange(rows, dtype=float)
    prices = pd.DataFrame(index=dates, columns=SYMBOLS, dtype=float)
    for i, code in enumerate(SYMBOLS):
        prices[code] = 10. * np.exp(trends[i] * t / 252. + noise[i] * np.sin(.8 * t + i))
    amount = pd.DataFrame(1_000_000., index=dates, columns=SYMBOLS)
    cohort = dates[-sessions:]
    return {'sessions': cohort, 'decision_dates': cohort[:-1:20],
            'prices': prices, 'amount': amount, 'observed': prices.notna()}


def at_first(function, values):
    result = function(values)
    role, = result.targets
    day = values['decision_dates'][0]
    trace = result.details[role]['formation_trace'].iloc[0]
    return result.targets[role].loc[day], trace, result


def no_risk_limit(monkeypatch):
    monkeypatch.setattr(clock, 'live_risk_cap', lambda weights, view, day: weights)


def test_dual_absolute_gate_and_common_four_slots(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market(trends=[.20, .15, -.01, -.02, -.03, -.04, -.05],
                    noise=[.0002] * 7)
    dual, facts, _ = at_first(clock.trend_slow_dual_momentum, values)
    low, _, _ = at_first(clock.trend_slow_dual_low_volatility, values)
    relative, _, _ = at_first(clock.trend_slow_relative_only, values)
    assert facts['ready_count'] == 7 and facts['positive_count'] == 2
    assert list(dual[dual.gt(0)].index) == list(SYMBOLS[:2])
    assert dual.sum() == low.sum() == .375
    assert list(relative[relative.gt(0)].index) == list(SYMBOLS[:4])
    assert relative.sum() == .75
    assert set(dual.unique()) == {0., .1875}


def test_dual_rank_and_stable_cutoff_tie(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market()
    # Fourth and fifth legs have exactly the same full price path and score.
    values['prices'][SYMBOLS[4]] = values['prices'][SYMBOLS[3]]
    selected, facts, _ = at_first(clock.trend_slow_dual_momentum, values)
    assert facts['ready_count'] == 7
    assert facts['selected_symbols'] == list(SYMBOLS[:4])
    assert selected[SYMBOLS[3]] == .1875 and selected[SYMBOLS[4]] == 0.


def test_dual_scaled_price_ratios_tie_across_fourth_slot(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market(sessions=2)
    day = values['decision_dates'][0]
    start = values['prices'].index[values['prices'].index.get_loc(day) - 252]
    endpoints = [(10., 15.), (10., 14.), (10., 13.),
                 (1., 1.25), (10., 12.5), (100., 125.), (10., 5.)]
    for code, (first, last) in zip(SYMBOLS, endpoints):
        values['prices'].loc[start, code] = first
        values['prices'].loc[day, code] = last
    weights, facts, _ = at_first(clock.trend_slow_dual_momentum, values)
    assert facts['selected_symbols'] == list(SYMBOLS[:4])
    assert weights[SYMBOLS[3]] == .1875
    assert weights[SYMBOLS[4]] == weights[SYMBOLS[5]] == 0.


def test_dual_overflowing_ratio_order_is_still_deterministic(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market(sessions=2)
    day = values['decision_dates'][0]
    start = values['prices'].index[values['prices'].index.get_loc(day) - 252]
    path = values['prices'].loc[start:day].index
    # Smooth paths keep the 63-return volatility finite while both endpoint
    # ratios overflow binary64; the first ratio is still strictly larger.
    modulation = 1. + .01 * np.sin(.8 * np.arange(len(path)))
    modulation[[0, -1]] = 1.
    values['prices'].loc[path, SYMBOLS[0]] = np.geomspace(1e-300, 1e100, len(path)) * modulation
    values['prices'].loc[path, SYMBOLS[1]] = np.geomspace(1e-280, 1e100, len(path)) * modulation
    _, facts, _ = at_first(clock.trend_slow_dual_momentum, values)
    assert facts['selected_symbols'][:2] == list(SYMBOLS[:2])


def test_dual_rank_can_differ_from_low_volatility(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market()
    winner, _, _ = at_first(clock.trend_slow_dual_momentum, values)
    low_risk, _, _ = at_first(clock.trend_slow_dual_low_volatility, values)
    assert list(winner[winner.gt(0)].index) == list(SYMBOLS[:4])
    assert set(low_risk[low_risk.gt(0)].index) != set(winner[winner.gt(0)].index)
    assert winner.sum() == low_risk.sum() == .75


def test_dual_actual_covariance_cap_and_prelisting_cash():
    values = market(noise=[.08] * 7)
    weights, _, _ = at_first(clock.trend_slow_dual_momentum, values)
    assert 0. < weights.sum() <= .75
    assert weights.le(.1875 + 1e-12).all()
    live = weights[weights.gt(0)]
    day = values['decision_dates'][0]
    history = values['prices'].pct_change(fill_method=None).loc[:day, live.index].tail(63)
    risk = covariance_sigma(live.to_numpy(), history.cov().to_numpy() * 252)
    assert risk <= .045 + 1e-12

    early = market(rows=300, sessions=82)
    early['observed'].loc[:early['decision_dates'][0], SYMBOLS[0]] = False
    weights, _, _ = at_first(clock.trend_slow_dual_momentum, early)
    assert weights[SYMBOLS[0]] == 0.


def test_dual_future_rows_do_not_change_old_targets():
    values = market(sessions=2)
    old = [at_first(fn, values)[0] for fn in
           (clock.trend_slow_dual_momentum, clock.trend_slow_dual_low_volatility,
            clock.trend_slow_relative_only)]
    changed = {**values, 'prices':values['prices'].copy(), 'amount':values['amount'].copy()}
    changed['prices'].iloc[-1] *= 1000.
    changed['amount'].iloc[-1] *= 500.
    changed['observed'] = changed['prices'].notna()
    assert all(a.equals(at_first(fn, changed)[0]) for a, fn in zip(old,
               (clock.trend_slow_dual_momentum, clock.trend_slow_dual_low_volatility,
                clock.trend_slow_relative_only)))


def test_amount_horizon_constant_zero_days_and_units():
    assert clock._amount_horizon(np.ones(252)) == 63
    assert clock._amount_horizon(np.full(252, 1e308)) == 63
    assert clock._amount_horizon(np.full(252, 1e-308)) == 63
    a = np.ones(252)
    a[-60:] = 0.
    assert clock._amount_horizon(a) == 123
    a[-1] = 100.
    assert clock._amount_horizon(a) == 1
    varied = np.linspace(1., 2., 252)
    assert clock._amount_horizon(varied) == clock._amount_horizon(varied * 1000.)
    assert clock._amount_horizon(np.zeros(252)) is None


def test_amount_horizon_exact_budget_equality_and_one_float_step():
    rng = np.random.default_rng(42)
    for _ in range(2):
        rng.integers(0, 7, 62)
    recent = rng.integers(0, 7, 62)
    assert int(recent.sum()) == 183
    amounts = np.r_[np.full(189, 3.), recent.astype(float), 6.]
    assert np.median(amounts) == 3.
    assert clock._amount_horizon(amounts) == 63
    amounts[-1] = np.nextafter(6., 7.)
    assert clock._amount_horizon(amounts) == 63
    amounts[-1] = np.nextafter(6., 5.)
    assert clock._amount_horizon(amounts) == 64
    amounts[-1] = 6.
    assert clock._amount_horizon(amounts * 1000.) == 63
    assert clock._amount_horizon(np.ldexp(amounts, 300)) == 63


def test_activity_three_arms_same_253_272_readiness_and_constant_amount():
    values = market(sessions=2)
    outputs = [at_first(fn, values) for fn in
               (clock.trend_activity_horizon, clock.trend_activity_fixed63,
                clock.trend_activity_lag20)]
    assert all(row[0].equals(outputs[0][0]) for row in outputs)
    assert all(row[1]['ready_count'] == 7 for row in outputs)
    assert all(set(row[1]['current_horizon'].values()) == {63} for row in outputs)
    assert all(set(row[1]['old_horizon'].values()) == {63} for row in outputs)


def test_activity_current_and_old_clock_diverge_on_hand_bars(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market(sessions=2)
    code = SYMBOLS[0]
    t = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(t)
    values['amount'].iloc[pos, 0] = 100_000_000.
    values['prices'].iloc[pos - 63, 0] = 10.
    values['prices'].iloc[pos - 1, 0] = 8.
    values['prices'].iloc[pos, 0] = 9.
    observed = values['prices'].notna()
    values['observed'] = observed
    current, facts, _ = at_first(clock.trend_activity_horizon, values)
    fixed, _, _ = at_first(clock.trend_activity_fixed63, values)
    lag, _, _ = at_first(clock.trend_activity_lag20, values)
    assert facts['current_horizon'][code] == 1
    assert facts['old_horizon'][code] == 63
    assert current[code] > 0. and fixed[code] == lag[code] == 0.
    # The old clock ends exactly twenty *sessions* earlier.
    values['amount'].iloc[pos - 19, 0] = 100_000_000.
    _, unchanged, _ = at_first(clock.trend_activity_horizon, values)
    assert unchanged['old_horizon'][code] == 63
    values['amount'].iloc[pos - 20, 0] = 100_000_000.
    _, changed, _ = at_first(clock.trend_activity_horizon, values)
    assert changed['old_horizon'][code] == 1


def test_activity_price_equal_to_horizon_start_stays_cash(monkeypatch):
    no_risk_limit(monkeypatch)
    values = market(sessions=2)
    code = SYMBOLS[0]
    t = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(t)
    values['prices'].iloc[pos, 0] = values['prices'].iloc[pos - 63, 0]
    values['observed'] = values['prices'].notna()
    for fn in (clock.trend_activity_horizon, clock.trend_activity_fixed63,
               clock.trend_activity_lag20):
        weights, facts, _ = at_first(fn, values)
        assert facts['current_horizon'][code] == facts['old_horizon'][code] == 63
        assert weights[code] == 0.


@pytest.mark.parametrize('kind', ['price','amount','zero_median'])
def test_activity_all_arms_share_missing_or_zero_median_rejection(kind):
    values = market(sessions=2)
    code = SYMBOLS[0]
    t = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(t)
    if kind == 'price':
        values['observed'].iloc[pos - 252, 0] = False
    elif kind == 'amount':
        values['amount'].iloc[pos - 271, 0] = np.nan
    else:
        values['amount'].iloc[pos - 251:pos + 1, 0] = 0.
    for fn in (clock.trend_activity_horizon, clock.trend_activity_fixed63,
               clock.trend_activity_lag20):
        weights, facts, _ = at_first(fn, values)
        assert code not in facts['current_horizon']
        assert code not in facts['old_horizon']
        assert weights[code] == 0.


def test_activity_price_before_common_253_window_is_not_required():
    values = market(sessions=2)
    code = SYMBOLS[0]
    t = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(t)
    baseline = [at_first(fn, values)[0][code] for fn in
                (clock.trend_activity_horizon, clock.trend_activity_fixed63,
                 clock.trend_activity_lag20)]
    values['observed'].iloc[pos - 272, 0] = False
    changed = [at_first(fn, values)[0][code] for fn in
               (clock.trend_activity_horizon, clock.trend_activity_fixed63,
                clock.trend_activity_lag20)]
    assert changed == baseline


def test_activity_actual_risk_budget_and_future_invariance():
    values = market(noise=[.08] * 7, sessions=2)
    day = values['decision_dates'][0]
    baseline=[]
    for fn in (clock.trend_activity_horizon, clock.trend_activity_fixed63,
               clock.trend_activity_lag20):
        weights, facts, _ = at_first(fn, values)
        assert weights.sum() <= .75 + 1e-12
        assert weights.le(.1875 + 1e-12).all()
        live = weights[weights.gt(0)]
        if not live.empty:
            history = values['prices'].pct_change(fill_method=None).loc[:day, live.index].tail(63)
            assert covariance_sigma(live.to_numpy(), history.cov().to_numpy() * 252) <= .045 + 1e-12
        baseline.append((weights, facts))
    changed={**values,'prices':values['prices'].copy(),'amount':values['amount'].copy()}
    changed['prices'].iloc[-1] *= 1000.
    changed['amount'].iloc[-1] *= 1000.
    changed['observed']=changed['prices'].notna()
    for (weights, facts), fn in zip(baseline,
            (clock.trend_activity_horizon, clock.trend_activity_fixed63,
             clock.trend_activity_lag20)):
        later, later_facts, _ = at_first(fn, changed)
        assert weights.equals(later)
        assert facts['current_horizon'] == later_facts['current_horizon']
        assert facts['old_horizon'] == later_facts['old_horizon']


def rebound_market(*, other_up_count=6, two_rebounds=False):
    values = market(sessions=2, noise=[.001] * 7)
    day = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(day)
    for code in SYMBOLS[other_up_count:6]:
        path = values['prices'][code].to_numpy(copy=True)
        path[pos - 20:pos + 1] = path[pos - 20] * np.exp(np.linspace(0, -.02, 21))
        values['prices'][code] = path
    for code in ([SYMBOLS[5], SYMBOLS[6]] if two_rebounds else [SYMBOLS[6]]):
        path = 10. * np.exp(-.3 * np.arange(len(values['prices'])) / 252.)
        path[pos - 20:pos + 1] = path[pos - 20] * np.exp(np.linspace(0, .02, 21))
        values['prices'][code] = path
    values['observed'] = values['prices'].notna()
    return values


def test_rebound_majority_uses_true_parent_and_reallocates_same_gross():
    values = rebound_market()
    day = values['decision_dates'][0]
    view = _inputs(values)
    parent, _, _, _ = _trend58_parent(view, day)
    code = SYMBOLS[6]
    assert parent[code] == 0. and parent.sum() > 0.
    target, facts, _ = at_first(clock.trend_rebound_breadth, values)
    no_breadth, _, _ = at_first(clock.trend_rebound_no_breadth, values)
    nonmajority, _, _ = at_first(clock.trend_rebound_nonmajority, values)
    assert facts['base_rebound_count'] == facts['majority_count'] == 1
    assert facts['nonmajority_count'] == 0
    assert facts['other_up_counts'][code] == facts['other_ready_counts'][code] == 6
    assert facts['selected_symbols'] == [code] and facts['risk_step'] == 1.
    assert abs(facts['gross_residual']) < 1e-12
    assert np.isclose(target[code], parent.sum() / 4., atol=1e-12)
    assert np.allclose(target.loc[list(SYMBOLS[:6])],
                       .75 * parent.loc[list(SYMBOLS[:6])])
    assert abs(target.sum() - parent.sum()) < 1e-12
    assert target.equals(no_breadth) and nonmajority.equals(parent)
    assert target.le(.1875 + 1e-12).all()


def test_rebound_even_breadth_tie_separates_both_controls():
    values = rebound_market(other_up_count=3)
    day = values['decision_dates'][0]
    parent, _, _, _ = _trend58_parent(_inputs(values), day)
    majority, facts, _ = at_first(clock.trend_rebound_breadth, values)
    no_breadth, no_facts, _ = at_first(clock.trend_rebound_no_breadth, values)
    nonmajority, non_facts, _ = at_first(clock.trend_rebound_nonmajority, values)
    code = SYMBOLS[6]
    assert facts['other_up_counts'][code] == 3
    assert facts['other_ready_counts'][code] == 6
    assert facts['base_rebound_count'] == facts['nonmajority_count'] == 1
    assert facts['majority_count'] == facts['selected_count'] == 0
    assert majority.equals(parent)
    assert no_facts['selected_count'] == non_facts['selected_count'] == 1
    assert no_breadth.equals(nonmajority) and no_breadth[code] > 0.


def test_rebound_two_legs_split_one_quarter_by_inverse_volatility():
    values = rebound_market(two_rebounds=True)
    day = values['decision_dates'][0]
    view = _inputs(values)
    parent, _, _, _ = _trend58_parent(view, day)
    target, facts, _ = at_first(clock.trend_rebound_breadth, values)
    added = list(SYMBOLS[-2:])
    assert parent.loc[added].eq(0).all()
    assert facts['selected_symbols'] == added
    assert facts['risk_step'] > 0.
    sigma = view['sigma'].loc[day, added]
    inverse = sigma.min() / sigma
    expected_added = (parent.sum() / 4. * facts['risk_step']
                      * inverse / inverse.sum())
    assert np.allclose(target.loc[added], expected_added)
    assert np.allclose(target.loc[list(SYMBOLS[:5])],
                       parent.loc[list(SYMBOLS[:5])] * (1. - .25 * facts['risk_step']))
    assert abs(target.sum() - parent.sum()) < 1e-12


def test_rebound_requires_three_other_mature_legs_and_strict_price_turn():
    values = rebound_market()
    day = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(day)
    code = SYMBOLS[6]
    for other in SYMBOLS[2:6]:
        values['observed'].loc[values['prices'].index[pos - 252], other] = False
    for fn in (clock.trend_rebound_breadth, clock.trend_rebound_no_breadth,
               clock.trend_rebound_nonmajority):
        target, facts, _ = at_first(fn, values)
        parent, _, _, _ = _trend58_parent(_inputs(values), day)
        assert facts['ready_count'] == 3
        assert facts['base_rebound_count'] == facts['selected_count'] == 0
        assert target.equals(parent)

    values = rebound_market()
    values['prices'].loc[day, code] = values['prices'].iloc[pos - 20][code]
    values['observed'] = values['prices'].notna()
    target, facts, _ = at_first(clock.trend_rebound_no_breadth, values)
    assert facts['base_rebound_count'] == 0 and target[code] == 0.

    values = rebound_market()
    parent = pd.Series(0., index=SYMBOLS)
    parent[SYMBOLS[0]] = .1
    long_start = values['prices'].iloc[pos - 252][code]
    values['prices'].loc[values['prices'].index[pos - 20], code] = long_start
    values['prices'].loc[day, code] = long_start * 1.01
    base, _, _, _, _ = clock._rebound_breadth(_inputs(values), day, parent)
    assert not base[code]  # Long decline requires strict inequality too.


def test_rebound_original_covariance_cap_limits_full_rotation(monkeypatch):
    values = rebound_market()
    day = values['decision_dates'][0]
    pos = values['prices'].index.get_loc(day)
    code = SYMBOLS[6]
    path = values['prices'][code].to_numpy(copy=True)
    p20, now = path[pos - 20], path[pos]
    path[pos - 63:pos + 1] *= 1. + .30 * np.sin(1.7 * np.arange(64))
    path[pos - 20], path[pos] = p20, now
    values['prices'][code] = path
    values['observed'] = values['prices'].notna()
    parent = pd.Series(0., index=SYMBOLS)
    parent[SYMBOLS[0]] = .15
    monkeypatch.setattr(clock, '_trend58_parent',
                        lambda view, day: (parent, None, None, None))
    target, facts, _ = at_first(clock.trend_rebound_breadth, values)
    assert facts['selected_count'] == 1
    assert 0. < facts['risk_step'] < 1.
    assert abs(target.sum() - parent.sum()) < 1e-12
    assert abs(facts['gross_residual']) < 1e-12
    assert np.isclose(target[code], .15 / 4. * facts['risk_step'])
    view = _inputs(values)
    held = target.index[target.gt(0)]
    history = view['returns'].loc[:day, held].tail(63)
    risk = covariance_sigma(target.loc[held].to_numpy(),
                            history.cov().to_numpy() * 252)
    assert risk <= .045 + 1e-12
    assert abs(risk - .045) < 1e-10


def test_rebound_parent_cash_does_not_create_new_exposure(monkeypatch):
    values = rebound_market()
    parent = pd.Series(0., index=SYMBOLS)
    monkeypatch.setattr(clock, '_trend58_parent',
                        lambda view, day: (parent, None, None, None))
    for fn in (clock.trend_rebound_breadth, clock.trend_rebound_no_breadth,
               clock.trend_rebound_nonmajority):
        target, facts, _ = at_first(fn, values)
        assert facts['parent_gross'] == facts['target_gross'] == 0.
        assert facts['selected_count'] == facts['risk_step'] == 0.
        assert target.equals(parent)


def test_rebound_future_price_does_not_change_prior_target():
    values = rebound_market()
    before = [at_first(fn, values)[0] for fn in
              (clock.trend_rebound_breadth, clock.trend_rebound_no_breadth,
               clock.trend_rebound_nonmajority)]
    changed = {**values, 'prices': values['prices'].copy()}
    changed['prices'].iloc[-1] *= 100.
    changed['observed'] = changed['prices'].notna()
    after = [at_first(fn, changed)[0] for fn in
             (clock.trend_rebound_breadth, clock.trend_rebound_no_breadth,
              clock.trend_rebound_nonmajority)]
    assert all(a.equals(b) for a, b in zip(before, after))
