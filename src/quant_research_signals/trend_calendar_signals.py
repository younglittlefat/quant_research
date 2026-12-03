"""Previous completed calendar-month direction gates for the seven ETFs.

The caller supplies the admitted official-session price index. Formation remains
on its original 20-session cohort clock; this module does not execute trades.
"""

import numpy as np
import pandas as pd

from quant_research_signals.trend_spiral import SYMBOLS, allocate_trend_weights, calculate_trend_targets


def _completed_month_prices(view, day):
    """Thirteen complete months ending strictly before the formation month."""
    prices = view['prices'].loc[:day]
    months = [day.to_period('M') - offset for offset in range(13, 0, -1)]
    # The source's first calendar month has no preceding official session to
    # certify that its first observed session is truly the month's first.
    if months[0] <= prices.index[0].to_period('M'):
        return pd.DataFrame(columns=SYMBOLS, dtype=float), pd.Series(False, index=SYMBOLS)
    period_index = prices.index.to_period('M')
    month_ends = []
    complete = pd.Series(True, index=SYMBOLS)
    for month in months:
        rows = prices.loc[period_index == month]
        if rows.empty:
            return pd.DataFrame(columns=SYMBOLS, dtype=float), pd.Series(False, index=SYMBOLS)
        complete &= (np.isfinite(rows).all() & rows.gt(0).all())
        month_ends.append(rows.iloc[-1])
    monthly = pd.DataFrame(month_ends, index=pd.PeriodIndex(months), columns=SYMBOLS)
    sigma = view['sigma'].loc[day]
    latest = view['prices'].loc[day]
    risk_history = view['returns'].loc[:day].tail(63)
    ready = (complete & np.isfinite(monthly).all() & monthly.gt(0).all()
             & np.isfinite(latest) & latest.gt(0)
             & np.isfinite(sigma) & sigma.gt(0))
    if len(risk_history) != 63:
        ready[:] = False
    else:
        ready &= np.isfinite(risk_history).all()
    return monthly, ready.astype(bool)


def _month_policy(values, allocate, **contract):
    def rule(view, day):
        monthly, ready = _completed_month_prices(view, day)
        chosen = ready.copy()
        if len(monthly) == 13:
            last = monthly.iloc[-1]
            # The registry averages completed months from most recent to oldest.
            average = np.mean(monthly.iloc[-1:-11:-1].to_numpy(dtype=float), axis=0)
            chosen &= last.gt(average) & (last / monthly.iloc[0] - 1.).gt(0)
        target = allocate(view, day, ready, chosen)
        return target, {'ready_count': int(ready.sum()), 'up_count': int(chosen.sum()),
                        'last_completed_month': str(monthly.index[-1]) if len(monthly) else None}
    return calculate_trend_targets(values, rule, max_leg_weight=1., **contract)


def _up_full(view, day, ready, up):
    return up.astype(float) / max(1, int(up.sum()))


def _ready_full(view, day, ready, up):
    return (ready & up.any()).astype(float) / max(1, int(ready.sum()))


def _up_slots(view, day, ready, up):
    return up.astype(float) / len(SYMBOLS)


def _up_capped(view, day, ready, up):
    return allocate_trend_weights(view, day, up)


def trend_completed_up_full(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _month_policy(values, _up_full, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_completed_ready_full(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _month_policy(values, _ready_full, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_completed_up_fixed_slots(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _month_policy(values, _up_slots, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_completed_up_risk_capped(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _month_policy(values, _up_capped, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)
