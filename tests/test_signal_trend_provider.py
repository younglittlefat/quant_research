"""Trend pilot provider: frozen single-arm signal roles replayed by the src trend engine.

The historical bridge tools/trend_provider.py with tools/trend_account.py is the oracle: the
same targets give the same tables and audit, and the native Base reads its saved tables.
"""
import ast
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import EvidenceError, Experiment, canonical_hash
from quant_research.markets import trend_account
from quant_research_signal_runtime import adapter, trend_provider
from quant_research_signals import trend
from quant_research_signals.model import SignalSpec

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = ['AAA.SH', 'BBB.SZ', 'CCC.SH', 'DDD.SZ', 'EEE.SZ']
CASH = 100_000.
DEFINITION = {'item_id': 'fixture', 'lane': 'trend_following', 'round_number': 1, 'mechanism': 'fixture only',
              'hypothesis': 'fixture only', 'falsifier': 'fixture only',
              'formula': 'close versus transaction-weighted price', 'formula_key': 'fixture:close_vwap',
              'sources': ('synthetic quotes',), 'timing': 'T close to next raw open', 'universe': 'five synthetic ETFs',
              'comparison': 'same inputs', 'historical_delta': 'none', 'holding_sessions': 20, 'minimum_effect': .01,
              'max_volatility_increment': .02, 'max_drawdown_increment': .02}
