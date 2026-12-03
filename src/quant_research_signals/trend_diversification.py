"""Allocate the original held trend budget by its ex-ante diversification ratio."""

import numpy as np
from scipy.optimize import minimize

from quant_research_signals.model import require
from quant_research_signals.trend_forecast_allocation import _original_risk_step
from quant_research_signals.trend_spiral import calculate_trend_targets, _empty, trend58_parent
from quant_research_signals.trend_support_allocation import LEG_CAP, _sample


def _full_risk(sample):
    return .5 * (sample + np.diag(np.diag(sample)))


def _independent_risk(sample):
    return np.diag(np.diag(sample))


def _diversified_weights(matrix, volatility, parent, cap):
    """Minimize y'Cy with s'y=1 and w=G*y/sum(y) under the original box."""
    gross = float(parent.sum())
    n = len(parent)
    require(n > 0 and gross > 0. and gross <= n * cap + 1e-10
            and np.isfinite(volatility).all() and (volatility > 0.).all(),
            'original diversification budget or volatility invalid')
    if n == 1 or abs(gross - n * cap) <= 1e-12:
        return parent.copy()
    scale = float(np.median(volatility))
    s = volatility / scale
    covariance = matrix / (scale * scale)
    box = cap * np.ones((n, n)) - gross * np.eye(n)
    initial = parent / (s @ parent)

    result = minimize(
        lambda y: .5 * y @ covariance @ y, initial,
        jac=lambda y: covariance @ y, method='SLSQP',
        bounds=[(0., None)] * n,
        constraints=[
            {'type': 'eq', 'fun': lambda y: s @ y - 1., 'jac': lambda y: s},
            {'type': 'ineq', 'fun': lambda y: box @ y, 'jac': lambda y: box},
        ],
        options={'ftol': 1e-13, 'maxiter': 120},
    )
    y = result.x
    # Recover the exact equality-constrained minimum on the active face that
    # SLSQP found. Its stopping test alone can leave a small feasible descent.
    approximate = gross * y / y.sum()
    low = np.flatnonzero(approximate <= 1e-8)
    high = np.flatnonzero(approximate >= cap - 1e-8)
    equalities = np.vstack((s, np.eye(n)[low], box[high]))
    rhs = np.r_[1., np.zeros(len(low) + len(high))]
    k = len(rhs)
    system = np.block([[covariance, equalities.T], [equalities, np.zeros((k, k))]])
    polished = np.linalg.lstsq(system, np.r_[np.zeros(n), rhs], rcond=None)[0][:n]
    if (np.isfinite(polished).all() and abs(float(s @ polished)-1.) <= 1e-10
            and polished.min() >= -1e-11 and (box @ polished).min() >= -1e-11):
        y = polished
    require(result.success and np.isfinite(y).all() and abs(float(s @ y) - 1.) <= 1e-9
            and y.min() >= -1e-10 and (box @ y).min() >= -1e-10,
            'diversification solve failed its feasibility checks')
    w = np.maximum(y, 0.) * (gross / np.maximum(y, 0.).sum())
    require(abs(float(w.sum()) - gross) <= 1e-10 and w.max() <= cap + 1e-10,
            'diversification solve exceeded the held budget')

    # An optimum of the convex transformed problem has no improving linear
    # direction. Check every feasible portfolio through its cheapest box fill.
    grad = covariance @ y
    reduced = grad - float(grad @ y) * s
    cheapest = np.zeros(n)
    remaining = gross
    for leg in np.argsort(reduced, kind='stable'):
        cheapest[leg] = min(cap, max(0., remaining))
        remaining -= cheapest[leg]
    lower = float(reduced @ cheapest) / (gross * np.min(s))
    require(lower >= -1e-6 * max(1., float(grad @ y)),
            'diversification allocation has a material improving direction')
    return w


def _allocation(values, risk_matrix, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        parent, _, _, _ = trend58_parent(view, day)
        held = parent.index[parent.gt(0.)]
        gross = float(parent.sum())
        if not len(held):
            return parent, {'parent_gross': gross, 'risk_step': 0., 'held_legs': []}
        _, sample = _sample(view, day, held, 63)
        sigma = np.sqrt(np.diag(sample))
        matrix = risk_matrix(sample)
        weights = _diversified_weights(matrix, sigma, parent.loc[held].to_numpy(), LEG_CAP)
        optimum = _empty(view)
        optimum.loc[held] = weights
        target, step = _original_risk_step(view, day, parent, optimum)
        own_volatility = float(np.sqrt(weights @ matrix @ weights))
        ratio = float(sigma @ weights / own_volatility)
        return target, {'parent_gross': gross, 'risk_step': step, 'held_legs': list(held),
                        'optimized_diversification_ratio': ratio,
                        'target_gross': float(target.sum())}

    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_held_diversification_ratio(values, *, role='candidate',
                                     policy_config_sha256='', source_gate_sha256=''):
    return _allocation(values, _full_risk, role=role, policy_config_sha256=policy_config_sha256,
                       source_gate_sha256=source_gate_sha256)


def trend_diversification_diagonal(values, *, role='control',
                                   policy_config_sha256='', source_gate_sha256=''):
    return _allocation(values, _independent_risk, role=role, policy_config_sha256=policy_config_sha256,
                       source_gate_sha256=source_gate_sha256)


DIVERSIFICATION_RULES = (trend_held_diversification_ratio, trend_diversification_diagonal)
