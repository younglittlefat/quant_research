"""Fund one extra interval for selected trend exits from the original target budget."""

import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_entry_exit import (
    trend_profitable_exit_extension, trend_extend_all_exits,
    trend_extend_profitable_exits,
)
from quant_research_signals.trend_forecast_allocation import _original_risk_step
from quant_research_signals.trend_spiral import (
    SYMBOLS, calculate_trend_targets, trend58_reference,
)


def _original_phase(values, exit_rule):
    parent = trend58_reference(values, role='original_t58')
    exits = exit_rule(values, role='original_exit')
    require(parent.decisions.equals(exits.decisions), 'original cohort formation phases differ')
    trace = exits.details['original_exit']['formation_trace'].set_index('formation_date')
    require(trace.index.equals(parent.decisions), 'original exit trace dates differ')
    return parent.targets['original_t58'], trace, parent.decisions


def _finance(view, day, parent, previous, chosen):
    require(parent.index.equals(pd.Index(SYMBOLS)) and previous.index.equals(parent.index),
            'original parent symbols differ')
    chosen = tuple(chosen)
    require(len(set(chosen)) == len(chosen) and set(chosen) <= set(SYMBOLS),
            'original exit trace contains duplicate or unknown legs')
    gross = float(parent.sum())
    prior = previous.loc[list(chosen)]
    available = float(prior.sum())
    facts = {'chosen_exits': list(chosen), 'parent_gross': gross,
             'previous_exit_weight_sum': available, 'requested_transfer': 0.,
             'actual_transfer': 0., 'risk_step': 0., 'target_gross': gross}
    if gross <= 0 or available <= 0:
        return parent.copy(), facts
    require(prior.gt(0).all() and parent.loc[list(chosen)].eq(0).all(),
            'chosen exits differ from original parent transition')
    h = pd.Series(0., index=SYMBOLS)
    requested = min(available, gross)
    h.loc[list(chosen)] = prior * (requested/available)
    # Compute the residual from the contractual budget, not the rounded sum
    # of the individual exit weights.  In particular U >= G leaves exactly
    # zero of the old parent, even when sum(h) rounds a few ulps above G.
    optimum = h + ((gross-requested)/gross)*parent
    require(optimum.ge(0).all() and optimum.le(.1875 + 1e-12).all()
            and abs(float(optimum.sum())-gross) <= 1e-10,
            'financed transfer violates parent gross or original leg cap')
    target, step = _original_risk_step(view, day, parent, optimum)
    actual = float(target.loc[list(chosen)].sum())
    require(abs(actual-step*requested) <= 1e-10
            and abs(float(target.sum())-gross) <= 1e-10,
            'risk-capped exit transfer differs from original parent gross')
    facts.update(requested_transfer=requested, actual_transfer=actual,
                 risk_step=step, target_gross=float(target.sum()))
    return target, facts


def _policy(values, exit_rule, *, role, policy_config_sha256, source_gate_sha256):
    parent, trace, decisions = _original_phase(values, exit_rule)

    def rule(view, day):
        position = decisions.get_loc(day)
        previous = (parent.loc[decisions[position - 1]] if position
                    else pd.Series(0., index=SYMBOLS))
        return _finance(view, day, parent.loc[day], previous,
                        trace.loc[day, 'chosen_exits'])

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_financed_profitable_exit(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, trend_profitable_exit_extension, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_financed_all_exits(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, trend_extend_all_exits, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_financed_entry_gain_exits(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, trend_extend_profitable_exits, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)