CLOCK = {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1 09:30'}
FORMATS = {'admission': {'format': 'json'}, 'runtime': {'format': 'json'}, 'quotes': {'format': 'parquet'},
           'events': {'format': 'json'}, 'calendar': {'format': 'json'}, 'event_proofs': {'format': 'json'}}


def ref(path):
    return trend_provider.reference(path)


def write(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')
    return ref(path)


def market(seed=3, days=230, sessions=110):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2023-01-02', periods=days)
    rows = []
    for code in SYMBOLS:
        close = 10*np.exp(np.cumsum(rng.normal(.0004, .015, days)))
        for i, day in enumerate(dates):
            pre = close[i-1] if i else close[0]
            open_ = pre*(1+rng.normal(0, .006))
            volume = float(rng.integers(5, 40)*1e5)
            rows.append({'trade_date': day, 'ts_code': code, 'open': open_, 'close': close[i],
                         'high': max(open_, close[i])*1.01, 'low': min(open_, close[i])*.99, 'pre_close': pre,
                         'volume_shares': volume, 'amount_cny': volume*(open_+close[i])/2, 'adjusted_close': close[i],
                         'valuation_only': False, 'up_limit': pre*1.1, 'down_limit': pre*.9, 'source_admitted': True})
    quotes = pd.DataFrame(rows)
    window = dates[-sessions:].strftime('%Y-%m-%d').tolist()
    events = [{'symbol': 'BBB.SZ', 'kind': 'cash_dividend', 'record_date': window[30], 'ex_date': window[31],
               'pay_date': window[35], 'cash_per_share': .12},
              {'symbol': 'CCC.SH', 'kind': 'split', 'ex_date': window[60], 'share_ratio': '2', 'rounding': 'exact_integer'}]
    return quotes, events, window


def base_tables(quotes, events, window, root, prefix='base'):
    """Genuine engine accounts standing in for the admitted stateful native Base."""
    def decide(day, portfolio):
        weights = {'AAA.SH': .3, 'DDD.SZ': .3}
        orders = []
        if window.index(day) % 20 == 0:
            closes = quotes[quotes.trade_date == pd.Timestamp(day)].set_index('ts_code').close
            for symbol in sorted(set(weights) | set(portfolio['holdings'])):
                old = portfolio['holdings'].get(symbol, {}).get('shares', 0)
                wanted = int(weights.get(symbol, 0.)*portfolio['total_value']/closes[symbol]//100)*100
                if wanted != old:
                    orders.append({'symbol': symbol, 'action': 'buy' if wanted > old else 'sell', 'shares': abs(wanted-old)})
        return {'orders': orders, 'target_portfolio': {'target_positions': {s: {'target_weight': w} for s, w in weights.items()}}}
    accounts = {}
    for variant, (cost, delay) in trend_provider.VARIANTS.items():
        tables, _ = trend_account.replay(quotes, events, window, decide, cost=cost, delay=delay, initial_cash=CASH)
        folder = root/(prefix+'-'+variant)
        folder.mkdir()
        accounts[variant] = {}
        for name in trend_provider.BASE_TABLES:
            tables[name].to_parquet(folder/(name+'.parquet'))
            accounts[variant][name] = ref(folder/(name+'.parquet'))
    return accounts


@pytest.fixture
def admitted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    quotes, events, window = market()
    quotes.to_parquet(tmp_path/'quotes.parquet')
    sources = {'quotes': ref(tmp_path/'quotes.parquet'), 'events': write(tmp_path/'events.json', events),
               'calendar': write(tmp_path/'calendar.json', {'sessions': window}),
               'event_proofs': write(tmp_path/'proofs.json', {})}
    runtime = write(tmp_path/'runtime.json', {'dates': window, 'sources': sources})
    tools_engine = ref(ROOT/'tools/trend_account.py')
    gate = write(tmp_path/'admission.json', {'status': 'passed', 'source_gate_before_candidate_design': True,
                                              'initial_cash': CASH, 'ready_symbols': SYMBOLS, 'runtime_ref': runtime,
                                              'account_code_refs': [tools_engine]})
    view = adapter.read_inputs({'admission': gate, 'runtime': runtime, **sources}, FORMATS, ('synthetic fixture',))
    bound = adapter.specification_identity(view)
    scope_window = {'start': window[0], 'end': window[-1]}
    preparation = {'symbols': SYMBOLS, 'assets': SYMBOLS, 'window': scope_window, 'initial_cash': CASH, 'features': ()}

    def spec(mechanism, arm, **parameters):
        return SignalSpec(DEFINITION, mechanism, {'arm': arm, 'policy_config_sha256': 'fixture-'+arm,
                                                  'source_gate_sha256': gate['sha256'], **parameters},
                          clock=CLOCK, roles=(arm,), limitations=('synthetic fixture',), **bound,
                          preparation=adapter.prepare_trend_inputs, preparation_parameters=preparation)
    specs = {'candidate': spec(trend.close_vwap, 'trend'),
             'reverse': spec(trend.close_vwap, 'reverse'),
             'no_trend': spec(trend.close_vwap, 'no_trend'),
             'parent': spec(trend.absolute_momentum, 'trend')}
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': 'trend_following', 'capability': 'weights',
             'account_model': 'trend_etf_cash', 'initial_cash': CASH, 'concurrency': 2, 'budget_basis': 'fixture',
             'stop_rule': 'fixture', 'limitations': ['synthetic fixture'], 'prepare_seconds': 120,
             'process_tree_rss_bytes': 4*2**30, 'max_rows': 10_000, 'max_sessions': 500, 'max_definitions': 10}
    base = base_tables(quotes, events, window, tmp_path)
    providers = trend_provider.freeze({'whole': {'view': view, 'specs': specs, 'base_accounts': base}}, scope=scope,
                                      destination=tmp_path/'frozen', source_refs=[gate])['whole']
    request = {'lane': 'trend_following', 'window': scope_window, 'execution': {'initial_cash': CASH},
               'constraints': {'assets': SYMBOLS}, 'mandate': {'purpose': 'engineering_fixture'},
               'workspace': str(tmp_path)}
    return {'root': tmp_path, 'providers': providers, 'request': request, 'gate': gate, 'tools_engine': tools_engine,
            'quotes': quotes, 'events': events, 'window': window, 'sources': sources,
            'base': base, 'specs': specs, 'view': view, 'scope': scope}


def prepare(fixture, role):
    provider = fixture['providers'][role]
    return trend_provider.prepare({**fixture['request'], 'config': provider['config']})


def bridge():
    import importlib.util
    spec = importlib.util.spec_from_file_location('tools_trend_provider_oracle', ROOT/'tools/trend_provider.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bridge_request(fixture, **config):
    return {**fixture['request'], 'config': {'admission_ref': fixture['gate'], 'account_code_ref': fixture['tools_engine'],
                                             **config}}


def same(new, old):
    assert set(new) == set(old)
    for name in old:
        pd.testing.assert_frame_equal(new[name], old[name], check_exact=True)


@pytest.mark.parametrize('cost,delay', list(trend_provider.VARIANTS.values()))
@pytest.mark.parametrize('role', ['candidate', 'reverse', 'no_trend', 'parent'])
def test_weights_role_replays_exactly_as_the_tools_bridge(admitted, role, cost, delay):
    new = prepare(admitted, role)
    assert new['targets'].to_numpy().sum() > 0 or role == 'parent'
    old = bridge().assemble(bridge_request(admitted, mode='weights'), new['targets'], new['details']['decisions'])
    new_tables, new_audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                                  withdrawal=False, account_id='fixture')
    old_tables, old_audit = old['adapter'].replay(old['targets'], old['details'], cost=cost, delay=delay,
                                                  withdrawal=False, account_id='fixture')
    same(new_tables, old_tables)
    assert new_audit == old_audit and new_audit['status'] == 'passed'
    assert new['adapter'].sources == old['adapter'].sources
    assert new['adapter'].preflight(new['targets'], new['details']) == old['adapter'].preflight(old['targets'], old['details'])


def test_replay_audits_each_account_once(admitted, monkeypatch):
    new = prepare(admitted, 'candidate')
    calls = []
    original = trend_account.audit
    monkeypatch.setattr(trend_account, 'audit', lambda *a, **k: calls.append(1) or original(*a, **k))
    new['adapter'].replay(new['targets'], new['details'], cost=1., delay=1, withdrawal=False, account_id='fixture')
    assert len(calls) == 1


@pytest.mark.parametrize('cost,delay', list(trend_provider.VARIANTS.values()))
def test_native_base_reads_and_audits_the_admitted_saved_tables(admitted, cost, delay):
    new = prepare(admitted, 'base')
    variant = next(name for name, value in trend_provider.VARIANTS.items() if value == (cost, delay))
    old = bridge().assemble(bridge_request(admitted, mode='native', base_accounts=admitted['base']))
    new_tables, new_audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                                  withdrawal=False, account_id='fixture')
    old_tables, old_audit = old['adapter'].replay(old['targets'], old['details'], cost=cost, delay=delay,
                                                  withdrawal=False, account_id='fixture')
    same(new_tables, old_tables)
    assert new_audit == old_audit and new_audit['status'] == 'passed'
    assert new['targets'].columns.empty and new['details']['decision_mode'] == 'stateful_native'
    for name, table in new_tables.items():
        pd.testing.assert_frame_equal(table, pd.read_parquet(admitted['base'][variant][name]['path']), check_exact=True)
    candidate = prepare(admitted, 'candidate')
    assert new['adapter'].sources == candidate['adapter'].sources and new['adapter'].session.keys() == candidate['adapter'].session.keys()


def test_preflight_rejects_unquoted_or_unadmitted_targets(admitted):
    new = prepare(admitted, 'candidate')
    targets = new['targets'].copy()
    targets.iloc[5, 0] = .1
    adapter_ = new['adapter']
    adapter_.quotes = adapter_.quotes[~((adapter_.quotes.trade_date == targets.index[5]) &
                                        (adapter_.quotes.ts_code == targets.columns[0]))]
    with pytest.raises(EvidenceError, match='lacks actual formation price'):
        adapter_.preflight(targets, new['details'])
    with pytest.raises(EvidenceError, match='leave admitted scope'):
        adapter_.preflight(targets.assign(ZZZ=0.), new['details'])


def test_research_purpose_needs_this_providers_base_and_engine_admission(admitted):
    provider = admitted['providers']['candidate']
    mandate = {'purpose': 'research', 'target': 'deployed',
               'benchmarks': {'deployed': {'function': 'prepare', 'entrypoint': ref(ROOT/'tools/trend_provider.py'),
                                           'config': {'mode': 'native'}}}}
    request = {**admitted['request'], 'config': provider['config'], 'mandate': mandate}
    with pytest.raises(EvidenceError, match='legacy tools cannot execute'):
        trend_provider.prepare(request)
    mandate['benchmarks']['deployed'] = admitted['providers']['base']
    with pytest.raises(EvidenceError, match='requires the deployed Source85 Base binding'):
        trend_provider.prepare(request)


def test_freeze_refuses_other_preparations_and_incomplete_base(admitted):
    specs = dict(admitted['specs'])
    from dataclasses import replace
    from quant_research_signals import preparation
    specs['candidate'] = replace(specs['candidate'], preparation=preparation.trend_prices,
                                 preparation_parameters={'symbols': SYMBOLS})
    with pytest.raises(EvidenceError, match='admitted trend preparation'):
        trend_provider.freeze({'whole': {'view': admitted['view'], 'specs': specs, 'base_accounts': admitted['base']}},
                              scope=admitted['scope'], destination=admitted['root']/'x', source_refs=[admitted['gate']])
    base = {variant: dict(tables) for variant, tables in admitted['base'].items()}
    base['delay'].pop('fills')
    with pytest.raises(EvidenceError, match='all saved variant tables'):
        trend_provider.freeze({'whole': {'view': admitted['view'], 'specs': admitted['specs'], 'base_accounts': base}},
                              scope=admitted['scope'], destination=admitted['root']/'y', source_refs=[admitted['gate']])


def test_frozen_provider_changes_are_refused(admitted):
    provider = admitted['providers']['candidate']
    packet = Path(provider['config']['packet_ref']['path'])
    body = json.loads(packet.read_bytes())
    body['cohorts']['whole']['roles']['candidate']['parameters']['arm'] = 'reverse'
    packet.write_text(json.dumps(body), encoding='utf-8')
    with pytest.raises(EvidenceError, match='missing or changed'):
        prepare(admitted, 'candidate')


def test_provider_never_loads_tools_code():
    source = (ROOT/'src/quant_research_signal_runtime/trend_provider.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert all(name.split('.')[0] in {'dataclasses', 'json', 'math', 'pathlib', 'shutil', 'sys', 'time', 'numpy',
                                      'pandas', 'quant_research', 'quant_research_signal_runtime',
                                      'quant_research_signals'} for name in imported), imported
    calls = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not calls & {'exec', 'eval', 'compile', '__import__'}
    assert 'tools' not in {part for name in imported for part in name.split('.')} and 'importlib' not in source


