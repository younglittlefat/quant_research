"""Frozen A199 ETF return-sign continuity proposition and magnitude control."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual


def scores(risk, observed):
    logret = np.log1p(risk)
    std = risk.std()
    eligible = observed.all() & np.isfinite(risk).all() & std.gt(1e-14)
    magnitude = (logret.sum()/std).where(eligible)
    continuity = ((risk.gt(0).sum()-risk.lt(0).sum())/len(risk)).clip(lower=0)
    return {'information': magnitude*continuity, 'magnitude': magnitude}, eligible


def generate(base, returns, observed):
    roles = ['information', 'magnitude']
    outputs = {r: base.copy()*0. for r in roles}
    selected = {r: None for r in roles}
    have_selected = False; records = []; codes = sorted(base.columns)
    for ordinal, date in enumerate(base.index):
        b = base.loc[date].to_numpy(float)
        risk = returns.reindex(columns=base.columns).loc[:date].tail(63)
        row = {'formation_date': date, 'rebalance': False, 'warmup_base_fallback': False}
        if len(risk) != 63 or not np.isfinite(risk.to_numpy()).all():
            for role in roles:
                outputs[role].loc[date] = b
            have_selected = False; row['warmup_base_fallback'] = True; records.append(row)
            continue
        seen = observed.reindex(columns=base.columns).loc[:date].tail(63)
        require(seen.index.equals(risk.index) and not seen.isna().any().any(), 'A199 observation mask differs from risk sample')
        score, eligible = scores(risk, seen)
        cov = risk.cov().to_numpy()
        sigma = lambda x: float(np.sqrt(max(0., x@cov@x)))
        if not have_selected or ordinal % 20 == 0:
            for role in roles:
                s = score[role].reindex(codes).dropna()
                selected[role] = str(s.idxmax()) if len(s) and s.max() > 0 else None
            have_selected = True; row['rebalance'] = True
        raw = {}
        for role in roles:
            code = selected[role]
            if code is not None and not eligible[code]:
                selected[role] = None; code = None
            x = np.zeros(len(base.columns))
            if code is not None:
                x[base.columns.get_loc(code)] = b.sum()
            raw[role] = x
            row[role+'_selected'] = code
            row[role+'_selected_current_score'] = float(score[role][code]) if code is not None else None
        cap = min([sigma(b)]+[sigma(raw[r]) for r in roles])
        row['base_exante_vol'] = sigma(b)*np.sqrt(252)
        row['common_exante_vol'] = cap*np.sqrt(252)
        for role in roles:
            vol = sigma(raw[role]); x = raw[role]*(min(1., cap/vol) if vol > 1e-14 else 0.)
            require(x.min() >= -1e-12 and x.sum() <= b.sum()+1e-10, 'A199 exceeds Base gross or long-only constraint')
            require(sigma(x) <= sigma(b)+1e-12, 'A199 exceeds Base ex-ante risk')
            outputs[role].loc[date] = x; row[role+'_exante_vol'] = sigma(x)*np.sqrt(252)
        row['eligible_carriers'] = int(eligible.sum()); records.append(row)
    return outputs, pd.DataFrame(records)


def prepare(request):
    config = request['config']; p = aer_actual.prepare(request)
    def panel(key):
        table = pd.read_parquet(verify_ref(config[key], request['workspace']))
        table.trade_date = pd.to_datetime(table.trade_date)
        return table.set_index('trade_date')
    outputs, receipt = generate(p['targets'], panel('risk_returns_ref'), panel('observed_ref'))
    role = config['role']; require(role in outputs, 'unknown A199 role')
    receipt['role'] = role
    receipt['information_clock'] = 'formation close inputs, 23:59 Asia/Shanghai decision, next-session first print'
    p.update(targets=outputs[role], details={'decisions': p['sessions'], 'receipt': receipt})
    return p
