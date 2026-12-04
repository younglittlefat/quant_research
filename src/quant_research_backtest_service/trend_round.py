"""Protected, source-formed trend comparisons on one independently funded cohort."""

from collections import Counter
from hashlib import sha256
from time import perf_counter
from pathlib import Path

import pandas as pd

from quant_research import runner as account_runner
from quant_research.adapters.storage import RunStore, collection_reuse, file_hash, json_value, read_json, write_json
from quant_research.continuity.period_coverage import opening_cash_start
from quant_research.continuity.implementation import inspect_participation
from quant_research.core.evaluation import paired_metrics, session_returns
from quant_research.core.experiment import canonical_hash

from quant_research_signal_runtime.trend_deployed import family_mix_market_scope
from quant_research_signal_runtime.trend_spiral import COMMON_ROLES

from .protocol import exact_fields, parse_json, require, run_id_valid, token
from .stress_reference import observe_trend
from .trend_attribution import (AttributionUnavailable, LABEL_COLUMNS, POLICY as ATTRIBUTION_POLICY,
                                registry_view, summarize, unavailable)
from .trend_opening_policy import DEPTH_LIMITATION, POLICY, opening_policy
from .trend_reference_books import ATTESTATION_FILE, ReferenceBooks, dependency_digests, input_digest


SCENARIOS = {'normal': (1., 1), 'cost': (2., 1), 'delay': (1., 2)}
LIVE_DAILY_COST = 'trend_live_daily_20261204'
LIVE_DAILY_SLIPPAGE = {'normal': 25, 'cost': 50, 'delay': 25}
COHORTS = {'continuous', *(f'cash_start_{year}' for year in range(2020, 2027))}


def execution_options(execution, scenario):
    minimum = execution.get('minimum_rebalance_notional')
    require('minimum_rebalance_notional' not in execution
            or (type(minimum) is int and minimum in (1000, 2000)
                and execution.get('cost_policy') == LIVE_DAILY_COST),
            'invalid_trend_round_minimum_rebalance_notional')
    if 'cost_policy' not in execution:
        return {}
    require(execution['cost_policy'] == LIVE_DAILY_COST, 'invalid_trend_round_cost_policy')
    options = {'slippage_bps': LIVE_DAILY_SLIPPAGE[scenario]}
    if minimum is not None:
        options['minimum_rebalance_notional'] = minimum
    return options


def execution_identity_fields(execution, scenario):
    options = execution_options(execution, scenario)
    return {'cost_policy': execution['cost_policy'], **options} if options else {}


def check_cost_attestation(execution, manifest):
    if 'cost_policy' in execution:
        evaluation = manifest['evaluation']
        require(manifest['audit_version'] == 'trend_round_live_daily_cost_v1'
                and evaluation.get('cost_policy') == execution['cost_policy']
                and evaluation.get('scenario_slippage_bps') == LIVE_DAILY_SLIPPAGE
                and evaluation.get('minimum_rebalance_notional') == execution.get('minimum_rebalance_notional'),
                'trend signed execution-cost attestation differs from the plan')


def common_roles(definition):
    """Return the funded comparators required by the declared ETF opportunity set."""
    from quant_research_signal_runtime.trend_spiral import suite_binding
    return suite_binding(definition)['common_roles']


def _comparison_peers(definition, controls, candidate_id):
    return sorted(common_roles(definition) | set(controls[candidate_id]))


