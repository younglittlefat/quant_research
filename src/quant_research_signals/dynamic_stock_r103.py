"""R103 Main Board close-time selectors."""
import numpy as np

from .dynamic_stock_regime import _below, _features, _median, _positive
from .dynamic_stock_r97 import _core, _priority, strict_breadth
from .dynamic_stock_r98 import recent_pullback
from .dynamic_stock_r101 import _change, _lower, turnover_contraction
from .dynamic_stock_r102 import _nested, _preferences


def r103_01_dual_cooling_union(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                               slots=5, tail_q=.15):
    value, entry, cv, pb = _preferences(price, circ_mv, turnover_rate, eligible, tail_q, tail_q)
    return _priority(value, entry & ~buy_blocked_limit_up, cv | pb, slots)


def r103_01c_ts97_02c(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, True, slots)


def _split(value, buy, pb, cv, slots, pb_seats):
    chosen = []

    def take(pool, quota):
        available = pool & buy & ~value.index.isin(chosen)
        ranks = value.where(available).rank(method="max")
        chosen.extend(value.index[ranks.le(quota)])
        return max(0, quota - int(available.sum()))

    shortage = take(pb, pb_seats)
    shortage += take(cv, slots - pb_seats)
    for tier in (pb, cv, buy):
        if not shortage:
            break
        shortage = take(tier, shortage)
    return chosen


def r103_02_split_seat_ensemble(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                                slots=6, pb_seats=3):
    value, entry, cv, pb = _preferences(price, circ_mv, turnover_rate, eligible, .25, .25)
    return _split(value, entry & ~buy_blocked_limit_up, pb, cv, slots, pb_seats)


def r103_02c_pullback_six(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=6):
    return recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def r103_03_contraction_smooth_path(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                                    slots=5, path_cutoff=.20):
    value, turnover, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    cv = _lower(_positive(_median(_positive(turnover_rate.tail(5))) / turnover), entry, .5)
    closes = _positive(price.tail(21))
    moves = np.log(closes / closes.shift()).iloc[1:].abs()
    share = moves.max(skipna=False) / _positive(moves.sum(skipna=False))
    return _nested(value, entry & ~buy_blocked_limit_up, cv, share.le(path_cutoff), slots)


def r103_03c_contraction_half(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return turnover_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .50)


def r103_04_small_pool_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                               slots=5, breadth_saturation=.35):
    value, turnover, drift, valid = _features(price, circ_mv, turnover_rate, eligible)
    small = _below(value, valid, .40)
    if not small.any() or valid.sum() < .90 * eligible.sum():
        return []
    rising = small & drift.gt(0)
    breadth = rising.sum() / small.sum()
    active = int(np.floor(slots * min(1., breadth / breadth_saturation)))
    entry = _below(turnover, rising, .50)
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(_change(price, 10), entry, .25), active)


def r103_04c_ts99_01(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def r103_05_realized_volatility_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                                           slots=5, vol_q=.25):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    closes = _positive(price.tail(21))
    moves = np.log(closes / closes.shift()).iloc[1:]
    vol5 = moves.tail(5).std(ddof=0, skipna=False)
    vc = vol5.where(np.isfinite(vol5) & vol5.ge(0)) / _positive(moves.std(ddof=0, skipna=False))
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(vc, entry, vol_q), slots)


def r103_05c_ts97_02c(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, True, slots)
