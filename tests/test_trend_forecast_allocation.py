"""R70 synthetic mechanisms only: no frozen market input or financial replay."""

import json

import numpy as np
import pandas as pd
import pytest

from quant_research_backtest_service.trend_round import computation_files
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_signal_runtime.trend_spiral import MECHANISMS
from quant_research_signals import trend_forecast_allocation as forecast
from quant_research_signals import trend_spiral as spiral
from quant_research_signals.model import SignalError
from quant_research_signals.operators import covariance_sigma


def market():
    dates = pd.bdate_range('2018-01-01', periods=560)
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    for i, code in enumerate(spiral.SYMBOLS):
        prices[code] = 10. * np.cumprod(1. + .0003 + .001 *
                                         np.sin(step / (7 + i) + i))
    amount = pd.DataFrame(1_000_000., index=dates, columns=spiral.SYMBOLS)
    sessions = dates[-141:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': amount, 'observed': prices.notna()}


def first(function, values):
    result = function(values)
    day = values['decision_dates'][0]
    return result.targets[next(iter(result.targets))].loc[day], result


def test_r70_registration_and_synthetic_budget_limits():
    assert len(forecast.R70_FUNCTIONS) == 12
    assert len({fn.__name__ for fn in forecast.R70_FUNCTIONS}) == 12
    assert all(MECHANISMS[fn.__name__] is fn for fn in forecast.R70_FUNCTIONS)
    assert 'quant_research_signals.trend_forecast_allocation' in computation_files()
    values = market()
    for fn in forecast.R70_FUNCTIONS:
        target, result = first(fn, values)
        assert target.ge(0).all() and target.le(.1875 + 1e-12).all()
        assert target.sum() <= .75 + 1e-12
        assert len(result.details[next(iter(result.details))]['formation_trace']) == len(
            values['decision_dates'])


def test_completed_labels_use_only_completed_windows_and_each_start_history():
    values = market()
    view = spiral._inputs(values)
    day = values['decision_dates'][0]
    symbol = spiral.SYMBOLS[0]
    edge, facts = forecast._completed_labels(view, day, symbol)
    t = view['prices'].index.get_loc(day)
    outcomes = []
    for k in range(12):
        start = t - 240 + 20 * k
        end = start + 20
        weighted = (view['returns'][symbol].iloc[start - 62:start + 1]
                    * view['amount'][symbol].iloc[start - 62:start + 1]).sum()
        outcomes.append((weighted > 0., view['prices'][symbol].iloc[end]
                         > view['prices'][symbol].iloc[start]))
    n = sum(signal for signal, _ in outcomes)
    a = sum(signal and up for signal, up in outcomes)
    u = sum(up for _, up in outcomes)
    assert facts == {'ready': True, 'positive_signals': n,
                     'positive_hits': a, 'up_windows': u}
    assert edge == pytest.approx((a + 1) / (n + 2) - (u + 1) / 14 if n else 0.)
    # The final label may use t but no future close; one missing start amount
    # invalidates that leg's entire twelve-window calibration.
    future = {**values, 'prices': values['prices'].copy()}
    future['prices'].loc[future['prices'].index > day, symbol] *= 5.
    future['observed'] = future['prices'].notna()
    assert forecast._completed_labels(spiral._inputs(future), day, symbol) == (edge, facts)
    broken = {**values, 'amount': values['amount'].copy()}
    broken['amount'].iloc[t - 240, broken['amount'].columns.get_loc(symbol)] = np.nan
    assert forecast._completed_labels(spiral._inputs(broken), day, symbol)[1]['ready'] is False


def test_completed_signal_near_cancellation_uses_original_parent_sign_and_shared_anchors(monkeypatch):
    values = market()
    view = spiral._inputs(values)
    symbol = spiral.SYMBOLS[0]
    first_day, second_day = values['decision_dates'][:2]
    t = view['prices'].index.get_loc(first_day)
    start = t - 240
    days = view['prices'].index[start - 62:start + 1]
    view['returns'].loc[days, symbol] = [1e-12, -1e-12] * 31 + [1e-28]
    view['amount'].loc[days, symbol] = 1.
    original = forecast._amount_magnitude
    first_chosen, first_valid, first_signal = original(
        view, view['prices'].index[start], relative=False)
    assert first_valid[symbol] and abs(first_signal[symbol]) < 1e-10
    calls = []

    def counted(input_view, anchor, *, relative):
        calls.append(anchor)
        return original(input_view, anchor, relative=relative)

    monkeypatch.setattr(forecast, '_amount_magnitude', counted)
    cache = {}
    _, facts = forecast._completed_labels(view, first_day, symbol, cache)
    _, next_facts = forecast._completed_labels(view, second_day, symbol, cache)
    assert facts['ready'] and next_facts['ready']
    assert len(calls) == 13 and len(set(calls)) == 13
    # The first historical decision must use the exact original pandas sign.
    assert cache[view['prices'].index[start]][0][symbol] == first_chosen[symbol]
    expected_n = sum(bool(cache[view['prices'].index[t - 240 + 20*k]][0][symbol])
                     for k in range(12))
    assert facts['positive_signals'] == expected_n


def test_completed_tilt_neutral_reverse_same_gross_and_opposite_order(monkeypatch):
    values = market()
    codes = spiral.SYMBOLS[:2]
    values['prices'][codes[1]] = values['prices'][codes[0]]
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.loc[list(codes)] = .1
    monkeypatch.setattr(forecast, '_trend58_parent',
                        lambda view, day: (parent.copy(), parent.gt(0),
                                           parent.gt(0), None))
    monkeypatch.setattr(forecast, '_completed_labels',
                        lambda view, day, symbol, cache: (
                            (.5 if symbol == codes[0] else -.5), {'ready': True}))
    monkeypatch.setattr(forecast, '_risk_feasible_step',
                        lambda view, day, base, direction, upper: 1.)
    tilt, _ = first(forecast.trend_completed_signal_tilt, values)
    neutral, _ = first(forecast.trend_completed_signal_neutral, values)
    reverse, _ = first(forecast.trend_completed_signal_reverse, values)
    assert [float(row.sum()) for row in (tilt, neutral, reverse)] == pytest.approx([.2] * 3)
    assert tilt[codes[0]] == pytest.approx(.15)
    assert neutral[codes[0]] == pytest.approx(.1)
    assert reverse[codes[0]] == pytest.approx(.05)


def test_box_qp_hand_solutions_kkt_and_singular_raw_covariance():
    diagonal = np.diag([1., 4.])
    optimum = forecast._box_minimum_variance(diagonal, .3)
    assert optimum == pytest.approx([.1875, .1125])
    assert forecast._kkt_ok(diagonal, optimum, .3)
    coupled = np.array([[1., 2.], [2., 4.1]])
    zero_leg = forecast._box_minimum_variance(coupled, .1)
    assert zero_leg == pytest.approx([.1, 0.])
    assert forecast._kkt_ok(coupled, zero_leg, .1)
    assert forecast._box_minimum_variance(diagonal, .375) == pytest.approx([.1875, .1875])
    raw_singular = np.ones((2, 2))
    shrunk = .5 * (raw_singular + np.diag(np.diag(raw_singular)))
    assert np.linalg.eigvalsh(shrunk).min() > 0
    assert forecast._box_minimum_variance(shrunk, .2) == pytest.approx([.1, .1])
    for scale in (1e-8, 1., 1e8):
        assert forecast._box_minimum_variance(diagonal * scale, .3) == pytest.approx(
            [.1875, .1125])
        assert forecast._kkt_ok(diagonal * scale, optimum, .3)
        assert forecast._box_minimum_variance(coupled * scale, .1) == pytest.approx(
            [.1, 0.])
        assert not forecast._kkt_ok(coupled * scale, np.array([0., .1]), .1)


def test_qp_original_risk_interpolation_rechecks_unshrunk_covariance():
    dates = pd.bdate_range('2026-01-01', periods=63)
    periods = np.arange(63)
    returns = pd.DataFrame({spiral.SYMBOLS[0]: .05 * np.sin(periods),
                            spiral.SYMBOLS[1]: .005 * np.sin(periods + 1)}, index=dates)
    parent = pd.Series(0., index=spiral.SYMBOLS)
    optimum = parent.copy()
    parent.iloc[1], optimum.iloc[0] = .1, .1
    target, step = forecast._original_risk_step({'returns': returns}, dates[-1],
                                                parent, optimum)
    covariance = returns.cov().to_numpy() * 252
    assert 0 < step < 1
    assert target.sum() == pytest.approx(.1)
    assert covariance_sigma(target.iloc[:2].to_numpy(), covariance) <= .045 + 1e-10


def test_regression_slope_differs_from_endpoint_and_constant_is_zero():
    dates = pd.bdate_range('2026-01-01', periods=126)
    prices = pd.DataFrame(10., index=dates, columns=spiral.SYMBOLS)
    path = .01 * np.arange(126, dtype=float)
    path[-1] = -.125
    prices[spiral.SYMBOLS[0]] = 10. * np.exp(path)
    prices[spiral.SYMBOLS[1]] = 10. * np.exp(-path)
    view = {'prices': prices, 'sigma': pd.DataFrame(
        1., index=dates, columns=spiral.SYMBOLS)}
    slope, endpoint, ready = forecast._price_path_signs(view, dates[-1])
    assert ready.all()
    assert slope[spiral.SYMBOLS[0]] and not endpoint[spiral.SYMBOLS[0]]
    assert endpoint[spiral.SYMBOLS[1]] and not slope[spiral.SYMBOLS[1]]
    assert not slope[spiral.SYMBOLS[2]] and not endpoint[spiral.SYMBOLS[2]]
    prices.iloc[0, 0] = np.nan
    assert not forecast._price_path_signs(view, dates[-1])[2][spiral.SYMBOLS[0]]


def test_directional_state_confirms_today_not_extremum_and_fixed_anchor_diverges():
    dates = pd.bdate_range('2025-01-01', periods=98)
    increments = np.r_[0., np.tile([.001, -.001], 32), .2, .2, -.18, np.zeros(30)]
    prices = pd.DataFrame(10., index=dates, columns=spiral.SYMBOLS)
    prices[spiral.SYMBOLS[0]] = 10. * np.exp(np.cumsum(increments))
    view = {'prices': prices}
    state = forecast._directional_states(view, dates[-1], fixed_anchor=False)
    control = forecast._directional_states(view, dates[-1], fixed_anchor=True)
    code = spiral.SYMBOLS[0]
    assert state.loc[dates[64], code] == 0
    assert state.loc[dates[65], code] == 1
    assert state.loc[dates[66], code] == 1
    assert state.loc[dates[67], code] == -1
    assert control.loc[dates[67], code] == 1
    changed_future = prices.copy()
    changed_future.loc[dates[68]:, code] *= 4.
    pd.testing.assert_frame_equal(
        forecast._directional_states({'prices': changed_future}, dates[67],
                                     fixed_anchor=False), state.loc[:dates[67]])
    broken = prices.copy()
    broken.loc[dates[80], code] = np.nan
    with pytest.raises(SignalError, match='missing post-start close'):
        forecast._directional_states({'prices': broken}, dates[-1], fixed_anchor=False)


def test_directional_prestart_gap_waits_for_new_64_price_history_then_fails_closed():
    dates = pd.bdate_range('2025-01-01', periods=100)
    prices = pd.DataFrame(10., index=dates, columns=spiral.SYMBOLS)
    code = spiral.SYMBOLS[0]
    prices.loc[dates[20], code] = np.nan
    for i in range(21, 86):
        prices.loc[dates[i], code] = 10. * np.exp(.001 * (i % 2))
    prices.loc[dates[86], code] = prices.loc[dates[85], code] * np.exp(.1)
    state = forecast._directional_states({'prices': prices}, dates[86],
                                         fixed_anchor=False)
    assert state.loc[dates[84], code] == 0
    assert state.loc[dates[85], code] == 0
    assert state.loc[dates[86], code] == 1
    prices.loc[dates[87], code] = np.nan
    with pytest.raises(SignalError, match='missing post-start close'):
        forecast._directional_states({'prices': prices}, dates[87],
                                     fixed_anchor=False)


def test_variance_ratio_hand_formula_and_boundary_routing(monkeypatch):
    log_returns = np.linspace(-.012, .016, 252) + .002 * np.sin(np.arange(252))
    prices = 10. * np.exp(np.r_[0., np.cumsum(log_returns)])
    observed = forecast._variance_ratio(prices)
    last = np.diff(np.log(prices))[-240:]
    manual = np.var(last.reshape(12, 20).sum(axis=1), ddof=1) / (
        20 * np.var(last, ddof=1))
    assert observed == pytest.approx(manual)
    assert forecast._variance_ratio(np.full(253, 10.)) is None
    values = market()
    code = spiral.SYMBOLS[0]
    ratios = pd.Series(np.nan, index=spiral.SYMBOLS)
    ratios[code] = 1.
    fast = pd.Series(False, index=spiral.SYMBOLS)
    fast[code] = True
    slow = pd.Series(False, index=spiral.SYMBOLS)
    ready = fast.copy()
    monkeypatch.setattr(forecast, '_variance_clock',
                        lambda view, day: (ratios, fast, slow, ready))
    candidate, _ = first(forecast.trend_variance_clock_choice, values)
    reverse, _ = first(forecast.trend_variance_clock_reverse, values)
    fixed, _ = first(forecast.trend_variance_clock_fixed_mix, values)
    assert candidate.sum() == 0.
    assert reverse[code] > fixed[code] > 0.


def test_all_new_rules_ignore_future_quote_perturbation():
    values = market()
    day = values['decision_dates'][0]
    changed = {**values, 'prices': values['prices'].copy(),
               'amount': values['amount'].copy()}
    changed['prices'].loc[changed['prices'].index > day] *= 3.
    changed['amount'].loc[changed['amount'].index > day] *= 7.
    changed['observed'] = changed['prices'].notna()
    for function in forecast.R70_FUNCTIONS:
        original, _ = first(function, values)
        perturbed, _ = first(function, changed)
        pd.testing.assert_series_equal(original, perturbed)


def test_runtime_r70_only_calendar_guard_rejects_missing_whole_session(tmp_path, monkeypatch):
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
               'limitations': ['synthetic missing official session']}
    roles = {key: {'mechanism': 'trend58_reference', 'parameters': {}}
             for key in ('candidate', 't43', 'trend58', 'passive', 'cash')}
    roles['family_mix'] = {'mechanism': 'family_mix', 'parameters': {}}
    definition = {'initial_cash': 100000., 'symbols': list(spiral.SYMBOLS),
                  'calendar_policy': 'independent_cohort_first_session_then_20',
                  'source_identity': canonical_hash(runtime), 'roles': roles,
                  'experiments': {}, 'experiment': {}, 'clock': {}}
    monkeypatch.setattr(runtime_module.adapter, 'source_identity', lambda: {})
    monkeypatch.setattr(runtime_module, 'environment_identity', lambda: {})

    class OldBuilderReached(Exception):
        pass

    def old_builder(specs, admitted):
        assert len(admitted.values['prices']) == 2
        raise OldBuilderReached

    monkeypatch.setattr(runtime_module.adapter, 'build_signals_once', old_builder)
    resolve = lambda ref: paths[ref['sha256']]
    with pytest.raises(OldBuilderReached):
        runtime_module.prepare(runtime, definition, 'continuous', resolve,
                               opening_policy=lambda *_: None)
    new_definition = {**definition, 'roles': {**roles, 'candidate': {
        'mechanism': 'trend_regression_slope', 'parameters': {}}}}
    with pytest.raises(EvidenceError, match='quote dates differ from source calendar'):
        runtime_module.prepare(runtime, new_definition, 'continuous', resolve,
                               opening_policy=lambda *_: None)
