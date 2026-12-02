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
