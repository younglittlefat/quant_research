"""Frozen AER signal roles and the actual deployed daily Base on the native ETF account."""
from dataclasses import asdict
from copy import deepcopy
import json
import math
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash
from quant_research.continuity.contracts import environment_identity, require, runtime_identity, verify_ref
from quant_research.core.experiment import Experiment, canonical_hash
from quant_research.core.aer_evaluation import ACCOUNT_TABLES
from quant_research.lanes import aer_actual
from quant_research.lanes.capital import initial_cash_for
from quant_research_signal_runtime import adapter
from quant_research_signals import model


LANE = 'adaptive_etf_rotation'
SCHEMA = 'signal_aer_provider_v1'


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _read(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes'), 'AER reference bytes missing or changed')
    return json.loads(path.read_bytes())


def _function(name):
    if name is None:
        return None
    module, function = name.rsplit('.', 1)
    require((module.startswith('quant_research_signals.') or module == 'quant_research_signal_runtime.adapter')
            and module in sys.modules, 'signal function must be in a loaded frozen signal module')
    value = getattr(sys.modules[module], function, None)
    require(callable(value) and value.__module__ == module and value.__qualname__ == function,
            'signal function declaration differs')
    return value


def specification(body):
    body = dict(body)
    for key in ('mechanism', 'preparation'):
        body[key] = _function(body.get(key))
    for key in ('roles', 'limitations'):
        body[key] = tuple(body[key])
    return model.SignalSpec(**body)


def _scope(scope):
    require(scope.get('rule') == 'signal_limited_adoption_v1' and scope.get('lane') == LANE
            and scope.get('capability') == 'weights' and scope.get('account_model') == 'aer_actual_daily_etf',
            'unsupported AER adoption scope')
    require(scope.get('initial_cash') == initial_cash_for(LANE), 'AER capital differs from lane settings')
    require(scope.get('concurrency') in (1, 2), 'AER scope runs one or two account processes')
    require(scope.get('budget_basis') and scope.get('stop_rule') and scope.get('limitations'),
            'scope needs resource basis, stop rule and source limitations')
    for key in ('prepare_seconds', 'task_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(key)
        require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                'finite positive adoption budget required', field=key)
    return scope


def _references(value):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= set(value):
            yield value
        else:
            for child in value.values():
                yield from _references(child)
    elif isinstance(value, (tuple, list)):
        for child in value:
            yield from _references(child)


def _unique(refs):
    return list({(ref['path'], ref['sha256']): ref for ref in refs}.values())


def _body(spec):
    body = asdict(spec)
    for key in ('mechanism', 'preparation'):
        function = getattr(spec, key)
        body[key] = function.__module__+'.'+function.__qualname__ if function else None
    return body


def _quote_subset(actual, expected, *, fallback_base_quotes=None, fallback_execution_marks=None):
    """An admitted history may be a strict dated subset of the execution snapshot."""
    actual, expected = actual.copy(), expected.copy()
    for frame in (actual, expected):
        frame.trade_date = pd.to_datetime(frame.trade_date)
        require(not frame.duplicated(['trade_date', 'ts_code']).any(), 'AER quote source has duplicate keys')
    actual, expected = (frame.set_index(['trade_date', 'ts_code']) for frame in (actual, expected))
    require(set(actual.columns) <= set(expected.columns), 'AER signal quote fields leave the execution snapshot')
    shared = actual.index.isin(expected.index)
    pd.testing.assert_frame_equal(actual.loc[shared], expected.loc[actual.index[shared], actual.columns], check_exact=True)
    additional = actual.loc[~shared]
    if not len(additional):
        return
    require(fallback_base_quotes is not None, 'AER signal quote keys leave the execution snapshot')
    base = fallback_base_quotes.copy()
    base.trade_date = pd.to_datetime(base.trade_date)
    require(not base.duplicated(['trade_date', 'ts_code']).any(), 'AER Base quote source has duplicate keys')
    base = base.set_index(['trade_date', 'ts_code'])
    fields = {'raw_open': 'open', 'raw_close': 'close', 'raw_pre_close': 'pre_close',
              'raw_volume': 'volume', 'observed_quote': 'observed_quote'}
    require(set(fields) <= set(additional.columns) and set(fields.values()) <= set(base.columns) and
            additional.index.isin(base.index).all(), 'AER additional quotes lack frozen Base source coverage')
    pd.testing.assert_frame_equal(additional[list(fields)].rename(columns=fields),
                                  base.loc[additional.index, list(fields.values())], check_exact=True)
    require(fallback_execution_marks is not None and 'eligible' in additional,
            'AER additional quotes lack frozen formation eligibility')
    marks = fallback_execution_marks.copy()
    marks.trade_date = pd.to_datetime(marks.trade_date)
    require(not marks.duplicated(['trade_date', 'ts_code']).any(), 'duplicate AER execution eligibility keys')
    marks = marks.set_index(['trade_date', 'ts_code'])
    require('eligible' in marks and additional.index.isin(marks.index).all(),
            'AER additional quote eligibility leaves the frozen snapshot')
    pd.testing.assert_series_equal(additional.eligible, marks.loc[additional.index, 'eligible'], check_exact=True)


def _account_schema(schema, targets, receipt, snapshot, workspace):
    """Validate a saved account's exact wire schema against the original math inputs."""
    require(set(schema) == {'schema', 'base_targets_ref', 'base_receipt_ref',
                            'execution_marks_ref', 'capacity_amounts_ref'} and
            schema['schema'] == 'aer_saved_account_schema_v1', 'unknown AER account schema')
    saved_targets = pd.read_parquet(verify_ref(schema['base_targets_ref'], workspace)).set_index('formation_date')
    require(saved_targets.columns.is_unique and set(targets.columns) <= set(saved_targets.columns),
            'saved AER account omits an original math carrier')
    extras = saved_targets.columns.difference(targets.columns)
    require(saved_targets[extras].eq(0).all().all() and
            all(saved_targets[code].dtype == 'float64' for code in extras),
            'saved AER account extra carriers must be exact float64 zeros')
    pd.testing.assert_frame_equal(targets.rename_axis('formation_date'),
        saved_targets.loc[:, targets.columns], check_exact=True)
    saved_receipt = pd.read_parquet(verify_ref(schema['base_receipt_ref'], workspace))
    omitted = set(receipt.columns)-set(saved_receipt.columns)
    require(omitted <= {'instruction_status', 'actual_target_event'},
            'saved AER account omits an unknown Base receipt field')
    require(set(saved_receipt.columns)-set(receipt.columns) <= {'source_qualified'},
            'saved AER account adds an unknown Base receipt field')
    serialized = receipt.copy()
    if 'source_qualified' not in serialized and 'source_qualified' in saved_receipt:
        require(saved_receipt.source_qualified.dtype == 'int64' and saved_receipt.source_qualified.eq(1).all(),
                'saved AER source qualification must be the original constant one')
        serialized['source_qualified'] = 1
    serialized = serialized.loc[:, saved_receipt.columns]
    pd.testing.assert_frame_equal(serialized, saved_receipt, check_exact=True)
    for name in ('execution_marks', 'capacity_amounts'):
        ref = schema[name+'_ref']
        require(name in snapshot.manifest['entries'] and
                ref['sha256'] == snapshot.manifest['entries'][name]['sha256'],
                'AER account market table differs from the frozen execution snapshot', table=name)
        verify_ref(ref, workspace)
    require(set(saved_targets.columns) <= set(snapshot.table('base_quotes').ts_code),
            'saved AER account carrier lacks original quotes')
    return {'columns': list(saved_targets.columns), 'receipt': serialized,
            'omitted_receipt_fields': sorted(omitted)}


def _unheld_prefix(snapshot, targets, execution):
    """Use full source history and strict zero targets from the independent empty start."""
    require(execution.get('initial_positions', {}) == {}, 'AER saved schema requires an empty account start')
    raw = snapshot.table('base_quotes').copy()
    raw.trade_date = pd.to_datetime(raw.trade_date)
    prices = raw[['open', 'close', 'pre_close']]
    valid = raw.observed_quote.eq(True) & (np.isfinite(prices) & prices.gt(0)).any(axis=1)
    first = raw.loc[valid].groupby('ts_code').trade_date.min()
    require(set(targets.columns) <= set(first.index), 'AER missing-prefix proof lacks a real first quote')
    before_first = pd.DataFrame({code: targets.index < first[code] for code in targets.columns}, index=targets.index)
    return before_first & targets.eq(0).cummin()


def _account_source_preflight(account, targets, permissions, execution):
    """Retain missing prices while proving an empty account cannot need a prefix cell."""
    from quant_research.lanes.aer_source_preflight import quote_preflight
    from quant_research.markets.etf_session import session_quotes
    report = quote_preflight(account.quotes, sources=account.sources, clock=account.session['clock'],
                             permissions=permissions, session=account.session)
    projected, eligible = session_quotes(account.quotes, account.session)
    unheld_prefix = _unheld_prefix(account.snapshot, targets, execution) & ~eligible
    missing, unresolved = {}, 0
    for field, frame in projected.items():
        invalid = ~np.isfinite(frame) | (frame.lt(0) if field == 'volume' else frame.le(0))
        if field == 'volume':
            invalid &= eligible
        ignored = invalid & unheld_prefix
        unresolved += int((invalid & ~unheld_prefix).to_numpy().sum())
        missing[field] = {code: [str(day.date()) for day in frame.index[ignored[code]]]
                          for code in frame.columns if ignored[code].any()}
    report['original_unresolved_input_cells'] = report['unresolved_input_cells']
    report['unresolved_input_cells'] = unresolved
    report['execution_inputs_ready'] = unresolved == 0
    report['provably_unheld_missing_prefix'] = {'cells': sum(len(days) for values in missing.values() for days in values.values()),
        'fields': missing,
        'scope': 'Empty initial positions, before every original effective price and before any nonzero target, with explicit unavailable session. Missing prices remain missing. First quote is not a listing-date or PIT certificate.'}
    if not unresolved and report['original_unresolved_input_cells']:
        report['backtest_readiness'] = 'replayable_with_disclosed_unheld_missing_prefix'
    return report


def _serialize_account(prepared, schema, validated, base_config, request, *, base):
    """Project after calculation, retaining the frozen original execution marks."""
    from quant_research.markets.etf_session import session_quotes
    old = prepared['adapter']
    targets = prepared['targets'].reindex(columns=validated['columns'], fill_value=0.)
    source_refs = {key: base_config[key] for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    account = aer_actual.ActualDailyETF(old.snapshot, targets, old.initial_cash, source_refs)
    marks = old.snapshot.table('execution_marks').copy()
    marks.trade_date = pd.to_datetime(marks.trade_date)
    require(not marks.duplicated(['trade_date', 'ts_code']).any(), 'duplicate AER execution marks')
    require(marks.eligible.dtype.kind in ('b', 'i', 'u') and not marks.eligible.isna().any() and
            marks.eligible.isin([0, 1]).all(), 'saved AER source eligibility must be explicit boolean or binary integer')
    def panel(field):
        return marks.pivot(index='trade_date', columns='ts_code', values=field).reindex(
            index=targets.index, columns=targets.columns)
    eligibility = panel('eligible')
    requested_keys = pd.MultiIndex.from_product([targets.index, targets.columns])
    source_keys = pd.MultiIndex.from_frame(marks[['trade_date', 'ts_code']])
    absent = pd.DataFrame((~requested_keys.isin(source_keys)).reshape(targets.shape),
                          index=targets.index, columns=targets.columns)
    raw_missing = pd.DataFrame(True, index=targets.index, columns=targets.columns)
    for field in ('open', 'close', 'pre_close'):
        raw_missing &= account.quotes[field].isna()
    permitted_absence = _unheld_prefix(old.snapshot, targets, request['execution']) & raw_missing
    require(not (absent & ~permitted_absence).any().any(),
            'saved AER session key is absent outside a provably unheld missing-price prefix')
    eligibility = eligibility.mask(absent, False).astype(bool)
    account.session = {'clock': 'first_tradable_print', 'eligible': eligibility,
                       'valuation_open': panel('valuation_open'), 'valuation_close': panel('valuation_close')}
    require(request['execution'].get('clock', 'first_tradable_print') == account.session['clock'],
            'saved AER account execution clock differs')
    if getattr(old, 'session', None) is not None:
        for key, frame in old.session.items():
            if isinstance(frame, pd.DataFrame):
                pd.testing.assert_frame_equal(frame, account.session[key].loc[:, frame.columns], check_exact=True)
            else:
                require(frame == account.session[key], 'saved AER session changes the original clock')
    session_quotes(account.quotes, account.session)
    amounts = old.snapshot.table('capacity_amounts').copy()
    amounts.trade_date = pd.to_datetime(amounts.trade_date)
    require(not amounts.duplicated(['trade_date', 'ts_code']).any(), 'duplicate AER capacity observations')
    account.adv = amounts.pivot(index='trade_date', columns='ts_code', values='amount').sort_index().rolling(
        20, min_periods=20).mean()*1000.
    account.account_tables = ACCOUNT_TABLES
    account.account_window = dict(request['window'])
    account.execution_sources = {'etf': old.snapshot.identity}
    details = dict(prepared['details'])
    if base:
        details['source_receipt'] = details['receipt']
        details['receipt'] = validated['receipt']
    report = _account_source_preflight(account, targets, base_config.get('permission_receipts', []), request['execution'])
    report['absent_session_keys_projected_unavailable'] = {
        'keys': int(absent.to_numpy().sum()),
        'dates': {code: [str(day.date()) for day in targets.index[absent[code]]]
                  for code in targets.columns if absent[code].any()},
        'scope': 'Only source-absent keys with all three raw prices missing and the same empty zero-target prefix proof. Original recorded eligibility values and valuation marks remain unchanged.'}
    return {**prepared, 'adapter': account, 'targets': targets, 'details': details, 'source_preflight': report,
            'account_schema_provenance': {'declaration': schema,
                'original_math_columns': list(prepared['targets'].columns),
                'unserialized_base_receipt_fields': validated['omitted_receipt_fields'],
                'finite_c889_representation': base_config.get('finite_c889_representation')}}


def _native_prefixes(config, workspace):
    """One materialized model stream is shared by every independent cohort."""
    from quant_research_signal_runtime import aer_deployed
    native = aer_deployed.load_base(config['native_base_ref'], workspace=workspace)
    require(all(config[key] == native[key] for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')),
            'AER native Base refs differ from the declared stream')
    if native['mode'] == 'c889_deployed_base_only':
        return aer_deployed.load_c889_base_prefixes(native['decisions_ref'], native['batch_result_ref'],
            policy_ref=native['c889_policy_ref'], calendar_ref=native['calendar_ref'],
            cohort='continuous', workspace=workspace)
    return aer_actual.load_prefixes(config, workspace)


def _native_calendar(config, workspace, start, end):
    """Use the same verified raw/assembled calendar as the native model stream."""
    from quant_research_signal_runtime import aer_deployed
    sessions = pd.DatetimeIndex(aer_deployed._c889_sessions(
        config['calendar_ref'], str(end.date()), workspace))
    return sessions[sessions >= start]


def _cost_router_shadow(cohort, name):
    """Bind this reconstruction's explicit shadow to its own native Base cohort."""
    from quant_research_signals import aer_cost_router
    if not any(spec.preparation is aer_cost_router.prepare for spec in cohort['specs'].values()):
        return
    contract = cohort['view'].values['shadow_contract']
    require(cohort.get('native_base_ref') is not None
            and contract.get('native_base_ref') == cohort['native_base_ref']
            and contract.get('cohort') == name and contract.get('window') == cohort['window'],
            'AER cost-router shadow differs from its native Base cohort')
    base = cohort['view'].values['base'].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    base = base.set_index('formation_date').loc[cohort['window']['start']:cohort['window']['end']]
    base = base.reindex(columns=cohort['base_config']['execution_codes'], fill_value=0.).rename_axis(None)
    from quant_research.runner import frame_identity
    require(contract.get('identity', {}).get('targets') == frame_identity(base),
            'AER cost-router shadow targets differ from this cohort Base')


def _cohort_role_scope(role_sets, declaration, workspace):
    """Verify explicit supplemental absences without weakening required comparisons."""
    role_sets = {name: set(roles) for name, roles in role_sets.items()}
    if declaration is None:
        first = next(iter(role_sets.values()))
        require(all(roles == first for roles in role_sets.values()), 'cohorts differ in AER roles')
        return None
    require(isinstance(declaration, dict) and set(declaration) == {'mandatory', 'supplemental', 'absent'},
            'AER role scope needs mandatory, supplemental and absent declarations')
    for key in ('mandatory', 'supplemental'):
        names = declaration[key]
        require(isinstance(names, list) and all(isinstance(name, str) and name for name in names)
                and len(names) == len(set(names)), 'AER role scope names must be unique lists')
    mandatory, supplemental = map(set, (declaration['mandatory'], declaration['supplemental']))
    require('candidate' in mandatory and 'base' not in mandatory | supplemental
            and not mandatory & supplemental, 'AER role scope overlaps or omits candidate')
    absences = declaration['absent']
    require(isinstance(absences, dict) and set(absences) <= set(role_sets),
            'AER supplemental absence names an unknown cohort')
    for cohort, roles in role_sets.items():
        require(mandatory <= roles <= mandatory | supplemental,
                'AER cohort omits a mandatory role or adds an undeclared role', cohort=cohort)
        missing = supplemental - roles
        declared = absences.get(cohort, {})
        require(isinstance(declared, dict) and set(declared) == missing,
                'AER supplemental absences differ from actual roles', cohort=cohort)
        for role, evidence in declared.items():
            require(isinstance(evidence, dict) and set(evidence) == {'reason', 'evidence_ref'}
                    and isinstance(evidence['reason'], str) and evidence['reason'].strip(),
                    'AER supplemental absence needs a reason and evidence', cohort=cohort, role=role)
            verify_ref(evidence['evidence_ref'], workspace)
    return deepcopy(declaration)


def freeze(cohorts, *, scope, destination, source_refs, source_release=None, execution_admission_ref=None,
           workspace=None, role_scope=None):
    """Freeze cohort -> {view, specs, base_config, window}, returning cohort -> role -> provider.

    Each public role maps to one single-arm SignalSpec. ``base_config`` is the original
    aer_actual configuration, including the true physical-prefix stream and official calendar.
    The caller supplies each empty-start cohort's own window and inputs. This performs no
    signal calculation, account replay, source admission or research registration.
    """
    _scope(scope)
    workspace = Path(workspace or Path.cwd())
    require(cohorts and source_refs, 'AER freeze needs cohorts and source evidence')
    role_scope = _cohort_role_scope({name: row['specs'] for name, row in cohorts.items()}, role_scope, workspace)
    if role_scope is not None:
        source_refs = _unique([*source_refs, *[entry['evidence_ref']
            for absent in role_scope['absent'].values() for entry in absent.values()]])
    code_files, windows, frozen = None, [], {}
    for name, cohort in cohorts.items():
        specs, view = dict(cohort['specs']), cohort['view']
        require(specs and 'candidate' in specs and 'base' not in specs and len(specs) <= scope['max_definitions'],
                'AER roles need a candidate and no reserved Base name', cohort=name)
        observations = cohort.get('conditional_observations', {})
        require(isinstance(observations, dict) and set(observations) <= {'candidate'},
                'conditional observation must name the exact candidate role')
        for role, observation in observations.items():
            require(isinstance(observation, dict) and set(observation) == {'instrument','authorization_ref'},
                    'conditional observation needs instrument and explicit authorization')
            from quant_research.continuity.implementation import conditional_authorization
            conditional_authorization(observation['authorization_ref'], {
                'item_id':specs[role].definition['item_id'], 'cohort':name, 'role':role,
                'window':cohort['window'], 'instrument':observation['instrument']}, workspace)
            source_refs = _unique([*source_refs, observation['authorization_ref']])
        # Risk/covariance panels belong to the mechanisms that consume them.
        # A shadow-driven router uses its retained market history instead.
        from quant_research_signals import aer_cost_router
        required_inputs = ({'base'} if all(spec.preparation is aer_cost_router.prepare
                                          for spec in specs.values()) else {'base', 'returns', 'observed'})
        require(required_inputs <= set(view.references), 'AER Base and risk inputs missing')
        _cost_router_shadow(cohort, name)
        for role, spec in specs.items():
            require(len(spec.roles) == 1 and spec.definition['lane'] == LANE and spec.capability == 'weights',
                    'each AER role needs one declared weight arm', role=role)
            require(code_files is None or spec.code_files == code_files, 'AER signal code differs between roles')
            code_files = spec.code_files
            experiment = Experiment(**spec.definition)
            require(spec.clock.get('timezone') == 'Asia/Shanghai' and
                    spec.clock.get('information_cutoff') == '23:59' and spec.clock.get('execution') == 'T+1'
                    and experiment.timezone == 'Asia/Shanghai' and experiment.decision_time == '23:59'
                    and experiment.execution_time == '09:30',
                    'AER signal clock differs from the actual daily Base and source visibility rule')
            prepared = spec.input_hashes['prepared_values']
            adapter._validate_spec(spec, view, environment_identity(), adapter.input_fingerprint(view.values,
                version=prepared.split(':')[0] if ':' in prepared else 'legacy'))
            adapter.verify_code(spec.code_files, spec.mechanism)
            require(spec.preparation is not None and spec.preparation_parameters.get('window') == cohort['window'],
                    'AER signal preparation must name its exact cohort', role=role)
        base_config = dict(cohort['base_config'])
        if cohort.get('native_base_ref') is not None:
            from quant_research_signal_runtime import aer_deployed
            require('finite_c889_representation' not in base_config and cohort.get('account_schema') is None,
                    'native AER Base cannot be relabelled as an old saved-account schema')
            codes = base_config.get('execution_codes', [])
            require(codes and len(set(codes)) == len(codes), 'native AER execution carriers must be explicit and unique')
            native = aer_deployed.load_base(cohort['native_base_ref'], workspace=workspace)
            base_config.update({key: native[key] for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')})
            base_config['native_base_ref'] = cohort['native_base_ref']
        snapshot = Snapshot(workspace/base_config['snapshot_root'])
        require(snapshot.identity == base_config['snapshot_identity'], 'AER execution snapshot changed')
        for quote_name, table in (('quotes', 'etf_quotes'), ('base_quotes', 'base_quotes')):
            if quote_name in view.references:
                _quote_subset(view.values[quote_name], snapshot.table(table),
                    fallback_base_quotes=snapshot.table('base_quotes') if quote_name == 'quotes' else None,
                    fallback_execution_marks=snapshot.table('execution_marks') if quote_name == 'quotes' else None)
        account_schema = cohort.get('account_schema')
        if account_schema is not None:
            base_targets, base_receipt = aer_actual.load_prefixes(base_config, workspace)
            base_targets = base_targets.loc[cohort['window']['start']:cohort['window']['end']].reindex(
                columns=base_config['execution_codes'], fill_value=0.)
            base_receipt = base_receipt[base_receipt.formation_date.isin(base_targets.index)].reset_index(drop=True)
            _account_schema(account_schema, base_targets, base_receipt, snapshot, workspace)
        refs = [*view.references.values(), *_references(base_config), *_references(account_schema),
                reference(snapshot.root/'manifest.json')]
        if cohort.get('native_base_ref') is not None:
            require({'execution_marks', 'capacity_amounts'} <= set(snapshot.manifest['entries']),
                    'native AER Base needs original executable sessions and capacity observations')
            refs.extend(_references(native))
        refs.extend(reference(snapshot.root/entry['file']) for entry in snapshot.manifest['entries'].values())
        refs = _unique(refs)
        for ref in refs:
            verify_ref(ref, workspace)
        window = cohort['window']
        windows.append(window)
        frozen[name] = {'window': window, 'references': view.references, 'formats': view.values['_input_formats'],
            'limitations': list(view.limitations), 'roles': {role: _body(spec) for role, spec in specs.items()},
            'base_config': base_config, 'dependencies': refs}
        if account_schema is not None:
            frozen[name]['account_schema'] = account_schema
        if observations:
            frozen[name]['conditional_observations'] = deepcopy(observations)
    require(len({json.dumps(window, sort_keys=True) for window in windows}) == len(windows),
            'AER cohort windows must be distinct')
    for ref in [*source_refs, *([execution_admission_ref] if execution_admission_ref is not None else [])]:
        verify_ref(ref, workspace)
    destination = Path(destination).resolve()
    require(not destination.exists(), 'frozen provider destination already exists')
    destination.mkdir(parents=True)
    mappings = {}
    dependencies_code = dict(code_files)
    if any(row['base_config'].get('native_base_ref') for row in frozen.values()):
        # Also bind the Base's pure functions for callers using a minimal
        # candidate spec rather than source_identity's full pure-package set.
        dependencies_code.update({name[:-3].replace('/', '.'): digest
                                  for name, digest in native['code_files'].items()})
    for name, digest in dependencies_code.items():
        if not name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            continue
        source = Path(sys.modules[name].__file__)
        require(file_hash(source) == digest, 'AER signal changed during freeze')
        target = destination/'src'/Path(*name.split('.'))
        target = target/'__init__.py' if hasattr(sys.modules[name], '__path__') else target.with_suffix('.py')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        mappings[name] = reference(target)
    entry = destination/'provider.py'
    shutil.copyfile(__file__, entry)
    packet = {'schema': SCHEMA, 'scope': scope, 'cohorts': frozen, 'source_refs': source_refs,
        'runtime': runtime_identity(), 'environment': environment_identity(),
        'source_release': source_release, 'execution_admission_ref': execution_admission_ref}
    if role_scope is not None:
        packet['role_scope'] = role_scope
    path = destination/'packet.json'
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    packet_ref = reference(path)
    providers = {}
    for name, cohort in frozen.items():
        dependencies = _unique([*mappings.values(), packet_ref, *cohort['dependencies'], *source_refs,
                               *([execution_admission_ref] if execution_admission_ref is not None else [])])
        providers[name] = {role: {'entrypoint': reference(entry), 'function': 'prepare', 'dependency_mode': 'frozen',
            'dependency_modules': mappings, 'dependencies': dependencies,
            'config': {'packet_ref': packet_ref, 'cohort': name, 'role': role}}
            for role in [*sorted(cohort['roles'], key=lambda r: (r != 'candidate', r)), 'base']}
    return providers


def freeze_declaration(config, *, workspace, destination):
    from quant_research_signal_runtime.declarations import signal_cohorts
    config = deepcopy(config)
    if config.get('role_scope') is not None:
        _cohort_role_scope({name: row['specifications'] for name, row in config['cohorts'].items()},
                          config['role_scope'], workspace)
    generated = {}
    for cohort in config['cohorts'].values():
        native_ref = cohort.get('native_base_ref')
        if native_ref is None:
            continue
        require('finite_c889_representation' not in cohort['base_config'] and cohort.get('account_schema') is None,
                'native AER Base cannot be relabelled as an old saved-account schema')
        # A declared native Base is the sole source of the candidate's Base
        # input too. Researchers must not rebuild this wide frame in scripts.
        refs = cohort['view']['references']
        require('base' not in refs, 'native AER Base input is derived from native_base_ref; omit view.base')
        codes = cohort['base_config'].get('execution_codes', [])
        key = canonical_hash({'native_base_ref': native_ref, 'execution_codes': codes})
        if key not in generated:
            from quant_research_signal_runtime import aer_deployed
            native = aer_deployed.load_base(native_ref, workspace=workspace)
            binding = {**cohort['base_config'], 'native_base_ref': native_ref,
                       **{name: native[name] for name in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}}
            targets, _ = _native_prefixes(binding, workspace)
            require(codes and len(set(codes)) == len(codes) and set(targets.columns) <= set(codes),
                    'native AER input lacks explicit unique execution carriers')
            folder = Path(destination).with_name(Path(destination).name+'-native-base-inputs')
            if not generated:
                require(not folder.exists(), 'native AER input destination already exists')
                folder.mkdir(parents=True)
            path = folder/(key+'.parquet')
            targets.reindex(columns=codes, fill_value=0.).rename_axis('formation_date').reset_index().to_parquet(path, index=False)
            generated[key] = reference(path)
        refs['base'] = generated[key]
        cohort['view']['formats']['base'] = {'format': 'parquet'}
    cohorts = signal_cohorts(config, workspace)
    providers = freeze(cohorts, scope=config['scope'], destination=destination, source_refs=config['source_refs'],
        source_release=config.get('source_release'), execution_admission_ref=config.get('execution_admission_ref'),
        workspace=workspace, role_scope=config.get('role_scope'))
    result = {'providers': providers, 'scope': config['scope']}
    if config.get('role_scope') is not None:
        result['role_scope'] = config['role_scope']
    return result


def _verify_research(packet, request):
    mandate = request['mandate']
    base = mandate['benchmarks'][mandate['target']]
    require(base.get('function') == 'prepare' and base['entrypoint']['sha256'] == file_hash(__file__)
            and base['config'].get('role') == 'base' and
            base['config'].get('packet_ref') == request['config']['packet_ref'] and
            base['config'].get('cohort') == request['config']['cohort'],
            'formal AER Base must use this frozen provider and cohort')
    require(packet.get('execution_admission_ref'), 'AER public provider needs an execution admission')
    admission = _read(packet['execution_admission_ref'], request['workspace'])
    require(admission.get('status') == 'passed' and admission.get('runtime') == packet['runtime']
            and admission.get('provider_sha256') == file_hash(__file__),
            'AER admission does not cover the actual provider and runtime')
    from quant_research_signal_runtime.release import runtime_paths, verify_release
    sources = {'src/quant_research_signal_runtime/aer_provider.py': __file__}
    if any(row['base_config'].get('native_base_ref') for row in packet['cohorts'].values()):
        from quant_research_signal_runtime import aer_deployed
        sources['src/quant_research_signal_runtime/aer_deployed.py'] = aer_deployed.__file__
    for name in next(iter(next(iter(packet['cohorts'].values()))['roles'].values()))['code_files']:
        if name.startswith(('quant_research_signals', 'quant_research_signal_runtime')):
            module = sys.modules[name]
            relative = 'src/'+name.replace('.', '/')+('/__init__.py' if hasattr(module, '__path__') else '.py')
            sources[relative] = module.__file__
    verify_release(packet.get('source_release') or {}, request['workspace'], frozen_sources=sources,
        required_paths=runtime_paths(request['workspace']) | {Path(request['workspace'])/relative for relative in sources},
        entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))


def prepare(request):
    from quant_research.lanes import stocks, fsta
    from quant_research.adapters import market_inputs
    """Ordinary continuity provider entry, with every role on the true Base's account adapter."""
    from quant_research_signals import aer, aer_cost_router, native, operators, pit, preparation, trend, equity, fire, sector, holdouts
    started = time.perf_counter()
    config = request['config']
    packet = _read(config['packet_ref'], request['workspace'])
    require(packet.get('schema') == SCHEMA, 'unknown AER signal provider packet')
    scope = _scope(packet['scope'])
    require(request['lane'] == LANE and request['execution']['initial_cash'] == scope['initial_cash'],
            'request leaves frozen AER lane or capital')
    require(request['execution'].get('initial_positions', {}) == {}, 'AER cohorts require an independent empty start')
    require(packet['runtime'] == runtime_identity() and packet['environment'] == environment_identity(),
            'frozen AER runtime or environment changed')
    require(config.get('cohort') in packet['cohorts'], 'cohort absent from frozen AER provider')
    frozen = packet['cohorts'][config['cohort']]
    require(request['window'] == frozen['window'], 'request differs from frozen AER cohort')
    role = config.get('role')
    require(role == 'base' or role in frozen['roles'], 'role absent from frozen AER provider')
    if request.get('experiment') is not None:
        require(canonical_hash(Experiment(**request['experiment']).to_dict()) == canonical_hash(
            Experiment(**frozen['roles']['candidate']['definition']).to_dict()),
            'AER request experiment differs from the frozen candidate definition')
    for ref in [*frozen['dependencies'], *packet['source_refs']]:
        verify_ref(ref, request['workspace'])
    if request.get('mandate', {}).get('purpose') == 'research':
        _verify_research(packet, request)
    native_stream = bool(frozen['base_config'].get('native_base_ref'))
    require(not native_stream or request['execution'].get('initial_positions', {}) == {},
            'native AER Base requires the declared independent empty start')
    base_request = {**request, 'config': frozen['base_config']}
    prepared = (aer_actual.prepare(base_request, prefix_loader=_native_prefixes,
                                  calendar_loader=_native_calendar) if native_stream
                else aer_actual.prepare(base_request))
    prepared['targets'] = prepared['targets'].rename_axis(None)
    account_schema = frozen.get('account_schema')
    validated_schema = None
    if account_schema is not None:
        validated_schema = _account_schema(account_schema, prepared['targets'], prepared['details']['receipt'],
                                            prepared['adapter'].snapshot, request['workspace'])
    elif native_stream:
        # Reuse the verified snapshot's actual eligibility/valuation/ADV and
        # the existing empty-prefix proof. No historical target receipt is
        # substituted for a newly computed native model output.
        account_schema = {'schema': 'aer_native_account_schema_v1',
                          'native_base_ref': frozen['base_config']['native_base_ref']}
        validated_schema = {'columns': list(prepared['targets'].columns),
                            'receipt': prepared['details']['receipt'], 'omitted_receipt_fields': []}
    prepared['adapter'].account_tables = ACCOUNT_TABLES
    require(len(prepared['sessions']) <= scope['max_sessions'], 'AER session budget exceeded')
    view = adapter.read_inputs(frozen['references'], frozen['formats'], frozen['limitations'])
    require(max((len(value) for value in view.values.values() if isinstance(value, pd.DataFrame)), default=0)
            <= scope['max_rows'], 'AER input row budget exceeded')
    if role != 'base':
        spec = specification(frozen['roles'][role])
        inputs = spec.preparation(view.values, **spec.preparation_parameters)
        pd.testing.assert_frame_equal(inputs['base'], prepared['targets'], check_exact=True)
        bundle = adapter.build_signal_once(spec, view)
        targets, details = adapter.legacy_output(bundle, spec.roles[0])
        require(targets.index.equals(prepared['sessions']) and targets.columns.equals(prepared['targets'].columns),
                'AER target axes differ from the true Base')
        require(details['decisions'].isin(prepared['sessions']).all(), 'AER decisions leave cohort')
        prepared.update(targets=targets, details=details, signal_identity=bundle.identity)
    if account_schema is not None:
        prepared = _serialize_account(prepared, account_schema, validated_schema, frozen['base_config'], request,
                                      base=role == 'base')
    if role != 'base':
        from quant_research.continuity.implementation import prepare_check
        observation = frozen.get('conditional_observations', {}).get(role)
        if observation is not None:
            from quant_research.continuity.delivery import candidate_identity
            prepared['details']['_conditional_observation'] = {
                'authorization_ref':observation['authorization_ref'], 'packet_ref':config['packet_ref'],
                'cell':{'item_id':spec.definition['item_id'], 'cohort':config['cohort'], 'role':role,
                        'window':frozen['window'], 'instrument':observation['instrument']},
                'candidate_id':candidate_identity(spec.definition), 'code_files':spec.code_files,
                'source_identities':prepared['adapter'].sources, 'workspace':request['workspace']}
        prepared['details']['_implementation_check'] = prepare_check(
            prepared['adapter'], prepared['targets'], prepared['details'],
            prepared['sessions'], request['constraints'])
    prepared['signal_preparation'] = {'total_prepare_seconds': time.perf_counter()-started}
    require(prepared['signal_preparation']['total_prepare_seconds'] <= scope['prepare_seconds'],
            'AER preparation exceeded frozen time budget')
    return prepared


def qualify(request):
    """Preserve the actual deployed Base's evidence-derived qualification checks."""
    return aer_actual.qualify(request)
