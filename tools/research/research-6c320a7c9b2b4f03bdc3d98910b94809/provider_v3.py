"""Round56 fixed hypotheses; all information ends at the formation close."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref


def prepare(request):
    cfg = request['config']
    path = verify_ref(cfg['bridge_ref'], request['workspace'])
    bridge = ModuleType('_r56_bridge_' + cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    symbols, model, arm = cfg['symbols'], cfg['model'], cfg['arm']
    require(model in ('downside_overlap', 'between_risk', 'overnight_drift', 'intraday_reversal', 'signal_blend'), 'unknown hypothesis')
    require(arm in ('trend', 'no_trend', 'cash', 'reverse'), 'unknown arm')
    def pivot(column):
        return adapter.quotes.pivot(index='trade_date', columns='ts_code', values=column)[symbols].sort_index()
    prices = pivot('adjusted_close')
    ret = prices.pct_change(fill_method=None)
    mom = prices / prices.shift(252) - 1
    sigma = ret.rolling(63, min_periods=63).std() * np.sqrt(252)
    # Adjusted open and previous adjusted close share the same corporate-action
    # scale. This is a forecasting input, not a close-to-open tradable account.
    adjusted_open = pivot('open') * prices / pivot('close')
    overnight = np.log(adjusted_open / prices.shift(1)).rolling(63, min_periods=63).sum()
    intraday = np.log(pivot('close') / pivot('open')).rolling(5, min_periods=5).sum()

    def cap(w, day):
        live = w[w > 0]
        if live.empty:
            return w
        h = ret.loc[:day, live.index].tail(63)
        require(len(h) == 63 and h.notna().all().all(), 'risk history missing')
        risk = np.sqrt(max(0., 252 * live.to_numpy() @ h.cov().to_numpy() @ live.to_numpy()))
        return w * min(1., .045 / risk) if risk else w * 0.

    def allocate(day, valid, overlap=False, downside=False):
        w = pd.Series(0., index=symbols)
        chosen = valid.index[valid]
        if len(chosen):
            score = 1 / sigma.loc[day, chosen]
            if overlap:
                h = ret.loc[:day, chosen].tail(63)
                if downside:
                    # Cosine overlap of losses: simultaneous negative magnitudes,
                    # not a correlation estimated on a cherry-picked subset.
                    x = (-h.clip(upper=0)).to_numpy()
                    norms = np.sqrt((x*x).sum(axis=0))
                    denom = np.outer(norms, norms)
                    overlap_matrix = np.divide(x.T@x, denom, out=np.zeros_like(denom), where=denom > 0)
                    np.fill_diagonal(overlap_matrix, 1.)
                    score = score / overlap_matrix.sum(axis=1)
                else:
                    score = score / h.corr().clip(lower=0).sum(axis=1)
            w.loc[chosen] = .75 * (score / score.sum()).clip(upper=.25)
        return cap(w, day)

    def target(day):
        data_valid = sigma.loc[day].gt(0)
        if model in ('downside_overlap', 'between_risk', 'signal_blend'):
            valid = data_valid & mom.loc[day].notna()
            trend_valid = valid & mom.loc[day].gt(0)
        else:
            valid = data_valid & (overnight.loc[day].notna() if model == 'overnight_drift' else intraday.loc[day].notna())
            signal = overnight.loc[day] if model == 'overnight_drift' else -intraday.loc[day]
            trend_valid = valid & signal.gt(0)
        if arm == 'cash':
            return pd.Series(0., index=symbols)
        if model in ('downside_overlap', 'between_risk'):
            return allocate(day, valid if arm == 'no_trend' else trend_valid, True, model == 'downside_overlap')
        if model == 'signal_blend':
            a = allocate(day, trend_valid, True)
            b = allocate(day, data_valid & overnight.loc[day].gt(0))
            original = cap((a+b)/2, day)
        else:
            original = allocate(day, trend_valid)
        if arm == 'no_trend':
            # Same contemporaneous target gross without directional selection.
            # Re-cap may only reduce gross; exact difference is disclosed.
            neutral_valid = data_valid & (mom.loc[day].notna() | overnight.loc[day].notna()) if model == 'signal_blend' else valid
            neutral = allocate(day, neutral_valid)
            if neutral.sum() > 0:
                neutral = cap((neutral * (original.sum() / neutral.sum())).clip(upper=.1875), day)
            return neutral
        if arm == 'reverse':
            return allocate(day, valid & signal.lt(0))
        return original

    step = 5 if model == 'intraday_reversal' else 20
    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    decisions, trace = [], []
    prior = pd.Series(0., index=symbols)
    for i, day in enumerate(adapter.sessions[:-1]):
        formation = i % step == 0
        if formation:
            current = target(day)
        elif model == 'between_risk':
            current = cap(prior, day)
        else:
            continue
        # A cut-only daily rule may issue several successive reductions; no
        # restoration until the next ordinary formation and no hidden buffer.
        changed = bool(np.max(np.abs(current-prior)) > 1e-12)
        if formation or changed:
            decisions.append(day)
        weights.loc[day] = current
        trace.append({'date': day, 'ordinary_formation': formation, 'risk_only_cut': not formation and changed, 'target_gross': float(current.sum())})
        prior = current.copy()
    result = bridge.assemble(request, weights.ffill().fillna(0.), pd.DatetimeIndex(decisions))
    result['details']['formation_trace'] = pd.DataFrame(trace)
    result['details']['receipt']['model'] = model
    result['details']['receipt']['arm'] = arm
    result['details']['receipt']['signal_clock'] = 'T close; next raw-open whole-session holding, not isolated overnight/intraday trading'
    return result
