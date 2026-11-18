"""Evidence-bound execution checks, without inferring economic merit."""
import numpy as np
import pandas as pd

from .contracts import require
from ..core.experiment import canonical_hash


def prepare_check(adapter, targets, details, sessions, constraints, *, historical_admission=None, historical_inactive_rule=None):
    """Check the actual frozen targets; the provider declares its economic start."""
    from ..runner import frame_identity
    declaration = details.get('implementation')
    version = declaration.get('version', 1) if isinstance(declaration, dict) else 1
    if version == 3:
        from .stateful_implementation import prepare_stateful_check
        return prepare_stateful_check(adapter, targets, details, sessions, constraints)
    fields = {'signal_start', 'required_instruments'}
    if version == 2:
        fields |= {'version', 'participation'}
    require(version in (1, 2), 'unknown implementation declaration version')
    require(isinstance(declaration, dict) and set(declaration) == fields,
            'new candidate needs implementation signal_start and required_instruments (possibly empty)')
    start = pd.Timestamp(declaration['signal_start'])
    codes = declaration['required_instruments']
    require(isinstance(codes, list) and all(isinstance(c, str) and c for c in codes)
            and len(codes) == len(set(codes)), 'invalid required instruments')
    if version == 2:
        modes = declaration['participation']
        require(isinstance(modes, dict) and set(modes) == set(codes) and
                all(v in ('holding', 'new_trade') for v in modes.values()), 'invalid participation modes')
    if historical_inactive_rule is not None:
        require(declaration['signal_start'] is None, 'inactive evidence requires null rule start')
        return _prepare_inactive_supplement(adapter, targets, details, sessions, constraints,
                                            historical_admission, historical_inactive_rule)
    require(declaration['signal_start'] is not None, 'ordinary candidate cannot have null rule start')
    calendar = pd.DatetimeIndex(sessions)
    decision_calendar = calendar
    prior_signal = None
    if start not in calendar:
        require(version == 2 and len(calendar) > 0 and start < calendar[0],
                'implementation start outside frozen calendar')
        market = pd.DatetimeIndex(getattr(getattr(adapter, 'market', None), 'calendar', []))
        require(market.is_unique and market.is_monotonic_increasing and calendar[0] in market,
                'pre-calendar signal needs admitted market calendar')
        first = market.get_loc(calendar[0])
        require(first > 0 and calendar.equals(market[first:first+len(calendar)]),
                'implementation start needs the complete admitted market calendar')
        two_prior = details.get('pre_calendar_execution_delay') == 2
        if two_prior:
            require(adapter.lane == 'bank_fire_cashflow' and first >= 2 and start == market[first-2] and
                    any(job[3] == 2 for job in getattr(adapter, 'account_jobs', [])) and
                    isinstance(historical_admission, dict) and
                    historical_admission.get('schema') == 'archived_definition_supplement_v1' and
                    historical_admission.get('status') == 'descriptive_supplement_only' and
                    historical_admission.get('deployment_allowed') is False and
                    historical_admission.get('definitions') and historical_admission.get('period_plan_ref') and
                    historical_admission.get('historical_inventory_ref'),
                    'two-prior signal needs explicit historical FIRE T+2 evidence')
            decision_calendar = market[first-2:first].append(calendar)
        else:
            require(start == market[first-1], 'implementation start is not the adjacent prior market session')
            decision_calendar = pd.DatetimeIndex([start]).append(calendar)
        prior_signal = {'date': str(start.date()),
                        'market_calendar_sha256': canonical_hash([str(d.date()) for d in market])}
        if two_prior:
            prior_signal['preceding_sessions'] = [str(d.date()) for d in market[first-2:first]]
            prior_signal['historical_admission'] = historical_admission
    wide = targets.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.) if 'formation_date' in targets else targets
    wide = wide.copy(); wide.index = pd.to_datetime(wide.index)
    if prior_signal is not None:
        require(start in wide.index, 'pre-calendar signal has no actual frozen target')
    values = wide.to_numpy(dtype=float)
    require(np.isfinite(values).all() and (values >= 0).all(), 'invalid actual candidate weights')
    require((wide.sum(axis=1) <= constraints['max_gross']+1e-9).all(), 'actual candidate gross exceeds mandate')
    allowed = set(constraints['assets'])
    semantic = allowed & {'PIT沪深主板流通市值上70%'}
    literal = allowed-semantic
    active = wide.where(wide.gt(0)).stack().reset_index()
    active.columns = ['formation_date','ts_code','weight']
    outside = active[~active.ts_code.isin(literal)]
    if len(outside):
        require(semantic == {'PIT沪深主板流通市值上70%'} and adapter.lane == 'bank_fire_cashflow',
                'actual candidate assets leave mandate', instruments=sorted(outside.ts_code.unique()))
        # The admitted stock snapshot already supplies the dated eligible universe.
        members = adapter.context.snapshot('stocks').table('formation_features')[['formation_date','ts_code']].copy()
        members.formation_date = pd.to_datetime(members.formation_date)
        permitted = pd.MultiIndex.from_frame(members.drop_duplicates())
        require(pd.MultiIndex.from_frame(outside[['formation_date','ts_code']]).isin(permitted).all(),
                'actual candidate leaves dated stock universe')
    decisions = pd.DatetimeIndex(details['decisions'])
    require(decisions.is_unique and decisions.is_monotonic_increasing, 'invalid actual decision dates')
    decisions = decisions[decisions >= start]
    indices = decision_calendar.get_indexer(decisions)
    require((indices >= 0).all(), 'actual decision outside execution calendar')
    lo, hi = constraints['holding_sessions']
    gaps = np.diff(indices)
    monthly_schedule = None
    if version == 2 and adapter.lane == 'financial_sector_tactical_allocation' and (lo, hi) == (21, 21):
        # FSTA's frozen POLICY and execution description require historical
        # month ends; 21 is the legacy nominal holding-period summary. Bind the
        # exact admitted Base schedule, never a widened 14..23-day interval.
        from ..lanes.fsta_definitions import POLICY
        snapshot = getattr(adapter, 'snapshot', None)
        require(snapshot is not None and getattr(adapter, 'sources', {}).get('fsta') == snapshot.identity,
                'FSTA monthly schedule needs its admitted source identity')
        require(len(calendar) >= 3 and calendar.is_unique and calendar.is_monotonic_increasing,
                'FSTA monthly schedule needs its admitted execution calendar')
        native = pd.DatetimeIndex(pd.to_datetime(snapshot.table('base_targets').formation_date).unique()).sort_values()
        require(native.notna().all(), 'invalid native FSTA formation dates')
        # Match the native exclusion of the last partial/non-executable month.
        native = native[(native >= calendar[0]) & (native < calendar[-2])]
        expected = pd.DatetimeIndex(calendar.to_series().groupby(calendar.to_period('M')).last())
        expected = expected[expected < calendar[-2]]
        require(native.equals(expected), 'native FSTA source differs from executable month ends')
        expected = native[native >= start]
        require(decisions.equals(expected), 'actual FSTA decisions differ from native monthly schedule')
        target_dates = pd.DatetimeIndex(wide.index[wide.index >= start]).sort_values()
        require(target_dates.equals(expected), 'actual FSTA target dates differ from native monthly schedule')
        monthly_schedule = {'source_identity': snapshot.identity, 'policy_sha256': canonical_hash(POLICY),
                            'formations': len(native),
                            'decision_dates_sha256': canonical_hash([str(d.date()) for d in native])}
    else:
        require(((gaps >= lo) & (gaps <= hi)).all(), 'actual decision cadence leaves mandate',
                observed_gaps=sorted(set(map(int,gaps))), allowed=[lo,hi])
    if 'formation_date' in targets:
        # Cash TargetPolicy/DailyCarryPolicy use actual target rows, not metadata.
        dates = pd.DatetimeIndex(wide.index[wide.index >= start])
        require(dates.isin(decisions).all(), 'actual target dates are not declared decisions')
    require(set(codes) <= set(wide.columns), 'required instrument has no target column')
    extra = {'pre_calendar_signal': prior_signal} if prior_signal is not None else {}
    absent = [code for code in codes if not wide.loc[wide.index >= start, code].gt(0).any()]
    conditional = details.get('_conditional_observation')
    if '_conditional_observation' in details:
        require(isinstance(conditional, dict) and bool(absent),
                'declared conditional observation needs its approved absent required sleeve')
    if absent:
        if conditional is not None:
            extra['conditional_observation'] = _prepare_conditional_observation(
                adapter, wide, details, calendar, absent, conditional)
        # Preserve the old archived-supplement path separately from an explicit
        # exact-cell conditional grant. Ordinary new candidates still fail.
        elif not (isinstance(historical_admission, dict) and
                historical_admission.get('schema') == 'archived_definition_supplement_v1' and
                historical_admission.get('status') == 'descriptive_supplement_only' and
                historical_admission.get('deployment_allowed') is False and
                historical_admission.get('definitions') and
                historical_admission.get('period_plan_ref') and
                historical_admission.get('historical_inventory_ref')):
            require(False, 'required instrument has no positive new-rule target', instrument=absent[0])
        require(len(wide.loc[wide.index >= start]) > 0 and len(decisions) > 0,
                'required absence needs actual targets and decisions')
        if conditional is None:
            extra['historical_absence'] = {
                'required_instruments': absent, 'original_requirement_passed': False,
                'admission': historical_admission,
                'observation': 'No positive frozen target in this period; original participation requirement is unmet.',
                'scope': 'Descriptive archived-definition supplement only; no new candidate or scientific qualification.'}
    if monthly_schedule is not None: extra['native_monthly_schedule'] = monthly_schedule
    if version == 2:
        require(start in decisions, 'version 2 signal_start must be an actual decision')
        selected = wide.reindex(wide.index.union(decisions)).sort_index().ffill().reindex(decisions)
        extra['required_target_schedule'] = {code: [[str(day.date()), float(weight)]
            for day, weight in selected[code].items()] for code in codes}
    return {'schema':version, 'status':('descriptive_condition_not_activated'
            if 'conditional_observation' in extra else 'passed'), 'declaration':declaration, **extra,
            'constraints_sha256':canonical_hash(constraints), 'targets_sha256':frame_identity(targets),
            'receipt_sha256':frame_identity(details['receipt']),
            'decision_dates':[str(d.date()) for d in decisions],
            'calendar_sha256':canonical_hash([str(d.date()) for d in calendar]),
            'scope':'Contract realization only; zero triggers, negative returns and low power are not implementation errors.'}