def source85_fixture(fixture, monkeypatch):
    """Small real reference graph with the deployed native-fallback routing structure."""
    from quant_research_signal_runtime import trend_base
    root = fixture['root']
    code = root/'old-provider.py'
    code.write_text('raise AssertionError("old code must never execute")', encoding='utf8')
    code_ref = ref(code)
    for name in ('SOURCE85', 'SOURCE83', 'SOURCE_ROUTER', 'GAP', 'INTRADAY', 'DISPATCH'):
        monkeypatch.setattr(trend_base, name, code_ref['sha256'])

    def provider(config):
        return {'entrypoint': code_ref, 'function': 'prepare', 'config': config, 'dependencies': []}

    window = fixture['request']['window']
    protocol = write(root/'base-protocol.json', {'rule': 'fixture native account'})
    catalog = write(root/'catalog.json', {'cohorts': {'whole': {'window': window,
        'admission_ref': fixture['gate'], 'base_accounts': fixture['base']}},
        'account_code_ref': fixture['tools_engine'], 'base_protocol_ref': protocol})
    gap = write(root/'gap.json', provider({'proposal_ref': write(root/'gap-proposal.json', {
        'original_catalog_ref': catalog, 'original_experiment': {**DEFINITION, 'formula': 'another mechanism'}})}))
    intraday = write(root/'intraday.json', provider({'proposal_ref': write(root/'intraday-proposal.json', {
        'candidate_ids': {}})}))
    fallback = write(root/'fallback.json', provider({'native': {'catalog_ref': catalog},
        'imported_design_hashes': {}, 'legacy_design_hashes': {}}))
    source = provider({'gap_provider_ref': gap, 'c292_provider_ref': intraday, 'fallback_provider_ref': fallback})
    baseline = write(root/'baseline.json', {'original_deployed_provider': source})
    jobs = write(root/'jobs.json', {'jobs': [{'candidate_id': 'unrelated', 'window': window} for _ in range(6)]})
    previous = write(root/'previous.json', provider({'source83_binding_ref': baseline, 'selected_jobs_ref': jobs}))
    annual = write(root/'annual.json', {'candidate_id': 'unrelated', 'job': {'window': window}})
    return provider({'annual_record_ref': annual, 'old_provider_ref': previous})


