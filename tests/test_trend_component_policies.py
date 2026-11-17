"""Fixed component policies on hand-computable, synthetic inputs only."""
from dataclasses import replace
import json
import sys
import time

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend
from quant_research_signals.model import SignalSpec
from quant_research_signal_runtime import adapter, trend_provider
from test_trend_component_state import component


KEYWORDS = {'arm': 'candidate', 'policy_config_sha256': 'policy', 'source_gate_sha256': 'gate'}


def config():
    components = []
    for strategy, weight in [('macd_cross', .56), ('supertrend', .24), ('aroon_hybrid', .20)]:
        body = component(strategy)
        body.update(strategy=strategy, weight=weight, component_id=strategy)
        if strategy == 'macd_cross':
            body['runtime_config']['filters'].update(enable_volume_filter=True, enable_slope_filter=True)
        components.append(body)
    return {'modes': {'lookback_days': 500, 'run_mode': 'signal'},
            'production': {'manifest': {'mode': 'family_mix', 'family_mix_config': {
                'mix_type': 'risk_budgeted_family_mix', 'components': components}}},
            'scoring': {'momentum_weights': {'20d': .3, '60d': .4, '120d': .3},
                        'buffer_thresholds': {'buy_top_n': 10, 'hold_until_rank': 15}},
            'position_sizing': {'volatility_method': 'ewma', 'ewma_lambda': .94, 'max_positions': 20,
                                'max_position_size': .15, 'max_cluster_size': .3, 'max_total_exposure': .95}}


def policy_values(intent, parent, *, prices=None, observed=None, sigma=None, clusters=None):
    intent = np.asarray(intent, dtype=float).transpose(0, 2, 1)
    parent = np.asarray(parent, dtype=float)
    shape = parent.shape
    ready = np.isfinite(intent).all(axis=1)
    all_long = ready & (intent == 1).all(axis=1)
    all_flat = ready & (intent == 0).all(axis=1)
    mixed = ready & ~all_long & ~all_flat
    observed = np.ones(shape, dtype=bool) if observed is None else np.asarray(observed, dtype=bool)
    data = {'sessions': pd.bdate_range('2025-01-01', periods=shape[0]),
            'symbols': [f'asset{i}' for i in range(shape[1])], 'parent': parent,
            'macd_parent': parent.copy(), 'intent': intent, 'all_ready': ready,
            'support': np.einsum('c,rcs->rs', [.56, .24, .20], intent), 'mixed': mixed,
            'all_long': all_long, 'all_flat': all_flat, 'observed': observed,
            'stale': np.isfinite(intent).any(axis=1) & ~observed,
            'sigma': np.full(shape, .1) if sigma is None else np.asarray(sigma, dtype=float),
            'prices': np.full(shape, 100.) if prices is None else np.asarray(prices, dtype=float),
            'clusters': np.tile(np.arange(shape[1]), (shape[0], 1)) if clusters is None else np.asarray(clusters)}
    data.update(trend._component_episodes(mixed, all_long, all_flat))
    return {'component_data': data}


def target(function, values):
    return function(values, **KEYWORDS).targets['candidate'].to_numpy()


def test_cash_parent_half_budget_and_unknown_have_exact_weights():
    values = policy_values([[(1, 1, 1)], [(1, 0, 0)], [(0, 1, 0)], [(0, 0, 0)], [(1, np.nan, 0)]],
                           [[.1], [.1], [.1], [0.], [.1]])
    np.testing.assert_allclose(target(trend.disagreement_cash, values).ravel(), [.1, .056, .024, 0, .1])
    np.testing.assert_array_equal(target(trend.component_state_parent, values), values['component_data']['parent'])
    np.testing.assert_array_equal(target(trend.component_half_budget, values), .5*values['component_data']['parent'])
    assert not target(trend.component_cash_reference, values).any()
    np.testing.assert_array_equal(target(trend.component_macd_only, values), values['component_data']['macd_parent'])


