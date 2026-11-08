"""Trend lane limited pilot (docs/research-framework/trend-pilot-20261108.md): TREND61 on the new path.

The oracle is round 61 as archived: each trial's request, accounts and evaluation restored by SHA
under ROOT/oracle/<trial>. Commands (run from the repository root, PYTHONPATH=src, PYTHONHASHSEED=0):

    freeze   --trial T --output DIR        frozen signal_trend providers for every role of trial T
    targets  --trial T --providers P --output FILE
                                           original providers (isolated, engineering) versus the new
                                           providers: targets, decisions, receipt, implementation, trace
    run      --trial T --arm A|B --output DIR [--providers P] [--processes 2]
                                           compute and evaluate one trial in a new engineering root;
                                           A = archived providers (tools bridge and engine), B = new
    compare  --trial T --run DIR           every role:variant account (8 tables) and the evaluation's
                                           comparisons and checks against the oracle, exact

Plan A phase 1 (record section 11): one frozen provider per trial serves all 8 period cohorts of the
trend v93 coverage policy. The oracle is the period catalog's saved targets and Base accounts, and
the tools bridge with the tools engine on the same cohort admission:

    freeze-period   --trial T --output DIR one frozen provider packet with every role on every cohort
    targets-period  --trial T --providers P --output FILE
                                           every role on every cohort against the saved period target
                                           (same save transforms), or the same refusal for a recorded gap
    accounts-period --trial T --providers P --output FILE [--cohort C]
                                           every prepared role x variant: new provider (src engine) against
                                           the tools bridge on the saved target; native Base tables and audit

No ledger, no central write, no production cache, no research task. A run holds the machine
timing mutex of execution_b3 and pins itself to performance cores (EP-1).
"""
import argparse
import copy
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from execution_b3 import exclusive_timing, stage_profile  # noqa: E402
from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json  # noqa: E402
from quant_research.continuity import execution  # noqa: E402
from quant_research.continuity.contracts import environment_identity, require, runtime_identity, verify_ref  # noqa: E402
from quant_research.core.experiment import canonical_hash  # noqa: E402
from quant_research_signal_runtime import adapter, trend_provider  # noqa: E402
from quant_research_signal_runtime.observation import observe_process  # noqa: E402
from quant_research_signals import trend  # noqa: E402
from quant_research_signals.model import SignalSpec  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'\\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108')
FORMATS = {'admission': {'format': 'json'}, 'runtime': {'format': 'json'}, 'quotes': {'format': 'parquet'},
           'events': {'format': 'json'}, 'calendar': {'format': 'json'}, 'event_proofs': {'format': 'json'}}
LIMITS = ('Original retained-vintage and exposed historical-window restrictions remain.',
          'Engineering pilot: TREND61 reproduction; the src engine has no execution admission yet.')
