"""Relative price channels against an observable cross-market return index."""

import numpy as np
import pandas as pd

from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS, calculate_eight
from quant_research_signals.trend_global_rotation import _equal, _momentum


def _relative_channels(prices):
    shown = prices.where(np.isfinite(prices) & prices.gt(0))
    changes = np.log(shown / shown.shift(1))
    changes = changes.where(np.isfinite(changes))
    common = changes.mean(axis=1, skipna=True)
    # An exactly common return must leave every relative price flat.
    same = changes.min(axis=1).eq(changes.max(axis=1))
    common = common.mask(same, changes.min(axis=1))
    relative_change = changes.sub(common, axis=0).to_numpy()
    valid_price = shown.notna().to_numpy()
    states = np.zeros(relative_change.shape, dtype=bool)
    for col in range(relative_change.shape[1]):
        path = [0] * len(shown)
        active = False
        first = 0
        for i, change in enumerate(relative_change[:, col]):
            if not np.isfinite(change):
                active = False
                first = i if valid_price[i, col] else i + 1
            else:
                path[i] = path[i - 1] + int(np.rint(change * 1e12))
                if i - first >= 63:
                    if path[i] > max(path[i - 63:i]):
                        active = True
                    elif path[i] < min(path[i - 20:i]):
                        active = False
            states[i, col] = active
    return pd.DataFrame(states, index=prices.index, columns=prices.columns)


def _choose_leader(active, ready, score):
    return [score.loc[active].idxmax()]


def _equal_active(active, ready, score):
    return list(active)


def _all_leader(active, ready, score):
    return [score.loc[ready].idxmax()]


def _policy(values, select, **identity):
    states = None

    def rule(view, day):
        nonlocal states
        if states is None:
            states = _relative_channels(view['prices'])
        momentum = _momentum(view['prices'], day, 126)
        fast = _momentum(view['prices'], day, 20)
        sigma = view['sigma'].loc[day]
        ready = momentum.gt(0.) & fast.notna() & np.isfinite(sigma) & sigma.gt(0.)
        active = ready & states.loc[day]
        selected = select(active.index[active], ready.index[ready], fast) if active.any() else []
        return _equal(EIGHT_SYMBOLS, selected), {'ready_count': int(ready.sum()),
                                                'active_count': int(active.sum()), 'selected': tuple(selected)}

    return calculate_eight(values, rule, **identity)


def trend_global_relative_breakout(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _choose_leader, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_global_relative_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _equal_active, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_global_gross_leader(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _all_leader, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)