def test_deployed_source85_freezes_route_and_reaudits_each_saved_book(admitted, monkeypatch):
    from quant_research_signal_runtime import trend_base
    deployed = source85_fixture(admitted, monkeypatch)
    frozen = trend_provider.freeze({'whole': {'view': admitted['view'], 'specs': admitted['specs'],
        'base_accounts': admitted['base']}}, scope=admitted['scope'], destination=admitted['root']/'deployed-frozen',
        source_refs=[admitted['gate']], deployed_base=deployed)['whole']
    request = {**admitted['request'], 'experiment': DEFINITION, 'config': frozen['base']['config']}
    new = trend_provider.prepare(request)
    assert new['source85_route']['route'] == 'native'
    explicit_defaults = trend_provider.prepare({**request, 'experiment': Experiment(**DEFINITION).to_dict()})
    assert explicit_defaults['source85_route'] == new['source85_route']
    assert new['source85_route']['experiment_sha256'] == canonical_hash(DEFINITION)
    pd.testing.assert_frame_equal(explicit_defaults['details']['receipt'], new['details']['receipt'], check_exact=True)
    assert new['details']['receipt'].source_qualified.eq(1).all()
    assert 'base_protocol_sha256' in new['details']['receipt']
    for variant, (cost, delay) in trend_provider.VARIANTS.items():
        tables, audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                             withdrawal=False, account_id='source85-fixture')
        for name, frame in tables.items():
            pd.testing.assert_frame_equal(frame, pd.read_parquet(admitted['base'][variant][name]['path']), check_exact=True)
        assert audit['status'] == 'passed'
    with pytest.raises(EvidenceError, match='economic definition differs'):
        trend_provider.prepare({**request, 'experiment': {**DEFINITION, 'hypothesis': 'changed after freeze'}})
    with pytest.raises(EvidenceError, match='no unique admitted cohort'):
        trend_base.resolve(deployed, DEFINITION, {**request['window'], 'end': '2024-01-01'}, admitted['root'])
    assert 'quant_research_signal_runtime.trend_base' in frozen['base']['dependency_modules']


