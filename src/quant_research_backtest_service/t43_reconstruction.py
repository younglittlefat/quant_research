"""Re-form T43 and its true deployed Base before reading the old account books."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

import pandas as pd

from quant_research import runner
from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.continuity.period_coverage import opening_cash_start
from quant_research.continuity.representative import compare_account_tables
from quant_research.core.evaluation import paired_metrics, session_returns
from quant_research.core.experiment import canonical_hash

from .aer_reconstruction import pinned
from .historical_readback import OriginalTables
from .historical_replay import LEGACY_SCHEMA, _Accounts, _document, _participation, logical_account
from .historical_replay_catalog import historical_catalog_scope
from .historical_trend_legacy import LegacyTrendCampaign
from .historical_trend_signals import TrendPeriodSignals
from .qualification import historical_qualification
from .trend_opening_policy import DEPTH_LIMITATION, ENGINE_SHA256, POLICY, corrected_engine, opening_policy


ITEM = 'T43-CROSSASSET'
DEFINITION = '4790ed9cd73f2aa59c750129e279cc79d2cd1c921787ef909ce8ad870199f6cd'
CLASSIC = 'original'
COHORTS = ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))
ROLES = {'candidate': 'candidate', 'control': 'cash', 'reverse': 'no_trend'}
SCENARIOS = {'normal': (1., 1), 'cost': (2., 1), 'delay': (1., 2)}


def _source(execution, output):
    workspace = Path(execution['workspace']).resolve(strict=True)
    plan = _document(execution['plan_ref'], workspace)
    binding = plan['delivery_contract']
    sessions = binding['sessions']
    experiment, = plan['experiments']
    mode = execution['t43_opening_policy']
    require(execution['schema'] == LEGACY_SCHEMA and execution['cohort'] in COHORTS and mode in (CLASSIC, POLICY)
            and execution['comparison_id'] == f'campaign:{canonical_hash(plan)}:{ITEM}'
            and plan['lane'] == 'trend_following' and plan['initial_cash'] == 100000.
            and experiment['item_id'] == ITEM and plan['historical_supplement']['definitions'] == {ITEM: DEFINITION}
            and plan['research_policy']['role_mapping'] == ROLES
            and plan['source_identities']['original_account'] == ENGINE_SHA256
            and binding['base_provider']['strategy_id'] == 'trend_current_default_family_mix',
            'T43 source contract differs from the admitted strategy')
    jobs = {name: (role, cost, delay, withdrawal) for name, role, cost, delay, withdrawal in plan['account_jobs']}
    expected = {role + ('' if scenario == 'normal' else '_' + scenario): (role, cost, delay, False)
                for role in ROLES for scenario, (cost, delay) in SCENARIOS.items()}
    require(jobs == expected and len(plan['account_jobs']) == len(expected), 'T43 scenarios changed')
    jobs.update({'base:' + name: ('__base__', cost, delay, withdrawal)
                 for name, (role, cost, delay, withdrawal) in expected.items() if role == 'candidate'})
    request = {'lane': plan['lane'], 'window': {'start': sessions[0], 'end': sessions[-1]},
               'execution': {'initial_cash': plan['initial_cash']}, 'experiment': experiment}
    source = LegacyTrendCampaign(plan, request, binding['base_provider'], workspace, output)
    source._load('PeriodTrend', verify_context_refs=False)
    require(source.cohort == execution['cohort'], 'T43 cohort labels differ')
    return source, jobs


def _form(source, execution):
    signals = TrendPeriodSignals(source, 'PeriodTrend')
    declarations = {}
    for role, actual in ROLES.items():
        pid = source.row['providers'][actual]
        require(source.period['providers'][pid]['status'] == 'prepared', 'T43 formation was not admitted', role=role)
        targets, details, provenance = signals.source_preparation(actual, pid)
        targets = targets.rename_axis('formation_date')
        source.account.preflight(targets, details)
        declarations[role] = source.account, targets, details, provenance

    memo = read_json(pinned(execution['t43_fresh_scans_ref']))
    require(memo['schema'] == 'trend_fresh_native_scans_v1' and memo['runtime_ref'] == source.protocol['runtime_ref'],
            'T43 fresh Base scan source differs')
    identity = read_json(pinned(memo['scan_identity_ref']))
    require(identity['sha256'] == memo['scan_ref']['sha256']
            and identity['runtime_sha256'] == memo['runtime_ref']['sha256'], 'T43 fresh Base scan binding differs')
    scan_path = pinned(memo['scan_ref'])
    dates = pd.read_parquet(scan_path, columns=['formation_date']).formation_date.tolist()
    require(dates == source.protocol['cohorts']['continuous'][:-1] and identity['dates'] == len(dates),
            'T43 fresh Base scans do not cover the frozen full formation calendar')
    scratch = source._runtime(fresh_scans={'new-scans.parquet': memo['scan_ref'],
                                          'new-scans-identity.json': memo['scan_identity_ref']})
    base, targets, details = source._base(runtime=scratch)
    base.preflight(targets, details)
    require(base.initial_cash == source.account.initial_cash == 100000.
            and base.sessions.equals(source.account.sessions)
            and base.session['initial_positions'] == source.account.session['initial_positions'] == {},
            'T43 independently funded account calendars or opening states differ')
    declarations['__base__'] = base, targets, details, {
        'deployed_boundary': source.protocol['stateful_boundary_ref']['sha256'],
        'deployed_protocol': source.catalog['base_protocol_ref']['sha256'],
        'deployed_runtime': memo['runtime_ref']['sha256'], 'fresh_deployed_scans': memo['scan_ref']['sha256']}
    if execution['t43_opening_policy'] == POLICY:
        for account, quotes in ((source.account, source.account.quotes), (base, base.replay_inputs[2])):
            account.engine = corrected_engine(account.engine, opening_policy(quotes, account.sessions))
    return declarations


def _formation_files(output, declarations, *, verifying=False):
    folder = output / 'formations'
    folder.mkdir(exist_ok=True)
    refs = {}
    for role, (_, targets, details, provenance) in declarations.items():
        role_files = {'targets': targets.reset_index(), 'receipt': details['receipt']}
        files = {}
        for name, frame in role_files.items():
            path = folder / f'{role}-{name}.parquet'
            if verifying:
                pd.testing.assert_frame_equal(pd.read_parquet(path), frame, check_exact=True)
            else:
                frame.to_parquet(path, index=False)
            files[name] = {'path': path.relative_to(output).as_posix(), 'sha256': file_hash(path)}
        refs[role] = {'files': files, 'sources': provenance, 'decision_dates': [str(day.date()) for day in details['decisions']]}
    return refs


def _account_identity(account, targets, details, provenance, execution, options):
    replay_code = Path(account.replay.__func__.__code__.co_filename)
    audit_code = Path(account.audit.__func__.__code__.co_filename)
    files = {**runner.computation_identity(account), **provenance,
             'account_adapter': file_hash(replay_code), 'account_auditor': file_hash(audit_code),
             't43_service_driver': file_hash(__file__), 't43_account_engine': ENGINE_SHA256,
             't43_opening_policy': canonical_hash(execution['t43_opening_policy'])}
    if execution['t43_opening_policy'] == POLICY:
        files['t43_order_admission'] = file_hash(Path(corrected_engine.__code__.co_filename))
    return json_value(runner.account_identity(account, targets, details, **options, computation_files=files))


def replay(execution, output):
    start, cpu = perf_counter(), process_time()
    store = RunStore(output)
    with TemporaryDirectory(prefix='t43-pinned-replay-inputs-') as inputs, historical_catalog_scope(execution):
        source, jobs = _source(execution, Path(inputs) / 'attempt')
        declarations = _form(source, execution)
        formations = _formation_files(output, declarations)
        write_json(output / 'formations.json', formations)
        accounts = {}
        for name, (role, cost, delay, withdrawal) in jobs.items():
            account, targets, details, provenance = declarations[role]
            options = dict(cost=cost, delay=delay, withdrawal=withdrawal)
            identity = _account_identity(account, targets, details, provenance, execution, options)
            aid = canonical_hash(identity)
            tables, audit = account.replay(targets, details, account_id=aid, **options)
            require(set(tables) == set(account.account_tables) and audit['status'] == 'passed'
                    and opening_cash_start(tables, identity), 'T43 independent opening cash or audited books differ', role=name)
            store.save_account(aid, tables, identity, audit)
            path = output / 'accounts' / aid / 'manifest.json'
            accounts[name] = {'account_id': aid, 'identity': identity, 'manifest_sha256': file_hash(path)}
        require(len({ref['account_id'] for ref in accounts.values()}) == len(jobs), 'T43 logical accounts were aliased')
    return {'execution_sha256': canonical_hash(execution), 'accounts': accounts, 'formations': formations,
            'new_accounts': len(accounts), 'reused_verified_accounts': 0,
            'replay_input': 'source_reconstruction', 'formation_source': 'archived_formula_and_raw_market',
            'wall_seconds': perf_counter() - start, 'cpu_seconds': process_time() - cpu}


def _check_formations(source, declarations):
    for role, (_, targets, details, _) in declarations.items():
        if role == '__base__':
            continue
        old_targets, old_details = source.account.targets(ITEM, source.plan['target_directions'][role])
        pd.testing.assert_frame_equal(targets, old_targets, check_exact=True)
        pd.testing.assert_frame_equal(details['receipt'], old_details['receipt'], check_exact=True)
        require(pd.DatetimeIndex(details['decisions']).equals(old_details['decisions']),
                'T43 original decision dates differ from the independent source replay', role=role)


def _compare_original(workload, origins, name, aid, identity, tables, independent):
    original = workload.gold[name]
    folder, old_manifest, _ = workload.original_manifest(name)
    old = origins.account(folder, old_manifest, workload.workspace)
    exact = compare_account_tables(tables, old, account_id=aid, identity=identity,
                                   reference_id=original['account_id'], reference_identity=original['identity'])
    independent = _participation(tables, independent, original['identity'])
    require(independent == old_manifest['audit'], 'T43 original complete independent audit differs', role=name)
    return f'verification-{original["account_id"]}.json', {
        'original_account_id': original['account_id'], 'original_manifest_sha256': original['manifest_sha256'],
        'new_account_id': aid, 'exact_table_comparison': exact, 'independent_audit': independent}


def verify(execution, output, receipt):
    start, cpu = perf_counter(), process_time()
    require(receipt['execution_sha256'] == canonical_hash(execution), 'T43 replay belongs to another plan')
    classic = execution['t43_opening_policy'] == CLASSIC
    store = RunStore(output)
    accounts, returns, activity = [], {}, {}
    with TemporaryDirectory(prefix='t43-pinned-audit-inputs-') as inputs, historical_catalog_scope(execution):
        source, jobs = _source(execution, Path(inputs) / 'attempt')
        declarations = _form(source, execution)
        formations = _formation_files(output, declarations, verifying=True)
        require(formations == receipt['formations'] == read_json(output / 'formations.json')
                and set(jobs) == set(receipt['accounts']), 'T43 sealed source formations or replay matrix changed')
        # Historical calculated output is first opened in this phase, after the worker signs the replay checkpoint.
        _check_formations(source, declarations)
        origins = OriginalTables() if classic else None
        workload = _Accounts(execution, output, original_tables=origins) if classic else None
        for name, (role, cost, delay, withdrawal) in jobs.items():
            account, targets, details, provenance = declarations[role]
            options = dict(cost=cost, delay=delay, withdrawal=withdrawal)
            identity = _account_identity(account, targets, details, provenance, execution, options)
            aid = canonical_hash(identity)
            relative = Path('accounts') / aid
            require(receipt['accounts'][name] == {'account_id': aid, 'identity': identity,
                    'manifest_sha256': file_hash(output / relative / 'manifest.json')}, 'T43 audited account identity changed', role=name)
            fresh, manifest = store.load_account(aid, identity, required=True)
            independent = json_value(account.audit(fresh, targets, cost))
            require(independent == manifest['audit'] and independent['status'] == 'passed'
                    and opening_cash_start(fresh, identity), 'T43 independent persisted audit differs', role=name)
            if classic:
                report, verification = _compare_original(workload, origins, name, aid, identity, fresh, independent)
            else:
                report, verification = 'verification.json', {'new_account_id': aid, 'independent_audit': independent}
            write_json(output / relative / report, verification)
            files = [(relative / member).as_posix() for member in ('manifest.json', report)]
            files.extend((relative / ref['file']).as_posix() for ref in manifest['tables'].values())
            logical_role, scenario = logical_account(name, source.plan)
            accounts.append({'role': logical_role, 'cohort': execution['cohort'], 'scenario': scenario,
                             'computation_id': aid, 'evidence': files})
            returns[name] = session_returns(fresh['daily_equity'], account.sessions)
            fills = fresh['fills']
            activity[name] = {'orders': len(fills), 'filled_orders': int(fills.fill_quantity.ne(0).sum()),
                              'opening_reasons': fills.reason.value_counts().to_dict(),
                              'first_cash': float(fresh['daily_account'].cash_before.iloc[0]),
                              'last_nav': float(fresh['daily_account'].reported_nav.iloc[-1])}
        span = {'start': source.request['window']['start'], 'end': source.request['window']['end'],
                'sessions': len(source.account.sessions), 'initial_cash': source.account.initial_cash}
        metrics, cohorts = {}, {}
        for name, (role, cost, delay, withdrawal) in jobs.items():
            if role != 'candidate':
                candidate, = [key for key, options in jobs.items() if options == ('candidate', cost, delay, withdrawal)]
                metrics[name] = paired_metrics(returns[candidate], returns[name])
                cohorts[name] = span
        evaluation = {'comparisons': metrics, 'cohorts': cohorts, 'activity': activity,
                      'opening_policy': execution['t43_opening_policy'], 'formations': formations,
                      'fresh_scans_ref': execution['t43_fresh_scans_ref']}
        if classic:
            review = _document(execution['economic_review_ref'], workload.workspace)
            require(review['complete'] and review['comparison_id'] == execution['comparison_id']
                    and json_value(metrics) == review['comparisons'] and cohorts == review['cohorts'],
                    'T43 original economic comparison differs')
            qualification = historical_qualification(source.plan, list(workload.gold.values()))
            qualification['limitations']['opening_full_session_bar_lookahead'] = {
                'status': 'confirmed', 'original_accounts_proven': len(accounts), 'original_accounts_unproven': 0,
                'proof_sha256': [ENGINE_SHA256]}
            evaluation.update(original_review_sha256=execution['economic_review_ref']['sha256'], qualification=qualification)
        else:
            evaluation['qualification'] = {
                'schema': 'qr-backtest-qualification-v1', 'basis': 'historical_opening_price_proxy',
                'production_adoption_certified': False, 'live_opening_tradability_certified': False,
                'limitations': [DEPTH_LIMITATION, 'point_in_time_first_release_unverified', 'historically_exposed_window']}
    write_json(output / 'evaluation.json', evaluation)
    return {'audit_version': 'historical_exact_native_v1' if classic else 't43_observed_open_v1',
            'accounts': accounts, 'evaluation': evaluation,
            'wall_seconds': perf_counter() - start, 'cpu_seconds': process_time() - cpu}
