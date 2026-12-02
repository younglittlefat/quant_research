"""R69 synthetic signal tests; no frozen market targets or funded replay."""

import json
from itertools import product

import numpy as np
import pandas as pd
import pytest

from quant_research_backtest_service.trend_round import computation_files
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_signal_runtime.trend_spiral import MECHANISMS
from quant_research_signals import trend_phase_allocation as phase
from quant_research_signals import trend_spiral as spiral


def market():
    dates = pd.bdate_range('2018-01-01', periods=530)
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        prices[code] = 10 * np.cumprod(1 + .0002 + .001 * np.sin(step / (6 + i) + i))
    amount = pd.DataFrame(1_000_000., index=dates, columns=spiral.SYMBOLS)
    sessions = dates[-102:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20], 'prices': prices,
            'amount': amount, 'observed': prices.notna(), 'raw_close': prices.copy(),
            'observed_open': prices.copy()}


def first(function, values):
    result = function(values)
    day = values['decision_dates'][0]
    return result.targets[next(iter(result.targets))].loc[day], result


def set_parent(monkeypatch, weights):
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.update(pd.Series(weights))
    monkeypatch.setattr(phase, '_trend58_parent', lambda view, day:
                        (parent.copy(), parent.gt(0), pd.Series(True, index=parent.index), None))
    return parent


def test_r69_registration_and_financial_code_identity():
    names = (phase.trend_phase_vote, phase.trend_phase_current, phase.trend_phase_mean,
             phase.trend_long_pullback, phase.trend_pullback_long_only,
             phase.trend_excess_coloss, phase.trend_excess_coloss_lag,
             phase.trend_excess_cogain, phase.trend_gap_tail_allocation,
             phase.trend_intraday_tail_allocation, phase.trend_gap_budgeted_parent,
             phase.trend_flow_diversifiers, phase.trend_flow_corr_only,
             phase.trend_flow_score_only)
    assert len(names) == 14
    assert all(MECHANISMS[function.__name__] is function for function in names)
    assert 'quant_research_signals.trend_phase_allocation' in computation_files()


def test_new_role_rejects_missing_official_session_without_changing_old_role(tmp_path, monkeypatch):
    from quant_research_signal_runtime import trend_spiral as runtime_module

    dates = ['2020-01-02', '2020-01-03', '2020-01-06']
    rows = [dict(trade_date=day, ts_code=code, adjusted_close=1., amount_cny=1000.,
                 close=1., observed_close=1., observed_open=1., volume_shares=100.,
                 source_admitted=True, source_checks_passed=True)
            for day in (dates[0], dates[2]) for code in spiral.SYMBOLS]
    paths = {key: tmp_path / f'{key}.{"parquet" if key == "quotes" else "json"}'
             for key in ('quotes', 'events', 'calendar')}
    pd.DataFrame(rows).to_parquet(paths['quotes'])
    paths['events'].write_text('[]', encoding='utf-8')
    paths['calendar'].write_text(json.dumps({'sessions': dates}), encoding='utf-8')
    refs = {key: {'sha256': key, 'bytes': path.stat().st_size} for key, path in paths.items()}
    runtime = {'initial_cash': 100000., 'dates': dates, 'sources': refs,
               'limitations': ['synthetic quote gap']}
    roles = {key: {'mechanism': 'trend58_reference', 'parameters': {}}
             for key in ('candidate', 't43', 'trend58', 'passive', 'cash')}
    roles['family_mix'] = {'mechanism': 'family_mix', 'parameters': {}}
    definition = {'initial_cash': 100000., 'symbols': list(spiral.SYMBOLS),
                  'calendar_policy': 'independent_cohort_first_session_then_20',
                  'source_identity': canonical_hash(runtime), 'roles': roles,
                  'experiments': {}, 'experiment': {}, 'clock': {}}
    monkeypatch.setattr(runtime_module.adapter, 'source_identity', lambda: {})
    monkeypatch.setattr(runtime_module, 'environment_identity', lambda: {})

    class ReachedOldBuilder(Exception):
        pass

    def stop_before_calculation(specs, admitted):
        assert len(admitted.values['prices']) == 2
        raise ReachedOldBuilder

    monkeypatch.setattr(runtime_module.adapter, 'build_signals_once', stop_before_calculation)
    resolve = lambda ref: paths[ref['sha256']]
    with pytest.raises(ReachedOldBuilder):
        runtime_module.prepare(runtime, definition, 'continuous', resolve,
                               opening_policy=lambda *_: None)
    new_definition = {**definition, 'roles': {**roles, 'candidate': {
        'mechanism': 'trend_phase_vote', 'parameters': {}}}}
    with pytest.raises(EvidenceError, match='quote dates differ from source calendar'):
        runtime_module.prepare(runtime, new_definition, 'continuous', resolve,
                               opening_policy=lambda *_: None)