def test_inertia_and_five_session_control_start_independently_and_apply_current_caps():
    values = policy_values([[(1, 1, 1)], [(1, 0, 0)], [(1, 0, 0)], [(1, 1, 1)],
                            [(0, 0, 0)], [(1, 0, 0)]], [[.1], [.14], [.08], [.12], [0], [.11]])
    np.testing.assert_allclose(target(trend.disagreement_inertia, values).ravel(), [.1, .1, .1, .12, 0, 0])
    np.testing.assert_allclose(target(trend.component_calendar_inertia, values).ravel(), [.1]*5+[.11])
    late = policy_values([[(1, 0, 0)], [(1, 1, 1)]], [[.14], [.12]])
    np.testing.assert_allclose(target(trend.disagreement_inertia, late).ravel(), [0, .12])
    values = policy_values([[((1, 1, 1))]*3, [((1, 0, 0))]*3], [[.1]*3, [.1]*3],
                           clusters=[[0, 1, 2], [0, 0, 0]])
    np.testing.assert_allclose(target(trend.disagreement_inertia, values)[1], [.1, .1, 0])


def test_core_permission_unknown_only_reduces_previous_target():
    values = policy_values([[(1, np.nan, 0)], [(1, 1, 0)], [(1, np.nan, 0)],
                            [(1, np.nan, 0)], [(0, 1, 1)]], [[.1], [.12], [.15], [.08], [.1]])
    np.testing.assert_allclose(target(trend.core_permission, values).ravel(), [0, .12, .12, .08, 0])


def test_price_anchor_lifecycle_and_price_only_recovery_keep_the_same_anchor():
    states = [[(1, 0, 0)]]*4+[[ (1, 1, 1)]]*2+[[ (1, 0, 0)], [(0, 0, 0)]]
    values = policy_values(states, [[.1]]*7+[[0]], prices=np.asarray([100, 99, 101, 98, 99, 100, 101, 90])[:, None])
    candidate = trend.conflict_price(values, **KEYWORDS)
    control = trend.conflict_anchor_only(values, **KEYWORDS)
    np.testing.assert_allclose(candidate.targets['candidate'].to_numpy().ravel(), [.1, 0, 0, 0, 0, .1, .1, 0])
    np.testing.assert_allclose(control.targets['candidate'].to_numpy().ravel(), [.1, 0, .1, 0, 0, .1, .1, 0])
    for result in (candidate, control):
        anchors = result.details['candidate']['formation_trace'].price_anchor.to_numpy()
        np.testing.assert_allclose(anchors[:5], 100.)
        assert np.isnan(anchors[5]) and anchors[6] == 101 and np.isnan(anchors[7])
    no_breach = policy_values([[(1, 0, 0)], [(1, 1, 1)]], [[.1], [.1]], prices=[[100], [101]])
    assert np.isnan(trend.conflict_price(no_breach, **KEYWORDS).details['candidate']['formation_trace'].price_anchor.iloc[-1])


def test_price_confirmation_ignores_missing_observation_and_cohort_anchors_reset():
    values = policy_values([[(1, 0, 0)]]*4, [[.1]]*4,
                           prices=[[100], [99], [200], [101]], observed=[[True], [True], [False], [True]])
    np.testing.assert_allclose(target(trend.conflict_anchor_only, values).ravel(), [.1, 0, 0, .1])
    np.testing.assert_allclose(target(trend.conflict_price, values).ravel(), [.1, 0, 0, 0])
    late = policy_values([[(1, 0, 0)]]*2, [[.1]]*2, prices=[[99], [101]])
    np.testing.assert_allclose(target(trend.conflict_price, late).ravel(), [.1, .1])
    missing_first = policy_values([[(1, 0, 0)]]*3, [[.1]]*3,
                                 prices=[[100], [101], [100]], observed=[[False], [True], [True]])
    result = trend.conflict_price(missing_first, **KEYWORDS)
    np.testing.assert_allclose(result.targets['candidate'].to_numpy().ravel(), [.1, .1, 0])


def test_transfer_uses_fixed_inverse_volatility_and_leaves_clipped_remainder_cash():
    values = policy_values([[ (1, 0, 0), (1, 1, 1), (1, 1, 1)]], [[.1, .1, .1]], sigma=[[.1, .1, .2]])
    np.testing.assert_allclose(target(trend.consensus_transfer, values), [[.056, .1+.044*2/3, .1+.044/3]])
    np.testing.assert_allclose(target(trend.component_simple_transfer, values), [[.0736, .1176, .1088]])
    capped = policy_values([[(1, 0, 0), (1, 1, 1), (1, 1, 1)]], [[.1, .145, .1]], sigma=[[.1, .1, .2]])
    result = target(trend.consensus_transfer, capped)[0]
    np.testing.assert_allclose(result, [.056, .15, .1+.044/3])
    assert result.sum() < .345


