"""Native state replay for the frozen Supertrend and Aroon hybrid sleeves."""
from __future__ import annotations

from typing import Mapping
import numpy as np
import pandas as pd
from .trend_deployed import macd_cross_signal


def _aroon(values, period: int, maximum: bool) -> np.ndarray:
    # Pandas rolling.apply handles masked arrays and ndarray subclasses with
    # distinct missing-value semantics.  Preserve that path for all but plain
    # finite float64 arrays of modest size.
    if (type(values) is np.ndarray and values.ndim == 1 and values.dtype == np.float64
            and type(period) is int and 1 <= period <= 256 and type(maximum) is bool
            and len(values) >= period and (len(values)-period+1)*period <= 2_000_000
            and bool(np.isfinite(values).all())):
        windows = np.lib.stride_tricks.sliding_window_view(values, period)[:, ::-1]
        bars = np.argmax(windows, axis=1) if maximum else np.argmin(windows, axis=1)
        result = np.full(len(values), np.nan)
        result[period-1:] = 100.0*(period-bars)/period
        return result

    def score(window):
        recent_first=np.asarray(window,dtype=float)[::-1]
        bars=int(np.argmax(recent_first) if maximum else np.argmin(recent_first))
        return 100.0*(period-bars)/period
    return pd.Series(values).rolling(window=period,min_periods=period).apply(score,raw=True).to_numpy()


def _supertrend(high, low, close, period: int, multiplier: float) -> np.ndarray:
    tr = None
    if (all(type(series) is np.ndarray and series.ndim == 1 and series.dtype == np.float64
            for series in (high, low, close))
            and len(high) == len(low) == len(close) > 0
            and all(np.isfinite(series).all() for series in (high, low, close))):
        # This is the same ordered row maximum with the first bar's spread.
        # Leave nonfinite observations and overflow to the original pandas path.
        with np.errstate(over="ignore", invalid="ignore"):
            spread = high - low
            ranges = spread.copy()
            ranges[1:] = np.maximum.reduce((
                spread[1:], np.abs(high[1:] - close[:-1]), np.abs(low[1:] - close[:-1]),
            ))
        if np.isfinite(ranges).all():
            tr = pd.Series(ranges)
    if tr is None:
        high,low,close=pd.Series(high),pd.Series(low),pd.Series(close)
        spread=high-low
        tr=pd.concat((spread,abs(high-close.shift(1)),abs(low-close.shift(1))),axis=1).max(axis=1)
        tr.iloc[0]=spread.iloc[0]
    atr=tr.ewm(span=period,adjust=False).mean()
    atr.iloc[:period-1]=np.nan
    middle=(high+low)/2.0
    width = multiplier * (atr.to_numpy() if type(high) is np.ndarray else atr)
    upper, lower = np.asarray(middle + width), np.asarray(middle - width)
    close, middle = np.asarray(close), np.asarray(middle)
    direction=np.full(len(close),np.nan)
    first=period-1
    if len(close)<=first:return direction
    last_upper, last_lower, previous = upper[first], lower[first], close[first]
    rising = bool(previous >= middle[first])
    direction[first] = 1.0 if rising else -1.0
    # Only the preceding bands are used. Iterate scalar prices while
    # retaining the strict comparisons (including the NaN fallback).
    bars = zip(upper[first+1:].tolist(), lower[first+1:].tolist(), close[first+1:].tolist())
    for i, (hi, lo, price) in enumerate(bars, first+1):
        if hi < last_upper or previous > last_upper:
            last_upper = hi
        if lo > last_lower or previous < last_lower:
            last_lower = lo
        rising = not (price < last_lower) if rising else price > last_upper
        direction[i] = 1.0 if rising else -1.0
        previous = price
    return direction


def _cross(left,right,i):
    # The historical backtesting.lib.crossover requires strict inequalities.
    return left[i-1]<right[i-1] and left[i]>right[i]


