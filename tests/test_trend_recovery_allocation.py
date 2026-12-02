"""Synthetic R67 boundaries; no frozen market source or account replay."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_recovery_allocation as r67
from quant_research_signals import trend_spiral as spiral
from quant_research_signals.model import SignalError
from quant_research_signals.operators import covariance_sigma
from quant_research_signal_runtime.trend_spiral import MECHANISMS
from quant_research_backtest_service.trend_round import computation_files


def market():
    dates = pd.bdate_range('2018-01-01', '2020-01-03')
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    amount = pd.DataFrame(1_000_000., index=dates, columns=spiral.SYMBOLS)
    for i, code in enumerate(spiral.SYMBOLS):
        ret = .00025 + .001 * np.sin(step / (6+i) + i)
        prices[code] = 10 * np.cumprod(1+ret)
    sessions = dates[-2:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': amount, 'observed': prices.notna()}


def replace_returns(values, code, returns):
    prices = values['prices'].copy()
    prices[code] = 10 * np.cumprod(1 + np.asarray(returns, dtype=float))
    return {**values, 'prices': prices, 'observed': prices.notna()}


def fixed_parent(monkeypatch, held='510300.SH', weight=.1):
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent[held] = weight
    ready = pd.Series(True, index=spiral.SYMBOLS)
    monkeypatch.setattr(r67, '_trend58_parent', lambda view, day: (parent.copy(), None, ready, None))
    return parent


def target(fn, values):
    result = fn(values)
    return result.targets[next(iter(result.targets))].loc[values['decision_dates'][0]], result


def test_r67_registry_and_identity_are_explicit_isolated_imports():
    names = (r67.trend_long_decline_recovery, r67.trend_recovery_no_short_gate,
             r67.trend_tail_hedge_overlay, r67.trend_tail_hedge_reverse,
             r67.trend_tail_hedge_budgeted_parent, r67.trend_reverse_downside_cap,
             r67.trend_reverse_upside_cap, r67.trend_equity_slot_redeploy,
             r67.trend_equity_slot_cash, r67.trend_amount_recency, r67.trend_amount_reverse_decay)
    assert all(MECHANISMS[f.__name__] is f for f in names)
    assert MECHANISMS['trend58_strength_reverse'] is spiral.trend58_strength_reverse
    assert 'quant_research_signals.trend_recovery_allocation' in computation_files()


def test_r67_recovery_needs_253_prices_and_both_recent_momenta(monkeypatch):
    values = market()
    code = '159980.SZ'
    step = np.arange(len(values['prices']))
    returns = -.0007 + .00015*np.sin(step/8)
    returns[-64:] = .001 + .0002*np.sin(step[-64:]/5)
    values = replace_returns(values, code, returns)
    parent = fixed_parent(monkeypatch)
    observed, _ = target(r67.trend_long_decline_recovery, values)
    assert observed[code] > 0 and observed[parent.gt(0)].equals(parent[parent.gt(0)])
    assert observed.sum() <= .75 and observed.max() <= .1875
    view = spiral._inputs(values)
    cov = view['returns'].loc[:values['decision_dates'][0], observed.gt(0)].tail(63).cov().to_numpy()*252
    assert covariance_sigma(observed[observed.gt(0)].to_numpy(), cov) <= .045+1e-10
    for offset in (252, 63, 21):
        broken = {**values, 'prices': values['prices'].copy()}
        broken['prices'].iloc[-2-offset, broken['prices'].columns.get_loc(code)] = np.nan
        broken['observed'] = broken['prices'].notna()
        missing, _ = target(r67.trend_long_decline_recovery, broken)
        assert missing[code] == 0
    # The 63-day repair survives while the latest 21 days have fallen.
    short_fall = returns.copy()
    short_fall[-22:] = -.0003 + .00008*np.sin(step[-22:]/5)
    changed = replace_returns(values, code, short_fall)
    strict, _ = target(r67.trend_long_decline_recovery, changed)
    relaxed, _ = target(r67.trend_recovery_no_short_gate, changed)
    assert strict[code] == 0 and relaxed[code] > 0
    equal_long = {**values, 'prices': values['prices'].copy()}
    equal_long['prices'].iloc[-254, equal_long['prices'].columns.get_loc(code)] = values['prices'].iloc[-2][code]
    equal_long['observed'] = equal_long['prices'].notna()
    assert target(r67.trend_long_decline_recovery, equal_long)[0][code] > 0  # M252 == 0 is admitted.
    for offset in (63, 21):
        equal_recent = {**values, 'prices': values['prices'].copy()}
        equal_recent['prices'].iloc[-2-offset, equal_recent['prices'].columns.get_loc(code)] = values['prices'].iloc[-2][code]
        equal_recent['observed'] = equal_recent['prices'].notna()
        assert target(r67.trend_long_decline_recovery, equal_recent)[0][code] == 0


def test_r67_tail_hedge_keeps_parent_limits_slot_and_stable_ties(monkeypatch):
    values = market()
    held, hedge, reverse = '510300.SH', '518880.SH', '159985.SZ'
    base = np.full(len(values['prices']), .0001)
    # The 63-day window has fourteen equal worst days; choose the earliest thirteen.
    window = np.r_[np.full(14, -.004), np.full(49, .004)]
    base[-64:-1] = window
    values = replace_returns(values, held, base)
    values = replace_returns(values, hedge, -base*.6 + .0002)
    values = replace_returns(values, reverse, base*.6 + .0002)
    parent = fixed_parent(monkeypatch)
    candidate, result = target(r67.trend_tail_hedge_overlay, values)
    control, _ = target(r67.trend_tail_hedge_reverse, values)
    budget, budget_result = target(r67.trend_tail_hedge_budgeted_parent, values)
    assert candidate[held] == parent[held] and candidate[hedge] > 0
    assert candidate[reverse] == 0 and control[reverse] > 0
    assert candidate.sum()-parent.sum() <= .1875+1e-12
    selected = candidate[candidate.gt(0)].index
    covariance = spiral._inputs(values)['returns'].loc[:values['decision_dates'][0], selected].tail(63).cov().to_numpy()*252
    assert covariance_sigma(candidate.loc[selected].to_numpy(), covariance) <= .045+1e-10
    assert budget[hedge] == 0 and budget.sum() <= candidate.sum()+1e-12
    trace = result.details['candidate']['formation_trace'].iloc[0]
    assert len(trace.tail_dates) == 13
    exact_view = spiral._inputs(values)
    history_dates = exact_view['returns'].loc[:values['decision_dates'][0]].tail(63).index
    exact_view['returns'].loc[history_dates, held] = window*.1
    _, exact_facts = r67._hedge(exact_view, values['decision_dates'][0], reverse=False)
    assert exact_facts['tail_dates'] == [str(x.date()) for x in history_dates[:13]]
    assert budget_result.details['control']['formation_trace'].iloc[0].gross_residual >= -1e-12
    incomplete = {**values, 'prices': values['prices'].copy()}
    incomplete['prices'].iloc[-12, incomplete['prices'].columns.get_loc(hedge)] = np.nan
    incomplete['observed'] = incomplete['prices'].notna()
    missing, _ = target(r67.trend_tail_hedge_overlay, incomplete)
    assert missing[hedge] == 0
    incomplete['prices'].iloc[-12, incomplete['prices'].columns.get_loc(held)] = np.nan
    incomplete['observed'] = incomplete['prices'].notna()
    with pytest.raises(SignalError, match='parent hedge history incomplete'):
        target(r67.trend_tail_hedge_overlay, incomplete)


def test_r67_tail_hedge_exact_nonzero_constant_and_nonfinite_boundaries(monkeypatch):
    values = market()
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    held = '510300.SH'
    dates = view['returns'].loc[:day].tail(63).index
    parent = fixed_parent(monkeypatch, held=held, weight=.1)
    view['returns'].loc[dates, held] = 1.
    portfolio = view['returns'].loc[dates, held].to_numpy() * parent[held]
    assert np.all(portfolio == portfolio[0]) and np.var(portfolio, ddof=1) > 0
    target_weights, facts = r67._hedge(view, day, reverse=False)
    pd.testing.assert_series_equal(target_weights, parent)
    assert facts['portfolio_variance'] == 0. and facts['risk_feasible_increment'] == 0.
    view['returns'].loc[dates, held] = np.where(np.arange(63) % 2, 1e200, -1e200)
    with pytest.raises(SignalError, match='portfolio variance nonfinite'):
        r67._hedge(view, day, reverse=False)
    view['returns'].loc[dates, held] = 2.
    fixed_parent(monkeypatch, held=held, weight=1e308)
    with np.errstate(over='ignore'):
        with pytest.raises(SignalError, match='portfolio return nonfinite'):
            r67._hedge(view, day, reverse=False)


def test_r67_downside_and_upside_semivol_use_21_complete_days(monkeypatch):
    values = market()
    parent = fixed_parent(monkeypatch, weight=.1875)
    monkeypatch.setattr(r67, '_strength_tilt', lambda view, day, factor: (parent.copy(), {'selected_count': 1}))
    code = '510300.SH'
    step = np.arange(len(values['prices']))
    returns = .0002 + .002*np.sin(step/5)
    returns[-22:-1] = np.r_[np.full(10, -.018), np.full(11, .002)]
    values = replace_returns(values, code, returns)
    downside, result = target(r67.trend_reverse_downside_cap, values)
    upside, _ = target(r67.trend_reverse_upside_cap, values)
    actual = spiral._inputs(values)['returns'].loc[:values['decision_dates'][0], code].tail(21).to_numpy()*parent[code]
    sigma_down = np.sqrt(252*2*np.mean(np.minimum(actual, 0.)**2))
    assert downside[code] == pytest.approx(parent[code]*min(1, .045/sigma_down))
    assert upside[code] == pytest.approx(parent[code])
    assert result.details['candidate']['formation_trace'].iloc[0].side_sigma21 == pytest.approx(sigma_down)
    broken = {**values, 'prices': values['prices'].copy()}
    broken['prices'].iloc[-10, broken['prices'].columns.get_loc(code)] = np.nan
    broken['observed'] = broken['prices'].notna()
    with pytest.raises(SignalError, match='side risk history incomplete'):
        target(r67.trend_reverse_downside_cap, broken)


def test_r67_downside_uses_exact_existing_reverse_strength_parent():
    values = market()
    parent, _ = target(spiral.trend58_strength_reverse, values)
    downside, _ = target(r67.trend_reverse_downside_cap, values)
    upside, _ = target(r67.trend_reverse_upside_cap, values)
    assert (downside <= parent+1e-12).all()
    assert (upside <= parent+1e-12).all()
    for proposed in (downside, upside):
        held = parent.gt(0)
        assert proposed.loc[~held].eq(0).all()
        if held.any():
            ratios = proposed.loc[held] / parent.loc[held]
            assert np.allclose(ratios, ratios.iloc[0], rtol=0, atol=1e-12)


def test_r67_equity_slot_redistributes_only_existing_commodities(monkeypatch):
    values = market()
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.loc[list(spiral.SYMBOLS[:3])] = .1
    parent['518880.SH'], parent['159980.SZ'] = .08, .05
    monkeypatch.setattr(r67, '_trend58_parent', lambda view, day: (parent.copy(), None, None, None))
    candidate, _ = target(r67.trend_equity_slot_redeploy, values)
    cash, _ = target(r67.trend_equity_slot_cash, values)
    assert candidate.loc[list(spiral.SYMBOLS[:3])].sum() <= .1875+1e-12
    assert candidate['518880.SH'] >= parent['518880.SH']
    assert candidate['159980.SZ'] >= parent['159980.SZ']
    assert candidate.sum() == pytest.approx(parent.sum())
    assert cash.sum() == pytest.approx(parent.sum() - (.3-.1875))
    assert candidate['159985.SZ'] == cash['159985.SZ'] == 0
    parent.loc[list(spiral.SYMBOLS[3:])] = 0
    no_commodity, _ = target(r67.trend_equity_slot_redeploy, values)
    assert no_commodity.sum() == pytest.approx(.1875)


def test_r67_equity_slot_rechecks_covariance_cap(monkeypatch):
    values = market()
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.loc[list(spiral.SYMBOLS[:3])] = .1
    parent['518880.SH'] = .1
    monkeypatch.setattr(r67, '_trend58_parent', lambda view, day: (parent.copy(), None, None, None))
    step = np.arange(len(values['prices']))
    for code in spiral.SYMBOLS:
        values = replace_returns(values, code, .015*np.sin(step/3))
    candidate, _ = target(r67.trend_equity_slot_redeploy, values)
    assert candidate.sum() < parent.sum()
    selected = candidate[candidate.gt(0)].index
    covariance = spiral._inputs(values)['returns'].loc[:values['decision_dates'][0], selected].tail(63).cov().to_numpy()*252
    assert covariance_sigma(candidate.loc[selected].to_numpy(), covariance) <= .045+1e-10


def test_r67_amount_decay_direction_equal_boundary_and_no_future():
    values = market()
    code = '518880.SH'
    step = np.arange(len(values['prices']))
    returns = np.zeros(len(step))
    returns[-64:-1] = np.r_[np.full(31, -.003), np.full(32, .003)]
    values = replace_returns(values, code, returns)
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    recent, facts = r67._amount_decay(view, day, recent=True)
    older, _ = r67._amount_decay(view, day, recent=False)
    assert recent[code] and not older[code]
    weighted = view['amount'][code].loc[:day].tail(63).to_numpy()
    daily = view['returns'][code].loc[:day].tail(63).to_numpy()
    decay = np.exp2(-np.arange(62, -1, -1)/21)
    hand = float(np.dot(weighted*decay, daily)/np.sum(weighted*decay))
    assert facts['decay_signal'][code] == pytest.approx(hand)
    first, _ = target(r67.trend_amount_recency, values)
    future = {**values, 'prices': values['prices'].copy(), 'amount': values['amount'].copy()}
    future['prices'].iloc[-1] *= 10
    future['amount'].iloc[-1] *= 100
    later, _ = target(r67.trend_amount_recency, future)
    pd.testing.assert_series_equal(first, later)
    for broken_amount in (0., -1., np.nan):
        broken = {**values, 'amount': values['amount'].copy()}
        broken['amount'].loc[view['returns'].loc[:day].tail(63).index, code] = broken_amount
        selected, _ = r67._amount_decay(spiral._inputs(broken), day, recent=True)
        assert not selected[code]
    missing = {**values, 'prices': values['prices'].copy()}
    missing['prices'].iloc[-24, missing['prices'].columns.get_loc(code)] = np.nan
    missing['observed'] = missing['prices'].notna()
    assert not r67._amount_decay(spiral._inputs(missing), day, recent=True)[0][code]
    equal = {**values, 'prices': values['prices'].copy()}
    equal['prices'][code] = 10.
    chosen, _ = r67._amount_decay(spiral._inputs(equal), day, recent=True)
    assert not chosen[code]
    zero_signal = {**values, 'prices': values['prices'].copy(), 'amount': values['amount'].copy()}
    zero_signal['prices'][code] = 10.
    zero_signal['prices'].loc[day, code] = 11.
    zero_signal['amount'].loc[day, code] = 0.
    zero_chosen, zero_facts = r67._amount_decay(spiral._inputs(zero_signal), day, recent=True)
    assert zero_facts['eligible_count'] > 0 and zero_facts['decay_signal'][code] == 0.
    assert not zero_chosen[code]
