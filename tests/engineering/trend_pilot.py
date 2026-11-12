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
    golden-period   --output DIR           once, on the phase 1 code: every distinct provider x cohort x variant
                                           account (proven equal to the tools bridge) saved with SHA, plus the
                                           Base's src audits; the oracle for later regressions (section 13)
    check-period    --trial T --providers P --golden DIR --output FILE
                                           one pass, no tools oracle: targets as targets-period, then every
                                           account's tables and audit against the golden accounts

Execution skeleton 3b-3/3b-4 (skeleton record section 7.4): the trial as campaigns through the
lane-neutral cohort batch, each cohort one ProviderCampaign over its frozen role providers:

    campaign         --trial T --providers P --output DIR      the single window (P from freeze)
    campaign-period  --trial T --providers P --output DIR [--level pooled]
                                           every v93 cohort (P from freeze-period); pooled freezes the
                                           batch gate receipt first
    ordinary-period  --trial T --providers P --output DIR      compute and evaluate on each prepared cohort
    compare-campaign --trial T --campaign DIR --run DIR         books and evaluation against the ordinary path
    check-campaign-period --trial T --campaign DIR --golden G   books against the golden accounts, gate counts
                                           against the saved targets-only counts
    public-campaign --output DIR [--golden G] [--processes 2]
                                           the real CLOSE-VWAP/2023 public declaration, Source85 Base and
                                           qualification on a NAS SQLite engineering ledger; 21 books
                                           against golden1, three Base NI aliases, then zero-replay resume

The engineering gate has minimum 0: it records counts and stops nothing (an ordinary trial has no gate).

