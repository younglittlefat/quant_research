"""Frozen cross-asset absolute trend hypothesis; no fitting or parameter scan."""
from types import ModuleType

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref


def prepare(request):
    path = verify_ref(request['config']['bridge_ref'], request['workspace'])
    bridge = ModuleType('_trend_bridge_'+request['config']['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    cfg = request['config']
    symbols = cfg['symbols']
    require(set(symbols) <= set(adapter.assets), 'research universe leaves admitted scope')
    prices = adapter.quotes.pivot(index='trade_date', columns='ts_code', values='adjusted_close')[symbols].sort_index()
    returns = prices.pct_change(fill_method=None)
    momentum = prices/prices.shift(252)-1
    volatility = returns.rolling(63, min_periods=63).std()*np.sqrt(252)
    # Every twentieth actual session is a known formation date; no future
    # month-end calendar or future membership is used to choose formations.
    decisions = adapter.sessions[:-1:20]
    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    for day in decisions:
        target = pd.Series(0., index=symbols)
        valid = momentum.loc[day].notna() & volatility.loc[day].gt(0)
        if cfg['arm'] == 'trend':
            valid &= momentum.loc[day].gt(0)
        elif cfg['arm'] == 'cash':
            valid[:] = False
        else:
            require(cfg['arm'] == 'no_trend', 'unknown frozen control')
        eligible = valid.index[valid]
        if len(eligible):
            inverse = 1/volatility.loc[day, eligible]
            raw = inverse/inverse.sum()
            # Fixed concentration and gross caps apply before the same ex ante
            # risk target for candidate and mechanism-removal control.
            raw = raw.clip(upper=.25)*.75
            history = returns.loc[:day, eligible].tail(63)
            require(history.notna().all().all(), 'risk estimate lacks admitted observations')
            covariance = history.cov().to_numpy()*252
            risk = float(np.sqrt(max(0., raw.to_numpy()@covariance@raw.to_numpy())))
            target.loc[eligible] = raw*min(1., .045/risk) if risk else 0.
        weights.loc[day] = target
    weights = weights.ffill().fillna(0.)
    result = bridge.assemble(request, weights, decisions)
    result['details']['receipt']['signal_clock'] = 'T-close 23:59; 252-session trend; 63-session risk; next raw-open'
    result['details']['receipt']['arm'] = cfg['arm']
    return result