def test_five_weekly_scores_match_hand_windows_and_require_all_five():
    values = market()
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    scores, ready = phase._phase_scores(view, day)
    code = spiral.SYMBOLS[0]
    index = view['prices'].index.get_loc(day)
    for phase_number in range(5):
        dates = view['prices'].index[index-5*phase_number-62:index-5*phase_number+1]
        expected = float((view['returns'].loc[dates, code] * view['amount'].loc[dates, code]).sum()
                         / view['amount'].loc[dates, code].sum())
        assert scores.loc[phase_number, code] == pytest.approx(expected)
    assert ready.all()
    vote, result = first(phase.trend_phase_vote, values)
    current, _ = first(phase.trend_phase_current, values)
    mean, _ = first(phase.trend_phase_mean, values)
    assert result.details['candidate']['formation_trace'].iloc[0].selected_count == int(scores.gt(0).sum().ge(3).sum())
    assert vote.index.equals(current.index) and vote.index.equals(mean.index)
    broken = {**values, 'prices': values['prices'].copy()}
    broken['prices'].loc[values['prices'].index[index-83], code] = np.nan
    broken['observed'] = broken['prices'].notna()
    for rule in (phase.trend_phase_vote, phase.trend_phase_current, phase.trend_phase_mean):
        assert first(rule, broken)[0][code] == 0.
    no_amount = {**values, 'amount': values['amount'].copy()}
    no_amount['amount'].loc[values['amount'].index[index-82:index+1], code] = 0.
    assert first(phase.trend_phase_vote, no_amount)[0][code] == 0.
    future = {**values, 'prices': values['prices'].copy()}
    future['prices'].loc[future['prices'].index > day] *= 3
    future['observed'] = future['prices'].notna()
    pd.testing.assert_series_equal(first(phase.trend_phase_vote, future)[0], vote)


def test_phase_majority_is_neither_current_nor_mean(monkeypatch):
    values = market()
    code = spiral.SYMBOLS[0]
    scores = pd.DataFrame(-.5, index=range(5), columns=spiral.SYMBOLS)
    scores.loc[:, code] = [-.5, .01, .01, .01, -.5]
    ready = pd.Series(False, index=spiral.SYMBOLS)
    ready[code] = True
    monkeypatch.setattr(phase, '_phase_scores', lambda view, day: (scores.copy(), ready.copy()))
    assert first(phase.trend_phase_vote, values)[0][code] > 0
    assert first(phase.trend_phase_current, values)[0][code] == 0
    assert first(phase.trend_phase_mean, values)[0][code] == 0
    scores.loc[:, code] = [.5, .5, -.01, -.01, -.01]
    assert first(phase.trend_phase_vote, values)[0][code] == 0
    assert first(phase.trend_phase_current, values)[0][code] > 0
    assert first(phase.trend_phase_mean, values)[0][code] > 0


def test_pullback_adds_unheld_long_up_recent_down_with_budget_and_risk(monkeypatch):
    values = market()
    day = values['decision_dates'][0]
    held, dip, rising = spiral.SYMBOLS[:3]
    parent = set_parent(monkeypatch, {held: .1})
    prices = values['prices'].copy()
    index = prices.index.get_loc(day)
    for code in (dip, rising):
        history = 10 + np.arange(253) / 500.
        prices.loc[prices.index[index-252:index+1], code] = history
    prices.loc[day, dip] = prices.loc[prices.index[index-21], dip] * .98
    values = {**values, 'prices': prices, 'observed': prices.notna()}
    candidate, _ = first(phase.trend_long_pullback, values)
    control, _ = first(phase.trend_pullback_long_only, values)
    assert candidate[held] == pytest.approx(parent[held])
    assert candidate[dip] > 0 and candidate[rising] == 0
    assert control[rising] > 0
    assert candidate.sum() <= .75 + 1e-12 and candidate.max() <= .1875 + 1e-12
    view = spiral._inputs(values)
    active = candidate.index[candidate.gt(0)]
    cov = view['returns'].loc[:day, active].tail(63).cov().to_numpy() * 252
    assert np.sqrt(candidate.loc[active].to_numpy() @ cov @ candidate.loc[active].to_numpy()) <= .045 + 1e-10
    too_short = {**values, 'prices': prices.copy()}
    too_short['prices'].loc[prices.index[index-252], dip] = np.nan
    too_short['observed'] = too_short['prices'].notna()
    assert first(phase.trend_long_pullback, too_short)[0][dip] == 0.
    set_parent(monkeypatch, {})
    no_parent, _ = first(phase.trend_long_pullback, values)
    assert no_parent[dip] > 0  # The parent may be entirely cash; unused capital can still enter.


