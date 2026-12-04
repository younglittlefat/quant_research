"""Read-only native-book summaries. No signal generation or causal classification."""
import numpy as np
import pandas as pd

from ..core.experiment import EvidenceError, canonical_hash


def account_pnl(tables, initial_cash=50000.):
    d=tables['daily_equity'].set_index('trade_date')
    if 'positions' in tables:
        return tables['positions'][['trade_date','ts_code','pnl_contribution_cny','position_after','market_value','weight']].rename(columns={'position_after':'shares','market_value':'market_value_cny'})
    h=tables['holding_ledger'];o=tables['order_ledger'];a=tables['corporate_action_ledger']
    codes=sorted((set(h.ts_code) if len(h) else set()) | (set(o.ts_code) if len(o) else set()))
    def wide(frame,value):
        if frame.empty: return pd.DataFrame(0.,index=d.index,columns=codes)
        return frame.pivot_table(index='trade_date',columns='ts_code',values=value,aggfunc='sum').reindex(index=d.index,columns=codes).fillna(0)
    mv=wide(h,'market_value_cny');shares=wide(h,'shares')
    trades=o.assign(signed_notional=o.filled_shares*o.execution_price) if len(o) else o
    n=wide(trades,'signed_notional');fee=wide(trades,'commission_cny')
    ex=a[a.phase.eq('ex_receivable')] if len(a) else a
    div=wide(ex,'entitlement_cny') if len(ex) else mv*0
    pnl=mv.diff().fillna(mv.iloc[0])-n-fee+div
    expected=d.nav_cny.diff();expected.iloc[0]=d.nav_cny.iloc[0]-initial_cash
    if not np.allclose(pnl.sum(axis=1),expected,atol=1e-6,rtol=0):raise EvidenceError('attribution','independent ETF instrument PnL fails to reconcile')
    frames=[]
    for c in codes:
        f=pd.DataFrame({'trade_date':d.index,'ts_code':c,'pnl_contribution_cny':pnl[c].to_numpy(),'shares':shares[c].to_numpy(),'market_value_cny':mv[c].to_numpy(),'weight':mv[c].to_numpy()/d.nav_cny.to_numpy()})
        frames.append(f[(f.shares!=0)|(f.pnl_contribution_cny!=0)])
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=[
        'trade_date','ts_code','pnl_contribution_cny','shares','market_value_cny','weight'])


def _trend_pnl_inputs(tables):
    nav = tables['daily_account'].set_index('trade_date').reported_nav
    positions, fills, actions = [tables[k] for k in ['positions','fills','corporate_actions']]
    symbols = sorted(set(positions.ts_code) | set(fills.ts_code))
    def matrix(frame, value):
        if not len(frame): return pd.DataFrame(0., index=nav.index, columns=symbols)
        return frame.groupby(['trade_date','ts_code'])[value].sum().unstack().reindex(index=nav.index, columns=symbols).fillna(0.)
    values = matrix(positions, 'market_value')
    fees = matrix(fills, 'cost')
    pnl = values.diff().fillna(values.iloc[0])-matrix(fills,'fill_notional')-fees
    pnl += matrix(actions[actions.kind.eq('dividend_ex')], 'receivable_delta')
    initial_cash=float(tables['execution_contract'].iloc[0].initial_cash)
    changes = nav.diff(); changes.iloc[0] = nav.iloc[0]-initial_cash
    np.testing.assert_allclose(pnl.sum(axis=1), changes, rtol=0, atol=1e-6)
    return pnl, values, fees, nav, changes


def trend_pnl(tables):
    """Daily instrument P&L reconciled to this ledger's NAV, including ex-date claims."""
    return _trend_pnl_inputs(tables)[0]


