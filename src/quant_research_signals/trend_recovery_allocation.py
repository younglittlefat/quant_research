"""Close-observed Round 67 recovery, hedge, risk, and allocation hypotheses."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, _budget_limited, _budget_trace, calculate_trend_targets,
    _capped_waterfill, _empty, _risk_feasible_step, _strength_tilt,
    trend58_parent, _valid,
)


def _add_unheld(view, day, parent, chosen, *, slot=None):
    """Preserve every parent leg and spend only feasible unused capacity."""
    q = _empty(view)
    added = chosen & parent.eq(0)
    if not added.any():
        return parent, {'added_count': 0, 'risk_feasible_increment': 0.}
    inverse = 1 / view['sigma'].loc[day, added]
    require(np.isfinite(inverse).all() and inverse.gt(0).all(), 'invalid overlay sigma')
    q.loc[added] = inverse / inverse.sum()
    upper = min(max(0., .75 - float(parent.sum())),
                float((.1875 / q.loc[added]).min()))
    if slot is not None:
        upper = min(upper, slot)
    step = _risk_feasible_step(view, day, parent, q, upper) if upper > 0 else 0.
    target = parent + step * q
    return target, {'added_count': int(added.sum()), 'risk_feasible_increment': step,
                    'overlay_upper_before_risk': upper}


def _recovery(view, day, *, require_short):
    parent, _, parent_ready, _ = trend58_parent(view, day)
    prices = view['prices'].loc[:day].tail(253)
    chosen = pd.Series(False, index=SYMBOLS)
    if len(prices) != 253:
        return parent, {'history_ready_count': 0, 'eligible_count': 0,
                        'added_count': 0, 'risk_feasible_increment': 0.}
    history_ready = np.isfinite(prices).all() & prices.gt(0).all()
    momentum252 = prices.iloc[-1] / prices.iloc[0] - 1
    momentum63 = prices.iloc[-1] / prices.iloc[-64] - 1
    momentum21 = prices.iloc[-1] / prices.iloc[-22] - 1
    chosen = (parent.eq(0) & parent_ready & history_ready &
              np.isfinite(view['sigma'].loc[day]) & view['sigma'].loc[day].gt(0) &
              momentum252.le(0) & momentum63.gt(0))
    if require_short:
        chosen &= momentum21.gt(0)
    target, facts = _add_unheld(view, day, parent, chosen)
    return target, {**facts, 'parent_gross': float(parent.sum()),
                    'history_ready_count': int(history_ready.sum()),
                    'eligible_count': int(chosen.sum()),
                    'candidate_gross': float(target.sum())}


def trend_long_decline_recovery(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _recovery(view, day, require_short=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_recovery_no_short_gate(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _recovery(view, day, require_short=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _hedge(view, day, *, reverse):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    if not len(held):
        return parent, {'parent_gross': 0., 'history_ready': False,
                        'added_count': 0, 'risk_feasible_increment': 0.}
    history = view['returns'].loc[:day].tail(63)
    require(len(history) == 63 and history[held].notna().all().all() and
            np.isfinite(history[held]).all().all(), 'parent hedge history incomplete')
    portfolio = history[held].to_numpy() @ parent.loc[held].to_numpy()
    require(np.isfinite(portfolio).all(), 'parent hedge portfolio return nonfinite')
    # An exactly constant nonzero portfolio has no shock ordering. np.var can
    # produce a tiny positive residue after floating-point mean subtraction.
    if np.all(portfolio == portfolio[0]):
        variance = 0.
    else:
        with np.errstate(over='ignore', invalid='ignore'):
            variance = float(np.var(portfolio, ddof=1))
        require(np.isfinite(variance) and variance >= 0,
                'parent hedge portfolio variance nonfinite')
    if variance == 0:
        return parent, {'parent_gross': float(parent.sum()), 'history_ready': True,
                        'portfolio_variance': variance, 'added_count': 0,
                        'risk_feasible_increment': 0.}
    order = np.argsort(-portfolio if reverse else portfolio, kind='stable')[:13]
    unheld = parent.eq(0) & _valid(view, day) & np.isfinite(view['sigma'].loc[day])
    unheld &= history.notna().all() & np.isfinite(history).all()
    chosen = pd.Series(False, index=SYMBOLS)
    for code in unheld.index[unheld]:
        leg = history[code].to_numpy()
        covariance = float(np.cov(leg, portfolio, ddof=1)[0, 1])
        mean_tail = float(leg[order].mean())
        chosen[code] = bool(mean_tail > 0 and (covariance > 0 if reverse else covariance < 0))
    target, facts = _add_unheld(view, day, parent, chosen, slot=.1875)
    return target, {**facts, 'parent_gross': float(parent.sum()),
                    'history_ready': True, 'portfolio_variance': variance,
                    'tail_dates': [str(day.date()) for day in history.index[order]],
                    'eligible_count': int(chosen.sum()),
                    'candidate_gross': float(target.sum())}


def trend_tail_hedge_overlay(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _hedge(view, day, reverse=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_tail_hedge_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _hedge(view, day, reverse=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_tail_hedge_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, facts = _hedge(view, day, reverse=False)
        parent, _, _, _ = trend58_parent(view, day)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _reverse_side_cap(view, day, *, downside):
    parent, parent_facts = _strength_tilt(view, day, factor=lambda rank: 2-rank)
    held = parent.index[parent.gt(0)]
    if not len(held):
        return parent, {**parent_facts, 'side_sigma21': 0., 'risk_factor': 1.}
    history = view['returns'].loc[:day, held].tail(21)
    require(len(history) == 21 and history.notna().all().all() and
            np.isfinite(history).all().all(), '21-session side risk history incomplete')
    portfolio = history.to_numpy() @ parent.loc[held].to_numpy()
    side = np.minimum(portfolio, 0.) if downside else np.maximum(portfolio, 0.)
    sigma = float(np.sqrt(252 * 2 * np.mean(side ** 2)))
    require(np.isfinite(sigma), 'nonfinite side risk')
    factor = min(1., .045 / sigma) if sigma > 0 else 1.
    return parent * factor, {**parent_facts, 'parent_gross': float(parent.sum()),
                             'side_sigma21': sigma, 'risk_factor': factor,
                             'side': 'downside' if downside else 'upside'}


def trend_reverse_downside_cap(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _reverse_side_cap(view, day, downside=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_reverse_upside_cap(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _reverse_side_cap(view, day, downside=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _equity_slot(view, day, *, redeploy):
    parent, _, _, _ = trend58_parent(view, day)
    equities = list(SYMBOLS[:3])
    gross_equity = float(parent.loc[equities].sum())
    if gross_equity <= .1875:
        return parent, {'equity_gross_before': gross_equity,
                        'equity_gross_after': gross_equity, 'released_gross': 0.,
                        'redistributed_gross_before_risk': 0.}
    target = parent.copy()
    target.loc[equities] *= .1875 / gross_equity
    released = gross_equity - .1875
    redistributed = 0.
    if redeploy:
        commodities = parent.loc[list(SYMBOLS[3:])]
        held = commodities[commodities.gt(0)]
        if len(held):
            before = float(held.sum())
            target_gross = min(before + released, len(held) * .1875)
            target.loc[held.index] = _capped_waterfill(held, target_gross)
            redistributed = float(target.loc[held.index].sum()) - before
    target = live_risk_cap(target, view, day)
    return target, {'equity_gross_before': gross_equity,
                    'equity_gross_after': float(target.loc[equities].sum()),
                    'released_gross': released,
                    'redistributed_gross_before_risk': redistributed,
                    'parent_gross': float(parent.sum()),
                    'candidate_gross': float(target.sum())}


def trend_equity_slot_redeploy(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _equity_slot(view, day, redeploy=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_equity_slot_cash(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _equity_slot(view, day, redeploy=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _amount_decay(view, day, *, recent):
    returns = view['returns'].loc[:day].tail(63)
    amount = view['amount'].loc[:day].tail(63)
    chosen = pd.Series(False, index=SYMBOLS)
    if len(returns) != 63:
        return chosen, {'history_ready': False, 'eligible_count': 0}
    finite = (returns.notna().all() & np.isfinite(returns).all() &
              amount.notna().all() & np.isfinite(amount).all() & amount.ge(0).all())
    eligible = _valid(view, day) & np.isfinite(view['sigma'].loc[day]) & finite
    age = np.arange(62, -1, -1) if recent else np.arange(63)
    decay = pd.Series(np.exp2(-age / 21), index=returns.index)
    weighted_amount = amount.mul(decay, axis=0)
    denominator = weighted_amount.sum()
    score = (weighted_amount * returns).sum() / denominator.where(denominator.gt(0))
    eligible &= denominator.gt(0) & np.isfinite(score)
    chosen = eligible & score.gt(0)
    return chosen, {'history_ready': True, 'eligible_count': int(eligible.sum()),
                    'selected_count': int(chosen.sum()),
                    'decay_signal': score.loc[eligible].to_dict()}


def trend_amount_recency(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, facts = _amount_decay(view, day, recent=True)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_amount_reverse_decay(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, facts = _amount_decay(view, day, recent=False)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)