def test_poisson_binomial_exact_majority_zero_sign_and_no_held_parent(monkeypatch):
    probabilities = [.5, .25, .75]
    expected = sum(np.prod([p if bit else 1-p for p, bit in zip(probabilities, state)])
                   for state in product((0, 1), repeat=3) if sum(state) >= 2)
    assert phase._majority_probability(probabilities) == pytest.approx(expected)
    values = market()
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    parent = set_parent(monkeypatch, {code: .1 for code in spiral.SYMBOLS[:3]})
    dates = view['returns'].loc[:day].tail(63).index
    view['returns'].loc[dates, list(parent.index[:3])] = 0.
    _, k, facts = phase._excess_k(view, day, positive=False)
    assert k == 0 and facts['observed_majority_frequency'] == 0
    assert phase._excess_k(view, day, positive=True)[1] == 0
    set_parent(monkeypatch, {spiral.SYMBOLS[0]: .1, spiral.SYMBOLS[1]: .1})
    assert phase._excess_k(view, day, positive=False)[1] == 0
    set_parent(monkeypatch, {})
    assert phase._excess_k(view, day, positive=False)[1] == 0


def test_excess_joint_downside_above_independence_and_zero_is_neutral(monkeypatch):
    values = market()
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    held = list(spiral.SYMBOLS[:3])
    set_parent(monkeypatch, {code: .1 for code in held})
    dates = view['returns'].loc[:day].tail(63).index
    view['returns'].loc[dates[:21], held] = -.01
    view['returns'].loc[dates[21:42], held] = .01
    view['returns'].loc[dates[42:], held] = 0.
    _, k, facts = phase._excess_k(view, day, positive=False)
    assert facts['observed_majority_frequency'] == pytest.approx(1/3)
    assert facts['independent_majority_probability'] == pytest.approx(7/27)
    assert k == pytest.approx(.1)
    assert phase._excess_k(view, day, positive=True)[1] == pytest.approx(.1)
    view['returns'].loc[dates, held] = -.01
    assert phase._excess_k(view, day, positive=False)[1] == 0  # F0=1, no division.


def test_excess_coloss_lag_first_zero_then_prior_and_resets_per_cohort(monkeypatch):
    values = market()
    days = values['decision_dates']
    parent = set_parent(monkeypatch, {code: .1 for code in spiral.SYMBOLS[:3]})
    k_by_day = {day: k for day, k in zip(days, [.4, .8, 0., .2, .1, 0.])}
    def evidence(view, day, *, positive):
        k = .25 if positive else k_by_day[day]
        return parent.copy(), k, {'current_k': k}
    monkeypatch.setattr(phase, '_excess_k', evidence)
    candidate = phase.trend_excess_coloss(values).targets['candidate'].loc[days]
    lag = phase.trend_excess_coloss_lag(values).targets['control'].loc[days]
    gain = phase.trend_excess_cogain(values).targets['control'].loc[days]
    code = spiral.SYMBOLS[0]
    assert candidate[code].to_list() == pytest.approx([.06, .02, .1, .08, .09, .1])
    assert lag[code].to_list() == pytest.approx([.1, .06, .02, .1, .08, .09])
    assert gain[code].to_list() == pytest.approx([.075] * len(days))
    annual = {**values, 'sessions': values['sessions'][-2:],
              'decision_dates': values['sessions'][-2:-1]}
    assert first(phase.trend_excess_coloss_lag, annual)[0][code] == pytest.approx(.1)


