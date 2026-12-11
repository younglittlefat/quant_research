"""Five fixed round57 hypotheses. Inputs stop at formation close, never returns."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref


def prepare(request):
    cfg = request['config']
    path = verify_ref(cfg['bridge_ref'], request['workspace'])
    bridge = ModuleType('_r57_bridge_' + cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    symbols, model, arm = cfg['symbols'], cfg['model'], cfg['arm']
    require(model in ('redistribute', 'risk_parity', 'relative_reversal', 'volume_direction', 'recovery_intersection'), 'unknown model')
    require(arm in ('trend', 'no_trend', 'cash', 'reverse', 'equal_direction'), 'unknown arm')
    def pivot(column):
        return adapter.quotes.pivot(index='trade_date', columns='ts_code', values=column)[symbols].sort_index()
    price = pivot('adjusted_close')
    ret = price.pct_change(fill_method=None)
    sigma = ret.rolling(63, min_periods=63).std() * np.sqrt(252)
    mom = price / price.shift(252) - 1
    relative = (price / price.shift(63) - 1) / sigma
    amount = pivot('amount_cny')
    # Amount is full-session turnover, not buyer/seller initiated order flow.
    signed = (np.sign(ret) * amount).rolling(63, min_periods=63).sum() / amount.rolling(63, min_periods=63).sum()
    equal_direction = np.sign(ret).rolling(63, min_periods=63).mean()
    erc_checks = []

    def covariance(day, chosen):
        h = ret.loc[:day, chosen].tail(63)
        require(len(h) == 63 and h.notna().all().all(), 'missing actual risk window')
        return h.cov().to_numpy() * 252

    def risk_cap(w, day):
        live = w[w > 0]
        if live.empty: return w
        risk = np.sqrt(max(0., live.to_numpy() @ covariance(day, live.index) @ live.to_numpy()))
        return w * min(1., .045 / risk) if risk else w * 0.

    def allocate(day, valid, mode='inverse'):
        w = pd.Series(0., index=symbols)
        chosen = valid.index[valid]
        if not len(chosen): return w
        score = 1 / sigma.loc[day, chosen]
        if mode in ('correlation', 'redistribute'):
            h = ret.loc[:day, chosen].tail(63)
            score /= h.corr().clip(lower=0).sum(axis=1)
        if mode == 'risk_parity':
            cov = covariance(day, chosen)
            # Convex risk-budget problem: min x'C x/2 - sum(log x)/n.
            # Coordinate descent has no estimated return or tuned utility input.
            x = 1 / np.sqrt(np.diag(cov))
            b = 1. / len(chosen)
            for iteration in range(10000):
                old = x.copy()
                for j in range(len(chosen)):
                    off = cov[j] @ x - cov[j,j] * x[j]
                    x[j] = (-off + np.sqrt(off*off + 4*cov[j,j]*b)) / (2*cov[j,j])
                if np.max(np.abs(x-old)/(1+np.abs(old))) < 1e-12: break
            residual = float(np.max(np.abs(x*(cov@x)-b)))
            require(residual < 1e-8, 'equal risk contribution solver did not converge')
            erc_checks.append({'date':day, 'arm':arm, 'iterations':iteration+1, 'pre_cap_budget_residual':residual})
            score = pd.Series(x, index=chosen)
        if mode == 'redistribute':
            remaining = .75
            free = list(chosen)
            while free and remaining > 1e-14:
                proposal = remaining * score.loc[free] / score.loc[free].sum()
                capped = proposal.index[proposal > .1875]
                if not len(capped):
                    w.loc[free] = proposal; break
                w.loc[capped] = .1875
                remaining -= .1875 * len(capped)
                free = [s for s in free if s not in set(capped)]
        else:
            w.loc[chosen] = .75 * (score / score.sum()).clip(upper=.25)
        return risk_cap(w, day)

    def selections(day):
        valid = sigma.loc[day].gt(0) & relative.loc[day].notna() & signed.loc[day].notna()
        ordered = relative.loc[day, valid].sort_values(kind='stable')
        laggards = pd.Series(False, index=symbols); laggards.loc[ordered.index[:3]] = True
        leaders = pd.Series(False, index=symbols); leaders.loc[ordered.index[-3:]] = True
        return valid, laggards, leaders

    def target(day):
        if arm == 'cash': return pd.Series(0., index=symbols)
        if model in ('redistribute', 'risk_parity'):
            valid = sigma.loc[day].gt(0) & mom.loc[day].notna()
            return allocate(day, valid if arm == 'no_trend' else valid & mom.loc[day].gt(0), model)
        valid, laggards, leaders = selections(day)
        if model == 'relative_reversal': chosen = leaders if arm == 'reverse' else laggards
        elif model == 'volume_direction':
            chosen = valid & (equal_direction.loc[day].gt(0) if arm == 'equal_direction' else signed.loc[day].gt(0))
        else: chosen = valid & laggards & signed.loc[day].gt(0)
        original = allocate(day, chosen)
        if arm == 'no_trend':
            neutral = allocate(day, valid)
            if neutral.sum() > 0:
                neutral = risk_cap((neutral * original.sum()/neutral.sum()).clip(upper=.1875), day)
            return neutral
        return original

    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    dates, trace = [], []
    for i, day in enumerate(adapter.sessions[:-1]):
        if i % 20: continue
        w = target(day)
        weights.loc[day] = w
        dates.append(day)
        trace.append({'date':day,'target_gross':float(w.sum()),'selected_assets':int((w>0).sum())})
    result = bridge.assemble(request, weights.ffill().fillna(0.), pd.DatetimeIndex(dates))
    result['details']['formation_trace'] = pd.DataFrame(trace)
    result['details']['risk_parity_solver'] = pd.DataFrame(erc_checks)
    result['details']['receipt']['model'] = model
    result['details']['receipt']['arm'] = arm
    result['details']['receipt']['signal_clock'] = 'T close information, T+1 raw open full account'
    return result
