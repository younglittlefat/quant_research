"""Enroll externally formed lane orders against an operator-selected frozen study."""
from pathlib import Path
import subprocess

import pandas as pd

from quant_research.adapters.order_timing import task_timer, stage
from quant_research.adapters.central import CentralStore, ordered_evidence_reads, read_evidence_operation
from quant_research.core.fire_evaluation import VARIANTS as FIRE_SCENARIOS
from quant_research_backtest_service.protocol import account_matrix, canonical_bytes, digest, parse_json, require, token
from quant_research_signal_runtime import aer_base_admissions, aer_deployed


LANES = {
    'trend_round': 'trend_following',
    'trend_stock_round_v1': 'trend_following',
    'trend_diagnostic': 'trend_following',
    'aer_reconstruction': 'adaptive_etf_rotation',
    'fire_historical_cost': 'bank_fire_cashflow',
    'dividend_search': 'a_share_dividend_income',
    'dividend_core_satellite': 'a_share_dividend_income',
}
AXES = ('role', 'cohort', 'scenario')


def cas_file(store, reference):
    require(isinstance(reference, dict) and set(reference) == {'bytes', 'sha256'}
            and digest(reference['sha256']) and type(reference['bytes']) is int and reference['bytes'] > 0,
            'invalid_formed_study_reference')
    size = {reference['sha256']: reference['bytes']}
    return store.resolve_many(size, expected_sizes=size)[reference['sha256']]


def study_matrix(study, matrix, *, dynamic_inventory=None):
    """The predeclared study supplies the required roles and exact scenario exceptions."""
    contract = study['formation_contract']
    require(contract in LANES and LANES[contract] == study['lane'] and token(study['task_id']), 'formed_study_lane_differs')
    account_matrix(matrix, bare=True)
    rows = [{key: binding[key] for key in AXES} for binding in study['accounts']]
    require(rows == matrix, 'formed_study_matrix_differs')
    role_sets = []
    for field in ('candidate_roles', 'base_roles', 'control_roles'):
        values = study[field]
        require(isinstance(values, list) and (values or contract == 'trend_diagnostic' and field != 'candidate_roles')
                and all(token(r) for r in values)
                and len(set(values)) == len(values), 'formed_study_role_inventory_invalid')
        role_sets.append(set(values))
    candidates, bases, controls = role_sets
    roles = set.union(*role_sets)
    referenced = study.get('source_execution', {}).get('passive_reference')
    omitted = set(referenced['roles']) if referenced else set()
    require(not omitted or contract in ('trend_round','trend_stock_round_v1') and dynamic_inventory and omitted == bases,
            'formed_study_passive_inventory_differs')
    require(sum(map(len, role_sets)) == len(roles) and roles - omitted == {r['role'] for r in rows},
            'formed_study_role_inventory_differs')
    if dynamic_inventory is not None:
        require(contract in ('trend_round','trend_diagnostic','trend_stock_round_v1') and role_sets == dynamic_inventory, 'dynamic_etf_role_inventory_differs')
    elif contract == 'trend_diagnostic':
        require(False, 'dynamic_diagnostic_requires_frozen_inventory')
    elif contract == 'trend_round':
        require(bases == {'family_mix'}, 'trend_formed_study_deployed_role_differs')
    elif contract == 'aer_reconstruction':
        require(candidates == {'candidate'} and bases == {'deployed'}, 'aer_formed_study_role_contract_differs')
    elif contract == 'dividend_search':
        require(bases == {'base'} and controls == {'control_' + role for role in candidates},
                'dividend_formed_study_role_contract_differs')
    elif contract == 'dividend_core_satellite':
        require(candidates == {'candidate'} and bases == {'base'} and controls == {'control'},
                'dividend_core_formed_study_role_contract_differs')
    elif contract == 'fire_historical_cost':
        require(candidates == {'candidate'} and len(bases) == 1
                and bool(controls & {'control', 'control:control'})
                and bool(controls & {'reverse', 'control:reverse'}), 'fire_formed_study_role_contract_differs')
    roles -= omitted
    for cohort in {r['cohort'] for r in rows}:
        scoped = [r for r in rows if r['cohort'] == cohort]
        scenarios = {r['scenario'] for r in scoped}
        require({r['role'] for r in scoped if r['scenario'] == 'normal'} == roles, 'formed_study_normal_roles_missing')
        if contract == 'trend_diagnostic':
            require(not bases and not controls and scenarios == {'normal'} and len(scoped) == len(candidates),
                    'dynamic_diagnostic_variants_only')
        elif contract != 'fire_historical_cost':
            expected = ({'normal', 'cost', 'delay'} if contract in ('aer_reconstruction', 'trend_round', 'trend_stock_round_v1')
                        else {'normal', 'high_cost', 'delayed', 'capital_500k'})
            require(scenarios == expected and len(scoped) == len(roles) * len(expected),
                    'formed_study_scenarios_incomplete')
        else:
            expected = {(role, scenario) for role in roles for scenario in FIRE_SCENARIOS
                        if role not in ('reverse', 'control:reverse') or scenario == 'normal'}
            require({(r['role'], r['scenario']) for r in scoped} == expected, 'formed_fire_comparison_missing')
    if contract in ('trend_round', 'trend_diagnostic', 'trend_stock_round_v1', 'aer_reconstruction'):
        require(len({r['cohort'] for r in rows}) == 1, 'form_one_order_plan_per_cohort')


