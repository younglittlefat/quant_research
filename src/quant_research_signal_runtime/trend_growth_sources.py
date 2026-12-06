"""Load the admitted Nasdaq-100 ETF and the September S&P opening-halt correction."""

import json

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require
from quant_research_signal_runtime import trend_macro_sources, trend_mature_sources
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS


SYMBOL = '159941.SZ'
SYMBOLS = (*EIGHT_SYMBOLS, SYMBOL)
POOL = 'original_eight_plus_nasdaq100'
REFERENCES = {'passive9': 'trend_growth_passive9'}
_INPUTS = {'source_manifest', 'quotes', 'events', 'event_proofs', 'old95',
           'nav_manifest', 'fund_nav', 'sp500_correction', 'sp500_quotes', 'sp500_notice'}


def source_refs(runtime, definition):
    macro_refs = trend_macro_sources.source_refs(runtime, definition)
    sector_refs = trend_mature_sources.source_refs(runtime, definition)
    extension = runtime.get('growth_market_extension')
    if not sector_refs and definition.get('suite_pool') != POOL:
        require(extension is None, 'unexpected Nasdaq ETF source outside its declared pool')
        return {}
    symbols = definition.get('symbols', [])
    require((symbols[:9] if sector_refs else symbols) == list(SYMBOLS) and isinstance(extension, dict)
            and set(extension) == _INPUTS | {'asset'} and extension['asset'] == SYMBOL,
            'growth market pool or source inventory differs')
    return {**{'growth_' + name: extension[name] for name in sorted(_INPUTS)}, **macro_refs, **sector_refs}


def _match(proof, ref):
    return all(proof.get(key) == ref[key] for key in ('sha256', 'bytes'))


def load_market(runtime, definition, quotes, events, resolve):
    refs = source_refs(runtime, definition)
    x = runtime['growth_market_extension']
    paths = {key: resolve(x[key]) for key in _INPUTS}
    manifest = json.loads(paths['source_manifest'].read_bytes())
    amendment = json.loads(paths['sp500_correction'].read_bytes())
    nav_proof = json.loads(paths['nav_manifest'].read_bytes())
    require(manifest['symbol'] == SYMBOL and all(
        _match(manifest[proof], x[key]) for proof, key in (
            ('quotes_ref', 'quotes'), ('events_ref', 'events'), ('event_proofs_ref', 'event_proofs'),
            ('old95_original_ref', 'old95'))), 'Nasdaq ETF source manifest differs')
    require(amendment['date'] == '2026-09-23' and amendment['symbol'] == '513500.SH'
            and amendment['parent'] == runtime['eight_asset_extension']['sources']['quotes']
            and _match(amendment['new_observed_quotes'], x['sp500_quotes'])
            and _match(amendment['official_notice'], x['sp500_notice'])
            and _match(nav_proof['observations_ref'], x['fund_nav']),
            'S&P opening revision or published NAV identity differs')
    sp_old = quotes.loc[quotes.ts_code.eq('513500.SH')].reset_index(drop=True)
    revised = pd.read_parquet(paths['sp500_quotes'])
    revised['trade_date'] = pd.to_datetime(revised.trade_date)
    expected = sp_old.copy()
    day = expected.trade_date.eq(pd.Timestamp(amendment['date']))
    require(day.sum() == 1 and not expected.loc[day, ['opening_halt', 'valuation_only']].any().any(),
            'S&P opening correction is outside its original row')
    expected.loc[day, ['opening_halt', 'valuation_only']] = True
    require(revised.equals(expected), 'S&P opening correction changed other market fields')

    added = pd.read_parquet(paths['quotes'])
    added['trade_date'] = pd.to_datetime(added.trade_date)
    require(set(added.ts_code) == {SYMBOL} and not quotes.ts_code.eq(SYMBOL).any()
            and added.trade_date.reset_index(drop=True).equals(revised.trade_date.reset_index(drop=True))
            and added.source_admitted.all() and added.source_checks_passed.all(),
            'Nasdaq ETF quote calendar or source gate differs')
    old = pd.read_parquet(paths['old95'], filters=[('ts_code', '==', SYMBOL)]).reset_index(drop=True)
    old['trade_date'] = pd.to_datetime(old.trade_date)
    prefix = added.iloc[:len(old)].reset_index(drop=True)
    fields = ['opening_halt', 'valuation_only']
    changes = old.opening_halt.ne(prefix.opening_halt)
    require(prefix.drop(columns=fields).equals(old.drop(columns=fields))
            and changes.equals(old.valuation_only.ne(prefix.valuation_only))
            and changes.sum() == manifest['checks']['changed_old95_cells']['opening_halt']
            and prefix.loc[changes, fields].all().all(),
            'Nasdaq ETF historical observation or opening corrections differ')

    added_events = json.loads(paths['events'].read_bytes())
    opening_dates = {event['date'] for event in added_events if event['kind'] == 'opening_hour'}
    require(all(event['symbol'] == SYMBOL for event in added_events)
            and opening_dates == set(added.loc[added.opening_halt, 'trade_date'].dt.strftime('%Y-%m-%d')),
            'Nasdaq ETF declared opening events differ from the market')
    nav = pd.read_parquet(paths['fund_nav'], columns=['ts_code', 'nav_date', 'ann_date', 'adj_nav'])
    require(set(nav.ts_code) == {SYMBOL} and len(nav) == nav_proof['distinct_nav_dates']
            and nav.nav_date.is_unique and nav.ann_date.notna().all(), 'published NAV inventory differs')
    nav['nav_date'] = pd.to_datetime(nav.nav_date, format='%Y%m%d')
    nav['ann_date'] = pd.to_datetime(nav.ann_date, format='%Y%m%d')
    require((nav.ann_date >= nav.nav_date).all() and nav.ann_date.max() <= pd.Timestamp(runtime['dates'][-1])
            and nav.adj_nav.dropna().gt(0).all() and np.isfinite(nav.adj_nav.dropna()).all(),
            'published NAV dates or values differ')
    market = pd.concat([quotes.loc[~quotes.ts_code.eq('513500.SH')], revised, added], ignore_index=True)
    return market, [*events, *added_events], refs, nav.set_index('nav_date')[['ann_date', 'adj_nav']].sort_index()