def inspect_participation(tables, check, delay):
    """Use each engine's own tables and signed quantities; exclude Base warmup."""
    if check.get('historical_inactive_rule') is not None:
        return _inspect_inactive_supplement(tables, check, delay)
    if check['declaration'].get('version') == 3:
        from .stateful_implementation import inspect_stateful_participation
        return inspect_stateful_participation(tables, check, delay)
    if check['declaration'].get('version') == 2:
        return _inspect_declared_participation(tables, check, delay)
    start = pd.Timestamp(check['declaration']['signal_start'])
    calendar = pd.DatetimeIndex(tables['daily_equity'].trade_date)
    future = calendar[calendar > start]
    execution = future[delay-1] if len(future) >= delay else None
    layout = next((v for v in (
        ('holding_ledger','shares','order_ledger','filled_shares','signal_date'),
        ('positions','position_after','orders','fill_quantity','formation'),
        ('positions','position_after','fills','fill_quantity','formation_date'),
        ('holdings','shares','trade_ledger','fill_quantity','formation_date')) if v[0] in tables and v[2] in tables), None)
    require(layout is not None, 'unknown native holding table for implementation check')
    hn, qty, on, fill, signal = layout
    holdings, orders = tables[hn], tables[on]
    if orders.empty:
        orders = orders.reindex(columns=['trade_date','ts_code',signal,fill])
    if holdings.empty:
        holdings = holdings.reindex(columns=['trade_date','ts_code',qty])
    fills = orders[pd.to_datetime(orders[signal]).ge(start) & orders[fill].ne(0)]
    rows = {}
    for code in check['declaration']['required_instruments']:
        held = holdings[holdings.ts_code.eq(code) & holdings[qty].gt(0)]
        held = held[pd.to_datetime(held.trade_date).ge(execution)] if execution is not None else held.iloc[:0]
        buys = fills[fills.ts_code.eq(code) & fills[fill].gt(0)]
        rows[code] = {'holding_days':int(held.trade_date.nunique()), 'new_signal_buys':len(buys),
                      'passed':bool(len(held) and len(buys))}
        _observe_historical_absence(rows[code], code, check, buys)
    return {'status':'passed' if all(r['passed'] for r in rows.values()) else 'failed',
            'check_sha256':canonical_hash(check), 'first_execution':str(execution.date()) if execution is not None else None,
            'required_instruments':rows, 'new_rule_fills':len(fills),
            'observation':'no_new_rule_fills' if not len(fills) else 'new_rule_fills_observed',
            'scope':'Only explicitly required instruments gate implementation; absence of an optional trigger is descriptive, not qualification.'}


