"""Evidence-bound execution checks, without inferring economic merit."""
import numpy as np
import pandas as pd

from .contracts import require
from ..core.experiment import canonical_hash


def prepare_check(adapter, targets, details, sessions, constraints, *, historical_admission=None):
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
    if absent:
        # The original positive-participation requirement remains unmet. Only an
        # admitted archived definition may record that absence descriptively in
        # another period; ordinary new-candidate implementation still fails.
        require(isinstance(historical_admission, dict) and
                historical_admission.get('schema') == 'archived_definition_supplement_v1' and
                historical_admission.get('status') == 'descriptive_supplement_only' and
                historical_admission.get('deployment_allowed') is False and
                historical_admission.get('definitions') and
                historical_admission.get('period_plan_ref') and
                historical_admission.get('historical_inventory_ref'),
                'required instrument has no positive new-rule target', instrument=absent[0])
        require(len(wide.loc[wide.index >= start]) > 0 and len(decisions) > 0,
                'historical absence needs actual targets and decisions')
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
    return {'schema':version, 'status':'passed', 'declaration':declaration, **extra,
            'constraints_sha256':canonical_hash(constraints), 'targets_sha256':frame_identity(targets),
            'receipt_sha256':frame_identity(details['receipt']),
            'decision_dates':[str(d.date()) for d in decisions],
            'calendar_sha256':canonical_hash([str(d.date()) for d in calendar]),
            'scope':'Contract realization only; zero triggers, negative returns and low power are not implementation errors.'}


def inspect_participation(tables, check, delay):
    """Use each engine's own tables and signed quantities; exclude Base warmup."""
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
    return {'status':'passed' if all(row['passed'] for row in rows.values()) else 'failed',
            'check_sha256':canonical_hash(check), 'first_execution':str(execution.date()) if execution is not None else None,
            'required_instruments':rows, 'new_rule_fills':len(fills),
            'observation':'no_new_rule_fills' if not len(fills) else 'new_rule_fills_observed',
            'scope':'Version 2 frozen holding/new_trade roles; target-aligned holdings exclude warmup and exited residuals. Qualification is separate.'}


def _observe_historical_absence(row, code, check, new_buys):
    absence = check.get('historical_absence')
    if absence and code in absence['required_instruments']:
        # Warmup holdings or unsold residuals do not demonstrate a new signal.
        # Conversely, a new buy despite an identically zero target is an error.
        row.update(passed=len(new_buys) == 0, original_requirement_passed=False,
                   new_signal_buys=len(new_buys), observation='no_positive_target_in_this_period')