def suite_roles(definition, suite):
    roles, candidates, controls = (definition.get(key) for key in ('roles', 'candidates', 'controls'))
    shared = common_roles(definition)
    require(token(suite) and suite == definition.get('candidate_id')
            and isinstance(roles, dict) and all(token(role) for role in roles)
            and isinstance(candidates, dict) and len(candidates) >= 5
            and all(token(candidate_id) and token(role) for candidate_id, role in candidates.items())
            and len(set(candidates.values())) == len(candidates)
            and not (set(candidates.values()) & shared)
            and isinstance(controls, dict) and set(controls) == set(candidates),
            'invalid_trend_round_suite')
    declared_shared = definition.get('shared_direct_controls', [])
    require(isinstance(declared_shared, list) and all(token(role) for role in declared_shared)
            and len(declared_shared) == len(set(declared_shared)),
            'invalid_trend_round_shared_controls')
    uses = Counter()
    for candidate_id in sorted(candidates):
        owned = controls[candidate_id]
        require(isinstance(owned, list) and all(token(role) for role in owned)
                and len(owned) == len(set(owned)),
                'invalid_trend_round_controls')
        uses.update(owned)
    repeated = {role for role, count in uses.items() if count > 1}
    require(repeated == set(declared_shared) and not (uses.keys() & (shared | set(candidates.values())))
            and set(roles) == shared | set(candidates.values()) | uses.keys(),
            'invalid_trend_round_roles')
    experiments = definition.get('experiments')
    require(isinstance(experiments, dict) and set(candidates.values()) <= set(experiments)
            and all(isinstance(experiments[role], dict)
                    and experiments[role].get('item_id') == candidate_id
                    for candidate_id, role in candidates.items()),
            'invalid_trend_round_experiments')
    return candidates, controls


def _object(archive, ref):
    exact_fields(ref, ('sha256', 'bytes'), 'invalid_trend_source_ref')
    path = archive.resolve(ref['sha256'])
    raw = path.read_bytes()
    require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'],
            'trend_source_ref_changed')
    return path, raw


def _prepare(execution, archive):
    reference_fields = tuple(key for key in ('reference_run', 'reference_plan_ref') if key in execution)
    cost_fields = tuple(key for key in ('cost_policy', 'minimum_rebalance_notional') if key in execution)
    exact_fields(execution, ('schema', 'runtime_ref', 'definition_ref', 'cohort', 'candidate',
                             'initial_cash', 'opening_policy', *reference_fields, *cost_fields),
                 'invalid_trend_round_execution')
    require(execution['schema'] == 'trend_round_v1' and execution['cohort'] in COHORTS
            and execution['initial_cash'] == 100000 and execution['opening_policy'] == POLICY
            and (not reference_fields or (not cost_fields and run_id_valid(execution.get('reference_run')))),
            'invalid_trend_round_contract')
    execution_options(execution, 'normal')
    runtime = parse_json(_object(archive, execution['runtime_ref'])[1])
    definition = parse_json(_object(archive, execution['definition_ref'])[1])
    suite_roles(definition, execution['candidate'])
    roles = definition['roles']

    def resolve(ref):
        return _object(archive, ref)[0]

    from quant_research_signal_runtime.trend_spiral import prepare
    formed = prepare(runtime, definition, execution['cohort'], resolve, opening_policy=opening_policy)
    require(isinstance(formed, dict) and set(formed) == set(roles), 'trend_formation_roles_differ')
    first_candidate = next(iter(definition['candidates'].values()))
    common_sessions = formed[first_candidate][0].sessions
    for role, value in formed.items():
        require(isinstance(value, tuple) and len(value) == 3, 'invalid_trend_formation')
        account, targets, details = value
        require(account.initial_cash == 100000 and account.sessions.equals(common_sessions)
                and isinstance(targets, pd.DataFrame)
                and isinstance(details, dict) and {'decisions', 'receipt'} <= set(details)
                and isinstance(details['receipt'], pd.DataFrame), 'invalid_trend_formation')
        account.preflight(targets, details)
    return runtime, definition, formed


def matrix(execution, definition):
    return [{'role': role, 'cohort': execution['cohort'], 'scenario': scenario}
            for role in definition['roles'] for scenario in SCENARIOS]


