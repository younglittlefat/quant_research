"""One-day cost of near-equivalent risk switches, frozen before observations."""
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual


def estimated_cost(before, after, capital):
    """Signal-time fee estimate; actual next-open integer fees remain authoritative."""
    notionals = np.abs(after-before)*capital
    active = notionals > 1e-9
    return float((np.maximum(5., .0003*notionals[active])+.0002*notionals[active]).sum()/capital)


def generate(base, returns, *, capital):
    """Information and no-correlation controls share the same ex-ante risk cap.

    At each close compare immediate Base tracking against retaining the prior
    target for one further daily decision. Expected absolute tracking deviation
    is sqrt(2/pi) times the prior 63-day covariance standard deviation. Compare
    this with 5bps/minimum-CNY5 transaction estimates. No fitted alpha or tuning.
    """
    roles = ['information', 'no_correlation']
    outputs = {role: base.copy()*0. for role in roles}
    previous = {role: None for role in roles}
    records = []
    aligned = returns.reindex(columns=base.columns)
    for day in base.index:
        target = base.loc[day].to_numpy(float)
        sample = aligned.loc[:day].tail(63)
        row = {'formation_date': day, 'risk_rows': len(sample), 'gross': float(target.sum())}
        if len(sample) != 63 or not np.isfinite(sample.to_numpy()).all():
            for role in roles:
                outputs[role].loc[day] = target
                previous[role] = target.copy()
            row['warmup_base_fallback'] = True
            records.append(row)
            continue
        covariance = sample.cov().to_numpy()
        def sigma(w):
            return float(np.sqrt(max(0., w@covariance@w)))
        base_sigma = sigma(target)
        raw = {}
        for role in roles:
            old = previous[role]
            if old is None:
                old = target.copy()
            old_sigma = sigma(old)
            scale = min(1., base_sigma/old_sigma) if old_sigma > 1e-14 else 1.
            retained = old*scale
            difference = retained-target
            metric_cov = covariance if role == 'information' else np.diag(np.diag(covariance))
            tracking_loss = np.sqrt(2/np.pi)*np.sqrt(max(0., difference@metric_cov@difference))
            follow_cost = estimated_cost(old, target, capital)
            retain_cost = estimated_cost(old, retained, capital)
            keep = tracking_loss+retain_cost < follow_cost-1e-14
            raw[role] = retained if keep else target.copy()
            row.update({role+'_retained': bool(keep), role+'_estimated_tracking_loss': float(tracking_loss),
                        role+'_follow_cost': follow_cost, role+'_retain_cost': retain_cost})
        common_sigma = min([base_sigma]+[sigma(w) for w in raw.values()])
        row.update(warmup_base_fallback=False, base_exante_vol=base_sigma*np.sqrt(252),
                   common_exante_vol=common_sigma*np.sqrt(252))
        for role in roles:
            raw_sigma = sigma(raw[role])
            scale = min(1., common_sigma/raw_sigma) if raw_sigma > 1e-14 else 1.
            accepted = raw[role]*scale
            require(accepted.min() >= -1e-12 and accepted.sum() <= 1+1e-10,
                    'tracking-cost target leaves unlevered long-only mandate')
            require(sigma(accepted) <= base_sigma+1e-12, 'tracking-cost target exceeds Base ex-ante risk')
            outputs[role].loc[day] = accepted
            previous[role] = accepted
            row[role+'_exante_vol'] = sigma(accepted)*np.sqrt(252)
        records.append(row)
    return outputs, pd.DataFrame(records)


def prepare(request):
    config = request['config']
    result = aer_actual.prepare(request)
    library = pd.read_parquet(verify_ref(config['risk_returns_ref'], request['workspace']))
    library.trade_date = pd.to_datetime(library.trade_date)
    library = library.set_index('trade_date')
    outputs, receipt = generate(result['targets'], library, capital=request['execution']['initial_cash'])
    role = config['role']
    require(role in outputs, 'unknown tracking-cost role')
    # Executable prices, source identities, calendar and fees stay Base-owned.
    receipt['role'] = role
    receipt['information_clock'] = 'prior/current close inputs, decision23:59 Asia/Shanghai, next-session execution'
    result.update(targets=outputs[role], details={'decisions': result['sessions'], 'receipt': receipt})
    return result
