"""Round 59 fixed macro ETF mechanisms; all information available at T close."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref

MODELS = ('relief_direction', 'range_consensus', 'return_skew', 'relative_strength', 'serial_persistence')


def prepare(request):
    cfg = request['config']
    path = verify_ref(cfg['bridge_ref'], request['workspace'])
    bridge = ModuleType('_r59_bridge_' + cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    symbols, model, arm = cfg['symbols'], cfg['model'], cfg['arm']
    require(model in MODELS, 'unknown model')
    require(arm in ('trend', 'no_trend', 'cash', 'reverse', 'simple'), 'unknown arm')

    def pivot(column):
        return adapter.quotes.pivot(index='trade_date', columns='ts_code', values=column)[symbols].sort_index()

    p = pivot('adjusted_close')
    r = p.pct_change(fill_method=None)
    amount = pivot('amount_cny')
    sig = r.rolling(63, min_periods=63).std() * np.sqrt(252)
    recent_return = p / p.shift(63) - 1
    relief = r.shift(21).rolling(63, min_periods=63).std() - r.rolling(21, min_periods=21).std()
    close, high, low = (pivot(c) for c in ('close', 'high', 'low'))
    spread = high - low
    location = ((2 * close - high - low) / spread.where(spread > 0)).where(spread > 0, 0.)
    location = location.where(close.notna() & high.notna() & low.notna())
    weighted_location = (location * amount).rolling(63, min_periods=63).sum() / amount.rolling(63, min_periods=63).sum()
    location_consensus = location.rolling(63, min_periods=63).median()
    skew = r.rolling(63, min_periods=63).skew()
    serial = r.rolling(63, min_periods=63).corr(r.shift(1))
    strength = recent_return.sub(recent_return.median(axis=1), axis=0)
    signals = {
        'relief_direction': relief,
        'range_consensus': weighted_location,
        'return_skew': skew,
        'relative_strength': strength,
        'serial_persistence': serial,
    }
    signal = signals[model]
    if model == 'relief_direction':
        selected = relief.gt(0) & recent_return.gt(0)
        simple = relief.gt(0)
    elif model == 'range_consensus':
        selected = weighted_location.gt(0) & location_consensus.gt(0)
        simple = weighted_location.gt(0)
    else:
        selected = signal.gt(0)
        simple = signal.gt(0)
    reversed_selection = signal.lt(0)

    def cov(day, chosen):
        history = r.loc[:day, chosen].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'risk window unavailable')
        return history.cov().to_numpy() * 252

    def risk_cap(weights, day):
        live = weights[weights > 0]
        if live.empty:
            return weights
        risk = np.sqrt(max(0., live.to_numpy() @ cov(day, live.index) @ live.to_numpy()))
        return weights * min(1., .045 / risk) if risk else weights * 0.

    def allocate(day, chosen):
        weights = pd.Series(0., index=symbols)
        chosen = chosen.index[chosen]
        if not len(chosen):
            return weights
        score = 1 / sig.loc[day, chosen]
        weights.loc[chosen] = .75 * (score / score.sum()).clip(upper=.25)
        return risk_cap(weights, day)

    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    dates, trace = [], []
    for i, day in enumerate(adapter.sessions[:-1]):
        if i % 20:
            continue
        valid = sig.loc[day].gt(0) & signal.loc[day].notna()
        if model == 'relief_direction':
            valid &= recent_return.loc[day].notna() & relief.loc[day].notna()
        if model == 'range_consensus':
            valid &= location_consensus.loc[day].notna()
        chosen = valid & (reversed_selection.loc[day] if arm == 'reverse' else simple.loc[day] if arm == 'simple' else selected.loc[day])
        weight = allocate(day, chosen)
        if arm == 'cash':
            weight *= 0
        if arm == 'no_trend':
            neutral = allocate(day, valid)
            weight = risk_cap((neutral * weight.sum() / neutral.sum()).clip(upper=.1875), day) if neutral.sum() > 0 else neutral
        weights.loc[day] = weight
        dates.append(day)
        trace.append({'date': day, 'target_gross': float(weight.sum()), 'selected_assets': int((weight > 0).sum()), 'valid_assets': int(valid.sum()), 'signal': signal.loc[day].to_dict()})
    result = bridge.assemble(request, weights.ffill().fillna(0.), pd.DatetimeIndex(dates))
    result['details']['formation_trace'] = pd.DataFrame(trace)
    result['details']['implementation'] = {'version': 2, 'signal_start': str(adapter.sessions[0].date()), 'required_instruments': [], 'participation': {}}
    for key, value in {'model': model, 'arm': arm, 'signal_clock': 'T close to next raw open; no Base warm-up', 'optional_assets_reason': 'Each rule conditionally selects among seven optional macro ETF carriers; no one instrument is required for the hypothesis.'}.items():
        result['details']['receipt'][key] = value
    return result
