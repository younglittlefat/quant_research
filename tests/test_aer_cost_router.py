"""Executable router formula, causal boundary and explicit shadow-source checks."""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import adapter, aer_cost_router as runtime
from quant_research_signals import aer_cost_router as signal
from quant_research_signals.model import SignalError


def inputs():
    dates = pd.bdate_range('2017-08-24', periods=900)
    rng = np.random.default_rng(77)
    close = pd.DataFrame(np.exp(np.cumsum(rng.normal(.0002, .01, (900, 4)), axis=0)),
                         index=dates, columns=signal.ROUTING_CODES)
    shibor = pd.DataFrame(rng.normal(2., .2, (900, 3)), index=dates,
                          columns=['rate_on', 'rate_1m', 'rate_3m'])
    margin = pd.DataFrame(np.cumsum(rng.normal(0., 1., (900, 2)), axis=0) + 100.,
                          index=dates, columns=['rzye', 'rqye'])
    hsgt = pd.DataFrame({'north_money': rng.normal(0., 1., 900)}, index=dates)
    yields = pd.DataFrame({'yield_1y': rng.normal(2., .1, 900)}, index=dates)
    days = dates[500:700]
    window = {'start': str(days[0].date()), 'end': str(days[-1].date())}
    shadow = pd.DataFrame({'trade_date': days, 'daily_return': rng.normal(0., .01, len(days)),
                          'available_at': days.tz_localize('Asia/Shanghai') + pd.Timedelta(hours=15)})
    frames = {'router_close': close, 'shibor': shibor, 'margin': margin, 'hsgt': hsgt, 'yields': yields}
    values = {key: frame.rename_axis('trade_date').reset_index() for key, frame in frames.items()}
    values.update(base=pd.DataFrame(.25, index=days, columns=signal.ROUTING_CODES)
                  .rename_axis('formation_date').reset_index(), shadow=shadow,
                  shadow_contract={'schema': 'aer_cost_router_shadow_v1', 'cohort': 'year',
                                   'window': window, 'cost_bps': 5., 'execution_lag': 1,
                                   'initial_positions': {}},
                  returns=close.pct_change(fill_method=None).rename_axis('trade_date').reset_index(),
                  observed=close.notna().rename_axis('trade_date').reset_index())
    parameters = {'execution_codes': list(signal.ROUTING_CODES), 'window': window, 'cohort': 'year'}
    return values, parameters


def test_score_only_asset_need_not_be_in_execution_universe():
    values, parameters = inputs()
    # 511880 informs the score but the router only buys 510300 or 511010.
    for key in ('base', 'returns', 'observed'):
        values[key] = values[key].drop(columns='511880.SH')
    parameters['execution_codes'].remove('511880.SH')
    prepared = signal.prepare(values, **parameters)
    result = signal.cost_admitted(prepared)
    assert result.targets['information'].columns.tolist() == parameters['execution_codes']
    assert '511880.SH' in values['router_close'].columns
    assert np.isfinite(result.targets['information'].to_numpy()).all()


def test_fixed_reference_removes_lifecycle_and_preserves_base_exposure():
    values, parameters = inputs()
    prepared = signal.prepare(values, **parameters)
    actual = signal.fixed_sleeve_reference(prepared).targets['information']
    expected = prepared['base'] * .75
    expected[['510300.SH', '511010.SH']] += .125
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    prepared['router_states'] = prepared['router_states'] * 0
    pd.testing.assert_frame_equal(signal.fixed_sleeve_reference(prepared).targets['information'], actual)


