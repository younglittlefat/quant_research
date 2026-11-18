"""Causal formulas, original event-block activity and frozen public-provider boundaries."""
from copy import deepcopy
import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research.core import aer_evaluation
from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime import aer_provider
from quant_research_signals import aer


def values():
    days = pd.bdate_range('2024-01-02', periods=220)
    codes = ['159980.SZ', '159981.SZ', '159985.SZ', '511260.SH', '518880.SH',
             '159919.SZ', '159920.SZ', '512800.SH', '512880.SH', '511010.SH']
    rng = np.random.default_rng(254)
    returns = pd.DataFrame(rng.normal(0., .01, (len(days), len(codes))), index=days, columns=codes)
    base = pd.DataFrame(.1, index=days[100:190], columns=codes)
    source = pd.DataFrame({'trade_date': days, 'available_at': days.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=20),
        'y5_nominal': 3.+np.arange(len(days))*.001, 'y10_nominal': 3.5-np.arange(len(days))*.001,
        'rate_on': 2.+np.sin(np.arange(len(days))/8), 'rzye': 100., 'rzmre': 10.+rng.random(len(days)),
        'rzche': 9.+rng.random(len(days))})
    return {'base': base, 'returns': returns, 'observed': returns.notna(),
            'panels': {'eligible': returns.notna(), 'treasury': source, 'margin': source, 'shibor': source}}


@pytest.mark.parametrize('function', [aer.commodity_common_residual_reversal, aer.us_nominal_curve_shape,
    aer.cross_venue_lagged_response, aer.financing_recycling_intensity, aer.shibor_directional_quadratic_variation])
def test_five_named_mechanisms_preserve_past_and_full_base_risk_cap(function):
    inputs = values()
    before = deepcopy(inputs)
    result = function(inputs)
    cropped = {**inputs, 'base': inputs['base'].iloc[:40]}
    prefix = function(cropped)
    pd.testing.assert_frame_equal(prefix.targets['information'], result.targets['information'].iloc[:40], check_exact=True)
    pd.testing.assert_frame_equal(prefix.receipts['information'], result.receipts['information'].iloc[:40], check_exact=True)
    target = result.targets['information']
    assert target.index.equals(inputs['base'].index) and target.columns.equals(inputs['base'].columns)
    assert (target >= 0).all().all() and target.sum(axis=1).le(1.).all()
    receipt = result.receipts['information']
    assert receipt.final_variance.le(receipt.base_variance+1e-12).all()
    pd.testing.assert_frame_equal(inputs['base'], before['base'], check_exact=True)
    pd.testing.assert_frame_equal(inputs['returns'], before['returns'], check_exact=True)


def test_event_activity_retains_twenty_session_spacing_and_strict_weight_boundary():
    days = pd.bdate_range('2024-01-02', periods=65)
    candidate = pd.DataFrame({'A': .5}, index=days)
    control = candidate.copy()
    candidate.iloc[0:20, 0] += .125
    candidate.iloc[20:40, 0] += .25
    candidate.iloc[40:, 0] += .5
    criteria = {'minimum_weight_gap': .125, 'minimum_interventions': 12, 'activity_definition': 'event_blocks_v2'}
    assert list(aer_evaluation.target_events(candidate, control, criteria)) == [days[40]]
    activity = aer_evaluation.target_activity(candidate, control, criteria)
    assert activity['interventions'] == 1 and not activity['target_interventions_passed']


def test_delayed_fills_link_to_formation_event_across_block_boundary():
    days = pd.bdate_range('2024-01-02', periods=65)
    target = pd.DataFrame({'A': 0.}, index=days)
    target.iloc[19:, 0] = .5
    zero = target*0.
    orders = pd.DataFrame({'signal_date': [days[19]], 'trade_date': [days[21]], 'ts_code': ['A'], 'filled_shares': [100]})
    empty = orders.iloc[:0].copy()
    assert aer_evaluation._event_effectiveness({'order_ledger': orders}, {'order_ledger': empty}, target, zero,
                                               {'minimum_weight_gap': .01}) == (1, 1)


