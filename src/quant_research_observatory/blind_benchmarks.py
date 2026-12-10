"""Read-only market references for blind accounts, on their actual sessions."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO

import numpy as np
import pandas as pd

from quant_research.core.evaluation import metrics


LABELS = {
    'liquidity_base': '同池流动性基准',
    'aer255_live_base': '实盘当前 AER255（真实 Base）',
    'pool_equal_weight': '17 只 ETF 池等权（满仓）',
    'csi300_etf': '沪深 300 ETF（510300 满仓）',
    'sp500_etf': '标普 500 ETF（513500 满仓）',
    'nasdaq100_etf': '纳指 100 ETF（513100 满仓）',
}
MARKET_CODES = {'csi300_etf': '510300.SH', 'sp500_etf': '513500.SH', 'nasdaq100_etf': '513100.SH'}
LIVE_ACCOUNT = '4634dabcca9208ecbc0f19ff356f2c96d0531715123e56b68ae722e9e3d54a8b'
LIVE_SHA = 'bc89c568caff7f4842983896305be740e45355c635901b00192bc7ddf63dfa0b'


def verified_frame(path, digest, size):
    raw = path.read_bytes()
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError('归档账表与登记摘要不符')
    frame = pd.read_parquet(BytesIO(raw))
    frame.index = pd.to_datetime(frame.pop('trade_date')).dt.strftime('%Y-%m-%d')
    if frame.index.hasnans or not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError('归档账表日期无效')
    return frame


@lru_cache(maxsize=2)
def live_nav(archive):
    path = archive / 'quant_research/research/research-aer-core-offense-20261118/accounts/accounts'
    frame = verified_frame(path / LIVE_ACCOUNT / 'daily_equity.parquet', LIVE_SHA, 104800)
    return (1. + frame.daily_return).cumprod()


@lru_cache(maxsize=1)
def frozen_market():
    from quant_research_blind_oracle.adapters.aer_etf import AERETF, UNIVERSE_CODES
    bars = AERETF().bars(UNIVERSE_CODES, '1900-01-01', '2100-01-01')
    prices = bars['price']
    # Mark outstanding units at the last published adjusted close. Rebalance only
    # quoted funds at that close, leaving unquoted holdings at their drifted weight.
    marked = prices.ffill()
    returns = marked.pct_change(fill_method=None).fillna(0.).to_numpy()
    quoted = prices.notna().to_numpy()
    weights = np.zeros(len(prices.columns))
    pool = []
    for daily, available in zip(returns, quoted):
        change = float(weights @ daily)
        pool.append(change)
        weights *= (1. + daily) / (1. + change)
        if available.any():
            weights[available] = (1. - weights[~available].sum()) / available.sum()
    # Individual buy-and-hold references carry a prior quote only on evidenced halts.
    return (prices.mask(bars['halted'], marked), bars['halted'],
            pd.Series(1. + np.array(pool), index=prices.index).cumprod())


def overlay(levels, candidate, *, anchor=False):
    """Only endpoint truncation is permitted. Never bridge an interior missing session."""
    days = candidate.index
    if levels.empty:
        return None
    dates = days[(days >= levels.index[0]) & (days <= levels.index[-1])] if anchor else days
    observed = levels.loc[dates[0]:dates[-1]] if len(dates) else levels.iloc[:0]
    if (len(dates) < 2 or not observed.index.equals(dates) or not np.isfinite(observed).all()
            or (observed <= 0).any()):
        return None
    relative = observed / observed.iloc[0]
    nav = relative * (candidate.loc[dates[0]] if anchor else 1.)
    changes = relative.pct_change(fill_method=None).fillna(0.)
    result = dict(dates=dates.tolist(), nav=nav.tolist(), metrics=metrics(changes))
    if anchor:
        result['note'] = f'{dates[0]} 至 {dates[-1]} 为重叠区间，首日对齐候选当日净值。收益与风险按重叠区间收盘计算。'
        paired = candidate.loc[dates].pct_change(fill_method=None).fillna(0.)
        result['candidate_metrics'] = metrics(paired)
    return result


def market_series(adapter, candidate, archive, benchmarks):
    series = {}
    try:
        reference = benchmarks.for_dates(candidate.index.tolist())
    except (OSError, ValueError):
        reference = {}
    ref = pd.DataFrame(reference.get('nav', []))
    if not ref.empty:
        ref = ref.set_index('date')
    try:
        prices, halts, pool = frozen_market()
    except (OSError, KeyError, ValueError):
        prices, halts, pool = pd.DataFrame(), pd.DataFrame(), pd.Series(dtype=float)
    for key, code in MARKET_CODES.items():
        existing = key.removesuffix('_etf')
        if existing in ref:
            series[key] = overlay(ref[existing], candidate)
        if not series.get(key) and code in prices and not halts[code].get(candidate.index[0], False):
            series[key] = overlay(prices[code], candidate)
    if adapter == 'aer_etf':
        series['pool_equal_weight'] = overlay(pool, candidate)
        if series['pool_equal_weight']:
            series['pool_equal_weight']['note'] = '冻结 ETF 池按收盘等权。未上市不纳入，缺报价的持仓沿用最近复权收盘估值，当日仅调有报价品种；未计费用。'
        try:
            series['aer255_live_base'] = overlay(live_nav(archive), candidate, anchor=True)
        except (OSError, ValueError):
            pass
    return {key: value for key, value in series.items() if value is not None}
