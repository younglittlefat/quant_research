"""I77-D01 executable reconstruction with an explicit independent Base shadow.

The router estimates five-basis-point costs in every execution scenario. The
account engine applies actual fees and the next-session execution clock.
"""
import numpy as np
import pandas as pd

from .model import Calculation, require
from .preparation import aer_panels


ROUTING_CODES = ('510300.SH', '511010.SH', '511260.SH', '511880.SH')
HISTORY_START = '2017-08-24'
ROUTING_COST_BPS = 5.0


def _ordered(frame, date_column):
    result = frame.copy()
    result[date_column] = pd.to_datetime(result[date_column].astype(str))
    result = result.set_index(date_column)
    require(result.index.is_unique and result.index.is_monotonic_increasing,
            'cost-router dates must be unique and ordered')
    return result


def _zscore(series, window=252):
    mean = series.rolling(window, min_periods=max(20, window // 5)).mean()
    sigma = series.rolling(window, min_periods=max(20, window // 5)).std(ddof=0)
    return ((series - mean) / sigma.replace(0., np.nan)).replace([np.inf, -np.inf], np.nan)


def lifecycle(close, shibor, margin, hsgt, yields):
    """Original rolling state formulas on fixed real market-history sessions."""
    raw_close = close.loc[HISTORY_START:, list(ROUTING_CODES)]
    close = raw_close.ffill()
    require(len(close) > 0 and close.index.is_unique and close.index.is_monotonic_increasing,
            'cost-router market history must be unique and ordered')
    shibor, margin, hsgt, yields = (
        frame.reindex(close.index).ffill() for frame in (shibor, margin, hsgt, yields))
    returns = close.pct_change(fill_method=None).fillna(0.)
    ret21 = close.pct_change(21, fill_method=None)
    shibor_on, shibor_1m = shibor.rate_on, shibor.rate_1m
    margin_stress = _zscore(-margin.rzye.diff(20)) + _zscore(margin.rqye.diff(20))
    north20 = hsgt.north_money.rolling(20, min_periods=10).sum()
    north_stress = _zscore(-north20)
    basis = (_zscore(shibor_1m - yields.yield_1y) + _zscore(shibor_1m.diff(5))
             + _zscore(shibor.rate_3m - shibor_on))
    funding = (_zscore(shibor_1m.diff(5), 126) + _zscore(shibor_on.diff(5), 126)
               + _zscore(basis, 126))
    flow = _zscore(margin_stress) + _zscore(north_stress)
    volatility = returns['510300.SH'].rolling(20, min_periods=10).std(ddof=0) * np.sqrt(252.)
    weakness = _zscore(-ret21['510300.SH']) + _zscore(volatility)
    relief = (_zscore(-shibor_1m.diff(10), 126) + _zscore(margin.rzye.diff(10), 126)
              + _zscore(hsgt.north_money.rolling(5, min_periods=3).sum(), 126))
    score = funding + flow + weakness - relief
    high = score.gt(score.rolling(252, min_periods=63).quantile(.78)).fillna(False)
    relief_high = relief.gt(relief.rolling(126, min_periods=40).quantile(.70)).fillna(False)
    momentum = (.5 * raw_close.pct_change(21, fill_method=None)
                + raw_close.pct_change(63, fill_method=None)
                + .5 * raw_close.pct_change(126, fill_method=None))
    # The score gap is independent of tie order. With fewer than two valid
    # scores, the legacy top-two branch gives a zero gap after fillna.
    valid = momentum.notna().sum(axis=1)
    ranked = np.sort(np.where(np.isnan(momentum), -np.inf, momentum), axis=1)
    difference = np.zeros(len(close))
    np.subtract(ranked[:, -1], ranked[:, -2], out=difference, where=valid.ge(2).to_numpy())
    gap = pd.Series(difference, index=close.index)
    return pd.DataFrame({
        'lifecycle_score': score, 'lifecycle_z252': _zscore(score.fillna(0.)),
        'lifecycle_high': high, 'liquidity_relief_high': relief_high,
        'd04_action': high | relief_high, 'equity_return': returns['510300.SH'],
        'score_gap': gap, 'cost_edge_5bps': gap - .003,
    })


def admission(states, shadow_return):
    """Reset shadow-dependent statistics at this cohort's independent start."""
    require(states.index.equals(shadow_return.index) and np.isfinite(shadow_return).all(),
            'cost-router shadow returns must cover the exact cohort')
    loss = (shadow_return - states.equity_return).clip(upper=0.)
    severity = states.lifecycle_z252 + _zscore((-loss).fillna(0.))
    rank = severity.fillna(0.).rolling(252, min_periods=63).rank(pct=True).fillna(0.)
    desired = (.10 + .40 * rank).clip(0., .50).where(states.d04_action, 0.)
    edge = states.cost_edge_5bps.fillna(0.) + .25 * states.score_gap.fillna(0.)
    gate = edge.gt(2. * ROUTING_COST_BPS / 10000.)
    decreasing = desired.lt(desired.shift().fillna(0.))
    accepted = desired.where(gate | decreasing, 0.)
    return pd.DataFrame({'active_loss': loss, 'severity': severity, 'edge_rank252': rank,
                         'desired_weight': desired, 'routing_edge': edge,
                         'admitted_by_cost': gate, 'decreasing_desired_weight': decreasing,
                         'overlay_weight': accepted})


def prepare(values, *, execution_codes, window, cohort):
    """Align retained market history and a frozen normal-cost shadow account."""
    result = aer_panels(values, execution_codes=execution_codes, window=window)
    base = result['base']
    require({'510300.SH', '511010.SH'} <= set(base.columns), 'cost-router execution carriers missing')
    contract = values['shadow_contract']
    require(contract.get('schema') == 'aer_cost_router_shadow_v1'
            and contract.get('cohort') == cohort and contract.get('window') == window
            and contract.get('cost_bps') == 5. and contract.get('execution_lag') == 1
            and contract.get('initial_positions') == {},
            'cost-router shadow must be this cohort independent normal Base account')
    shadow = _ordered(values['shadow'], 'trade_date')
    require(shadow.index.equals(base.index), 'cost-router shadow calendar differs from cohort')
    available = pd.DatetimeIndex(pd.to_datetime(shadow.available_at))
    cutoff = base.index.tz_localize('Asia/Shanghai') + pd.Timedelta(hours=23, minutes=59)
    require(available.tz is not None and (available <= cutoff).all()
            and available.tz_convert('Asia/Shanghai').normalize().tz_localize(None).equals(base.index),
            'cost-router shadow valuation is unavailable at the signal cutoff')
    close = _ordered(values['router_close'], 'trade_date')
    sources = [_ordered(values[key], 'trade_date') for key in ('shibor', 'margin', 'hsgt', 'yields')]
    states = lifecycle(close, *sources)
    require(base.index.isin(states.index).all(), 'cost-router market history omits cohort sessions')
    states = states.loc[base.index].copy()
    diagnostics = admission(states, pd.to_numeric(shadow.daily_return))
    result['router_states'] = states.join(diagnostics)
    return result


def _result(values, weight_column):
    base, states = values['base'], values['router_states']
    weight = states[weight_column]
    target = base.mul(1. - weight, axis=0)
    equity = weight.where(states.liquidity_relief_high, 0.)
    target['510300.SH'] += equity
    target['511010.SH'] += weight - equity
    receipt = states.rename_axis('formation_date').reset_index()
    receipt['alternative_symbol'] = np.where(states.liquidity_relief_high, '510300.SH', '511010.SH')
    receipt['routing_cost_bps'] = ROUTING_COST_BPS
    declaration = {'version': 2, 'signal_start': str(base.index[0].date()),
                   'required_instruments': [], 'participation': {}}
    return Calculation({'information': target}, base.index,
                       {'information': receipt}, declaration,
                       {'identity': 'executable_cost_router_independent_native_base_shadow',
                        'execution': 'signal cutoff valuation then next trading session',
                        'routing_cost_bps': ROUTING_COST_BPS})


def cost_admitted(values):
    """D01's original cost gate and declining-desired-weight bypass."""
    return _result(values, 'overlay_weight')


def unfiltered_parent(values):
    """Same independent Base and lifecycle, with the D01 admission gate removed."""
    return _result(values, 'desired_weight')


def fixed_sleeve_reference(values):
    """Ex-ante 75% true Base, 12.5% equity ETF and 12.5% Treasury ETF."""
    base = values['base']
    target = base * .75
    target['510300.SH'] += .125
    target['511010.SH'] += .125
    receipt = pd.DataFrame({'formation_date': base.index, 'fixed_overlay_weight': .25})
    return Calculation({'information': target}, base.index, {'information': receipt},
                       {'version': 2, 'signal_start': str(base.index[0].date()),
                        'required_instruments': [], 'participation': {}},
                       {'identity': 'fixed_75_native_base_12_5_equity_12_5_treasury',
                        'execution': 'next trading session; no state or realized-risk matching'})