def test_cost_gate_uses_raw_desired_decrease_and_fixed_five_bps():
    dates = pd.bdate_range('2024-01-01', periods=80)
    states = pd.DataFrame({'equity_return': 0., 'lifecycle_z252': 0., 'd04_action': True,
                           'score_gap': 0., 'cost_edge_5bps': 0.}, index=dates)
    shadow = pd.Series(0., index=dates)
    actual = signal.admission(states, shadow)
    assert actual.desired_weight.iloc[0] == .1
    assert actual.overlay_weight.iloc[0] == 0.
    # A constant zero severity gets average-tie percentile, as pandas rank did.
    assert actual.edge_rank252.iloc[62] == 32. / 63.
    assert actual.overlay_weight.iloc[62] == 0.
    assert actual.overlay_weight.iloc[63] > 0.  # declining desired admits after a blocked prior day
    states.loc[dates[3], 'cost_edge_5bps'] = .001
    states.loc[dates[4], 'cost_edge_5bps'] = np.nextafter(.001, np.inf)
    changed = signal.admission(states, shadow)
    assert not changed.admitted_by_cost.iloc[3]
    assert changed.admitted_by_cost.iloc[4]
    assert changed.overlay_weight.iloc[4] == .1
    assert changed.overlay_weight.iloc[5] == 0.  # no carry on a blocked equal desired weight


def test_lifecycle_and_all_target_receipts_are_prefix_causal_and_read_only():
    values, parameters = inputs()
    before = deepcopy(values)
    prepared = signal.prepare(values, **parameters)
    result = signal.cost_admitted(prepared)
    cutoff = result.decisions[110]
    cropped = deepcopy(values)
    for key, frame in list(cropped.items()):
        if isinstance(frame, pd.DataFrame):
            date = 'formation_date' if key == 'base' else 'trade_date'
            cropped[key] = frame.loc[frame[date] <= cutoff].copy()
    cropped_parameters = {**parameters, 'window': {**parameters['window'], 'end': str(cutoff.date())}}
    cropped['shadow_contract']['window'] = cropped_parameters['window']
    prefix = signal.cost_admitted(signal.prepare(cropped, **cropped_parameters))
    pd.testing.assert_frame_equal(prefix.targets['information'], result.targets['information'].loc[:cutoff], check_exact=True)
    pd.testing.assert_frame_equal(prefix.receipts['information'],
                                  result.receipts['information'].iloc[:111], check_exact=True)
    for key in before:
        if isinstance(before[key], pd.DataFrame):
            pd.testing.assert_frame_equal(before[key], values[key], check_exact=True)
    target = result.targets['information']
    assert target.columns.tolist() == list(signal.ROUTING_CODES)
    assert target.ge(0.).all().all()
    expected = prepared['base'].copy()
    for date in target.index:
        row = prepared['router_states'].loc[date]
        expected.loc[date] *= 1. - row.overlay_weight
        alternative = '510300.SH' if row.liquidity_relief_high else '511010.SH'
        expected.loc[date, alternative] += row.overlay_weight
    pd.testing.assert_frame_equal(target, expected, check_exact=True)


def test_new_cohort_keeps_market_preheat_and_resets_shadow_statistics():
    values, parameters = inputs()
    original = signal.prepare(values, **parameters)['router_states']
    next_values = deepcopy(values)
    start = original.index[100]
    for key in ('base', 'shadow'):
        date = 'formation_date' if key == 'base' else 'trade_date'
        next_values[key] = next_values[key].loc[next_values[key][date] >= start].copy()
    next_parameters = {**parameters, 'cohort': 'next',
                       'window': {**parameters['window'], 'start': str(start.date())}}
    next_values['shadow_contract'].update(cohort='next', window=next_parameters['window'])
    second = signal.prepare(next_values, **next_parameters)['router_states']
    pd.testing.assert_series_equal(second.lifecycle_z252, original.lifecycle_z252.loc[start:], check_exact=True)
    assert second.severity.iloc[:49].isna().all()
    assert second.edge_rank252.iloc[:62].eq(0.).all()
    assert second.desired_weight.loc[second.d04_action].iloc[:10].eq(.1).all()


def test_look_through_preserves_cash_and_parent_removes_only_admission_gate():
    values, parameters = inputs()
    prepared = signal.prepare(values, **parameters)
    prepared['base'] *= .8
    result = signal.cost_admitted(prepared)
    parent = signal.unfiltered_parent(prepared)
    weight = prepared['router_states'].overlay_weight
    expected = prepared['base'].mul(1. - weight, axis=0)
    for date in expected.index:
        alternative = '510300.SH' if prepared['router_states'].loc[date].liquidity_relief_high else '511010.SH'
        expected.loc[date, alternative] += weight.loc[date]
    pd.testing.assert_frame_equal(result.targets['information'], expected, check_exact=True)
    assert parent.receipts['information'].equals(result.receipts['information'])
    assert result.implementation['required_instruments'] == []
    assert result.explanation['routing_cost_bps'] == 5.