def _inspect_declared_participation(tables, check, delay):
    """Align frozen decision targets with actual execution sessions, including zero exits."""
    declaration = check['declaration']
    require(check.get('schema') == 2 and isinstance(delay, int) and delay >= 1, 'invalid participation version/delay')
    start = pd.Timestamp(declaration['signal_start'])
    calendar = pd.DatetimeIndex(tables['daily_equity'].trade_date)
    preceding = check.get('pre_calendar_signal', {}).get('preceding_sessions')
    alignment = pd.DatetimeIndex(preceding).append(calendar) if preceding else calendar
    future = alignment[alignment > start]
    execution = future[delay-1] if len(future) >= delay else None
    layout = next((v for v in (
        ('holding_ledger','shares','order_ledger','filled_shares','signal_date'),
        ('positions','position_after','orders','fill_quantity','formation'),
        ('positions','position_after','fills','fill_quantity','formation_date'),
        ('holdings','shares','trade_ledger','fill_quantity','formation_date')) if v[0] in tables and v[2] in tables), None)
    require(layout is not None, 'unknown native holding table for implementation check')
    hn, qty, on, fill, signal = layout
    holdings, orders = tables[hn], tables[on]
    if holdings.empty: holdings = holdings.reindex(columns=['trade_date','ts_code',qty])
    if orders.empty: orders = orders.reindex(columns=['trade_date','ts_code',signal,fill])
    fills = orders[pd.to_datetime(orders[signal]).ge(start) & orders[fill].ne(0)]
    rows = {}
    for code in declaration['required_instruments']:
        schedule = check['required_target_schedule'][code]
        intended = pd.Series([row[1] for row in schedule], index=pd.to_datetime([row[0] for row in schedule]))
        # Only declared decisions change the active target. A zero exit must not be forward-filled as a holding.
        alignment = calendar
        if len(calendar) and start < calendar[0]:
            require(check.get('pre_calendar_signal', {}).get('date') == str(start.date()),
                    'pre-calendar participation lacks frozen signal evidence')
            alignment = pd.DatetimeIndex(preceding or [start]).append(calendar)
        effective = intended.reindex(alignment).ffill().shift(delay).reindex(calendar).fillna(0.)
        active_dates = calendar[(calendar >= (execution if execution is not None else pd.Timestamp.max)) & effective.gt(0)]
        held = holdings[holdings.ts_code.eq(code) & holdings[qty].gt(0) & pd.to_datetime(holdings.trade_date).isin(active_dates)]
        for value in ('market_value_cny', 'market_value'):
            if value in held: held = held[held[value].gt(0)]
        buys = fills[fills.ts_code.eq(code) & fills[fill].gt(0) & pd.to_datetime(fills.trade_date).isin(active_dates)]
        buys = buys[pd.to_datetime(buys[signal]).isin(intended.index[intended.gt(0)])]
        mode = declaration['participation'][code]
        rows[code] = {'mode':mode, 'target_holding_sessions':len(active_dates),
                      'holding_days':int(held.trade_date.nunique()), 'new_signal_buys':len(buys),
                      'passed':bool(len(held) and (mode == 'holding' or len(buys)))}
        all_buys = fills[fills.ts_code.eq(code) & fills[fill].gt(0)]
        _observe_historical_absence(rows[code], code, check, all_buys)
    conditional = check.get('conditional_observation')
    clean_absence = False
    if conditional:
        code = conditional['cell']['instrument']
        # Inspect all native books, not just the target-aligned rows (which are
        # necessarily empty for an unactivated sleeve).
        held = holdings[holdings.ts_code.eq(code) & holdings[qty].gt(0)]
        orders_for_code = orders[orders.ts_code.eq(code)]
        clean_absence = held.empty and orders_for_code.empty
        rows[code].update(passed=False, original_requirement_passed=False,
                          observation='authorized_condition_not_activated',
                          unexpected_orders=len(orders_for_code), unexpected_holding_rows=len(held))
    ordinary = all(row['passed'] for row in rows.values())
    descriptive = bool(conditional and clean_absence and
                       all(row['passed'] for code, row in rows.items() if code != conditional['cell']['instrument']))
    return {'status':('passed' if ordinary else 'descriptive_condition_not_activated' if descriptive else 'failed'),
            'check_sha256':canonical_hash(check), 'first_execution':str(execution.date()) if execution is not None else None,
            'required_instruments':rows, 'new_rule_fills':len(fills),
            **({'original_requirement_passed':False, 'scientific_qualification':False,
                'authorization_ref':conditional['authorization_ref']} if conditional else {}),
            'observation':'no_new_rule_fills' if not len(fills) else 'new_rule_fills_observed',
            'scope':'Version 2 frozen holding/new_trade roles; target-aligned holdings exclude warmup and exited residuals. Qualification is separate.'}