The public-campaign command uses an isolated SQLite ledger and API-compatible research-scoped
session whose mandate purpose is engineering_fixture. It proves one historical cohort's campaign
registration and delivery; it does not establish the formal eight-cohort research admission.
Other pilot commands use no ledger. No command writes central state or production cache. A run holds the machine
timing mutex of execution_b3 and pins itself to performance cores (EP-1).
"""
import argparse
import copy
from contextlib import contextmanager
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
    roles = providers['representative']
    return {'trial': trial, 'roles': sorted(roles), 'packet': roles['base']['config']['packet_ref']}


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
    return {'trial': trial, 'roles': sorted(frozen[PERIOD_COHORTS[0]]), 'cohorts': list(frozen),
            'packet': frozen[PERIOD_COHORTS[0]]['base']['config']['packet_ref']}


def _frames_equal(a, b):
    try:
        pd.testing.assert_frame_equal(a, b, check_exact=True)
        return True
    except AssertionError as error:
        return str(error)[:300]


def targets(trial, providers_path, output):
    """A06: each role's original provider output against the new provider's, field by field."""
    request = engineering_request(archived_request(trial))
    providers = read_json(providers_path)['representative']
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


def _role_targets(provider, request, record):
    """Prepare one role once; its row against the saved period record. Returns (prepared or None, row)."""
    try:
        new, error = _new_role(provider, request), None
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
        return None, row
    if error is not None:
        return None, {'saved': 'prepared', 'error_type': type(error).__name__, 'error': str(error), 'exact': False}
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
    return new, row


def _base_targets_row(base, native):
    """The native Base plans nothing: empty targets on the cohort sessions, one decision per session but the last."""
    keep = [column for column in native['details']['receipt'].columns if column != 'policy_config_sha256']
    row = {'targets': _frames_equal(base['targets'], native['targets']),
           'decisions': bool(pd.DatetimeIndex(base['details']['decisions']).equals(native['details']['decisions'])),
           'decision_mode': base['details']['decision_mode'] == native['details']['decision_mode'],
           'receipt': _frames_equal(base['details']['receipt'][keep], native['details']['receipt'][keep]),
           'receipt_note': 'policy_config_sha256 names each provider configuration'}
    row['exact'] = all(row[key] is True for key in ('targets', 'decisions', 'decision_mode', 'receipt'))
    return row


def _target_counts(result):
    roles = [row for rows in result.values() for role, row in rows.items() if role != 'base']
    return {'prepared_exact': sum(row['exact'] for row in roles if row['saved'] == 'prepared'),
            'prepared': sum(row['saved'] == 'prepared' for row in roles),
            'gaps_refused_same': sum(row['exact'] for row in roles if row['saved'] != 'prepared'),
            'gaps': sum(row['saved'] != 'prepared' for row in roles),
            'base_exact': sum(rows['base']['exact'] for rows in result.values()), 'cohorts': len(result)}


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
            new, rows[role] = _role_targets(providers[name][role], cohort_request, cohort['providers'][pid])
        base = _new_role(providers[name]['base'], cohort_request)
        rows['base'] = _base_targets_row(base, tools.assemble(_bridge_request(cohort, gate, catalog, mode='native')))
        result[name] = rows
    counts = _target_counts(result)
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
            new = _new_role(providers[name][role], cohort_request)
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
        base = _new_role(providers[name]['base'], cohort_request)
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


TRIALS = ('TREND61-CLOSE-VWAP', 'TREND61-COLOSS-BUDGET-REPAIR1', 'TREND61-GAP-RISK', 'TREND61-LIQUIDITY-RECOVERY',
          'TREND61-PATH-JACKKNIFE')
PHASE1 = {'commit': '9df1c2b72', 'archive_receipt_sha256': 'be9e786aa5184c7ebaeaa457b65c089322b3d5278e360dc2686a0d51d039189a'}


def _jsonish(value):
    return json.loads(json.dumps(json_value(value), sort_keys=True, allow_nan=False))


def _golden_name(cohort, pid, variant):
    return f'{cohort}--{pid[:32]}--{variant}'


def golden_period(output):
    """Phase 2's account oracle, written once with the phase 1 code (record section 13).

    The phase 1 frozen packets under ROOT/period1 replay every distinct provider x cohort x variant with the
    src engine; record section 12 proved these accounts exact against the tools bridge. Tables and audit are
    saved through RunStore (bytes and SHA per table). Accounts carry no role name, so one copy serves every
    trial using that provider. The Base keeps the saved catalog tables; its src audit is saved per cohort.
    It runs only on the phase 1 tree (2e18d5e97 or earlier): its packets predate per-cohort providers.
    """
    output = Path(output)
    require(not output.exists(), 'golden root already exists')
    catalog, _ = period_catalog()
    pids = {pid for trial in TRIALS for pid in catalog['items'][trial]['providers'].values()}
    require(len({pid[:32] for pid in pids}) == len(pids), 'golden account names collide')
    store = RunStore(output)
    accounts, base_audits, started = {}, {}, time.perf_counter()
    for trial in TRIALS:
        providers, request, item = read_json(ROOT/'period1'/trial/'providers.json'), archived_request(trial), catalog['items'][trial]
        for name in PERIOD_COHORTS:
            cohort = catalog['cohorts'][name]
            gate = read_json(verify_ref(cohort['admission_ref'], REPO))
            cohort_request = period_request(request, cohort, gate)
            for role, pid in item['providers'].items():
                if cohort['providers'][pid]['status'] != 'prepared' or f'{name}/{pid}' in accounts:
                    continue
                new = _new_role(providers[role], cohort_request)
                names = {}
                for variant, (cost, delay) in trend_provider.VARIANTS.items():
                    tables, audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                                          withdrawal=False, account_id=role)
                    names[variant] = _golden_name(name, pid, variant)
                    store.save_account(names[variant], tables, {'cohort': name, 'provider_id': pid, 'variant': variant,
                                                                'window': cohort['window']}, audit)
                accounts[f'{name}/{pid}'] = {'cohort': name, 'provider_id': pid, 'first_trial': trial, 'role': role,
                                             'accounts': names}
            if name not in base_audits:
                base = _new_role(providers['base'], cohort_request)
                base_audits[name] = {variant: _jsonish(base['adapter'].replay(
                    base['targets'], base['details'], cost=cost, delay=delay, withdrawal=False, account_id='base')[1])
                    for variant, (cost, delay) in trend_provider.VARIANTS.items()}
    manifest = {'schema': 'trend_pilot_period_golden_v1', 'catalog_ref': CATALOG, 'phase1': PHASE1,
                'basis': 'Phase 1 code and frozen packets; these accounts were proven exact against the tools bridge '
                         'with the tools engine (record section 12). Same code and inputs replay identically.',
                'providers': {trial: trend_provider.reference(ROOT/'period1'/trial/'providers.json') for trial in TRIALS},
                'runtime_sha256': canonical_hash(runtime_identity()), 'accounts': accounts, 'base_audits': base_audits,
                'seconds': time.perf_counter()-started, 'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'golden.json', manifest)
    return {'accounts': len(accounts)*3, 'distinct_provider_cohorts': len(accounts), 'base_cohorts': len(base_audits),
            'seconds': manifest['seconds'], 'golden_ref': trend_provider.reference(output/'golden.json')}


def check_period(trial, providers_path, golden, output):
    """Phase 1's criteria in one pass against the golden accounts, with no tools oracle (record section 13).

    Every role on every cohort is prepared once: targets against the saved period record (or the same
    refusal), then each variant's 8 tables and audit against the golden account. The Base: targets as
    the bridge declares them, the frozen table SHAs equal to the catalog's, and the src audit to the golden.
    """
    request, providers = archived_request(trial), read_json(providers_path)
    catalog, _ = period_catalog()
    item, tools = catalog['items'][trial], _tools_bridge()
    root = Path(golden)
    manifest, store = read_json(root/'golden.json'), RunStore(root)
    require(manifest['catalog_ref'] == CATALOG and manifest['phase1'] == PHASE1, 'golden accounts belong to another oracle')
    result, accounts, seconds = {}, {}, {}
    for name in PERIOD_COHORTS:
        started = time.perf_counter()
        cohort = catalog['cohorts'][name]
        gate = read_json(verify_ref(cohort['admission_ref'], REPO))
        cohort_request = period_request(request, cohort, gate)
        rows, account_rows = {}, {}
        for role, pid in item['providers'].items():
            new, rows[role] = _role_targets(providers[name][role], cohort_request, cohort['providers'][pid])
            if new is None:
                continue
            golden_row = manifest['accounts'][f'{name}/{pid}']
            for variant, (cost, delay) in trend_provider.VARIANTS.items():
                tables, audit = new['adapter'].replay(new['targets'], new['details'], cost=cost, delay=delay,
                                                      withdrawal=False, account_id=role)
                gold, gold_manifest = store.load_account(golden_row['accounts'][variant], required=True)
                row = _tables_row(tables, gold)
                row['audit'] = _jsonish(audit) == gold_manifest['audit']
                row['exact'] = all(value is True for value in row.values())
                account_rows[f'{role}:{variant}'] = row
        base = _new_role(providers[name]['base'], cohort_request)
        rows['base'] = _base_targets_row(base, tools.assemble(_bridge_request(cohort, gate, catalog, mode='native')))
        for variant, (cost, delay) in trend_provider.VARIANTS.items():
            tables, audit = base['adapter'].replay(base['targets'], base['details'], cost=cost, delay=delay,
                                                   withdrawal=False, account_id='base')
            frozen, saved = base['adapter'].base_accounts[variant], cohort['base_accounts'][variant]
            row = {'tables': sorted(tables) == sorted(TABLES) == sorted(frozen) == sorted(saved),
                   'table_sha': all(frozen[table]['sha256'] == saved[table]['sha256'] for table in TABLES),
                   'audit': _jsonish(audit) == manifest['base_audits'][name][variant],
                   'src_audit_passed': audit.get('status') == 'passed'}
            row['exact'] = all(value is True for value in row.values())
            account_rows[f'base:{variant}'] = row
        result[name], accounts[name], seconds[name] = rows, account_rows, time.perf_counter()-started
    flat = [row for rows in accounts.values() for row in rows.values()]
    summary = {'schema': 'trend_pilot_period_check_v1', 'trial': trial, 'catalog_ref': CATALOG,
               'golden_ref': trend_provider.reference(root/'golden.json'), 'targets': result, 'accounts': accounts,
               'counts': {**_target_counts(result), 'exact_accounts': sum(row['exact'] for row in flat),
                          'total_accounts': len(flat)},
               'exact': all(row['exact'] for rows in result.values() for row in rows.values()) and
                        all(row['exact'] for row in flat),
               'seconds': seconds, 'code': {'runtime_sha256': canonical_hash(runtime_identity())},
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), summary)
    return {'trial': trial, 'exact': summary['exact'], 'counts': summary['counts'],
            'seconds': round(sum(seconds.values()), 1),
            'failed': {**{f'{n}:{r}': row for n, rows in result.items() for r, row in rows.items() if not row['exact']},
                       **{f'{n}:{k}': row for n, rows in accounts.items() for k, row in rows.items() if not row['exact']}}}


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
    request = engineering_request(archived_request(trial),
                                  read_json(providers_path)['representative'] if providers_path else None)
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


# Execution skeleton 3b-3/3b-4 (skeleton record section 7.4): the same trial through the lane-neutral cohort
# batch and runner.run_campaign, each cohort one ProviderCampaign over its frozen role providers.

GATE_COHORTS = PERIOD_COHORTS[1:]  # the seven non-overlapping empty-start years; 'continuous' overlaps them


def _gate_pair(request):
    controls = request['trial']['controls']
    return 'control:'+('direct_parent' if 'direct_parent' in controls else 'parent7')


def engineering_spec(request, level):
    """Engineering only, not a research decision: the ordinary trial has no evidence gate, so the
    minimum is 0 and every count is recorded without stopping anything. The pair is the declared
    direct parent where the trial has one, else parent7; pooled over the seven cash-start years."""
    from quant_research.core import evaluation
    gate = {'rule': evaluation.TARGET_DIFFERENCE_GATE, 'pair': ['candidate', _gate_pair(request)], 'minimum': 0,
            'above': 1e-8, 'level': level, 'on_shortfall': 'stop'}
    if level == 'pooled':
        gate['cohorts'] = list(GATE_COHORTS)
    return {'schema': evaluation.CAMPAIGN_SPEC_SCHEMA, 'evaluator': 'benchmark_trial_v1', 'gate': gate}


def campaign_request(trial, providers, cohort=None):
    """The archived trial on the new frozen providers as an engineering fixture; on a period cohort when named."""
    request = engineering_request(archived_request(trial), providers)
    if cohort is not None:
        catalog, _ = period_catalog()
        row = catalog['cohorts'][cohort]
        gate = read_json(verify_ref(row['admission_ref'], REPO))
        request['window'] = dict(row['window'])
        request['constraints'] = {**request['constraints'], 'assets': list(gate['ready_symbols'])}
    return request


class TrendBatch:
    """The engineering trend binding of quant_research.continuity.cohort_batch: no ledger, no release check."""

    def __init__(self, trial, providers, spec, *, period):
        self.trial, self.providers, self.spec, self.period = trial, providers, spec, period
        self.item = archived_request(trial)['experiment']['item_id']
        self.catalog = period_catalog()[0] if period else None
        self.rows, self._units = {}, {}

    def request(self, cohort):
        return campaign_request(self.trial, self.providers[cohort], cohort if self.period else None)

    def gap(self, cohort):
        """A recorded candidate gap, refused again for the same reason; None when the candidate prepares."""
        if not self.period:
            return None
        pid = self.catalog['items'][self.trial]['providers']['candidate']
        record = self.catalog['cohorts'][cohort]['providers'][pid]
        if record['status'] == 'prepared':
            return None
        _, row = _role_targets(self.providers[cohort]['candidate'], self.request(cohort), record)
        require(row['exact'], 'a recorded gap was not refused for the same reason', cohort=cohort, row=row)
        return record['status']

    def verify(self):
        return None

    def root(self, key, spec):
        return self.output/key[1]

    def unit(self, key):
        request = self.request(key[1])
        roles = execution.definitions(request)
        self._units[key] = (request, roles)
        return ({'providers': roles, 'request': request},
                {role: (provider, request, str(REPO), role) for role, provider in roles.items()})

    def options(self, key, spec):
        return {'engineering_fixture': True}

    def prepare(self, key, store):
        from quant_research.continuity.provider_campaign import ProviderCampaign
        request, roles = self._units.pop(key)
        started = time.perf_counter()
        adapter = ProviderCampaign(roles, request, REPO, evaluation_spec=self.spec, trial_kind=request['trial']['kind'])
        self.rows.setdefault(key[1], {})['prepare_seconds'] = time.perf_counter()-started
        return adapter, None

    def gate_count(self, key):
        from quant_research.core import evaluation
        request = self.request(key[1])
        gap = self.gap(key[1])
        if gap is not None:
            return {'window': request['window'], 'gap': gap}
        rule = self.spec['gate']
        roles = execution.definitions(request)
        started = time.perf_counter()
        targets = {}
        for role in rule['pair']:
            prepared = execution.prepare(roles[role], request, REPO, role=role)
            targets[role] = (prepared['targets'], prepared['details'])
        count = evaluation.CAMPAIGN_GATES[rule['rule']][0](targets, targets['candidate'][1]['decisions'], rule)
        self.rows.setdefault(key[1], {})['gate_count_seconds'] = time.perf_counter()-started
        return {'window': request['window'], 'count': count}

    def receipt_root(self, item):
        return self.output/'gate'


def run_campaigns(trial, providers_path, output, *, period, level='per_cohort', processes=2):
    """The trial's campaigns through the lane-neutral batch: every period cohort, or the single window."""
    exclusive_timing()
    from quant_research.adapters import placement
    from quant_research.continuity import cohort_batch
    from quant_research.runner import AccountWorkers, run_campaign
    placed = placement.apply()
    output = Path(output)
    assert not output.exists(), 'each run uses a new directory and a cold engineering cache'
    output.mkdir(parents=True)
    providers = read_json(providers_path)
    spec = engineering_spec(archived_request(trial), level)
    binding = TrendBatch(trial, providers, spec, period=period)
    binding.output = output
    keys = [(binding.item, cohort) for cohort in (PERIOD_COHORTS if period else ('representative',))]
    started, cpu = time.perf_counter(), time.process_time()
    receipts, gaps = None, {}
    if level == 'pooled':
        receipts = cohort_batch.pooled_receipts(keys, binding, spec['gate'])
        gaps = {cohort: row['gap'] for cohort, row in receipts[binding.item]['receipt']['cohorts'].items() if 'gap' in row}
        pending = keys
    else:
        gaps = {cohort: gap for _, cohort in keys if (gap := binding.gap(cohort)) is not None}
        pending = [key for key in keys if key[1] not in gaps]
    gated = time.perf_counter()

    def campaign(adapter, root, **options):
        began = time.perf_counter()
        result = run_campaign(adapter, root, **options)
        binding.rows.setdefault(Path(root).name, {})['campaign_seconds'] = time.perf_counter()-began
        return result
    measured = cohort_batch.dispatch(pending, {}, binding, processes=processes,
                                     observe=lambda: observe_process(output=output/'observation.json'),
                                     budget_bytes=SCOPE['process_tree_rss_bytes'], workers=AccountWorkers,
                                     campaign=campaign, receipts=receipts)
    finished = time.perf_counter()
    summary = {'schema': 'trend_pilot_campaign_v1', 'trial': trial, 'item': binding.item, 'period': period,
               'evaluation_spec': spec, 'providers_ref': trend_provider.reference(providers_path),
               'code_root': str(Path(execution.__file__).parents[1]),
               'runtime_identity_sha256': canonical_hash(runtime_identity()), 'placement': placed,
               'account_processes': processes, 'gaps': gaps, 'cohorts': binding.rows,
               'gate': cohort_batch.receipt_decisions(receipts) if receipts else None,
               'gate_seconds': gated-started, 'wall_seconds': finished-started,
               'parent_cpu_seconds': time.process_time()-cpu, 'stages': stage_profile(output), 'measurement': measured,
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'result.json', summary)
    return {k: summary[k] for k in ('trial', 'wall_seconds', 'gate_seconds', 'gaps', 'gate')} | {
        'campaigns': sum('campaign_seconds' in row for row in binding.rows.values()),
        'peak_rss': measured['peak_process_tree_rss_bytes'], 'placement': placed.get('status')}


