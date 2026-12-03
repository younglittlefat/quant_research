"""Read the frozen US closes and per-formation Treasury release vintages."""

from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require

CONTRACT = 'us_risk_indicators_v1'
GROWTH_POOL = 'original_eight_plus_nasdaq100'


def source_refs(runtime, definition):
    refs = runtime.get('offensive_macro_sources')
    contract = definition.get('macro_source_contract')
    if refs is None and contract is None:
        return {}
    require(contract == CONTRACT and definition.get('suite_pool') == GROWTH_POOL
            and isinstance(refs, dict) and set(refs) == {'manifest', 'archive'},
            'US risk source inventory or financial scope differs')
    return {'macro_' + name: ref for name, ref in refs.items()}


def _table(archive, files, name):
    raw = archive.read(name)
    proof = files[name]
    require(len(raw) == proof['bytes'] and sha256(raw).hexdigest() == proof['sha256'],
            'US market observation differs from the stored source', member=name)
    return pd.read_csv(BytesIO(raw))


def _market(table, date, value, fmt):
    index = pd.DatetimeIndex(pd.to_datetime(table[date], format=fmt))
    require(index.is_unique and index.is_monotonic_increasing, 'US close date order differs')
    observed = pd.Series(table[value].to_numpy(dtype=float), index=index).dropna()
    require(np.isfinite(observed).all() and observed.gt(0).all(), 'US close contains invalid values')
    return observed


def _facts(day, options, spx, rates, vintage):
    tag = vintage.strftime('%Y%m%d')
    require(list(rates) == ['observation_date', 'DGS10_' + tag, 'DFII10_' + tag],
            'Treasury series or release vintage differs')
    rates = rates.set_index(pd.to_datetime(rates.pop('observation_date'), format='%Y-%m-%d'))
    require(rates.index.is_unique and rates.index.is_monotonic_increasing
            and (rates.index <= vintage).all(), 'Treasury observations cross their release boundary')
    rates = rates.dropna()
    require(np.isfinite(rates.to_numpy()).all(), 'Treasury rate is not finite')
    data = dict(term_ratio=np.nan, prior_peak_ratio=np.nan, real_yield_change=np.nan,
                nominal_yield_change=np.nan, breakeven_change=np.nan,
                insurance_vix=np.nan, realized_vol21=np.nan)
    if len(rates) >= 64 and (day - rates.index[-1]).days <= 9:
        # Published rate levels are decimal percentages. An equal shift in both
        # yields leaves breakeven exactly flat, including at the strict zero boundary.
        nominal, real = (Decimal(str(rates.iloc[-1, col])) - Decimal(str(rates.iloc[-64, col]))
                         for col in (0, 1))
        data.update(nominal_yield_change=float(nominal), real_yield_change=float(real),
                    breakeven_change=float(nominal - real))
    known = options.loc[:vintage]
    if len(known) and (day - known.index[-1]).days <= 7:
        data['term_ratio'] = float(known.ratio.iloc[-1])
        if len(known) >= 21:
            data['prior_peak_ratio'] = float(known.ratio.iloc[-21:-1].max())
    common = known.index.intersection(spx.index)
    if len(common) and (day - common[-1]).days <= 7:
        end = common[-1]
        hist = spx.loc[:end].tail(22)
        if len(hist) == 22:
            data.update(insurance_vix=float(known.at[end, 'vix']) / 100,
                        realized_vol21=float(np.log(hist / hist.shift(1)).std(ddof=1) * np.sqrt(252)))
    return data


def formation_facts(runtime, definition, resolve, decisions):
    refs = source_refs(runtime, definition)
    manifest = json.loads(resolve(refs['macro_manifest']).read_bytes())
    files = manifest['files']
    eligible = set().union(*manifest['cohort_formations'].values())
    require(manifest['schema'] == CONTRACT and manifest['raw_zip'] == refs['macro_archive']
            and set(files) == {'vix.csv', 'vix3m.csv', 'sp500.csv',
                               *('alfred/' + d + '.csv' for d in eligible)},
            'US risk source manifest differs')
    result = {}
    with ZipFile(resolve(refs['macro_archive'])) as archive:
        require(len(archive.namelist()) == len(files) and set(archive.namelist()) == set(files),
                'US risk archive inventory differs')
        vix = _market(_table(archive, files, 'vix.csv'), 'DATE', 'CLOSE', '%m/%d/%Y')
        vix3m = _market(_table(archive, files, 'vix3m.csv'), 'DATE', 'CLOSE', '%m/%d/%Y')
        spx = _market(_table(archive, files, 'sp500.csv'), 'observation_date', 'SP500', '%Y-%m-%d')
        options = pd.concat([vix.rename('vix'), (vix / vix3m).rename('ratio')], axis=1).dropna()
        for day in decisions:
            key = day.strftime('%Y-%m-%d')
            require(key in eligible, 'formation lacks a frozen Treasury release vintage', day=key)
            vintage = day - pd.Timedelta(days=2)
            rates = _table(archive, files, 'alfred/' + key + '.csv')
            result[day] = _facts(day, options, spx, rates, vintage)
    return pd.DataFrame.from_dict(result, orient='index')