def _supertrend_state(frame: pd.DataFrame, params: Mapping) -> tuple[bool, int]:
    period=int(params["supertrend_period"])
    trend=_supertrend(frame.high.to_numpy(),frame.low.to_numpy(),frame.close.to_numpy(),period,float(params["supertrend_multiplier"]))
    valid = trend[period-1:]  # Every initialized direction is either -1 or +1.
    if len(valid) < 2:
        return False, 0
    # The book starts flat, even when its first initialized band is rising.
    # A negative-to-positive transition before the last bar is needed to hold.
    held = bool(valid[-2] > 0 and np.any(valid[:-2] < 0))
    if valid[-2] < 0 and valid[-1] > 0:
        return held, 1
    return held, -1 if held and valid[-1] < 0 else 0


def _supertrend_signal(frame: pd.DataFrame, params: Mapping) -> int:
    return _supertrend_state(frame, params)[1]


def _aroon_hybrid_state(frame: pd.DataFrame, params: Mapping) -> tuple[bool, int]:
    period=int(params["aroon_period"])
    up=_aroon(frame.high.to_numpy(),period,True);down=_aroon(frame.low.to_numpy(),period,False)
    position=False;pending=0;pending_exit=None;mode="neutral";bar=0
    for i in range(period,len(frame)):
        if pending:position=pending>0;pending=0
        bar+=1
        u=float(up[i]);d=float(down[i]);spread=u-d
        strong=u>=80 and spread>=25 and d<=60
        keep=u>=65 and spread>=0 and d<=85
        risk_off=d>=85 or u<=45 or spread<=-25
        long_entry=_cross(up,down,i) and u>=70
        bearish=_cross(down,up,i) and d>=70
        if position:
            if strong:mode="hold"
            elif mode=="hold" and keep and not risk_off:pass
            elif pending_exit is not None and not risk_off:mode="grace"
            elif risk_off:mode="risk_off"
            else:mode="balanced"
            if pending_exit is not None:
                if u>d and keep:mode="hold";pending_exit=None
                elif risk_off or bar>pending_exit:pending=-1;mode="neutral";pending_exit=None
                continue
            if mode=="hold":
                if bearish and not risk_off:pending_exit=bar+1;mode="grace"
                elif risk_off and d>u:pending=-1;mode="neutral";pending_exit=None
                continue
            if risk_off and d>u:pending=-1;mode="neutral";pending_exit=None;continue
            if bearish:pending=-1;mode="neutral";pending_exit=None
            continue
        if not long_entry:continue
        pending_exit=None
        if strong:mode="hold"
        elif risk_off:mode="risk_off"
        else:mode="balanced"
        pending=1
    return position, pending


def _aroon_hybrid_signal(frame: pd.DataFrame, params: Mapping) -> int:
    return _aroon_hybrid_state(frame, params)[1]