def _formations(output, formed, *, verify):
    folder = output / 'formations'
    folder.mkdir(exist_ok=True)
    result = {}
    for role, (_, targets, details) in formed.items():
        frames = {'targets': targets.reset_index(), 'receipt': details['receipt']}
        refs = {}
        for label, frame in frames.items():
            path = folder / f'{role}-{label}.parquet'
            if verify:
                pd.testing.assert_frame_equal(pd.read_parquet(path), frame, check_exact=True)
            else:
                frame.to_parquet(path, index=False)
            refs[label] = {'path': path.relative_to(output).as_posix(), 'sha256': file_hash(path)}
        result[role] = {'files': refs, 'decisions': [str(day) for day in details['decisions']]}
    return result


def computation_files():
    """The shared economic source identity for service and native campaign accounts."""
    from quant_research.markets import trend_account, trend_opening_policy
    from quant_research_signal_runtime import adapter, trend_deployed as deployed_bridge
    from quant_research_signal_runtime import trend_provider, trend_spiral as runtime
    from quant_research_signals import (model, trend, trend_components, trend_deployed,
                                        trend_orders, trend_spiral, trend_price_direction,
                                        trend_recovery_allocation, trend_horizon_allocation,
                                        trend_phase_allocation, trend_forecast_allocation,
                                        trend_market_clock, trend_traded_price, trend_loss_state_allocation,
                                        trend_support_allocation, trend_entry_exit,
                                        trend_equity_state_switch, trend_path_risk, trend_dual_confirmation,
                                        trend_diversification, trend_financed_exit,
                                        trend_breakout_leadership, trend_holding_shortfall,
                                        trend_calendar_signals, trend_full_capital_rotation)
    from quant_research_signals import (trend_eight_universe, trend_global_rotation,
                                        trend_global_breakout, trend_global_equity_budget,
                                        trend_offensive, trend_industry_rotation, trend_leadership, trend_growth,
                                        trend_macro_offense, trend_mature_industries, trend_listed_industries,
                                        trend_drawdown, trend_market_confirmation)
    from quant_research_signal_runtime import trend_growth_sources, trend_macro_sources, trend_mature_sources

    modules = (model, trend, trend_components, trend_deployed, trend_orders, trend_spiral,
               trend_price_direction, trend_recovery_allocation, trend_horizon_allocation,
               trend_phase_allocation, trend_forecast_allocation,
               trend_market_clock, trend_traded_price, trend_loss_state_allocation,
               trend_support_allocation, trend_entry_exit, trend_equity_state_switch, trend_path_risk,
               trend_dual_confirmation, trend_diversification, trend_financed_exit,
               trend_breakout_leadership, trend_holding_shortfall, trend_calendar_signals,
               trend_full_capital_rotation, trend_eight_universe, trend_global_rotation,
               trend_global_breakout, trend_global_equity_budget, trend_offensive, trend_industry_rotation,
               trend_leadership, trend_growth, trend_macro_offense, trend_mature_industries, trend_listed_industries,
               trend_drawdown, trend_market_confirmation,
               trend_growth_sources, trend_macro_sources, trend_mature_sources,
               adapter, deployed_bridge,
               trend_provider, runtime)
    # Registered signals must participate in both service account identity and
    # the frozen native provider, even when a new lane module is introduced.
    from importlib import import_module
    signal_modules = {rule.__module__ for rule in runtime.MECHANISMS.values()
                      if rule.__module__.startswith('quant_research_signals.')}
    known = {module.__name__ for module in modules}
    additions = [import_module(name) for name in sorted(signal_modules - known)]
    files = {module.__name__: file_hash(Path(module.__file__)) for module in (*modules, *additions)}
    files.update({'markets/trend_account.py': file_hash(Path(trend_account.__file__)),
                  'markets/trend_opening_policy.py': file_hash(Path(trend_opening_policy.__file__)),
                  'quant_research_backtest_service.trend_round': file_hash(Path(__file__)),
                  'quant_research_backtest_service.trend_opening_policy': file_hash(
                      Path(__file__).with_name('trend_opening_policy.py'))})
    return files