def _conditional_json(ref, workspace):
    import json
    from .contracts import verify_ref
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes'), 'conditional evidence bytes differ')
    return json.loads(path.read_bytes())


def conditional_authorization(authorization_ref, cell, workspace):
    """Read an explicit, exact-cell grant; never an ignore-implementation flag."""
    grant = _conditional_json(authorization_ref, workspace)
    require(grant.get('schema') == 'aer_conditional_observation_authorization_v1' and
            grant.get('authority') == 'explicit_user_response' and grant.get('run_id') and
            set(cell) == {'item_id','cohort','window','role','instrument'} and
            cell['role'] == 'candidate' and cell in grant.get('cells', []) and
            grant.get('original_frozen_plan_ref'),
            'conditional observation lacks exact explicit authorization')
    return grant


def _conditional_packet(binding, workspace):
    from .contracts import verify_ref
    from .delivery import candidate_identity
    packet = _conditional_json(binding['packet_ref'], workspace)
    cell = binding['cell']
    cohort = packet['cohorts'][cell['cohort']]
    spec = cohort['roles'][cell['role']]
    require(packet.get('schema') == 'signal_aer_provider_v1' and
            cohort['window'] == cell['window'] and spec['definition']['item_id'] == cell['item_id'] and
            spec['definition']['lane'] == 'adaptive_etf_rotation' and
            cohort.get('conditional_observations', {}).get(cell['role']) == {
                'instrument':cell['instrument'], 'authorization_ref':binding['authorization_ref']} and
            candidate_identity(spec['definition']) == binding['candidate_id'] and
            spec['code_files'] == binding['code_files'],
            'conditional observation differs from frozen candidate, source or code')
    base_config = cohort['base_config']
    require(binding['source_identities'] == {'etf':base_config['snapshot_identity'],
            'daily_signal_inputs':canonical_hash({key:base_config[key]
                for key in ('decisions_ref','batch_result_ref','calendar_ref')})},
            'conditional execution sources differ from frozen Base inputs')
    for ref in [*cohort['dependencies'], *packet['source_refs']]:
        verify_ref(ref, workspace)
    grant = conditional_authorization(binding['authorization_ref'], cell, workspace)
    original_plan = _conditional_json(grant['original_frozen_plan_ref'], workspace)
    require(original_plan.get('run_id') == grant['run_id'] and
            original_plan.get('lane') == 'adaptive_etf_rotation', 'conditional grant belongs to another original task')
    original_manifest = _conditional_json(original_plan['manifest_ref'], workspace)
    original_provider = original_manifest['items'][cell['item_id']]['providers'][cell['cohort']][cell['role']]
    original_packet = _conditional_json(original_provider['config']['packet_ref'], workspace)
    original = original_packet['cohorts'][cell['cohort']]
    original_spec = original['roles'][cell['role']]
    # Runtime audit code must change for this authorized observation; financial
    # SignalSpec, pure financial modules, Base and source inputs must not.
    spec_fields = ('clock','definition','limitations','mechanism','parameters','preparation',
                   'preparation_parameters','roles')
    require(candidate_identity(original_spec['definition']) == binding['candidate_id'] and
            all(spec.get(key) == original_spec.get(key) for key in spec_fields) and
            {k:v for k,v in spec['code_files'].items() if k.startswith('quant_research_signals')} ==
            {k:v for k,v in original_spec['code_files'].items() if k.startswith('quant_research_signals')} and
            cohort['base_config'] == original['base_config'] and
            set(cohort['references']) == set(original['references']) and
            all(ref['sha256'] == original['references'][name]['sha256']
                for name,ref in cohort['references'].items()),
            'conditional grant cannot change original financial definition, code, Base or source')
    return grant


def _conditional_rows(rows, wide, start, code, required):
    import json
    calendar = pd.DatetimeIndex(wide.index)
    dates = pd.DatetimeIndex([row['formation_date'] for row in rows])
    require(dates.equals(calendar) and len(calendar) > 0,
            'conditional evidence needs complete ordered formation calendar')
    first = next((day for day, row in zip(dates, rows) if row['risk_ready'] is True), None)
    require(first == start and start in calendar, 'conditional evidence first ready differs from signal start')
    for day, row in zip(dates, rows):
        require(all(type(row[key]) is bool for key in ('source_ready','risk_ready','base_fallback')) and
                row['base_fallback'] is False, 'conditional evidence has missing readiness or Base fallback')
        if day < start:
            require(row['risk_ready'] is False and not wide.loc[day].ne(0).any(),
                    'conditional pre-ready period is not cash')
            continue
        require(row['source_ready'] is True and row['risk_ready'] is True,
                'conditional evidence loses source or risk readiness after adoption')
        raw = json.loads(row['raw_weights'])
        scale = row['risk_scale']
        require(isinstance(raw, dict) and set(raw) <= set(required) and
                all(type(w) in (int,float) and np.isfinite(w) and w > 0 for w in raw.values()) and
                type(scale) in (int,float) and np.isfinite(scale) and 0 <= scale <= 1 and
                sum(raw.values()) <= 1.+1e-10 and raw.get(code, 0.) == 0. and
                all(raw.get(other, 0.) > 0 for other in required if other != code),
                'conditional sleeve activated, scaled away or lacks mandatory raw core')
        expected = pd.Series(raw, dtype=float).reindex(wide.columns, fill_value=0.)*scale
        require(np.array_equal(expected.to_numpy(), wide.loc[day].to_numpy()),
                'conditional raw evidence differs from actual risk-scaled targets')
    require(not wide[code].ne(0).any(), 'conditional sleeve has a nonzero actual target')


