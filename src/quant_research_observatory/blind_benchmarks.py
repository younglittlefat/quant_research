"""Read-only market references for blind accounts, on their actual sessions."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.core.evaluation import metrics


GROUPS = {
    'market': ['liquidity_base', 'pool_equal_weight', 'csi300_etf', 'nasdaq100_etf', 'sp500_etf', 'treasury_etf'],
    'live': ['aer255_live_base', 'live_aer_top1', 'live_aer228_gold_bond', 'live_t43_opening',
             'live_fire_i9a3', 'live_bank_income'],
}
LABELS = {
    'liquidity_base': '同池流动性基准', 'pool_equal_weight': '17 只 ETF 池等权（满仓）',
    'csi300_etf': '沪深 300 ETF (510300)', 'nasdaq100_etf': '纳指 100 ETF (513100)',
    'sp500_etf': '标普 500 ETF (513500)', 'treasury_etf': '5年国债 ETF (511010)',
    'aer255_live_base': '实盘当前 AER255（真实 Base）', 'live_aer_top1': '自适应 ETF Top1（实盘）',
    'live_aer228_gold_bond': 'AER228-05 金债轮动（实盘）', 'live_t43_opening': 'T43 跨资产趋势（实盘）',
    'live_fire_i9a3': '银行 FIRE I9A3（实盘）', 'live_bank_income': '银行等权每日信号（实盘）',
}
MARKET_CODES = {'csi300_etf': '510300.SH', 'sp500_etf': '513500.SH', 'nasdaq100_etf': '513100.SH'}
MANIFEST = Path(__file__).resolve().parents[2] / 'reports/blind-oracle-live-bases-20261210/manifest.json'


def verified_frame(path, digest, size):
    raw = path.read_bytes()
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError('归档账表与登记摘要不符')
    frame = pd.read_parquet(BytesIO(raw))
    frame.index = pd.to_datetime(frame.pop('trade_date')).dt.strftime('%Y-%m-%d')
    if frame.index.hasnans or not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError('归档账表日期无效')
    return frame


def ledger_returns(archive, entry):
    frame = verified_frame(archive / entry['path'], entry['daily_equity_sha256'], entry['bytes'])
    if (len(frame) != entry['sessions'] or (frame.index[0], frame.index[-1]) != (entry['start'], entry['end'])
            or not np.isfinite(frame.daily_return).all() or (frame.daily_return <= -1).any()):
        raise ValueError('归档账户与清单统计区间不符')
    return frame.daily_return


def live_nav(archive):
    accounts = json.loads(MANIFEST.read_bytes())['accounts']['aer255_live_base']
    continuous, = [entry for entry in accounts if entry['cohort'] == 'continuous']
    return (1. + ledger_returns(archive, continuous)).cumprod()


def live_series(candidate, archive, entries):
    best, best_rank = None, (False, 0)
    for entry in entries:
        if entry['start'] > candidate.index[-1] or entry['end'] < candidate.index[0]:
            continue
        try:
            returns = ledger_returns(archive, entry)
        except (OSError, ValueError, KeyError):
            continue
        levels = (1. + returns).cumprod()
        exact = levels.index.equals(candidate.index)
        if exact:
            line = dict(dates=levels.index.tolist(), nav=levels.tolist(), metrics=metrics(returns),
                        note='窗口起始独立账户，含首日实际损益。')
        else:
            line = overlay(levels, candidate, anchor=True)
        if line and (exact, len(line['dates'])) > best_rank:
            best_rank = (exact, len(line['dates']))
            best = dict(line, coverage_note=entry['coverage_note'],
                        provenance={k: entry[k] for k in ('source', 'run_id', 'trial_id', 'artifact_sha256',
                                                           'computation_id', 'daily_equity_sha256', 'bytes')})
    return best


@lru_cache(maxsize=1)
def frozen_market():
    from quant_research_blind_oracle.adapters.aer_etf import AERETF, UNIVERSE_CODES
    bars = AERETF().bars(UNIVERSE_CODES, '1900-01-01', '2100-01-01')
    prices = bars['price']
    halts = bars['halted'].copy()
    # Fund manager's counting-day suspension, cross-checked against the raw quote gap.
    # Source notice and resumption are recorded in the live-bases report.
    day, code = '2021-02-08', '159915.SZ'
    if day in prices.index and code in prices:
        if pd.notna(prices.at[day, code]):
            raise ValueError('停牌公告与冻结行情冲突')
        halts.at[day, code] = True
    return prices, halts


def pool_levels(prices, halts, days):
    window = prices.loc[days[0]:days[-1]]
    if not window.index.equals(days):
        return pd.Series(dtype=float)
    halted = halts.loc[days].to_numpy()
    values = window.to_numpy()
    last = np.full(len(prices.columns), np.nan)
    weights = np.zeros(len(last))
    levels = []
    level = 1.
    for quotes, suspended in zip(values, halted):
        quoted = np.isfinite(quotes) & (quotes > 0) & ~suspended
        held = weights > 0
        if (held & ~quoted & ~suspended).any() or (not levels and not quoted.any()):
            return pd.Series(dtype=float)
        marked = np.where(quoted, quotes, last)
        growth = np.ones(len(last))
        growth[held] = marked[held] / last[held]
        change = float(weights @ (growth - 1.))
        level *= 1. + change
        levels.append(level)
        weights *= growth / (1. + change)
        if quoted.any():
            weights[quoted] = (1. - weights[~quoted].sum()) / quoted.sum()
        last = marked
    return pd.Series(levels, index=days)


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
        if getattr(benchmarks, 'source', {}).get('status') == 'loading':
            benchmarks.refresh()
        reference = benchmarks.for_dates(candidate.index.tolist())
    except (OSError, ValueError):
        reference = {}
    ref = pd.DataFrame(reference.get('nav', []))
    if not ref.empty:
        ref = ref.set_index('date')
    try:
        prices, halts = frozen_market()
    except (OSError, KeyError, ValueError):
        prices, halts = pd.DataFrame(), pd.DataFrame()
    for key, code in MARKET_CODES.items():
        existing = key.removesuffix('_etf')
        if existing in ref:
            series[key] = overlay(ref[existing], candidate)
        if not series.get(key) and code in prices and not halts[code].get(candidate.index[0], False):
            series[key] = overlay(prices[code].mask(halts[code], prices[code].ffill()), candidate)
    if adapter == 'aer_etf' and not prices.empty:
        series['pool_equal_weight'] = overlay(pool_levels(prices, halts, candidate.index), candidate)
        if series['pool_equal_weight']:
            series['pool_equal_weight']['note'] = '冻结 ETF 池按收盘等权。自窗口首日收盘建仓，已证实停牌的持仓按前收估值。仅调有报价品种，费用按零计。'
    if 'treasury' in ref:
        series['treasury_etf'] = overlay(ref['treasury'], candidate)
    accounts = json.loads(MANIFEST.read_bytes())['accounts']
    for key in GROUPS['live']:
        series[key] = live_series(candidate, archive, accounts[key])
    return {key: value for key, value in series.items() if value is not None}
