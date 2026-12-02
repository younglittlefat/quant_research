"""Pure formation checks for the frozen trend spiral signals."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals.model import SignalError
from quant_research_signals import trend_spiral as spiral
from quant_research_signals import trend


def _market():
    dates = pd.bdate_range('2018-01-01', '2020-12-31')
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    amount = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, symbol in enumerate(spiral.SYMBOLS):
        move = .0006 + .004 * np.sin(step / (8 + i) + i * .6)
        prices[symbol] = 10 * np.cumprod(1 + move)
        amount[symbol] = 1_000_000 * (1 + .3 * np.cos(step / (5 + i) + i))
    observed = prices.notna()
    sessions = dates[dates >= pd.Timestamp('2020-01-02')]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': amount, 'observed': observed}


def _market_with_raw():
    values = _market()
    prices, amount = values['prices'], values['amount']
    step = np.arange(len(prices), dtype=float)
    opened = pd.DataFrame(index=prices.index, columns=prices.columns, dtype=float)
    volume = pd.DataFrame(index=prices.index, columns=prices.columns, dtype=float)
    for i, symbol in enumerate(spiral.SYMBOLS):
        previous = prices[symbol].shift(1).fillna(prices[symbol])
        log_move = np.log(prices[symbol] / previous)
        opened[symbol] = previous * np.exp((.15 + i * .1) * log_move)
        acceptance = .002 * np.sin(step / (12 + i) + i) + (.0005 if i < 4 else -.0005)
        volume[symbol] = amount[symbol] / (prices[symbol] * np.exp(-acceptance))
    return {**values, 'raw_close': prices.copy(), 'observed_open': opened,
            'volume_shares': volume}


def test_phase_is_explicit_per_cohort_and_targets_cover_full_calendar():
    values = _market()
    result = spiral.t43_reference(values)
    assert result.decisions.equals(values['sessions'][:-1:20])
    assert result.targets['reference'].index.equals(values['sessions'])
    first, second = result.decisions[:2]
    target = result.targets['reference']
    assert target.loc[first:second].iloc[:-1].eq(target.loc[first]).all().all()
    broken = dict(values, decision_dates=values['sessions'][1:-1:20])
    with pytest.raises(SignalError, match='20-session phase'):
        spiral.t43_reference(broken)
    annual = values['sessions'][values['sessions'] >= pd.Timestamp('2020-07-01')]
    reset = dict(values, sessions=annual, decision_dates=annual[:-1:20])
    shifted = spiral.t43_reference(reset)
    assert shifted.decisions[0] == annual[0]
    assert shifted.targets['reference'].loc[annual[0]].sum() >= 0


def test_future_source_changes_cannot_change_earlier_formation():
    values = _market()
    first = values['decision_dates'][0]
    original = spiral.turnover_surprise(values).targets['candidate'].loc[first]
    future = values['prices'].index > first
    values['prices'].loc[future] *= 3
    values['amount'].loc[future] *= 4
    changed = spiral.turnover_surprise(values).targets['candidate'].loc[first]
    assert original.equals(changed)


def test_downside_severity_uses_available_subset_while_low_parent_waits_for_seven():
    values = _market()
    first = values['decision_dates'][0]
    for symbol in spiral.SYMBOLS[4:]:
        values['prices'].loc[:first, symbol] = np.nan
        values['observed'].loc[:first, symbol] = False
    severity = spiral.downside_coloss_severity(values).targets['candidate'].loc[first]
    simple = spiral.low_correlation_no_selection(values).targets['control'].loc[first]
    parent = spiral.low_correlation_reference(values).targets['reference'].loc[first]
    assert severity.sum() > 0
    assert simple.sum() > 0
    assert parent.sum() == 0
    assert severity.loc[list(spiral.SYMBOLS[4:])].eq(0).all()
    for symbol in spiral.SYMBOLS[2:4]:
        values['prices'].loc[:first, symbol] = np.nan
        values['observed'].loc[:first, symbol] = False
    assert spiral.downside_coloss_severity(values).targets['candidate'].loc[first].sum() == 0


def test_sell_pressure_partial_listing_control_matches_candidate_gross():
    values = _market()
    first = values['decision_dates'][0]
    dates = values['prices'].index
    prior = dates[dates <= first][-21:]
    for symbol in spiral.SYMBOLS[4:]:
        values['prices'].loc[:first, symbol] = np.nan
        values['observed'].loc[:first, symbol] = False
    for symbol in spiral.SYMBOLS[:4]:
        anchor = values['prices'].loc[prior[0], symbol]
        values['prices'].loc[prior, symbol] = anchor * np.power(.998, np.arange(len(prior)))
        values['amount'].loc[prior[1]:first, symbol] = 3_000_000
    candidate = spiral.synchronous_sell_pressure(values).targets['candidate'].loc[first]
    matched = spiral.sell_pressure_equal_gross(values).targets['control'].loc[first]
    assert candidate[spiral.GOLD] == .1875
    assert candidate.sum() == pytest.approx(matched.sum())
    assert matched.loc[list(spiral.SYMBOLS[:4])].eq(.1875 / 4).all()
    assert matched.loc[list(spiral.SYMBOLS[4:])].eq(0).all()


def test_prelisting_slot_stays_cash_and_missing_quote_breaks_return_window():
    values = _market()
    late = spiral.SYMBOLS[-1]
    first = values['decision_dates'][0]
    values['prices'].loc[:first, late] = np.nan
    values['observed'].loc[:first, late] = False
    passive = spiral.passive_seven(values).targets['passive'].loc[first]
    assert passive[late] == 0
    assert all(passive[symbol] == pytest.approx(1 / 7) for symbol in spiral.SYMBOLS[:-1])
    assert passive.sum() == pytest.approx(6 / 7)
    missing = values['decision_dates'][1] - pd.offsets.BDay(1)
    values['prices'].loc[missing, spiral.GOLD] = np.nan
    values['observed'].loc[missing, spiral.GOLD] = False
    reference = spiral.trend58_reference(values).targets['reference']
    assert reference.loc[values['decision_dates'][1], spiral.GOLD] == 0
    view = spiral._inputs(values)
    matched = spiral._equal_total_target(view, first, .1875)
    assert matched.sum() == pytest.approx(.1875)
    assert matched[late] == 0


def test_tail_same_gross_control_is_capped_and_has_distinct_composition():
    values = _market()
    candidate = spiral.tail_es_redistribution(values).targets['candidate']
    control = spiral.tail_es_equal_gross(values).targets['control']
    parent = spiral.t43_reference(values).targets['reference']
    formations = values['decision_dates']
    assert np.allclose(candidate.loc[formations].sum(axis=1), control.loc[formations].sum(axis=1))
    assert control.max().max() <= .1875 + 1e-12
    assert (candidate.loc[formations] - control.loc[formations]).abs().sum().sum() > 0
    assert parent.loc[formations].sum().sum() > 0


def test_gold_fixed_control_uses_same_information_window_and_weight():
    values = _market()
    fixed = spiral.equity_gold_fixed(values).targets['control']
    candidate = spiral.equity_gold_response(values).targets['candidate']
    assert set(fixed[spiral.GOLD].unique()) <= {0.0, .1875}
    assert set(candidate[spiral.GOLD].unique()) <= {0.0, .1875}
    assert (candidate[spiral.GOLD] <= fixed[spiral.GOLD]).all()
    assert fixed.loc[values['decision_dates'][-1], spiral.GOLD] == .1875


def test_historical_reference_formulas_match_direct_formation_arithmetic():
    values = _market()
    day = values['decision_dates'][0]
    prices = values['prices']
    returns = prices.pct_change(fill_method=None)
    sigma = returns.rolling(63, min_periods=63).std() * np.sqrt(252)
    momentum = prices / prices.shift(252) - 1
    valid_t43 = momentum.loc[day].gt(0) & sigma.loc[day].gt(0)
    valid_r58 = (returns.mul(values['amount']).rolling(63, min_periods=63).sum()
                 / values['amount'].rolling(63, min_periods=63).sum()).loc[day].gt(0)
    valid_r58 &= sigma.loc[day].gt(0)

    def direct(selected):
        weight = pd.Series(0.0, index=spiral.SYMBOLS)
        eligible = selected.index[selected]
        if len(eligible):
            inverse = 1 / sigma.loc[day, eligible]
            raw = (inverse / inverse.sum()).clip(upper=.25) * .75
            risk = np.sqrt(raw.to_numpy() @
                           (returns.loc[:day, eligible].tail(63).cov().to_numpy() * 252) @
                           raw.to_numpy())
            weight.loc[eligible] = raw * min(1.0, .045 / risk)
        return weight

    t43 = spiral.t43_reference(values).targets['reference'].loc[day]
    r58 = spiral.trend58_reference(values).targets['reference'].loc[day]
    assert np.allclose(t43, direct(valid_t43))
    assert np.allclose(r58, direct(valid_r58))


def test_t43_and_low_references_match_existing_pure_signal_functions():
    values = _market()
    view = spiral._inputs(values)
    view['momentum'] = view['momentum252']
    t43_old = trend.absolute_momentum(
        view, arm='trend', policy_config_sha256='p', source_gate_sha256='s').targets['trend']
    t43_neutral = trend.absolute_momentum(
        view, arm='no_trend', policy_config_sha256='p', source_gate_sha256='s').targets['no_trend']
    low_old = trend.low_correlation_cash_until_ready(
        view, arm='trend', policy_config_sha256='p', source_gate_sha256='s').targets['trend']
    assert spiral.t43_reference(values).targets['reference'].equals(t43_old)
    assert spiral.t43_no_trend(values).targets['control'].equals(t43_neutral)
    assert spiral.low_correlation_reference(values).targets['reference'].equals(low_old)


def test_all_named_policies_form_finite_nonnegative_targets():
    values = _market()
    policies = (spiral.turnover_surprise, spiral.downside_coloss_severity,
                spiral.equity_gold_response, spiral.synchronous_sell_pressure,
                spiral.tail_es_redistribution, spiral.trend58_reference,
                spiral.trend58_unweighted, spiral.trend58_no_trend,
                spiral.trend58_reverse,
                spiral.low_correlation_reference, spiral.low_correlation_no_selection,
                spiral.equity_gold_fixed, spiral.equity_gold_reverse,
                spiral.sell_pressure_equal, spiral.sell_pressure_equal_gross,
                spiral.tail_es_equal_gross, spiral.t43_reference, spiral.t43_no_trend,
                spiral.cash_reference, spiral.passive_seven)
    for policy in policies:
        result = policy(values)
        target = next(iter(result.targets.values()))
        assert np.isfinite(target.to_numpy()).all(), policy.__name__
        assert target.ge(0).all().all(), policy.__name__
        assert target.le(.1875 + 1e-12).all().all(), policy.__name__


def test_first_trade_q_uses_observed_first_trade_and_cashes_out_on_one_missing_leg():
    values = _market_with_raw()
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    selected, high, facts = spiral._first_trade_q(view, day)
    dates = values['prices'].loc[:day].tail(64).index
    prior = values['prices'].loc[dates].shift(1).iloc[1:]
    current = values['prices'].loc[dates].iloc[1:]
    opened = values['observed_open'].loc[dates].iloc[1:]
    raw = values['raw_close'].loc[dates].iloc[1:]
    gap = np.log((opened * current / raw) / prior)
    within = np.log(raw / opened)
    q = gap.pow(2).sum() / (gap.pow(2).sum() + within.pow(2).sum())
    assert facts['history_ready']
    assert pd.Series(facts['q']).loc[q.index].equals(q)
    assert selected.equals(q.gt(q.median()) & gap.sum().gt(0))
    assert high.equals(q.gt(q.median()))
    candidate = spiral.first_trade_direction(values).targets['candidate'].loc[day]
    control = spiral.first_trade_high_q(values).targets['control'].loc[day]
    assert candidate.loc[~selected].eq(0).all()
    assert control.loc[~high].eq(0).all()
    values['observed_open'].loc[dates[-3], spiral.SYMBOLS[-1]] = np.nan
    assert spiral.first_trade_direction(values).targets['candidate'].loc[day].sum() == 0
    assert spiral.first_trade_high_q(values).targets['control'].loc[day].sum() == 0


def test_close_acceptance_uses_prior_median_and_shared_control_ready_set():
    values = _market_with_raw()
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    eligible, weighted, simple, facts = spiral._close_acceptance(view, day)
    recent = values['amount'].loc[:day].tail(63)
    prior_median = values['amount'].shift(1).rolling(63, min_periods=63).median().loc[recent.index]
    reading = np.log(values['raw_close'].loc[recent.index] /
                     (recent / values['volume_shares'].loc[recent.index]))
    surprise = recent / prior_median
    expected = (reading * surprise).sum() / surprise.sum()
    assert facts['history_ready'] and eligible.all()
    assert np.allclose(weighted, expected)
    assert np.allclose(simple, reading.mean())
    older = values['amount'].loc[:day].tail(126).index[0]
    values['amount'].loc[older, spiral.SYMBOLS[-1]] = 0.
    ready, _, _, facts = spiral._close_acceptance(spiral._inputs(values), day)
    assert facts['eligible_count'] == 6 and not ready.iloc[-1]
    values['amount'].loc[older, spiral.SYMBOLS[-1]] = np.nan
    ready, _, _, facts = spiral._close_acceptance(spiral._inputs(values), day)
    assert facts['eligible_count'] == 6 and not ready.iloc[-1]


def test_soft_coloss_and_portfolio_tail_use_t43_legs_and_fixed_weight_tail_days():
    values = _market_with_raw()
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    soft, chosen, facts = spiral._soft_coloss(view, day)
    eligible = chosen.index[chosen]
    assert len(eligible) >= 2 and soft.le(.1875 + 1e-12).all()
    losses = (-view['returns'].loc[:day, eligible].tail(63)).clip(lower=0)
    for symbol in eligible:
        others = eligible.drop(symbol)
        direct = np.mean([np.mean(losses[symbol] * losses[other]) for other in others])
        assert facts['severity'][symbol] == pytest.approx(direct)
    tail, parent, trace = spiral._portfolio_tail(view, day)
    history = view['returns'].loc[:day, parent.index[parent.gt(0)]].tail(63)
    worst = history.mul(parent[parent.gt(0)], axis=1).sum(axis=1).sort_values(kind='stable').index[:7]
    assert trace['tail_dates'] == [str(d.date()) for d in worst]
    assert (tail <= parent + 1e-12).all()
    matched = spiral._budget_limited(view, day, parent, float(tail.sum()))
    assert matched.sum() <= tail.sum() + 1e-12


def test_soft_coloss_zero_joint_loss_keeps_t43_and_tail_ties_use_earlier_dates():
    values = _market_with_raw()
    step = np.arange(len(values['prices']), dtype=float)
    for i, symbol in enumerate(spiral.SYMBOLS):
        daily = .001 + .0002 * np.sin(step / (9 + i) + i)
        values['prices'][symbol] = 10 * np.cumprod(1 + daily)
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    target, chosen, facts = spiral._soft_coloss(view, day)
    assert facts['fallback'] == 'zero_severity'
    assert target.equals(spiral._allocate(view, day, chosen))

    view = spiral._inputs(_market_with_raw())
    selected = spiral._t43_selection(view, day).index[spiral._t43_selection(view, day)]
    earliest_eight = view['returns'].loc[:day].tail(63).index[:8]
    view['returns'].loc[earliest_eight, selected] = -.5
    _, _, trace = spiral._portfolio_tail(view, day)
    assert trace['tail_dates'] == [str(d.date()) for d in earliest_eight[:7]]


def test_daily_leadership_strict_median_ties_and_all_seven_history_gate():
    values = _market_with_raw()
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    ready, frequency, momentum, facts = spiral._leadership(view, day)
    history = view['returns'].loc[:day].tail(63)
    expected = history.gt(history.median(axis=1), axis=0).mean()
    assert facts['history_ready'] and ready.all()
    assert frequency.equals(expected)
    assert np.allclose(momentum, values['prices'].loc[day] /
                       values['prices'].shift(63).loc[day] - 1)
    dates = values['prices'].loc[:day].tail(64).index
    same = values['prices'][spiral.SYMBOLS[0]].to_numpy()[:, None]
    values['prices'].loc[:, :] = np.repeat(same, len(spiral.SYMBOLS), axis=1)
    tied = spiral.daily_leadership(values).targets['candidate'].loc[day]
    assert tied.sum() == 0
    values = _market_with_raw()
    values['prices'].loc[dates[-5], spiral.SYMBOLS[-1]] = np.nan
    values['observed'].loc[dates[-5], spiral.SYMBOLS[-1]] = False
    assert spiral.daily_leadership(values).targets['candidate'].loc[day].sum() == 0
    assert spiral.cumulative_strength_same_ready(values).targets['control'].loc[day].sum() == 0


def test_budgeted_controls_preserve_unallocated_cash_and_trace_target_gross():
    values = _market_with_raw()
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    reference = pd.Series([.1875, .0375, .0375, .0375, .0375, 0., 0.],
                          index=spiral.SYMBOLS)
    candidate = pd.Series([.1875] * 4 + [0.] * 3, index=spiral.SYMBOLS)
    target = spiral._budget_limited(view, day, reference, .75)
    assert target.sum() == pytest.approx(.5208333333333333)
    trace = spiral._budget_trace(candidate, target)
    assert trace['requested_candidate_gross'] == pytest.approx(.75)
    assert trace['realized_target_gross'] == pytest.approx(target.sum())
    assert trace['gross_residual'] == pytest.approx(.2291666666666667)

    for policy in (spiral.first_trade_high_q_budgeted, spiral.coloss_t43_budgeted,
                   spiral.portfolio_tail_t43_budgeted, spiral.positive_momentum_budgeted):
        result = policy(values)
        formation = result.details['control']['formation_trace']
        assert set(trace) <= set(formation.columns)
        assert np.allclose(formation.requested_candidate_gross -
                           formation.realized_target_gross, formation.gross_residual)
        assert np.allclose(formation.realized_target_gross, formation.target_gross)
        assert (formation.gross_residual >= -1e-12).all()


def test_new_panels_leave_existing_frozen_roles_exact_and_named_new_controls_finite():
    original, extended = _market(), _market_with_raw()
    for policy in (spiral.turnover_surprise, spiral.downside_coloss_severity,
                   spiral.tail_es_redistribution, spiral.t43_reference):
        assert next(iter(policy(original).targets.values())).equals(
            next(iter(policy(extended).targets.values())))
    for policy in (spiral.first_trade_direction, spiral.first_trade_high_q,
                   spiral.first_trade_high_q_budgeted, spiral.surprise_close_acceptance,
                   spiral.close_acceptance_simple, spiral.coloss_soft_budget,
                   spiral.coloss_t43_budgeted, spiral.portfolio_tail_budget,
                   spiral.portfolio_tail_t43_budgeted, spiral.daily_leadership,
                   spiral.cumulative_strength_same_ready, spiral.positive_momentum_budgeted):
        target = next(iter(policy(extended).targets.values()))
        assert np.isfinite(target.to_numpy()).all(), policy.__name__
        assert target.ge(0).all().all() and target.le(.1875 + 1e-12).all().all()



def test_r65_risk_step_allows_diversifying_increment_at_parent_boundary():
    dates = pd.bdate_range('2024-01-02', periods=63)
    wave = np.linspace(-1., 1., 63)
    wave /= wave.std(ddof=1)
    wave *= .45 / np.sqrt(252)
    parent = pd.Series([.1] + [0.] * 6, index=spiral.SYMBOLS)
    q = pd.Series([0., 1.] + [0.] * 5, index=spiral.SYMBOLS)
    returns = pd.DataFrame({spiral.SYMBOLS[0]: wave, spiral.SYMBOLS[1]: -wave}, index=dates)
    assert spiral._risk_feasible_step({'returns': returns}, dates[-1], parent, q, .1875) == pytest.approx(.1875)
    returns[spiral.SYMBOLS[1]] = wave
    assert spiral._risk_feasible_step({'returns': returns}, dates[-1], parent, q, .1875) == pytest.approx(0.)


def test_r65_waterfill_preserves_gross_and_reports_infeasible_capacity():
    score = pd.Series([9., 1., 1.], index=spiral.SYMBOLS[:3])
    target = spiral._capped_waterfill(score, .3)
    assert target.iloc[0] == pytest.approx(.1875)
    assert target.iloc[1] == pytest.approx(.05625)
    assert target.iloc[2] == pytest.approx(.05625)
    assert target.sum() == pytest.approx(.3)
    assert spiral._capped_waterfill(score, 0.).eq(0).all()
    assert spiral._capped_waterfill(score.iloc[:1], .1875).iloc[0] == pytest.approx(.1875)
    with pytest.raises(SignalError, match='capacity'):
        spiral._capped_waterfill(score, .75)


def test_r65_overlay_preserves_parent_when_no_close_acceptance():
    values = _market_with_raw()
    values['volume_shares'] = values['amount'] / (values['raw_close'] * np.exp(.01))
    parent = spiral.trend58_reference(values).targets['reference']
    for policy in (spiral.trend58_close_overlay, spiral.trend58_close_overlay_simple):
        assert next(iter(policy(values).targets.values())).equals(parent)


def test_r65_overlay_adds_only_ready_leg_and_preserves_parent_weights():
    values = _market_with_raw()
    dates = values['prices'].index
    first = values['decision_dates'][0]
    step = np.arange(len(dates), dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        direction = -.001 if 2 <= i <= 5 else .001
        daily = direction + .0001 * np.sin(step / (6 + i) + i)
        values['prices'][code] = 10 * np.cumprod(1 + daily)
        values['amount'][code] = 1_000_000.
    extra = spiral.SYMBOLS[-1]
    shock = dates[dates <= first][-10]
    # One negative, high-amount day makes T58 M negative while 63-day
    # cumulative adjusted return and positive close acceptance remain positive.
    daily = .001 + .0001 * np.sin(step / 13)
    daily[dates.get_loc(shock)] = -.03
    values['prices'][extra] = 10 * np.cumprod(1 + daily)
    values['amount'].loc[shock, extra] = 1_000_000_000.
    values['raw_close'] = values['prices'].copy()
    values['volume_shares'] = values['amount'] / (values['raw_close'] * np.exp(-.01))
    parent = spiral.trend58_reference(values).targets['reference'].loc[first]
    overlay = spiral.trend58_close_overlay(values).targets['candidate'].loc[first]
    assert parent[extra] == 0 and overlay[extra] > 0
    assert np.allclose(overlay.loc[list(spiral.SYMBOLS[:2])], parent.loc[list(spiral.SYMBOLS[:2])])
    assert overlay.sum() > parent.sum()
    oldest = values['amount'].loc[:first].tail(126).index[0]
    values['amount'].loc[oldest, extra] = np.nan
    missing = spiral.trend58_close_overlay(values).targets['candidate'].loc[first]
    assert missing.equals(parent)


def test_r65_strength_public_arms_keep_parent_gross_caps_and_risk():
    values = _market()
    step = np.arange(len(values['prices']), dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        daily = .0008 + .00012 * i + .00014 * np.sin(step / (4 + i) + i)
        values['prices'][code] = 10 * np.cumprod(1 + daily)
        values['amount'][code] = 1_000_000.
    day = values['decision_dates'][0]
    view = spiral._inputs(values)
    parent = spiral.trend58_reference(values).targets['reference'].loc[day]
    candidate = spiral.trend58_strength_tilt(values).targets['candidate'].loc[day]
    neutral = spiral.trend58_strength_neutral(values).targets['control'].loc[day]
    reverse = spiral.trend58_strength_reverse(values).targets['control'].loc[day]
    history = view['returns'].loc[:day].tail(63)
    magnitude = (history * view['amount'].loc[history.index]).sum() / view['amount'].loc[history.index].sum()
    selected = magnitude.index[magnitude.gt(0)]
    assert len(selected) == 7
    rank = pd.Series({code: (int(magnitude.lt(magnitude[code]).sum()) +
                             (int(magnitude.eq(magnitude[code]).sum()) + 1) / 2) / len(selected)
                      for code in selected})
    inverse = 1 / view['sigma'].loc[day, selected]
    def direct_waterfill(score, gross):
        lo, hi = 0., 1.
        while np.minimum(.1875, hi * score).sum() < gross:
            hi *= 2
        for _ in range(80):
            middle = (lo + hi) / 2
            if np.minimum(.1875, middle * score).sum() < gross:
                lo = middle
            else:
                hi = middle
        return np.minimum(.1875, hi * score)
    gross = float(parent.sum())
    expected = (direct_waterfill(inverse * (1 + rank), gross),
                direct_waterfill(inverse, gross),
                direct_waterfill(inverse * (2 - rank), gross))
    covariance = history.cov().to_numpy() * 252
    for observed, formed in zip((candidate, neutral, reverse), expected):
        assert observed.sum() == pytest.approx(gross, abs=1e-10)
        assert observed.ge(0).all() and observed.le(.1875 + 1e-12).all()
        risk = np.sqrt(max(0., observed.to_numpy() @ covariance @ observed.to_numpy()))
        assert risk <= .045 + 1e-10
        assert np.allclose(observed.loc[selected], formed, rtol=0, atol=1e-10)
    assert not np.allclose(candidate, neutral)
    assert not np.allclose(candidate, reverse)


def test_r65_age_resets_on_nonpositive_then_new_positive_and_at_cohort_start():
    values = _market()
    dates = values['prices'].index
    first, second, third = values['decision_dates'][:3]
    step = np.arange(len(dates), dtype=float)
    daily = .001 + .0001 * np.sin(step / 5)
    daily[(dates > first) & (dates <= second)] = -.02
    daily[(dates > second) & (dates <= third)] = .03
    code = spiral.SYMBOLS[0]
    values['prices'][code] = 10 * np.cumprod(1 + daily)
    values['amount'][code] = 1_000_000.
    for policy, role in ((spiral.trend58_age_persistence, 'candidate'),
                         (spiral.trend58_age_reverse, 'control')):
        trace = policy(values).details[role]['formation_trace']
        assert [trace.iloc[i]['age'][code] for i in range(3)] == [1, 0, 1]
    annual = values['sessions'][values['sessions'] >= pd.Timestamp('2020-07-01')]
    reset = dict(values, sessions=annual, decision_dates=annual[:-1:20])
    trace = spiral.trend58_age_persistence(reset).details['candidate']['formation_trace']
    assert set(trace.iloc[0]['age'].values()) <= {0, 1}
    assert trace.iloc[0]['formation_date'] == annual[0]


def test_r65_category_budget_and_blend_keep_caps_and_budget_residual():
    values = _market()
    first = values['decision_dates'][0]
    view = spiral._inputs(values)
    parent = spiral.trend58_reference(values).targets['reference'].loc[first]
    coloss = spiral.downside_coloss_severity(values).targets['candidate'].loc[first]
    blend = spiral.trend58_coloss_blend(values).targets['candidate'].loc[first]
    assert np.allclose(blend, .5 * parent + .5 * coloss)
    control = spiral.trend58_coloss_budgeted_parent(values)
    trace = control.details['control']['formation_trace']
    assert np.allclose(trace.requested_candidate_gross - trace.realized_target_gross,
                       trace.gross_residual)
    category = spiral.trend58_class_budget(values).targets['candidate']
    assert category.max().max() <= .1875 + 1e-12
    assert category.loc[values['decision_dates'], list(spiral.SYMBOLS[:3])].sum(axis=1).max() <= .375 + 1e-12
    assert category.loc[values['decision_dates'], list(spiral.SYMBOLS[3:])].sum(axis=1).max() <= .375 + 1e-12
    values['prices'].loc[:first, list(spiral.SYMBOLS[:3])] = np.nan
    values['observed'].loc[:first, list(spiral.SYMBOLS[:3])] = False
    empty_equity = spiral.trend58_class_budget(values).targets['candidate'].loc[first]
    assert empty_equity.loc[list(spiral.SYMBOLS[:3])].eq(0).all()
