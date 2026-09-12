"""A209 frozen own-report commercial crude flow and independent fixed exposure."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '159930.SZ'
BOND = '511260.SH'
FIELD = 'crude_commercial_stock_change'


def signal(visible):
    require(len(visible) > 0, 'A209 needs an admitted retained release')
    row = visible.sort_values(['available_at', 'data_week']).iloc[-1]
    require(np.isfinite(float(row[FIELD])), 'A209 missing commercial stock flow')
    change = float(row[FIELD])
    return {'energy_fraction': float(change < 0), 'commercial_flow_kbd': change,
        'source_available_at': row.available_at, 'source_release_date': row.release_date,
        'source_data_week': row.data_week, 'source_sha256': row.source_sha256,
        'source_schema': row.schema}


def generate(base, returns, observed, releases):
    require({EQUITY, BOND} <= set(base.columns), 'A209 predefined carrier absent')
    require(releases.data_week.is_unique, 'A209 duplicate data week')
    require(not releases.available_at.isna().any() and releases.available_at.is_monotonic_increasing,
        'A209 unavailable or unordered release clock')
    releases = releases.sort_values(['available_at', 'data_week'])
    roles = ['information', 'fixed_energy']; outputs = {role: base.copy()*0. for role in roles}
    records = []; previous = None
    aligned_returns = returns.reindex(columns=base.columns); aligned_observed = observed.reindex(columns=base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float); cutoff = date+pd.Timedelta(hours=23, minutes=59)
        risk = aligned_returns.loc[:date].tail(63); seen = aligned_observed.loc[:date].tail(63)
        visible = releases.loc[releases.available_at <= cutoff].tail(1)
        row = {'formation_date': date, 'source_changed': False, 'warmup_base_fallback': False}
        eligible = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
            and not seen.isna().any().any() and bool(seen[[EQUITY, BOND]].all().all())
            and len(visible) == 1 and np.isfinite(visible[FIELD].to_numpy(float)).all()
            and visible.available_at.max() >= cutoff-pd.Timedelta(days=21))
        if not eligible:
            for role in roles: outputs[role].loc[date] = b
            previous = None; row['warmup_base_fallback'] = True; records.append(row); continue
        selected = signal(visible); row.update(selected)
        row['source_changed'] = previous != selected['source_sha256']; previous = selected['source_sha256']
        row['source_age_days'] = (cutoff-selected['source_available_at']).total_seconds()/86400
        cov = risk.cov().to_numpy(); sigma = lambda w: float(np.sqrt(max(0., w@cov@w)))
        base_vol = sigma(b); row['base_exante_vol'] = base_vol*np.sqrt(252)
        for role in roles:
            p = selected['energy_fraction'] if role == 'information' else .5
            raw = .8*b; raw[base.columns.get_loc(EQUITY)] += .2*b.sum()*p
            raw[base.columns.get_loc(BOND)] += .2*b.sum()*(1.-p)
            vol = sigma(raw); weights = raw*(min(1., base_vol/vol) if vol > 1e-14 else 0.)
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A209 gross/long-only failure')
            require(sigma(weights) <= base_vol+1e-12, 'A209 exante risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        records.append(row)
    return outputs, pd.DataFrame(records)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    releases = pd.read_parquet(verify_ref(config['petroleum_release_ref'], request['workspace']))
    releases.available_at = pd.to_datetime(releases.available_at)
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), releases)
    role = config['role']; require(role in targets, 'unknown A209 role')
    receipt['role'] = role
    receipt['information_clock'] = 'Retained current commercial crude flow by23:59China; next-day Eastern midnight bound; tied releases select latest dataweek; age<=21days; T+1firstprint. First vintage and delivery unproven.'
    prepared.update(targets=targets[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