def _prepare_conditional_observation(adapter, wide, details, calendar, absent, binding):
    from ..runner import frame_identity
    from ..adapters.storage import json_value
    declaration = details['implementation']
    code = binding['cell']['instrument']
    require(adapter.lane == 'adaptive_etf_rotation' and adapter.initial_cash == 50000. and
            declaration.get('version') == 2 and absent == [code] and
            declaration['participation'].get(code) == 'new_trade' and
            set(declaration['required_instruments']) == set(wide.columns[wide.gt(0).any()]) | {code},
            'conditional grant cannot waive another required sleeve or change its declaration')
    _conditional_packet(binding, binding['workspace'])
    require(binding['source_identities'] == adapter.sources and
            binding['cell']['window'] == {'start':str(calendar[0].date()), 'end':str(calendar[-1].date())} and
            wide.index.equals(calendar), 'conditional source, capital or cohort differs')
    field = 'source_receipt' if 'source_receipt' in details else 'receipt'
    receipt = details[field]
    columns = ['formation_date','source_ready','risk_ready','base_fallback','raw_weights','risk_scale']
    require(set(columns) <= set(receipt), 'conditional observation lacks actual policy receipt')
    rows = json_value(receipt[columns].to_dict('records'))
    for row in rows: row['formation_date'] = str(pd.Timestamp(row['formation_date']).date())
    _conditional_rows(rows, wide, pd.Timestamp(declaration['signal_start']), code,
                      declaration['required_instruments'])
    return {key:value for key,value in binding.items() if key != 'workspace'} | {
        'schema':'authorized_condition_not_activated_v1', 'condition_rows':rows,
        'target_columns':list(wide.columns), 'policy_receipt_field':field,
        'policy_receipt_sha256':frame_identity(receipt), 'original_requirement_passed':False,
        'scientific_qualification':False, 'deployment_allowed':False}


def conditional_observation_matches(prepared, observed):
    """Only the verified absent leg may fail its unchanged participation rule."""
    proof = prepared.get('conditional_observation', {})
    code = proof.get('cell', {}).get('instrument')
    rows = observed.get('required_instruments', {})
    missing = rows.get(code, {})
    return (prepared.get('schema') == 2 and proof.get('schema') == 'authorized_condition_not_activated_v1' and
        prepared.get('status') == observed.get('status') == 'descriptive_condition_not_activated' and
        proof.get('original_requirement_passed') is False and proof.get('scientific_qualification') is False and
        proof.get('deployment_allowed') is False and observed.get('original_requirement_passed') is False and
        observed.get('scientific_qualification') is False and
        observed.get('check_sha256') == canonical_hash(prepared) and
        observed.get('authorization_ref') == proof.get('authorization_ref') and
        observed.get('private_candidate_group', {}).get('passed', True) is True and
        set(rows) == set(prepared.get('declaration', {}).get('required_instruments', [])) and
        missing.get('passed') is False and missing.get('original_requirement_passed') is False and
        missing.get('mode') == 'new_trade' and missing.get('new_signal_buys') == 0 and
        missing.get('unexpected_orders') == missing.get('unexpected_holding_rows') == 0 and
        all(row.get('passed') is True for other,row in rows.items() if other != code))


def validate_conditional_inventory(check, identity, spec, body, workspace):
    """Rebuild raw/target evidence and re-read approval before accepting saved books."""
    from ..runner import frame_identity
    proof = check['conditional_observation']
    grant = _conditional_packet(proof, workspace)
    cell = proof['cell']
    require(body.get('run_id') == grant['run_id'] and cell['window'] == spec['window'] and
            cell['item_id'] == spec['item_id'] and proof['candidate_id'] == spec['candidate_id'] and
            proof['source_identities'] == identity['sources'] and
            check['status'] == 'descriptive_condition_not_activated' and
            proof['original_requirement_passed'] is proof['scientific_qualification'] is proof['deployment_allowed'] is False,
            'conditional inventory differs from authorized task, identity or original failure')
    calendar = pd.DatetimeIndex(spec['sessions'])
    wide = pd.DataFrame(0., index=calendar, columns=proof['target_columns'])
    for code, schedule in check['required_target_schedule'].items():
        weights = pd.Series([r[1] for r in schedule], index=pd.to_datetime([r[0] for r in schedule]))
        wide[code] = weights.reindex(calendar).ffill().fillna(0.)
    require(frame_identity(wide) == check['targets_sha256'] == identity['targets'] and
            canonical_hash([str(d.date()) for d in calendar]) == check['calendar_sha256'],
            'conditional target schedule or calendar changed')
    if proof['policy_receipt_field'] == 'receipt':
        require(proof['policy_receipt_sha256'] == check['receipt_sha256'], 'conditional policy receipt changed')
    _conditional_rows(proof['condition_rows'], wide, pd.Timestamp(check['declaration']['signal_start']),
                      cell['instrument'], check['declaration']['required_instruments'])


