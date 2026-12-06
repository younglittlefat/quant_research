"""Round 86 formation rules on the admitted 29-ETF carrier."""

import numpy as np

from quant_research_signals.trend_held_commodity_protection import (
    held_commodity_parent, held_commodity_protection,
)
from quant_research_signals.trend_industry_rotation import equal_target
from quant_research_signals.trend_listed_industries import (
    METAL, SYMBOLS, calculate_listed_targets, metal_equity_decision,
)
from quant_research_signals.trend_market_confirmation import loss_day_hedge_candidates
from quant_research_signals.trend_opportunity_followup import positive_market_units


def _half_hedge(incumbent, selected):
    return .5 * incumbent + .5 * equal_target(SYMBOLS, (selected,)) if selected else incumbent


def trend_held_hedge_turnover_buffer(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Keep a qualifying hedge across adjacent formations within the fixed buffer."""
    previous = None

    def policy(state, day):
        nonlocal previous
        incumbent, parent, actual_holding = held_commodity_parent(state, day)
        loss_count, rows = loss_day_hedge_candidates(state, day, parent) if actual_holding else (0, [])
        eligible = {code: mean for code, mean, _ in rows if mean >= 0}
        leader = min(eligible, key=lambda code: (-eligible[code], code)) if eligible else None
        selected = leader
        old_partner = previous[1] if previous is not None and previous[0] == parent else None
        improvement = None
        if old_partner in eligible:
            improvement = (eligible[leader] - eligible[old_partner]) * loss_count
            if improvement < .01:
                selected = old_partner
        previous = (parent, selected) if selected else None
        return _half_hedge(incumbent, selected), {
            'actual_q_holding': actual_holding, 'commodity_parent': parent, 'loss_days': loss_count,
            'eligible_hedges': len(eligible), 'unbuffered_hedge': leader, 'previous_hedge': old_partner,
            'selected_hedge': selected, 'conditional_improvement': improvement,
            'buffered': selected != leader,
        }

    return calculate_listed_targets(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _deep_loss_hedge(state, day):
    incumbent, parent, actual_holding = held_commodity_parent(state, day)
    loss_count, rows = (loss_day_hedge_candidates(state, day, parent, deepest_half=True)
                        if actual_holding else (0, []))
    eligible = {code: deep for code, mean, _, deep in rows if mean >= 0 and deep >= 0}
    selected = min(eligible, key=lambda code: (-eligible[code], code)) if eligible else None
    return _half_hedge(incumbent, selected), {
        'actual_q_holding': actual_holding, 'commodity_parent': parent, 'loss_days': loss_count,
        'deep_loss_days': (loss_count + 1) // 2 if loss_count >= 10 else 0,
        'eligible_hedges': len(eligible), 'selected_hedge': selected,
        'selected_deep_loss_mean': eligible.get(selected),
    }


def trend_held_hedge_deep_loss(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _deep_loss_hedge, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _select_market_unit(rows):
    selected = min(rows, key=lambda row: (-row[2], row[0])) if rows else None
    return (equal_target(SYMBOLS, selected[1] if selected else ()),
            selected[0] if selected else None)


def _unit_log_path(state, day, members, sessions):
    # Membership already requires 127 consecutive observed closes through day.
    prices = state['prices'].loc[:day, list(members)].tail(sessions)
    return np.log(prices).mean(axis=1).to_numpy()


def _path_efficiency(state, day):
    rows = positive_market_units(state, day)
    efficiencies = {}
    for key, members, slow in rows:
        path = _unit_log_path(state, day, members, 127)
        distance = float(np.abs(np.diff(path)).sum())
        if np.isfinite(distance) and distance > 0:
            efficiencies[key] = slow / distance
    median = float(np.median(list(efficiencies.values()))) if efficiencies else None
    eligible = [row for row in rows if row[0] in efficiencies and efficiencies[row[0]] >= median]
    target, selected = _select_market_unit(eligible)
    return target, {'price_ready': len(rows), 'eligible_units': len(eligible), 'selected_unit': selected,
                    'median_efficiency': median, 'selected_efficiency': efficiencies.get(selected)}


def trend_offensive_path_efficiency(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _path_efficiency, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _drawdown_reclaim(state, day):
    rows = positive_market_units(state, day)
    reclaim = {}
    for key, members, _ in rows:
        path = _unit_log_path(state, day, members, 64)
        anchor = path[-21]
        prior_peak = path[:-21].max()
        drop = prior_peak - anchor
        if drop > 0 and path[-1] - anchor >= .5 * drop:
            reclaim[key] = float((path[-1] - anchor) / drop)
    eligible = [row for row in rows if row[0] in reclaim]
    target, selected = _select_market_unit(eligible or rows)
    return target, {'price_ready': len(rows), 'eligible_units': len(eligible),
                    'selected_unit': selected, 'selected_reclaim': reclaim.get(selected)}


def trend_offensive_drawdown_reclaim(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _drawdown_reclaim, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _held_equity_loss_hedge(state, day):
    incumbent, _, parent, _, confirmed = metal_equity_decision(state, day)
    actual_holding = confirmed and incumbent[METAL] == 1.0 and incumbent.sum() == 1.0
    if not actual_holding:
        target, facts = held_commodity_protection(state, day)
        return target, {**facts, 'actual_equity_holding': False}
    loss_count, rows = loss_day_hedge_candidates(state, day, METAL)
    eligible = {code: mean for code, mean, _ in rows if mean >= 0}
    selected = min(eligible, key=lambda code: (-eligible[code], code)) if eligible else None
    return _half_hedge(incumbent, selected), {
        'actual_equity_holding': True, 'actual_q_holding': False, 'commodity_parent': parent,
        'hedge_trigger': selected is not None, 'condition_asset': METAL, 'loss_days': loss_count,
        'eligible_hedges': len(eligible), 'selected_hedge': selected,
    }


def trend_held_equity_loss_hedge(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _held_equity_loss_hedge, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


OFFENSIVE_PROTECTION_RULES = (
    trend_held_hedge_turnover_buffer,
    trend_held_hedge_deep_loss,
    trend_offensive_path_efficiency,
    trend_offensive_drawdown_reclaim,
    trend_held_equity_loss_hedge,
)