def test_nullable_missing_eligibility_preserves_actual_base_fallback():
    inputs = values()
    inputs['panels']['eligible'] = inputs['panels']['eligible'].astype('boolean')
    date = inputs['base'].index[7]
    inputs['panels']['eligible'].loc[date, '511260.SH'] = pd.NA
    result = aer.us_nominal_curve_shape(inputs)
    pd.testing.assert_series_equal(result.targets['information'].loc[date], inputs['base'].loc[date], check_exact=True)
    row = result.receipts['information'].set_index('formation_date').loc[date]
    assert row.base_fallback and not row.risk_ready


def test_unordered_risk_history_cannot_expose_future_rows():
    inputs = values()
    inputs['returns'] = inputs['returns'].iloc[::-1]
    with pytest.raises(ValueError, match='unique and ordered'):
        aer.us_nominal_curve_shape(inputs)


def test_scope_capital_and_concurrency_are_lane_specific():
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
        'account_model': 'aer_actual_daily_etf', 'initial_cash': 100000., 'concurrency': 1}
    with pytest.raises(EvidenceError, match='capital'):
        aer_provider._scope(scope)
    scope.update(initial_cash=50000., concurrency=3)
    with pytest.raises(EvidenceError, match='two account'):
        aer_provider._scope(scope)


def test_original_dated_quote_subset_remains_bound_to_actual_execution_values():
    days = pd.bdate_range('2024-01-02', periods=5)
    quotes = pd.DataFrame({'trade_date': days, 'ts_code': 'ETF', 'raw_close': [1., 2., 3., 4., 5.]})
    subset = quotes.iloc[1:4].copy()
    aer_provider._quote_subset(subset, quotes)
    changed = subset.copy()
    changed.iloc[1, changed.columns.get_loc('raw_close')] = 9.
    with pytest.raises(AssertionError):
        aer_provider._quote_subset(changed, quotes)
    with pytest.raises(EvidenceError, match='duplicate keys'):
        aer_provider._quote_subset(pd.concat([subset, subset.iloc[[0]]]), quotes)


def test_public_provider_and_evaluation_have_no_tools_dependency():
    for module in (aer_provider, aer_evaluation):
        tree = ast.parse(Path(module.__file__).read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert all(not alias.name.startswith('tools') for alias in node.names)
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or '').startswith('tools')


