"""Only synthetic values; original R72 pure functions come from frozen release."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_entry_exit as original_exit
from quant_research_signals import trend_spiral as spiral


_MODULE = Path(__file__).resolve().parents[1]/'src/quant_research_signals/trend_financed_exit.py'
_SPEC = spec_from_file_location('trend_financed_exit_prototype', _MODULE)
financed = module_from_spec(_SPEC)
_SPEC.loader.exec_module(financed)


def view_with_returns(scale=.002, inverse=False):
    dates = pd.bdate_range('2018-01-01', periods=253)
    returns = pd.DataFrame(0., index=dates, columns=spiral.SYMBOLS)
    alternating = scale*np.where(np.arange(63) % 2, 1., -1.)
    returns.loc[dates[-63:], spiral.SYMBOLS[0]] = alternating
    returns.loc[dates[-63:], spiral.SYMBOLS[1]] = -alternating if inverse else 2*alternating
    return {'returns': returns}, dates[-1]


def weights(current=.1, prior_exit=.05):
    parent = pd.Series(0., index=spiral.SYMBOLS)
    previous = parent.copy()
    parent.iloc[0] = current
    previous.iloc[1] = prior_exit
    return parent, previous


def market(sessions=None):
    dates = pd.bdate_range('2018-01-01', periods=560)
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        prices[code] = 10. * np.cumprod(1. + .0003 + .002 *
                                         np.sin(step / (6 + i) + i))
    sessions = dates[-141:] if sessions is None else sessions
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': pd.DataFrame(1_000_000., index=dates,
                                                   columns=spiral.SYMBOLS),
            'observed': prices.notna()}


def test_original_exit_trace_and_parent_are_called_on_same_cohort_phase():
    values = market()
    parent, chosen, decisions = financed._original_phase(
        values, original_exit.trend_profitable_exit_extension)
    original_parent = spiral.trend58_reference(values, role='original_t58')
    original_trace = original_exit.trend_profitable_exit_extension(
        values, role='original_exit').details['original_exit']['formation_trace']
    pd.testing.assert_frame_equal(parent, original_parent.targets['original_t58'])
    assert decisions.equals(values['decision_dates'])
    pd.testing.assert_frame_equal(chosen.reset_index(), original_trace)
    assert chosen.iloc[0]['chosen_exits'] == []


def test_three_public_rules_use_each_exact_frozen_exit_trace():
    values = market()
    pairs = (
        (financed.trend_financed_profitable_exit,
         original_exit.trend_profitable_exit_extension),
        (financed.trend_financed_all_exits, original_exit.trend_extend_all_exits),
        (financed.trend_financed_entry_gain_exits,
         original_exit.trend_extend_profitable_exits),
    )
    selected = []
    for financed_rule, frozen_rule in pairs:
        result = financed_rule(values)
        source = frozen_rule(values, role='original_exit')
        original_trace = source.details['original_exit']['formation_trace']
        financed_trace = result.details[next(iter(result.details))]['formation_trace']
        assert financed_trace['chosen_exits'].tolist() == original_trace['chosen_exits'].tolist()
        assert (financed_trace['actual_transfer']
                <= financed_trace['requested_transfer'] + 1e-12).all()
        assert result.decisions.equals(values['decision_dates'])
        selected.append(sum(len(x) for x in financed_trace['chosen_exits']))
    assert selected[1] > selected[2] > selected[0]


def test_empty_gross_no_exit_and_untriggered_trace_preserve_parent():
    view, day = view_with_returns()
    parent, previous = weights(current=0., prior_exit=.05)
    target, facts = financed._finance(view, day, parent, previous, [spiral.SYMBOLS[1]])
    pd.testing.assert_series_equal(target, parent)
    assert facts['requested_transfer'] == facts['actual_transfer'] == 0.
    parent.iloc[0] = .1
    target, facts = financed._finance(view, day, parent, previous, [])
    pd.testing.assert_series_equal(target, parent)
    assert facts['risk_step'] == 0.


def test_prior_exit_weight_above_current_gross_is_scaled_and_gross_preserved():
    view, day = view_with_returns(.001)
    parent, previous = weights(current=.1, prior_exit=.1875)
    target, facts = financed._finance(view, day, parent, previous, [spiral.SYMBOLS[1]])
    assert facts['previous_exit_weight_sum'] == pytest.approx(.1875)
    assert facts['requested_transfer'] == pytest.approx(.1)
    assert facts['risk_step'] == pytest.approx(1.)
    assert target.iloc[0] == pytest.approx(0.)
    assert target.iloc[1] == pytest.approx(.1)
    assert target.sum() == pytest.approx(parent.sum())


@pytest.mark.parametrize('previous_weights,current_gross,expected_request', [
    ((.03, .02), .10, .05),   # 0 < U < G: the parent finances exactly U.
    ((.06, .04), .10, .10),   # U = G: no residual parent leg.
    ((.11, .07), .10, .10),   # U > G: scaled exit weights use all of G.
])
def test_two_exit_budget_branches_keep_exact_nonnegative_parent(
        previous_weights, current_gross, expected_request):
    view, day = view_with_returns(.001)
    parent, previous = weights(current=current_gross, prior_exit=0.)
    chosen = (spiral.SYMBOLS[1], spiral.SYMBOLS[2])
    previous.loc[list(chosen)] = previous_weights
    target, facts = financed._finance(view, day, parent, previous, chosen)
    available = sum(previous_weights)
    h = np.asarray(previous_weights) * (min(available, current_gross)/available)
    expected_parent = current_gross-min(available, current_gross)
    assert facts['requested_transfer'] == pytest.approx(expected_request)
    assert facts['risk_step'] == pytest.approx(1.)
    np.testing.assert_allclose(target.loc[list(chosen)], h, rtol=0, atol=1e-15)
    assert target.iloc[0] == pytest.approx(expected_parent, abs=1e-15)
    assert target.ge(0.).all()
    assert target.sum() == pytest.approx(parent.sum(), abs=1e-15)


def test_realistic_two_exit_rounding_counterexample_never_creates_negative_parent():
    """Original sum(h) was one ulp above G and made the old parent negative."""
    view, day = view_with_returns(.001)
    parent, previous = weights(current=0., prior_exit=0.)
    parent.iloc[:3] = [0.04708912659948306, 0.03863848216219946,
                       0.045169874231409356]
    chosen = (spiral.SYMBOLS[3], spiral.SYMBOLS[4])
    previous.loc[list(chosen)] = [0.13416197334580515, 0.06090341341606677]
    gross = float(parent.sum())
    available = float(previous.loc[list(chosen)].sum())
    old_h = previous.loc[list(chosen)] * min(1., gross/available)
    assert float(old_h.sum()) > gross
    assert 1.-float(old_h.sum())/gross < 0.
    target, facts = financed._finance(view, day, parent, previous, chosen)
    assert facts['requested_transfer'] == gross
    assert facts['risk_step'] == pytest.approx(1.)
    assert target.loc[parent.gt(0)].eq(0.).all()  # Strict zero, not tolerance clipping.
    assert target.ge(0.).all()
    assert target.sum() == pytest.approx(gross, abs=1e-15)


def test_u_above_g_with_two_exits_still_uses_original_risk_interpolation():
    view, day = view_with_returns(.025)
    parent, previous = weights(current=.10, prior_exit=0.)
    chosen = (spiral.SYMBOLS[1], spiral.SYMBOLS[2])
    previous.loc[list(chosen)] = [.12, .06]
    target, facts = financed._finance(view, day, parent, previous, chosen)
    assert facts['requested_transfer'] == pytest.approx(.10)
    assert 0. < facts['risk_step'] < 1.
    assert facts['actual_transfer'] == pytest.approx(facts['risk_step']*.10)
    assert target.ge(0.).all()
    assert target.sum() == pytest.approx(parent.sum(), abs=1e-12)


def test_negative_covariance_allows_full_funded_transfer():
    view, day = view_with_returns(.012, inverse=True)
    parent, previous = weights(current=.1, prior_exit=.05)
    target, facts = financed._finance(view, day, parent, previous, [spiral.SYMBOLS[1]])
    assert facts['risk_step'] == pytest.approx(1.)
    assert target.iloc[0] == pytest.approx(.05)
    assert target.iloc[1] == pytest.approx(.05)
    assert facts['actual_transfer'] == pytest.approx(.05)
    assert target.sum() == pytest.approx(parent.sum())


def test_original_risk_cap_can_block_transfer_despite_available_parent_weight():
    view, day = view_with_returns(.01)
    parent, previous = weights(current=.1, prior_exit=.05)
    history = view['returns'].loc[:day, spiral.SYMBOLS[0]].tail(63)
    scale = .045/(.1*history.std()*np.sqrt(252))
    view['returns'].loc[:, [spiral.SYMBOLS[0], spiral.SYMBOLS[1]]] *= scale
    target, facts = financed._finance(view, day, parent, previous, [spiral.SYMBOLS[1]])
    assert facts['requested_transfer'] == pytest.approx(.05)
    assert facts['risk_step'] < 1e-5
    assert facts['actual_transfer'] < 1e-6
    assert target.sum() == pytest.approx(parent.sum())


def test_new_cohort_first_anchor_has_no_previous_exit_state():
    full = market()
    annual_sessions = full['sessions'][full['sessions'].year == 2020]
    annual = market(annual_sessions)
    for values in (full, annual):
        for original in (original_exit.trend_profitable_exit_extension,
                         original_exit.trend_extend_all_exits,
                         original_exit.trend_extend_profitable_exits):
            _, trace, decisions = financed._original_phase(values, original)
            assert trace.loc[decisions[0], 'chosen_exits'] == []
            result = financed._policy(values, original, role='candidate',
                                      policy_config_sha256='', source_gate_sha256='')
            row = result.details['candidate']['formation_trace'].iloc[0]
            assert row['chosen_exits'] == []
            assert row['requested_transfer'] == 0.


def test_future_quote_perturbation_does_not_change_realized_synthetic_exit_formation():
    values = market()
    before = financed.trend_financed_all_exits(values)
    prior_trace = before.details['control']['formation_trace']
    row = prior_trace.loc[prior_trace['actual_transfer'].gt(0)].iloc[0]
    day = row['formation_date']
    future = {**values, 'prices': values['prices'].copy()}
    future['prices'].loc[future['prices'].index > day] *= 7.
    future['observed'] = future['prices'].notna()
    after = financed.trend_financed_all_exits(future)
    pd.testing.assert_series_equal(before.targets['control'].loc[day],
                                   after.targets['control'].loc[day])
    newer = after.details['control']['formation_trace'].set_index('formation_date').loc[day]
    assert row['chosen_exits'] == newer['chosen_exits']
    assert row['actual_transfer'] == pytest.approx(newer['actual_transfer'])
