"""Formation-boundary tests for conditional continuation and new entries."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_entry_exit as rules
from quant_research_signals.trend_spiral import SYMBOLS


def market():
    days = pd.bdate_range('2020-01-01', periods=240)
    t = np.arange(len(days))
    prices = pd.DataFrame({code: 10. * np.exp(.0015 * t + .002 * np.sin(t + i))
                           for i, code in enumerate(SYMBOLS)}, index=days)
    sessions = days[-82:]
    return {'prices': prices, 'amount': prices * 10000., 'observed': prices.notna(),
            'sessions': sessions, 'decision_dates': sessions[:-1:20]}


def controlled_parents(monkeypatch, values, allocations):
    mapping = {}
    for day, items in zip(values['decision_dates'], allocations):
        p = pd.Series(0., index=SYMBOLS)
        for code, weight in items.items():
            p[code] = weight
        mapping[day] = p

    def parent(view, day):
        weights = mapping[day]
        return weights, weights.gt(0), weights.notna(), weights.copy()

    monkeypatch.setattr(rules, '_trend58_parent', parent)
    return mapping


def result(function, values):
    computed = function(values)
    role, = computed.targets
    return (computed.targets[role].loc[values['decision_dates']],
            computed.details[role]['formation_trace'].set_index('formation_date'))


def test_winner_extension_keeps_parent_and_expires_after_one_anchor(monkeypatch):
    values = market()
    a, b = SYMBOLS[:2]
    plan = [{a: .075, b: .12}, {a: .06, b: .12}, {b: .13}, {b: .14}, {b: .1}]
    controlled_parents(monkeypatch, values, plan)
    target, _ = result(rules.trend_profitable_exit_extension, values)
    np.testing.assert_allclose(target[b], [.12, .12, .13, .14, .1], atol=0., rtol=0.)
    np.testing.assert_allclose(target[a], [.075, .06, .06, 0., 0.], atol=1e-14, rtol=0.)


def test_eligibility_distinguishes_entry_and_recent_closes(monkeypatch):
    values = market()
    a, b = SYMBOLS[:2]
    days = values['decision_dates']
    px = values['prices']
    a0, a1 = px.loc[days[:2], a]
    px.loc[days[2], a] = (a0 + a1) / 2.
    controlled_parents(monkeypatch, values, [{a: .06}, {a: .06}, {b: .1}, {}, {}])
    assert result(rules.trend_profitable_exit_extension, values)[0].loc[days[2], a] == 0.
    assert result(rules.trend_extend_profitable_exits, values)[0].loc[days[2], a] == pytest.approx(.06)
    px.loc[days[2], a] = a0
    assert result(rules.trend_extend_profitable_exits, values)[0].loc[days[2], a] == 0.
    assert result(rules.trend_extend_all_exits, values)[0].loc[days[2], a] == pytest.approx(.06)


def test_full_budget_or_incomplete_risk_keeps_exit_as_cash(monkeypatch):
    values = market()
    a = SYMBOLS[0]
    days = values['decision_dates']
    full = dict.fromkeys(SYMBOLS[1:5], .1875)
    controlled_parents(monkeypatch, values, [{a: .06}, {a: .06}, full, {}, {}])
    assert result(rules.trend_extend_all_exits, values)[0].loc[days[2], a] == 0.
    controlled_parents(monkeypatch, values, [{a: .06}, {a: .06}, {}, {}, {}])
    values['observed'].loc[values['prices'].index[values['prices'].index.get_loc(days[2]) - 1], a] = False
    assert result(rules.trend_extend_all_exits, values)[0].loc[days[2], a] == 0.


def test_exit_anchor_starts_over_with_each_cohort(monkeypatch):
    values = market()
    a = SYMBOLS[0]
    days = values['decision_dates']
    controlled_parents(monkeypatch, values, [{a: .06}, {a: .06}, {}, {}, {}])
    original = result(rules.trend_profitable_exit_extension, values)[0]
    assert original.loc[days[2], a] == pytest.approx(.06)
    sessions = values['sessions'][40:]
    short = dict(values, sessions=sessions, decision_dates=sessions[:-1:20])
    assert result(rules.trend_profitable_exit_extension, short)[0].loc[days[2], a] == 0.


def test_economic_votes_exclude_own_class_and_internal_ties():
    days = pd.bdate_range('2020-01-01', periods=21)
    p = pd.DataFrame(10., index=days, columns=SYMBOLS)
    p.iloc[-1] = [12., 11., 10., 9., 11., 9., 12.]
    mature, yes = rules._outside_group_support({'prices': p}, days[-1])
    assert mature.to_dict() == dict.fromkeys(SYMBOLS, 3)
    assert list(yes) == [1, 1, 1, 2, 2, 2, 1]
    p.loc[days[5], list(rules.INDUSTRIAL)] = np.nan
    mature, yes = rules._outside_group_support({'prices': p}, days[-1])
    assert mature[SYMBOLS[0]] == 2 and yes[SYMBOLS[0]] == 1
    assert mature[SYMBOLS[4]] == 3 and yes[SYMBOLS[4]] == 2


def test_entry_gate_postpones_once_and_budget_control_preserves_proportions(monkeypatch):
    values = market()
    a, b = SYMBOLS[:2]
    controlled_parents(monkeypatch, values, [{a: .08, b: .12}, {a: .08, b: .12},
                                             {a: .10}, {a: .08, b: .12}, {a: .08, b: .12}])
    mature = pd.Series(2, index=SYMBOLS)
    votes = pd.Series(1, index=SYMBOLS)
    votes[b] = 2
    monkeypatch.setattr(rules, '_outside_group_support', lambda v, d: (mature, votes))
    target, _ = result(rules.trend_confirm_new_entries, values)
    mirror, _ = result(rules.trend_counterconfirm_new_entries, values)
    budget, _ = result(rules.trend_new_entry_budgeted_parent, values)
    assert target.iloc[0][a] == 0. and target.iloc[0][b] == pytest.approx(.12)
    assert mirror.iloc[0][a] == pytest.approx(.08) and mirror.iloc[0][b] == 0.
    assert target.iloc[1][a] == pytest.approx(.08)
    np.testing.assert_allclose(budget.sum(axis=1), target.sum(axis=1), atol=1e-14)
    assert budget.iloc[0][a] / budget.iloc[0][b] == pytest.approx(.08 / .12)


def test_missing_other_group_quorum_preserves_new_parent(monkeypatch):
    values = market()
    a = SYMBOLS[2]
    controlled_parents(monkeypatch, values, [{a: .09}, {}, {a: .11}, {}, {}])
    counts = pd.Series(1, index=SYMBOLS)
    no = pd.Series(0, index=SYMBOLS)
    monkeypatch.setattr(rules, '_outside_group_support', lambda v, d: (counts, no))
    targets = [result(rule, values)[0] for rule in (rules.trend_confirm_new_entries,
                                                    rules.trend_counterconfirm_new_entries,
                                                    rules.trend_new_entry_budgeted_parent)]
    for target in targets:
        np.testing.assert_allclose(target[a], [.09, 0., .11, 0., 0.])


def test_removing_a_hedge_still_checks_the_original_covariance_bound():
    days = pd.bdate_range('2022-01-01', periods=63)
    a, b = SYMBOLS[:2]
    r = pd.DataFrame(0., index=days, columns=SYMBOLS)
    r[a] = .06 * np.where(np.arange(63) % 2, 1., -1.)
    r[b] = -r[a]
    parent = pd.Series(0., index=SYMBOLS)
    parent[[a,b]] = .18
    entering = pd.Series(False, index=SYMBOLS)
    entering[b] = True
    mature = pd.Series(2, index=SYMBOLS)
    support = pd.Series(0, index=SYMBOLS)
    target = rules._confirmed_target({'returns': r}, days[-1], parent, entering, mature, support)
    assert target[b] == 0 and 0 < target[a] < parent[a]
    assert np.std(r.to_numpy() @ target.to_numpy(), ddof=1) * np.sqrt(252) == pytest.approx(.045)


@pytest.mark.parametrize('rule', [rules.trend_profitable_exit_extension, rules.trend_confirm_new_entries])
def test_future_market_changes_leave_earlier_targets_unchanged(rule):
    values = market()
    cutoff = values['decision_dates'][2]
    original, _ = result(rule, values)
    altered = {name: val.copy() for name, val in values.items()}
    mask = altered['prices'].index > cutoff
    altered['prices'].loc[mask] *= 1.4
    altered['amount'].loc[mask] *= 3.
    changed, _ = result(rule, altered)
    pd.testing.assert_frame_equal(original.loc[:cutoff], changed.loc[:cutoff], check_exact=True)