CLOCK = {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1 09:30'}
SESSION_SELECTION = ('coloss_budget', 'path_jackknife', 'liquidity_recovery', 'gap_risk', 'close_vwap')
TABLES = trend_provider.BASE_TABLES
SCOPE = {'rule': 'signal_limited_adoption_v1', 'lane': trend_provider.LANE, 'capability': 'weights',
         'account_model': 'trend_etf_cash', 'initial_cash': 100_000., 'concurrency': 2,
         'budget_basis': 'trend-pilot-20261108 section 4: 4 GiB process tree, 120 s per role preparation',
         'stop_rule': 'Any non-exact target, decision, receipt, implementation, account table or evaluation '
                      'comparison stops the path; no epsilon and no reselected trial.',
         'limitations': list(LIMITS), 'prepare_seconds': 120, 'process_tree_rss_bytes': 4*2**30,
         'max_rows': 400_000, 'max_sessions': 3000, 'max_definitions': 10}
# The frozen period oracle (record section 11): v93's 8 cohorts, their saved targets and Base accounts.
CATALOG = {'path': r'D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006'
                   r'\trend-period-delivery\catalog.json',
           'sha256': '2e3d9de006334f1d444e212cba61424270d1a6448ad0ad050e5603bdbae6b3ea'}
PERIOD_COHORTS = ('continuous', 'cash_start_2020', 'cash_start_2021', 'cash_start_2022', 'cash_start_2023',
                  'cash_start_2024', 'cash_start_2025', 'cash_start_2026')
# The bridge the period route's PeriodTrend extends (period repo tools/trend_provider.py, same bytes).
TOOLS_BRIDGE = {'path': str(REPO/'tools'/'trend_provider.py'),
                'sha256': 'e25e276f99d39e3483b38af9a9834b93339430896088722e96ad7bfa820cb4ce'}


def oracle(trial):
    return ROOT/'oracle'/trial


def archived_request(trial):
    return read_json(oracle(trial)/'request.json')


def engineering_request(request, providers=None):
    """The archived request as an engineering fixture on the measured code; B swaps in new providers."""
    request = copy.deepcopy(request)
    request['mandate']['purpose'] = 'engineering_fixture'
    if providers is not None:
        request['trial']['candidate'] = providers['candidate']
        request['trial']['controls'] = {name: providers[name] for name in request['trial']['controls']}
        request['mandate']['benchmarks'][request['mandate']['target']] = providers['base']
    request['mandate_sha256'] = canonical_hash(request['mandate'])
    request['runtime'], request['environment'] = runtime_identity(), environment_identity()
    return request


def _reference(ref):
    return trend_provider.reference(verify_ref(ref, REPO))


def admitted_view(gate_ref):
    gate = read_json(verify_ref(gate_ref, REPO))
    runtime = read_json(verify_ref(gate['runtime_ref'], REPO))
    refs = {'admission': _reference(gate_ref), 'runtime': _reference(gate['runtime_ref']),
            **{name: _reference(runtime['sources'][name]) for name in ('quotes', 'events', 'calendar', 'event_proofs')}}
    return gate, adapter.read_inputs(refs, FORMATS, LIMITS)


def archived_providers(request):
    return {'candidate': request['trial']['candidate'], **request['trial']['controls']}


def role_specs(experiment, providers, view, *, window, assets, initial_cash, identities=None, source_gate=None):
    """One single-arm specification per role, named by the archived provider's model.

    A period cohort declares the identity of the configuration its original prepare received
    (``identities``) and that cohort's admission (``source_gate``); otherwise the archived ones.
    """
    bound = adapter.specification_identity(view)
    specs = {}
    for role, provider in providers.items():
        cfg = provider['config']
        params = {'arm': cfg['arm'], 'policy_config_sha256': identities[role] if identities else canonical_hash(cfg),
                  'source_gate_sha256': source_gate or cfg['admission_ref']['sha256']}
        model = cfg.get('model')
        if model in SESSION_SELECTION:
            mechanism = getattr(trend, model)  # one named round 61 rule per model
        elif model in ('breadth_gate', 'low_correlation'):
            mechanism = trend.cross_asset_gate
            params['model'] = model
        elif model in ('path_efficiency', 'relief_downside', 'relief_direction'):
            mechanism = trend.relative_path
            params['model'] = model
        elif model == 'correlation_budget':
            mechanism = trend.allocation
            params.update(model=model, trace=False, daily_parent=cfg.get('daily_parent', False))
        elif model is None:
            mechanism = trend.absolute_momentum
        else:
            raise ValueError('unsupported archived trend mechanism: '+str(model))
        preparation = {'symbols': cfg['symbols'], 'assets': list(assets), 'window': window,
                       'initial_cash': initial_cash, 'features': ()}
        specs[role] = SignalSpec(experiment, mechanism, params, clock=CLOCK, roles=(cfg['arm'],),
                                 limitations=LIMITS, **bound, preparation=adapter.prepare_trend_inputs,
                                 preparation_parameters=preparation)
    return specs


def _base_accounts(base):
    return {variant: {table: _reference(ref) for table, ref in tables.items()} for variant, tables in base.items()}


def freeze(trial, output):
    request = archived_request(trial)
    require(request['execution']['initial_cash'] == SCOPE['initial_cash'], 'archived capital differs')
    _, view = admitted_view(request['trial']['candidate']['config']['admission_ref'])
    specs = role_specs(request['experiment'], archived_providers(request), view, window=request['window'],
                       assets=request['constraints']['assets'], initial_cash=request['execution']['initial_cash'])
    base = request['mandate']['benchmarks'][request['mandate']['target']]['config']['base_accounts']
    output = Path(output)
    providers = trend_provider.freeze({'representative': {'view': view, 'specs': specs, 'base_accounts': _base_accounts(base)}},
                                      scope=SCOPE, destination=output/'provider', source_refs=[view.references['admission']])
    write_json(output/'providers.json', providers)
    return {'trial': trial, 'roles': sorted(providers), 'packet': providers['base']['config']['packet_ref']}


def period_catalog():
    catalog = read_json(verify_ref(CATALOG, REPO))
    require(set(catalog['cohorts']) - {'representative-original-sources'} == set(PERIOD_COHORTS),
            'period catalog cohorts differ from the v93 coverage policy')
    return catalog, read_json(verify_ref(catalog['native_inputs_ref'], REPO))


def period_config(original, cohort, gate, native):
    """The configuration the period target generator gave the original prepare on this cohort.

    tools/research/all-lane-period-coverage-20261006/prepare_trend_period_targets.py: archived refs
    substituted by their local materialized bytes, the cohort admission, and the gate's account ref.
    """
    local = {digest: row['local_ref'] for digest, row in native['files'].items()}

    def substitute(value):
        if isinstance(value, dict):
            if {'path', 'sha256'} <= set(value):
                return local.get(value['sha256'], value)
            return {key: substitute(item) for key, item in value.items()}
        if isinstance(value, list):
            return [substitute(item) for item in value]
        return value
    config = substitute(copy.deepcopy(original['config']))
    config['admission_ref'] = cohort['admission_ref']
    config['account_code_ref'] = next(ref for ref in gate['account_code_refs']
                                      if ref['sha256'] == config['account_code_ref']['sha256'])
    return config


def freeze_period(trial, output):
    """One provider packet for trial T: every role on every v93 cohort, nothing computed."""
    request = archived_request(trial)
    catalog, native = period_catalog()
    item, providers = catalog['items'][trial], archived_providers(request)
    require(set(item['providers']) == set(providers), 'catalog roles differ from the archived trial')
    for role, pid in item['providers'].items():
        require(canonical_hash(providers[role]) == pid == canonical_hash(native['providers'][pid]['original_provider']),
                'catalog provider differs from the archived trial provider', role=role)
    cohorts, identities = {}, {}
    for name in PERIOD_COHORTS:
        cohort = catalog['cohorts'][name]
        gate, view = admitted_view(cohort['admission_ref'])
        dates = view.values['runtime']['dates']
        require(cohort['window'] == {'start': dates[0], 'end': dates[-1]}, 'cohort window differs from its runtime', cohort=name)
        require(gate['initial_cash'] == SCOPE['initial_cash'], 'cohort capital differs', cohort=name)
        ids = {}
        for role, pid in item['providers'].items():
            ids[role] = canonical_hash(period_config(native['providers'][pid]['original_provider'], cohort, gate, native))
            record = cohort['providers'][pid]
            require(record['status'] != 'prepared' or record['config_identity'] == ids[role],
                    'reconstructed period configuration differs from the saved identity', cohort=name, role=role)
        identities[name] = ids
        specs = role_specs(request['experiment'], providers, view, window=cohort['window'], assets=gate['ready_symbols'],
                           initial_cash=gate['initial_cash'], identities=ids, source_gate=cohort['admission_ref']['sha256'])
        cohorts[name] = {'view': view, 'specs': specs, 'base_accounts': _base_accounts(cohort['base_accounts'])}
    output = Path(output)
    frozen = trend_provider.freeze(cohorts, scope=SCOPE, destination=output/'provider',
                                   source_refs=[cohort['view'].references['admission'] for cohort in cohorts.values()])
    write_json(output/'providers.json', frozen)
    write_json(output/'identities.json', {'catalog_ref': CATALOG, 'trial': trial, 'identities': identities})
    return {'trial': trial, 'roles': sorted(frozen), 'cohorts': list(cohorts),
            'packet': frozen['base']['config']['packet_ref']}


def _frames_equal(a, b):
    try:
        pd.testing.assert_frame_equal(a, b, check_exact=True)
        return True
    except AssertionError as error:
        return str(error)[:300]


def targets(trial, providers_path, output):
    """A06: each role's original provider output against the new provider's, field by field."""
    request = engineering_request(archived_request(trial))
    providers = read_json(providers_path)
    new_request = engineering_request(archived_request(trial), providers)
    roles = {'candidate': (request['trial']['candidate'], providers['candidate']),
             **{name: (provider, providers[name]) for name, provider in request['trial']['controls'].items()},
             'base': (request['mandate']['benchmarks'][request['mandate']['target']], providers['base'])}
    result = {}
    for role, (old_provider, new_provider) in roles.items():
        old = execution.provider_call(old_provider, request, REPO)
        new = execution.provider_call(new_provider, new_request, REPO)
        (ot, od), (nt, nd) = (old['targets'], old['details']), (new['targets'], new['details'])
        row = {'targets': _frames_equal(nt, ot), 'decisions': bool(pd.DatetimeIndex(nd['decisions']).equals(
                   pd.DatetimeIndex(od['decisions']))), 'decision_mode': nd.get('decision_mode') == od.get('decision_mode'),
               'implementation': nd.get('implementation') == od.get('implementation'),
               'trace': (_frames_equal(nd['formation_trace'], od['formation_trace'])
                         if 'formation_trace' in od or 'formation_trace' in nd else 'absent in both')}
        if role == 'base':
            # The Base receipt names its own provider configuration; every other column must agree.
            keep = [c for c in od['receipt'].columns if c != 'policy_config_sha256']
            row['receipt'] = _frames_equal(nd['receipt'][keep], od['receipt'][keep])
            row['receipt_note'] = 'policy_config_sha256 names each provider configuration'
        else:
            row['receipt'] = _frames_equal(nd['receipt'], od['receipt'])
        row['exact'] = all(value is True or value == 'absent in both' for key, value in row.items()
                           if key not in ('receipt_note',))
        result[role] = row
    summary = {'schema': 'trend_pilot_targets_v1', 'trial': trial, 'roles': result,
               'exact': all(row['exact'] for row in result.values()),
               'code': {'runtime_sha256': canonical_hash(runtime_identity())},
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), summary)
    return {'trial': trial, 'exact': summary['exact'],
            'failed': {role: row for role, row in result.items() if not row['exact']}}


