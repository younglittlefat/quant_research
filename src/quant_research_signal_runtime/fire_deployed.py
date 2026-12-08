"""Prepare retained I9A3 source tables and generate native daily Base targets.

SQL acquisition is an injected read-only callable; source snapshots are explicit
and versioned. The pure module has no knowledge of SQL, files or the old project.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research_signals import fire_deployed as signal


SCHEMA = 'fire_i9a3_sources_v1'


def _ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def retain_sources(query, destination, *, end):
    """Read the deployed decision's minimal source closure once, without writes.

    This acquisition records current retained versions, not first publications.
    Admission of that limitation is owned by the existing source contract.
    """
    root = Path(destination)
    require(not root.exists(), 'I9A3 source destination already exists')
    start, end = '20150101', pd.Timestamp(end).strftime('%Y%m%d')
    definitions = source_queries(start, end)
    root.mkdir(parents=True)
    manifest = {'schema': SCHEMA, 'source_start': start, 'source_end': end,
                'visibility': 'retained_database_version_not_first_publication', 'tables': {}}
    for name, (sql, params) in definitions.items():
        frame = query(sql, params)
        require(isinstance(frame, pd.DataFrame), 'I9A3 source query must return a DataFrame', table=name)
        path = root/(name+'.parquet')
        frame.to_parquet(path, index=False)
        manifest['tables'][name] = {'ref': _ref(path), 'rows': len(frame), 'sql': sql, 'parameters': list(params)}
        write_json(root/'manifest.partial.json', manifest)
    from datetime import datetime, timezone
    manifest['retained_at'] = datetime.now(timezone.utc).isoformat()
    write_json(root/'manifest.json', manifest)
    return _ref(root/'manifest.json')


def source_queries(start, end, *, implementation_dates=False):
    banks, etfs = signal.BANK_CODES, tuple(signal.ETF_CODES.values())
    slots = ','.join(['%s']*len(banks))
    definitions = {
        'bank_prices': (f"SELECT ts_code,trade_date,close_price FROM instrument_daily WHERE data_type='stock' AND ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date", (*banks, start, end)),
        'etf_prices': (f"SELECT ts_code,trade_date,close_price FROM instrument_daily WHERE data_type='etf' AND ts_code IN ({','.join(['%s']*len(etfs))}) AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date", (*etfs, start, end)),
        'basics': (f'SELECT ts_code,trade_date,close_price,pb,dv_ttm,total_mv,turnover_rate,volume_ratio FROM stock_daily_basic WHERE ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s ORDER BY trade_date,ts_code', (*banks, start, end)),
        'finance': (f"SELECT ts_code,ann_date,roe_yearly,roa,netprofit_yoy,debt_to_assets FROM stock_financial_indicator WHERE ts_code IN ({slots}) AND ann_date IS NOT NULL AND ann_date<>'' AND ann_date<=%s ORDER BY ts_code,ann_date", (*banks, end)),
        'dividends': (f"SELECT ts_code,ann_date,ex_date,pay_date,div_proc,cash_div_tax FROM stock_dividend WHERE ts_code IN ({slots}) ORDER BY ts_code,ann_date,ex_date", banks),
        'listed': (f'SELECT ts_code,list_date FROM instrument_basic WHERE ts_code IN ({slots})', banks),
        'market_margin': ('SELECT trade_date,SUM(rzrqye) AS rzrqye FROM market_margin WHERE trade_date BETWEEN %s AND %s GROUP BY trade_date ORDER BY trade_date', (start, end)),
        'bank_margin': (f'SELECT trade_date,ts_code,rzrqye FROM margin_detail WHERE ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s ORDER BY trade_date,ts_code', (*banks, start, end))}
    if implementation_dates:
        sql, params = definitions['dividends']
        definitions['dividends'] = (sql.replace('ann_date,ex_date', 'ann_date,imp_ann_date,ex_date'), params)
    return definitions


def _dates(frame, column):
    return pd.to_datetime(frame[column], format='%Y%m%d', errors='coerce')


def retain_price_extension(source_ref, observations, *, source_refs, end, destination):
    """Append observed raw closes after the retained price tail; never revise it."""
    workspace, root = Path.cwd(), Path(destination)
    require(not root.exists() and source_refs, 'I9A3 extension needs new destination and source evidence')
    manifest = json.loads(verify_ref(source_ref, workspace).read_bytes())
    require(manifest.get('schema') == SCHEMA and set(observations) == {'bank_prices', 'etf_prices'},
            'I9A3 price extension scope differs')
    for ref in source_refs:
        verify_ref(ref, workspace)
    staged = {}
    for name, addition in observations.items():
        previous = pd.read_parquet(verify_ref(manifest['tables'][name]['ref'], workspace))
        require(list(addition.columns) == list(previous.columns), 'I9A3 price extension columns differ')
        dates = _dates(addition, 'trade_date')
        require(len(addition) > 0 and dates.notna().all() and
                (dates > _dates(previous, 'trade_date').max()).all() and (dates <= pd.Timestamp(end)).all(),
                'I9A3 price extension would revise history or use future observations')
        require(not addition.duplicated(['trade_date', 'ts_code']).any()
                and pd.to_numeric(addition.close_price, errors='coerce').gt(0).all(),
                'invalid I9A3 observed close')
        require(set(addition.ts_code) == set(previous.ts_code), 'I9A3 price extension carriers differ')
        previous['close_price'] = pd.to_numeric(previous.close_price, errors='coerce').astype(float)
        addition = addition.copy()
        addition['close_price'] = pd.to_numeric(addition.close_price, errors='coerce').astype(float)
        staged[name] = pd.concat([previous, addition], ignore_index=True).sort_values(['ts_code', 'trade_date']).reset_index(drop=True)
    root.mkdir(parents=True)
    manifest['parent_ref'], manifest['price_extension_refs'] = source_ref, source_refs
    manifest['source_end'] = pd.Timestamp(end).strftime('%Y%m%d')
    for name, frame in staged.items():
        path = root/(name+'.parquet')
        frame.to_parquet(path, index=False)
        manifest['tables'][name] = {'ref': _ref(path), 'rows': len(frame),
                                    'parent_ref': manifest['tables'][name]['ref'], 'extension_refs': source_refs}
    write_json(root/'manifest.json', manifest)
    return _ref(root/'manifest.json')


def prepare(raw, *, end):
    """Reproduce the deployed loader's field selection and 2015-origin calendar."""
    end = pd.Timestamp(end)
    def prices(name):
        frame = raw[name].copy()
        frame['trade_date'] = _dates(frame, 'trade_date')
        frame['close_price'] = pd.to_numeric(frame.close_price, errors='coerce')
        frame = frame.loc[frame.trade_date.between('2015-01-01', end)]
        return frame.pivot_table(index='trade_date', columns='ts_code', values='close_price', aggfunc='last').sort_index()
    bank_prices, etf_prices = prices('bank_prices'), prices('etf_prices')
    require(set(signal.BANK_CODES) <= set(bank_prices.columns), 'I9A3 bank prices missing')
    require(set(signal.ETF_CODES.values()) <= set(etf_prices.columns), 'I9A3 ETF prices missing')
    returns = bank_prices.pct_change().fillna(0.)
    dividends = raw['dividends'].copy()
    for column in ('ann_date', 'ex_date', 'pay_date'):
        dividends[column+'_dt'] = _dates(dividends, column)
    dividends['cash_div_tax'] = pd.to_numeric(dividends.cash_div_tax, errors='coerce').fillna(0.)
    dividends = dividends.loc[dividends.div_proc.astype(str).str.strip().eq('实施') & dividends.cash_div_tax.gt(0)]
    paid = dividends.loc[dividends.ex_date_dt.between('2015-01-01', end)].sort_values(['ts_code', 'ex_date', 'ann_date']).drop_duplicates(['ts_code', 'ex_date', 'cash_div_tax'])
    for row in paid.itertuples():
        if row.ts_code not in returns or row.ex_date_dt not in returns.index:
            continue
        loc = returns.index.get_loc(row.ex_date_dt)
        if loc == 0:
            continue
        previous = bank_prices.iloc[loc-1][row.ts_code]
        if np.isfinite(previous) and previous > 0:
            returns.loc[row.ex_date_dt, row.ts_code] += float(row.cash_div_tax)/float(previous)
    calendar = pd.DatetimeIndex(etf_prices.join(returns, how='inner').dropna().index).sort_values()
    require(len(calendar) > 0, 'I9A3 has no complete calendar')
    month_dates = pd.Series(calendar, index=calendar).groupby(calendar.to_period('M')).first()
    basics = raw['basics'].copy()
    basics['date'] = _dates(basics, 'trade_date')
    basics = basics.loc[basics.date.isin(month_dates)]
    for column in ('close_price', 'pb', 'dv_ttm', 'total_mv', 'turnover_rate', 'volume_ratio'):
        basics[column] = pd.to_numeric(basics[column], errors='coerce')
    finance = raw['finance'].copy()
    finance['ann_date_dt'] = _dates(finance, 'ann_date')
    finance = finance.loc[finance.ann_date_dt <= end]
    for column in ('roe_yearly', 'roa', 'netprofit_yoy', 'debt_to_assets'):
        finance[column] = pd.to_numeric(finance[column], errors='coerce')
    finance = finance.sort_values(['ts_code', 'ann_date_dt']).reset_index(drop=True)
    listed = raw['listed'].copy()
    listed['list_date'] = _dates(listed, 'list_date')
    require(not listed.ts_code.duplicated().any(), 'duplicate I9A3 listing identity')
    def margin(name):
        frame = raw[name].copy()
        frame['trade_date'] = _dates(frame, 'trade_date')
        frame['rzrqye'] = pd.to_numeric(frame.rzrqye, errors='coerce')
        frame = frame.loc[frame.trade_date.between('2015-01-01', end)]
        return frame.groupby('trade_date').rzrqye.sum().sort_index() if name == 'bank_margin' else frame.set_index('trade_date').rzrqye.sort_index()
    events = dividends.loc[(dividends.ann_date_dt <= end)
                           & (dividends.ann_date_dt >= pd.Timestamp('2015-01-01')-pd.Timedelta(days=1400))]
    return {'calendar': calendar, 'monthly_basics': basics, 'finance': finance,
            'listed_dates': listed.set_index('ts_code').list_date,
            'bank_returns': returns.reindex(calendar).fillna(0.), 'dividend_events': events,
            'market_margin': margin('market_margin'), 'bank_margin': margin('bank_margin')}