def trend_attribute(tables):
    pnl, values, fees, nav, changes = _trend_pnl_inputs(tables)
    weights = values.div(nav, axis=0)
    return {'pnl_cny': {k: float(v) for k,v in pnl.sum().items()},
        'fees_cny': {k: float(v) for k,v in fees.sum().items()},
        'average_nav_weight': {k: float(v) for k,v in weights.mean().items()},
        'max_nav_weight': {k: float(v) for k,v in weights.max().items()},
        'total_pnl_cny': float(pnl.to_numpy().sum()),
        'max_daily_nav_attribution_error': float(abs(pnl.sum(axis=1)-changes).max())}, pnl


def summarize_account(tables, identity, *, signal_start=None, asset_classes=None, version=2, native_pnl=None):
    """Two denominators over the same funded account, never a new start or OOS claim."""
    daily = tables['daily_equity'].copy()
    daily['trade_date'] = pd.to_datetime(daily.trade_date)
    dates = pd.DatetimeIndex(daily.trade_date)
    daily = daily.set_index('trade_date')
    initial = identity.get('initial_cash')
    # V1 is retained only to verify already sealed summaries with its original incomplete layout support.
    if version == 1:
        nav = daily.get('nav_cny', daily.get('nav', pd.Series(index=dates, dtype=float))*initial if initial else None)
    elif 'daily_account' in tables and 'reported_nav' in tables['daily_account']:
        nav = tables['daily_account'].set_index('trade_date').reported_nav
        nav.index = pd.to_datetime(nav.index)
    elif 'nav_cny' in daily: nav = daily.nav_cny
    elif 'nav' in daily and initial is not None: nav = daily.nav*initial
    else: nav = None
    book = tables.get('daily_account') if version >= 2 else None
    if book is not None:
        book = book.copy();book['trade_date'] = pd.to_datetime(book.trade_date);book = book.set_index('trade_date')
    holding_name = next((name for name in ('holding_ledger','positions','holdings') if name in tables), None)
    holdings = tables[holding_name].copy() if holding_name else None
    weights = None
    if holdings is not None:
        if holdings.empty:
            holdings = holdings.reindex(columns=['trade_date','ts_code','weight'])
        holdings['trade_date'] = pd.to_datetime(holdings.trade_date)
        value = next((name for name in ('market_value_cny','market_value') if name in holdings), None)
        if value and nav is not None:
            holdings['_weight'] = holdings[value]/holdings.trade_date.map(nav)
            weight = '_weight'
        else:
            weight = 'weight' if 'weight' in holdings else None
        if weight:
            weights = holdings.pivot_table(index='trade_date', columns='ts_code', values=weight, aggfunc='sum').reindex(dates).fillna(0.)
    pnl = None
    if 'positions' in tables and 'pnl_contribution_cny' in tables['positions']:
        pnl = tables['positions'][['trade_date','ts_code','pnl_contribution_cny']].copy()
    elif {'holding_ledger','order_ledger','corporate_action_ledger'} <= set(tables) and initial is not None and 'nav_cny' in daily:
        pnl = account_pnl(tables, initial_cash=initial)
    if version >= 2 and {'daily_account','positions','fills','corporate_actions','execution_contract'} <= set(tables):
        if native_pnl is None:
            native_pnl = trend_pnl(tables)
        pnl = native_pnl.rename_axis(index='trade_date',columns='ts_code').stack().rename('pnl_contribution_cny').reset_index()
    if pnl is not None: pnl['trade_date'] = pd.to_datetime(pnl.trade_date)
    orders_name = next((name for name in ('order_ledger','orders','fills','trade_ledger') if name in tables), None)
    orders = tables[orders_name].copy() if orders_name else None
    if orders is not None and 'trade_date' in orders: orders['trade_date'] = pd.to_datetime(orders.trade_date)
    classes = asset_classes if asset_classes is not None else identity.get('asset_classes', {})
    check = identity.get('implementation_check', {})
    start = signal_start if signal_start is not None else check.get('declaration', {}).get('signal_start')
    execution = None
    if start is not None:
        preceding = check.get('pre_calendar_signal', {}).get('preceding_sessions') if signal_start is None else None
        alignment = pd.DatetimeIndex(preceding).append(dates) if preceding else dates
        future = alignment[alignment > pd.Timestamp(start)]; delay = identity.get('delay', 1)
        execution = future[delay-1] if len(future) >= delay else None
    spans = {'full_cohort':dates}
    if start is not None: spans['new_rule'] = dates[dates >= execution] if execution is not None else dates[:0]
    periods = {}
    for name, index in spans.items():
        d = daily.reindex(index); missing = []
        row = {'start':str(index[0].date()) if len(index) else None,
               'end':str(index[-1].date()) if len(index) else None, 'sessions':len(index),
               'calendar_sha256':canonical_hash([str(day.date()) for day in index])}
        if not len(index):
            periods[name] = {**row, 'status':'unavailable', 'missing':['no execution sessions']}; continue
        means = weights.reindex(index).fillna(0.).mean() if weights is not None else None
        if means is not None:
            # Include zero exposure in the denominator and keep unknown classifications explicit.
            row['mean_asset_weights'] = {str(k):float(v) for k,v in means.items() if v != 0}
            by_class = {}; unknown = []
            for code, value in row['mean_asset_weights'].items():
                cls = classes.get(code)
                if cls is None: cls = 'unknown'; unknown.append(code)
                by_class[cls] = by_class.get(cls, 0.)+value
            row.update(mean_asset_class_weights=by_class, unclassified_instruments=unknown,
                       mean_invested_weight=float(means.sum()))
            if unknown: missing.append('admitted asset classification for listed instruments')
        else:
            row.update(mean_asset_weights=None, mean_asset_class_weights=None, mean_invested_weight=None)
            missing.append('holding valuation/weights')
        if 'cash_weight' in d: cash = d.cash_weight
        elif 'cash_cny' in d and nav is not None: cash = d.cash_cny/nav.reindex(index)
        elif book is not None and 'cash_after' in book and nav is not None: cash = book.cash_after.reindex(index)/nav.reindex(index)
        else: cash = None; missing.append('cash valuation')
        row['mean_cash_weight'] = float(cash.mean()) if cash is not None else None
        flow_fields = ('commission_cny','cost_cny','fee_cny','turnover','traded_cny','withdrawal_cny',
                       'unmet_withdrawal_cny','distribution_cny','paid_distribution_cny','forced_sale_count','reserve_breach')
        row['native_flow_totals'] = {column:float(d[column].sum()) for column in flow_fields if column in d}
        row['native_end_balances'] = {column:float(d[column].iloc[-1]) for column in
            ('nav_cny','nav','cash_cny','receivable_cny','reserve_cny','total_wealth_cny') if column in d}
        if book is not None:
            native = book.reindex(index)
            row['native_account_totals'] = {c:float(native[c].sum()) for c in ('cost','settlement_cashflow') if c in native}
            row['native_account_end_balances'] = {c:float(native[c].iloc[-1]) for c in ('reported_nav','cash_after','receivables','market_value') if c in native}
        row['fee_semantics'] = ('ETF commission_cny already includes brokerage minimum and adverse slippage; not deducted again.'
            if 'holding_ledger' in tables else 'Native engine totals retained; embedded taxes/slippage are not added again.')
        row['native_separate_flows'] = {}
        for table_name, fields in (('tax_ledger',('tax_cny',)), ('corporate_actions',('cash_paid','cash_distribution_cny'))):
            frame = tables.get(table_name)
            if frame is not None and 'trade_date' in frame:
                selected = frame[pd.to_datetime(frame.trade_date).isin(index)]
                for field in fields:
                    if field in selected: row['native_separate_flows'][table_name+'.'+field] = float(selected[field].sum())
        actions = tables.get('corporate_actions')
        if actions is not None and {'trade_date','phase','cash'} <= set(actions):
            paid = actions[pd.to_datetime(actions.trade_date).isin(index) & actions.phase.isin(['weekend_pay_open','pay_close'])]
            row['native_separate_flows']['paid_distribution_cny'] = float(paid.cash.sum())
        if identity.get('fire'):
            if 'reserve_cny' not in d: missing.append('reserve balance not persisted; no inferred reserve amount')
            if not any('distribution' in key or 'cash_paid' in key for key in row['native_separate_flows']):
                missing.append('separate paid distribution amount not exposed by native tables')
        if orders is not None and 'trade_date' in orders:
            o = orders[orders.trade_date.isin(index)]
            fill = next((c for c in ('filled_shares','fill_quantity') if c in o), None)
            row['filled_orders'] = int(o[fill].ne(0).sum()) if fill else None
            fields = ('cost','fee_cny','commission_cny','dividend_tax_cny')
            if version >= 2: fields += ('slippage_cost',)
            row['native_order_totals'] = {c:float(o[c].sum()) for c in fields if c in o}
            if version >= 2 and 'fills' in tables and 'slippage_cost' in o:
                row['fee_semantics'] = 'Trend fills.cost is explicit commission; slippage_cost is embedded in execution_price/fill_notional. These are descriptive components, not additional PnL deductions.'
        elif orders is not None and orders.empty: row['filled_orders'] = 0
        else: row['filled_orders'] = None; missing.append('native orders')
        if pnl is not None:
            amounts = pnl[pnl.trade_date.isin(index)].groupby('ts_code').pnl_contribution_cny.sum()
            row['asset_pnl_cny'] = {str(k):float(v) for k,v in amounts.items()}
            absolute = float(amounts.abs().sum())
            row['largest_absolute_contribution_share'] = float(amounts.abs().max()/absolute) if absolute > 1e-8 else None
            row['contribution_concentration_basis'] = 'absolute net instrument PnL; not share of profit'
        else:
            row['asset_pnl_cny'] = None; row['largest_absolute_contribution_share'] = None
            missing.append('native instrument PnL attribution')
        periods[name] = {**row, 'status':'available', 'missing':missing}
    return {'version':version, 'account_identity_sha256':canonical_hash(identity),
            'signal_start':str(pd.Timestamp(start).date()) if start is not None else None,
            'first_execution':str(execution.date()) if execution is not None else None,
            'periods':periods, 'new_rule_status':'available' if start is not None else 'missing frozen signal_start',
            'scope':'Descriptive periods of the original account; no fresh funding, independent return or causal/predictive claim.'}