def formation_values(quotes, nav, sessions, dates, *, symbols=SYMBOLS):
    source = quotes.loc[quotes.ts_code.isin(symbols)]

    def panel(name):
        return source.pivot(index='trade_date', columns='ts_code', values=name).reindex(columns=symbols)

    close, factor = panel('observed_close'), panel('observed_adj_factor')
    prices = close * factor
    valid = close.gt(0) & factor.gt(0) & np.isfinite(prices) & prices.eq(panel('adjusted_close'))
    opening, full = panel('opening_halt'), panel('full_session_halt')
    halts = (opening.eq(True) | full.eq(True)).where(opening.notna() & full.notna())
    amount = panel('observed_amount') * 1000.
    require(prices.index.equals(dates) and amount.equals(panel('amount_cny').where(amount.notna())),
            'growth formation calendar or traded amount units differ')
    return {'prices': prices.where(valid), 'amount': amount, 'observed': valid,
            'sessions': sessions, 'decision_dates': sessions[:-1:20], 'opening_halts': halts,
            'published_nav': nav}


def narrow_formation_values(values, symbols):
    """Project a validated wider growth pool onto its ordered earlier round."""
    ordered = list(symbols)
    require(len(ordered) == len(set(ordered)) and
            set(ordered) <= set(values['prices'].columns), 'growth sub-pool differs')
    panels = {'prices', 'amount', 'observed', 'opening_halts'}
    return {name: value.loc[:, ordered] if name in panels else value
            for name, value in values.items()}


def opening_observations(quotes, prices):
    """Project admitted raw opening fields on the already validated formation axes."""
    source = quotes.loc[quotes.ts_code.isin(prices.columns)]
    fields = ('observed_open', 'observed_close', 'observed_adj_factor', 'valuation_only')
    return {name: source.pivot(index='trade_date', columns='ts_code', values=name).reindex_like(prices)
            for name in fields}
