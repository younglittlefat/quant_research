"""Evidence-bound execution checks, without inferring economic merit."""
import numpy as np
import pandas as pd

from .contracts import require
from ..core.experiment import canonical_hash


def prepare_check(adapter, targets, details, sessions, constraints):
    """Check the actual frozen targets; the provider declares its economic start."""
    from ..runner import frame_identity
    declaration = details.get('implementation')
    version = declaration.get('version', 1) if isinstance(declaration, dict) else 1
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
    require(start in calendar, 'implementation start outside frozen calendar')
    wide = targets.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.) if 'formation_date' in targets else targets
    wide = wide.copy(); wide.index = pd.to_datetime(wide.index)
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
    indices = calendar.get_indexer(decisions)
    require((indices >= 0).all(), 'actual decision outside execution calendar')
    lo, hi = constraints['holding_sessions']
    gaps = np.diff(indices)
    require(((gaps >= lo) & (gaps <= hi)).all(), 'actual decision cadence leaves mandate',
            observed_gaps=sorted(set(map(int,gaps))), allowed=[lo,hi])
    if 'formation_date' in targets:
        # Cash TargetPolicy/DailyCarryPolicy use actual target rows, not metadata.
        dates = pd.DatetimeIndex(wide.index[wide.index >= start])
        require(dates.isin(decisions).all(), 'actual target dates are not declared decisions')
    require(set(codes) <= set(wide.columns), 'required instrument has no target column')
    for code in codes:
        require(wide.loc[wide.index >= start, code].gt(0).any(),
                'required instrument has no positive new-rule target', instrument=code)
    extra = {}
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
    if holdings.empty: holdings = holdings.reindex(columns=['trade_date','ts_code',qty])
    if orders.empty: orders = orders.reindex(columns=['trade_date','ts_code',signal,fill])
    fills = orders[pd.to_datetime(orders[signal]).ge(start) & orders[fill].ne(0)]
    rows = {}
    for code in declaration['required_instruments']:
        schedule = check['required_target_schedule'][code]
        intended = pd.Series([row[1] for row in schedule], index=pd.to_datetime([row[0] for row in schedule]))
        # Only declared decisions change the active target. A zero exit must not be forward-filled as a holding.
        effective = intended.reindex(calendar).ffill().shift(delay).fillna(0.)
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
    return {'status':'passed' if all(row['passed'] for row in rows.values()) else 'failed',
            'check_sha256':canonical_hash(check), 'first_execution':str(execution.date()) if execution is not None else None,
            'required_instruments':rows, 'new_rule_fills':len(fills),
            'observation':'no_new_rule_fills' if not len(fills) else 'new_rule_fills_observed',
            'scope':'Version 2 frozen holding/new_trade roles; target-aligned holdings exclude warmup and exited residuals. Qualification is separate.'}
