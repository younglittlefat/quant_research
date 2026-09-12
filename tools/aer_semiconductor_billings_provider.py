"""A210 retained worldwide nominal billings sequence; no same-vintage growth claim."""
from decimal import Decimal

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '512480.SH'
BOND = '511260.SH'
FIELD = 'worldwide'


def signal(records, cutoff):
    """Latest visible month requires its consecutive predecessor also to be visible."""
    visible = [r for r in records if pd.Timestamp(r['available_at']) <= cutoff]
    if not visible:
        return None
    current = max(visible, key=lambda r: r['period'])
    previous_period = str(pd.Period(current['period'], freq='M')-1)
    prior = next((r for r in visible if r['period'] == previous_period), None)
    if prior is None:
        return None
    a = Decimal(current['values'][FIELD]); b = Decimal(prior['values'][FIELD])
    if not a.is_finite() or not b.is_finite() or a <= 0 or b <= 0:
        return None
    change = a-b
    return {'semiconductor_fraction': float(change > 0), 'reported_level_change_billions': float(change),
        'current_level_billions': float(a), 'prior_level_billions': float(b),
        'source_period': current['period'], 'prior_period': prior['period'],
        'source_sha256': current['source_sha256'], 'prior_sha256': prior['source_sha256'],
        'source_available_at': pd.Timestamp(current['available_at']),
        'prior_available_at': pd.Timestamp(prior['available_at'])}


def generate(base, returns, observed, records):
    require({EQUITY, BOND} <= set(base.columns), 'A210 predefined carrier absent')
    require(len({r['period'] for r in records}) == len(records), 'A210 duplicate month')
    require(all(pd.Timestamp(r['available_at']).tzinfo is not None for r in records), 'A210 requires aware clocks')
    roles = ['information', 'fixed_semiconductor']; outputs = {role: base.copy()*0. for role in roles}
    receipts = []; previous_pair = None
    aligned_returns = returns.reindex(columns=base.columns); aligned_observed = observed.reindex(columns=base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai').tz_convert('UTC')
        selected = signal(records, cutoff)
        risk = aligned_returns.loc[:date].tail(63); seen = aligned_observed.loc[:date].tail(63)
        risk_ready = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
            and not seen.isna().any().any() and bool(seen[[EQUITY, BOND]].all().all()))
        row = {'formation_date': date, 'cutoff': cutoff, 'source_pair_available': selected is not None,
            'risk_ready': risk_ready, 'source_changed': False, 'warmup_base_fallback': selected is None or not risk_ready}
        if selected is not None:
            row.update(selected)
        if row['warmup_base_fallback']:
            for role in roles:
                outputs[role].loc[date] = b
            previous_pair = None; receipts.append(row); continue
        pair = (selected['source_sha256'], selected['prior_sha256'])
        row['source_changed'] = previous_pair != pair; previous_pair = pair
        row['source_age_days'] = (cutoff-selected['source_available_at']).total_seconds()/86400
        cov = risk.cov().to_numpy(); sigma = lambda w: float(np.sqrt(max(0., w@cov@w)))
        base_vol = sigma(b); row['base_exante_vol'] = base_vol*np.sqrt(252)
        for role in roles:
            p = selected['semiconductor_fraction'] if role == 'information' else .5
            raw = .8*b; raw[base.columns.get_loc(EQUITY)] += .2*b.sum()*p
            raw[base.columns.get_loc(BOND)] += .2*b.sum()*(1.-p)
            vol = sigma(raw); weights = raw*(min(1., base_vol/vol) if vol > 1e-14 else 0.)
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A210 gross/long-only failure')
            require(sigma(weights) <= base_vol+1e-12, 'A210 exante risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        receipts.append(row)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    records = read_json(verify_ref(config['semiconductor_vintages_ref'], request['workspace']))['records']
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), records)
    role = config['role']; require(role in targets, 'unknown A210 role')
    receipt['role'] = role
    receipt['information_clock'] = 'Latest visible month and consecutive predecessor both by23:59Shanghai using maxHTMLpublished/modified/PDFcreated/modified; retained own-current nominal3MMA levels. T+1firstprint; firstvintage anddelivery unproven.'
    prepared.update(targets=targets[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
