"""Market participation and downside confirmation rules on the existing 29-ETF PIT carrier.

Pure target formation only. The current R82 opponent, source domain, formation
clock, and account execution remain owned by the existing trend runtime.
"""

import numpy as np

from quant_research_signals.trend_growth import NINE_SYMBOLS
from quant_research_signals.trend_listed_industries import (
    FUTURE_CHEMICAL, FUTURE_METAL, METAL, _parent, _run, _score,
    _single, _zeros, metal_equity_decision,
)


INDUSTRIAL = (FUTURE_METAL, FUTURE_CHEMICAL)
NONINDUSTRIAL = tuple(code for code in NINE_SYMBOLS if code not in INDUSTRIAL)
METAL_GROUP = '000819.SH'


def _opponent(state, day):
    target, _, winner, _, _ = metal_equity_decision(state, day)
    return target, winner


def _window(state, day, members, length):
    prices = state['prices'].loc[:day, list(members)].tail(length + 1)
    if (len(prices) != length + 1 or not np.isfinite(prices.to_numpy()).all()
            or not prices.gt(0).all().all()):
        return None
    return prices


def _participation(state, day, *, positive_days):
    incumbent, winner = _opponent(state, day)
    if winner not in INDUSTRIAL:
        return incumbent, {'trigger': False, 'commodity_parent': winner}
    history = _window(state, day, (winner,), 63)
    count = int(np.log(history[winner]).diff().iloc[1:].gt(0).sum()) if history is not None else 0
    recent = _score(state, day, 20, winner)
    keep = count >= 32 if positive_days else recent is not None and recent > 0
    target = incumbent if keep else _parent(state, day)[0]
    return target, {'trigger': not keep, 'commodity_parent': winner,
                    'positive_days_63': count, 'history_ready': history is not None}


