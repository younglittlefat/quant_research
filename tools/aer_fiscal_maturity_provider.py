"""Frozen fiscal-deposit proxy applied to the existing government-bond sleeve."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

SHORT = '511010.SH'
LONG = '511260.SH'


def signal(visible):
    row = visible.sort_values(['available_at', 'month']).iloc[-1]
    value = float(row.fiscal_deposit); require(np.isfinite(value), 'A202 missing fiscal field')
    return {'fiscal_deposit_change': value, 'short_fraction': 1. if value > 0. else 0. if value < 0. else .5,
            'latest_observation_month': row.month, 'latest_available_at': row.available_at}


def generate(base, returns, observed, deposits):
    require({SHORT, LONG} <= set(base.columns), 'A202 required carrier absent')
    require(not deposits.month.duplicated().any(), 'A202 duplicate observation month')
    roles = ['information', 'fixed_duration']; output = {r: base.copy() * 0. for r in roles}
    records = []; selected = None
    for ordinal, date in enumerate(base.index):
        b = base.loc[date].to_numpy(float); cutoff = date + pd.Timedelta(hours=23, minutes=59)
        risk = returns.reindex(columns=base.columns).loc[:date].tail(63)
        seen = observed.reindex(columns=base.columns).loc[:date].tail(63)
        visible = deposits.loc[(deposits.available_at <= cutoff) & (deposits.available_at >= cutoff - pd.Timedelta(days=62))]
        row = {'formation_date': date, 'rebalance': False, 'warmup_base_fallback': False}
        eligible = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all()
                    and seen.index.equals(risk.index) and not seen.isna().any().any()
                    and bool(seen[[SHORT, LONG]].all().all()) and not visible.empty)
        if not eligible:
            for role in roles: output[role].loc[date] = b
            selected = None; row['warmup_base_fallback'] = True; records.append(row); continue
        if selected is None or selected['latest_available_at'] < cutoff - pd.Timedelta(days=62) or ordinal % 20 == 0:
            selected = signal(visible); row['rebalance'] = True
        row.update(selected); raw = {}
        for role in roles:
            p = selected['short_fraction'] if role == 'information' else .5
            w = b.copy(); transfer = .5 * b[base.columns.get_loc(LONG)] * p
            w[base.columns.get_loc(LONG)] -= transfer; w[base.columns.get_loc(SHORT)] += transfer
            raw[role] = w
        cov = risk.cov().to_numpy(); sigma = lambda w: float(np.sqrt(max(0., w @ cov @ w)))
        cap = min([sigma(b)] + [sigma(raw[r]) for r in roles])
        row['base_exante_vol'] = sigma(b) * np.sqrt(252); row['common_exante_vol'] = cap * np.sqrt(252)
        for role in roles:
            vol = sigma(raw[role]); w = raw[role] * (min(1., cap / vol) if vol > 1e-14 else 0.)
            require(w.min() >= -1e-12 and w.sum() <= b.sum() + 1e-10, 'A202 long-only/gross failure')
            require(sigma(w) <= sigma(b) + 1e-12, 'A202 risk exceeds Base')
            output[role].loc[date] = w; row[role + '_exante_vol'] = sigma(w) * np.sqrt(252)
        records.append(row)
    return output, pd.DataFrame(records)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        f = pd.read_parquet(verify_ref(config[key], request['workspace']))
        f.trade_date = pd.to_datetime(f.trade_date)
        return f.set_index('trade_date')
    deposits = pd.read_parquet(verify_ref(config['deposit_source_ref'], request['workspace']))
    deposits.available_at = pd.to_datetime(deposits.available_at)
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), deposits)
    role = config['role']; require(role in targets, 'unknown A202 role')
    receipt['role'] = role
    receipt['information_clock'] = 'Original fiscal-deposit changes available by23:59 Asia/Shanghai; next-session first print.'
    prepared.update(targets=targets[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