@pytest.mark.parametrize('change', ['cohort', 'cost', 'calendar', 'future_valuation'])
def test_wrong_or_unavailable_shadow_is_rejected(change):
    values, parameters = inputs()
    if change == 'cohort':
        values['shadow_contract']['cohort'] = 'different'
    elif change == 'cost':
        values['shadow_contract']['cost_bps'] = 20.
    elif change == 'calendar':
        values['shadow'] = values['shadow'].iloc[1:]
    else:
        values['shadow']['available_at'] += pd.Timedelta(days=1)
    with pytest.raises(SignalError, match='shadow'):
        signal.prepare(values, **parameters)


def test_runtime_rejects_stress_shadow_before_reading_any_account(tmp_path):
    with pytest.raises(ValueError, match='normal-cost'):
        runtime.freeze_shadow(tmp_path/'missing', 'unused', identity={'cost': 4}, cohort='year',
                              window={}, base_config={}, prepared_base=None, destination=tmp_path/'new')
    assert not (tmp_path/'new').exists()


def test_raw_score_gap_and_forward_filled_lifecycle_keep_distinct_missing_rules():
    values, _ = inputs()
    close = values['router_close'].set_index('trade_date')
    sources = [values[key].set_index('trade_date') for key in ('shibor', 'margin', 'hsgt', 'yields')]
    close.loc[close.index[640], '511880.SH'] = np.nan
    actual = signal.lifecycle(close, *sources)
    score = (.5 * close.pct_change(21, fill_method=None) + close.pct_change(63, fill_method=None)
             + .5 * close.pct_change(126, fill_method=None))
    for date in close.index[630:650]:
        ranked = score.loc[date].dropna().sort_values(ascending=False)
        assert actual.loc[date, 'score_gap'] == ranked.iloc[0] - ranked.iloc[1]
    filled = signal.lifecycle(close.ffill(), *sources)
    pd.testing.assert_series_equal(actual.lifecycle_score, filled.lifecycle_score, check_exact=True)


def test_public_signal_adapter_binds_new_module_and_frozen_shadow(tmp_path):
    from quant_research_signals.model import SignalSpec
    values, parameters = inputs()
    references, formats = {}, {}
    for key, value in values.items():
        path = tmp_path / (key + ('.json' if isinstance(value, dict) else '.parquet'))
        if isinstance(value, dict):
            from quant_research.adapters.storage import write_json
            write_json(path, value)
        else:
            value.to_parquet(path, index=False)
        references[key] = runtime.reference(path)
        formats[key] = {'format': 'json' if isinstance(value, dict) else 'parquet'}
    view = adapter.read_inputs(references, formats, ['retained version'])
    experiment = {'item_id': 'router-fixture', 'lane': 'adaptive_etf_rotation',
                  'hypothesis': 'fixture', 'formula': 'fixed router',
                  'formula_key': 'fixture', 'comparison': 'same inputs'}
    spec = SignalSpec(experiment, signal.cost_admitted, {}, **adapter.specification_identity(view),
                      clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
                      roles=('information',), limitations=('retained version',),
                      preparation=signal.prepare,
                      preparation_parameters=parameters)
    bundle = adapter.build_signal(spec, view)
    assert bundle.identity['executed_mechanism'] == 'quant_research_signals.aer_cost_router.cost_admitted'
    assert 'quant_research_signals.aer_cost_router' in spec.code_files