def test_caps_and_recovery_episodes_have_fixed_ties_and_official_session_counts():
    np.testing.assert_allclose(trend._component_limits(np.asarray([.4, .2, .2, .2]), np.asarray([0, 0, 0, 1])),
                               [.15, .15, 0, .15])
    np.testing.assert_allclose(trend._component_limits(np.full(12, .1), np.arange(12)), .95/12)
    intent = [[(1, 0, 0)], [(1, 1, 1)], [(1, 0, 0)], [(1, 1, 1)],
              [(1, 1, 1)], [(1, 1, 1)], [(1, 1, 1)], [(1, 1, 1)], [(1, 1, 1)]]
    data = policy_values(intent, [[.1]]*len(intent))['component_data']
    assert data['episode'].ravel().tolist() == [1, 1, 2, 2, 0, 0, 0, 0, 0]
    assert data['recovery_episode'].ravel().tolist() == [0, 1, 1, 2, 2, 2, 2, 2, 0]
    assert data['recovery_day'].ravel().tolist() == [0, 1, 2, 1, 2, 3, 4, 5, 0]


def test_unknown_does_not_resolve_an_episode_and_missing_bar_consumes_official_recovery_session():
    values = policy_values([[(1, 0, 0)], [(1, np.nan, 0)], [(1, 1, 1)],
                            [(1, 1, 1)], [(1, 1, 1)]], [[.1]]*5,
                           observed=[[True], [False], [True], [False], [True]])
    data = values['component_data']
    assert data['episode'].ravel().tolist() == [1, 1, 1, 0, 0]
    assert data['recovery_day'].ravel().tolist() == [0, 0, 1, 2, 3]


def frames():
    days = pd.bdate_range('2024-01-02', periods=200)
    result = {}
    for column, symbol in enumerate(['A', 'B']):
        close = 10+np.sin(np.arange(200)/(4+column))+.002*np.arange(200)
        result[symbol] = pd.DataFrame({'close': close, 'open': close, 'high': close+.05,
                                       'low': close-.05, 'volume': 100+np.arange(200) % 31,
                                       'amount': 10000.}, index=days)
    return result


def test_preparation_uses_each_component_allocation_before_blending(monkeypatch):
    source = frames()
    source['C'] = source['A'].copy()
    from quant_research_signals import trend_components, trend_deployed
    def state(strategy, frame, day, body):
        symbol = next(name for name, value in source.items() if value is frame)
        selected = {'macd_cross': ['A', 'B'], 'supertrend': ['B', 'C'], 'aroon_hybrid': ['C']}
        return {'ready': True, 'intended_position': symbol in selected[strategy]}
    monkeypatch.setattr(trend_components, 'component_state', state)
    monkeypatch.setattr(trend_deployed, 'momentum_scores', lambda *a, **k:
                        pd.DataFrame({'symbol': ['A', 'B', 'C'], 'raw_score': [3., 2., 1.]}))
    monkeypatch.setattr(trend_deployed, 'cluster_assignments', lambda *a, **k: {'A': 0, 'B': 1, 'C': 2})
    data = trend.component_inputs(source, sessions=source['A'].index[-1:], component_config=config(), symbols=['A', 'B', 'C'])['component_data']
    np.testing.assert_allclose(data['parent'], [[.084, .12, .066]])
    np.testing.assert_allclose(data['macd_parent'], [[.15, .15, 0]])


def test_prelisting_stale_state_and_physical_future_prefix():
    source = frames()
    sessions = source['A'].index[-12:]
    source['B'] = source['B'].loc[sessions[5]:]
    missing = sessions[4]
    source['A'] = source['A'].drop(index=missing)
    full = trend.component_inputs(source, sessions=sessions, component_config=config(), symbols=['A', 'B'])['component_data']
    assert np.isnan(full['intent'][:5, :, 1]).all()
    assert not full['parent'][:5, 1].any()
    assert not full['observed'][4, 0] and full['stale'][4, 0]
    np.testing.assert_array_equal(full['intent'][4, :, 0], full['intent'][3, :, 0])
    cutoff = sessions[7]
    prefix = {key: frame.loc[:cutoff] for key, frame in source.items()}
    expected = trend.component_inputs(prefix, sessions=sessions[:8], component_config=config(), symbols=['A', 'B'])['component_data']
    for key in ('intent', 'parent', 'prices', 'support', 'episode', 'recovery_episode'):
        np.testing.assert_array_equal(full[key][:8], expected[key])


