"""A214 external deposit asset/liability stocks, fixed bank exposure control."""
from decimal import Decimal
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '512700.SH'
BOND = '511260.SH'
ROLES = ['information', 'fixed_bank']


def signal(records, cutoff):
    visible = [r for r in records if pd.Timestamp(r['bop_available_at']) <= cutoff and pd.Timestamp(r['iip_available_at']) <= cutoff]
    if not visible: return None
    current = max(visible, key=lambda r: r['quarter'])
    ages = {k: (cutoff.tz_convert('Asia/Shanghai').date()-pd.Timestamp(current[k+'_release_at']).tz_convert('Asia/Shanghai').date()).days for k in ['bop', 'iip']}
    if not all(0 <= age <= 120 for age in ages.values()): return None
    assets = Decimal(str(current['iip_r18'])); liabilities = Decimal(str(current['iip_r45']))
    require(assets.is_finite() and liabilities.is_finite() and assets >= 0 and liabilities >= 0, 'A214 invalid deposit stock')
    denominator = assets+liabilities; fraction = assets/denominator if denominator else Decimal('.5')
    require(0 <= fraction <= 1, 'A214 invalid external buffer fraction')
    return {'information_fraction': float(fraction), 'fixed_bank_fraction': .5,
        'deposit_assets': float(assets), 'deposit_liabilities': float(liabilities), 'source_period': current['quarter'],
        'source_available_at': max(pd.Timestamp(current['bop_available_at']), pd.Timestamp(current['iip_available_at'])),
        'bop_original_sha256': current['bop_original_sha256'], 'iip_original_sha256': current['iip_original_sha256'],
        'bop_publication_age_days': ages['bop'], 'iip_publication_age_days': ages['iip']}


def generate(base, returns, observed, records):
    require({EQUITY, BOND} <= set(base.columns), 'A214 required carrier absent')
    require(len({r['quarter'] for r in records}) == len(records), 'A214 duplicate quarter')
    for row in records:
        require(all(pd.Timestamp(row[k]).tzinfo is not None for k in ['bop_release_at', 'iip_release_at', 'bop_available_at', 'iip_available_at', 'available_at']), 'A214 requires aware source clocks')
        require(pd.Timestamp(row['available_at']) == max(pd.Timestamp(row['bop_available_at']), pd.Timestamp(row['iip_available_at'])), 'A214 joint clock mismatch')
        require(all(pd.Timestamp(row[k+'_release_at']) <= pd.Timestamp(row[k+'_available_at']) for k in ['bop', 'iip']), 'A214 source available before release')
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
            fraction = selected[role+'_fraction']; raw = .8*b
            raw[base.columns.get_loc(EQUITY)] += .2*b.sum()*fraction
            raw[base.columns.get_loc(BOND)] += .2*b.sum()*(1.-fraction)
            vol = sigma(raw); weights = raw*(min(1., base_vol/vol) if vol > 1e-14 else 0.)
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A214 gross/long-only failure')
            require(sigma(weights) <= base_vol+1e-12, 'A214 exante risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        receipts.append(row)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    source = pd.read_parquet(verify_ref(config['external_quarter_ref'], request['workspace']))
    outputs, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), source.to_dict('records'))
    role = config['role']; require(role in outputs, 'unknown A214 role'); receipt['role'] = role
    receipt['information_clock'] = 'Latest common BOP/IIP quarter under retained own-publication clocks by23:59Shanghai,each publicationage<=120calendar days,T+1firstprint. No immutablefirstvintage,bank-specificliquidityratio orproduction certification.'
    prepared.update(targets=outputs[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
