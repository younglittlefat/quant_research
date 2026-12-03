"""Trend selection from pooled and time-weighted ETF transaction prices."""

from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, calculate_trend_targets, _source_panels,
)


def _traded_price_levels(view, day):
    raw, volume = _source_panels(view, 'raw_close', 'volume_shares')
    frames = {'prices': view['prices'].loc[:day, list(SYMBOLS)].tail(63),
              'raw_close': raw.loc[:day, list(SYMBOLS)].tail(63),
              'amount': view['amount'].loc[:day, list(SYMBOLS)].tail(63),
              'volume_shares': volume.loc[:day, list(SYMBOLS)].tail(63),
              'observed': view['observed'].loc[:day, list(SYMBOLS)].tail(63)}
    sigma = view['sigma'].loc[day, list(SYMBOLS)]
    empty = pd.Series(np.nan, index=SYMBOLS)
    if len(frames['prices']) != 63 or frames['prices'].index[-1] != day:
        return pd.Series(False, index=SYMBOLS), empty, empty, empty
    ready = (frames['observed'].eq(True).all() &
             np.isfinite(sigma) & sigma.gt(0))
    for name in ('prices', 'raw_close', 'amount', 'volume_shares'):
        x = frames[name]
        ready &= np.isfinite(x).all() & x.gt(0).all()
    f = frames['prices'] / frames['raw_close']
    q = frames['volume_shares'] / f
    u = (frames['amount'] / frames['volume_shares']) * f
    pooled = frames['amount'].sum() / q.sum()
    equal = u.mean()
    closing = frames['prices'].mean()
    ready &= (np.isfinite(f).all() & f.gt(0).all() &
              np.isfinite(q).all() & q.gt(0).all() &
              np.isfinite(u).all() & u.gt(0).all() &
              np.isfinite(pooled) & pooled.gt(0) &
              np.isfinite(equal) & equal.gt(0) &
              np.isfinite(closing) & closing.gt(0))
    return ready, pooled.where(ready), equal.where(ready), closing.where(ready)


def _fraction(number):
    return Fraction.from_float(float(number))


def _exact_pooled(view, day, code):
    p = view['prices'].loc[:day, code].tail(63)
    c = view['raw_close'].loc[:day, code].tail(63)
    a = view['amount'].loc[:day, code].tail(63)
    v = view['volume_shares'].loc[:day, code].tail(63)
    denominator = sum((_fraction(q) * _fraction(raw) / _fraction(adj)
                       for q, raw, adj in zip(v, c, p)), Fraction(0))
    numerator = sum((_fraction(x) for x in a), Fraction(0))
    return _fraction(p.iloc[-1]) * denominator > numerator


def _exact_daily_equal(view, day, code):
    p = view['prices'].loc[:day, code].tail(63)
    c = view['raw_close'].loc[:day, code].tail(63)
    a = view['amount'].loc[:day, code].tail(63)
    v = view['volume_shares'].loc[:day, code].tail(63)
    total = sum((_fraction(cash) * _fraction(adj) /
                 (_fraction(shares) * _fraction(raw))
                 for cash, adj, shares, raw in zip(a, p, v, c)), Fraction(0))
    return 63 * _fraction(p.iloc[-1]) > total


def _exact_close_mean(view, day, code):
    p = view['prices'].loc[:day, code].tail(63)
    return 63 * _fraction(p.iloc[-1]) > sum((_fraction(x) for x in p), Fraction(0))


def _traded_price_target(view, day, level, exact_comparison):
    ready, pooled, equal, closing = _traded_price_levels(view, day)
    reference = level(pooled, equal, closing)
    current = view['prices'].loc[day]
    selected = pd.Series(False, index=SYMBOLS)
    for code in ready.index[ready]:
        price, threshold = float(current[code]), float(reference[code])
        difference = price - threshold
        # The tolerance chooses an exact arithmetic path; it never decides
        # eligibility. Exact stored float values retain strict > semantics.
        rounding_guard = 256 * np.finfo(float).eps * max(price, threshold)
        selected[code] = (difference > 0 if abs(difference) > rounding_guard
                          else exact_comparison(view, day, code))
    target = allocate_trend_weights(view, day, selected)
    return target, {'ready': list(ready.index[ready]),
                    'selected': list(selected.index[selected]),
                    'level': {code: float(reference[code]) for code in ready.index[ready]},
                    'target_gross': float(target.sum())}


def traded_price_pooled_target(view, day):
    """Current adjusted close above pooled synthetic adjusted traded price."""
    return _traded_price_target(view, day, lambda pooled, equal, closing: pooled,
                                _exact_pooled)


def traded_price_daily_equal_target(view, day):
    """Direct control: same daily adjusted VWAP, equal date weight."""
    return _traded_price_target(view, day, lambda pooled, equal, closing: equal,
                                _exact_daily_equal)


def traded_price_close_mean_target(view, day):
    """Wider control: adjusted close relative to its 63-date average."""
    return _traded_price_target(view, day, lambda pooled, equal, closing: closing,
                                _exact_close_mean)


def trend_traded_price_pooled(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_trend_targets(values, traded_price_pooled_target, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_traded_price_daily_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_trend_targets(values, traded_price_daily_equal_target, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_traded_price_close_mean(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_trend_targets(values, traded_price_close_mean_target, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


TRADED_PRICE_RULES = (
    trend_traded_price_pooled, trend_traded_price_daily_equal, trend_traded_price_close_mean,
)