def test_only_deployed_native_base_shares_across_candidate_associations(admitted, monkeypatch):
    from quant_research_signal_runtime import trend_base
    source = source85_fixture(admitted, monkeypatch)
    legacy = trend_base.resolve(source, DEFINITION, admitted['request']['window'], admitted['root'])
    native = {**legacy, 'schema': 'trend_deployed_base_v1', 'route': 'native_deployed'}

    def prepare(binding):
        return trend_base.prepare(binding, admitted['scope'], admitted['root'], account_type=trend_provider.SignalTrend)

    def route(binding):
        return prepare(binding)['adapter'].sources['source85_route']

    other = {**native, 'experiment_sha256': canonical_hash({'different': 'candidate'})}
    assert prepare(native)['source85_route'] != prepare(other)['source85_route']
    assert route(native) == route(other)
    assert route(native) != route({**native, 'catalog_ref': {**native['catalog_ref'], 'sha256': 'revised'}})
    assert route(legacy) != route({**legacy, 'experiment_sha256': other['experiment_sha256']})


@pytest.mark.parametrize('role', ['candidate', 'base'])
def test_direct_prepare_refuses_a_different_economic_definition(admitted, role):
    request = {**admitted['request'], 'config': admitted['providers'][role]['config'],
               'experiment': {**DEFINITION, 'hypothesis': 'changed after freeze'}}
    with pytest.raises(EvidenceError, match='economic definition differs'):
        trend_provider.prepare(request)


@pytest.mark.parametrize('explicit_frozen_defaults', [False, True])
def test_prepare_normalizes_default_fields_and_refuses_changed_clocks(admitted, explicit_frozen_defaults):
    from dataclasses import replace
    explicit = Experiment(**DEFINITION).to_dict()
    providers = admitted['providers']
    if explicit_frozen_defaults:
        specs = {role: replace(spec, definition=explicit) for role, spec in admitted['specs'].items()}
        providers = trend_provider.freeze({'whole': {'view': admitted['view'], 'specs': specs,
            'base_accounts': admitted['base']}}, scope=admitted['scope'], destination=admitted['root']/'explicit-defaults',
            source_refs=[admitted['gate']])['whole']
    for role in ('candidate', 'base'):
        request = {**admitted['request'], 'config': providers[role]['config']}
        omitted = trend_provider.prepare({**request, 'experiment': DEFINITION})
        declared = trend_provider.prepare({**request, 'experiment': explicit})
        pd.testing.assert_frame_equal(omitted['targets'], declared['targets'], check_exact=True)
        pd.testing.assert_frame_equal(omitted['details']['receipt'], declared['details']['receipt'], check_exact=True)
        assert pd.DatetimeIndex(omitted['details']['decisions']).equals(declared['details']['decisions'])
        for key, value in (('decision_time', '15:00'), ('execution_time', '10:00'), ('timezone', 'UTC')):
            with pytest.raises(EvidenceError, match='economic definition differs'):
                trend_provider.prepare({**request, 'experiment': {**explicit, key: value}})


