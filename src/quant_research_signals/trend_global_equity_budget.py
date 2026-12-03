"""Exchange one Asian equity sleeve for a stronger market within signed risk."""

import numpy as np

from quant_research_signals.model import require
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS, calculate_eight
from quant_research_signals.trend_global_rotation import US, _momentum
from quant_research_signals.trend_holding_shortfall import LEG_CAP, _risk_step, trend_joint_holding_shortfall
from quant_research_signals.trend_spiral import SYMBOLS

ASIA = SYMBOLS[:3]


def _stronger_us(scores, source):
    return US if scores[US] > 0 and scores[US] > scores[source] else None


def _any_us(scores, source):
    return US if np.isfinite(scores[US]) else None


def _stronger_asian(scores, source):
    mature = scores.loc[list(ASIA)].dropna()
    top = mature.idxmax()
    return top if scores[top] > 0 and scores[top] > scores[source] else None


def _substitute(view, day, parent, destination):
    scores = _momentum(view['prices'], day, 252, logarithmic=True)
    held = [s for s in ASIA if parent[s] > 0 and np.isfinite(scores[s])]
    if not held:
        return parent, {'step': 0., 'reason': 'no_mature_funded_asian_equity'}
    weakest = min(held, key=lambda s: scores[s])
    recipient = destination(scores, weakest)
    if recipient is None:
        return parent, {'step': 0., 'reason': 'direction_condition', 'source': weakest}
    transfer = min(float(parent[weakest]), max(0., LEG_CAP - float(parent[recipient])))
    if not transfer:
        return parent, {'step': 0., 'reason': 'no_capacity', 'source': weakest, 'recipient': recipient}
    support = [s for s in EIGHT_SYMBOLS if parent[s] > 0 or s == recipient]
    recent = view['returns'].loc[:day, support].tail(63)
    if len(recent) != 63 or not np.isfinite(recent).all().all():
        return parent, {'step': 0., 'reason': 'missing_covariance', 'source': weakest, 'recipient': recipient}
    original = parent.loc[support]
    endpoint = original.copy()
    endpoint[weakest] -= transfer
    endpoint[recipient] += transfer
    cov = 252. * recent.cov().to_numpy()
    limited, step, pvar, avar = _risk_step(original.to_numpy(), endpoint.to_numpy(), cov)
    target = parent.copy()
    target.loc[support] = limited
    require(abs(float(target.sum() - parent.sum())) <= 1e-10 and target.min() >= -1e-12
            and target.max() <= LEG_CAP + 1e-12, 'equity substitution changed gross or leg cap')
    return target, {'step': step, 'source': weakest, 'recipient': recipient, 'transfer': step * transfer,
                    'parent_variance': pvar, 'actual_variance': avar}


def _policy(values, destination, **identity):
    original = trend_joint_holding_shortfall(values['seven_values'], role='funded_prior')
    parents = original.targets['funded_prior'].reindex(columns=EIGHT_SYMBOLS, fill_value=0.)

    def rule(view, day):
        return _substitute(view, day, parents.loc[day], destination)

    result = calculate_eight(values, rule, max_leg_weight=LEG_CAP, **identity)
    require(result.decisions.equals(original.decisions), 'equity substitution clock differs from R74-02')
    return result


def trend_global_us_substitution(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _stronger_us, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_global_us_unconditional(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _any_us, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_global_asia_substitution(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _stronger_asian, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)