def _identity(scenario, account, targets, details, *, files, execution=None):
    cost, delay = SCENARIOS[scenario]
    identity = account_runner.account_identity(account, targets, details, cost=cost, delay=delay,
                                               withdrawal=False, computation_files=files)
    if execution is not None:
        identity.update(execution_identity_fields(execution, scenario))
    return json_value(identity)


def _audited_participation(audit, tables, identity, delay):
    audit = dict(audit)
    if 'implementation_check' in identity:
        audit['implementation'] = inspect_participation(tables, identity['implementation_check'], delay)
    return json_value(audit)


def _audit_passed(audit):
    return audit['status'] == 'passed' and ('implementation' not in audit
                                            or audit['implementation'].get('status') == 'passed')


def _scenario_contract_matches(tables, identity):
    contract = tables['execution_contract']
    if len(contract) != 1:
        return False
    row = contract.iloc[0]
    return (row.delay == identity['delay'] and row.cost == identity['cost']
            and row.initial_cash == identity['initial_cash']
            and all((key in row.index) == (key in identity) and row.get(key) == identity.get(key)
                    for key in ('slippage_bps', 'minimum_rebalance_notional')))


@family_mix_market_scope('replay')
@collection_reuse()
def replay(execution, output, archive, build, *, load_reference=None):
    started = perf_counter()
    runtime, definition, formed = _prepare(execution, archive)
    prepared_at = perf_counter()
    files = computation_files()
    formations = _formations(output, formed, verify=False)
    write_json(output / 'formations.json', formations)
    formed_at = perf_counter()
    store = RunStore(output)
    references = ReferenceBooks(archive, output, load_reference)
    financial_sources = dependency_digests() if load_reference is not None else {}
    accounts = {}
    saved = {}
    role_work = {role: {'accounts': 0, 'replayed_accounts': 0, 'reused_reference_accounts': 0, 'aliased_accounts': 0,
                        'replay_wall_seconds': 0.0, 'reference_lookup_copy_wall_seconds': 0.0, 'save_wall_seconds': 0.0}
                 for role in formed}
    jobs = []
    for row in matrix(execution, definition):
        identity = _identity(row['scenario'], *formed[row['role']], files=files, execution=execution)
        jobs.append((row, identity, canonical_hash(identity)))
    multiplicity = Counter(aid for _, _, aid in jobs)
    for row, identity, aid in jobs:
        role, scenario = row['role'], row['scenario']
        account, targets, details = formed[role]
        cost, delay = SCENARIOS[scenario]
        origin = None
        work = role_work[role]
        work['accounts'] += 1
        if aid not in saved:
            if load_reference is not None and multiplicity[aid] == 1:
                reference_started = perf_counter()
                key = input_digest(execution, runtime, definition, role, account, identity, financial_sources)
                origin = references.materialize(row, key, aid, identity, account.account_tables)
                work['reference_lookup_copy_wall_seconds'] += perf_counter() - reference_started
            if origin is None:
                replay_started = perf_counter()
                tables, review = account.replay(targets, details, cost=cost, delay=delay,
                                                withdrawal=False, account_id=aid,
                                                **execution_options(execution, scenario))
                work['replay_wall_seconds'] += perf_counter() - replay_started
                work['replayed_accounts'] += 1
                review = _audited_participation(review, tables, identity, delay)
                require(set(tables) == set(account.account_tables) and _audit_passed(review)
                        and _scenario_contract_matches(tables, identity)
                        and opening_cash_start(tables, identity), 'trend_round_account_failed')
                save_started = perf_counter()
                store.save_account(aid, tables, identity, review)
                work['save_wall_seconds'] += perf_counter() - save_started
            else:
                work['reused_reference_accounts'] += 1
            saved[aid] = file_hash(output / 'accounts' / aid / 'manifest.json')
        else:
            work['aliased_accounts'] += 1
        accounts[f'{role}/{scenario}'] = {'account_id': aid,
                                         'manifest_sha256': saved[aid]}
        if origin is not None:
            accounts[f'{role}/{scenario}']['reference_source'] = origin
    ended = perf_counter()
    measured = sum(work[key] for work in role_work.values()
                   for key in ('replay_wall_seconds', 'reference_lookup_copy_wall_seconds', 'save_wall_seconds'))
    return {'execution_sha256': canonical_hash(execution), 'formations': formations, 'accounts': accounts,
            'diagnostic_timing': {
                'schema': 'trend_round_timing_v1', 'clock': 'process_local_perf_counter',
                'prepare_wall_seconds': prepared_at - started,
                'formation_persistence_wall_seconds': formed_at - prepared_at,
                'account_loop_wall_seconds': ended - formed_at,
                'account_work_by_role': role_work,
                'account_loop_residual_wall_seconds': ended - formed_at - measured,
                'total_wall_seconds': ended - started}}


