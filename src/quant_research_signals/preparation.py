"""Pure preparation shared by declared recipes; no file or provider access."""
import numpy as np
import pandas as pd


def financial_report_grid(reports, formation, calendar, *, report_ties):
    """Explicit fiscal tie semantics: current deterministic order or frozen reproduction."""
    from quant_research_signals.model import require
    require(report_ties in ('newest_fiscal', 'frozen_pandas_order'), 'unknown fiscal tie policy')
    reports = reports.copy()
    reports['source_ann_date'] = reports[[c for c in reports if c.endswith('_visible')]].max(axis=1)
    positions = calendar.searchsorted(reports.source_ann_date.to_numpy(), side='right')
    reports['available_at'] = pd.to_datetime([calendar[i] if i < len(calendar) else pd.NaT for i in positions])
    reports = reports.dropna(subset=['available_at']).sort_values(['ts_code', 'available_at', 'end_date'])
    reports = reports[reports.groupby('ts_code').end_date.cummax().eq(reports.end_date)]
    reports = (reports.sort_values('available_at') if report_ties == 'frozen_pandas_order' else
               reports.sort_values(['available_at', 'ts_code', 'end_date'], kind='stable'))
    frame = formation[['ts_code', 'formation_date', 'industry', 'industry_name', 'circ_mv', 'adv20', 'beta120',
                       'vol120', 'turnover_rate', 'pit_name', 'listed_date', 'payout', 'close_price']].copy()
    frame.formation_date = pd.to_datetime(frame.formation_date)
    result = pd.merge_asof(frame.sort_values('formation_date'), reports, by='ts_code',
                           left_on='formation_date', right_on='available_at', direction='backward')
    require(not (result.available_at > result.formation_date).any(), 'future financial report')
    return result.sort_values(['formation_date', 'ts_code']).reset_index(drop=True)


def trend_prices(values, *, symbols, features=()):
    from quant_research_signals.model import require
    request, gate, runtime = values['request'], values['admission'], values['runtime']
    assets = request['constraints']['assets']
    sessions = pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
    require(gate['status'] == 'passed' and gate['source_gate_before_candidate_design'],
            'source and executable-data admission must precede strategy design')
    require(gate.get('initial_cash') == request['execution']['initial_cash'], 'capital differs from admission')
    require(set(assets) <= set(gate['ready_symbols']), 'requested assets not admitted')
    require(request['window'] == {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())},
            'frozen price window differs')
    quotes = values['quotes']
    quotes = quotes[quotes.source_admitted & quotes.ts_code.isin(assets)].copy()
    quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
    require(set(symbols) <= set(assets), 'research universe leaves admitted scope')
    prices = quotes.pivot(index='trade_date', columns='ts_code', values='adjusted_close')[symbols].sort_index()
    returns = prices.pct_change(fill_method=None)
    result = {**values, 'sessions': sessions, 'assets': assets, 'prices': prices, 'returns': returns,
              'momentum': prices/prices.shift(252)-1,
              'sigma': returns.rolling(63, min_periods=63).std()*np.sqrt(252)}
    if 'downside' in features:
        result['downside'] = np.sqrt(returns.clip(upper=0).pow(2).rolling(63, min_periods=63).mean()*252)
    if 'tail' in features:
        result['tail'] = returns.rolling(63, min_periods=63).apply(lambda x: max(0., -np.sort(x)[:7].mean()), raw=True)
    if 'ulcer' in features:
        result['ulcer'] = prices.rolling(63, min_periods=63).apply(
            lambda x: np.sqrt(np.mean((x/np.maximum.accumulate(x)-1)**2)), raw=True)
    if 'liquidity' in features:
        amount = quotes.pivot(index='trade_date', columns='ts_code', values='amount_cny')[symbols].sort_index()
        result['liquidity'] = amount.rolling(63, min_periods=63).median()
    require(set(features) <= {'downside', 'tail', 'ulcer', 'liquidity'}, 'unknown price feature')
    return result


def aer_panels(values, *, execution_codes, window, output_columns=None, implementation=None, receipt_columns=None):
    """Original cohort boundaries and column order; no rescaling of Base."""
    base = values['base'].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    base = base.set_index('formation_date').reindex(columns=execution_codes, fill_value=0.)
    base = base.loc[window['start']:window['end']]
    base.index.name = None
    result = {**values, 'base': base}
    for name in ('returns', 'observed'):
        frame = values[name].copy()
        frame.trade_date = pd.to_datetime(frame.trade_date)
        result[name] = frame.set_index('trade_date').reindex(columns=base.columns)
    if output_columns is not None:
        result['output_columns'] = output_columns
    if implementation is not None:
        result['implementation'] = implementation
    if receipt_columns is not None:
        result['receipt_columns'] = receipt_columns
    return result


