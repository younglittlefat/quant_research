"""Synthetic formation checks for the frozen Round 76 offensive rules."""

import numpy as np
import pandas as pd

from quant_research_signal_runtime.trend_spiral import EIGHT_RULES, MECHANISMS
from quant_research_signals import trend_offensive as offense
from quant_research_signals import trend_global_rotation as parent_rotation
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
from quant_research_signals.trend_spiral import _inputs


def market(n=400):
    dates = pd.bdate_range('2018-01-01', periods=n)
    path = np.arange(n)
    prices = pd.DataFrame({code: 10 * np.exp((i + 1) * path / 3000)
                           for i, code in enumerate(EIGHT_SYMBOLS)}, index=dates)
    closes = prices.copy()
    opens = closes * .999
    amount = pd.DataFrame(1e6, index=dates, columns=EIGHT_SYMBOLS)
    sessions = dates[-62:]
    values = dict(prices=prices, observed_close=closes, raw_close=closes,
                  observed_adj_factor=pd.DataFrame(1., index=dates, columns=EIGHT_SYMBOLS),
                  observed_open=opens, amount=amount, observed=prices.notna(),
                  sessions=sessions, decision_dates=sessions[:-1:20])
    return values


def formed(function, values):
    result = function(values, role='test')
    return result.targets['test'].loc[values['decision_dates']], result


def test_registration_clock_and_common_eight_pool():
    values = market()
    for function in offense.OFFENSIVE_RULES:
        assert MECHANISMS[function.__name__] is function and function in EIGHT_RULES
        weights, result = formed(function, values)
        assert result.decisions.equals(values['decision_dates'])
        assert weights.columns.tolist() == list(EIGHT_SYMBOLS)
        assert weights.ge(0).all().all() and weights.le(1).all().all()
        assert weights.sum(axis=1).isin((0., 1.)).all()


def test_class_handoff_changes_on_fast_class_lead_while_slow_class_remains_ahead():
    values = market()
    dates = values['prices'].index
    gold = EIGHT_SYMBOLS[3]
    equity = offense.EQUITIES
    for code in EIGHT_SYMBOLS:
        values['prices'][code] = 10 * np.exp(np.arange(len(dates)) * .00005)
    values['prices'][gold] = 10 * np.exp(np.arange(len(dates)) * .0008)
    for code in equity:
        slope = np.where(np.arange(len(dates)) <= 345, .00025, .0020)
        values['prices'][code] = 10 * np.exp(np.cumsum(slope))
    values['raw_close'] = values['observed_close'] = values['prices'].copy()
    weights, result = formed(offense.trend_offensive_class_handoff, values)
    trace = result.details['test']['formation_trace']
    assert trace.iloc[0].selected_class == (gold,)
    assert trace.iloc[-1].selected_class == tuple(equity)
    assert weights.iloc[0][gold] == 1
    assert weights.iloc[-1].loc[list(equity)].eq(.25).all()


def test_pair_dominance_and_first_control_share_frozen_pair(monkeypatch):
    values = market()
    a, b = EIGHT_SYMBOLS[3], EIGHT_SYMBOLS[-1]
    scores = pd.Series(np.nan, index=EIGHT_SYMBOLS)
    scores[a], scores[b] = 1.49, 1.
    monkeypatch.setattr(offense, '_pair', lambda view, day: ([a, b], scores))
    candidate, _ = formed(offense.trend_offensive_pair_dominance, values)
    first, _ = formed(offense.trend_offensive_pair_first, values)
    assert candidate[a].eq(.5).all() and candidate[b].eq(.5).all()
    assert first[a].eq(1.).all() and first[b].eq(0.).all()
    scores[a] = 1.5
    concentrated, _ = formed(offense.trend_offensive_pair_dominance, values)
    pd.testing.assert_frame_equal(concentrated, first)


def test_pair_selection_matches_signed_parent_on_wavy_prices():
    values = market()
    time = np.arange(len(values['prices']))
    for i, code in enumerate(EIGHT_SYMBOLS):
        values['prices'][code] *= np.exp(.02 * np.sin(.47 * time + i))
    values['sessions'] = values['prices'].index[-222:]
    values['decision_dates'] = values['sessions'][:-1:20]
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    parent = parent_rotation.trend_global_downside_pair(values, role='parent')
    old_selections = parent.details['parent']['formation_trace'].selected
    new_selections = [tuple(offense._pair(view, day)[0]) for day in values['decision_dates']]
    assert any(new_selections) and old_selections.tolist() == new_selections


