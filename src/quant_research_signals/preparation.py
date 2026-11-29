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
    if 'session_absorption' in features:
        opening = quotes.pivot(index='trade_date', columns='ts_code', values='open')[symbols].sort_index()
        close = quotes.pivot(index='trade_date', columns='ts_code', values='close')[symbols].sort_index()
        gap = np.log(opening*prices/close/prices.shift(1))
        intraday = np.log(close/opening)
        result['session_absorption'] = -gap.rolling(63, min_periods=63).corr(intraday)
    require(set(features) <= {'downside', 'tail', 'ulcer', 'liquidity', 'session_absorption'}, 'unknown price feature')
    return result


def aer_panels(values, *, execution_codes, window, output_columns=None, implementation=None, receipt_columns=None):
    """Original cohort boundaries and column order; no rescaling of Base."""
    base = values['base'].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    base = base.set_index('formation_date').reindex(columns=execution_codes, fill_value=0.)
    base = base.loc[window['start']:window['end']]
    base.index.name = None
    result = {**values, 'base': base}
    for name in ('returns', 'observed', 'day_returns', 'night_returns'):
        if name not in values:
            continue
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


def aer_research_panels(values, *, execution_codes, window):
    """Daily Base, full risk history and publication-clock inputs for AER research."""
    result = aer_panels(values, execution_codes=execution_codes, window=window)
    quotes = values['quotes'].copy()
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    panels = {'eligible': quotes.pivot(index='trade_date', columns='ts_code', values='eligible').sort_index()}
    extra = values['base_quotes'].copy()
    extra.trade_date = pd.to_datetime(extra.trade_date)
    for code, group in extra.groupby('ts_code'):
        if code not in panels['eligible']:
            group = group.set_index('trade_date')
            panels['eligible'][code] = (np.isfinite(group.open) & group.open.gt(0) &
                np.isfinite(group.close) & group.close.gt(0) & np.isfinite(group.volume) & group.volume.gt(0))
    for name in ('treasury', 'margin', 'shibor'):
        if name in values:
            source = values[name].copy()
            source.trade_date = pd.to_datetime(source.trade_date).dt.normalize()
            stamps = pd.DatetimeIndex(pd.to_datetime(source.available_at))
            source.available_at = (stamps.tz_localize('Asia/Shanghai') if stamps.tz is None else
                                   stamps.tz_convert('Asia/Shanghai'))
            panels[name] = source.sort_values(['trade_date', 'available_at'])
    result['panels'] = panels
    return result


def sector_panels(values, *, price_fields=('close',), basic_fields=(), sources=()):
    """One monthly Base and explicitly requested, aligned source panels."""
    from quant_research_signals.model import require

    base = values['base_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['prices'].trade_date).unique()))
    require(len(calendar) >= 2, 'sector calendar needs two execution sessions')
    base = base[base.formation_date < calendar[-2]].reset_index(drop=True)

    raw = values['raw_daily'].copy()
    raw.trade_date = pd.to_datetime(raw.trade_date)
    require(not raw.duplicated(['trade_date', 'ts_code']).any(), 'duplicate daily price input')
    raw['adjusted_close'] = raw.close_price * raw.adj_factor
    close = raw.pivot(index='trade_date', columns='ts_code', values='adjusted_close').sort_index().astype(float)
    result = {'base': base, 'features': base[['formation_date', 'ts_code', 'subindustry']].copy(),
              'financial_targets': values['financial_targets'], 'close': close}
    require(set(price_fields) <= {'close', 'opening', 'high', 'low'}, 'unknown adjusted price field')
    for name in set(price_fields)-{'close'}:
        column = 'open_price' if name == 'opening' else name+'_price'
        frame = raw.assign(adjusted=raw[column]*raw.adj_factor)
        result[name] = frame.pivot(index='trade_date', columns='ts_code', values='adjusted').sort_index().astype(float).reindex_like(close)
    daily = values['daily_basic'].copy()
    daily.trade_date = pd.to_datetime(daily.trade_date)
    require(not daily.duplicated(['trade_date', 'ts_code']).any(), 'duplicate daily turnover input')
    for name in basic_fields:
        column = 'turnover_rate' if name == 'turnover' else name
        result[name] = daily.pivot(index='trade_date', columns='ts_code', values=column).sort_index().astype(float).reindex_like(close)
    if 'turnover' in result:
        result['turnover'] = result['turnover'].where(lambda frame: frame >= 0)
    result.update({name: values[name] for name in sources})
    return result


def sector_turnover(values):
    """Compatibility recipe; public admission also checks membership conflicts."""
    return sector_panels(values, basic_fields=('turnover',))


def sector_price_statistics(panels, raw):
    """Original peer residuals and raw CNY amount, without filing/macro work."""
    close, sectors = panels['close'], panels['sectors']
    returns = close.pct_change(fill_method=None)
    peers = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    for group in ('broker', 'insurer', 'other_financial', 'bank'):
        mean = returns.where(sectors.eq(group)).mean(axis=1)
        peers = peers.where(~sectors.eq(group), np.broadcast_to(mean.values[:, None], peers.shape))
    raw = raw.copy(); raw.trade_date = pd.to_datetime(raw.trade_date)
    amount = raw.pivot(index='trade_date', columns='ts_code', values='amount').sort_index().astype(float).reindex_like(close)*1000
    return {'returns': returns, 'peers': peers, 'residual': returns-peers, 'amount': amount}


def annual_report_grid(reports, formation, calendar, decisions, *, paired, stable_fiscal_ties=False):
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
    ordered = (reports.sort_values(['available_at', 'ts_code', 'end_date'], kind='stable') if stable_fiscal_ties
               else reports.sort_values('available_at'))
    formed = pd.merge_asof(pd.concat(frames).sort_values('formation_date'), ordered,
                           by='ts_code', left_on='formation_date', right_on='available_at', direction='backward')
    require(not (formed.available_at > formed.formation_date).any(), 'future financial report')
    return formed