def ordinary_period(trial, providers_path, output):
    """The ordinary trial path (compute, evaluate) on each prepared period cohort: the oracle and the baseline."""
    exclusive_timing()
    from quant_research.adapters import placement
    placed = placement.apply()
    output = Path(output)
    assert not output.exists(), 'each run uses a new directory and a cold engineering cache'
    providers = read_json(providers_path)
    binding = TrendBatch(trial, providers, None, period=True)
    output.mkdir(parents=True)
    rows, started = {}, time.perf_counter()
    with observe_process(output=output/'observation.json') as measured:
        for cohort in PERIOD_COHORTS:
            if binding.gap(cohort) is not None:
                continue
            request = binding.request(cohort)
            root = output/cohort
            root.mkdir()
            write_json(root/'request.json', request)
            began = time.perf_counter()
            execution.compute(request, root, REPO)
            computed = time.perf_counter()
            write_json(root/'evaluation.json', execution.evaluate(request, root, REPO))
            rows[cohort] = {'compute_seconds': computed-began, 'evaluate_seconds': time.perf_counter()-computed}
    summary = {'schema': 'trend_pilot_ordinary_period_v1', 'trial': trial, 'providers_ref': trend_provider.reference(providers_path),
               'runtime_identity_sha256': canonical_hash(runtime_identity()), 'placement': placed, 'cohorts': rows,
               'wall_seconds': time.perf_counter()-started, 'stages': stage_profile(output), 'measurement': measured,
               'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'result.json', summary)
    return {'trial': trial, 'wall_seconds': summary['wall_seconds'], 'cohorts': rows,
            'peak_rss': measured['peak_process_tree_rss_bytes']}


def _campaign_result(root, item):
    return read_json(Path(root)/trend_provider.LANE/'items'/item/'result.json')


def _campaign_books(root, ref):
    return RunStore(Path(root)/'_accounts').load_account(ref['account_id'], ref['identity'], required=True)[0]


def compare_campaign(trial, campaign_root, run_root):
    """Every campaign against the ordinary trial on the same providers: books, judgment, checks, comparisons,
    inference and qualification, exact. ``run_root`` is a single-window ``run`` or an ``ordinary-period`` root."""
    campaign_root, run_root = Path(campaign_root), Path(run_root)
    summary = read_json(campaign_root/'result.json')
    item, rows, exact = summary['item'], {}, True
    for cohort in sorted(summary['cohorts']):
        if cohort in summary['gaps']:
            continue
        ordinary_root = run_root/cohort if summary['period'] else run_root
        result = _campaign_result(campaign_root/cohort, item)
        old_eval, old_refs = read_json(ordinary_root/'evaluation.json'), read_json(ordinary_root/'accounts.json')['accounts']
        row = {'judgment': result['judgment'] == old_eval['status'],
               **{name: _jsonish(result[name]) == _jsonish(old_eval[name])
                  for name in ('checks', 'comparisons', 'inference', 'qualification')},
               'roles': sorted(result['accounts']) == sorted(old_refs)}
        books = 0
        if row['roles']:
            store = RunStore(ordinary_root)
            for name, ref in result['accounts'].items():
                old, _ = store.load_account(old_refs[name]['account_id'], old_refs[name]['identity'], required=True)
                table_row = _tables_row(_campaign_books(campaign_root/cohort, ref), old)
                books += all(value is True for value in table_row.values())
            # Each account's full audit, participation receipt included, as the ordinary compute saved it.
            row['audits'] = all(_jsonish(ref['audit']) == _jsonish(old_refs[name]['audit'])
                                for name, ref in result['accounts'].items())
        row['books'] = f'{books}/{len(result["accounts"])}'
        row['exact'] = all(value is True for key, value in row.items() if key != 'books') and books == len(result['accounts'])
        exact &= row['exact']
        rows[cohort] = row
    out = {'schema': 'trend_pilot_campaign_compare_v1', 'trial': trial, 'campaign': str(campaign_root),
           'ordinary': str(run_root), 'cohorts': rows, 'exact': exact and bool(rows),
           'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(campaign_root/'compare-ordinary.json', out)
    return {'trial': trial, 'exact': out['exact'], 'cohorts': {k: v['books'] for k, v in rows.items()},
            'failed': {k: v for k, v in rows.items() if not v['exact']}}


def check_campaign_period(trial, campaign_root, golden):
    """The period campaigns' books against the golden accounts (weights roles) and the catalog's saved Base
    tables with the golden Base audit; the gate counts against the saved targets-only intervention counts."""
    campaign_root, root = Path(campaign_root), Path(golden)
    summary = read_json(campaign_root/'result.json')
    catalog, _ = period_catalog()
    manifest, store = read_json(root/'golden.json'), RunStore(root)
    require(manifest['catalog_ref'] == CATALOG and manifest['phase1'] == PHASE1, 'golden accounts belong to another oracle')
    pids, item = catalog['items'][trial]['providers'], summary['item']
    target = archived_request(trial)['mandate']['target']
    accounts, flat = {}, []
    for cohort in PERIOD_COHORTS:
        if cohort in summary['gaps']:
            continue
        result = _campaign_result(campaign_root/cohort, item)
        rows = {}
        for name, ref in result['accounts'].items():
            role, variant = name.rsplit(':', 1)
            tables = _campaign_books(campaign_root/cohort, ref)
            if role == target:
                saved = {table: pd.read_parquet(verify_ref(table_ref, REPO))
                         for table, table_ref in catalog['cohorts'][cohort]['base_accounts'][variant].items()}
                row = _tables_row(tables, saved)
                row['audit'] = _jsonish(ref['audit']) == manifest['base_audits'][cohort][variant]
            else:
                golden_row = manifest['accounts'][f'{cohort}/{pids[role.removeprefix("control:")]}']
                gold, gold_manifest = store.load_account(golden_row['accounts'][variant], required=True)
                row = _tables_row(tables, gold)
                # A campaign (like an ordinary trial's execute_account) adds the candidate's new-rule
                # participation receipt to the replay audit; the golden accounts hold the replay audit only.
                audit = _jsonish(ref['audit'])
                participation = audit.pop('implementation', None)
                row['audit'] = audit == gold_manifest['audit']
                if 'implementation_check' in ref['identity']:
                    row['participation_passed'] = participation is not None and participation['status'] == 'passed'
                else:
                    row['no_participation_receipt'] = participation is None
            row['exact'] = all(value is True for value in row.values())
            rows[name] = row
            flat.append(row)
        accounts[cohort] = rows
    counts = {}
    # The saved counts file was written with a UTF-8 byte order mark.
    saved = json.loads((ROOT/'period1'/'interventions-targets-only.json').read_bytes().decode('utf-8-sig'))[trial]['cohorts']
    control = summary['evaluation_spec']['gate']['pair'][1].removeprefix('control:')
    if summary['gate']:
        receipt = read_json(verify_ref(summary['gate'][item]['receipt_ref'], REPO))
        for cohort, row in receipt['cohorts'].items():
            expected = saved[cohort]
            counts[cohort] = (('gap' in row) == isinstance(expected, str) and
                              ('gap' in row or row['count'] == expected[control]))
    # Each campaign's own gate record, at either level: the declared pair, the saved count, passed.
    rule = summary['evaluation_spec']['gate']
    recorded = {}
    for cohort in PERIOD_COHORTS:
        if cohort in summary['gaps']:
            continue
        gate, expected = _campaign_result(campaign_root/cohort, item)['evidence_gate'], saved[cohort]
        recorded[cohort] = (not isinstance(expected, str) and gate['rule'] == rule['rule'] and gate['pair'] == rule['pair']
                            and gate['level'] == rule['level'] and gate['count'] == expected[control] and gate['passed'] is True)
        if rule['level'] == 'pooled':
            receipt_row = receipt['cohorts'][cohort]
            recorded[cohort] &= (gate['cohort'] == cohort and gate['pooled_total'] == receipt['pooled']['total']
                                 and receipt_row.get('count') == gate['count'])
    out = {'schema': 'trend_pilot_campaign_period_check_v1', 'trial': trial, 'campaign': str(campaign_root),
           'golden_ref': trend_provider.reference(root/'golden.json'), 'accounts': accounts, 'gate_counts': counts,
           'campaign_gate_counts': recorded,
           'exact_accounts': sum(row['exact'] for row in flat), 'total_accounts': len(flat),
           'exact': bool(flat) and all(row['exact'] for row in flat) and all(counts.values()) and bool(recorded)
                    and all(recorded.values()),
           'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(campaign_root/'check-golden.json', out)
    return {'trial': trial, 'exact': out['exact'], 'accounts': f"{out['exact_accounts']}/{len(flat)}",
            'gate_counts': counts, 'campaign_gate_counts': recorded,
            'failed': {f'{c}:{k}': row for c, rows in accounts.items() for k, row in rows.items() if not row['exact']}}


def base_chain(output):
    """Skeleton record section 8, step 1c: the trend mandate's current deployed Base (the Source85 router chain)
    on every v93 cohort and scenario, against the catalog's saved Base tables that the new provider's base role
    reads. Reads the central mandate only; writes nothing central. The audit equality to the golden src audit is
    recorded but not required: the chain may audit with its own engine."""
    import shutil
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.lane_readmission import _byte_identical_source, _missing_reference
    output = Path(output)
    assert not output.exists(), 'each check uses a new directory'
    output.mkdir(parents=True)
    ledger = MySQLResearchLedger(trend_provider.LANE, workspace=REPO)
    restored = []

    def prepare_restoring(provider, request, role):
        # As lane-readmit restore (EP-7): a file the frozen chain reads by absolute path and that a removed
        # worktree no longer holds is put back at its original path, byte for byte by SHA, and recorded.
        for _ in range(64):
            try:
                return execution.prepare(provider, request, REPO, role=role)
            except FileNotFoundError as error:
                ref = _missing_reference(error)
                require(ref is not None, 'a missing file has no SHA-bound reference', path=str(error.filename))
                path = Path(ref['path'])
                require(not path.exists(), 'restore target already exists', path=str(path))
                source, origin = _byte_identical_source(ledger, ref, REPO)
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, path)
                require(file_hash(path) == ref['sha256'], 'restored file differs from its reference', path=str(path))
                restored.append({'path': str(path), 'sha256': ref['sha256'], 'bytes': path.stat().st_size,
                                 'source': origin, 'source_path': str(source)})
                write_json(output/'restored-files.json', restored)
        require(False, 'restore limit reached', restored=len(restored))
    mandate = ledger.mandate(ledger.status()['state'])
    target = mandate['target']
    catalog, _ = period_catalog()
    manifest = read_json(ROOT/'golden1'/'golden.json')
    template = archived_request('TREND61-CLOSE-VWAP')
    rows, exact = {}, True
    for name in PERIOD_COHORTS:
        cohort = catalog['cohorts'][name]
        gate = read_json(verify_ref(cohort['admission_ref'], REPO))
        request = period_request(template, cohort, gate)
        request['mandate'] = {**copy.deepcopy(mandate), 'purpose': 'engineering_fixture'}
        request['mandate_sha256'] = canonical_hash(request['mandate'])
        try:
            prepared = prepare_restoring(mandate['benchmarks'][target], request, target)
        except Exception as exc:  # recorded; an unprepared cohort is not exact
            import traceback
            rows[name], exact = {'prepared': False, 'error': f'{type(exc).__name__}: {exc}'[:800],
                                 'traceback': traceback.format_exc()[-3000:]}, False
            continue
        adapter, variants = prepared['adapter'], {}
        for variant, (cost, delay) in execution.variants(request['execution']).items():
            tables, audit = adapter.replay(prepared['targets'], prepared['details'], cost=cost, delay=delay,
                                           withdrawal=False, account_id=f'base-chain-{name}-{variant}')
            saved = {table: pd.read_parquet(verify_ref(ref, REPO)) for table, ref in cohort['base_accounts'][variant].items()}
            row = _tables_row(tables, saved)
            row['exact'] = all(value is True for value in row.values())
            row['audit_equals_golden_src_audit'] = _jsonish(audit) == manifest['base_audits'][name][variant]
            exact &= row['exact']
            variants[variant] = row
        rows[name] = {'prepared': True, 'adapter': type(adapter).__module__+'.'+type(adapter).__name__,
                      'strategy_id': mandate['benchmarks'][target].get('strategy_id'), 'variants': variants}
    out = {'schema': 'trend_base_chain_check_v1', 'mandate_sha256': canonical_hash(mandate), 'target': target,
           'catalog_ref': CATALOG, 'restored_files': restored, 'cohorts': rows, 'exact': exact,
           'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'base-chain.json', out)
    return {'exact': exact, 'cohorts': {name: (row['prepared'] and all(v['exact'] for v in row['variants'].values()))
                                        if row['prepared'] else row['error'] for name, row in rows.items()}}


def source85_cases(provider):
    """Freeze coverage from the actual Source85 predicates before inspecting any account."""
    from quant_research.continuity.delivery import candidate_identity
    read = lambda ref: read_json(verify_ref(ref, REPO))
    cfg = provider['config']
    annual = read(cfg['annual_record_ref'])
    source83 = read(cfg['old_provider_ref'])['config']
    router = read(source83['source83_binding_ref'])['original_deployed_provider']['config']
    gap = read(read(router['gap_provider_ref'])['config']['proposal_ref'])
    intraday = read(read(router['c292_provider_ref'])['config']['proposal_ref'])
    fallback = read(router['fallback_provider_ref'])['config']
    catalogs = {kind: read(fallback[kind]['catalog_ref']) for kind in ('native', 'legacy', 'imported')}

    def definition(catalog, cid):
        return next(item['experiment'] for item in catalog['items'].values()
                    if candidate_identity(item['experiment']) == cid)

    template = archived_request('TREND61-CLOSE-VWAP')
    cases = {f'native/{name}': {'route': 'native', 'experiment': template['experiment'], 'window': row['window']}
             for name, row in catalogs['native']['cohorts'].items() if name in PERIOD_COHORTS}
    cases['annual_2021'] = {'route': 'annual_2021', 'experiment': definition(read(annual['catalog_ref']), annual['candidate_id']),
                            'window': annual['job']['window']}
    for job in read(source83['selected_jobs_ref'])['jobs']:
        cases['native_signal/'+job['item']+'/'+job['cohort']] = {'route': 'native_signal',
            'experiment': definition(catalogs['imported'], job['candidate_id']), 'window': job['window']}
    cases['gap_2024'] = {'route': 'gap_2024', 'experiment': gap['original_experiment'], 'window': gap['window']}
    for item, cid in intraday['candidate_ids'].items():
        for name, window in intraday['windows'].items():
            cases['intraday/'+item+'/'+name] = {'route': 'intraday',
                'experiment': definition(catalogs['native'], cid), 'window': window}
    for kind in ('legacy', 'imported'):
        cid = next(iter(fallback[kind+'_design_hashes']))
        cases[kind] = {'route': kind, 'experiment': definition(catalogs[kind], cid),
                       'window': catalogs[kind]['cohorts']['cash_start_2023']['window']}
    return cases


@contextmanager
def source85_src_guard():
    """Observe the src path's executed code, rejecting any old provider or tools frame."""
    from quant_research_signal_runtime import trend_base
    old_code = {getattr(trend_base, name) for name in ('SOURCE85', 'SOURCE83', 'SOURCE_ROUTER', 'ANNUAL',
                                                       'NATIVE_SIGNAL', 'GAP', 'INTRADAY', 'DISPATCH')}
    executed = set()

    def profile(frame, event, arg):
        if event != 'call':
            return
        path = frame.f_code.co_filename.replace('\\', '/')
        require(not ('/git/quant-research' in path.lower() and '/tools/' in path.lower())
                and Path(path).name not in old_code, 'src Base executed a legacy provider', path=path)
        if '/src/quant_research' in path:
            executed.add(path)
    previous = sys.getprofile()
    sys.setprofile(profile)
    try:
        yield executed
    finally:
        sys.setprofile(previous)


def source85_check(output, *, accounts=True):
    """Every Source85 branch against the untouched frozen router, then src Base books and full audits.

    Only this engineering command enables the original tools import directory.
    Its coverage includes every fixed CID/window cell and each fallback catalog.
    """
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.lane_readmission import _byte_identical_source, _missing_reference
    from quant_research_signal_runtime import trend_base
    import shutil
    import traceback
    output = Path(output)
    require(not output.exists(), 'each Source85 check uses a new engineering directory')
    output.mkdir(parents=True)
    ledger = MySQLResearchLedger(trend_provider.LANE, workspace=REPO)
    mandate = ledger.mandate(ledger.status()['state'])
    provider = mandate['benchmarks'][mandate['target']]
    cases = source85_cases(provider)
    write_json(output/'coverage.json', {'provider': provider, 'cases': cases, 'accounts': accounts,
                                      'runtime': runtime_identity(), 'environment': environment_identity(),
                                      'src_provider': trend_provider.reference(trend_provider.__file__),
                                      'src_base': trend_provider.reference(trend_base.__file__)})
    original_path = str(Path(r'D:\git\quant-research-period-coverage-20261006')/'tools/research/all-lane-period-coverage-20261006')
    sys.path.insert(0, original_path)
    rows, restored, started = {}, [], time.perf_counter()
    for key, case in cases.items():
        began = time.perf_counter()
        try:
            template = engineering_request(archived_request('TREND61-CLOSE-VWAP'))
            request = {**template, 'experiment': case['experiment'], 'window': case['window']}
            with source85_src_guard() as resolved_files:
                binding = trend_base.resolve(provider, case['experiment'], case['window'], REPO)
            # Frozen source_entry derives its data root from __file__, and its
            # ref() compares resolved paths. Restore those exact locations before
            # loading the engineering oracle, retaining every existing link.
            for ref in binding['provenance_refs']:
                path = Path(ref['path'])
                if path.suffix not in ('.py', '.json') or path.is_file() and not path.is_symlink():
                    continue
                source = verify_ref(ref, REPO)
                raw = source.read_bytes()
                retained = None
                if path.is_symlink():
                    retained = path.with_name(path.name+'.engineering-retained-link-20261111')
                    require(not retained.exists(), 'Source85 retained link already exists')
                    path.rename(retained)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                require(file_hash(path) == ref['sha256'], 'Source85 exact-path restore changed bytes')
                restored.append({'reference': ref, 'source_path': str(source), 'retained_link': str(retained) if retained else None})
                write_json(output/'restored.json', restored)
            for _ in range(128):
                try:
                    old = execution.prepare(provider, request, REPO, role='deployed')
                    break
                except FileNotFoundError as error:
                    ref = _missing_reference(error)
                    require(ref is not None, 'Source85 oracle missing file has no frozen reference', path=str(error.filename))
                    path = Path(ref['path'])
                    require(not path.exists(), 'Source85 restore target already exists')
                    source, origin = _byte_identical_source(ledger, ref, REPO)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, path)
                    require(file_hash(path) == ref['sha256'], 'Source85 restored oracle differs')
                    restored.append({'reference': ref, 'source': origin, 'source_path': str(source)})
                    write_json(output/'restored.json', restored)
            else:
                raise RuntimeError('Source85 oracle restore limit reached')
            with source85_src_guard() as prepared_files:
                new = trend_base.prepare(binding, SCOPE, REPO, account_type=trend_provider.SignalTrend)
                new_preflight = new['adapter'].preflight(new['targets'], new['details'])
            require(binding['route'] == case['route'], 'Source85 selected the wrong frozen branch')
            row = {'route': binding['route'], 'catalog_ref': binding['catalog_ref'],
                   'targets': _frames_equal(new['targets'], old['targets']),
                   'receipt': _frames_equal(new['details']['receipt'], old['details']['receipt']),
                   'decisions': bool(pd.DatetimeIndex(new['details']['decisions']).equals(old['details']['decisions'])),
                   'preflight': new_preflight == old['adapter'].preflight(old['targets'], old['details']),
                   'legacy_executions': 0, 'variants': {}}
            src_files = resolved_files | prepared_files
            if accounts:
                for variant, (cost, delay) in trend_provider.VARIANTS.items():
                    with source85_src_guard() as account_files:
                        new_tables, new_audit = new['adapter'].replay(new['targets'], new['details'], cost=cost,
                            delay=delay, withdrawal=False, account_id=key+'/'+variant)
                    src_files |= account_files
                    old_tables, old_audit = old['adapter'].replay(old['targets'], old['details'], cost=cost,
                        delay=delay, withdrawal=False, account_id=key+'/'+variant)
                    checks = _tables_row(new_tables, old_tables)
                    checks['audit'] = _jsonish(new_audit) == _jsonish(old_audit)
                    checks['exact'] = all(value is True for value in checks.values())
                    row['variants'][variant] = checks
            row['executed_src_files'] = sorted(src_files)
            row['exact'] = all(row[name] is True for name in ('targets', 'receipt', 'decisions', 'preflight')) and all(
                variant['exact'] for variant in row['variants'].values())
        except Exception as error:
            row = {'exact': False, 'error': str(error), 'traceback': traceback.format_exc()}
        row['seconds'] = time.perf_counter()-began
        rows[key] = row
        write_json(output/'source85.json', {'cases': rows, 'exact': len(rows) == len(cases) and all(r['exact'] for r in rows.values()),
            'wall_seconds': time.perf_counter()-started, 'coverage_ref': trend_provider.reference(output/'coverage.json')})
        print(json.dumps({'case': key, 'exact': row['exact'], 'seconds': row['seconds'], 'error': row.get('error')}), flush=True)
    return {'exact': all(row['exact'] for row in rows.values()), 'cases': len(rows),
            'accounts': sum(len(row.get('variants', {})) for row in rows.values()),
            'wall_seconds': time.perf_counter()-started, 'failed': {key: row for key, row in rows.items() if not row['exact']}}


def qualification_check(output):
    """The src qualification against both the frozen callback and its five saved results."""
    from quant_research_signal_runtime import trend_qualification
    rows = {}
    started = time.perf_counter()
    for root in sorted((ROOT/'oracle').iterdir()):
        if not (root/'request.json').exists():
            continue
        request, saved = read_json(root/'request.json'), read_json(root/'evaluation.json')
        accounts = read_json(root/'accounts.json')['accounts']
        request = {**request, 'accounts_root': str(root), 'accounts': accounts,
                   'comparisons': saved['comparisons'], 'audits': {name: ref['audit'] for name, ref in accounts.items()}}
        old = execution.provider_call(request['mandate']['qualification'], request, REPO)
        new_provider = {'entrypoint': trend_provider.reference(trend_qualification.__file__), 'function': 'qualify',
                        'config': {}, 'dependencies': []}
        with source85_src_guard():
            new = execution.provider_call(new_provider, request, REPO)
        old_payload, new_payload, saved_payload = (dict(value) for value in (old, new, saved['qualification']))
        receipts = {name: value.pop('_dependency_receipt') for name, value in
                    (('old', old_payload), ('new', new_payload), ('saved', saved_payload))}
        rows[root.name] = {'callback_exact': _jsonish(new) == _jsonish(old),
                           'saved_payload_exact': _jsonish(new_payload) == _jsonish(saved_payload),
                           'current_dependency_receipt_exact': receipts['new'] == receipts['old'],
                           'saved_runtime_receipt_equal': receipts['new'] == receipts['saved'],
                           'saved_runtime_receipt': receipts['saved'], 'current_runtime_receipt': receipts['new']}
    result = {'trials': rows, 'exact': bool(rows) and all(all(row[key] for key in
              ('callback_exact', 'saved_payload_exact', 'current_dependency_receipt_exact')) for row in rows.values()),
              'receipt_scope': 'Both callbacks use the same current PUBLIC loader. The saved runtime receipt retains its original code identity.',
              'wall_seconds': time.perf_counter()-started, 'source': trend_provider.reference(trend_qualification.__file__)}
    write_json(output, result)
    return result


def public_declaration(trial, output, names):
    """A JSON-only shared-entry fixture using the admitted period inputs and true Source85 Base."""
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    output = Path(output)
    require(not output.exists(), 'each declaration uses a new engineering output directory')
    output.mkdir(parents=True)
    original = archived_request(trial)
    catalog, native = period_catalog()
    ledger = MySQLResearchLedger(trend_provider.LANE, workspace=REPO)
    mandate = ledger.mandate(ledger.status()['state'])
    cohorts, source_refs, source_events = {}, [], 0
    for name in names:
        period = catalog['cohorts'][name]
        gate, view = admitted_view(period['admission_ref'])
        roles = archived_providers(original)
        identities = {role: canonical_hash(period_config(provider, period, gate, native)) for role, provider in roles.items()}
        specs = role_specs(original['experiment'], roles, view, window=period['window'], assets=gate['ready_symbols'],
            initial_cash=gate['initial_cash'], identities=identities, source_gate=period['admission_ref']['sha256'])
        declarations = {}
        for role, spec in specs.items():
            body = trend_provider._body(spec)
            for key in ('code_files', 'input_hashes', 'environment'):
                body.pop(key)
            declarations[role] = body
        cohorts[name] = {'view': {'references': view.references, 'formats': FORMATS, 'limitations': list(LIMITS)},
                         'specifications': declarations, 'base_accounts': _base_accounts(period['base_accounts'])}
        source_refs.append(view.references['admission'])
        source_events += len(view.values['runtime']['dates'])
    card = {'parent_mechanism': original['experiment']['mechanism'],
            'classification': 'inherited', 'history_refs': [trend_provider.reference(oracle(trial)/'request.json')],
            'source_status': 'available', 'coverage': 'Only the explicitly selected admitted historical engineering cohorts.',
            'publication_frequency': 'Daily observed price closes. Source event count uses admitted sessions.',
            'effective_events': source_events, 'vintage_status': 'conditional',
            'question': 'Does the unchanged TREND61 declaration complete the shared lifecycle with its true Source85 Base?',
            'decision': 'proceed_historical', 'reason': 'Frozen engineering reproduction with original source limitations.',
            'next_step': 'Verify every account, evaluation and recovery through the public entry.'}
    write_json(output/'feasibility.json', card)
    body = {'schema': 'signal_role_batch_v1', 'output_root': str(output/'results'), 'account_cache': str(output/'cache'),
            'items': {trial: {'definition': original['experiment'], 'provider_module': trend_provider.__name__,
                'feasibility_ref': trend_provider.reference(output/'feasibility.json'),
                'evaluation_spec': engineering_spec(original, 'per_cohort'),
                'provider_input': {'scope': {**SCOPE, 'task_seconds': 1800}, 'cohorts': cohorts,
                    'source_refs': source_refs, 'deployed_base': mandate['benchmarks'][mandate['target']]}}}}
    write_json(output/'input.json', body)
    request = engineering_request(original)
    request['mandate']['qualification'] = {'entrypoint': trend_provider.reference(
        REPO/'src/quant_research_signal_runtime/trend_qualification.py'), 'function': 'qualify',
        'config': {}, 'dependencies': [], 'dependency_mode': 'verify', 'dependency_modules': {}}
    write_json(output/'original-request-template.json', request)
    return {'input_ref': trend_provider.reference(output/'input.json'), 'cohorts': list(cohorts),
            'scope': 'Engineering reproduction. Latest-session research is not ready: Source85 books end 2026-09-30.'}


@contextmanager
def public_replay_observation():
    """Observe replay calls without replacing the account engine or its public entry."""
    calls = []
    previous = sys.getprofile()

    def profile(frame, event, arg):
        if event == 'call' and frame.f_code.co_name == 'replay' and type(frame.f_locals.get('self')).__name__ == 'SignalTrend':
            calls.append(frame.f_locals.get('account_id'))
    sys.setprofile(profile)
    try:
        yield calls
    finally:
        sys.setprofile(previous)


def public_campaign_golden(trial, cohort, campaign_root, result, golden):
    """The existing golden-period comparison, limited to this command's declared cohort."""
    catalog, _ = period_catalog()
    manifest, store = read_json(Path(golden)/'golden.json'), RunStore(golden)
    require(manifest['catalog_ref'] == CATALOG and manifest['phase1'] == PHASE1, 'public campaign golden identity differs')
    pids, rows = catalog['items'][trial]['providers'], {}
    for name, ref in result['accounts'].items():
        role, variant = name.rsplit(':', 1)
        tables = _campaign_books(campaign_root, ref)
        if role == 'deployed':
            expected = {table: pd.read_parquet(verify_ref(table_ref, REPO))
                        for table, table_ref in catalog['cohorts'][cohort]['base_accounts'][variant].items()}
            row = _tables_row(tables, expected)
            row['audit'] = _jsonish(ref['audit']) == manifest['base_audits'][cohort][variant]
        else:
            record = manifest['accounts'][cohort+'/'+pids[role.removeprefix('control:')]]
            expected, saved = store.load_account(record['accounts'][variant], required=True)
            row = _tables_row(tables, expected)
            audit = _jsonish(ref['audit'])
            participation = audit.pop('implementation', None)
            row['audit'] = audit == saved['audit']
            row['implementation'] = ((participation is not None and participation['status'] == 'passed')
                if 'implementation_check' in ref['identity'] else participation is None)
        row['exact'] = all(value is True for value in row.values())
        rows[name] = row
    return {'accounts': rows, 'exact': len(rows) == 21 and all(row['exact'] for row in rows.values()),
            'golden_ref': trend_provider.reference(Path(golden)/'golden.json')}


def public_offline_references(request, providers, qualification, output):
    """Check the complete declared call and frozen packet graph before denying CAS access."""
    references = {}

    def walk(value, origin):
        if isinstance(value, dict):
            if {'path', 'sha256'} <= set(value):
                key = (value['path'], value['sha256'])
                row = references.setdefault(key, {'reference': value, 'origins': []})
                row['origins'].append(origin)
            else:
                for key, item in value.items():
                    walk(item, origin+'/'+key)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, origin+'/'+str(index))
    walk({'request': request, 'providers': providers, 'qualification': qualification}, 'call')
    packets = {provider['config']['packet_ref']['path']: provider['config']['packet_ref']
               for provider in providers.values()}
    for name, ref in packets.items():
        walk(read_json(verify_ref(ref, REPO)), 'packet/'+name)
    rows = []
    for row in references.values():
        ref = row['reference']
        requested = REPO/ref['path']
        row['offline_readable'] = requested.is_file()
        try:
            actual = verify_ref(ref, REPO)
            size = actual.stat().st_size
            require(ref.get('bytes', size) == size, 'offline reference bytes differ')
            require(actual.resolve() == requested.resolve(), 'offline reference still needs CAS fallback')
            row.update(actual_path=str(actual), bytes=size, sha256=ref['sha256'])
        except Exception as error:
            row.update(offline_readable=False, error=str(error))
        rows.append(row)
    inventory = {'schema': 'trend_public_offline_references_v1', 'references': rows,
                 'complete': all(row['offline_readable'] for row in rows),
                 'missing': [row for row in rows if not row['offline_readable']]}
    write_json(output, inventory)
    require(inventory['complete'], 'public campaign has unresolved offline references',
            inventory=str(output), missing=len(inventory['missing']))
    return inventory


def public_request_locations(request, original_ref, output):
    """Locate archived request evidence while retaining executable and economic declarations."""
    locations = {}

    def locate(value, origin):
        if isinstance(value, dict):
            if {'path', 'sha256'} <= set(value):
                key = (value['path'], value['sha256'])
                row = locations.setdefault(key, {'original_reference': value, 'origins': []})
                if 'located_reference' not in row:
                    row['located_reference'] = _reference(value)
                row['origins'].append(origin)
                return row['located_reference']
            return {key: locate(item, origin+'/'+key) for key, item in value.items()}
        if isinstance(value, list):
            return [locate(item, origin+'/'+str(index)) for index, item in enumerate(value)]
        return value
    request = copy.deepcopy(request)
    request['data_refs'] = locate(request.get('data_refs', []), 'request/data_refs')
    trial = request['trial']
    for key in set(trial)-{'candidate', 'controls', 'experiment'}:
        trial[key] = locate(trial[key], 'request/trial/'+key)
    write_json(output, {'original_request_ref': original_ref, 'locations': list(locations.values())})
    return request


def public_campaign(output, golden, processes):
    """One real public cohort through native campaign registration, delivery and checkpoint recovery.

    The SQLite session uses the registration API's required scope=research, with
    purpose=engineering_fixture and a source-less NAS workspace. Its copied mandate
    omits production transport/period obligations for this finite engineering sample.
    The financial definition, capital, criteria, statistics and scenarios are retained.
    """
    from quant_research.adapters import placement
    from quant_research.continuity import session
    from quant_research.continuity.ledger import ResearchLedger
    from quant_research.continuity.provider_campaign import ProviderCampaign
    from quant_research.continuity.provider_pool import _engineering_offline
    from quant_research.core.nas_paths import resolved_nas_unc
    from quant_research.runner import run_campaign
    from quant_research_signal_runtime import trend_qualification
    from quant_research_signal_runtime.observation import Guard
    from quant_research_signal_runtime.release import freeze_release, runtime_paths, verify_release
    import shutil
    exclusive_timing()
    require(processes in (1, 2), 'public trend pilot uses one or two account processes')
    output = Path(output).resolve()
    nas = resolved_nas_unc(output)
    require(nas is not None and 'tests' in nas.parts and not output.exists(), 'public pilot needs a new independent NAS tests directory')
    placed, started = placement.apply(), time.perf_counter()
    paths = runtime_paths(REPO)
    for package in ('quant_research_signals', 'quant_research_signal_runtime'):
        paths |= set((REPO/'src'/package).glob('*.py'))
    release = freeze_release(REPO, paths)
    output.mkdir(parents=True)
    write_json(output/'source-release.json', release)
    trial, cohort = 'TREND61-CLOSE-VWAP', 'cash_start_2023'
    public_declaration(trial, output/'declaration', [cohort])
    declaration = read_json(output/'declaration/input.json')['items'][trial]
    config = {**declaration['provider_input'], 'source_release': release}
    config['scope'] = {**config['scope'], 'concurrency': processes}
    frozen = trend_provider.freeze_declaration(config, workspace=REPO, destination=output/'provider')
    raw = frozen['providers'][cohort]
    providers = {('deployed' if role == 'base' else role if role == 'candidate' else 'control:'+role): provider
                 for role, provider in raw.items()}
    write_json(output/'providers.json', frozen['providers'])
    entry = output/'qualification.py'
    shutil.copyfile(trend_qualification.__file__, entry)
    qualification_ref = trend_provider.reference(entry)
    qualification = {'entrypoint': qualification_ref, 'function': 'qualify', 'config': {}, 'dependency_mode': 'frozen',
                     'dependency_modules': {trend_qualification.__name__: qualification_ref}, 'dependencies': [qualification_ref]}
    original_request = output/'declaration/original-request-template.json'
    request = public_request_locations(read_json(original_request), trend_provider.reference(original_request),
                                       output/'request-reference-locations.json')
    mandate = copy.deepcopy(request['mandate'])
    original_policy = {key: copy.deepcopy(mandate[key]) for key in ('execution', 'statistics', 'criteria')}
    mandate.update(purpose='engineering_fixture', benchmarks={'deployed': providers['deployed']}, qualification=qualification)
    omitted = {'period_coverage_policy': mandate.pop('period_coverage_policy', None)}
    efficiency = mandate.get('efficiency_policy', {})
    for key in ('execution_mode', 'require_provider_pool', 'require_session'):
        if key in efficiency:
            omitted[key] = efficiency.pop(key)
    require(all(mandate[key] == value for key, value in original_policy.items()), 'engineering pilot changed financial policy')
    request.update(window=config['cohorts'][cohort]['specifications']['candidate']['preparation_parameters']['window'],
                   mandate=mandate, mandate_sha256=canonical_hash(mandate), execution=mandate['execution'],
                   require_dependency_modules=True, implementation_checks=True)
    request['trial']['candidate'] = providers['candidate']
    request['trial']['controls'] = {role.removeprefix('control:'): provider for role, provider in providers.items()
                                  if role.startswith('control:')}
    write_json(output/'request.json', {'providers': providers, 'request': request})
    inventory = public_offline_references(request, providers, qualification, output/'offline-references.json')
    workspace = output/'workspace'
    workspace.mkdir()
    ledger = ResearchLedger(output/'engineering.sqlite', workspace=workspace)
    guard = Guard(providers['deployed'])
    guard.allowed.add(qualification_ref['sha256'])
    guard.install()
    declared = declaration['evaluation_spec']
    campaign_root = output/'campaign'
    card = read_json(declaration['feasibility_ref']['path'])
    options = {'_ledger': ledger, 'comparison_protocol': 'descriptive_comparison_v1',
               'feasibility': {trial: card}, 'account_processes': processes}
    verify_release(release, REPO, required_paths=runtime_paths(REPO), entry_file=__file__)
    # Central descriptor/CAS reads and freezing above are complete before the
    # existing engineering boundary denies MySQL and network construction.
    with _engineering_offline():
        ledger.create(mandate)
        task = session.prepare_session(ledger, run_id='trend-public-campaign-2023', scope='research',
            goal='Engineering reproduction of the frozen CLOSE-VWAP/2023 public campaign.',
            round_scope='One exposed historical cohort, every original role and scenario, real Source85 Base; no new research result.')
        write_json(output/'engineering-scope.json', {'purpose': mandate['purpose'], 'session_scope': task['scope'],
            'source_workspace': str(REPO), 'sqlite_workspace': str(workspace), 'omitted_production_obligations': omitted,
            'formal_eight_cohort_admission': False, 'production_session_created': False,
            'network_boundary': 'provider_pool._engineering_offline'})
        with observe_process(output=output/'first-observation.json') as measured:
            adapter = ProviderCampaign(providers, request, REPO, evaluation_spec=declared, trial_kind='exploration')
            with session.session_scope(ledger):
                results = run_campaign(adapter, campaign_root, **options)
    require(len(results) == 1 and len(results[0]['accounts']) == 21, 'public campaign role denominator differs')
    result = results[0]
    equivalences = result['base_equivalences']
    require(set(equivalences) == {'base:candidate:'+variant for variant in trend_provider.VARIANTS},
            'true Source85 Base was not proven equivalent under every scenario')
    for variant in trend_provider.VARIANTS:
        name, native = 'base:candidate:'+variant, 'deployed:'+variant
        require(equivalences[name]['native_role'] == native and result['base_accounts'][name] == result['accounts'][native],
                'delivery Base did not reuse its exact native Source85 account')
    with _engineering_offline():
        body, _, _ = session.load_session(ledger)
    require(len(body['comparisons']) == 1 and any(row['comparison_id'] == result['delivery_comparison_id']
            and row['status'] == 'completed' for row in body['deliveries']), 'public campaign delivery was not registered')
    registered = body['comparisons'][0]
    expected_sources = {role: value['adapter'].sources for role, value in adapter.prepared.items()}
    plan = read_json(registered['plan_ref']['path'])
    require(plan['role_source_identities'] == expected_sources and all('execution_sources' in ref['identity']
            for ref in result['accounts'].values()), 'public campaign lost role or execution source identity')
    compare = public_campaign_golden(trial, cohort, campaign_root, result, golden)
    write_json(output/'golden-compare.json', compare)
    require(compare['exact'], 'public campaign differs from the frozen golden books or complete audits')
    with _engineering_offline():
        qualifications = execution.provider_call(qualification, {**request, 'accounts_root': str(campaign_root/'_accounts'),
            'accounts': result['accounts'], 'comparisons': result['comparisons'],
            'audits': {name: ref['audit'] for name, ref in result['accounts'].items()}}, REPO)
    require(_jsonish(qualifications) == _jsonish(result['qualification']), 'public campaign qualification changed')
    cache = campaign_root/'_accounts/accounts'
    manifests = {ref['account_id']: file_hash(cache/ref['account_id']/'manifest.json') for ref in result['accounts'].values()}
    resumed_at = time.perf_counter()
    verify_release(release, REPO, required_paths=runtime_paths(REPO), entry_file=__file__)
    with _engineering_offline():
        adapter = ProviderCampaign(providers, request, REPO, evaluation_spec=declared, trial_kind='exploration')
        # Any unexpected resume replay now executes in the observed parent.
        with public_replay_observation() as replays, session.session_scope(ledger):
            resumed = run_campaign(adapter, campaign_root, **{**options, 'account_processes': 1})
        after, _, _ = session.load_session(ledger)
    require(not replays and _jsonish(resumed) == _jsonish(results) and body == after,
            'completed public campaign replayed or changed its registered task')
    require(all(file_hash(cache/account_id/'manifest.json') == digest for account_id, digest in manifests.items()),
            'completed public account manifest changed on resume')
    require(not guard.rejected and measured['peak_process_tree_rss_bytes'] <= SCOPE['process_tree_rss_bytes'],
            'public campaign left its source or memory scope')
    summary = {'schema': 'trend_public_campaign_check_v1', 'trial': trial, 'cohort': cohort, 'accounts': 21,
        'base_aliases': equivalences, 'golden_exact': compare['exact'], 'qualification_exact': True,
        'comparison_id': result['delivery_comparison_id'], 'registered_delivery': True, 'resume_replays': replays,
        'resume_account_processes': 1,
        'resume_seconds': time.perf_counter()-resumed_at, 'old_tools_executions': len(guard.rejected),
        'source_release': release, 'placement': placed, 'measurement': measured,
        'offline_reference_inventory': {'references': len(inventory['references']), 'complete': inventory['complete']},
        'wall_seconds': time.perf_counter()-started, 'formal_eight_cohort_admission': False,
        'result_ref': trend_provider.reference(registered['result_path'])}
    write_json(output/'public-campaign.json', summary)
    return {'exact': True, 'accounts': 21, 'base_aliases': len(equivalences), 'resume_replays': len(replays),
            'wall_seconds': summary['wall_seconds'], 'source_commit': release['commit']}


def confirmation_prepare(output, research_root):
    """Prepare selected original T42 source gaps and JSON declarations, without accounts."""
    import ctypes
    from quant_research.adapters.admission import assess_feasibility
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.core.evaluation import target_interventions
    from quant_research_signal_runtime import trend_base
    output, research_root = Path(output), Path(research_root)
    require(str(output).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\tests\\'),
            'confirmation preparation evidence belongs in the independent NAS tests root')
    require(str(research_root).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\research\\'),
            'declaration needs the selected NAS research root')
    require(not output.exists(), 'confirmation preparation output already exists')
    output.mkdir(parents=True)
    class IOCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in
                    ('read_operations', 'write_operations', 'other_operations',
                     'read_bytes', 'write_bytes', 'other_bytes')]
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.GetProcessIoCounters.argtypes = [ctypes.c_void_p, ctypes.POINTER(IOCounters)]
    def io_counts():
        counters = IOCounters()
        require(bool(kernel.GetProcessIoCounters(kernel.GetCurrentProcess(), ctypes.byref(counters))),
                'process IO observation failed')
        return {name: getattr(counters, name) for name, _ in counters._fields_}
    stages = []
    def measured(name, function):
        wall, cpu, before = time.perf_counter(), time.process_time(), io_counts()
        value = function()
        after = io_counts()
        stages.append({'stage': name, 'wall_seconds': time.perf_counter()-wall,
                       'cpu_seconds': time.process_time()-cpu,
                       'io': {key: after[key]-before[key] for key in before}})
        return value
    def read(ref):
        return read_json(verify_ref(ref, REPO))
    imported_ref = {'path': r'D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\imported-trend-period-delivery\catalog.json',
                    'sha256': '10855a0bd9693ddc223ab9fd184b9b58912794cc56e1481240856e49c5063077'}
    with observe_process(output=output/'observation.json') as observation:
        catalog = measured('read_original_catalog', lambda: read(imported_ref))
        manifest = read(catalog['native_inputs_ref'])
        snapshot_ref = manifest['snapshot_ref']
        snapshot = read(snapshot_ref)
        def snapshot_entry(name):
            entry = snapshot['entries'][name]
            return {'path': str(Path(snapshot_ref['path']).parent/entry['file']), 'sha256': entry['sha256']}
        ledger = MySQLResearchLedger('trend_following', workspace=REPO)
        state = measured('read_central_source_binding', lambda: ledger.status()['state'])
        def nas_reference(ref):
            return trend_provider.reference(ledger.store.resolve(ref['sha256']))
        mandate = ledger.mandate(state)
        deployed = mandate['benchmarks'][mandate['target']]
        source83 = read(deployed['config']['old_provider_ref'])
        selected_jobs_ref = source83['config']['selected_jobs_ref']
        native_provider = read(source83['config']['c477_provider_ref'])
        native_catalog = read(native_provider['config']['catalog_ref'])
        protocol_ref = native_catalog['signal_native_protocol_ref']
        protocol = read(protocol_ref)
        require(protocol['original_formula_ref']['sha256'] == manifest['source_ref']['sha256'],
                'native source projection changed the original imported formula')
        old_quote_ref, margin_ref = snapshot_entry('etf_quotes'), snapshot_entry('margin')
        old_quotes = measured('read_old_signal_quotes', lambda: pd.read_parquet(verify_ref(old_quote_ref, REPO)))
        native_quotes = measured('read_native_signal_quotes', lambda: pd.read_parquet(verify_ref(protocol['signal_ref'], REPO)))
        margin = measured('read_margin_publications', lambda: pd.read_parquet(verify_ref(margin_ref, REPO)))
        sources = {'original_catalog': nas_reference(imported_ref), 'original_formula': nas_reference(manifest['source_ref']),
                   'original_targets_manifest': nas_reference(catalog['native_inputs_ref']),
                   'old_signal_quotes': nas_reference(old_quote_ref), 'signal_quotes': nas_reference(protocol['signal_ref']),
                   'margin': nas_reference(margin_ref), 'native_signal_protocol': nas_reference(protocol_ref),
                   'original_selected_source_jobs': nas_reference(selected_jobs_ref)}
        write_json(output/'source-references.json', sources)
        cohort_cache = {}
        def cohort_data(name):
            if name not in cohort_cache:
                period = catalog['cohorts'][name]
                gate = read(period['admission_ref'])
                runtime = read(gate['runtime_ref'])
                cohort_cache[name] = period, gate, runtime
            return cohort_cache[name]
        symbols = sorted(old_quotes.ts_code.unique())
        limits = ('Original 42 ETF pool, formula and five-session formation phase; exposed historical supplement.',
                  'Retained current-vintage sources; first-publication PIT, opening depth and deployment qualification remain unverified.')
        items, checks, parity, source_changes = {}, [], [], []
        selected = ('cash_start_2020', 'cash_start_2021', 'continuous')
        for item, key in [('T42-09', 'credit_confirmation'), ('T42-15', 'hedge_break')]:
            row, declared_cohorts = catalog['items'][item], {}
            for name in PERIOD_COHORTS:
                period, gate, runtime = cohort_data(name)
                window = period['window']
                parameters = {'symbols': symbols, 'assets': gate['ready_symbols'], 'window': window,
                              'initial_cash': 100000., 'features': [key]}
                values = {'admission': gate, 'runtime': runtime, 'signal_quotes': native_quotes, 'margin': margin}
                prepared = measured(item+'/'+name+'/prepare', lambda: trend.confirmation_inputs(values, **parameters))
                results = {role: trend.confirmation_allocation(prepared, key=key, direction=direction, **window)
                           for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1)]}
                first = results['candidate'].receipts['candidate'].iloc[0]
                checks.append({'item': item, 'cohort': name, 'window': window,
                               'formations': len(results['candidate'].decisions),
                               'first_formation': str(first.formation_date.date()),
                               'first_source_qualified': int(first.source_qualified),
                               'minimum_source_qualified': int(results['candidate'].receipts['candidate'].source_qualified.min()),
                               'last_formation': str(results['candidate'].decisions[-1].date()),
                               'target_interventions': target_interventions(results['candidate'].targets['candidate'],
                                   results['control'].targets['control'], results['candidate'].decisions),
                               'unquoted_carrier_always_zero': all(x.targets[r]['510190.SH'].eq(0).all() for r, x in results.items())})
                if name not in ('continuous', 'cash_start_2020'):
                    old_values = {**values, 'signal_quotes': old_quotes}
                    old_prepared = trend.confirmation_inputs(old_values, **parameters)
                    record = next(r for r in manifest['records'] if r['lane'] == 'trend_following' and
                                  r['item'] == item and r['cohort'] == name)
                    for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1)]:
                        old = trend.confirmation_allocation(old_prepared, key=key, direction=direction, **window)
                        target = pd.read_parquet(verify_ref(record['roles'][role]['target_ref'], REPO)).set_index('formation_date')
                        target.index = pd.DatetimeIndex(target.index)
                        target = target.rename_axis(None)
                        receipt = pd.read_parquet(verify_ref(record['roles'][role]['receipt_ref'], REPO))
                        pd.testing.assert_frame_equal(old.targets[role], target, check_exact=True)
                        pd.testing.assert_frame_equal(old.receipts[role], receipt, check_exact=True)
                        parity.append({'item': item, 'cohort': name, 'role': role, 'target_and_receipt_exact': True,
                                       'target_ref': record['roles'][role]['target_ref'],
                                       'receipt_ref': record['roles'][role]['receipt_ref']})
                        difference = results[role].targets[role]-target
                        changes = difference.stack()
                        changes = changes[changes.ne(0)]
                        difference_ref = None
                        if len(changes):
                            table = pd.DataFrame({'old_weight': target.stack().reindex(changes.index),
                                                  'new_weight': results[role].targets[role].stack().reindex(changes.index),
                                                  'delta': changes})
                            path = output/'source-differences'/item/name/(role+'.parquet')
                            path.parent.mkdir(parents=True, exist_ok=True)
                            table.rename_axis(['formation_date', 'symbol']).reset_index().to_parquet(path, index=False)
                            difference_ref = trend_provider.reference(path)
                        source_changes.append({'item': item, 'cohort': name, 'role': role,
                                               'changed_cells': int(difference.ne(0).to_numpy().sum()),
                                               'max_absolute_change': float(difference.abs().to_numpy().max()),
                                               'differences_ref': difference_ref})
                if item == 'T42-15' and name in ('cash_start_2020', 'continuous'):
                    original = native_catalog['cohorts'][name]['providers']
                    for role, calculation in results.items():
                        record = original[row['providers'][role]]
                        target = pd.read_parquet(verify_ref(record['target_ref'], REPO)).set_index('formation_date')
                        target.index = pd.DatetimeIndex(target.index)
                        target = target.rename_axis(None)
                        receipt = pd.read_parquet(verify_ref(record['receipt_ref'], REPO))
                        pd.testing.assert_frame_equal(calculation.targets[role], target, check_exact=True)
                        pd.testing.assert_frame_equal(calculation.receipts[role], receipt, check_exact=True)
                        parity.append({'item': item, 'cohort': name, 'role': role, 'target_and_receipt_exact': True,
                                       'target_ref': record['target_ref'], 'receipt_ref': record['receipt_ref']})
                if name not in selected:
                    continue
                policy = measured(item+'/'+name+'/Source85_Base_binding',
                                  lambda: trend_base.resolve(deployed, row['experiment'], window, REPO))
                references = {**{k: nas_reference(v) for k, v in policy['references'].items()},
                              'signal_quotes': sources['signal_quotes']}
                formats = {**FORMATS, 'signal_quotes': {'format': 'parquet'}}
                if key == 'credit_confirmation':
                    references['margin'], formats['margin'] = sources['margin'], {'format': 'parquet'}
                declarations = {}
                for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1)]:
                    calculation = results[role]
                    folder = output/item/name
                    folder.mkdir(parents=True, exist_ok=True)
                    calculation.targets[role].rename_axis('formation_date').reset_index().to_parquet(folder/(role+'-targets.parquet'), index=False)
                    calculation.receipts[role].to_parquet(folder/(role+'-receipt.parquet'), index=False)
                    declarations[role] = {'definition': row['experiment'],
                        'mechanism': 'quant_research_signals.trend.confirmation_allocation',
                        'parameters': {'key': key, 'direction': direction, **window}, 'clock': CLOCK,
                        'roles': [role], 'limitations': list(limits),
                        'preparation': 'quant_research_signals.trend.confirmation_inputs',
                        'preparation_parameters': parameters}
                declared_cohorts[name] = {'view': {'references': references, 'formats': formats,
                                                  'limitations': list(limits)},
                                          'specifications': declarations, 'base_accounts': policy['base_accounts']}
            scope = {**SCOPE, 'limitations': list(limits), 'task_seconds': 3600,
                     'budget_basis': 'Selected T42 historical source preparation; at most two processes and 4 GiB; no account timing claimed.'}
            coverage = [value for value in checks if value['item'] == item and value['cohort'] in selected]
            card = {'parent_mechanism': row['experiment']['mechanism'], 'classification': 'inherited',
                    'history_refs': [sources['original_catalog'], sources['original_formula'],
                                     sources['original_targets_manifest'], sources['native_signal_protocol']],
                    'source_status': 'available',
                    'coverage': json.dumps(coverage, ensure_ascii=False),
                    'publication_frequency': 'Five actual sessions per original formation; margin is visible through its original available_at and ten-calendar-day freshness.',
                    'effective_events': min(value['target_interventions'] for value in coverage),
                    'vintage_status': 'conditional', 'question': row['experiment']['hypothesis'],
                    'decision': 'proceed_historical',
                    'reason': 'Complete retained source fields and original controls are available. effective_events is the minimum per-cohort count of candidate/control target L1 differences strictly above 1e-8, calculated by the original campaign evaluator; it is neither the formation grid nor an independent statistical sample.',
                    'next_step': 'Root source/execution admission and committed batch freeze, then only the three missing cohorts with original descriptive_comparison_v1; preserve PIT/capacity/future and old exposure limitations.'}
            card_path = output/item/'feasibility.json'
            write_json(card_path, card)
            write_json(output/item/'feasibility-check.json', assess_feasibility(card, workspace=REPO))
            items[item] = {'definition': row['experiment'], 'provider_module': 'quant_research_signal_runtime.trend_provider',
                           'provider_input': {'cohorts': declared_cohorts, 'scope': scope,
                                              'source_refs': list(sources.values()), 'deployed_base': deployed},
                           'evaluation_spec': {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'campaign_v1',
                                               'gate': {'rule': 'campaign_gate_v1'}},
                           'feasibility_ref': trend_provider.reference(card_path)}
        write_json(output/'source-checks.json', checks)
        write_json(output/'golden-parity.json', parity)
        write_json(output/'source-target-differences.json', source_changes)
        write_json(output/'declaration-template.json', {'schema': 'signal_role_batch_v1',
                   'output_root': str(research_root/'campaigns'), 'account_cache': str(research_root/'accounts'), 'items': items})
        summary = {'schema': 'selected_trend_confirmation_preparation_v1', 'source_version': state['active_version'],
                   'items': list(items), 'selected_cohorts': list(selected), 'preparation_checks': checks,
                   'old_golden_roles_exact': len(parity), 'source_target_changes': source_changes,
                   'declaration_pending': ['Root source review', 'src execution admission', 'committed shared release'],
                   'accounts_executed': 0, 'central_writes': 0, 'old_tools_executed': 0,
                   'stages': stages, 'raw_source_refs': sources,
                   'code_files': {name: file_hash(REPO/name) for name in
                       ['src/quant_research_signals/trend.py', 'src/quant_research_signal_runtime/trend_provider.py',
                        'tests/engineering/trend_pilot.py']}}
        write_json(output/'preparation.json', summary)
    return {'prepared_cohorts': len(selected)*len(items), 'old_golden_roles_exact': len(parity),
            'accounts_executed': 0, 'wall_seconds': observation['wall_seconds']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('base-chain').add_argument('--output', type=Path, required=True)
    commands.add_parser('qualification-check').add_argument('--output', type=Path, required=True)
    confirmation = commands.add_parser('confirmation-prepare')
    confirmation.add_argument('--output', type=Path, required=True)
    confirmation.add_argument('--research-root', type=Path, required=True)
    declaration = commands.add_parser('public-declaration')
    declaration.add_argument('--trial', default='TREND61-CLOSE-VWAP')
    declaration.add_argument('--cohort', action='append', choices=PERIOD_COHORTS)
    declaration.add_argument('--output', type=Path, required=True)
    public = commands.add_parser('public-campaign')
    public.add_argument('--output', type=Path, required=True)
    public.add_argument('--golden', type=Path, default=ROOT/'golden1')
    public.add_argument('--processes', type=int, choices=(1, 2), default=2)
    source85 = commands.add_parser('source85')
    source85.add_argument('--output', type=Path, required=True)
    source85.add_argument('--prepare-only', action='store_true')
    for name in ('campaign', 'campaign-period', 'ordinary-period'):
        command = commands.add_parser(name)
        command.add_argument('--trial', required=True)
        command.add_argument('--providers', type=Path, required=True)
        command.add_argument('--output', type=Path, required=True)
        if name != 'ordinary-period':
            command.add_argument('--level', choices=('per_cohort', 'pooled'), default='per_cohort')
            command.add_argument('--processes', type=int, default=2)
    for name in ('compare-campaign', 'check-campaign-period'):
        command = commands.add_parser(name)
        command.add_argument('--trial', required=True)
        command.add_argument('--campaign', type=Path, required=True)
        if name == 'compare-campaign':
            command.add_argument('--run', type=Path, required=True)
        else:
            command.add_argument('--golden', type=Path, required=True)
    for name in ('freeze', 'targets', 'run', 'compare', 'freeze-period', 'targets-period', 'accounts-period',
                 'golden-period', 'check-period'):
        command = commands.add_parser(name)
        if name != 'golden-period':
            command.add_argument('--trial', required=True)
        if name != 'compare':
            command.add_argument('--output', type=Path, required=True)
        if name in ('targets', 'run', 'targets-period', 'accounts-period', 'check-period'):
            command.add_argument('--providers', type=Path, required=name != 'run')
        if name == 'check-period':
            command.add_argument('--golden', type=Path, required=True, help='root written by golden-period')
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
    if args.command == 'base-chain':
        result = base_chain(args.output)
    elif args.command == 'source85':
        result = source85_check(args.output, accounts=not args.prepare_only)
    elif args.command == 'qualification-check':
        result = qualification_check(args.output)
    elif args.command == 'confirmation-prepare':
        result = confirmation_prepare(args.output, args.research_root)
    elif args.command == 'public-declaration':
        result = public_declaration(args.trial, args.output, args.cohort or ['cash_start_2023'])
    elif args.command == 'public-campaign':
        result = public_campaign(args.output, args.golden, args.processes)
    elif args.command in ('campaign', 'campaign-period'):
        result = run_campaigns(args.trial, args.providers, args.output, period=args.command == 'campaign-period',
                               level=args.level, processes=args.processes)
    elif args.command == 'ordinary-period':
        result = ordinary_period(args.trial, args.providers, args.output)
    elif args.command == 'compare-campaign':
        result = compare_campaign(args.trial, args.campaign, args.run)
    elif args.command == 'check-campaign-period':
        result = check_campaign_period(args.trial, args.campaign, args.golden)
    elif args.command == 'freeze':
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
    elif args.command == 'golden-period':
        result = golden_period(args.output)
    elif args.command == 'check-period':
        result = check_period(args.trial, args.providers, args.golden, args.output)
    else:
        result = compare(args.trial, args.run)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