def trend_commodity_participation(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _participation(state, day, positive_days=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_commodity_recent_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _participation(state, day, positive_days=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _breadth(state, day, *, exclude_metals):
    incumbent, winner = _opponent(state, day)
    if winner not in INDUSTRIAL:
        return incumbent, {'trigger': False, 'commodity_parent': winner}
    groups = {key: members for key, members in state['groups'].items()
              if not exclude_metals or key != METAL_GROUP}
    mature = positive = 0
    for members in groups.values():
        ready = [code for code in members if _score(state, day, 126, code) is not None]
        if not ready:
            continue
        mature += 1
        positive += int(np.mean([_score(state, day, 126, code) for code in ready]) > 0
                        and np.mean([_score(state, day, 20, code) for code in ready]) > 0)
    keep = mature >= 6 and 2 * positive > mature
    target = incumbent if keep else _parent(state, day)[0]
    return target, {'trigger': not keep, 'commodity_parent': winner,
                    'mature_groups': mature, 'joint_positive_groups': positive}


def trend_industry_demand_confirmation(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _breadth(state, day, exclude_metals=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_industry_demand_all_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _breadth(state, day, exclude_metals=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _hedge(state, day, *, conditional):
    incumbent, winner = _opponent(state, day)
    if winner not in INDUSTRIAL:
        return incumbent, {'trigger': False, 'commodity_parent': winner}
    _, candidates = loss_day_hedge_candidates(state, day, winner)
    eligible = [row for row in candidates if row[1] >= 0]
    if not eligible:
        return incumbent, {'trigger': False, 'commodity_parent': winner,
                           'common_ready': len(candidates), 'eligible_hedges': 0}
    score_index = 1 if conditional else 2
    pool = eligible if conditional else candidates
    selected = sorted(pool, key=lambda row: (-row[score_index], row[0]))[0][0]
    return .5 * incumbent + .5 * _single(selected), {
        'trigger': True, 'commodity_parent': winner,
        'common_ready': len(candidates), 'eligible_hedges': len(eligible),
        'selected_hedge': selected}


def loss_day_hedge_candidates(state, day, held, *, deepest_half=False):
    """Return the held asset's loss-day count and each mature partner's scores."""
    history = _window(state, day, (held,), 63)
    if history is None:
        return 0, []
    held_returns = np.log(history[held]).diff().iloc[1:]
    losses = held_returns.loc[held_returns.lt(0)]
    loss_count = len(losses)
    if loss_count < 10:
        return loss_count, []
    # Losses are in market-session order, so stable sorting breaks ties by date.
    deep_days = (losses.sort_values(kind='stable').index[:(loss_count + 1) // 2]
                 if deepest_half else None)
    candidates = []
    for code in NONINDUSTRIAL:
        slow = _score(state, day, 126, code)
        if slow is None or slow <= 0:
            continue
        partner = _window(state, day, (code,), 63)
        if partner is None:
            continue
        returns = np.log(partner[code]).diff().iloc[1:]
        conditional_mean = float(returns.loc[losses.index].mean())
        scores = (code, conditional_mean, slow)
        if deep_days is not None:
            scores += (float(returns.loc[deep_days].mean()),)
        candidates.append(scores)
    return loss_count, candidates


def trend_commodity_conditional_hedge(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _hedge(state, day, conditional=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_commodity_raw_hedge_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _hedge(state, day, conditional=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _risk_budget(state, day, *, downside):
    incumbent, winner = _opponent(state, day)
    if winner not in INDUSTRIAL:
        return incumbent, {'trigger': False, 'commodity_parent': winner}
    held = tuple(incumbent.index[incumbent.gt(0)])
    yard_prices = _window(state, day, NINE_SYMBOLS, 63)
    held_prices = _window(state, day, held, 63)
    if yard_prices is None or held_prices is None:
        return incumbent, {'trigger': False, 'commodity_parent': winner,
                           'history_ready': False}
    yard = np.log(yard_prices).diff().iloc[1:].mean(axis=1).to_numpy()
    own = np.log(held_prices).diff().iloc[1:].to_numpy() @ incumbent.loc[list(held)].to_numpy()
    if downside:
        yard, own = np.minimum(yard, 0.), np.minimum(own, 0.)
    yard_rms = float(np.sqrt(np.mean(yard ** 2)))
    own_rms = float(np.sqrt(np.mean(own ** 2)))
    fraction = .5 + .5 * min(1., yard_rms / own_rms) if own_rms > 0 else 1.
    return fraction * incumbent, {'trigger': fraction < 1, 'commodity_parent': winner,
                                  'history_ready': True, 'incumbent_rms': own_rms,
                                  'yardstick_rms': yard_rms, 'funded_fraction': fraction}


def trend_offensive_excess_downside_budget(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _risk_budget(state, day, downside=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_offensive_total_rms_budget_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _risk_budget(state, day, downside=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _sustained_wealth(state, day, *, peak_filter):
    units = {code: (code,) for code in NINE_SYMBOLS}
    units.update(state['groups'])
    eligible = []
    for key, members in units.items():
        ready = tuple(code for code in members if _score(state, day, 126, code) is not None)
        if not ready:
            continue
        history = _window(state, day, ready, 126)
        if history is None:
            continue
        logwealth = np.log(history).mean(axis=1).to_numpy()
        long = float(logwealth[-1] - logwealth[0])
        recent = float(logwealth[-1] - logwealth[-21])
        if long <= 0 or recent <= 0:
            continue
        median_gain = float(np.median(np.diff(logwealth[-121::20])))
        if median_gain <= 0:
            continue
        distance = float(logwealth[-63:].max() - logwealth[-1])
        eligible.append((key, ready, median_gain, distance))
    pool = [row for row in eligible if not peak_filter or row[3] <= row[2]]
    selected = sorted(pool, key=lambda row: (-row[2], row[0]))[0] if pool else None
    target = _zeros()
    if selected is not None:
        target.loc[list(selected[1])] = 1. / len(selected[1])
    return target, {'eligible_units': len(eligible), 'peak_ready_units': len(pool),
                    'selected_unit': selected[0] if selected else None}


def trend_sustained_market_wealth(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _sustained_wealth(state, day, peak_filter=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_sustained_no_peak_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _sustained_wealth(state, day, peak_filter=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


MARKET_CONFIRMATION_RULES = (
    trend_commodity_participation, trend_commodity_recent_control,
    trend_industry_demand_confirmation, trend_industry_demand_all_control,
    trend_commodity_conditional_hedge, trend_commodity_raw_hedge_control,
    trend_offensive_excess_downside_budget, trend_offensive_total_rms_budget_control,
    trend_sustained_market_wealth, trend_sustained_no_peak_control,
)