def test_gap_and_intraday_left_tails_choose_different_held_legs(monkeypatch):
    values = market()
    day = values['decision_dates'][0]
    gap_leg, intraday_leg = spiral.SYMBOLS[:2]
    parent = set_parent(monkeypatch, {gap_leg: .15, intraday_leg: .15})
    prices = values['prices'].copy()
    for code in (gap_leg, intraday_leg):
        prices[code] = 10 * np.cumprod(1 + .0004 + .0001 * np.sin(np.arange(len(prices))))
    opened = prices.copy()
    dates = prices.loc[:day].tail(63).index[:7]
    opened.loc[dates, gap_leg] *= np.exp(-.02)
    opened.loc[dates, intraday_leg] *= np.exp(.02)
    values = {**values, 'prices': prices, 'observed': prices.notna(),
              'raw_close': prices.copy(), 'observed_open': opened}
    monkeypatch.setattr(phase, 'live_risk_cap', lambda target, view, date: target)
    gap, _ = first(phase.trend_gap_tail_allocation, values)
    intra, _ = first(phase.trend_intraday_tail_allocation, values)
    assert gap[gap_leg] < gap[intraday_leg]
    assert intra[gap_leg] > intra[intraday_leg]
    assert gap.sum() == pytest.approx(parent.sum())
    budget, details = first(phase.trend_gap_budgeted_parent, values)
    assert budget.sum() <= gap.sum() + 1e-12
    assert details.details['control']['formation_trace'].gross_residual.ge(-1e-12).all()
    missing = {**values, 'observed_open': opened.copy()}
    missing['observed_open'].loc[dates[0], gap_leg] = np.nan
    pd.testing.assert_series_equal(first(phase.trend_gap_tail_allocation, missing)[0], parent,
                                   check_names=False)
    pd.testing.assert_series_equal(first(phase.trend_intraday_tail_allocation, missing)[0], parent,
                                   check_names=False)
    no_tail = {**values, 'observed_open': prices.copy()}
    pd.testing.assert_series_equal(first(phase.trend_gap_tail_allocation, no_tail)[0], parent,
                                   check_names=False)
    split = {**values, 'raw_close': prices.copy(), 'observed_open': opened.copy()}
    split_dates = prices.loc[:day].tail(64).index[-20:]
    split['raw_close'].loc[split_dates, [gap_leg, intraday_leg]] /= 2
    split['observed_open'].loc[split_dates, [gap_leg, intraday_leg]] /= 2
    pd.testing.assert_series_equal(first(phase.trend_gap_tail_allocation, split)[0], gap)
    pd.testing.assert_series_equal(first(phase.trend_intraday_tail_allocation, split)[0], intra)


def test_flow_rank_can_fill_outside_old_low_parent_and_ties_are_stable(monkeypatch):
    values = market()
    symbols = spiral.SYMBOLS
    correlation = pd.Series([.1, .1, .1, .2, .3, .4, .5], index=symbols)
    low = pd.Series([True, True, False, False, False, False, False], index=symbols)
    score = pd.Series([-.1, -.1, .2, .3, .5, -.1, -.1], index=symbols)
    monkeypatch.setattr(phase, '_low_selection', lambda view, day, *, downside:
                        (low.copy(), pd.Series(True, index=symbols),
                         {'history_ready': True, 'score': correlation.to_dict()}))
    monkeypatch.setattr(phase, '_close_acceptance', lambda view, day:
                        (pd.Series(True, index=symbols), score.copy(), score.copy(),
                         {'history_ready': True}))
    view = spiral._inputs(values)
    chosen, corr_only, score_only, facts = phase._flow_options(view, values['decision_dates'][0])
    assert list(chosen.index[chosen]) == [symbols[2], symbols[3]]
    assert list(corr_only.index[corr_only]) == [symbols[0], symbols[1]]
    assert list(score_only.index[score_only]) == [symbols[3], symbols[4]]
    assert facts['low_slot_count'] == 2
    candidate, _ = first(phase.trend_flow_diversifiers, values)
    corr, corr_result = first(phase.trend_flow_corr_only, values)
    score_control, _ = first(phase.trend_flow_score_only, values)
    assert candidate[symbols[2]] > 0 and candidate[symbols[0]] == 0
    assert corr[symbols[0]] > 0 and score_control[symbols[4]] > 0
    assert corr_result.details['control']['formation_trace'].gross_residual.ge(-1e-12).all()
    score[symbols[3]] = score[symbols[4]]
    assert list(phase._flow_options(view, values['decision_dates'][0])[2].index[
        phase._flow_options(view, values['decision_dates'][0])[2]]) == [symbols[3], symbols[4]]
    score[:] = -.1
    assert first(phase.trend_flow_diversifiers, values)[0].sum() == 0
    assert first(phase.trend_flow_corr_only, values)[0].sum() == 0
