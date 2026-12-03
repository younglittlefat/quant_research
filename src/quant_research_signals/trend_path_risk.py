"""Use observed overlap of recent underwater price paths inside the original trend holdings."""

import numpy as np

from quant_research_signals.model import require
from quant_research_signals.trend_spiral import calculate_trend_targets, trend58_parent
from quant_research_signals.trend_support_allocation import _qp_target, _sample


def _underwater(windows):
    return np.log(windows.max(axis=-1) / windows[:, :, -1])


def _above_low(windows):
    return np.log(windows[:, :, -1] / windows.min(axis=-1))


def _second_moment(distances):
    return distances.T @ distances / len(distances)


def _diagonal_moment(distances):
    return np.diag(np.mean(distances * distances, axis=0))


def _path_matrix(prices, sample, distance, moment):
    windows = np.lib.stride_tricks.sliding_window_view(prices, 21, axis=0)
    measures = distance(windows)
    require(measures.shape == (126, prices.shape[1])
            and np.isfinite(measures).all() and (measures >= 0.).all(),
            'holding-path distances are invalid')
    return .5 * (moment(measures) + 20. * np.diag(np.diag(sample)))


def _path_allocation(values, distance, moment, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        parent, _, _, _ = trend58_parent(view, day)
        held = parent.index[parent.gt(0.)]
        history = view['prices'].loc[:day, held].tail(146).to_numpy(dtype=float)
        ready = (len(held) > 0 and len(history) == 146
                 and np.isfinite(history).all() and (history > 0.).all())
        details = {'parent_gross': float(parent.sum()), 'held_legs': list(held),
                   'history_ready': bool(ready), 'endpoints_used': 126 if ready else 0}
        if not ready:
            return parent, dict(details, risk_step=0., target_gross=float(parent.sum()))
        _, sample = _sample(view, day, held, 63)
        matrix = _path_matrix(history, sample, distance, moment)
        target, step, _ = _qp_target(view, day, parent, held, matrix)
        return target, dict(details, risk_step=step, target_gross=float(target.sum()))

    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_underwater_overlap(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _path_allocation(values, _underwater, _second_moment, role=role,
                            policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_underwater_margins(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _path_allocation(values, _underwater, _diagonal_moment, role=role,
                            policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_upside_overlap(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _path_allocation(values, _above_low, _second_moment, role=role,
                            policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


PATH_RULES = (trend_underwater_overlap, trend_underwater_margins, trend_upside_overlap)