def _stress_daily(account, targets, details, cost, delay, aid, fault, **options):
    stressed, review = account.replay(targets, details, cost=cost, delay=delay,
                                      withdrawal=False, account_id=aid, fault=fault, **options)
    require(review['status'] == 'passed', 'trend_round_stress_audit_failed')
    return stressed['daily_equity']


def _regimes(runtime, formed, archive):
    declaration = runtime.get('trend_attribution')
    if not isinstance(declaration, dict) or 'registry_ref' not in declaration:
        raise AttributionUnavailable('frozen trend registry reference missing')
    manifest = parse_json(_object(archive, declaration['registry_ref'])[1])
    fields = {'policy', 'source_refs', 'calendar_ref', 'labels_ref', 'coverage', 'as_of', 'hash'}
    if not isinstance(manifest, dict) or not fields <= set(manifest):
        raise AttributionUnavailable('frozen trend registry manifest fields missing')
    require(manifest['policy'] == ATTRIBUTION_POLICY
            and manifest['hash'] == canonical_hash({key: value for key, value in manifest.items() if key != 'hash'}),
            'trend_attribution_registry_identity_differs')
    if not isinstance(manifest['source_refs'], dict) or not isinstance(manifest['coverage'], dict):
        raise AttributionUnavailable('frozen trend registry provenance or coverage missing')
    for ref in (*manifest['source_refs'].values(), manifest['calendar_ref'], manifest['labels_ref']):
        exact_fields(ref, ('sha256', 'bytes'), 'invalid_trend_registry_ref')
    labels = pd.read_parquet(_object(archive, manifest['labels_ref'])[0])
    if not set(LABEL_COLUMNS) <= set(labels):
        raise AttributionUnavailable('frozen registry label columns missing')
    coverage = manifest['coverage']
    if (coverage.get('start') != str(pd.to_datetime(labels.trade_date).min().date())
            or coverage.get('end') != str(pd.to_datetime(labels.trade_date).max().date())
            or sorted(coverage.get('symbols', [])) != sorted(labels.ts_code.unique())):
        raise AttributionUnavailable('frozen trend registry coverage differs')
    if 'by_symbol' in coverage:
        observed = {str(symbol): {'start': str(group.trade_date.min().date()),
                                   'end': str(group.trade_date.max().date())}
                    for symbol, group in labels.assign(trade_date=pd.to_datetime(labels.trade_date)).groupby('ts_code')}
        if coverage['by_symbol'] != observed:
            raise AttributionUnavailable('frozen trend registry per-ETF coverage differs')
    first = next(iter(formed.values()))[0]
    assets = sorted({symbol for account, _, _ in formed.values() for symbol in account.assets})
    return registry_view(labels, first.sessions, symbols=assets, as_of=manifest['as_of'])