def _observe_historical_absence(row, code, check, new_buys):
    absence = check.get('historical_absence')
    if absence and code in absence['required_instruments']:
        # Warmup holdings or unsold residuals do not demonstrate a new signal.
        # Conversely, a new buy despite an identically zero target is an error.
        row.update(passed=len(new_buys) == 0, original_requirement_passed=False,
                   new_signal_buys=len(new_buys), observation='no_positive_target_in_this_period')


def _prepare_inactive_supplement(adapter, targets, details, sessions, constraints,
                                 admission, evidence):
    """Finite C889 representation; never an ordinary implementation pass."""
    import json
    from .contracts import verify_ref
    from ..runner import frame_identity
    require(isinstance(evidence, dict) and isinstance(admission, dict),
            'inactive rule needs explicit historical evidence')
    require(admission.get('schema') == 'archived_definition_supplement_v1' and
            admission.get('status') == 'descriptive_supplement_only' and
            admission.get('deployment_allowed') is False and admission.get('period_plan_ref') and
            admission.get('historical_inventory_ref'), 'inactive rule needs archived-definition admission')
    for name, sha in (
        ('policy_ref', '7bf4b1d65c7c821ae7d558d9981ab18902954ce0e98a81e0b78e9a6102d078bc'),
        ('source_map_ref', '85d235b2566f54bd60a5f1bc659b513178a28b1cb1a58f5781c80836348e33a4')):
        require(evidence.get(name, {}).get('sha256') == sha, 'inactive rule frozen reference differs')
    workspace = evidence['workspace']
    policy = json.loads(verify_ref(evidence['policy_ref'], workspace).read_text(encoding='utf-8'))
    source_map = json.loads(verify_ref(evidence['source_map_ref'], workspace).read_text(encoding='utf-8'))
    item, cid, role = evidence['item_id'], evidence['candidate_id'], evidence['role']
    require(adapter.lane == 'adaptive_etf_rotation' and item in policy['items'] and
            evidence.get('cohort') == 'cash_start_2020' and role in ('candidate', 'matched') and
            admission.get('definitions', {}).get(item) == cid,
            'inactive rule leaves exact five-definition 2020 scope')
    cell = next((r for r in source_map['cells'] if r['item_id'] == item and
                 r['cohort'] == 'cash_start_2020' and r['candidate_id'] == cid), None)
    require(cell is not None, 'inactive definition lacks frozen source mapping')
    original = cell['roles'][role]['required_original_declaration_context_NOT_new_scope_admission']
    declaration = details['implementation']
    require(declaration == {**original, 'signal_start': None},
            'inactive rule changes required instruments or participation')
    require(evidence.get('initial_cash') == policy['initial_cash'] == 50000 and
            evidence.get('initial_positions') == policy['initial_positions'] == {},
            'inactive rule must start with original empty 50000-CNY account')
    calendar = pd.DatetimeIndex(sessions)
    require(calendar.is_unique and calendar.is_monotonic_increasing and calendar.notna().all() and
            len(calendar) > 200 and str(calendar[0].date()) == '2020-01-02' and
            str(calendar[-1].date()) == '2020-12-31', 'inactive rule lacks full 2020 calendar')
    base = evidence['base_prepared']
    require(base['provider'] == evidence['mandate']['benchmarks'][evidence['mandate']['target']] and
            pd.DatetimeIndex(base['sessions']).equals(calendar) and
            base['initial_cash'] == 50000 and base['initial_positions'] == {},
            'inactive fallback is not the actual same-cohort true Base')
    try:
        pd.testing.assert_frame_equal(targets, base['targets'], check_exact=True)
    except AssertionError as exc:
        require(False, 'inactive candidate differs from complete true Base targets', difference=str(exc))
    require(pd.DatetimeIndex(details['decisions']).equals(calendar),
            'inactive execution decisions differ from preserved Base calendar')
    receipt = details['receipt']
    require(isinstance(receipt, pd.DataFrame) and {'formation_date', 'risk_ready'} <= set(receipt) and
            pd.DatetimeIndex(receipt.formation_date).equals(calendar),
            'inactive rule lacks entire original risk receipt')
    flags = receipt.risk_ready
    require(flags.dtype == bool and flags.notna().all() and not flags.any(),
            'inactive rule has missing or active original risk receipt')
    values = targets.to_numpy(dtype=float)
    require(pd.DatetimeIndex(targets.index).equals(calendar) and np.isfinite(values).all() and
            (values >= 0).all() and (targets.sum(axis=1) <= constraints['max_gross']+1e-9).all() and
            set(targets.columns) <= set(constraints['assets']) and
            set(declaration['required_instruments']) <= set(targets.columns),
            'inactive targets leave actual calendar, assets or gross constraint')
    binding = _c889_generated_binding(targets, details, evidence)
    refs = {k: evidence[k] for k in ('policy_ref', 'source_map_ref')}
    return {'schema': 2, 'status': 'descriptive_not_activated', 'declaration': declaration,
            'constraints_sha256': canonical_hash(constraints), 'targets_sha256': frame_identity(targets),
            'receipt_sha256': frame_identity(receipt),
            'decision_dates': [str(d.date()) for d in calendar],
            'calendar_sha256': canonical_hash([str(d.date()) for d in calendar]),
            'historical_inactive_rule': {'admission': admission, **refs, **binding, 'item_id': item,
                'candidate_id': cid, 'cohort': 'cash_start_2020', 'role': role,
                'actual_rule_formations': int(flags.sum()), 'rule_formation_dates': [],
                'first_rule_signal_date': None, 'original_requirement_passed': False,
                'original_rule_implementation_passed': False,
                'ordinary_new_candidate_admission': False, 'scientific_qualification': False,
                'initial_cash': 50000, 'initial_positions': {},
                'declaration_sha256': canonical_hash(declaration),
                'base_provider_sha256': canonical_hash(base['provider']),
                'base_targets_sha256': frame_identity(base['targets']),
                'original_source_inputs': cell['roles'][role]['original_source_inputs']},
            'scope': 'Descriptive inactive archived rule; Base decisions/fills are not rule formations.'}


