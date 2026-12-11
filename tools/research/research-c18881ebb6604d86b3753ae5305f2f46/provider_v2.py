"""Frozen round 61 macro ETF mechanisms, T-close inputs and whole-account holdings."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref

MODELS = ('coloss_budget', 'path_jackknife', 'liquidity_recovery', 'gap_risk', 'close_vwap')


def features(price, raw_open, raw_close, amount, volume):
    r = price.pct_change(fill_method=None)
    adjusted_open = raw_open * price / raw_close
    gap = np.log(adjusted_open / price.shift(1))
    intraday = np.log(raw_close / raw_open)
    largest_gain = r.rolling(63, min_periods=63).max().clip(lower=0)
    abs_sum = r.abs().rolling(63, min_periods=63).sum()
    jackknife_den = abs_sum - largest_gain
    gap_sum = gap.pow(2).rolling(63, min_periods=63).sum()
    intraday_sum = intraday.pow(2).rolling(63, min_periods=63).sum()
    illiquidity = r.abs() / amount
    return {
        'returns': r,
        'vol': r.rolling(63, min_periods=63).std() * np.sqrt(252),
        'jackknife': (r.rolling(63, min_periods=63).sum() - largest_gain) / jackknife_den.where(jackknife_den > 0),
        'liquidity': illiquidity.shift(21).rolling(63, min_periods=63).mean() - illiquidity.rolling(21, min_periods=21).mean(),
        'simple_liquidity': r.abs().shift(21).rolling(63, min_periods=63).mean() - r.abs().rolling(21, min_periods=21).mean(),
        'gap_share': gap_sum / (gap_sum + intraday_sum).where(gap_sum + intraday_sum > 0),
        'close_vwap': np.log(raw_close / (amount / volume)).rolling(63, min_periods=63).mean(),
    }


def coloss_score(history):
    negative = history.lt(0).astype(float)
    joint = negative.T.dot(negative) / len(history)
    return joint.where(~np.eye(len(joint), dtype=bool)).mean(axis=1)


def prepare(request):
    cfg = request['config']
    bridge_path = verify_ref(cfg['bridge_ref'], request['workspace'])
    bridge = ModuleType('_r61_bridge_' + cfg['bridge_ref']['sha256'])
    exec(compile(bridge_path.read_bytes(), str(bridge_path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    symbols, model, arm = cfg['symbols'], cfg['model'], cfg['arm']
    require(model in MODELS and arm in ('trend', 'no_trend', 'cash', 'reverse', 'simple'), 'unknown definition')

    def pivot(column):
        return adapter.quotes.pivot(index='trade_date', columns='ts_code', values=column)[symbols].sort_index()

    f = features(pivot('adjusted_close'), pivot('open'), pivot('close'), pivot('amount_cny'), pivot('volume_shares'))
    r, vol = f['returns'], f['vol']
    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    dates, trace = [], []

    def risk_cap(w, day):
        live = w[w > 0]
        if live.empty:
            return w
        hist = r.loc[:day, live.index].tail(63)
        require(len(hist) == 63 and hist.notna().all().all(), 'risk window unavailable')
        risk = np.sqrt(max(0., live.to_numpy() @ (hist.cov().to_numpy() * 252) @ live.to_numpy()))
        return w * min(1., .045 / risk) if risk else w * 0.

    def allocate(day, chosen, score):
        w = pd.Series(0., index=symbols)
        names = chosen.index[chosen]
        if not len(names):
            return w
        factor = score.loc[names]
        require(factor.notna().all() and (factor > 0).all(), 'allocation unavailable')
        w.loc[names] = .75 * (factor / factor.sum()).clip(upper=.25)
        return risk_cap(w, day)

    for i, day in enumerate(adapter.sessions[:-1]):
        if i % 20:
            continue
        valid = vol.loc[day].gt(0)
        history = r.loc[:day, symbols].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'full return history unavailable')
        score = 1 / vol.loc[day]
        if model == 'coloss_budget':
            corr = history.corr().abs().where(~np.eye(len(symbols), dtype=bool)).mean(axis=1)
            selected = valid & corr.lt(corr.loc[valid].median())
            signal = coloss_score(history)
            score = score / (1 + signal)
            reverse = valid & corr.gt(corr.loc[valid].median())
            simple = selected
        elif model == 'path_jackknife':
            value = f['jackknife'].loc[day]
            valid &= value.notna()
            signal = value - value.loc[valid].median()
            selected, reverse, simple = valid & signal.gt(0), valid & signal.lt(0), valid & signal.gt(0)
        elif model == 'liquidity_recovery':
            signal = f['liquidity'].loc[day]
            valid &= signal.notna() & f['simple_liquidity'].loc[day].notna()
            selected, reverse = valid & signal.gt(0), valid & signal.lt(0)
            simple = valid & f['simple_liquidity'].loc[day].gt(0)
        elif model == 'gap_risk':
            value = f['gap_share'].loc[day]
            valid &= value.notna()
            signal = value - value.loc[valid].median()
            selected, reverse, simple = valid & signal.lt(0), valid & signal.gt(0), valid
        else:
            signal = f['close_vwap'].loc[day]
            valid &= signal.notna()
            selected, reverse, simple = valid & signal.gt(0), valid & signal.lt(0), valid
        chosen = reverse if arm == 'reverse' else simple if arm == 'simple' else selected
        w = allocate(day, chosen, score)
        if arm == 'cash':
            w *= 0
        elif arm == 'no_trend':
            neutral = allocate(day, valid, score)
            w = risk_cap((neutral * w.sum() / neutral.sum()).clip(upper=.1875), day) if neutral.sum() > 0 else neutral
        weights.loc[day] = w
        dates.append(day)
        trace.append({'date': day, 'target_gross': float(w.sum()), 'selected_assets': int((w > 0).sum()),
                      'valid_assets': int(valid.sum()), 'signal': signal.to_dict(), 'weights': w.to_dict()})
    result = bridge.assemble(request, weights.ffill().fillna(0.), pd.DatetimeIndex(dates))
    result['details']['formation_trace'] = pd.DataFrame(trace)
    result['details']['implementation'] = {'version': 2, 'signal_start': str(adapter.sessions[0].date()),
        'required_instruments': [], 'participation': {}}
    metadata = {'model': model, 'arm': arm, 'signal_clock': 'T close to next raw open',
        'optional_assets_reason': 'All seven carriers are conditional choices; no single asset or mandatory fixed leg is required by these hypotheses.'}
    for key, value in metadata.items():
        result['details']['receipt'][key] = value
    return result
