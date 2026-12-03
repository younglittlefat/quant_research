"""Pure parent-held minimum variance under loss or gain day emphasis.

The formation-date TREND58 target classifies earlier raw daily asset returns.
Those dot products are counterfactual signs, not historical account P&L.
"""

import math

import numpy as np

from quant_research_signals.model import require
from quant_research_signals.trend_forecast_allocation import (
    _box_minimum_variance, _original_risk_step,
)
from quant_research_signals.trend_spiral import calculate_trend_targets, _empty, trend58_parent


def _state_covariances(returns, parent_weights):
    """Return original S and two state-weighted C matrices on 63 rows."""
    matrix = np.asarray(returns, dtype=float)
    parent = np.asarray(parent_weights, dtype=float)
    require(matrix.ndim == 2 and matrix.shape[0] == 63
            and matrix.shape[1] == len(parent) and len(parent) > 0
            and np.isfinite(matrix).all() and np.isfinite(parent).all()
            and (parent > 0).all(), 'loss-state history or parent invalid')
    centered = matrix - matrix.mean(axis=0)
    sample = centered.T @ centered / 62.
    require(np.isfinite(sample).all() and (np.diag(sample) > 0).all(),
            'loss-state original covariance invalid')
    # A BLAS dot can leave a tiny residue for exactly cancelling float terms.
    # Classify the formation parent's original daily returns without a fuzzy
    # zero band, using a stable sum of the actual per-leg products.
    daily_sign_proxy = np.array([
        math.fsum(float(value) * float(weight)
                  for value, weight in zip(row, parent))
        for row in matrix
    ])
    require(np.isfinite(daily_sign_proxy).all(), 'loss-state daily sign invalid')
    negative = daily_sign_proxy < 0.
    positive = daily_sign_proxy > 0.
    zero = daily_sign_proxy == 0.
    loss_weights = 2. * negative + zero
    gain_weights = 2. * positive + zero
    loss = centered.T @ (loss_weights[:, None] * centered) / 62.
    gain = centered.T @ (gain_weights[:, None] * centered) / 62.
    original_diagonal = np.diag(np.diag(sample))
    loss_matrix = (loss + original_diagonal) / 2.
    gain_matrix = (gain + original_diagonal) / 2.
    require(np.isfinite(loss_matrix).all() and np.isfinite(gain_matrix).all(),
            'loss-state weighted covariance invalid')
    return sample, loss, gain, loss_matrix, gain_matrix, daily_sign_proxy


def _select_loss(loss_matrix, gain_matrix):
    return loss_matrix


def _select_gain(loss_matrix, gain_matrix):
    return gain_matrix


def _loss_state_target(view, day, *, select):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    gross = float(parent.sum())
    if held.empty:
        return parent, {'parent_gross': 0., 'held_count': 0,
                        'down_days': 0, 'up_days': 0, 'zero_days': 0,
                        'optimum_weights': {}, 'matrix_c': [],
                        'risk_step': 0., 'target_gross': 0.}
    history = view['returns'].loc[:day, held].tail(63)
    require(len(history) == 63 and np.isfinite(history.to_numpy()).all(),
            'loss-state held return history incomplete')
    sample, loss, gain, loss_matrix, gain_matrix, proxy = _state_covariances(
        history.to_numpy(), parent.loc[held].to_numpy())
    matrix = select(loss_matrix, gain_matrix)
    optimum = _box_minimum_variance(matrix, gross)
    full_optimum = _empty(view)
    full_optimum.loc[held] = optimum
    target, step = _original_risk_step(view, day, parent, full_optimum)
    return target, {
        'parent_gross': gross, 'held_count': len(held),
        'held_symbols': list(held),
        'down_days': int((proxy < 0).sum()),
        'up_days': int((proxy > 0).sum()),
        'zero_days': int((proxy == 0).sum()),
        'optimum_weights': dict(zip(held, optimum.tolist())),
        'matrix_c': matrix.tolist(),
        'original_variance_diagonal': np.diag(sample).tolist(),
        'risk_step': step, 'target_gross': float(target.sum()),
        'gross_residual': gross - float(target.sum()),
    }


def trend_parent_loss_weighted_variance(values, *, role='candidate',
                                        policy_config_sha256='', source_gate_sha256=''):
    """Emphasize counterfactual down days of the formation-date parent."""
    def rule(view, day):
        return _loss_state_target(view, day, select=_select_loss)
    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_parent_gain_weighted_variance(values, *, role='control',
                                        policy_config_sha256='', source_gate_sha256=''):
    """Mirror control emphasizing counterfactual up days of the same parent."""
    def rule(view, day):
        return _loss_state_target(view, day, select=_select_gain)
    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)