def compare_summaries(candidate, reference):
    result = {}
    for name, a in candidate['periods'].items():
        b = reference['periods'].get(name)
        if not b or a.get('calendar_sha256') != b.get('calendar_sha256') or not a['sessions']:
            result[name] = {'status':'unavailable', 'reason':'period calendars differ or are empty'}; continue
        def gap(field):
            return a[field]-b[field] if a.get(field) is not None and b.get(field) is not None else None
        wa, wb = a.get('mean_asset_weights'), b.get('mean_asset_weights')
        result[name] = {'status':'available', 'sessions':a['sessions'], 'start':a['start'], 'end':a['end'],
            'mean_cash_weight_gap':gap('mean_cash_weight'), 'mean_invested_weight_gap':gap('mean_invested_weight'),
            'mean_asset_weight_gaps':{code:wa.get(code,0.)-wb.get(code,0.) for code in sorted(set(wa)|set(wb))}
                                    if wa is not None and wb is not None else None}
        pa, pb = a.get('asset_pnl_cny'), b.get('asset_pnl_cny')
        gaps = {code:pa.get(code,0.)-pb.get(code,0.) for code in sorted(set(pa)|set(pb))} if pa is not None and pb is not None else None
        result[name]['asset_pnl_gaps_cny'] = gaps
        denominator = sum(abs(v) for v in gaps.values()) if gaps else 0.
        result[name]['largest_absolute_pnl_gap_share'] = max(abs(v) for v in gaps.values())/denominator if denominator > 1e-8 else None
        result[name]['contribution_basis'] = 'absolute net instrument contribution differences; not share of incremental profit'
    return result
