"""Static single-carrier strong reference using actual Base gross and risk budget."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual


def prepare(request):
    prepared = aer_actual.prepare(request)
    config = request['config']
    code = config['static_code']
    require(code in prepared['targets'].columns, 'static carrier absent from Base execution universe')
    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        if 'trade_date' in frame.columns:
            frame.trade_date = pd.to_datetime(frame.trade_date)
            frame = frame.set_index('trade_date')
        frame.index = pd.to_datetime(frame.index)
        return frame
    returns = panel('risk_returns_ref')
    observed = panel('observed_ref')
    base = prepared['targets']
    targets = base.copy()
    rows = []
    used = ('159919.SZ', '510880.SH', '511010.SH', '511260.SH', '518880.SH',
            '512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(used) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'static_code': code, 'base_gross': float(b.sum())}
        if ready:
            cov = risk.cov().to_numpy()
            ceiling = max(0., float(b @ cov @ b))
            w = np.zeros(len(b))
            w[base.columns.get_loc(code)] = float(b.sum())
            variance = max(0., float(w @ cov @ w))
            scale = min(1., np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.
            target = w * scale
            require(np.isfinite(target).all() and target.min() >= 0 and
                    target.sum() <= b.sum() + 1e-10 and
                    float(target @ cov @ target) <= ceiling + 1e-12, 'invalid static risk target')
            targets.loc[date] = target
            row.update(base_variance=ceiling, static_variance=float(target @ cov @ target),
                       scale=float(scale), static_gross=float(target.sum()))
        rows.append(row)
    receipt = pd.DataFrame(rows)
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    prepared.update(targets=targets, details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': [code], 'participation': {code: 'holding'}}})
    return prepared