def _macd_state(frame: pd.DataFrame, component: Mapping) -> tuple[bool, int]:
    """Replay filtered events with indicators calculated once for this window."""
    params = component["params"]
    runtime = component["runtime_config"]
    filters = runtime["filters"]
    anti = runtime["anti_whipsaw"]
    close = frame["close"]
    macd = close.ewm(span=params["fast_period"], adjust=False).mean() - close.ewm(
        span=params["slow_period"], adjust=False).mean()
    signal = macd.ewm(span=params["signal_period"], adjust=False).mean()
    histogram = macd - signal
    volume_mean = (frame["volume"].rolling(window=filters["volume_period"]).mean().to_numpy()
                   if filters["enable_volume_filter"] else None)
    macd, signal = macd.to_numpy(), signal.to_numpy()
    position, pending = False, 0
    for i in range(1, len(frame)):
        if pending:
            position = pending > 0
            pending = 0
        if any(pd.isna(value) for value in (macd[i-1], signal[i-1], macd[i], signal[i])):
            continue
        if macd[i-1] <= signal[i-1] and macd[i] > signal[i]:
            if filters["enable_volume_filter"]:
                mean = volume_mean[i]
                if pd.isna(mean) or mean == 0 or not frame["volume"].iloc[i] > mean * filters["volume_ratio"]:
                    continue
            if filters["enable_slope_filter"]:
                lag = filters["slope_lookback"]
                if i < lag or not (macd[i] - macd[i-lag])/lag > 0:
                    continue
            if filters["enable_confirm_filter"] and filters["confirm_bars"] > 1:
                bars = filters["confirm_bars"]
                if i+1 < bars or any(macd[j] <= signal[j] for j in range(i-bars+1, i+1)):
                    continue
            if anti["enable_zero_axis"] and not (macd[i] > 0 and signal[i] > 0):
                continue
            if anti["enable_hysteresis"]:
                if anti["hysteresis_mode"] == "std":
                    window = max(5, anti["hysteresis_window"])
                    if i+1 < window or not histogram.iloc[i] > max(
                            histogram.iloc[i-window+1:i+1].std()*anti["hysteresis_k"], 0):
                        continue
                elif not histogram.iloc[i] > anti["hysteresis_abs"]:
                    continue
            pending = 1
        elif macd[i-1] >= signal[i-1] and macd[i] < signal[i]:
            if anti["enable_zero_axis"] and not (macd[i] < 0 and signal[i] < 0):
                continue
            if anti["enable_hysteresis"]:
                if anti["hysteresis_mode"] == "std":
                    window = max(5, anti["hysteresis_window"])
                    if i+1 < window or not abs(histogram.iloc[i]) > max(
                            histogram.iloc[i-window+1:i+1].std()*anti["hysteresis_k"], 0):
                        continue
                elif not abs(histogram.iloc[i]) > anti["hysteresis_abs"]:
                    continue
            bars = anti["confirm_bars_sell"]
            if bars > 1 and (i+1 < bars or any(macd[j] >= signal[j] for j in range(i-bars+1, i+1))):
                continue
            pending = -1
    return position, pending


def component_state(strategy: str, frame: pd.DataFrame, day: str, component: Mapping) -> dict:
    """Return long/flat intent from an initially flat 500-calendar-day window.

    The input contains observed signal bars. A pending order is formed at the
    final close and enters the simulated position before the next observed bar.
    Positions describe the component's signal replay, with no account balances
    or realized fills. Missing observations and insufficient warmup have unknown
    positions, represented by None alongside ready/observed flags.
    """
    cutoff = pd.Timestamp(day)
    selected = frame.loc[(frame.index >= cutoff-pd.Timedelta(days=500)) & (frame.index <= cutoff)]
    result = {"position_before_pending": None, "pending_order": 0,
              "intended_position": None, "ready": False, "observed": False}
    if selected.empty or selected.index[-1] != cutoff:
        return result
    if strategy == "macd_cross":
        minimum = 2
        replay = _macd_state
        parameters = component
    elif strategy == "supertrend":
        minimum = int(component["params"]["supertrend_period"])+1
        replay = _supertrend_state
        parameters = component["params"]
    elif strategy == "aroon_hybrid":
        minimum = int(component["params"]["aroon_period"])+1
        replay = _aroon_hybrid_state
        parameters = component["params"]
    else:
        raise ValueError(f"Unsupported frozen trend component: {strategy}")
    result["observed"] = True
    if len(selected) < minimum:
        return result
    position, pending = replay(selected, parameters)
    result.update(position_before_pending=bool(position), pending_order=int(pending),
                  intended_position=bool(pending > 0 if pending else position), ready=True)
    return result


def scan_component(strategy: str, frame: pd.DataFrame, day: str, component: Mapping) -> int:
    selected=frame[frame.index<=pd.Timestamp(day)]
    if selected.empty or selected.index[-1]!=pd.Timestamp(day):return 0
    if strategy=="macd_cross":return macd_cross_signal(selected,day,component)
    if strategy=="supertrend":return _supertrend_signal(selected,component["params"])
    if strategy=="aroon_hybrid":return _aroon_hybrid_signal(selected,component["params"])
    raise ValueError(f"Unsupported frozen trend component: {strategy}")