def test_campaign_keeps_role_provenance_and_refuses_changed_execution_quotes(admitted, monkeypatch):
    from quant_research.continuity import provider_campaign
    from quant_research.continuity.execution import execution_sources
    providers = {'candidate': admitted['providers']['candidate'], 'deployed': admitted['providers']['base'],
                 'control:parent': admitted['providers']['parent']}
    request = {**admitted['request'], 'experiment': admitted['specs']['candidate'].definition,
        'execution': {'initial_cash': CASH, 'cost_multiple': 1.,
        'stress_cost_multiple': 2., 'delay_sessions': 1, 'stress_delay_sessions': 2},
        'constraints': {'assets': SYMBOLS, 'max_gross': 1.},
        'mandate': {'purpose': 'engineering_fixture', 'target': 'deployed', 'benchmarks': {'deployed': providers['deployed']}}}
    declared = {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'benchmark_trial_v1',
                'gate': {'rule': 'target_difference_gate_v1', 'pair': ['candidate', 'control:parent'],
                         'minimum': 0, 'above': 1e-8, 'level': 'per_cohort', 'on_shortfall': 'stop'}}
    original = provider_campaign.prepare
    change_quote = False

    def prepared(provider, req, workspace, *, role=None):
        value = original(provider, req, workspace, role=role)
        if role == 'deployed':
            account = value['adapter']
            account.sources['signal_provenance'] = 'fixture deployed route'
            if change_quote:
                account.sources['quotes'] = 'changed execution quotes'
                account.execution_sources['quotes'] = 'changed execution quotes'
        return value

    monkeypatch.setattr(provider_campaign, 'prepare', prepared)
    campaign = provider_campaign.ProviderCampaign(providers, request, admitted['root'],
                                                  evaluation_spec=declared, trial_kind='exploration')
    assert campaign.role_source_identities['deployed']['signal_provenance'] == 'fixture deployed route'
    assert execution_sources(campaign.role_adapters['candidate']) == execution_sources(campaign.role_adapters['deployed'])
    change_quote = True
    with pytest.raises(EvidenceError, match='different execution sources'):
        provider_campaign.ProviderCampaign(providers, request, admitted['root'],
                                           evaluation_spec=declared, trial_kind='exploration')


@pytest.mark.parametrize('module', ['trend_base', 'trend_qualification'])
def test_deployed_base_and_qualification_have_no_legacy_execution(module):
    source = (ROOT/'src/quant_research_signal_runtime'/f'{module}.py').read_text(encoding='utf8')
    tree = ast.parse(source)
    imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    imports += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
    assert all('tools' not in name.split('.') and not name.startswith(('importlib', 'subprocess')) for name in imports)
    calls = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not calls.intersection({'exec', 'eval', 'compile', '__import__'})


def _mechanism_runs(call):
    """Count executions of the shared round 61 lifecycle while ``call`` runs."""
    runs = []

    def profile(frame, event, arg):
        if event == 'call' and frame.f_code is trend.session_selection.__code__:
            runs.append(1)
    sys.setprofile(profile)
    try:
        result = call()
    finally:
        sys.setprofile(None)
    return result, len(runs)


def test_build_signal_once_reuses_only_an_identical_verified_computation(admitted):
    adapter._ONCE.clear()
    spec, view = admitted['specs']['candidate'], admitted['view']
    first, runs = _mechanism_runs(lambda: adapter.build_signal_once(spec, view))
    assert runs == 1
    reference = adapter.build_signal(spec, view)
    pd.testing.assert_frame_equal(first.targets['trend'], reference.targets['trend'], check_exact=True)
    first.targets['trend'].iloc[:, :] = 9.  # a caller's mutation never reaches the reused bundle
    second, runs = _mechanism_runs(lambda: adapter.build_signal_once(spec, view))
    assert runs == 0
    pd.testing.assert_frame_equal(second.targets['trend'], reference.targets['trend'], check_exact=True)
    pd.testing.assert_frame_equal(second.receipts['trend'], reference.receipts['trend'], check_exact=True)
    pd.testing.assert_frame_equal(second.details['trend']['formation_trace'], reference.details['trend']['formation_trace'],
                                  check_exact=True)
    assert pd.DatetimeIndex(second.decisions).equals(reference.decisions) and second.identity == reference.identity
    _, runs = _mechanism_runs(lambda: adapter.build_signal_once(admitted['specs']['reverse'], view))
    assert runs == 1  # another declaration is another computation


