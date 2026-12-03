"""Use observed changes in the original trend portfolio at each cohort's anchors."""

import numpy as np
import pandas as pd

from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_horizon_allocation import AGRICULTURE, EQUITY, GOLD, INDUSTRIAL
from quant_research_signals.trend_recovery_allocation import _add_unheld
from quant_research_signals.trend_spiral import SYMBOLS, calculate_trend_targets, _empty, trend58_parent


GROUPS = (EQUITY, GOLD, INDUSTRIAL, AGRICULTURE)


def _profitable_and_rising(exited, profitable, rising):
    return exited & profitable & rising


def _any_exit(exited, profitable, rising):
    return exited


def _profitable_exit(exited, profitable, rising):
    return exited & profitable


def _exit_extension(values, select, *, role, policy_config_sha256, source_gate_sha256):
    previous = pd.Series(0., index=SYMBOLS)
    entry_price = pd.Series(np.nan, index=SYMBOLS)
    previous_price = entry_price.copy()

    def rule(view, day):
        nonlocal previous, previous_price
        parent, _, _, _ = trend58_parent(view, day)
        close = view['prices'].loc[day]
        sigma = view['sigma'].loc[day]
        held = parent.gt(0)
        was_held = previous.gt(0)
        exited = was_held & ~held
        ready = (np.isfinite(sigma) & sigma.gt(0) & np.isfinite(close)
                 & np.isfinite(previous_price) & np.isfinite(entry_price))
        eligible = exited & ready
        profitable = close.gt(entry_price)
        rising = close.gt(previous_price)
        chosen = select(eligible, profitable, rising)
        # Keep each requested extension at or below its last parent target.
        # All eligible exits belonged to the parent at the preceding anchor.
        slot = 0.
        if chosen.any():
            inverse = 1. / sigma[chosen]
            fractions = inverse / inverse.sum()
            slot = float((previous[chosen] / fractions).min())
        target, facts = _add_unheld(view, day, parent, chosen, slot=slot)
        facts.update(parent_gross=float(parent.sum()), eligible_exits=int(eligible.sum()),
                     profitable_exits=int((eligible & profitable).sum()),
                     profitable_rising_exits=int((eligible & profitable & rising).sum()),
                     chosen_exits=list(chosen.index[chosen]), prior_target_budget=slot)
        entry_price.loc[~held] = np.nan
        entering = held & ~was_held
        entry_price.loc[entering] = close[entering]
        previous_price = close.copy()
        previous = parent.copy()
        return target, facts

    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_profitable_exit_extension(values, *, role='candidate', policy_config_sha256='',
                                    source_gate_sha256=''):
    return _exit_extension(values, _profitable_and_rising, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def trend_extend_all_exits(values, *, role='control', policy_config_sha256='',
                           source_gate_sha256=''):
    return _exit_extension(values, _any_exit, role=role, policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def trend_extend_profitable_exits(values, *, role='control', policy_config_sha256='',
                                  source_gate_sha256=''):
    return _exit_extension(values, _profitable_exit, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def _outside_group_support(view, day):
    """Count other mature economic groups with a strict majority of rising legs."""
    prices = view['prices'].loc[:day].tail(21)
    eligible = pd.Series(False, index=SYMBOLS)
    positive = eligible.copy()
    if len(prices) == 21:
        eligible = np.isfinite(prices).all() & prices.gt(0).all()
        positive = eligible & prices.iloc[-1].gt(prices.iloc[0])
    votes = []
    for group in GROUPS:
        members = list(group)
        count = int(eligible[members].sum())
        votes.append(None if count == 0 else 2 * int(positive[members].sum()) > count)
    available = pd.Series(0, index=SYMBOLS, dtype=int)
    supporters = available.copy()
    for index, group in enumerate(GROUPS):
        outside = [vote for j, vote in enumerate(votes) if j != index and vote is not None]
        available.loc[list(group)] = len(outside)
        supporters.loc[list(group)] = sum(outside)
    return available, supporters


def _exclude_entries(view, day, parent, excluded):
    return live_risk_cap(parent.mask(excluded, 0.), view, day) if excluded.any() else parent


def _confirmed_target(view, day, parent, entering, mature, supporting):
    reject = entering & mature.ge(2) & (2 * supporting).le(mature)
    return _exclude_entries(view, day, parent, reject)


def _nonmajority_target(view, day, parent, entering, mature, supporting):
    reject = entering & mature.ge(2) & (2 * supporting).gt(mature)
    return _exclude_entries(view, day, parent, reject)


def _confirmed_budget(view, day, parent, entering, mature, supporting):
    confirmed = _confirmed_target(view, day, parent, entering, mature, supporting)
    gross = float(parent.sum())
    return parent * (float(confirmed.sum()) / gross) if gross else _empty(view)


def _new_entry_policy(values, allocate, *, role, policy_config_sha256, source_gate_sha256):
    previous = pd.Series(False, index=SYMBOLS)

    def rule(view, day):
        nonlocal previous
        parent, _, _, _ = trend58_parent(view, day)
        active = parent.gt(0)
        entering = active & ~previous
        mature, supporting = _outside_group_support(view, day)
        target = allocate(view, day, parent, entering, mature, supporting)
        qualified = entering & mature.ge(2)
        confirmed = qualified & (2 * supporting).gt(mature)
        previous = active.copy()
        return target, {'entering': list(entering.index[entering]),
                        'with_quorum': list(qualified.index[qualified]),
                        'confirmed': list(confirmed.index[confirmed]),
                        'other_mature_groups': mature.to_dict(),
                        'other_supporting_groups': supporting.to_dict(),
                        'parent_gross': float(parent.sum()), 'target_gross': float(target.sum())}

    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_confirm_new_entries(values, *, role='candidate', policy_config_sha256='',
                              source_gate_sha256=''):
    return _new_entry_policy(values, _confirmed_target, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_counterconfirm_new_entries(values, *, role='control', policy_config_sha256='',
                                     source_gate_sha256=''):
    return _new_entry_policy(values, _nonmajority_target, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_new_entry_budgeted_parent(values, *, role='control', policy_config_sha256='',
                                    source_gate_sha256=''):
    return _new_entry_policy(values, _confirmed_budget, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


ENTRY_EXIT_RULES = (
    trend_profitable_exit_extension, trend_extend_all_exits, trend_extend_profitable_exits,
    trend_confirm_new_entries, trend_counterconfirm_new_entries, trend_new_entry_budgeted_parent,
)