@pytest.mark.parametrize('mode', ['ordinary_deployed_base', 'c889_deployed_base_only'])
def test_native_base_uses_verified_stream_and_keeps_c889_out_of_old_cid_route(monkeypatch, mode):
    from quant_research_signal_runtime import aer_deployed
    manifest = {'mode': mode, 'decisions_ref': {'sha256': 'decisions'},
                'batch_result_ref': {'sha256': 'batch'}, 'calendar_ref': {'sha256': 'calendar'},
                'c889_policy_ref': {'sha256': 'original-policy'}}
    native_ref = {'sha256': 'native-base'}
    def load(ref, *, workspace):
        assert ref == native_ref and workspace == 'workspace'
        return manifest
    monkeypatch.setattr(aer_deployed, 'load_base', load)
    seen = []
    def c889(decisions, batch, **kwargs):
        seen.append(('c889', decisions, batch, kwargs))
        return 'targets', 'receipt'
    def ordinary(config, workspace):
        assert 'finite_c889_representation' not in config
        seen.append(('ordinary', config, workspace))
        return 'targets', 'receipt'
    monkeypatch.setattr(aer_deployed, 'load_c889_base_prefixes', c889)
    monkeypatch.setattr(aer_provider.aer_actual, 'load_prefixes', ordinary)
    config = {key: manifest[key] for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    config['native_base_ref'] = native_ref
    assert aer_provider._native_prefixes(config, 'workspace') == ('targets', 'receipt')
    assert seen[0][0] == ('c889' if mode.startswith('c889') else 'ordinary')
    if mode.startswith('c889'):
        assert seen[0][3]['cohort'] == 'continuous'
        assert seen[0][3]['policy_ref'] == manifest['c889_policy_ref']
    config['decisions_ref'] = {'sha256': 'different'}
    with pytest.raises(EvidenceError, match='refs differ'):
        aer_provider._native_prefixes(config, 'workspace')
    assert len(seen) == 1


def test_native_declaration_derives_one_base_input_for_multiple_cohorts(tmp_path, monkeypatch):
    from quant_research_signal_runtime import aer_deployed, declarations
    target = pd.DataFrame({'A': [.5, .25]}, index=pd.to_datetime(['2024-01-02', '2024-01-03']))
    calls, captured = [], {}
    native = {key: {'sha256': key} for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    monkeypatch.setattr(aer_deployed, 'load_base', lambda *args, **kwargs: native)
    def prefixes(*args):
        calls.append(args)
        return target, pd.DataFrame()
    monkeypatch.setattr(aer_provider, '_native_prefixes', prefixes)
    def decode(config, workspace):
        captured.update(config)
        return config['cohorts']
    monkeypatch.setattr(declarations, 'signal_cohorts', decode)
    monkeypatch.setattr(aer_provider, 'freeze', lambda *args, **kwargs: {})
    row = {'native_base_ref': {'sha256': 'stream'}, 'base_config': {'execution_codes': ['A', 'B']},
           'view': {'references': {}, 'formats': {}}}
    config = {'scope': {}, 'source_refs': [], 'cohorts': {'first': deepcopy(row), 'second': deepcopy(row)}}
    aer_provider.freeze_declaration(config, workspace=tmp_path, destination=tmp_path/'provider')
    refs = [c['view']['references']['base'] for c in captured['cohorts'].values()]
    assert len(calls) == 1 and refs[0] == refs[1]
    actual = pd.read_parquet(refs[0]['path']).set_index('formation_date')
    pd.testing.assert_frame_equal(actual, target.assign(B=0.).rename_axis('formation_date'), check_exact=True)
    assert all('base' not in c['view']['references'] for c in config['cohorts'].values())
    config['cohorts']['first']['view']['references']['base'] = {'sha256': 'another-base'}
    with pytest.raises(EvidenceError, match='omit view.base'):
        aer_provider.freeze_declaration(config, workspace=tmp_path, destination=tmp_path/'different')


@pytest.mark.parametrize('assembled', [False, True])
def test_native_calendar_retains_verified_official_cohort_edges(tmp_path, assembled):
    from quant_research.adapters.storage import write_json
    raw = tmp_path/'raw.json'
    rows = [{'exchange': 'SSE', 'cal_date': day, 'is_open': opened, 'pretrade_date': ''}
            for day, opened in [('20200102', 1), ('20200103', 1), ('20200104', 0), ('20200106', 1)]]
    write_json(raw, {'endpoint': 'trade_cal', 'fields': ['exchange', 'cal_date', 'is_open', 'pretrade_date'], 'rows': rows})
    selected = raw
    if assembled:
        parent, extension, selected = (tmp_path/name for name in ('parent.json', 'tail.json', 'calendar.json'))
        write_json(parent, {'api_name': 'trade_cal', 'params': {'exchange': 'SSE'},
            'source_ref': aer_provider.reference(raw),
            'rows': [{'date': str(pd.Timestamp(r['cal_date']).date()), 'is_open': r['is_open']} for r in rows[:2]]})
        write_json(extension, {'code': 0, 'data': {
            'fields': ['exchange', 'cal_date', 'is_open', 'pretrade_date'],
            'items': [[r[k] for k in ('exchange', 'cal_date', 'is_open', 'pretrade_date')] for r in rows[2:]]}})
        write_json(selected, {'parent_ref': aer_provider.reference(parent), 'extension_ref': aer_provider.reference(extension),
                             'sessions': ['2020-01-02', '2020-01-03', '2020-01-06']})
    config = {'calendar_ref': aer_provider.reference(selected)}
    result = aer_provider._native_calendar(config, tmp_path, pd.Timestamp('2020-01-03'), pd.Timestamp('2020-01-06'))
    assert result.equals(pd.DatetimeIndex(['2020-01-03', '2020-01-06']))
    if assembled:
        changed = json.loads(selected.read_bytes())
        changed['sessions'].insert(2, '2020-01-04')
        write_json(selected, changed)
        with pytest.raises(EvidenceError, match='sessions differ'):
            aer_provider._native_calendar({'calendar_ref': aer_provider.reference(selected)}, tmp_path,
                                          pd.Timestamp('2020-01-03'), pd.Timestamp('2020-01-06'))


def test_aer_campaign_spec_uses_original_event_definition_for_both_contrasts():
    from quant_research.core.evaluation import CAMPAIGN_GATES, campaign_spec
    criteria = {'minimum_weight_gap': .125, 'minimum_interventions': 12, 'activity_definition': 'event_blocks_v2'}
    spec = {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'aer_descriptive_v1',
            'gate': {'rule': 'aer_event_activity_v1', 'base': 'deployed', 'control': 'control:matched',
                     'criteria': criteria, 'group_contract': None}}
    validated = campaign_spec(spec)
    days = pd.bdate_range('2024-01-02', periods=80)
    candidate = pd.DataFrame({'A': np.repeat([.25, .5, .75, .25], 20)}, index=days)
    zero = candidate*0.
    target_sets = {'candidate': (candidate, {}), 'deployed': (zero, {}), 'control:matched': (candidate.copy(), {})}
    count, gate, _ = CAMPAIGN_GATES[validated['gate']['rule']]
    actual = count(target_sets, days, validated['gate'])
    assert actual == 0
    assert gate(actual, 'descriptive_comparison_v1', item='fixture', rule=validated['gate'])['descriptive_only']
    with pytest.raises(EvidenceError, match='original minimum'):
        gate(actual, None, item='fixture', rule=validated['gate'])
    wrong = deepcopy(spec)
    wrong['gate']['criteria']['activity_definition'] = 'trend_daily_l1'
    with pytest.raises(EvidenceError, match='activity definition'):
        campaign_spec(wrong)


@pytest.mark.parametrize('role', ['candidate', 'base', 'control:matched'])
def test_independent_prepare_cannot_relabel_a_frozen_candidate(tmp_path, role):
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    definition = {'item_id': 'AER-fixture', 'lane': aer_provider.LANE, 'round_number': 1, 'mechanism': 'fixture',
        'hypothesis': 'fixture', 'falsifier': 'wrong output', 'formula': 'fixed fixture formula', 'formula_key': 'fixture',
        'sources': ['fixture'], 'timing': 'one session lag', 'universe': 'fixture', 'comparison': 'fixture Base',
        'historical_delta': 'engineering fixture', 'holding_sessions': 20, 'minimum_effect': .01,
        'max_volatility_increment': 0., 'max_drawdown_increment': 0.}
    window = {'start': '2024-01-02', 'end': '2024-01-31'}
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
        'account_model': 'aer_actual_daily_etf', 'initial_cash': 50000., 'concurrency': 1,
        'budget_basis': 'fixture', 'stop_rule': 'fixture', 'limitations': ['fixture'], 'prepare_seconds': 30,
        'task_seconds': 60, 'process_tree_rss_bytes': 2**30, 'max_rows': 100, 'max_sessions': 30, 'max_definitions': 2}
    packet = {'schema': aer_provider.SCHEMA, 'scope': scope, 'runtime': runtime_identity(), 'environment': environment_identity(),
        'cohorts': {'fixture': {'window': window, 'roles': {'candidate': {'definition': definition}, 'control:matched': {}}}}}
    path = tmp_path/'packet.json'
    path.write_text(json.dumps(packet), encoding='utf8')
    request = {'workspace': str(tmp_path), 'lane': aer_provider.LANE, 'execution': {'initial_cash': 50000.},
        'window': window, 'experiment': {**definition, 'formula': 'a different economic claim'},
        'config': {'packet_ref': aer_provider.reference(path), 'cohort': 'fixture', 'role': role}}
    with pytest.raises(EvidenceError, match='frozen candidate definition'):
        aer_provider.prepare(request)


def supplemental_case(tmp_path):
    evidence = tmp_path/'old-control-no-ready.json'
    evidence.write_text('{"status":"no_source_ready_signal"}', encoding='utf8')
    required = ['candidate', 'control:matched', 'control:core']
    roles = {'early': required, 'later': [*required, 'control:old']}
    scope = {'mandatory': required, 'supplemental': ['control:old'], 'absent': {
        'early': {'control:old': {'reason': 'Original risk history is not ready.',
                                 'evidence_ref': aer_provider.reference(evidence)}}}}
    return roles, scope


def test_supplemental_absence_is_explicit_and_legacy_role_rule_is_unchanged(tmp_path):
    roles, scope = supplemental_case(tmp_path)
    assert aer_provider._cohort_role_scope(roles, scope, tmp_path) == scope
    with pytest.raises(EvidenceError, match='cohorts differ'):
        aer_provider._cohort_role_scope(roles, None, tmp_path)
    assert aer_provider._cohort_role_scope({'a': roles['later'], 'b': roles['later']}, None, tmp_path) is None
    result = aer_provider._cohort_role_scope(roles, scope, tmp_path)
    result['mandatory'].append('changed-copy')
    assert 'changed-copy' not in scope['mandatory']


@pytest.mark.parametrize('case', ['missing_core', 'unknown_role', 'false_absence', 'missing_absence',
    'empty_reason', 'missing_ref', 'unknown_cohort', 'overlap', 'duplicate'])
def test_supplemental_scope_rejects_unexplained_or_required_role_losses(tmp_path, case):
    roles, scope = supplemental_case(tmp_path)
    # Detach the fixture's shared mandatory list before changing actual roles.
    roles = deepcopy(roles)
    if case == 'missing_core': roles['early'].remove('control:core')
    elif case == 'unknown_role': roles['early'].append('control:undeclared')
    elif case == 'false_absence': roles['early'].append('control:old')
    elif case == 'missing_absence': scope['absent'] = {}
    elif case == 'empty_reason': scope['absent']['early']['control:old']['reason'] = ' '
    elif case == 'missing_ref': del scope['absent']['early']['control:old']['evidence_ref']
    elif case == 'unknown_cohort': scope['absent']['unknown'] = scope['absent']['early']
    elif case == 'overlap': scope['supplemental'].append('control:core')
    elif case == 'duplicate': scope['mandatory'].append('candidate')
    with pytest.raises(EvidenceError):
        aer_provider._cohort_role_scope(roles, scope, tmp_path)


def test_supplemental_absence_evidence_is_verified_before_freeze(tmp_path, monkeypatch):
    roles, scope = supplemental_case(tmp_path)
    config = {'role_scope': scope, 'cohorts': {name: {'specifications': dict.fromkeys(names)}
                                             for name, names in roles.items()}}
    Path(scope['absent']['early']['control:old']['evidence_ref']['path']).write_text('changed')
    with pytest.raises(EvidenceError):
        aer_provider.freeze_declaration(config, workspace=tmp_path, destination=tmp_path/'provider')
    assert not (tmp_path/'provider').exists()


def test_supplemental_scope_survives_public_declaration_and_primary_control_is_required(tmp_path, monkeypatch):
    from quant_research_signal_runtime import declarations, role_batch
    roles, scope = supplemental_case(tmp_path)
    definition = {'item_id': 'AER-scope-fixture', 'lane': aer_provider.LANE}
    cohorts = {name: {'specifications': {r: {'definition': definition} for r in names}}
               for name, names in roles.items()}
    config = {'cohorts': cohorts, 'scope': {}, 'source_refs': [], 'role_scope': scope}
    monkeypatch.setattr(declarations, 'signal_cohorts', lambda c, workspace: c['cohorts'])
    def freeze(values, **kwargs):
        assert kwargs['role_scope'] == scope
        return {name: dict.fromkeys([*row['specifications'], 'base'], 'fixture-binding')
                for name, row in values.items()}
    monkeypatch.setattr(aer_provider, 'freeze', freeze)
    result = aer_provider.freeze_declaration(config, workspace=tmp_path, destination=tmp_path/'provider')
    assert result['role_scope'] == scope
    assert 'control:old' not in result['providers']['early']
    assert 'control:old' in result['providers']['later']
    evaluation = {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'aer_descriptive_v1',
        'gate': {'rule': 'aer_event_activity_v1', 'base': 'deployed', 'control': 'control:matched',
                 'criteria': {'activity_definition': 'event_blocks_v2', 'minimum_interventions': 12,
                              'minimum_weight_gap': .01},
                 'group_contract': None}}
    declaration = {'schema': role_batch.SCHEMA, 'output_root': 'output', 'account_cache': 'cache',
        'items': {definition['item_id']: {'definition': definition, 'provider_module': aer_provider.__name__,
            'provider_input': config, 'evaluation_spec': evaluation, 'feasibility_ref': {'fixture': True}}}}
    role_batch.validate(declaration)
    scope['mandatory'].remove('control:matched')
    scope['supplemental'].append('control:matched')
    with pytest.raises(EvidenceError, match='primary activity control'):
        role_batch.validate(declaration)


def engineering_entry():
    import importlib.util
    path = Path(__file__).parent/'engineering'/'aer_readiness.py'
    spec = importlib.util.spec_from_file_location('aer_representative_engineering_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_engineering_representative_cannot_write_to_the_source_workspace(tmp_path):
    entry = engineering_entry()
    output = entry.ROOT/'artifacts'/'forbidden-representative-output'
    with pytest.raises(ValueError):
        entry.representative_only(output, tmp_path/'never-read.json')
    assert not output.exists()


@pytest.mark.parametrize('mismatch', ['window', 'capital', 'positions'])
def test_engineering_representative_rejects_changed_account_boundaries_before_freezing(tmp_path, monkeypatch, mismatch):
    entry = engineering_entry()
    monkeypatch.setattr(entry, 'ENGINEERING_ROOT', tmp_path)
    window = {'start': '2025-01-02', 'end': '2025-12-31'}
    declaration = {'cohorts': {'year': {'window': window}}}
    request = {'mandate': {'purpose': 'engineering_fixture'}, 'lane': aer_provider.LANE, 'window': dict(window),
               'execution': {'initial_cash': 50000., 'initial_positions': {}}}
    reference = {'reference_account': {'identity': {'account_window': window, 'initial_cash': 50000.}}}
    if mismatch == 'window': request['window']['end'] = '2025-12-30'
    elif mismatch == 'capital': request['execution']['initial_cash'] = 100000.
    else: request['execution']['initial_positions'] = {'fixture': 100}
    inputs = {'cohort': 'year'}
    for name, value in [('declaration', declaration), ('request', request), ('reference', reference)]:
        path = tmp_path/(name+'.json')
        path.write_text(json.dumps(value), encoding='utf8')
        inputs[name+'_ref'] = aer_provider.reference(path)
    source = tmp_path/'input.json'
    source.write_text(json.dumps(inputs), encoding='utf8')
    output = tmp_path/'must-not-freeze'
    with pytest.raises(EvidenceError, match='cohort, capital or empty start'):
        entry.representative_only(output, source)
    assert not output.exists()