def test_breakout_requires_three_subsequent_closes_and_does_not_look_ahead():
    values = market(160)
    code = EIGHT_SYMBOLS[0]
    values['prices'].loc[:, :] = 1.
    values['prices'].loc[values['prices'].index[130]:, code] = 1.1
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    dates = values['prices'].index
    immediate, _, _ = offense._breakout_pool(view, dates[132], False)
    early, _, _ = offense._breakout_pool(view, dates[132], True)
    confirmed, _, _ = offense._breakout_pool(view, dates[133], True)
    assert code in immediate and code not in early and code in confirmed
    values['prices'].loc[dates[134]:, code] = .9
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert code in offense._breakout_pool(view, dates[133], True)[0]
    assert code not in offense._breakout_pool(view, dates[134], True)[0]
    values['prices'].loc[dates[134]:, code] = 1.2
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert code in offense._breakout_pool(view, dates[135], False)[0]
    assert code not in offense._breakout_pool(view, dates[135], True)[0]


def test_intraday_uses_observed_segments_and_excludes_missing_open():
    values = market(160)
    winner = EIGHT_SYMBOLS[0]
    values['observed_open'].loc[:, :] = values['observed_close'] * .999
    values['observed_open'].loc[:, winner] = values['observed_close'][winner] * .98
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    score = offense._session_scores(view, values['prices'].index[-1])[0]
    assert score.idxmax() == winner
    values['observed_open'].iloc[-1, 0] = np.nan
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert np.isnan(offense._session_scores(view, values['prices'].index[-1])[0][winner])


def test_intraday_all_three_roles_reject_missing_first_previous_observation():
    values = market(160)
    winner = EIGHT_SYMBOLS[0]
    day = values['prices'].index[-1]
    first_previous = values['prices'].index[-64]
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert all(np.isfinite(scores[winner]) for scores in offense._session_scores(view, day))
    values['observed_close'].loc[first_previous, winner] = np.nan
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert all(np.isnan(scores[winner]) for scores in offense._session_scores(view, day))
    assert all(np.isfinite(scores[EIGHT_SYMBOLS[1]]) for scores in offense._session_scores(view, day))
    values['observed_close'].loc[first_previous, winner] = values['raw_close'].loc[first_previous, winner]
    values['observed_adj_factor'].loc[first_previous, winner] = np.nan
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert all(np.isnan(scores[winner]) for scores in offense._session_scores(view, day))
    values['observed_open'].iloc[-1, 0] = values['observed_close'].iloc[-1, 0] * .98
    values['observed_adj_factor'].iloc[-1, 0] = np.nan
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    assert np.isnan(offense._session_scores(view, values['prices'].index[-1])[0][winner])


def test_equity_diffusion_controls_activate_only_on_laggard_signal():
    values = market(160)
    dates = values['prices'].index
    leader, laggard = EIGHT_SYMBOLS[0], EIGHT_SYMBOLS[1]
    values['prices'].loc[:, :] = 1.
    values['prices'][leader] = np.exp(np.arange(160) * .002)
    lag = np.concatenate((np.exp(np.arange(120) * .0003),
                          np.exp(120 * .0003 - np.arange(20) * .001),
                          np.exp(120 * .0003 - .02 + np.arange(20) * .003)))
    values['prices'][laggard] = lag
    view = _inputs(values, symbols=EIGHT_SYMBOLS)
    selected_leader, laggards = offense._equity_options(view, dates[-1])
    assert selected_leader == leader and laggards == (laggard,)
    values['sessions'] = dates[-2:]
    values['decision_dates'] = dates[-2:-1]
    expected = (laggard, leader, laggard)
    for function, code in zip((offense.trend_offensive_equity_diffusion,
                               offense.trend_offensive_equity_leader,
                               offense.trend_offensive_equity_equal), expected):
        weights, _ = formed(function, values)
        assert weights.iloc[0][code] == 1.
    values['prices'].loc[dates[130]:, laggard] = values['prices'].loc[dates[129], laggard]
    for function in (offense.trend_offensive_equity_diffusion,
                     offense.trend_offensive_equity_leader, offense.trend_offensive_equity_equal):
        weights, _ = formed(function, values)
        assert weights.iloc[0].sum() == 0.
