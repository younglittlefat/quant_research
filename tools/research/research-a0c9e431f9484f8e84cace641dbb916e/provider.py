"""Round 60 fixed macro ETF mechanisms; information is available only after T close."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref

MODELS = ('relief_downside', 'strength_diversity', 'breadth_gate', 'low_correlation', 'path_efficiency')


def prepare(request):
    cfg = request['config']
    path = verify_ref(cfg['bridge_ref'], request['workspace'])
    bridge = ModuleType('_r60_bridge_' + cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    symbols, model, arm = cfg['symbols'], cfg['model'], cfg['arm']
    require(model in MODELS, 'unknown model')
    require(arm in ('trend', 'no_trend', 'cash', 'reverse', 'simple'), 'unknown arm')

    def pivot(column):
        return adapter.quotes.pivot(index='trade_date', columns='ts_code', values=column)[symbols].sort_index()

    p = pivot('adjusted_close')
    r = p.pct_change(fill_method=None)
    vol = r.rolling(63, min_periods=63).std() * np.sqrt(252)
    ret63 = p / p.shift(63) - 1
    relief = r.shift(21).rolling(63, min_periods=63).std() - r.rolling(21, min_periods=21).std()
    downside = np.sqrt(r.clip(upper=0).pow(2).rolling(63, min_periods=63).mean() * 252)
    path = r.rolling(63, min_periods=63).sum() / r.abs().rolling(63, min_periods=63).sum()
    strength = ret63.sub(ret63.median(axis=1), axis=0)
    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    dates, trace = [], []

    def correlation(day):
        history = r.loc[:day, symbols].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'correlation window unavailable')
        return history.corr()

    def risk_cap(w, day):
        live = w[w > 0]
        if live.empty:
            return w
        hist = r.loc[:day, live.index].tail(63)
        require(len(hist) == 63 and hist.notna().all().all(), 'risk window unavailable')
        cov = hist.cov().to_numpy() * 252
        risk = np.sqrt(max(0., live.to_numpy() @ cov @ live.to_numpy()))
        return w * min(1., .045 / risk) if risk else w * 0.

    def allocate(day, chosen, score):
        w = pd.Series(0., index=symbols)
        names = chosen.index[chosen]
        if not len(names):
            return w
        factor = score.loc[names]
        require(factor.notna().all() and (factor > 0).all(), 'allocation score unavailable')
        w.loc[names] = .75 * (factor / factor.sum()).clip(upper=.25)
        return risk_cap(w, day)

    for i, day in enumerate(adapter.sessions[:-1]):
        if i % 20:
            continue
        valid = vol.loc[day].gt(0) & ret63.loc[day].notna()
        corr = correlation(day)
        corr_score = corr.abs().where(~np.eye(len(symbols), dtype=bool)).mean(axis=1)
        if model == 'relief_downside':
            valid &= relief.loc[day].notna() & downside.loc[day].gt(0)
            selected = valid & relief.loc[day].gt(0) & ret63.loc[day].gt(0)
            simple = valid & relief.loc[day].gt(0) & ret63.loc[day].gt(0)
            reverse = valid & relief.loc[day].gt(0) & ret63.loc[day].lt(0)
            score = 1 / downside.loc[day]
            signal = relief.loc[day]
        elif model == 'strength_diversity':
            selected = valid & strength.loc[day].gt(0)
            simple = selected
            reverse = valid & strength.loc[day].lt(0)
            score = 1 / (vol.loc[day] * (1 + corr.clip(lower=0).where(~np.eye(len(symbols), dtype=bool)).mean(axis=1)))
            signal = strength.loc[day]
        elif model == 'breadth_gate':
            breadth = int((ret63.loc[day] > 0).sum())
            selected = valid & (breadth >= 4)
            simple = valid
            reverse = valid & (breadth < 4)
            score = 1 / vol.loc[day]
            signal = ret63.loc[day]
        elif model == 'low_correlation':
            selected = valid & corr_score.lt(corr_score.loc[valid].median())
            simple = selected
            reverse = valid & corr_score.gt(corr_score.loc[valid].median())
            score = 1 / vol.loc[day]
            signal = corr_score
        else:
            signal = path.loc[day].sub(path.loc[day].median())
            valid &= path.loc[day].notna()
            selected = valid & signal.gt(0)
            simple = selected
            reverse = valid & signal.lt(0)
            score = 1 / vol.loc[day]
        chosen = reverse if arm == 'reverse' else simple if arm == 'simple' else selected
        w = allocate(day, chosen, score)
        if arm == 'cash':
            w *= 0
        if arm == 'no_trend':
            neutral = allocate(day, valid, score)
            w = risk_cap((neutral * w.sum() / neutral.sum()).clip(upper=.1875), day) if neutral.sum() > 0 else neutral
        weights.loc[day] = w
        dates.append(day)
        trace.append({'date': day, 'target_gross': float(w.sum()), 'selected_assets': int((w > 0).sum()),
                      'valid_assets': int(valid.sum()), 'signal': signal.to_dict()})
    result = bridge.assemble(request, weights.ffill().fillna(0.), pd.DatetimeIndex(dates))
    result['details']['formation_trace'] = pd.DataFrame(trace)
    result['details']['implementation'] = {'version': 2, 'signal_start': str(adapter.sessions[0].date()),
                                           'required_instruments': [], 'participation': {}}
    for key, value in {'model': model, 'arm': arm, 'signal_clock': 'T close to next raw open',
                       'optional_assets_reason': 'All seven macro ETF carriers are optional; the rule selects a conditional subset or a whole-pool regime.'}.items():
        result['details']['receipt'][key] = value
    return result