def _inspect_inactive_supplement(tables, check, delay):
    """Observe empty start separately; native financial audit remains mandatory."""
    proof = check['historical_inactive_rule']
    require(check.get('schema') == 2 and check.get('status') == 'descriptive_not_activated' and
            check['declaration']['signal_start'] is None and
            proof['actual_rule_formations'] == 0 and proof['rule_formation_dates'] == [] and
            proof['original_requirement_passed'] is False and
            proof['ordinary_new_candidate_admission'] is False and
            proof['scientific_qualification'] is False and isinstance(delay, int) and delay >= 1,
            'invalid inactive implementation observation')
    require(canonical_hash(check['declaration']) == proof['declaration_sha256'],
            'inactive required declaration changed')
    daily, holdings, orders = (tables[k] for k in ('daily_equity', 'holding_ledger', 'order_ledger'))
    calendar = pd.DatetimeIndex(daily.trade_date)
    require(calendar.is_unique and calendar.is_monotonic_increasing and
            canonical_hash([str(d.date()) for d in calendar]) == check['calendar_sha256'],
            'inactive account calendar differs')
    first = daily.iloc[0]
    require(first.open_nav_cny == proof['initial_cash'] and
            first.cash_available_at_open_cny == proof['initial_cash'] and first.receivable_cny == 0,
            'inactive account does not start with empty cash-only wealth')
    if len(holdings):
        require({'trade_date', 'shares'} <= set(holdings) and
                not holdings.loc[pd.to_datetime(holdings.trade_date).eq(calendar[0]), 'shares'].ne(0).any(),
                'inactive account has first-session shares')
    if len(orders):
        require({'trade_date', 'filled_shares'} <= set(orders) and
                not orders.loc[pd.to_datetime(orders.trade_date).eq(calendar[0]), 'filled_shares'].ne(0).any(),
                'inactive account has first-session fills')
    return {'status': 'descriptive_not_activated', 'check_sha256': canonical_hash(check),
            'first_execution': None, 'new_rule_fills': 0, 'actual_rule_formations': 0,
            'base_execution_fills': int(orders.filled_shares.ne(0).sum()) if len(orders) else 0,
            'required_instruments': {c: {'mode': check['declaration']['participation'][c],
                'original_requirement_passed': False} for c in check['declaration']['required_instruments']},
            'ordinary_new_candidate_admission': False, 'scientific_qualification': False,
            'scope': 'Inactive archived rule only; full native financial audit is separate and unchanged.'}


def _c889_same_ref(left, right, workspace):
    from .contracts import verify_ref
    a, b = verify_ref(left, workspace), verify_ref(right, workspace)
    for value, path in ((left, a), (right, b)):
        require('bytes' not in value or value['bytes'] == path.stat().st_size, 'reference optional bytes differ')
    return left['sha256'] == right['sha256'] and a.resolve() == b.resolve()


def _c889_generated_binding(targets, details, evidence):
    """Bind the actual twenty saved generate products, not fixture flags."""
    from .contracts import verify_ref
    import json
    workspace = evidence['workspace']
    require(evidence['base_preparation_ref']['sha256'] ==
            '34dbe2482ce588c41983b1659eb8eee688322e8fdecc6b2bf49f9fe247cc6e13' and
            evidence['generated_inputs_ref']['sha256'] ==
            'e62ba98ab9305a0537b47919e2c7087138dc0ed3a87c027da35dfb7f0bf3460e',
            'inactive representation is not actual C966/C967 2020 input')
    generated = json.loads(verify_ref(evidence['generated_inputs_ref'], workspace).read_text(encoding='utf-8'))
    require(_c889_same_ref(generated['base_preparation_ref'], evidence['base_preparation_ref'], workspace) and
            generated['cohort'] == 'cash_start_2020', 'generated Base association differs')
    rows = [r for r in generated['providers'] if r['item_id'] == evidence['item_id'] and
            r['role'] == evidence['role'] and r['cohort'] == 'cash_start_2020']
    require(len(rows) == 1, 'generated role association is not exact')
    row = rows[0]
    saved = pd.read_parquet(verify_ref(row['target_ref'], workspace)).set_index('formation_date')
    require(set(saved) <= set(targets), 'saved generated asset is missing')
    pd.testing.assert_frame_equal(targets, saved.reindex(columns=targets.columns, fill_value=0.), check_exact=True)
    receipt = pd.read_parquet(verify_ref(row['receipt_ref'], workspace))
    require('source_qualified' not in receipt, 'unexpected saved source flag')
    receipt['source_qualified'] = 1  # Existing PeriodAER carrier annotation; not a scientific pass.
    pd.testing.assert_frame_equal(details['receipt'], receipt, check_exact=True)
    saved_details = json.loads(verify_ref(row['details_ref'], workspace).read_text(encoding='utf-8'))
    require(details['implementation'] == saved_details['implementation'] and
            pd.DatetimeIndex(details['decisions']).equals(pd.DatetimeIndex(saved_details['decisions'])) and
            details['original_entrypoint_ref'] == saved_details['original_entrypoint_ref'] and
            details['original_source_inputs'] == saved_details['original_source_inputs'],
            'generated original declaration, decisions or sources differ')
    return {'base_preparation_ref': evidence['base_preparation_ref'],
            'generated_inputs_ref': evidence['generated_inputs_ref'], 'generated_role_refs': row,
            'execution_columns': list(targets.columns)}


