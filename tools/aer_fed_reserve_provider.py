"""Frozen US-bank reserve-change information and independent fixed-US control."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '513500.SH'
BOND = '511260.SH'
SOURCE_COLUMNS = ['reserve_balances_weekly_average', 'reserve_balances_published_week_change',
    'reserve_balances_published_year_change', 'reserve_balances_wednesday_stock']


def signal(visible):
    require(len(visible) > 0, 'A206 needs an admitted release')
    row = visible.sort_values('available_at').iloc[-1]
    require(np.isfinite(row[SOURCE_COLUMNS].to_numpy(float)).all(), 'A206 missing original reserve value')
    change = float(row.reserve_balances_published_week_change)
    return {'us_fraction': 1. if change > 0 else 0., 'published_reserve_week_change_million_usd': change,
        'reported_reserve_average_million_usd': float(row.reserve_balances_weekly_average),
        'source_available_at': row.available_at, 'source_release_date': row.explicit_release_date,
        'source_report_date': row.report_date, 'source_sha256': row.source_sha256}


def generate(base, returns, observed, releases):
    require({EQUITY, BOND} <= set(base.columns), 'A206 predefined carrier absent')
    require(releases.available_at.is_unique and releases.available_at.is_monotonic_increasing, 'A206 release clock not unique/ordered')
    require(releases.explicit_release_date.is_unique and not releases.explicit_release_date.eq('2025-01-02').any(),
        'A206 duplicate or quarantined release in admitted input')
    roles = ['information', 'fixed_us']; outputs = {role: base.copy()*0. for role in roles}; records = []; previous = None
    aligned_returns = returns.reindex(columns=base.columns); aligned_observed = observed.reindex(columns=base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float); cutoff = date+pd.Timedelta(hours=23, minutes=59)
        risk = aligned_returns.loc[:date].tail(63); seen = aligned_observed.loc[:date].tail(63)
        visible = releases.loc[releases.available_at <= cutoff].tail(1)
        row = {'formation_date': date, 'source_changed': False, 'warmup_base_fallback': False}
        eligible = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
            and not seen.isna().any().any() and bool(seen[[EQUITY, BOND]].all().all())
            and len(visible) == 1 and np.isfinite(visible[SOURCE_COLUMNS].to_numpy(float)).all()
            and visible.available_at.max() >= cutoff-pd.Timedelta(days=21))
        if not eligible:
            for role in roles: outputs[role].loc[date] = b
            previous = None; row['warmup_base_fallback'] = True; records.append(row); continue
        selected = signal(visible); row.update(selected)
        row['source_changed'] = previous != selected['source_sha256']; previous = selected['source_sha256']
        row['source_age_days'] = (cutoff-selected['source_available_at']).total_seconds()/86400
        cov = risk.cov().to_numpy(); sigma = lambda weights: float(np.sqrt(max(0., weights@cov@weights)))
        base_vol = sigma(b); row['base_exante_vol'] = base_vol*np.sqrt(252)
        for role in roles:
            p = selected['us_fraction'] if role == 'information' else .5
            raw = .8*b; raw[base.columns.get_loc(EQUITY)] += .2*b.sum()*p
            raw[base.columns.get_loc(BOND)] += .2*b.sum()*(1.-p)
            vol = sigma(raw); weights = raw*(min(1., base_vol/vol) if vol > 1e-14 else 0.)
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A206 gross/long-only failure')
            require(sigma(weights) <= base_vol+1e-12, 'A206 exante risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        records.append(row)
    return outputs, pd.DataFrame(records)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    releases = pd.read_parquet(verify_ref(config['reserve_release_ref'], request['workspace']))
    releases.available_at = pd.to_datetime(releases.available_at)
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), releases)
    role = config['role']; require(role in targets, 'unknown A206 role')
    receipt['role'] = role
    receipt['information_clock'] = 'Own retained report values under explicit conditional date bound by23:59Asia/Shanghai;T+1first print;Jan2quarantined;not certified first vintage.'
    prepared.update(targets=targets[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
