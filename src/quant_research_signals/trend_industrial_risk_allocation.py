"""Industrial risk budgets and regional offense on the admitted 29-ETF clock."""

from functools import partial

import numpy as np

from quant_research_signals.trend_conditional_confirmation import (
    LOCAL_EQUITY, OVERSEAS_EQUITY, _commodity_jump, _equity_challenger,
)
from quant_research_signals.trend_growth import GOLD
from quant_research_signals.trend_held_commodity_protection import held_commodity_protection
from quant_research_signals.trend_industry_rotation import equal_target
from quant_research_signals.trend_listed_industries import (
    FUTURE_CHEMICAL, FUTURE_METAL, SYMBOLS, _score, _single, _zeros, calculate_listed_targets,
)
from quant_research_signals.trend_offensive_protection import _deep_loss_hedge
from quant_research_signals.trend_opportunity_followup import _run as calculate_listed_amount_targets
from quant_research_signals.trend_opportunity_followup import _window


REGIONS = {'L': LOCAL_EQUITY, 'U': OVERSEAS_EQUITY[:2], 'J': OVERSEAS_EQUITY[2:]}
REPLACEMENT_SLEEVES = {'L': LOCAL_EQUITY, 'O': OVERSEAS_EQUITY, 'G': (GOLD,)}


def _group_momentum(state, day, length, codes):
    scores = [_score(state, day, length, code) for code in codes]
    if any(score is None for score in scores):
        return None
    return float(np.mean(scores))


def _positive_trend(state, day, codes):
    slow = _group_momentum(state, day, 126, codes)
    fast = _group_momentum(state, day, 20, codes)
    return slow is not None and fast is not None and min(slow, fast) > 0.


def _replacement_sleeves(state, day):
    slow = {key: _group_momentum(state, day, 126, codes) for key, codes in REPLACEMENT_SLEEVES.items()}
    fast = {key: _group_momentum(state, day, 20, codes) for key, codes in REPLACEMENT_SLEEVES.items()}
    if any(value is None for value in (*slow.values(), *fast.values())):
        return None, ()
    active = tuple(key for key in REPLACEMENT_SLEEVES if min(slow[key], fast[key]) > 0.)
    if len(active) < 2:
        return None, active
    basket = sum(equal_target(SYMBOLS, REPLACEMENT_SLEEVES[key]) for key in active) / len(active)
    return basket, active


def _unhedged_sleeves(state, day, *, fund_sleeves):
    parent, facts = _deep_loss_hedge(state, day)
    if not facts['actual_q_holding'] or facts['selected_hedge'] is not None:
        return parent, facts
    commodity = facts['commodity_parent']
    if _window(state, day, (commodity,), 63) is None:
        return parent, facts
    basket, sleeves = _replacement_sleeves(state, day)
    if basket is None:
        return parent, {**facts, 'replacement_sleeves': sleeves, 'replacement_applied': False}
    target = .5 * parent
    if fund_sleeves:
        target += .5 * basket
    return target, {**facts, 'replacement_sleeves': sleeves, 'replacement_applied': True,
                    'replacement_funded': fund_sleeves}


