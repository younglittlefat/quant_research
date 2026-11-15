"""Full-history component states of the old comparable-score trend carrier.

These states belong to the inherited I09 research definition. The deployed
account's current decision rules are supplied separately by its native Base.
"""
import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_components import _aroon, _supertrend


def _macd_events(frame, component):
    params, runtime = component["params"], component["runtime_config"]
    filters, anti = runtime["filters"], runtime["anti_whipsaw"]
    require(not filters["enable_adx_filter"] and not filters["enable_confirm_filter"]
            and not anti["enable_zero_axis"] and not anti["enable_hysteresis"]
            and anti["confirm_bars_sell"] == 0, "comparable MACD active configuration differs")
    close = frame.close
    macd = close.ewm(span=params["fast_period"], adjust=False).mean()-close.ewm(
        span=params["slow_period"], adjust=False).mean()
    signal = macd.ewm(span=params["signal_period"], adjust=False).mean()
    buy = macd.shift(1).le(signal.shift(1)) & macd.gt(signal)
    if filters["enable_volume_filter"]:
        average = frame.volume.rolling(filters["volume_period"]).mean()
        buy &= average.notna() & average.ne(0.) & frame.volume.gt(average*filters["volume_ratio"])
    if filters["enable_slope_filter"]:
        lag = filters["slope_lookback"]
        buy &= macd.sub(macd.shift(lag)).div(lag).gt(0.)
    sell = macd.shift(1).ge(signal.shift(1)) & macd.lt(signal)
    return pd.Series(np.select([buy, sell], [1, -1], default=0), index=frame.index)


def _supertrend_events(frame, component):
    params, runtime = component["params"], component["runtime_config"]
    direction = _supertrend(frame.high.to_numpy(), frame.low.to_numpy(), frame.close.to_numpy(),
                             int(params["supertrend_period"]), float(params["supertrend_multiplier"]))
    confirm = int(runtime.get("anti_whipsaw", {}).get("confirm_bars_sell") or 0)
    minimum_hold = int(runtime.get("anti_whipsaw", {}).get("min_hold_bars") or 0)
    events = np.zeros(len(frame), dtype=int)
    holding, entry, pending = False, -1, 0
    for position in range(1, len(frame)):
        current, previous = direction[position], direction[position-1]
        if not np.isfinite(current) or not np.isfinite(previous):
            continue
        if holding and previous >= 0 and current < 0:
            pending += 1
            if (minimum_hold <= 0 or position-entry >= minimum_hold) and pending >= max(1, confirm):
                events[position] = -1
                holding, entry, pending = False, -1, 0
            continue
        if holding and current >= 0:
            pending = 0
        if not holding and previous <= 0 and current > 0:
            events[position] = 1
            holding, entry, pending = True, position, 0
    return pd.Series(events, index=frame.index)


def _aroon_events(frame, component):
    period = int(component["params"]["aroon_period"])
    up = _aroon(frame.high.to_numpy(), period, True)
    down = _aroon(frame.low.to_numpy(), period, False)
    events = np.zeros(len(frame), dtype=int)
    holding, mode, pending = False, "neutral", None
    for position in range(1, len(frame)):
        u, d = up[position], down[position]
        if not np.isfinite(u) or not np.isfinite(d):
            continue
        spread = u-d
        strong = u >= 80. and spread >= 25. and d <= 60.
        keep = u >= 65. and spread >= 0. and d <= 85.
        risk_off = d >= 85. or u <= 45. or spread <= -25.
        buy = up[position-1] <= down[position-1] and u > d and u >= 70.
        bearish = down[position-1] <= up[position-1] and d > u and d >= 70.
        if holding:
            if strong:
                mode = "hold"
            elif mode == "hold" and keep and not risk_off:
                pass
            elif pending is not None and not risk_off:
                mode = "grace"
            elif risk_off:
                mode = "risk_off"
            else:
                mode = "balanced"
            if pending is not None:
                if u > d and keep:
                    mode, pending = "hold", None
                elif risk_off or position > pending:
                    events[position] = -1
                    holding, mode, pending = False, "neutral", None
                continue
            if mode == "hold":
                if bearish and not risk_off:
                    pending, mode = position+1, "grace"
                elif risk_off and d > u:
                    events[position] = -1
                    holding, mode, pending = False, "neutral", None
                continue
            if (risk_off and d > u) or bearish:
                events[position] = -1
                holding, mode, pending = False, "neutral", None
            continue
        if buy:
            events[position] = 1
            holding, pending = True, None
            mode = "hold" if strong else "risk_off" if risk_off else "balanced"
    return pd.Series(events, index=frame.index)


def component_scores(frames, components, calendar, symbols):
    """Run each original batch component once, retaining its full-history state."""
    generators = {"macd_cross": _macd_events, "supertrend": _supertrend_events,
                  "aroon_hybrid": _aroon_events}
    score = pd.DataFrame(0., index=calendar, columns=symbols)
    states = {}
    for component in components:
        generator = generators[component["strategy"]]
        matrix = pd.DataFrame(0., index=calendar, columns=symbols)
        for symbol in symbols:
            frame = frames[symbol]
            events = generator(frame, component)
            state = events.replace(0, np.nan).ffill().fillna(-1).eq(1).astype(float)
            matrix[symbol] = state.reindex(calendar).ffill().fillna(0.)
        states[component["component_id"]] = matrix
        score = score.add(float(component["weight"])*matrix, fill_value=0.)
    return score, states


def comparable_targets(scores, formations, eligible):
    """The old positive-score normalisation, with explicit caller eligibility."""
    positive = scores.reindex(formations).clip(lower=0.).replace([np.inf, -np.inf], np.nan).fillna(0.)
    require(positive.index.equals(eligible.index) and positive.columns.equals(eligible.columns),
            "comparable eligibility grid differs")
    positive = positive.where(eligible, 0.)
    return positive.div(positive.sum(axis=1).replace(0., np.nan), axis=0).fillna(0.).clip(lower=0.)