@family_mix_market_scope('verify')
@collection_reuse()
def verify(execution, output, receipt, archive, build, *, load_reference=None):
    started = perf_counter()
    require(receipt['execution_sha256'] == canonical_hash(execution), 'trend_round_replay_plan_differs')
    runtime, definition, formed = _prepare(execution, archive)
    prepared_at = perf_counter()
    try:
        regimes = _regimes(runtime, formed, archive)
        regime_unavailable = None
    except AttributionUnavailable as exc:
        regimes = None
        regime_unavailable = unavailable(exc)
    files = computation_files()
    formations = _formations(output, formed, verify=True)
    require(formations == receipt['formations'] == read_json(output / 'formations.json'),
            'trend_round_formations_differ')
    sources_checked_at = perf_counter()
    store = RunStore(output)
    references = ReferenceBooks(archive, output, load_reference)
    financial_sources = dependency_digests()
    accounts, returns, activity, attribution = [], {}, {}, {}
    role_work = {role: {'accounts': 0, 'reused_reference_accounts': 0,
                        'load_decode_wall_seconds': 0.0, 'independent_audit_wall_seconds': 0.0} for role in formed}
    account_audit_seconds = stress_observe_seconds = attribution_seconds = 0.0
    for row in matrix(execution, definition):
        account_started = perf_counter()
        role, scenario = row['role'], row['scenario']
        account, targets, details = formed[role]
        cost, delay = SCENARIOS[scenario]
        options = execution_options(execution, scenario)
        identity = _identity(scenario, account, targets, details, files=files, execution=execution)
        aid = canonical_hash(identity)
        relative = Path('accounts') / aid
        recorded = dict(receipt['accounts'][f'{role}/{scenario}'])
        origin = recorded.pop('reference_source', None)
        require(recorded == {'account_id': aid, 'manifest_sha256': file_hash(output / relative / 'manifest.json')},
                'trend_round_account_identity_differs')
        load_started = perf_counter()
        tables, manifest = store.load_account(aid, identity, required=True)
        audit_started = perf_counter()
        audit = _audited_participation(account.audit(tables, targets, cost, **options), tables, identity, delay)
        require(set(tables) == set(account.account_tables) and audit == manifest['audit'] and _audit_passed(audit)
                and _scenario_contract_matches(tables, identity)
                and opening_cash_start(tables, identity), 'trend_round_independent_audit_failed')
        work = role_work[role]
        work['independent_audit_wall_seconds'] += perf_counter() - audit_started
        work['load_decode_wall_seconds'] += audit_started - load_started
        work['accounts'] += 1
        work['reused_reference_accounts'] += int(origin is not None)
        key = input_digest(execution, runtime, definition, role, account, identity, financial_sources)
        account_audit_seconds += perf_counter() - account_started
        evidence_files = [(relative / 'manifest.json').as_posix()]
        evidence_files.extend((relative / ref['file']).as_posix() for ref in manifest['tables'].values())
        evidence_files.extend(ref['path'] for ref in formations[role]['files'].values())
        evidence_files.append('formations.json')
        verified = {**row, 'computation_id': aid, 'evidence': evidence_files}
        if key is not None:
            verified['reference_dependency_sha256'] = financial_sources[role]
            verified['reference_input_sha256'] = key
        if origin is not None:
            references.verify(row, key, origin, manifest)
            evidence_files.append(ATTESTATION_FILE)
            verified['reference_source'] = origin
        accounts.append(verified)
        returns[role, scenario] = session_returns(tables['daily_equity'], account.sessions)
        def stressed_daily(fault):
            return _stress_daily(account, targets, details, cost, delay, aid, fault, **options)
        observation_started = perf_counter()
        observe_trend(row, tables, stressed_daily)
        stress_observe_seconds += perf_counter() - observation_started
        attribution_started = perf_counter()
        attribution[f'{role}/{scenario}'] = (regime_unavailable if regime_unavailable is not None
                                             else summarize(tables, regimes, symbols=account.assets))
        attribution_seconds += perf_counter() - attribution_started
        fills = tables['fills']
        activity[f'{role}/{scenario}'] = {'orders': len(fills), 'filled_orders': int(fills.fill_quantity.ne(0).sum()),
                                        'opening_reasons': fills.reason.value_counts().to_dict(),
                                        'last_nav': float(tables['daily_account'].reported_nav.iloc[-1])}
    loop_done = perf_counter()
    require(set(receipt['accounts']) == {f'{row["role"]}/{row["scenario"]}' for row in accounts},
            'trend_round_replay_matrix_differs')
    multiplicity = Counter(row['computation_id'] for row in accounts)
    require(all(multiplicity[row['computation_id']] == 1 for row in accounts if 'reference_source' in row),
            'trend_round_reference_must_be_independent')
    candidates, controls = suite_roles(definition, execution['candidate'])
    comparisons = {
        candidate_id: {
            f'{peer}/{scenario}': paired_metrics(returns[role, scenario], returns[peer, scenario])
            for peer in _comparison_peers(definition, controls, candidate_id) for scenario in SCENARIOS
        }
        for candidate_id, role in sorted(candidates.items())
    }
    first = formed[next(iter(candidates.values()))][0].sessions
    period = {'start': str(first[0].date()), 'end': str(first[-1].date()),
              'sessions': len(first), 'initial_cash_cny': 100000,
              'annualization_sessions': 252}
    report = {'audit_version': 'trend_round_observed_open_v1', 'accounts': accounts,
              'evaluation': {'scope': 'trend_following_round', 'candidate': execution['candidate'],
                           'candidates': candidates, 'controls': controls,
                           'cohort': execution['cohort'], 'period': period,
                           'comparisons': comparisons, 'activity': activity,
                           'trend_attribution_registry_ref': (runtime.get('trend_attribution') or {}).get('registry_ref'),
                           'trend_attribution': attribution,
                           'opening_policy': execution['opening_policy'],
                           'qualification': {'schema': 'qr-backtest-qualification-v1',
                                             'basis': 'operator_frozen_raw_etf_inputs',
                                             'production_adoption_certified': False,
                                             'live_opening_tradability_certified': False,
                                             'limitations': [DEPTH_LIMITATION, 'historically_exposed_window']}}}
    if 'cost_policy' in execution:
        report['audit_version'] = 'trend_round_live_daily_cost_v1'
        report['evaluation'].update(cost_policy=execution['cost_policy'],
                                    scenario_slippage_bps=dict(LIVE_DAILY_SLIPPAGE))
        if 'minimum_rebalance_notional' in execution:
            report['evaluation']['minimum_rebalance_notional'] = execution['minimum_rebalance_notional']
        report['evaluation']['qualification']['limitations'].append('daily_open_proxy_no_intraday_replay')
    ended = perf_counter()
    measured = sum(work[key] for work in role_work.values()
                   for key in ('load_decode_wall_seconds', 'independent_audit_wall_seconds'))
    report['diagnostic_timing'] = {
        'schema': 'trend_round_timing_v1', 'clock': 'process_local_perf_counter',
        'prepare_wall_seconds': prepared_at - started,
        'registry_and_formation_check_wall_seconds': sources_checked_at - prepared_at,
        'account_read_audit_wall_seconds': account_audit_seconds,
        'account_work_by_role': role_work,
        'account_read_audit_residual_wall_seconds': account_audit_seconds - measured,
        'stress_observe_wall_seconds': stress_observe_seconds,
        'fixed_trend_attribution_wall_seconds': attribution_seconds,
        'other_account_loop_wall_seconds': (loop_done - sources_checked_at - account_audit_seconds
                                            - stress_observe_seconds - attribution_seconds),
        'comparison_and_report_wall_seconds': ended - loop_done,
        'total_wall_seconds': ended - started}
    return report
