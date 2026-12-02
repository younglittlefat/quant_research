"""R68 synthetic signal boundaries; no frozen quotes or funded accounts."""

import json
import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.trend_round import computation_files
from quant_research_signal_runtime.trend_spiral import MECHANISMS
from quant_research_signals import trend_horizon_allocation as horizon
from quant_research_signals import trend_spiral as spiral
from quant_research_signals.model import SignalError
from quant_research_signals.operators import covariance_sigma


def market():
    dates = pd.bdate_range('2018-01-01', periods=520)
    step = np.arange(len(dates), dtype=float)
    prices = pd.DataFrame(index=dates, columns=spiral.SYMBOLS, dtype=float)
    amount = pd.DataFrame(1_000_000., index=dates, columns=spiral.SYMBOLS)
    for i, code in enumerate(spiral.SYMBOLS):
        daily = .00025 + .001 * np.sin(step / (6+i) + i)
        prices[code] = 10 * np.cumprod(1 + daily)
    sessions = dates[-102:]
    return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
            'prices': prices, 'amount': amount, 'observed': prices.notna()}


def first(function, values):
    result = function(values)
    return result.targets[next(iter(result.targets))].loc[values['decision_dates'][0]], result


def fixed_parent(monkeypatch, weights):
    parent = pd.Series(0., index=spiral.SYMBOLS)
    parent.update(pd.Series(weights))
    chosen = parent.gt(0)
    monkeypatch.setattr(horizon, '_trend58_parent',
                        lambda view, day: (parent.copy(), chosen.copy(), chosen.copy(), None))
    return parent


def set_returns(values, code, daily):
    updated = {**values, 'prices': values['prices'].copy()}
    updated['prices'][code] = 10 * np.cumprod(1 + np.asarray(daily, float))
    updated['observed'] = updated['prices'].notna()
    return updated


def test_r68_registry_and_frozen_account_identity():
    names = (horizon.trend_horizon_sleeves, horizon.trend_horizon_long_only,
             horizon.trend_loss_share_trim, horizon.trend_loss_share_budgeted_parent,
             horizon.trend_economic_buckets, horizon.trend_economic_single_bucket,
             horizon.trend_range_expansion, horizon.trend_range_close63,
             horizon.trend_episode_anchor, horizon.trend_episode_budgeted_parent)
    assert all(MECHANISMS[fn.__name__] is fn for fn in names)
    assert 'quant_research_signals.trend_horizon_allocation' in computation_files()


def test_old_nonrange_definition_keeps_legacy_input_despite_quote_union_gap(tmp_path, monkeypatch):
    from quant_research_signal_runtime import trend_spiral as runtime_module

    dates = ['2020-01-02', '2020-01-03', '2020-01-06']
    rows = [dict(trade_date=day, ts_code=code, adjusted_close=1., amount_cny=1000.,
                 close=1., observed_close=1., observed_open=1., volume_shares=100.,
                 source_admitted=True, source_checks_passed=True)
            for day in (dates[0], dates[2]) for code in spiral.SYMBOLS]
    paths = {key: tmp_path / f'{key}.{ "parquet" if key == "quotes" else "json"}'
             for key in ('quotes', 'events', 'calendar')}
    pd.DataFrame(rows).to_parquet(paths['quotes'])
    paths['events'].write_text('[]', encoding='utf-8')
    paths['calendar'].write_text(json.dumps({'sessions': dates}), encoding='utf-8')
    refs = {key: {'sha256': key, 'bytes': path.stat().st_size} for key, path in paths.items()}
    runtime = {'initial_cash': 100000., 'dates': dates, 'sources': refs,
               'limitations': ['synthetic source gap']}
    roles = {key: {'mechanism': 'trend58_reference', 'parameters': {}}
             for key in ('candidate', 't43', 'trend58', 'passive', 'cash')}
    roles['family_mix'] = {'mechanism': 'family_mix', 'parameters': {}}
    definition = {'initial_cash': 100000., 'symbols': list(spiral.SYMBOLS),
                  'calendar_policy': 'independent_cohort_first_session_then_20',
                  'source_identity': canonical_hash(runtime), 'roles': roles,
                  'experiments': {}, 'experiment': {}, 'clock': {}}
    monkeypatch.setattr(runtime_module.adapter, 'source_identity', lambda: {})
    monkeypatch.setattr(runtime_module, 'environment_identity', lambda: {})

    class ReachedLegacyBuilder(Exception):
        pass

    def capture_builder(specs, admitted):
        assert set(admitted.values) == {'prices', 'amount', 'raw_close', 'observed_open',
                                        'volume_shares', 'observed', 'sessions', 'decision_dates'}
        assert len(admitted.values['prices']) == 2
        raise ReachedLegacyBuilder

    monkeypatch.setattr(runtime_module.adapter, 'build_signals_once', capture_builder)
    resolve = lambda ref: paths[ref['sha256']]
    with pytest.raises(ReachedLegacyBuilder):
        runtime_module.prepare(runtime, definition, 'continuous', resolve, opening_policy=lambda *_: None)
    range_definition = {**definition, 'roles': {**roles, 'candidate': {
        'mechanism': 'trend_range_expansion', 'parameters': {}}}}
    with pytest.raises(EvidenceError, match='quote dates differ from source calendar'):
        runtime_module.prepare(runtime, range_definition, 'continuous', resolve,
                               opening_policy=lambda *_: None)