def test_build_signal_once_still_refuses_changed_inputs(admitted):
    adapter._ONCE.clear()
    spec, view = admitted['specs']['candidate'], admitted['view']
    adapter.build_signal_once(spec, view)
    view.values['quotes'].loc[view.values['quotes'].index[3], 'close'] *= 1.01
    with pytest.raises(Exception, match='prepared input changed'):
        adapter.build_signal_once(spec, view)


def test_evaluate_preparation_reuses_the_compute_signal_in_the_same_process(admitted):
    adapter._ONCE.clear()
    first, runs = _mechanism_runs(lambda: prepare(admitted, 'candidate'))
    assert runs == 3  # cold preparation also builds reverse and no_trend with the shared input
    second, runs = _mechanism_runs(lambda: prepare(admitted, 'candidate'))
    assert runs == 0
    pd.testing.assert_frame_equal(first['targets'], second['targets'], check_exact=True)
    pd.testing.assert_frame_equal(first['details']['receipt'], second['details']['receipt'], check_exact=True)
    assert first['signal_identity'] == second['signal_identity']


def second_cohort(fixture, start=50):
    """A later independent cash-start cohort on the same admitted quotes, with its own sessions and Base."""
    root, window = fixture['root'], fixture['window'][start:]
    runtime = write(root/'runtime-late.json', {'dates': window, 'sources': fixture['sources']})
    gate = write(root/'admission-late.json', {'status': 'passed', 'source_gate_before_candidate_design': True,
                                              'initial_cash': CASH, 'ready_symbols': SYMBOLS, 'runtime_ref': runtime,
                                              'account_code_refs': [fixture['tools_engine']]})
    view = adapter.read_inputs({'admission': gate, 'runtime': runtime, **fixture['sources']}, FORMATS, ('synthetic fixture',))
    bound = adapter.specification_identity(view)
    scope_window = {'start': window[0], 'end': window[-1]}
    preparation = {'symbols': SYMBOLS, 'assets': SYMBOLS, 'window': scope_window, 'initial_cash': CASH, 'features': ()}
    specs = {role: SignalSpec(DEFINITION, spec.mechanism, {**spec.parameters, 'source_gate_sha256': gate['sha256']},
                              clock=CLOCK, roles=spec.roles, limitations=('synthetic fixture',), **bound,
                              preparation=adapter.prepare_trend_inputs, preparation_parameters=preparation)
             for role, spec in fixture['specs'].items()}
    base = base_tables(fixture['quotes'], fixture['events'], window, root, prefix='late')
    return {'view': view, 'specs': specs, 'base_accounts': base, 'gate': gate, 'window': scope_window}