def _parquet_form(frame):
    """A frame as the period generator stored it: to_parquet(index=False), read back."""
    buffer = io.BytesIO()
    frame.to_parquet(buffer, index=False)
    return pd.read_parquet(io.BytesIO(buffer.getvalue()))


def period_request(request, cohort, gate):
    """The archived trial request as an engineering fixture on one cohort's window and admitted assets."""
    request = engineering_request(request)
    request['window'] = dict(cohort['window'])
    request['constraints'] = {**request['constraints'], 'assets': list(gate['ready_symbols'])}
    return request


def _new_role(provider, request):
    """The new frozen provider through continuity's ordinary call, with the adapter preflight."""
    prepared = execution.provider_call(provider, request, REPO)
    prepared['adapter'].preflight(prepared['targets'], prepared['details'])
    return prepared


def targets_period(trial, providers_path, output):
    """Phase 1 criterion 1: every role on every cohort against the saved period target, field by field.

    The new output passes through the generator's own save transforms (targets with a formation_date
    column and the receipt via parquet without index; the other details via json_value) and is then
    compared with the saved bytes. A recorded source/definition gap must be refused with the same error.
    """
    request, providers = archived_request(trial), read_json(providers_path)
    catalog, _ = period_catalog()
    item = catalog['items'][trial]
    tools = _tools_bridge()
    result, started = {}, time.perf_counter()
    for name in PERIOD_COHORTS:
        cohort = catalog['cohorts'][name]
        gate = read_json(verify_ref(cohort['admission_ref'], REPO))
        cohort_request = period_request(request, cohort, gate)
        rows = {}
        for role, pid in item['providers'].items():
            record = cohort['providers'][pid]
            try:
                new, error = _new_role(providers[role], cohort_request), None
            except Exception as exc:  # recorded either way; a prepared record never accepts one
                new, error = None, exc
            if record['status'] != 'prepared':
                # The saved gap is the original's EvidenceError text "<layer>: <reason>; <context>". The signal
                # kernel raises SignalError(<reason>); the same reason with no context is the same refusal, and
                # the differing exception class is recorded, not hidden.
                layer, rest = record['error'].split(': ', 1)
                reason, context = rest.rsplit('; ', 1)
                reason_new = getattr(error, 'reason', str(error)) if error is not None else None
                row = {'saved': record['status'], 'saved_error': record['error'], 'saved_error_type': record['error_type'],
                       'error_type': type(error).__name__ if error else None, 'error': str(error) if error else None,
                       'same_reason': reason_new == reason and context == '{}' and not getattr(error, 'context', None),
                       'same_exception_class': error is not None and type(error).__name__ == record['error_type']}
                row['exact'] = error is not None and row['same_reason']
                rows[role] = row
                continue
            if error is not None:
                rows[role] = {'saved': 'prepared', 'error_type': type(error).__name__, 'error': str(error), 'exact': False}
                continue
            targets, details = new['targets'], new['details']
            saved_targets = pd.read_parquet(verify_ref(record['target_ref'], REPO))
            saved_receipt = pd.read_parquet(verify_ref(record['receipt_ref'], REPO))
            saved_details = read_json(verify_ref(record['details_ref'], REPO))
            rest = {key: value for key, value in details.items()
                    if key not in ('receipt', 'decisions') and not isinstance(value, pd.DataFrame)}
            stored = json.loads(json.dumps(json_value({**rest, 'decisions': list(details['decisions'])}), allow_nan=False))
            # The generator wrote any formation trace beside the target, but the catalog record references no
            # trace, PeriodTrend never reads one, and the folders were cleaned: it is outside the period oracle
            # (frozen criterion 1). Trace equality stays covered by the single-window check against the live
            # original provider.
            has_trace = isinstance(details.get('formation_trace'), pd.DataFrame)
            row = {'saved': 'prepared',
                   'targets': _frames_equal(_parquet_form(targets.rename_axis('formation_date').reset_index()), saved_targets),
                   'receipt': _frames_equal(_parquet_form(details['receipt']), saved_receipt),
                   'decisions': stored['decisions'] == saved_details['decisions'],
                   'decision_mode': stored.get('decision_mode') == saved_details.get('decision_mode'),
                   'implementation': stored.get('implementation') == saved_details.get('implementation'),
                   'details': stored == saved_details,
                   'trace': 'not in the period oracle (no saved reference)', 'new_trace': has_trace,
                   'implementation_declared': 'implementation' in saved_details}
            row['exact'] = all(row[key] is True for key in ('targets', 'receipt', 'decisions', 'decision_mode',
                                                            'implementation', 'details'))
            rows[role] = row
        # The native Base plans nothing: empty targets on the cohort sessions, one decision per session but the last.
        base = _new_role(providers['base'], cohort_request)
        native = tools.assemble(_bridge_request(cohort, gate, catalog, mode='native'))
        keep = [column for column in native['details']['receipt'].columns if column != 'policy_config_sha256']
        row = {'targets': _frames_equal(base['targets'], native['targets']),
               'decisions': bool(pd.DatetimeIndex(base['details']['decisions']).equals(native['details']['decisions'])),
               'decision_mode': base['details']['decision_mode'] == native['details']['decision_mode'],
               'receipt': _frames_equal(base['details']['receipt'][keep], native['details']['receipt'][keep]),
               'receipt_note': 'policy_config_sha256 names each provider configuration'}
        row['exact'] = all(row[key] is True for key in ('targets', 'decisions', 'decision_mode', 'receipt'))
        rows['base'] = row
        result[name] = rows
    counts = {'prepared_exact': sum(row['exact'] for rows in result.values() for role, row in rows.items()
                                    if role != 'base' and row['saved'] == 'prepared'),
              'prepared': sum(row['saved'] == 'prepared' for rows in result.values() for role, row in rows.items() if role != 'base'),
              'gaps_refused_same': sum(row['exact'] for rows in result.values() for role, row in rows.items()
                                       if role != 'base' and row['saved'] != 'prepared'),
              'gaps': sum(row['saved'] != 'prepared' for rows in result.values() for role, row in rows.items() if role != 'base'),
              'base_exact': sum(rows['base']['exact'] for rows in result.values()), 'cohorts': len(result)}
    summary = {'schema': 'trend_pilot_period_targets_v1', 'trial': trial, 'catalog_ref': CATALOG, 'cohorts': result,
               'counts': counts, 'exact': all(row['exact'] for rows in result.values() for row in rows.values()),
               'seconds': time.perf_counter()-started, 'code': {'runtime_sha256': canonical_hash(runtime_identity())},
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), summary)
    return {'trial': trial, 'exact': summary['exact'], 'counts': counts, 'seconds': summary['seconds'],
            'failed': {f'{name}:{role}': row for name, rows in result.items() for role, row in rows.items() if not row['exact']}}