def test_three_independent_sleeves_keep_one_positive_vote_and_common_readiness():
    values = market()
    day = values['decision_dates'][0]
    position = values['prices'].index.get_loc(day)
    for code in spiral.SYMBOLS:
        step = np.arange(len(values['prices']))
        daily = -.0008 + .0001 * np.sin(step / 8)
        if code == spiral.SYMBOLS[-1]:
            daily[position-62:position-20] = -.005
            daily[position-20:position+1] = .004
        values = set_returns(values, code, daily)
    candidate, result = first(horizon.trend_horizon_sleeves, values)
    control, _ = first(horizon.trend_horizon_long_only, values)
    code = spiral.SYMBOLS[-1]
    trace = result.details['candidate']['formation_trace'].iloc[0]
    assert trace.selected_by_horizon == {'21': 1, '63': 0, '252': 0}
    assert candidate[code] > 0 and candidate.sum() <= .1875/3 + 1e-12
    assert control.sum() == 0  # A binary majority gate would discard this sleeve.
    for lag in (21, 63, 252):
        broken = {**values, 'prices': values['prices'].copy()}
        broken['prices'].loc[values['prices'].index[position-lag], code] = np.nan
        broken['observed'] = broken['prices'].notna()
        assert first(horizon.trend_horizon_sleeves, broken)[0][code] == 0
    changed = {**values, 'prices': values['prices'].copy()}
    changed['prices'].loc[changed['prices'].index > day] *= 2
    changed['observed'] = changed['prices'].notna()
    pd.testing.assert_series_equal(first(horizon.trend_horizon_sleeves, changed)[0], candidate)


def test_loss_share_trims_only_over_budget_and_direct_control_matches_gross(monkeypatch):
    values = market()
    day = values['decision_dates'][0]
    position = values['prices'].index.get_loc(day)
    high_loss, offset = spiral.SYMBOLS[:2]
    daily = np.full(len(values['prices']), .0001)
    daily[position-62:position+1] = np.r_[np.full(20, -.02), np.full(43, .01)]
    values = set_returns(values, high_loss, daily)
    daily[position-62:position+1] = np.r_[np.full(20, .005), np.zeros(43)]
    values = set_returns(values, offset, daily)
    fixed_parent(monkeypatch, {high_loss: .1, offset: .1})
    monkeypatch.setattr(horizon, 'live_risk_cap', lambda weights, view, day: weights)
    candidate, result = first(horizon.trend_loss_share_trim, values)
    control, _ = first(horizon.trend_loss_share_budgeted_parent, values)
    assert candidate[high_loss] == pytest.approx(.05)
    assert candidate[offset] == pytest.approx(.1)
    assert candidate.sum() == pytest.approx(.15)
    assert control[high_loss] == pytest.approx(.075)
    assert control[offset] == pytest.approx(.075)
    assert result.details['candidate']['formation_trace'].iloc[0].loss_days == 20


def test_economic_four_buckets_retain_cash_when_single_leg_caps(monkeypatch):
    values = market()
    fixed_parent(monkeypatch, {code: .1 for code in spiral.SYMBOLS})
    monkeypatch.setattr(horizon, 'live_risk_cap', lambda weights, view, day: weights)
    candidate, _ = first(horizon.trend_economic_buckets, values)
    control, _ = first(horizon.trend_economic_single_bucket, values)
    assert candidate.loc[list(horizon.EQUITY)].sum() == pytest.approx(.25)
    assert candidate.loc[list(horizon.GOLD)].sum() == pytest.approx(.1875)
    assert candidate.loc[list(horizon.INDUSTRIAL)].sum() == pytest.approx(.25)
    assert candidate.loc[list(horizon.AGRICULTURE)].sum() == pytest.approx(.1875)
    assert candidate.sum() == pytest.approx(.875)  # gold and soymeal cannot take their unused .0625.
    assert control.sum() == pytest.approx(1.)
    fixed_parent(monkeypatch, {code: .1 for code in spiral.SYMBOLS[:4]})
    empty, _ = first(horizon.trend_economic_buckets, values)
    assert empty.loc[list(horizon.INDUSTRIAL)+list(horizon.AGRICULTURE)].sum() == 0