def trend_unhedged_regional_sleeves(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_unhedged_sleeves, fund_sleeves=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_unhedged_half_cash_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_unhedged_sleeves, fund_sleeves=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _worst_holding_losses(paths, *, measure_drawdown):
    if measure_drawdown:
        peaks = np.maximum.accumulate(paths, axis=1)
        losses = (1. - paths / peaks).max(axis=1)
    else:
        losses = np.maximum(0., 1. - paths[:, -1])
    return float(np.sort(losses)[-3:].mean())


def _holding_budget(state, day, *, measure_drawdown):
    parent, facts = _deep_loss_hedge(state, day)
    if not facts['actual_q_holding']:
        return parent, facts
    commodity, hedge = facts['commodity_parent'], facts['selected_hedge']
    if hedge is None:
        basket, sleeves = _replacement_sleeves(state, day)
    else:
        basket, sleeves = _single(hedge), ()
    facts = {**facts, 'replacement_sleeves': sleeves, 'holding_budget_applied': False}
    if basket is None:
        return parent, facts
    members = tuple(basket.index[basket.gt(0.)])
    history = _window(state, day, (commodity, *members), 240)
    if history is None:
        return parent, facts

    # The 12 segments share boundary prices. The holdings are fixed within each segment.
    starts = np.arange(12) * 20
    segments = history.to_numpy()[starts[:, None] + np.arange(21)]
    paths = segments / segments[:, :1]
    commodity_paths = paths[:, :, 0]
    basket_paths = paths[:, :, 1:] @ basket.loc[list(members)].to_numpy()
    limit = _worst_holding_losses(basket_paths, measure_drawdown=measure_drawdown) + .02
    losses = {weight: _worst_holding_losses(
        weight * commodity_paths + (1. - weight) * basket_paths, measure_drawdown=measure_drawdown)
        for weight in (.25, .50, .75)}
    weight = max((weight for weight, loss in losses.items() if loss <= limit), default=.25)
    return weight * _single(commodity) + (1. - weight) * basket, {
        **facts, 'holding_budget_applied': True, 'commodity_weight': weight,
        'holding_loss_limit': limit, 'holding_loss_score': losses[weight],
        'holding_loss_over_limit': losses[weight] > limit,
    }


def trend_commodity_holding_drawdown_budget(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_holding_budget, measure_drawdown=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_commodity_holding_endpoint_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_holding_budget, measure_drawdown=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _equity_momentum(state, day, length):
    local = _group_momentum(state, day, length, LOCAL_EQUITY)
    overseas = _group_momentum(state, day, length, OVERSEAS_EQUITY)
    return None if local is None or overseas is None else .5 * (local + overseas)


def _relative_limit(state, day, *, require_earlier):
    parent, facts = _deep_loss_hedge(state, day)
    if not facts['actual_q_holding'] or facts['selected_hedge'] is not None:
        return parent, facts
    commodity = facts['commodity_parent']
    equity_slow, gold_slow = _equity_momentum(state, day, 126), _score(state, day, 126, GOLD)
    if (equity_slow is None or gold_slow is None or min(equity_slow, gold_slow) <= 0.
            or _score(state, day, 126, commodity) is None):
        return parent, facts
    calendar = state['prices'].index
    earlier = calendar[calendar.get_loc(day) - 20]
    recent = (_equity_momentum(state, day, 20), _score(state, day, 20, GOLD), _score(state, day, 20, commodity))
    old = (_equity_momentum(state, earlier, 20), _score(state, earlier, 20, GOLD),
           _score(state, earlier, 20, commodity))
    if any(score is None for score in (*recent, *old)):
        return parent, facts
    recent_lag = min(recent[:2]) > recent[2]
    earlier_lag = min(old[:2]) > old[2]
    cap = (min(recent[:2]) > 0. and recent_lag
           and (earlier_lag or not require_earlier))
    facts = {**facts, 'recent_relative_lag': recent_lag, 'earlier_relative_lag': earlier_lag,
             'relative_limit_applied': cap}
    if not cap:
        return parent, facts
    equity = .5 * (equal_target(SYMBOLS, LOCAL_EQUITY) + equal_target(SYMBOLS, OVERSEAS_EQUITY))
    return .25 * parent + .375 * equity + .375 * _single(GOLD), facts


def trend_commodity_two_block_relative_limit(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_relative_limit, require_earlier=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_commodity_recent_relative_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_relative_limit, require_earlier=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _regional_leaders(state, day, *, prefer_weaker_half):
    calendar = state['prices'].index
    position = calendar.get_loc(day)
    scores = {}
    for key, members in REGIONS.items():
        if position < 126 or _group_momentum(state, day, 126, members) is None:
            continue
        earlier = _group_momentum(state, calendar[position - 63], 63, members)
        later = _group_momentum(state, day, 63, members)
        recent = _group_momentum(state, day, 20, members)
        if all(score is not None and score > 0. for score in (earlier, later, recent)):
            scores[key] = min(earlier, later) if prefer_weaker_half else earlier + later
    ranked = sorted(scores, key=lambda key: (-scores[key], key))
    gold = _positive_trend(state, day, (GOLD,))
    facts = {'eligible_regions': len(scores), 'selected_regions': tuple(ranked[:2]),
             'gold_eligible': gold}
    if not ranked:
        return (_single(GOLD) if gold else _zeros()), facts
    target = .75 * equal_target(SYMBOLS, REGIONS[ranked[0]])
    if len(ranked) >= 2:
        target += .25 * equal_target(SYMBOLS, REGIONS[ranked[1]])
    elif gold:
        target += .25 * _single(GOLD)
    return target, facts


def trend_regional_weak_half_leaders(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_regional_leaders, prefer_weaker_half=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_regional_total_momentum_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_regional_leaders, prefer_weaker_half=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _repair_events(state, day, code):
    amounts = state['amount'].loc[:day, code].tail(84)
    if len(amounts) != 84 or not (amounts.gt(0.) & np.isfinite(amounts)).all():
        return 0, 0
    prices = state['prices'].loc[amounts.index, code].to_numpy()
    observed = amounts.to_numpy()
    events = repaired = 0
    last = -3
    for i in range(21, 82):
        if (i - last >= 3 and prices[i] < prices[i - 1]
                and observed[i] > np.median(observed[i - 20:i])):
            events += 1
            repaired += int(prices[i + 2] >= prices[i - 1])
            last = i
    return events, repaired


def _equity_repair(state, day, *, require_repair):
    prices, common, repaired = [], [], []
    counts = {}
    for region, codes in REGIONS.items():
        for code in codes:
            if not _positive_trend(state, day, (code,)):
                continue
            row = (code, region, _score(state, day, 126, code))
            prices.append(row)
            events, recoveries = counts[code] = _repair_events(state, day, code)
            if events >= 5:
                common.append(row)
                if 2 * recoveries > events:
                    repaired.append(row)

    def rank(rows):
        return sorted(rows, key=lambda row: (-row[2], row[0]))

    pool = rank(common or prices)
    if require_repair and repaired:
        pool = rank(repaired) + pool
    gold = _positive_trend(state, day, (GOLD,))
    target = .25 * _single(GOLD) if gold else _zeros()
    first = pool[0] if pool else None
    second = next((row for row in pool if row[1] != first[1]), None) if first else None
    if first:
        target[first[0]] = .5 if second else .75
    if second:
        target[second[0]] = .25
    facts = {'price_pool': len(prices), 'event_pool': len(common), 'repair_pool': len(repaired),
             'gold_eligible': gold}
    for label, leg in (('primary', first), ('secondary', second)):
        if leg:
            code = leg[0]
            facts[f'{label}_equity'] = code
            facts[f'{label}_events'], facts[f'{label}_repairs'] = counts[code]
    return target, facts


def trend_equity_high_amount_repair(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_amount_targets(values, partial(_equity_repair, require_repair=True),
                                           role=role, policy_config_sha256=policy_config_sha256,
                                           source_gate_sha256=source_gate_sha256)


def trend_equity_high_amount_price_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_amount_targets(values, partial(_equity_repair, require_repair=False),
                                           role=role, policy_config_sha256=policy_config_sha256,
                                           source_gate_sha256=source_gate_sha256)


def _equity_and_jump_cash(state, day):
    equity, facts = _equity_challenger(state, day, confirm_regions=True)
    incumbent, _ = held_commodity_protection(state, day)
    if not equity.equals(incumbent):
        return equity, {**facts, 'allocation_branch': 'equity_challenge'}
    cash, cash_facts = _commodity_jump(state, day, allow_gold=False)
    return cash, {**cash_facts, 'allocation_branch': 'commodity_jump_cash'}


def _reserved_target(state, day, *, policy):
    target, facts = policy(state, day)
    return .95 * target, {**facts, 'target_scale': .95}


def trend_equity_and_commodity_jump_cash(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _equity_and_jump_cash, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_equity_and_commodity_jump_cash_95(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_reserved_target, policy=_equity_and_jump_cash),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_commodity_jump_cash_95(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    policy = partial(_commodity_jump, allow_gold=False)
    return calculate_listed_targets(values, partial(_reserved_target, policy=policy), role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _reserve_industrial_commodity_only(state, day):
    target, facts = _commodity_jump(state, day, allow_gold=False)
    held = [code for code in (FUTURE_METAL, FUTURE_CHEMICAL) if target[code] > 0.]
    if not held:
        return target, facts
    target = target.copy()
    target.loc[held] *= .95
    return target, {**facts, 'industrial_target_scale': .95}


def trend_commodity_jump_cash_industrial_95(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _reserve_industrial_commodity_only,
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


RISK_ALLOCATION_RULES = (
    trend_unhedged_regional_sleeves,
    trend_unhedged_half_cash_control,
    trend_commodity_holding_drawdown_budget,
    trend_commodity_holding_endpoint_control,
    trend_commodity_two_block_relative_limit,
    trend_commodity_recent_relative_control,
    trend_regional_weak_half_leaders,
    trend_regional_total_momentum_control,
    trend_equity_high_amount_repair,
    trend_equity_high_amount_price_control,
    trend_equity_and_commodity_jump_cash,
    trend_equity_and_commodity_jump_cash_95,
    trend_commodity_jump_cash_95,
    trend_commodity_jump_cash_industrial_95,
)