def _tools_bridge():
    """tools/trend_provider.py, verified by SHA and loaded in isolation (engineering oracle only)."""
    import importlib.util
    path = verify_ref(TOOLS_BRIDGE, REPO)
    spec = importlib.util.spec_from_file_location('_tools_trend_bridge_'+TOOLS_BRIDGE['sha256'][:12], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bridge_request(cohort, gate, catalog, *, mode):
    """The request PeriodTrend builds for its bridge: cohort admission, admitted engine, ready assets."""
    engine = next(ref for ref in gate['account_code_refs'] if ref['sha256'] == catalog['account_code_ref']['sha256'])
    config = {'admission_ref': cohort['admission_ref'], 'account_code_ref': engine, 'mode': mode}
    if mode == 'native':
        config['base_accounts'] = cohort['base_accounts']
    return {'workspace': str(REPO), 'lane': trend_provider.LANE, 'window': dict(cohort['window']),
            'constraints': {'assets': list(gate['ready_symbols'])}, 'execution': {'initial_cash': SCOPE['initial_cash']},
            'config': config}


def _tables_row(new, old):
    row = {'tables': sorted(new) == sorted(old) == sorted(TABLES)}
    for table in TABLES:
        row[table] = _frames_equal(new[table], old[table]) if table in new and table in old else 'missing'
    return row


def accounts_period(trial, providers_path, output, only=None):
    """Phase 1 criteria 2 and 3, per cohort.

    Every prepared role x variant: the new provider replays its own targets with the src engine; the
    tools bridge (tools engine 89659f2e, as PeriodTrend) replays the saved period target. Eight tables
    and the audit must be identical. The native Base: the new provider reads the saved Base tables by
    SHA and audits them with the src engine; the bridge reads the same tables and audits with tools.
    """
    request, providers = archived_request(trial), read_json(providers_path)
    catalog, _ = period_catalog()
    item = catalog['items'][trial]
    tools = _tools_bridge()
    result, seconds = {}, {}
    for name in (only or PERIOD_COHORTS):
        started = time.perf_counter()
        cohort = catalog['cohorts'][name]
        gate = read_json(verify_ref(cohort['admission_ref'], REPO))
        cohort_request = period_request(request, cohort, gate)
        bridge = tools.TrendAccount(_bridge_request(cohort, gate, catalog, mode='weights'))
        rows = {}
        for role, pid in item['providers'].items():
            record = cohort['providers'][pid]
            if record['status'] != 'prepared':
                continue  # refused in targets-period; there is no account to compare
            new = _new_role(providers[role], cohort_request)
            saved = pd.read_parquet(verify_ref(record['target_ref'], REPO)).set_index('formation_date')
            saved.index = pd.to_datetime(saved.index)
            saved = saved.reindex(bridge.sessions)
            decisions = pd.DatetimeIndex(read_json(verify_ref(record['details_ref'], REPO))['decisions'])
            require(set(decisions) <= set(bridge.sessions[:-1]), 'saved formation dates leave the cohort window')
            old_details = {'decisions': decisions, 'decision_mode': 'declared_target_policy'}
            bridge.preflight(saved, old_details)
            for variant, (cost, delay) in trend_provider.VARIANTS.items():
                new_tables, new_audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                                              withdrawal=False, account_id=role)
                old_tables, old_audit = bridge.replay(saved, old_details, cost=cost, delay=delay, withdrawal=False,
                                                      account_id=role)
                row = _tables_row(new_tables, old_tables)
                row['audit'] = new_audit == old_audit
                row['exact'] = all(value is True for value in row.values())
                rows[f'{role}:{variant}'] = row
        base = _new_role(providers['base'], cohort_request)
        native = tools.assemble(_bridge_request(cohort, gate, catalog, mode='native'))
        for variant, (cost, delay) in trend_provider.VARIANTS.items():
            new_tables, new_audit = base['adapter'].replay(base['targets'], base['details'], cost=cost, delay=delay,
                                                           withdrawal=False, account_id='base')
            old_tables, old_audit = native['adapter'].replay(native['targets'], native['details'], cost=cost, delay=delay,
                                                             withdrawal=False, account_id='base')
            row = _tables_row(new_tables, old_tables)
            row['audit'] = new_audit == old_audit
            row['src_audit_passed'] = new_audit.get('status') == 'passed'
            row['exact'] = all(value is True for value in row.values())
            rows[f'base:{variant}'] = row
        result[name] = rows
        seconds[name] = time.perf_counter()-started
    accounts = [row for rows in result.values() for row in rows.values()]
    summary = {'schema': 'trend_pilot_period_accounts_v1', 'trial': trial, 'catalog_ref': CATALOG,
               'tools_bridge': TOOLS_BRIDGE, 'tools_engine': catalog['account_code_ref'],
               'src_engine': {'module': trend_provider.trend_account.__name__,
                              'sha256': file_hash(trend_provider.trend_account.__file__)},
               'cohorts': result, 'exact_accounts': sum(row['exact'] for row in accounts), 'total_accounts': len(accounts),
               'exact': all(row['exact'] for row in accounts), 'seconds': seconds,
               'code': {'runtime_sha256': canonical_hash(runtime_identity())},
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), summary)
    return {'trial': trial, 'exact': summary['exact'], 'accounts': f"{summary['exact_accounts']}/{len(accounts)}",
            'seconds': seconds, 'failed': {f'{name}:{key}': row for name, rows in result.items()
                                           for key, row in rows.items() if not row['exact']}}