def approved_c889(request_ref, role_frame, *, workspace):
    """Compare the declared Base target stream to the authorized C889 stream at every session."""
    store = CentralStore()
    request = parse_json(cas_file(store, request_ref).read_bytes())
    admitted = aer_base_admissions.find(request, store=store, workspace=workspace)
    require(admitted is not None, 'unregistered_c889_market_and_calendar')
    checked = {}

    def resolve(ref, _workspace):
        key = ref['sha256']
        if key not in checked:
            checked[key] = store.resolve(key)
        path = checked[key]
        require('bytes' not in ref or ref['bytes'] == path.stat().st_size, 'c889_source_length_differs')
        return path

    with store.batch_connections(), read_evidence_operation(), ordered_evidence_reads(resolve):
        native = aer_deployed.load_base(admitted['native_base_ref'], workspace=workspace)
        weights, decisions = aer_deployed.load_c889_base_prefixes(
            native['decisions_ref'], native['batch_result_ref'], policy_ref=native['c889_policy_ref'],
            calendar_ref=native['calendar_ref'], cohort='continuous', workspace=workspace)
    role_frame = role_frame.copy(deep=False)
    dates = pd.DatetimeIndex(role_frame.index).as_unit('ns')
    role_frame.index = dates
    require(len(dates) and dates.is_unique and dates.is_monotonic_increasing
            and dates.equals(weights.loc[dates[0]:dates[-1]].index.as_unit('ns'))
            and set(weights.columns) <= set(role_frame.columns), 'c889_target_calendar_or_carriers_differ')
    expected = weights.loc[dates].reindex(columns=role_frame.columns, fill_value=0.)
    pd.testing.assert_frame_equal(role_frame, expected, check_exact=True, check_names=False,
                                  check_dtype=False, check_freq=False)
    actual = decisions.set_index('formation_date').loc[dates, 'actual_target_event']
    return {**admitted, 'request_ref': request_ref}, actual.index[actual].strftime('%Y-%m-%d').tolist()


def check_etf_targets(account, declared, *, event_days=None):
    actual = pd.DataFrame(account['targets'], index=pd.DatetimeIndex(account['sessions']), columns=account['codes'])
    pd.testing.assert_frame_equal(actual, declared, check_exact=True, check_names=False, check_dtype=False)
    if event_days is not None:
        require(account['target_event_dates'] == event_days, 'c889_order_event_clock_differs')


def check_stock_targets(account, table, role, *, dividend):
    columns = ['formation_date', 'ts_code', 'target_weight']
    if dividend:
        table = table.loc[table.role == role]
        columns.append('priority')
    table = table.copy()
    table['formation_date'] = pd.to_datetime(table.formation_date)
    table = table.loc[table.formation_date.isin(pd.DatetimeIndex(account['sessions']))]
    if 'available_at' in table:
        available = pd.to_datetime(table.available_at)
        require(available.notna().all() and available.le(table.formation_date).all(),
                'stock_signal_published_after_formation')
    actual = pd.DataFrame.from_records(account['targets'], columns=columns)
    actual['formation_date'] = pd.to_datetime(actual.formation_date)
    keys = ['formation_date', 'ts_code']
    require(not actual.duplicated(keys).any() and not table.duplicated(keys).any(), 'duplicate_stock_formation')
    compare = lambda frame: frame[columns].sort_values(keys).reset_index(drop=True)
    pd.testing.assert_frame_equal(compare(actual), compare(table), check_exact=True, check_dtype=False)


