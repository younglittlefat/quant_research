"""Frozen bank-loan composition overlay with information-deleted allocation."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQUITY = '510300.SH'
BOND = '511260.SH'


def signal(visible):
    rows = visible.sort_values('month').tail(3)
    require(len(rows) == 3, 'A201 requires three published months')
    last = pd.Period(rows.month.iloc[-1], 'M')
    require(rows.month.tolist() == [str(x) for x in pd.period_range(last - 2, last, freq='M')], 'A201 nonadjacent months')
    fields = ['corporate_long', 'corporate_short', 'corporate_bills']
    require(np.isfinite(rows[fields].to_numpy(float)).all(), 'A201 missing common field')
    long, short, bills = rows[fields].sum().to_numpy(float)
    denominator = abs(long) + abs(short) + abs(bills)
    q = float(np.clip((long - bills) / denominator, -1., 1.)) if denominator > 1e-12 else 0.
    return {'loan_composition': q, 'equity_fraction': (1. + q) / 2.,
            'latest_observation_month': str(last), 'source_months': 3,
            'latest_available_at': rows.available_at.max(),
            'long_flow_sum': float(long), 'short_flow_sum': float(short), 'bill_flow_sum': float(bills)}


def generate(base, returns, observed, credit):
    require({EQUITY, BOND} <= set(base.columns), 'A201 predefined carrier absent')
    require(not credit.month.duplicated().any(), 'A201 duplicate observation month')
    roles = ['information', 'fixed_mix']; output = {r: base.copy() * 0. for r in roles}
    records = []; selected = None
    for ordinal, date in enumerate(base.index):
        b = base.loc[date].to_numpy(float)
        risk = returns.reindex(columns=base.columns).loc[:date].tail(63)
        seen = observed.reindex(columns=base.columns).loc[:date].tail(63)
        visible = credit.loc[credit.available_at <= date + pd.Timedelta(hours=23, minutes=59)]
        row = {'formation_date': date, 'rebalance': False, 'warmup_base_fallback': False}
        eligible = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all()
                    and seen.index.equals(risk.index) and not seen.isna().any().any()
                    and bool(seen[[EQUITY, BOND]].all().all()) and len(visible) >= 3)
        if not eligible:
            for role in roles: output[role].loc[date] = b
            selected = None; row['warmup_base_fallback'] = True; records.append(row); continue
        if selected is None or ordinal % 20 == 0:
            selected = signal(visible); row['rebalance'] = True
        row.update(selected)
        raw = {}
        for role in roles:
            p = selected['equity_fraction'] if role == 'information' else .5
            w = .8 * b
            w[base.columns.get_loc(EQUITY)] += .2 * b.sum() * p
            w[base.columns.get_loc(BOND)] += .2 * b.sum() * (1. - p)
            raw[role] = w
        cov = risk.cov().to_numpy()
        sigma = lambda w: float(np.sqrt(max(0., w @ cov @ w)))
        cap = min([sigma(b)] + [sigma(raw[r]) for r in roles])
        row['base_exante_vol'] = sigma(b) * np.sqrt(252)
        row['common_exante_vol'] = cap * np.sqrt(252)
        for role in roles:
            vol = sigma(raw[role]); w = raw[role] * (min(1., cap / vol) if vol > 1e-14 else 0.)
            require(w.min() >= -1e-12 and w.sum() <= b.sum() + 1e-10, 'A201 long-only/gross failure')
            require(sigma(w) <= sigma(b) + 1e-12, 'A201 risk exceeds Base')
            output[role].loc[date] = w; row[role + '_exante_vol'] = sigma(w) * np.sqrt(252)
        records.append(row)
    return output, pd.DataFrame(records)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(key):
        f = pd.read_parquet(verify_ref(config[key], request['workspace']))
        f.trade_date = pd.to_datetime(f.trade_date)
        return f.set_index('trade_date')
    credit = pd.read_parquet(verify_ref(config['credit_source_ref'], request['workspace']))
    credit.available_at = pd.to_datetime(credit.available_at)
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), credit)
    role = config['role']; require(role in targets, 'unknown A201 role')
    receipt['role'] = role
    receipt['information_clock'] = 'Published loan-change values available by formation23:59 Asia/Shanghai; next-session first print.'
    prepared.update(targets=targets[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared
