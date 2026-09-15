"""Frozen A198 whole-day allocation from day/night trend concordance."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual


def generate(base, returns, day_returns, night_returns):
    roles = ['information', 'total_trend']
    outputs = {r: base.copy()*0. for r in roles}
    selected = {r: None for r in roles}
    have_selected = False
    records = []
    codes = sorted(base.columns)
    for ordinal, date in enumerate(base.index):
        b = base.loc[date].to_numpy(float)
        risk = returns.reindex(columns=base.columns).loc[:date].tail(63)
        row = {'formation_date': date, 'rebalance': False, 'warmup_base_fallback': False}
        if len(risk) != 63 or not np.isfinite(risk.to_numpy()).all():
            for role in roles:
                outputs[role].loc[date] = b
            have_selected = False
            row['warmup_base_fallback'] = True
            records.append(row)
            continue
        cov = risk.cov().to_numpy()
        sigma = lambda x: float(np.sqrt(max(0., x@cov@x)))
        d = day_returns.reindex(columns=base.columns).loc[:date].tail(63)
        n = night_returns.reindex(columns=base.columns).loc[:date].tail(63)
        eligible = d.notna().all() & n.notna().all() & risk.std().gt(1e-14)
        require(len(d) == len(n) == 63, 'A198 component lookback differs from risk sample')
        if not have_selected or ordinal % 20 == 0:
            score = {'information': pd.concat([d.mean(), n.mean()], axis=1).min(axis=1)/risk.std(),
                     'total_trend': (d.mean()+n.mean())/(2*risk.std())}
            for role in roles:
                s = score[role].where(eligible).reindex(codes).dropna()
                selected[role] = str(s.idxmax()) if len(s) and s.max() > 0 else None
            have_selected = True
            row['rebalance'] = True
        raw = {}
        for role in roles:
            code = selected[role]
            if code is not None and not eligible[code]:
                selected[role] = None
                code = None
            x = np.zeros(len(base.columns))
            if code is not None and eligible[code]:
                x[base.columns.get_loc(code)] = b.sum()
            raw[role] = x
            row[role+'_selected'] = code
            row[role+'_eligible'] = bool(code is not None and eligible[code])
        cap = min([sigma(b)]+[sigma(raw[r]) for r in roles])
        row['base_exante_vol'] = sigma(b)*np.sqrt(252)
        row['common_exante_vol'] = cap*np.sqrt(252)
        for role in roles:
            vol = sigma(raw[role])
            x = raw[role]*(min(1., cap/vol) if vol > 1e-14 else 0.)
            require(x.min() >= -1e-12 and x.sum() <= b.sum()+1e-10,
                    'A198 exceeds Base gross or long-only constraint')
            require(sigma(x) <= sigma(b)+1e-12, 'A198 exceeds Base ex-ante risk')
            outputs[role].loc[date] = x
            row[role+'_exante_vol'] = sigma(x)*np.sqrt(252)
        row['eligible_carriers'] = int(eligible.sum())
        records.append(row)
    return outputs, pd.DataFrame(records)


def prepare(request):
    config = request['config']
    p = aer_actual.prepare(request)
    def panel(key):
        table = pd.read_parquet(verify_ref(config[key], request['workspace']))
        table.trade_date = pd.to_datetime(table.trade_date)
        return table.set_index('trade_date')
    outputs, receipt = generate(p['targets'], panel('risk_returns_ref'),
                                panel('day_returns_ref'), panel('night_returns_ref'))
    role = config['role']
    require(role in outputs, 'unknown A198 role')
    receipt['role'] = role
    receipt['information_clock'] = 'formation close inputs, 23:59 Asia/Shanghai decision, next-session first print'
    p.update(targets=outputs[role], details={'decisions': p['sessions'], 'receipt': receipt})
    return p