def admitted_view(tmp_path):
    records = []
    source = frames()
    for symbol, frame in source.items():
        for day, values in frame.iterrows():
            row = values.to_dict()
            row.update(ts_code=symbol, trade_date=day, adj_factor=1., source_admitted=True,
                       adjusted_close=row['close'], amount_cny=row['amount'])
            row.update({f'adj_{key}': row[key] for key in ('open', 'high', 'low', 'close')})
            records.append(row)
    quote = tmp_path/'quotes.parquet'
    pd.DataFrame(records).to_parquet(quote, index=False)
    def write(name, value):
        path = tmp_path/name
        path.write_text(json.dumps(value), encoding='utf-8')
        return trend_provider.reference(path)
    sessions = source['A'].index[-8:].strftime('%Y-%m-%d').tolist()
    refs = {'quotes': trend_provider.reference(quote), 'events': write('events.json', []),
            'calendar': write('calendar.json', {'sessions': sessions}), 'event_proofs': write('proofs.json', {})}
    refs['runtime'] = write('runtime.json', {'dates': sessions, 'sources': dict(refs)})
    refs['admission'] = write('admission.json', {'status': 'passed', 'source_gate_before_candidate_design': True,
                                               'initial_cash': 100000., 'ready_symbols': ['A', 'B'], 'runtime_ref': refs['runtime']})
    formats = {key: {'format': 'json'} for key in refs}
    formats['quotes'] = {'format': 'parquet', 'dates': ['trade_date']}
    view = adapter.read_inputs(refs, formats, ('synthetic engineering input',))
    identity = adapter.specification_identity(view)
    preparation = {'symbols': ['A', 'B'], 'assets': ['A', 'B'], 'initial_cash': 100000.,
                   'window': {'start': sessions[0], 'end': sessions[-1]}, 'component_config': config()}
    specs = []
    for name, mechanism in [('candidate', trend.disagreement_cash), ('parent', trend.component_state_parent),
                             ('inertia', trend.disagreement_inertia)]:
        specs.append(SignalSpec({'item_id': 'fixture', 'lane': 'trend_following', 'hypothesis': 'synthetic',
                                 'formula': 'fixed', 'formula_key': 'fixture', 'comparison': 'parent'}, mechanism,
                                {**KEYWORDS, 'arm': name, 'source_gate_sha256': refs['admission']['sha256']},
                                clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
                                roles=(name,), limitations=view.limitations, **identity,
                                preparation=adapter.prepare_trend_inputs, preparation_parameters=preparation))
    return view, tuple(specs), preparation


def counted(call):
    counts = {'preparations': 0, 'component_preparations': 0}
    def profile(frame, event, arg):
        if event == 'call' and frame.f_code is adapter.prepare_trend_inputs.__code__:
            counts['preparations'] += 1
        if event == 'call' and frame.f_code is trend.component_inputs.__code__:
            counts['component_preparations'] += 1
    started = time.perf_counter()
    sys.setprofile(profile)
    try:
        result = call()
    finally:
        sys.setprofile(None)
    return result, {**counts, 'elapsed_seconds': time.perf_counter()-started}


def test_group_cache_shares_three_roles_and_preserves_single_cold_warm_results(tmp_path):
    view, specs, _ = admitted_view(tmp_path)
    adapter._ONCE.clear()
    single, baseline = counted(lambda: tuple(adapter.build_signal_once(spec, view) for spec in specs))
    adapter._ONCE.clear()
    grouped, cold = counted(lambda: adapter.build_signals_once(specs, view))
    warmed, warm = counted(lambda: adapter.build_signals_once(specs, view))
    assert baseline['preparations'] == baseline['component_preparations'] == 3
    assert cold['preparations'] == cold['component_preparations'] == 1
    assert warm['preparations'] == warm['component_preparations'] == 0
    for spec, expected, actual, cached in zip(specs, single, grouped, warmed):
        arm = spec.roles[0]
        for result in (actual, cached, adapter.build_signal_once(spec, view)):
            pd.testing.assert_frame_equal(result.targets[arm], expected.targets[arm], check_exact=True)
            pd.testing.assert_frame_equal(result.receipts[arm], expected.receipts[arm], check_exact=True)
            pd.testing.assert_frame_equal(result.details[arm]['formation_trace'], expected.details[arm]['formation_trace'], check_exact=True)
    grouped[0].targets['candidate'].iloc[:, :] = 9
    grouped[0].receipts['candidate'].loc[:, 'component_policy'] = 'mutated'
    restored = adapter.build_signals_once(specs, view)[0]
    pd.testing.assert_frame_equal(restored.targets['candidate'], single[0].targets['candidate'], check_exact=True)
    pd.testing.assert_frame_equal(restored.receipts['candidate'], single[0].receipts['candidate'], check_exact=True)
    print(json.dumps({'synthetic_three_role_baseline': baseline, 'group_cold': cold, 'group_warm': warm}))


def test_group_cache_still_checks_changed_input_code_and_transitive_dependencies(tmp_path):
    view, specs, _ = admitted_view(tmp_path)
    adapter._ONCE.clear()
    adapter.build_signals_once(specs, view)
    changed_code = {**specs[0].code_files, 'quant_research_signal_runtime.trend_deployed': '0'*64}
    with pytest.raises(Exception, match='actual dependency differs'):
        adapter.build_signals_once((replace(specs[0], code_files=changed_code),), view)
    missing_dependency = dict(specs[0].code_files)
    del missing_dependency['quant_research_signals.trend_orders']
    with pytest.raises(Exception, match='unreported transitive dependency'):
        adapter.build_signals_once((replace(specs[0], code_files=missing_dependency),), view)
    view.values['quotes'].loc[0, 'close'] *= 1.01
    with pytest.raises(Exception, match='prepared input changed'):
        adapter.build_signals_once(specs, view)


def test_group_larger_than_cache_returns_all_roles_and_shares_only_missing_preparation(tmp_path, monkeypatch):
    view, specs, _ = admitted_view(tmp_path)
    adapter._ONCE.clear()
    monkeypatch.setattr(adapter, '_ONCE_LIMIT', 2)
    expected = adapter.build_signals_once(specs, view)
    assert len(adapter._ONCE) == 2
    actual, counts = counted(lambda: adapter.build_signals_once(specs, view))
    assert counts['component_preparations'] == 1
    assert len(actual) == 3 and len(adapter._ONCE) == 2
    for spec, first, second in zip(specs, expected, actual):
        pd.testing.assert_frame_equal(first.targets[spec.roles[0]], second.targets[spec.roles[0]], check_exact=True)


def test_provider_prepares_all_three_weight_roles_once_without_accounts(tmp_path, monkeypatch):
    view, specs, preparation = admitted_view(tmp_path)
    roles = {spec.roles[0]: trend_provider._body(spec) for spec in specs}
    packet = {'cohorts': {'fixture': {'roles': roles, 'references': view.references}},
              'scope': {'prepare_seconds': 120}}
    monkeypatch.setattr(trend_provider, 'load', lambda request: (packet, 'fixture', view))
    class AccountBoundary:
        def __init__(self, *args):
            self.sessions = pd.DatetimeIndex(pd.to_datetime(view.values['runtime']['dates']))
            self.assets = ['A', 'B']
    monkeypatch.setattr(trend_provider, 'SignalTrend', AccountBoundary)
    request = {'config': {'packet_ref': {'path': 'fixture'}, 'role': 'candidate'},
               'window': preparation['window'], 'constraints': {'assets': ['A', 'B']},
               'workspace': str(tmp_path), 'mandate': {'purpose': 'engineering_fixture'}}
    adapter._ONCE.clear()
    results, counts = counted(lambda: [trend_provider.prepare({**request, 'config': {
        **request['config'], 'role': role}}) for role in roles])
    assert counts['component_preparations'] == counts['preparations'] == 1
    assert len(results) == 3
    for role, result in zip(roles, results):
        expected = adapter.build_signal_once(next(spec for spec in specs if spec.roles == (role,)), view)
        pd.testing.assert_frame_equal(result['targets'], expected.targets[role], check_exact=True)