def generate(source_ref, *, end, workspace=None):
    """Generate targets from a verified frozen source manifest; never read live DB."""
    workspace = Path(workspace or Path.cwd())
    manifest = json.loads(verify_ref(source_ref, workspace).read_bytes())
    require(manifest.get('schema') == SCHEMA and manifest.get('source_start') == '20150101',
            'I9A3 frozen source origin/schema differs')
    require(pd.Timestamp(end) <= pd.Timestamp(manifest['source_end']), 'I9A3 requested cutoff exceeds source')
    raw = {name: pd.read_parquet(verify_ref(entry['ref'], workspace)) for name, entry in manifest['tables'].items()}
    inputs = prepare(raw, end=end)
    targets, decisions = signal.i9a3_targets(**inputs)
    return targets, {'receipt': decisions, 'decisions': pd.DatetimeIndex(targets.formation_date.unique()),
                     'source_ref': source_ref, 'visibility': manifest['visibility'],
                     'source_start': manifest['source_start'], 'source_end': str(pd.Timestamp(end).date()),
                     'actual_target_start': str(targets.formation_date.min().date()),
                     'actual_target_end': str(targets.formation_date.max().date())}


def freeze_base(declaration, destination, *, end, workspace=None):
    """Materialize one verified I9A3 stream for all cohort/account consumers."""
    workspace = Path(workspace or Path.cwd())
    require(set(declaration) == {'source_ref', 'validation_ref'}, 'unknown I9A3 Base declaration')
    validation = json.loads(verify_ref(declaration['validation_ref'], workspace).read_bytes())
    code = {__name__: file_hash(__file__), signal.__name__: file_hash(signal.__file__)}
    require(validation.get('status') == 'passed' and validation.get('code_files') == code
            and validation.get('source_ref') == declaration['source_ref'],
            'I9A3 Base lacks exact validation for its code and sources')
    root = Path(destination)
    require(not root.exists(), 'I9A3 frozen Base destination already exists')
    targets, details = generate(declaration['source_ref'], end=end, workspace=workspace)
    # Last close cannot execute before the following session.  Still require
    # source coverage through the requested end instead of silently forward-fill.
    require(details['actual_target_end'] == str(pd.Timestamp(end).date()),
            'I9A3 daily source does not reach the declared Base cutoff')
    root.mkdir(parents=True)
    targets.to_parquet(root/'targets.parquet', index=False)
    receipt = targets.groupby('formation_date', as_index=False).agg(
        source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
    receipt.to_parquet(root/'receipt.parquet', index=False)
    result = {'schema': 'fire_i9a3_base_v1', **declaration, 'end': end, 'code_files': code,
              'targets_ref': _ref(root/'targets.parquet'), 'receipt_ref': _ref(root/'receipt.parquet'),
              'visibility': details['visibility']}
    write_json(root/'manifest.json', result)
    return result
