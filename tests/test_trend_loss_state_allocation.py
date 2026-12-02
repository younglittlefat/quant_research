"""Synthetic checks for formation-parent loss and gain covariance rules."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_forecast_allocation as forecast
from quant_research_signals import trend_loss_state_allocation as loss_state
from quant_research_signals.operators import covariance_sigma
from quant_research_signals.trend_spiral import SYMBOLS, _inputs, _trend58_parent


def _market(*, positive=2, sessions=82):
    dates = pd.bdate_range('2018-01-01', periods=600)
    time = np.arange(len(dates), dtype=float)
    trends = [.30, .20] + [-.25] * 5
    prices = pd.DataFrame(index=dates, columns=SYMBOLS, dtype=float)
    for i, code in enumerate(SYMBOLS):
        trend = trends[i] if i < positive else -.25
        prices[code] = 10. * np.exp(trend * time / 252.
                                    + (.008 + .002 * i) * np.sin(.7 * time + i))
    cohort = dates[-sessions:]
    return {'sessions': cohort, 'decision_dates': cohort[:-1:20],
            'prices': prices,
            'amount': pd.DataFrame(1_000_000., index=dates, columns=SYMBOLS),
            'observed': prices.notna()}


def _first(function, values):
    result = function(values)
    role, = result.targets
    day = values['decision_dates'][0]
    return result.targets[role].loc[day], result.details[role]['formation_trace'].iloc[0], result


def test_state_matrices_exact_zero_weights_and_unconditional_diagonal():
    returns = np.zeros((63, 2))
    returns[0] = [-.02, .01]
    returns[1] = [.01, .02]
    returns[2] = [.01, -.01]
    parent = np.array([.1, .1])
    sample, loss, gain, c_loss, c_gain, proxy = loss_state._state_covariances(
        returns, parent)
    assert proxy[0] < 0 and proxy[1] > 0 and proxy[2] == 0.
    assert int((proxy == 0).sum()) == 61
    centered = returns - returns.mean(axis=0)
    weight_loss = np.where(proxy < 0, 2., np.where(proxy == 0, 1., 0.))
    weight_gain = np.where(proxy > 0, 2., np.where(proxy == 0, 1., 0.))
    hand_loss = sum(w * np.outer(row, row)
                    for w, row in zip(weight_loss, centered)) / 62.
    hand_gain = sum(w * np.outer(row, row)
                    for w, row in zip(weight_gain, centered)) / 62.
    assert weight_loss[:3].tolist() == [2., 0., 1.]
    assert weight_gain[:3].tolist() == [0., 2., 1.]
    assert np.allclose(loss, hand_loss, rtol=0, atol=1e-18)
    assert np.allclose(gain, hand_gain, rtol=0, atol=1e-18)
    assert np.allclose((loss + gain) / 2., sample, rtol=0, atol=1e-18)
    diagonal = np.diag(np.diag(sample))
    assert np.allclose(c_loss, (hand_loss + diagonal) / 2.)
    assert np.allclose(c_gain, (hand_gain + diagonal) / 2.)
    assert np.allclose((c_loss + c_gain) / 2., (sample + diagonal) / 2.)
    assert np.linalg.eigvalsh(c_loss).min() > 0
    assert np.linalg.eigvalsh(c_gain).min() > 0
    returns[2, 0] = np.nextafter(.01, .02)
    assert loss_state._state_covariances(returns, parent)[-1][2] > 0.
    returns[2, 0] = np.nextafter(.01, 0.)
    assert loss_state._state_covariances(returns, parent)[-1][2] < 0.


def test_loss_and_gain_box_solutions_satisfy_hand_two_leg_kkt():
    days = np.arange(31)
    returns = np.zeros((63, 2))
    returns[:31, 0] = -.02 + .005 * np.sin(days)
    returns[:31, 1] = -.002
    returns[31:62, 0] = .002
    returns[31:62, 1] = .02 + .005 * np.cos(days)
    parent = np.array([.1, .1])
    _, _, _, c_loss, c_gain, proxy = loss_state._state_covariances(returns, parent)
    assert [(proxy < 0).sum(), (proxy > 0).sum(), (proxy == 0).sum()] == [31, 31, 1]
    for matrix in (c_loss, c_gain):
        optimum = forecast._box_minimum_variance(matrix, .2)
        free_first = (.2 * (matrix[1, 1] - matrix[0, 1])
                      / (matrix[0, 0] + matrix[1, 1] - 2 * matrix[0, 1]))
        hand_first = np.clip(free_first, .2 - .1875, .1875)
        assert optimum == pytest.approx([hand_first, .2 - hand_first])
        assert forecast._kkt_ok(matrix, optimum, .2)
        assert optimum.sum() == pytest.approx(.2)
        assert np.all((optimum >= 0) & (optimum <= .1875))
    assert not np.allclose(c_loss, c_gain)
    assert (forecast._box_minimum_variance(c_loss, .2)[0]
            < forecast._box_minimum_variance(c_gain, .2)[0])


def test_normal_calculate_uses_real_parent_held_set_and_original_risk():
    values = _market(sessions=42)
    for fn in (loss_state.trend_parent_loss_weighted_variance,
               loss_state.trend_parent_gain_weighted_variance):
        result = fn(values, role='audited')
        assert list(result.targets) == ['audited']
        assert result.decisions.equals(pd.DatetimeIndex(values['decision_dates']))
        trace = result.details['audited']['formation_trace']
        view = _inputs(values)
        for day in result.decisions:
            parent, _, _, _ = _trend58_parent(view, day)
            target = result.targets['audited'].loc[day]
            facts = trace.loc[trace['formation_date'].eq(day)].iloc[0]
            held = parent.index[parent.gt(0)]
            assert facts['held_symbols'] == list(held)
            assert facts['down_days'] + facts['up_days'] + facts['zero_days'] == 63
            assert set(facts['optimum_weights']) == set(held)
            assert target.loc[parent.eq(0)].eq(0).all()
            assert target.sum() == pytest.approx(parent.sum(), abs=1e-10)
            assert abs(facts['gross_residual']) <= 1e-10
            assert target.le(.1875 + 1e-12).all()
            covariance = view['returns'].loc[:day, held].tail(63).cov().to_numpy() * 252
            risk = covariance_sigma(target.loc[held].to_numpy(), covariance)
            assert risk <= .045 + 1e-10


def test_single_parent_leg_has_unique_same_gross_solution():
    values = _market(positive=1, sessions=2)
    day = values['decision_dates'][0]
    parent, _, _, _ = _trend58_parent(_inputs(values), day)
    assert int(parent.gt(0).sum()) == 1
    for fn in (loss_state.trend_parent_loss_weighted_variance,
               loss_state.trend_parent_gain_weighted_variance):
        target, facts, _ = _first(fn, values)
        assert facts['held_count'] == 1
        assert target.equals(parent)
        assert list(facts['optimum_weights'].values()) == pytest.approx([parent.sum()])


def test_empty_parent_stays_cash_and_incomplete_held_history_rejects(monkeypatch):
    values = _market(sessions=2)
    zero = pd.Series(0., index=SYMBOLS)
    monkeypatch.setattr(loss_state, '_trend58_parent',
                        lambda view, day: (zero, None, None, None))
    for fn in (loss_state.trend_parent_loss_weighted_variance,
               loss_state.trend_parent_gain_weighted_variance):
        target, facts, _ = _first(fn, values)
        assert target.equals(zero)
        assert facts['held_count'] == facts['risk_step'] == 0
    parent = zero.copy()
    parent.iloc[0] = .1
    monkeypatch.setattr(loss_state, '_trend58_parent',
                        lambda view, day: (parent, None, None, None))
    day = values['decision_dates'][0]
    values['observed'].loc[values['prices'].index[
        values['prices'].index.get_loc(day) - 10], SYMBOLS[0]] = False
    for fn in (loss_state.trend_parent_loss_weighted_variance,
               loss_state.trend_parent_gain_weighted_variance):
        with pytest.raises(ValueError, match='held return history incomplete'):
            fn(values)


def test_future_price_change_does_not_affect_earlier_targets():
    values = _market(sessions=2)
    functions = (loss_state.trend_parent_loss_weighted_variance,
                 loss_state.trend_parent_gain_weighted_variance)
    before = [_first(fn, values)[0] for fn in functions]
    changed = {**values, 'prices': values['prices'].copy()}
    changed['prices'].iloc[-1] *= 10.
    changed['observed'] = changed['prices'].notna()
    after = [_first(fn, changed)[0] for fn in functions]
    assert all(a.equals(b) for a, b in zip(before, after))
