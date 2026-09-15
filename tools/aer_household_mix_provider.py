"""A213 borrower-sector financing balance and bank equities, fixed-bank control."""
from decimal import Decimal
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '512700.SH'
BOND = '511260.SH'
ROLES = ['information', 'fixed_bank']


def signal(records, cutoff):
    visible = [r for r in records if pd.Timestamp(r['available_at']) <= cutoff]
    if not visible: return None
    current = max(visible, key=lambda r: r['month'])
    h = Decimal(str(current['household_total'])); c = Decimal(str(current['corporate_total']))
    require(h.is_finite() and c.is_finite(), 'A213 invalid borrower-sector input')
    scale = abs(h)+abs(c); q = (h-c)/scale if scale else Decimal(0)
    p = (Decimal(1)+q)/2
    require(0 <= p <= 1, 'A213 invalid financing balance')
    return {'information_fraction': float(p), 'fixed_bank_fraction': .5, 'household_total': float(h),
        'corporate_total': float(c), 'financing_balance': float(q), 'source_period': current['month'],
        'source_available_at': pd.Timestamp(current['available_at']), 'source_sha256': current['original_sha256'],
        'source_basis': current['basis']}


def generate(base, returns, observed, records):
    require({EQUITY, BOND} <= set(base.columns), 'A213 required carrier absent')
    require(len({r['month'] for r in records}) == len(records), 'A213 duplicate month')
    require(all(pd.Timestamp(r['available_at']).tzinfo is not None for r in records), 'A213 requires aware source clocks')
    outputs = {r: base.copy()*0. for r in ROLES}; receipts = []
    returns = returns.reindex(columns=base.columns); observed = observed.reindex(columns=base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float); cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai')
        selected = signal(records, cutoff); risk = returns.loc[:date].tail(63); seen = observed.loc[:date].tail(63)
        ready = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
            and not seen.isna().any().any() and bool(seen[[EQUITY, BOND]].all().all()))
        row = {'formation_date': date, 'cutoff': cutoff, 'source_available': selected is not None,
            'risk_ready': ready, 'base_fallback': selected is None or not ready}
        if selected is not None: row.update(selected)
        if row['base_fallback']:
            for role in ROLES: outputs[role].loc[date] = b
            receipts.append(row); continue
        cov = risk.cov().to_numpy(); sigma = lambda w: float(np.sqrt(max(0., w@cov@w)))
        base_vol = sigma(b); row['base_exante_vol'] = base_vol*np.sqrt(252)
        for role in ROLES:
            p = selected[role+'_fraction']; raw = .8*b
            raw[base.columns.get_loc(EQUITY)] += .2*b.sum()*p
            raw[base.columns.get_loc(BOND)] += .2*b.sum()*(1.-p)
            vol = sigma(raw); weights = raw*(min(1., base_vol/vol) if vol > 1e-14 else 0.)
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A213 gross/long-only failure')
            require(sigma(weights) <= base_vol+1e-12, 'A213 exante risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        receipts.append(row)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    source = pd.read_parquet(verify_ref(config['loan_monthly_ref'], request['workspace']))
    source['available_at'] = source.available_at.dt.tz_localize('Asia/Shanghai')
    outputs, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), source.to_dict('records'))
    role = config['role']; require(role in outputs, 'unknown A213 role'); receipt['role'] = role
    receipt['information_clock'] = 'Latest retained own-publication common-loan monthly change by23:59Shanghai,T+1firstprint; YTDdifferences maycontain revisions. No firstvintage, retail-purpose, pricing orproduction certification.'
    prepared.update(targets=outputs[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