def external_study(source, target, digest_value, output, binary, *, trial=None, observed_start=None, timer=None,
                   stock_report_passives=False):
    require(digest(digest_value), 'invalid_formed_study_sha256')
    source_file = source.resolve(digest_value)
    study = parse_json(source_file.read_bytes())
    fields = {'schema', 'task_id', 'lane', 'formation_contract', 'matrix_ref', 'strategy_ref', 'market_ref',
              'formation_ref', 'accounts', 'candidate_roles', 'base_roles', 'control_roles'}
    require(isinstance(study, dict) and fields <= set(study) <= fields | {'source_execution', 'c889_request_ref'}
            and study['schema'] == 'qr-formed-research-study-v1', 'invalid_formed_research_study')
    timer = timer or task_timer(study['task_id'], study['lane'], trial)
    with stage(timer, 'order_form', observed_start=observed_start):
        return _form(source, target, study, source_file, output, binary, timer, stock_report_passives=stock_report_passives)


def _trend_input_cutoff(path, ref, cutoffs):
    key = ref['sha256'], ref['bytes']
    if key not in cutoffs:
        cutoffs[key] = parse_json(path.read_bytes())['account']['sessions'][-1]
    return cutoffs[key]


def _form(source, target, study, source_file, output, binary, timer, *, stock_report_passives=False):
    from .admit_research_orders import immutable, reference
    files = {source_file}
    resolved = {}

    def resolve(ref):
        key = (ref['sha256'], ref['bytes'])
        if key not in resolved:
            resolved[key] = cas_file(source, ref)
            files.add(resolved[key])
        return resolved[key]

    matrix = parse_json(resolve(study['matrix_ref']).read_bytes())
    strategy = parse_json(resolve(study['strategy_ref']).read_bytes())
    if study["formation_contract"] == "trend_stock_round_v1":
        from .dynamic_stock_orders import form_stock_study
        return form_stock_study(study,strategy,matrix,source_file,resolve,files,target,output,binary,timer,
                                report_passives=stock_report_passives)
    require(not stock_report_passives, 'report_passives_requires_stock')
    dynamic = strategy.get('schema') == 'dynamic_etf_formed_trend_v1'
    if dynamic:
        from .dynamic_trend_orders import form_dynamic_study
        return form_dynamic_study(study, strategy, matrix, source_file, resolve, files, target, output, binary, timer)
    study_matrix(study, matrix)
    market = parse_json(resolve(study['market_ref']).read_bytes())
    formation = {**parse_json(resolve(study['formation_ref']).read_bytes()),
                 'formed_study_ref': reference(source_file), 'required_matrix_ref': study['matrix_ref']}
    contract = study['formation_contract']
    source_execution = study.get('source_execution')
    if contract in ('trend_round', 'dividend_search'):
        require(isinstance(source_execution, dict) and source_execution['definition_ref'] == study['strategy_ref'],
                'formed_study_financial_identity_differs')
    else:
        require(source_execution is None, 'unexpected_formed_study_source_execution')
    if contract == 'trend_round':
        from .admit_research_orders import trend_sources
        from quant_research_backtest_service.trend_round import suite_roles
        candidates, controls = suite_roles(strategy, source_execution['candidate'])
        expected_controls = {role for owned in controls.values() for role in owned}
        require(set(study['candidate_roles']) == set(candidates.values())
                and set(study['control_roles']) >= expected_controls
                and {r['role'] for r in matrix} == set(strategy['roles']), 'trend_formed_study_role_contract_differs')
        require(source_execution['runtime_ref'] == study['market_ref'], 'trend_order_runtime_differs')
        files.update(trend_sources(source, market).values())
    if contract == 'dividend_search':
        require(source_execution == formation['details']['source_contract'], 'dividend_order_source_differs')
        resolve(source_execution['freeze_ref'])
    if contract == 'dividend_core_satellite':
        require(formation['details']['source_definition_ref'] == study['strategy_ref'],
                'dividend_core_order_definition_differs')
    proof_files = formation.get('members', formation.get('details', {}).get('members', {}))
    for ref in proof_files.values():
        resolve(ref)
    c889 = study.get('c889_request_ref')
    if c889 or 'native_base_ref' in strategy or 'c889_request_ref' in strategy:
        require(contract == 'aer_reconstruction' and c889 and strategy.get('c889_request_ref') == c889
                and 'deployed' in study['base_roles'], 'c889_request_must_bind_deployed_strategy')
        base_ref = formation['roles']['deployed']['frozen_targets']['ref']
        frame = pd.read_parquet(resolve(base_ref)).set_index('formation_date')
        frame.index = pd.DatetimeIndex(frame.index)
        native, event_days = approved_c889(c889, frame, workspace=Path.cwd())
        require(strategy.get('native_base_ref') == native['native_base_ref'], 'c889_strategy_version_differs')
        native['target_ref'] = base_ref
        formation = {**formation, 'c889_base': native}
        for ref in (native['native_base_ref'], c889):
            files.add(cas_file(CentralStore(), {k: ref[k] for k in ('bytes','sha256')}))
    output.mkdir(parents=True, exist_ok=False)
    proof_file = output / 'formation.json'
    rows, bindings, cutoffs = [], [], []
    declared_targets = {}
    formed_orders = {}
    trend_cutoffs = {}
    for i, source_binding in enumerate(study['accounts']):
        binding = dict(source_binding)
        key = binding['input_ref']['sha256']
        input_path = resolve(binding['input_ref'])
        if contract == 'trend_round':
            cutoffs.append(_trend_input_cutoff(input_path, binding['input_ref'], trend_cutoffs))
        else:
            account = parse_json(input_path.read_bytes())['account']
            cutoffs.append(account['sessions'][-1])
        if contract in ('fire_historical_cost', 'dividend_search'):
            member = 'formation.parquet' if contract == 'dividend_search' else f'fire-{i:03}-frozen_targets.parquet'
            path = resolve(proof_files[member])
            if path not in declared_targets:
                declared_targets[path] = pd.read_parquet(path)
            check_stock_targets(account, declared_targets[path], binding['role'], dividend=contract == 'dividend_search')
        if contract == 'trend_round':
            raw_orders = resolve(binding['orders_ref']).read_bytes()
            orders = parse_json(raw_orders)
            require(isinstance(orders, list) and canonical_bytes(orders) == raw_orders, 'invalid_formed_order_bytes')
        else:
            if key not in formed_orders:
                with stage(timer, 'order_stateful_decisions', role=binding['role']):
                    raw = subprocess.check_output([binary, 'form-target-orders', input_path, key])
                orders = parse_json(raw)
                order_file = output / (key + '-orders.json')
                immutable(order_file, orders)
                files.add(order_file)
                formed_orders[key] = reference(order_file)
            order_ref = formed_orders[key]
            require('orders_ref' not in binding or binding['orders_ref'] == order_ref,
                    'formed_orders_differ_from_registered_requests')
            binding['orders_ref'] = order_ref
        row = {k: binding[k] for k in AXES}
        if contract == 'aer_reconstruction':
            target_ref = formation['roles'][row['role']]['frozen_targets']['ref']
            if row['role'] not in declared_targets:
                declared = pd.read_parquet(resolve(target_ref)).set_index('formation_date')
                declared.index = pd.DatetimeIndex(declared.index).as_unit('ns')
                declared_targets[row['role']] = declared
            check_etf_targets(account, declared_targets[row['role']],
                              event_days=event_days if c889 and row['role'] == 'deployed' else None)
        rows.append({**row, 'input_sha256': key, 'orders_ref': binding['orders_ref']})
        bindings.append(binding)
    if formation.get('schema') == 'qr-order-stock-formation-v1':
        formation['accounts'] = bindings
    formation['order_formation_build'] = reference(binary)['sha256']
    immutable(proof_file, formation)
    files.add(proof_file)
    with stage(timer, 'order_input_archive'):
        objects = [target.stage_object(path, reference(path)['sha256']) for path in files]
        target.register_objects(objects)
        sizes = {r['sha256']:r['byte_size'] for r in objects}
        target.resolve_many(sizes, expected_sizes=sizes)
    return {**study, 'accounts': bindings}, reference(proof_file), max(cutoffs), rows