def sector_turnover(values):
    """Prepare the original monthly Base and the aligned daily turnover panel."""
    from quant_research_signals.model import require

    base = values['base_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['prices'].trade_date).unique()))
    require(len(calendar) >= 2, 'sector calendar needs two execution sessions')
    base = base[base.formation_date < calendar[-2]].reset_index(drop=True)

    raw = values['raw_daily'].copy()
    raw['adjusted_close'] = raw.close_price * raw.adj_factor
    raw.trade_date = pd.to_datetime(raw.trade_date)
    require(not raw.duplicated(['trade_date', 'ts_code']).any(), 'duplicate daily price input')
    close = raw.pivot(index='trade_date', columns='ts_code', values='adjusted_close').sort_index().astype(float)
    # The original preparation rejected overlapping, conflicting historical
    # subindustries, even for recipes that do not use the resulting panel.
    memberships = values['memberships']
    sectors = pd.DataFrame('', index=close.index, columns=close.columns)
    for row in memberships[memberships.ts_code.isin(close.columns)].itertuples():
        if row.subindustry not in ('broker', 'insurer', 'other_financial', 'bank'):
            continue
        start = pd.to_datetime(row.in_date)
        end = pd.to_datetime(row.out_date, errors='coerce')
        mask = close.index >= start
        if pd.notna(end):
            mask &= close.index <= end
        previous = sectors.loc[mask, row.ts_code]
        require(not ((previous != '') & (previous != row.subindustry)).any(),
                'ambiguous historical financial subindustry')
        sectors.loc[mask, row.ts_code] = row.subindustry
    daily = values['daily_basic'].copy()
    daily.trade_date = pd.to_datetime(daily.trade_date)
    require(not daily.duplicated(['trade_date', 'ts_code']).any(), 'duplicate daily turnover input')
    turnover = daily.pivot(index='trade_date', columns='ts_code', values='turnover_rate').sort_index().astype(float)
    turnover = turnover.reindex_like(close).where(lambda frame: frame >= 0)
    return {'base': base, 'features': base[['formation_date', 'ts_code', 'subindustry']].copy(),
            'financial_targets': values['financial_targets'], 'turnover': turnover}


def annual_report_grid(reports, formation, calendar, decisions, *, paired):
    """Same-fiscal source clocks and original formation-grid lookup order."""
    from quant_research_signals.model import require
    reports = reports.copy()
    reports['revenue'] = reports.revenue.combine_first(reports.total_revenue)
    reports['source_ann_date'] = reports[[c for c in reports if c.endswith('_visible')]].max(axis=1)
    if paired:
        reports = reports.sort_values(['ts_code', 'end_date']).reset_index(drop=True)
        prior = reports.groupby('ts_code').shift(1)
        reports['annual_pair_contiguous'] = (reports.end_date.dt.year-prior.end_date.dt.year).eq(1)
        reports['source_ann_date'] = pd.concat([reports.source_ann_date, prior.source_ann_date], axis=1).max(axis=1)
        reports = pd.concat([reports, prior.add_prefix('previous_')], axis=1)
    else:
        reports['customer'] = reports.contract_liab.combine_first(reports.adv_receipts)
    positions = calendar.searchsorted(reports.source_ann_date.to_numpy(), side='right')
    reports['available_at'] = pd.to_datetime([calendar[i] if i < len(calendar) else pd.NaT for i in positions])
    reports = reports.dropna(subset=['available_at']).sort_values(['ts_code', 'available_at', 'end_date'])
    reports = reports[reports.groupby('ts_code').end_date.cummax().eq(reports.end_date)]
    original = formation.copy()
    original.formation_date = pd.to_datetime(original.formation_date)
    frames = []
    for day in decisions:
        prior = original.loc[original.formation_date.le(day), 'formation_date'].max()
        require(pd.notna(prior) and (day-prior).days <= 10, 'formation source missing')
        group = original[original.formation_date.eq(prior)][['ts_code', 'industry', 'circ_mv', 'adv20', 'beta120', 'vol120']].copy()
        group['formation_date'], group['feature_snapshot_date'] = day, prior
        frames.append(group)
    formed = pd.merge_asof(pd.concat(frames).sort_values('formation_date'), reports.sort_values('available_at'),
                           by='ts_code', left_on='formation_date', right_on='available_at', direction='backward')
    require(not (formed.available_at > formed.formation_date).any(), 'future financial report')
    return formed