def run(trial, arm, output, providers_path=None, processes=2, budget_gib=None):
    exclusive_timing()
    from quant_research.adapters import placement
    from quant_research import runner
    placed = placement.apply()
    budget = runner.AccountWorkers.__init__.__kwdefaults__['budget']
    if processes != runner.ACCOUNT_PROCESSES_ALLOWED or budget_gib is not None:
        # Engineering only, to inform the B8 ruling: research keeps ACCOUNT_PROCESSES_ALLOWED and the
        # 4 GiB budget (record section 8.6). Only this timing process and its workers see the override.
        runner.ACCOUNT_PROCESSES_ALLOWED = processes
        if budget_gib is not None:
            budget = runner.AccountWorkers.__init__.__kwdefaults__['budget'] = int(budget_gib*2**30)
    output = Path(output)
    assert not output.exists(), 'each run uses a new directory and a cold engineering cache'
    assert arm in ('A', 'B') and (arm == 'A') == (providers_path is None), 'B needs the frozen new providers'
    request = engineering_request(archived_request(trial), read_json(providers_path) if providers_path else None)
    output.mkdir(parents=True)
    write_json(output/'request.json', request)
    started, cpu = time.perf_counter(), time.process_time()
    with observe_process(output=output/'observation.json') as measured:
        execution.compute(request, output, REPO)
        computed = time.perf_counter()
        evaluation = execution.evaluate(request, output, REPO)
        finished = time.perf_counter()
    write_json(output/'evaluation.json', evaluation)
    result = {'schema': 'trend_pilot_run_v1', 'trial': trial, 'arm': arm, 'code_root': str(Path(execution.__file__).parents[1]),
              'runtime_identity_sha256': canonical_hash(runtime_identity()), 'environment': environment_identity(),
              'placement': placed, 'processes_allowed': processes, 'budget_bytes': budget,
              'plans': plans(output), 'wall_seconds': finished-started,
              'compute_seconds': computed-started, 'evaluate_seconds': finished-computed,
              'parent_cpu_seconds': time.process_time()-cpu, 'stages': stage_profile(output), 'measurement': measured,
              'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'result.json', result)
    return {k: result[k] for k in ('trial', 'arm', 'wall_seconds', 'compute_seconds', 'evaluate_seconds')} | {
        'plans': {stage: plan['processes'] for stage, plan in result['plans'].items()},
        'peak_rss': measured['peak_process_tree_rss_bytes'], 'status': evaluation['status'],
        'placement': placed.get('status'), 'account_results': result['stages']['account_results']}


def plans(root):
    """The process plan each parallel stage recorded (compute's accounts, evaluate's audits)."""
    found = {}
    for line in (Path(root)/'events.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line) if line.strip() else {}
        if row.get('phase') == 'started' and row.get('stage') in ('parallel_accounts', 'parallel_audits'):
            found[row['stage']] = row['plan']
    return found


def compare(trial, run_root):
    """Every role:variant account's tables and the evaluation, exact against the archived round."""
    original, current = oracle(trial), Path(run_root)
    old_refs = read_json(original/'accounts.json')['accounts']
    new_refs = read_json(current/'accounts.json')['accounts']
    assert set(old_refs) == set(new_refs), 'account roles differ'
    old_store, new_store = RunStore(original), RunStore(current)
    accounts, exact = {}, 0
    for key in sorted(old_refs):
        old, _ = old_store.load_account(old_refs[key]['account_id'], old_refs[key]['identity'], required=True)
        new, _ = new_store.load_account(new_refs[key]['account_id'], new_refs[key]['identity'], required=True)
        row = {'tables': sorted(new) == sorted(old) == sorted(TABLES)}
        for table in TABLES:
            row[table] = _frames_equal(new[table], old[table]) if table in new and table in old else 'missing'
        row['exact'] = all(value is True for value in row.values())
        exact += row['exact']
        accounts[key] = row
    old_eval, new_eval = read_json(original/'evaluation.json'), read_json(current/'evaluation.json')
    evaluation = {name: new_eval[name] == old_eval[name] for name in ('status', 'checks', 'comparisons', 'inference')}
    evaluation['qualification_checks'] = new_eval['qualification'].get('checks') == old_eval['qualification'].get('checks')
    summary = {'schema': 'trend_pilot_compare_v1', 'trial': trial, 'run': str(current), 'accounts': accounts,
               'exact_accounts': exact, 'total_accounts': len(accounts), 'evaluation': evaluation,
               'exact': exact == len(accounts) and all(evaluation.values()),
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(current/'comparison.json', summary)
    return {'trial': trial, 'exact': summary['exact'], 'accounts': f'{exact}/{len(accounts)}', 'evaluation': evaluation,
            'failed': {key: row for key, row in accounts.items() if not row['exact']}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('freeze', 'targets', 'run', 'compare', 'freeze-period', 'targets-period', 'accounts-period'):
        command = commands.add_parser(name)
        command.add_argument('--trial', required=True)
        if name != 'compare':
            command.add_argument('--output', type=Path, required=True)
        if name in ('targets', 'run', 'targets-period', 'accounts-period'):
            command.add_argument('--providers', type=Path, required=name != 'run')
        if name == 'accounts-period':
            command.add_argument('--cohort', action='append', choices=PERIOD_COHORTS,
                                 help='only these cohorts (default: all 8)')
        if name == 'run':
            command.add_argument('--arm', choices=('A', 'B'), required=True)
            command.add_argument('--processes', type=int, default=2,
                                 help='most account processes, engineering only (research keeps the B8 limit)')
            command.add_argument('--budget-gib', type=float, help='engineering-only account memory budget')
        if name == 'compare':
            command.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == 'freeze':
        result = freeze(args.trial, args.output)
    elif args.command == 'targets':
        result = targets(args.trial, args.providers, args.output)
    elif args.command == 'run':
        result = run(args.trial, args.arm, args.output, args.providers, args.processes, args.budget_gib)
    elif args.command == 'freeze-period':
        result = freeze_period(args.trial, args.output)
    elif args.command == 'targets-period':
        result = targets_period(args.trial, args.providers, args.output)
    elif args.command == 'accounts-period':
        result = accounts_period(args.trial, args.providers, args.output, args.cohort)
    else:
        result = compare(args.trial, args.run)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
