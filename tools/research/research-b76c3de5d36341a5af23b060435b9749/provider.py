"""Five preregistered structural variants of the admitted macro trend parent."""
from types import ModuleType
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref


def prepare(request):
    cfg = request['config']
    path = verify_ref(cfg['bridge_ref'], request['workspace'])
    bridge = ModuleType('_round8_trend_bridge_' + cfg['bridge_ref']['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), bridge.__dict__)
    adapter = bridge.TrendAccount(request)
    symbols, model, arm = cfg['symbols'], cfg['model'], cfg['arm']
    require(set(symbols) <= set(adapter.assets), 'candidate leaves admitted assets')
    require(model in ('tail_budget', 'ulcer_budget', 'liquidity_budget', 'breadth_budget', 'turnover_band'), 'unknown mechanism')
    require(arm in ('trend', 'no_trend', 'cash'), 'unknown arm')
    prices = adapter.quotes.pivot(index='trade_date', columns='ts_code', values='adjusted_close')[symbols].sort_index()
    returns = prices.pct_change(fill_method=None)
    momentum = prices / prices.shift(252) - 1
    sigma = returns.rolling(63, min_periods=63).std() * np.sqrt(252)
    tail = returns.rolling(63, min_periods=63).apply(lambda x: max(0., -np.sort(x)[:7].mean()), raw=True)
    ulcer = prices.rolling(63, min_periods=63).apply(lambda x: np.sqrt(np.mean((x / np.maximum.accumulate(x) - 1) ** 2)), raw=True)
    amount = adapter.quotes.pivot(index='trade_date', columns='ts_code', values='amount_cny')[symbols].sort_index()
    liquidity = amount.rolling(63, min_periods=63).median()

    def cap(weights, day):
        live = weights[weights > 0]
        if live.empty:
            return weights
        history = returns.loc[:day, live.index].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'risk history incomplete')
        cov = history.cov().to_numpy() * 252
        vol = float(np.sqrt(max(0., live.to_numpy() @ cov @ live.to_numpy())))
        return weights * min(1., .045 / vol) if vol else weights * 0.

    weights = pd.DataFrame(np.nan, index=adapter.sessions, columns=symbols)
    previous = pd.Series(0., index=symbols)
    decisions = []
    traces = []
    for day in adapter.sessions[:-1:20]:
        valid = momentum.loc[day].notna() & sigma.loc[day].gt(0)
        if arm == 'trend':
            valid &= momentum.loc[day].gt(0)
        elif arm == 'cash':
            valid[:] = False
        if model == 'tail_budget':
            valid &= tail.loc[day].gt(0)
        elif model == 'ulcer_budget':
            valid &= ulcer.loc[day].gt(0)
        elif model == 'liquidity_budget':
            valid &= liquidity.loc[day].gt(0)
        eligible = valid.index[valid]
        desired = pd.Series(0., index=symbols)
        if len(eligible):
            score = 1 / sigma.loc[day, eligible]
            if model == 'tail_budget':
                score = 1 / tail.loc[day, eligible]
            elif model == 'ulcer_budget':
                score = 1 / ulcer.loc[day, eligible]
            elif model == 'liquidity_budget':
                score = score * np.sqrt(liquidity.loc[day, eligible])
            desired.loc[eligible] = .75 * (score / score.sum()).clip(upper=.25)
            desired = cap(desired, day)
            if model == 'breadth_budget':
                desired *= len(eligible) / len(symbols)
        current = desired
        skipped = False
        l1 = float((desired - previous).abs().sum())
        if model == 'turnover_band':
            safe_previous = previous.where(valid, 0.)
            safe_previous = cap(safe_previous, day)
            l1 = float((desired - safe_previous).abs().sum())
            if l1 < .05:
                current = safe_previous
                skipped = bool(np.array_equal(current.to_numpy(), previous.to_numpy()))
        if not skipped:
            decisions.append(day)
        weights.loc[day] = current
        traces.append({'formation_date': day, 'eligible_count': len(eligible), 'gross_target': float(current.sum()),
                       'l1_to_safe_prior_target': l1, 'rebalance_skipped': skipped})
        previous = current.copy()
    result = bridge.assemble(request, weights.ffill().fillna(0.), pd.DatetimeIndex(decisions))
    result['details']['receipt']['model'] = model
    result['details']['receipt']['arm'] = arm
    result['details']['formation_trace'] = pd.DataFrame(traces)
    return result
