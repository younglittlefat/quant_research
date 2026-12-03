"""Trade breakout leadership using self-financed exposure on the seven-ETF clock."""
import numpy as np

from quant_research_signals.trend_price_direction import _channel_states
from quant_research_signals.trend_spiral import calculate_trend_targets, _valid


def _best(scores, selected):
    weights = selected.astype(float) * 0.
    if selected.any():
        # idxmax keeps the first member of the frozen ETF order on an exact tie.
        weights.loc[scores.loc[selected].idxmax()] = 1.
    return weights


def _channel_leader(scores, active, ready):
    return _best(scores, active)


def _channel_equal(scores, active, ready):
    return active.astype(float) / max(1, int(active.sum()))


def _unfiltered_leader(scores, active, ready):
    return _best(scores, ready & active.any())


def _breakout_policy(values, allocate, **contract):
    states = None
    def rule(view, day):
        nonlocal states
        if states is None:
            states = _channel_states(view, 20, through=view['decision_dates'][-1])
        prices = view['prices'].loc[:day].tail(64)
        ready = (_valid(view, day) & np.isfinite(view['sigma'].loc[day])
                 & np.isfinite(prices).all() & prices.gt(0).all())
        if len(prices) == 64:
            score = prices.iloc[-1] / prices.iloc[-21] - 1.
        else:
            ready[:] = False
            score = prices.iloc[-1] * np.nan
        active = states.loc[day] & ready
        target = allocate(score, active, ready)
        return target, {'channel_exit_window': 20, 'ranking_sessions': 20,
                        'ready_count': int(ready.sum()), 'active_count': int(active.sum())}
    return calculate_trend_targets(values, rule, max_leg_weight=1., **contract)


def trend_breakout_leader(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _breakout_policy(values, _channel_leader, role=role,
                            policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_breakout_active_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _breakout_policy(values, _channel_equal, role=role,
                            policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_breakout_gross_leader(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _breakout_policy(values, _unfiltered_leader, role=role,
                            policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)