def inactive_observation_matches(prepared, observed):
    """A distinct observation, never generic permission for status != passed."""
    proof = prepared.get('historical_inactive_rule', {})
    return (prepared.get('schema') == 2 and prepared.get('status') == 'descriptive_not_activated' and
        prepared.get('declaration', {}).get('signal_start', 'absent') is None and
        proof.get('cohort') == 'cash_start_2020' and proof.get('actual_rule_formations') == 0 and
        proof.get('original_requirement_passed') is False and
        proof.get('original_rule_implementation_passed') is False and
        proof.get('ordinary_new_candidate_admission') is False and proof.get('scientific_qualification') is False and
        bool(proof.get('generated_role_refs')) and observed.get('status') == 'descriptive_not_activated' and
        observed.get('check_sha256') == canonical_hash(prepared) and
        observed.get('actual_rule_formations') == observed.get('new_rule_fills') == 0 and
        observed.get('ordinary_new_candidate_admission') is False and observed.get('scientific_qualification') is False)


def validate_inactive_inventory(check, spec, body, mandate, workspace):
    """Retain the original archived-definition contract and exact Source target."""
    import json
    from .contracts import verify_ref
    from .period_coverage import supplement_admission
    require(body.get('scope') == 'historical_supplement' and spec.get('kind') == 'campaign',
            'inactive rule cannot enter ordinary research')
    require(check.get('status') == 'descriptive_not_activated' and check.get('schema') == 2,
            'inactive evidence is not an ordinary implementation pass')
    proof = check['historical_inactive_rule']
    plan = json.loads(verify_ref(spec['plan_ref'], workspace).read_text(encoding='utf-8'))
    original = next(e for e in plan['experiments'] if e['item_id'] == spec['item_id'])
    admission = supplement_admission([original], body, workspace)
    require(plan.get('comparison_protocol') == 'descriptive_comparison_v1' and
            proof['admission'] == plan.get('historical_supplement') == admission and
            admission['definitions'][spec['item_id']] == spec['candidate_id'] == proof['candidate_id'] and
            proof['item_id'] == spec['item_id'] and proof['cohort'] == 'cash_start_2020' and
            spec['window'] == {'start': '2020-01-02', 'end': '2020-12-31'} and
            proof['base_provider_sha256'] == canonical_hash(mandate['benchmarks'][mandate['target']]),
            'inactive rule differs from frozen admission or actual true Base provider')
    require(proof['policy_ref']['sha256'] == '7bf4b1d65c7c821ae7d558d9981ab18902954ce0e98a81e0b78e9a6102d078bc' and
            proof['source_map_ref']['sha256'] == '85d235b2566f54bd60a5f1bc659b513178a28b1cb1a58f5781c80836348e33a4',
            'inactive frozen policy/source map differs')
    policy = json.loads(verify_ref(proof['policy_ref'], workspace).read_text(encoding='utf-8'))
    source_map = json.loads(verify_ref(proof['source_map_ref'], workspace).read_text(encoding='utf-8'))
    require(spec['item_id'] in policy['items'] and proof['role'] in ('candidate', 'matched') and
            proof['initial_cash'] == spec['initial_cash'] == 50000 and proof['initial_positions'] == {} and
            proof['actual_rule_formations'] == 0 and proof['rule_formation_dates'] == [] and
            proof['first_rule_signal_date'] is None and proof['original_requirement_passed'] is False and
            proof['original_rule_implementation_passed'] is False and
            proof['ordinary_new_candidate_admission'] is False and proof['scientific_qualification'] is False,
            'inactive scope/empty capital/zero event distinction differs')
    cell = next(r for r in source_map['cells'] if r['item_id'] == spec['item_id'] and r['cohort'] == 'cash_start_2020')
    original_decl = cell['roles'][proof['role']]['required_original_declaration_context_NOT_new_scope_admission']
    require(check['declaration'] == {**original_decl, 'signal_start': None} and
            proof['declaration_sha256'] == canonical_hash(check['declaration']) and
            check['targets_sha256'] == proof['base_targets_sha256'], 'required declaration or full Base equality differs')
    # Re-read the exact saved target/receipt binding, retaining complete input fields.
    from ..runner import frame_identity
    generated = json.loads(verify_ref(proof['generated_inputs_ref'], workspace).read_text(encoding='utf-8'))
    require(proof['generated_inputs_ref']['sha256'] == 'e62ba98ab9305a0537b47919e2c7087138dc0ed3a87c027da35dfb7f0bf3460e' and
            proof['base_preparation_ref']['sha256'] == '34dbe2482ce588c41983b1659eb8eee688322e8fdecc6b2bf49f9fe247cc6e13' and
            _c889_same_ref(generated['base_preparation_ref'], proof['base_preparation_ref'], workspace) and
            proof['generated_role_refs'] in generated['providers'], 'actual generated source binding differs')
    verify_ref(proof['base_preparation_ref'], workspace)
    row = proof['generated_role_refs']
    require(row['item_id'] == spec['item_id'] and row['role'] == proof['role'] and row['cohort'] == 'cash_start_2020',
            'generated role leaves admitted scope')
    target = pd.read_parquet(verify_ref(row['target_ref'], workspace)).set_index('formation_date')
    receipt = pd.read_parquet(verify_ref(row['receipt_ref'], workspace)); receipt['source_qualified'] = 1
    require(receipt.risk_ready.dtype == bool and not receipt.risk_ready.any() and
            frame_identity(target.reindex(columns=proof['execution_columns'], fill_value=0.)) == check['targets_sha256'] and
            frame_identity(receipt) == check['receipt_sha256'], 'saved generated target/receipt differs from account identity')
    details = json.loads(verify_ref(row['details_ref'], workspace).read_text(encoding='utf-8'))
    require(details['implementation'] == check['declaration'] and
            details['original_source_inputs'] == proof['original_source_inputs'], 'saved original details differ')
