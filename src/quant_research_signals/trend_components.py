"""Native state replay for the frozen Supertrend and Aroon hybrid sleeves."""
from __future__ import annotations

from typing import Mapping
import numpy as np
import pandas as pd
from .trend_deployed import macd_cross_signal


def _aroon(values, period: int, maximum: bool) -> np.ndarray:
    def score(window):
        recent_first=np.asarray(window,dtype=float)[::-1]
        bars=int(np.argmax(recent_first) if maximum else np.argmin(recent_first))
        return 100.0*(period-bars)/period
    return pd.Series(values).rolling(window=period,min_periods=period).apply(score,raw=True).to_numpy()


def _supertrend(high, low, close, period: int, multiplier: float) -> np.ndarray:
    high,low,close=pd.Series(high),pd.Series(low),pd.Series(close)
    spread=high-low
    tr=pd.concat((spread,abs(high-close.shift(1)),abs(low-close.shift(1))),axis=1).max(axis=1)
    tr.iloc[0]=spread.iloc[0]
    atr=tr.ewm(span=period,adjust=False).mean()
    atr.iloc[:period-1]=np.nan
    middle=(high+low)/2.0
    upper,lower=middle+multiplier*atr,middle-multiplier*atr
    # Preserve pandas' ATR and arithmetic exactly; scalar indexing in the
    # recursive band loop does not need pandas' index dispatch on every bar.
    upper,lower,close,middle=(x.to_numpy() for x in (upper,lower,close,middle))
    final_upper=np.full(len(close),np.nan);final_lower=np.full(len(close),np.nan)
    direction=np.full(len(close),np.nan)
    first=period-1
    if len(close)<=first:return direction
    final_upper[first]=upper[first];final_lower[first]=lower[first]
    direction[first]=1.0 if close[first]>=middle[first] else -1.0
    for i in range(first+1,len(close)):
        final_upper[i]=upper[i] if upper[i]<final_upper[i-1] or close[i-1]>final_upper[i-1] else final_upper[i-1]
        final_lower[i]=lower[i] if lower[i]>final_lower[i-1] or close[i-1]<final_lower[i-1] else final_lower[i-1]
        if direction[i-1]>0:
            direction[i]=-1.0 if close[i]<final_lower[i] else 1.0
        else:
            direction[i]=1.0 if close[i]>final_upper[i] else -1.0
    return direction


def _cross(left,right,i):
    # The historical backtesting.lib.crossover requires strict inequalities.
    return left[i-1]<right[i-1] and left[i]>right[i]


def _supertrend_signal(frame: pd.DataFrame, params: Mapping) -> int:
    period=int(params["supertrend_period"])
    trend=_supertrend(frame.high.to_numpy(),frame.low.to_numpy(),frame.close.to_numpy(),period,float(params["supertrend_multiplier"]))
    position=False;pending=0
    # A pending order fills before the next bar.  The last pending order is
    # precisely what the historical daily adapter converts into a signal.
    for i in range(period,len(frame)):
        if pending:position=pending>0;pending=0
        now,previous=trend[i],trend[i-1]
        if pd.isna(now) or pd.isna(previous):continue
        if position and previous>=0 and now<0:pending=-1
        elif not position and previous<=0 and now>0:pending=1
    return pending


def _aroon_hybrid_signal(frame: pd.DataFrame, params: Mapping) -> int:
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
    return pending


def scan_component(strategy: str, frame: pd.DataFrame, day: str, component: Mapping) -> int:
    selected=frame[frame.index<=pd.Timestamp(day)]
    if selected.empty or selected.index[-1]!=pd.Timestamp(day):return 0
    if strategy=="macd_cross":return macd_cross_signal(selected,day,component)
    if strategy=="supertrend":return _supertrend_signal(selected,component["params"])
    if strategy=="aroon_hybrid":return _aroon_hybrid_signal(selected,component["params"])
    raise ValueError(f"Unsupported frozen trend component: {strategy}")
