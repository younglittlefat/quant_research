"""A212 observed power composition; hydro-deleted thermal demand control."""
from decimal import Decimal
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '515220.SH'
BOND = '511260.SH'
ROLES = ['information', 'thermal_only']


def signal(records, cutoff):
    visible = [r for r in records if pd.Timestamp(r['available_at']) <= cutoff]
    if not visible: return None
    current = max(visible, key=lambda r: r['period'])
    thermal = Decimal(current['growth_percent']['火电']); hydro = Decimal(current['growth_percent']['水电'])
    require(thermal.is_finite() and hydro.is_finite(), 'A212 invalid power input')
    return {'information_fraction': float(thermal > 0 and hydro < 0), 'thermal_only_fraction': float(thermal > 0),
        'thermal_growth_percent': float(thermal), 'hydro_growth_percent': float(hydro),
        'source_period': current['period'], 'source_available_at': pd.Timestamp(current['available_at']),
        'source_sha256': current['source_ref']['sha256']}


def generate(base, returns, observed, records):
    require({EQUITY, BOND} <= set(base.columns), 'A212 required carrier absent')
    require(len({r['period'] for r in records}) == len(records), 'A212 duplicate period')
    require(all(pd.Timestamp(r['available_at']).tzinfo is not None for r in records), 'A212 requires aware source clocks')
    outputs = {r: base.copy()*0. for r in ROLES}; receipts = []
    returns = returns.reindex(columns=base.columns); observed = observed.reindex(columns=base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai')
        selected = signal(records, cutoff)
        risk = returns.loc[:date].tail(63); seen = observed.loc[:date].tail(63)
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
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A212 gross/long-only failure')
            require(sigma(weights) <= base_vol+1e-12, 'A212 exante risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        receipts.append(row)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    records = read_json(verify_ref(config['power_monthly_ref'], request['workspace']))['records']
    outputs, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), records)
    role = config['role']; require(role in outputs, 'unknown A212 role')
    receipt['role'] = role
    receipt['information_clock'] = 'Latest retained own-publication power report by23:59Shanghai; original comparable monthly or Jan-Febcombined YoY. T+1firstprint; no firstvintage, measuredinflow or purecoalburn claim.'
    prepared.update(targets=outputs[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
