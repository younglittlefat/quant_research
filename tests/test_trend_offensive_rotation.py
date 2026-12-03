"""Synthetic-only R74 category and incumbent formation checks."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_full_capital_rotation as offense
from quant_research_signals import trend_spiral as spiral


def market(drifts=None, rows=620, sessions=82):
    drifts = drifts or [.30, .25, -.05, .10, .08, .04, -.02]
    dates = pd.bdate_range('2018-01-01', periods=rows)
    t = np.arange(rows, dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, symbol in enumerate(spiral.SYMBOLS):
        prices[symbol] = 10. * np.exp(drifts[i]*t/252. + .003*np.sin(.55*t+i))
    cohort = dates[-sessions:]
    return {'sessions': cohort, 'decision_dates': cohort[:-1:20],
            'prices': prices, 'amount': pd.DataFrame(1e6, index=dates, columns=spiral.SYMBOLS),
            'observed': prices.notna()}


def formation(function, values, index=0):
    result = function(values)
    role, = result.targets
    day = result.decisions[index]
    trace = result.details[role]['formation_trace'].iloc[index]
    return result.targets[role].loc[day], trace, result


def test_economic_champion_and_two_same_cash_direct_controls():
    values = market()
    candidate, facts, _ = formation(offense.trend_winning_economic_class, values)
    all_members, all_facts, _ = formation(offense.trend_winning_class_all_members, values)
    spread, spread_facts, _ = formation(offense.trend_positive_classes_equal, values)
    symbols = spiral.SYMBOLS
    assert facts['winner_group'] == all_facts['winner_group'] == spread_facts['winner_group'] == 'EQUITY'
    assert facts['positive_groups'] == ['EQUITY', 'GOLD', 'INDUSTRIAL']
    assert candidate.loc[list(symbols[:2])].to_list() == pytest.approx([.5, .5])
    assert candidate[symbols[2]] == 0.
    assert all_members.loc[list(symbols[:3])].to_list() == pytest.approx([1/3]*3)
    assert spread[symbols[0]] == pytest.approx(1/6)
    assert spread[symbols[3]] == pytest.approx(1/3)
    assert spread[symbols[4]] == spread[symbols[5]] == pytest.approx(1/6)
    assert candidate.sum() == pytest.approx(1.)
    assert all_members.sum() == pytest.approx(candidate.sum())
    assert spread.sum() == pytest.approx(candidate.sum())


def test_group_requires_all_members_and_missing_or_zero_price_excludes_it():
    values = market()
    day = values['decision_dates'][0]
    bad = values['prices'].index[values['prices'].index.get_loc(day)-200]
    values['prices'].loc[bad, spiral.SYMBOLS[2]] = np.nan
    values['observed'] = values['prices'].notna()
    candidate, facts, _ = formation(offense.trend_winning_economic_class, values)
    assert facts['ready_count'] == 6 and facts['winner_group'] == 'GOLD'
    assert candidate[spiral.SYMBOLS[3]] == 1.
    values['prices'].loc[bad, spiral.SYMBOLS[2]] = 0.
    values['observed'] = values['prices'].notna()
    _, zero_facts, _ = formation(offense.trend_winning_economic_class, values)
    assert zero_facts['winner_group'] == 'GOLD'


def test_flat_positive_price_member_counts_for_class_but_not_winner_risk():
    values = market()
    flat = spiral.SYMBOLS[2]
    values['prices'][flat] = 10.  # Complete positive 253-price path, zero sigma.
    category, facts, _ = formation(offense.trend_winning_economic_class, values)
    all_members, control_facts, _ = formation(offense.trend_winning_class_all_members, values)
    individual, winner_facts, _ = formation(offense.trend_reselected_winner, values)
    assert facts['ready_count'] == control_facts['ready_count'] == 7
    assert facts['winner_group'] == 'EQUITY'
    assert category[flat] == 0. and category.sum() == pytest.approx(1.)
    assert all_members[flat] == pytest.approx(1/3)
    assert winner_facts['ready_count'] == 6
    assert individual[flat] == 0.


def test_equal_class_score_breaks_tie_in_frozen_group_order():
    values = market(drifts=[-.05, -.05, -.05, .25, -.05, -.05, .25])
    values['prices'][spiral.SYMBOLS[6]] = values['prices'][spiral.SYMBOLS[3]]
    target, facts, _ = formation(offense.trend_winning_economic_class, values)
    assert facts['positive_groups'] == ['GOLD', 'AGRICULTURE']
    assert facts['winner_group'] == 'GOLD'
    assert target[spiral.SYMBOLS[3]] == 1.


def test_identical_price_paths_choose_first_class_and_keep_float_trace():
    values = market(drifts=[.12, .12, .12, .12, -.05, -.05, -.05])
    path = values['prices'][spiral.SYMBOLS[0]].copy()
    for symbol in spiral.SYMBOLS[1:4]:
        values['prices'][symbol] = path
    target, facts, _ = formation(offense.trend_winning_economic_class, values)
    assert facts['positive_groups'] == ['EQUITY', 'GOLD']
    assert facts['winner_group'] == 'EQUITY'
    assert target.loc[list(spiral.SYMBOLS[:3])].to_list() == pytest.approx([1/3]*3)
    assert target[spiral.SYMBOLS[3]] == 0.
    assert all(not isinstance(value, offense.Fraction) for value in facts.to_list())


def test_archived_float_class_mean_tie_and_one_ulp_difference(monkeypatch):
    values = market()
    same = 0.11999999999999986
    ready = pd.Series(True, index=spiral.SYMBOLS)
    scores = pd.Series(-.1, index=spiral.SYMBOLS, dtype=float)
    scores.loc[list(spiral.SYMBOLS[:3])] = same
    scores[spiral.SYMBOLS[3]] = same

    monkeypatch.setattr(offense, '_trend_signals',
                        lambda view, day: (ready.copy(), scores.copy()))
    tied, facts, _ = formation(offense.trend_winning_economic_class, values)
    assert facts['positive_groups'] == ['EQUITY', 'GOLD']
    assert facts['winner_group'] == 'EQUITY'
    assert tied.loc[list(spiral.SYMBOLS[:3])].to_list() == pytest.approx([1/3]*3)
    assert tied[spiral.SYMBOLS[3]] == 0.

    scores[spiral.SYMBOLS[3]] = np.nextafter(same, np.inf)
    higher, facts, _ = formation(offense.trend_winning_economic_class, values)
    assert facts['winner_group'] == 'GOLD'
    assert higher[spiral.SYMBOLS[3]] == 1.
    scores[spiral.SYMBOLS[3]] = np.nextafter(same, -np.inf)
    lower, facts, _ = formation(offense.trend_winning_economic_class, values)
    assert facts['winner_group'] == 'EQUITY'
    assert lower[spiral.SYMBOLS[3]] == 0.


def test_no_positive_group_or_flat_risk_means_cash():
    for values in (market(drifts=[-.08]*7), market()):
        if values['prices'].iloc[-1, 0] > values['prices'].iloc[0, 0]:
            values['prices'].loc[:] = 10.
        for function in (offense.trend_winning_economic_class,
                         offense.trend_winning_class_all_members,
                         offense.trend_positive_classes_equal):
            target, facts, _ = formation(function, values)
            assert target.eq(0).all() and facts['target_gross'] == 0.


def test_252_session_maturity_boundary_and_negative_class_average():
    short = market(rows=252, sessions=2)
    for function in offense.OFFENSIVE_ROTATION_RULES:
        target, facts, _ = formation(function, short)
        assert target.eq(0).all() and facts['ready_count'] == 0
    exact = market(rows=254, sessions=2)
    _, exact_facts, _ = formation(offense.trend_reselected_winner, exact)
    assert exact_facts['ready_count'] == 7
    # One positive equity member cannot turn a negative whole class positive.
    values = market(drifts=[.10, -.30, -.30, -.05, -.05, -.05, -.05])
    category, facts, _ = formation(offense.trend_winning_economic_class, values)
    leader, _, _ = formation(offense.trend_reselected_winner, values)
    assert category.eq(0).all() and facts['positive_group_count'] == 0
    assert leader[spiral.SYMBOLS[0]] == 1.


def test_incumbent_stays_despite_new_stronger_market_then_exits_on_own_sign():
    values = market(drifts=[.40, .30, -.05, -.05, -.05, -.05, -.05])
    t0, t1, t2 = values['decision_dates'][:3]
    first, second = spiral.SYMBOLS[:2]
    values['prices'].loc[values['prices'].index > t0, second] *= 2.
    values['prices'].loc[values['prices'].index > t1, first] *= .20
    candidate = offense.trend_incumbent_winner(values)
    reselected = offense.trend_reselected_winner(values)
    winner = candidate.targets['candidate']
    quick = reselected.targets['control']
    trace = candidate.details['candidate']['formation_trace']
    assert winner.loc[t0, first] == 1.
    assert winner.loc[t1, first] == 1. and quick.loc[t1, second] == 1.
    assert bool(trace.iloc[1]['retained_by_gate'])
    assert winner.loc[t2, second] == 1.
    assert not bool(trace.iloc[2]['retained_by_gate'])
    assert candidate.decisions.equals(values['sessions'][:-1:20])
    assert t0 + pd.offsets.BDay(5) not in candidate.decisions


def test_fast_confirmation_and_reselection_can_choose_the_same_old_leg():
    values = market(drifts=[.40, .30, -.05, -.05, -.05, -.05, -.05])
    t0, t1 = values['decision_dates'][:2]
    first, second = spiral.SYMBOLS[:2]
    values['prices'].loc[values['prices'].index > t0, first] *= .90
    values['prices'].loc[values['prices'].index > t0, second] *= 2.
    held = offense.trend_incumbent_winner(values)
    fast = offense.trend_fast_confirmed_incumbent(values)
    assert held.targets['candidate'].loc[t1, first] == 1.
    assert fast.targets['control'].loc[t1, second] == 1.
    assert not bool(fast.details['control']['formation_trace'].iloc[1]['retained_by_gate'])
    same = market(drifts=[.50, .30, -.05, -.05, -.05, -.05, -.05])
    same['prices'].loc[same['prices'].index > t0, first] *= .90
    still_first = offense.trend_fast_confirmed_incumbent(same)
    trace = still_first.details['control']['formation_trace'].iloc[1]
    assert not bool(trace['retained_by_gate'])
    assert trace['selected_symbol'] == first


def test_equal_positive_control_and_independent_annual_state_reset():
    values = market(drifts=[.40, .30, -.05, -.05, -.05, -.05, -.05])
    t0, t1 = values['decision_dates'][:2]
    values['prices'].loc[values['prices'].index > t0, spiral.SYMBOLS[1]] *= 2.
    equal, facts, _ = formation(offense.trend_equal_positive_winners, values, index=1)
    assert facts['positive_count'] == 2
    assert equal.loc[list(spiral.SYMBOLS[:2])].to_list() == pytest.approx([.5, .5])
    assert equal.sum() == 1.
    reset = {**values, 'sessions': values['sessions'][values['sessions'] >= t1]}
    reset['decision_dates'] = reset['sessions'][:-1:20]
    new, trace, _ = formation(offense.trend_incumbent_winner, reset)
    assert trace['previous_intended_winner'] is None
    assert new[spiral.SYMBOLS[1]] == 1.


def test_future_perturbation_and_old_leg_bound_remain_separate():
    values = market()
    day = values['decision_dates'][0]
    future = {**values, 'prices': values['prices'].copy()}
    future['prices'].loc[future['prices'].index > day] *= 40.
    for function in offense.OFFENSIVE_ROTATION_RULES:
        original, _, _ = formation(function, values)
        perturbed, _, _ = formation(function, future)
        pd.testing.assert_series_equal(original, perturbed)
        assert original.ge(0).all() and original.sum() <= 1. + 1e-12
        assert original.sum() == pytest.approx(0.) or original.sum() == pytest.approx(1.)
    old, _, _ = formation(spiral.t43_reference, values)
    assert old.le(.1875 + 1e-12).all()