def test_range_uses_64_adjusted_roots_and_equal_or_inside_expansions_do_not_vote():
    values = market()
    day = values['decision_dates'][0]
    history = values['prices'].loc[:day].tail(64).index
    close = values['prices'].copy()
    high, low, factor = close * 1.01, close * .99, close * 0 + 1.
    rise, tie, inside = spiral.SYMBOLS[:3]
    k = np.arange(64)
    close.loc[history, rise] = 10 + k / 500
    high.loc[history, rise] = 10.5 + k / 64
    low.loc[history, rise] = 9.5
    close.loc[history, tie] = 10 + .01*np.sin(k)
    high.loc[history, tie] = 12 + k / 64
    low.loc[history, tie] = 8 - k / 64
    close.loc[history, inside] = 10 + .01*np.sin(k)
    high.loc[history, inside] = 12
    low.loc[history, inside] = 8
    values = {**values, 'prices': close.copy(), 'observed': close.notna(),
              'observed_high': high, 'observed_low': low,
              'observed_close': close.copy(), 'observed_adj_factor': factor}
    candidate, _ = first(horizon.trend_range_expansion, values)
    control, _ = first(horizon.trend_range_close63, values)
    assert candidate[rise] > 0 and control[rise] > 0
    assert candidate[tie] == 0 and candidate[inside] == 0
    split = {**values, 'observed_high': high.copy(), 'observed_low': low.copy(),
             'observed_close': close.copy(), 'observed_adj_factor': factor.copy()}
    for key in ('observed_high', 'observed_low', 'observed_close'):
        split[key].loc[history[-20:], rise] /= 2
    split['observed_adj_factor'].loc[history[-20:], rise] = 2
    pd.testing.assert_series_equal(first(horizon.trend_range_expansion, split)[0], candidate)
    broken = {**values, 'observed_high': high.copy()}
    broken['observed_high'].loc[history[0], rise] = np.nan
    assert first(horizon.trend_range_expansion, broken)[0][rise] == 0
    assert first(horizon.trend_range_close63, broken)[0][rise] == 0
    no_open = {**values, 'observed_open': close.copy()}
    no_open['observed_open'].loc[history[2], rise] = np.nan
    assert first(horizon.trend_range_expansion, no_open)[0][rise] > 0


def test_episode_anchor_pause_rejoin_and_new_cohort_resets(monkeypatch):
    values = market()
    symbol = spiral.SYMBOLS[0]
    values['sessions'] = values['prices'].index[-122:]
    values['decision_dates'] = values['sessions'][:-1:20]
    decisions = values['decision_dates']
    levels = [10., 9., 10., 11., 10.5, 10., 8.]
    price = values['prices'].copy()
    for day, level in zip(decisions, levels):
        price.loc[day, symbol] = level
    values = {**values, 'prices': price, 'observed': price.notna()}
    states = {day: value for day, value in zip(decisions, [.1,.1,.1,.1,.1,0.,.1])}
    def parent(view, day):
        w = pd.Series(0., index=spiral.SYMBOLS)
        w[symbol] = states[day]
        return w, w.gt(0), w.gt(0), None
    monkeypatch.setattr(horizon, '_trend58_parent', parent)
    monkeypatch.setattr(horizon, 'live_risk_cap', lambda weights, view, day: weights)
    account = horizon.trend_episode_anchor(values).targets['candidate'].loc[decisions, symbol]
    assert account.tolist() == pytest.approx([.1,0.,.1,.1,.1,0.,.1])
    budget_result = horizon.trend_episode_budgeted_parent(values)
    same_gross = budget_result.targets['control'].loc[decisions, symbol]
    assert same_gross.le(account + 1e-12).all()
    assert same_gross.loc[decisions[[1, 5]]].eq(0).all()
    assert budget_result.details['control']['formation_trace'].gross_residual.ge(-1e-12).all()
    new_sessions = values['sessions'][-2:]
    annual = {**values, 'sessions': new_sessions, 'decision_dates': new_sessions[:-1:20]}
    assert first(horizon.trend_episode_anchor, annual)[0][symbol] == pytest.approx(.1)


def test_real_risk_cap_still_applies_after_bucket_and_episode_reduction(monkeypatch):
    values = market()
    day = values['decision_dates'][0]
    step = np.arange(len(values['prices']), dtype=float)
    for i, code in enumerate(spiral.SYMBOLS[:4]):
        values = set_returns(values, code, .03 * np.sin(step / (3+i) + i))
    parent = fixed_parent(monkeypatch, {code: .15 for code in spiral.SYMBOLS[:4]})
    for function in (horizon.trend_economic_buckets, horizon.trend_economic_single_bucket,
                     horizon.trend_episode_anchor, horizon.trend_loss_share_trim):
        target, _ = first(function, values)
        live = target[target.gt(0)]
        if len(live):
            history = spiral._inputs(values)['returns'].loc[:day, live.index].tail(63)
            cov = history.cov().to_numpy() * 252
            assert covariance_sigma(live.to_numpy(), cov) <= .045 + 1e-10
        assert target.max() <= .1875 + 1e-12 and target.sum() <= 1 + 1e-12
    assert parent.sum() == pytest.approx(.6)
    assert first(horizon.trend_economic_buckets, values)[0].sum() < .4375