def test_one_provider_serves_every_frozen_cohort_by_its_window(admitted):
    late = second_cohort(admitted)
    providers = trend_provider.freeze(
        {'whole': {'view': admitted['view'], 'specs': admitted['specs'], 'base_accounts': admitted['base']},
         'late': {key: late[key] for key in ('view', 'specs', 'base_accounts')}},
        scope=admitted['scope'], destination=admitted['root']/'frozen-two', source_refs=[admitted['gate']])
    for name, window, gate in (('whole', admitted['request']['window'], admitted['gate']), ('late', late['window'], late['gate'])):
        request = {**admitted['request'], 'window': window}
        new = trend_provider.prepare({**request, 'config': providers[name]['candidate']['config']})
        assert new['adapter'].cohort == name and str(new['sessions'][0].date()) == window['start']
        assert new['adapter'].account_window == window
        assert pd.DatetimeIndex(new['details']['decisions'])[0] == new['sessions'][0], 'each cohort forms from its own start'
        old = bridge().assemble({**request, 'config': {'admission_ref': gate, 'account_code_ref': admitted['tools_engine'],
                                                       'mode': 'weights'}},
                                new['targets'], new['details']['decisions'])
        for cost, delay in trend_provider.VARIANTS.values():
            new_tables, new_audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                                          withdrawal=False, account_id='fixture')
            old_tables, old_audit = old['adapter'].replay(old['targets'], old['details'], cost=cost, delay=delay,
                                                          withdrawal=False, account_id='fixture')
            same(new_tables, old_tables)
            assert new_audit == old_audit
        base = trend_provider.prepare({**request, 'config': providers[name]['base']['config']})
        tables, audit = base['adapter'].replay(base['targets'], base['details'], cost=1., delay=1, withdrawal=False,
                                               account_id='fixture')
        expected = (admitted['base'] if name == 'whole' else late['base_accounts'])['normal']
        for table, frame in tables.items():
            pd.testing.assert_frame_equal(frame, pd.read_parquet(expected[table]['path']), check_exact=True)
        assert audit['status'] == 'passed' and base['adapter'].source_gate == gate['sha256']
    with pytest.raises(EvidenceError, match='differs from the frozen cohort window'):
        trend_provider.prepare({**admitted['request'], 'window': {'start': admitted['window'][10], 'end': admitted['window'][-1]},
                                'config': providers['whole']['candidate']['config']})
    with pytest.raises(EvidenceError, match='differs from the frozen cohort window'):
        trend_provider.prepare({**admitted['request'], 'config': providers['late']['candidate']['config']})
    with pytest.raises(EvidenceError, match='cohort absent'):
        trend_provider.prepare({**admitted['request'], 'config': {**providers['whole']['candidate']['config'],
                                                                  'cohort': None}})


def test_each_cohort_provider_depends_only_on_what_its_cohort_reads(admitted):
    late = second_cohort(admitted)
    providers = trend_provider.freeze(
        {'whole': {'view': admitted['view'], 'specs': admitted['specs'], 'base_accounts': admitted['base']},
         'late': {key: late[key] for key in ('view', 'specs', 'base_accounts')}},
        scope=admitted['scope'], destination=admitted['root']/'frozen-scoped', source_refs=[admitted['gate'], late['gate']])

    def paths(refs):
        return {ref['path'] for ref in refs}
    reads = {'whole': paths(admitted['view'].references.values()), 'late': paths(late['view'].references.values())}
    bases = {'whole': paths(ref for tables in admitted['base'].values() for ref in tables.values()),
             'late': paths(ref for tables in late['base_accounts'].values() for ref in tables.values())}
    for name, other in (('whole', 'late'), ('late', 'whole')):
        assert set(providers[name]) == {'candidate', 'reverse', 'no_trend', 'parent', 'base'}
        for role, provider in providers[name].items():
            assert provider['config']['cohort'] == name
            dependencies = paths(provider['dependencies'])
            assert reads[name] <= dependencies and not (reads[other]-reads[name]) & dependencies
            assert (bases[name] <= dependencies) == (role == 'base') and not bases[other] & dependencies
    # Another cohort's changed admission stops that cohort only.
    Path(late['gate']['path']).write_text('{"changed": true}\n', encoding='utf8')
    whole = trend_provider.prepare({**admitted['request'], 'config': providers['whole']['candidate']['config']})
    assert whole['adapter'].cohort == 'whole'
    with pytest.raises(EvidenceError):
        trend_provider.prepare({**admitted['request'], 'window': late['window'],
                                'config': providers['late']['candidate']['config']})


def test_cohorts_must_share_roles_and_have_distinct_windows(admitted):
    late = second_cohort(admitted)
    whole = {'view': admitted['view'], 'specs': admitted['specs'], 'base_accounts': admitted['base']}
    fewer = {**{key: late[key] for key in ('view', 'base_accounts')},
             'specs': {role: spec for role, spec in late['specs'].items() if role != 'parent'}}
    with pytest.raises(EvidenceError, match='same trend roles'):
        trend_provider.freeze({'whole': whole, 'late': fewer}, scope=admitted['scope'],
                              destination=admitted['root']/'fewer', source_refs=[admitted['gate']])
    with pytest.raises(EvidenceError, match='distinct'):
        trend_provider.freeze({'whole': whole, 'again': whole}, scope=admitted['scope'],
                              destination=admitted['root']/'again', source_refs=[admitted['gate']])