def test_provider_shadow_binding_rejects_another_base_or_cohort():
    from types import SimpleNamespace
    from quant_research_signal_runtime import aer_provider
    from quant_research.runner import frame_identity
    values, parameters = inputs()
    base = values['base'].set_index('formation_date').rename_axis(None)
    native_ref = {'sha256': 'current-native-base'}
    values['shadow_contract'].update(native_base_ref=native_ref,
                                     identity={'targets': frame_identity(base)})
    cohort = {'specs': {'candidate': SimpleNamespace(preparation=signal.prepare)},
              'view': SimpleNamespace(values=values), 'window': parameters['window'],
              'native_base_ref': native_ref,
              'base_config': {'execution_codes': list(signal.ROUTING_CODES)}}
    aer_provider._cost_router_shadow(cohort, 'year')
    values['shadow_contract']['native_base_ref'] = {'sha256': 'other-base'}
    with pytest.raises(ValueError, match='cohort'):
        aer_provider._cost_router_shadow(cohort, 'year')
    values['shadow_contract']['native_base_ref'] = native_ref
    values['shadow_contract']['identity']['targets'] = 'other-targets'
    with pytest.raises(ValueError, match='targets'):
        aer_provider._cost_router_shadow(cohort, 'year')
    # Existing preparations do not acquire a shadow dependency.
    cohort['specs']['candidate'].preparation = None
    aer_provider._cost_router_shadow(cohort, 'year')


@pytest.mark.parametrize('failure', [None, 'audit', 'source', 'window'])
def test_completed_shadow_projection_and_rejection_fixtures(tmp_path, monkeypatch, failure):
    from quant_research.adapters.storage import RunStore
    from quant_research.core.experiment import canonical_hash
    from quant_research.runner import account_identity
    values, parameters = inputs()
    base = values['base'].set_index('formation_date').rename_axis(None)
    class ActualDailyETF:
        sources = {'etf': 'expected-market', 'daily_signal_inputs': 'native-stream'}
        execution_sources = {'etf': 'expected-market'}
        initial_cash = 50000.
        is_fire = False
        account_window = parameters['window']
    account = ActualDailyETF()
    detail = {'receipt': pd.DataFrame({'formation_date': base.index}), 'decisions': base.index}
    prepared = {'adapter': account, 'targets': base, 'details': detail}
    identity = account_identity(account, base, detail, cost=1, delay=1, withdrawal=False,
                                computation_files={'synthetic-unit-fixture': 'no-replay'})
    account_id = canonical_hash(identity)
    daily = values['shadow'][['trade_date', 'daily_return']].assign(cost_bps=5., nav_cny=50000.)
    store = RunStore(tmp_path/'unit-fixture')
    store.save_account(account_id, {'daily_equity': daily, 'frozen_targets': values['base']}, identity,
                       {'purpose': 'synthetic unit fixture, no replay',
                        'status': 'failed' if failure == 'audit' else 'passed'})
    native = {key: {'sha256': key} for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    monkeypatch.setattr(runtime.aer_deployed, 'load_base', lambda *args, **kwargs: native)
    monkeypatch.setattr(runtime.aer_provider, '_native_prefixes', lambda *args: (base, pd.DataFrame()))
    if failure == 'source':
        account.sources = {'etf': 'another-market', 'daily_signal_inputs': 'native-stream'}
        account.execution_sources = {'etf': 'another-market'}
    if failure == 'window':
        account.account_window = {'start': 'different', 'end': 'different'}
    kwargs = dict(identity=identity, cohort='year', window=parameters['window'], prepared_base=prepared,
        base_config={'native_base_ref': {'sha256': 'native'}, 'execution_codes': list(signal.ROUTING_CODES)},
        destination=tmp_path/'projected')
    if failure:
        with pytest.raises(ValueError, match='audit|window|execution identity'):
            runtime.freeze_shadow(store.root, account_id, **kwargs)
        assert not (tmp_path/'projected').exists()
        return
    result = runtime.freeze_shadow(store.root, account_id, **kwargs)
    contract = json.loads(Path(result['path']).read_bytes())
    actual = pd.read_parquet(contract['shadow_ref']['path'])
    pd.testing.assert_series_equal(actual.daily_return, daily.daily_return, check_exact=True)
    assert contract['cohort'] == 'year' and contract['initial_positions'] == {}
