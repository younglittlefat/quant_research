"""Conditional Round 87 rules on the original 29-ETF formation clock."""

from functools import partial

import numpy as np

from quant_research_signals.trend_growth import GOLD, GROWTH, SP500
from quant_research_signals.trend_held_commodity_protection import held_commodity_protection
from quant_research_signals.trend_industry_rotation import equal_target
from quant_research_signals.trend_listed_industries import (
    CSI300, FUTURE_CHEMICAL, FUTURE_METAL, METAL, SYMBOLS, _prepare, _score, _single,
    calculate_listed_targets,
)
from quant_research_signals.trend_market_confirmation import loss_day_hedge_candidates
from quant_research_signals.trend_offensive_protection import _deep_loss_hedge
from quant_research_signals.trend_opportunity_followup import _basket_momentum, _window
from quant_research_signals.trend_spiral import calculate_prepared_trend_targets


LOCAL_EQUITY = (CSI300, '159920.SZ')
OVERSEAS_EQUITY = (SP500, GROWTH, '513520.SH')
OVERSEAS_OPEN = (LOCAL_EQUITY[1], *OVERSEAS_EQUITY)


def _hedge_target(commodity, partner, commodity_weight=.5):
    return commodity_weight * _single(commodity) + (1. - commodity_weight) * _single(partner)


def _ranked_hedges(state, day, commodity):
    _, rows = loss_day_hedge_candidates(state, day, commodity)
    return sorted(((code, mean) for code, mean, _ in rows if mean >= 0),
                  key=lambda row: (-row[1], row[0]))


def _upside_participation(state, day):
    incumbent, facts = held_commodity_protection(state, day)
    if not facts['hedge_trigger']:
        return incumbent, facts
    commodity, partner = facts['commodity_parent'], facts['selected_hedge']
    history = _window(state, day, (commodity, partner), 63)
    if history is None:
        return incumbent, facts
    returns = history.pct_change(fill_method=None).iloc[1:].to_numpy()
    up, down = returns[:, 0] > 0, returns[:, 0] < 0
    if up.sum() < 10 or not down.any() or not np.isfinite(returns).all():
        return incumbent, facts
    equal_upside = float((.5 * returns[up, 0] + .5 * returns[up, 1]).mean())
    if equal_upside <= 0:
        return incumbent, {**facts, 'equal_weight_upside': equal_upside}

    # Stable min in the declared tie order: 50%, 75%, 25%.
    eligible = {}
    for weight in (.5, .75, .25):
        combined = weight * returns[:, 0] + (1. - weight) * returns[:, 1]
        if combined[up].mean() >= .75 * equal_upside:
            eligible[weight] = float(np.square(np.minimum(combined[down], 0.)).mean())
    weight = min(eligible, key=eligible.__getitem__)
    return _hedge_target(commodity, partner, weight), {
        **facts, 'up_days': int(up.sum()), 'down_days': int(down.sum()),
        'equal_weight_upside': equal_upside, 'commodity_weight': weight,
        'downside_semivariance': eligible[weight],
    }


def trend_hedge_upside_participation(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _upside_participation, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _metal_equity_handoff(state, day, *, adjust_market):
    incumbent, facts = held_commodity_protection(state, day)
    if (facts['commodity_parent'] != FUTURE_METAL
            or incumbent[METAL] != 1. or incumbent.sum() != 1.):
        return incumbent, facts
    history = _window(state, day, (METAL, FUTURE_METAL, CSI300), 83)
    if history is None:
        return incumbent, facts
    prices = history.to_numpy()
    stock, commodity, market = np.log(prices[1:] / prices[:-1]).T
    relative = stock - commodity
    train = market[:63]
    if train.max() == train.min():
        return incumbent, facts
    centered = train - train.mean()
    sum_squares = float(centered @ centered)
    beta = float(centered @ (relative[:63] - relative[:63].mean()) / sum_squares)
    recent_relative = float(relative[63:].sum())
    recent_market = _score(state, day, 20, CSI300)
    handoff = recent_relative - beta * recent_market if adjust_market else recent_relative
    facts = {**facts, 'market_beta': beta, 'recent_relative': recent_relative,
             'recent_market': recent_market, 'handoff_score': handoff}
    if handoff > 0:
        return incumbent, facts

    ranked = _ranked_hedges(state, day, FUTURE_METAL)
    selected = ranked[0][0] if ranked else None
    return (_hedge_target(FUTURE_METAL, selected) if selected else _single(FUTURE_METAL)), {
        **facts, 'handoff_rejected': True, 'hedge_trigger': selected is not None,
        'selected_hedge': selected,
    }


def trend_metal_equity_residual_handoff(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_metal_equity_handoff, adjust_market=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_metal_equity_raw_handoff_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_metal_equity_handoff, adjust_market=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _relative_challengers(state, day, incumbent, units):
    base_slow = _basket_momentum(state, day, incumbent, 126)
    base_recent = _basket_momentum(state, day, incumbent, 20)
    if base_slow is None or base_recent is None:
        return []
    eligible = []
    for key, codes in units.items():
        scores = [(code, _score(state, day, 126, code), _score(state, day, 20, code))
                  for code in codes]
        observed = [(code, slow, recent) for code, slow, recent in scores
                    if slow is not None and recent is not None]
        if not observed:
            continue
        members, slow, recent = zip(*observed)
        slow_mean, recent_mean = float(np.mean(slow)), float(np.mean(recent))
        if slow_mean > max(0., base_slow) and recent_mean > max(0., base_recent):
            eligible.append((key, members, slow_mean))
    return sorted(eligible, key=lambda row: (-row[2], row[0]))


def _equity_challenger(state, day, *, confirm_regions):
    incumbent, facts = held_commodity_protection(state, day)
    if abs(float(incumbent.sum()) - 1.) > 1e-12:
        return incumbent, facts
    scores = {code: _score(state, day, 20, code)
              for code in (*LOCAL_EQUITY, *OVERSEAS_EQUITY, GOLD)}
    if any(score is None for score in scores.values()):
        return incumbent, {**facts, 'regional_coverage': False}

    local = float(np.mean([scores[code] for code in LOCAL_EQUITY]))
    overseas = float(np.mean([scores[code] for code in OVERSEAS_EQUITY]))
    gold = scores[GOLD]
    confirmed = min(local, overseas) > max(gold, 0.)
    facts = {**facts, 'regional_coverage': True, 'regions_confirmed': confirmed,
             'local_m20': local, 'overseas_m20': overseas, 'gold_m20': gold}
    if confirm_regions and not confirmed:
        return incumbent, facts
    units = {**{code: (code,) for code in (*LOCAL_EQUITY, *OVERSEAS_EQUITY)}, **state['groups']}
    challengers = _relative_challengers(state, day, incumbent, units)
    if not challengers:
        return incumbent, {**facts, 'eligible_units': 0}
    key, members, _ = challengers[0]
    return equal_target(SYMBOLS, members), {
        **facts, 'eligible_units': len(challengers), 'selected_unit': key,
    }


def trend_cross_region_equity_challenger(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_equity_challenger, confirm_regions=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_equity_challenger_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_equity_challenger, confirm_regions=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _prepare_open(view):
    state = _prepare(view)
    columns = list(OVERSEAS_OPEN)
    previous = view['prices'].loc[:, columns].shift(1)
    opening = view['observed_open'].loc[:, columns]
    close = view['observed_close'].loc[:, columns]
    factor = view['observed_adj_factor'].loc[:, columns]
    valuation = view['valuation_only'].loc[:, columns]
    halt = view['opening_halts'].loc[:, columns]
    valid = (view['observed'].loc[:, columns] & previous.gt(0.) & np.isfinite(previous)
             & np.isfinite(opening) & opening.gt(0.)
             & np.isfinite(close) & close.gt(0.) & np.isfinite(factor) & factor.gt(0.)
             & valuation.eq(False) & halt.eq(False))
    adjusted_open = opening.where(valid) * factor.where(valid)
    gap = np.log(adjusted_open / previous.where(valid))
    intraday = np.log(close.where(valid) / opening.where(valid))
    finite = np.isfinite(gap) & np.isfinite(intraday)
    state.update(opening_gap=gap.where(finite), opening_intraday=intraday.where(finite))
    return state


def _overseas_open(state, day, *, confirm_followthrough):
    incumbent, facts = held_commodity_protection(state, day)
    units = {code: (code,) for code in OVERSEAS_OPEN}
    challengers = _relative_challengers(state, day, incumbent, units)
    gap = state['opening_gap'].loc[:day].tail(63)
    intraday = state['opening_intraday'].loc[gap.index]
    ready = []
    for code, _, _ in challengers:
        positive = gap[code].gt(0.)
        observations, positives = int(gap[code].count()), int(positive.sum())
        if observations >= 42 and positives >= 10:
            ready.append((code, observations, positives, float(intraday.loc[positive, code].mean())))
    eligible = [row for row in ready if not confirm_followthrough or row[3] >= 0.]
    facts = {**facts, 'momentum_challengers': len(challengers), 'opening_ready': len(ready),
             'opening_eligible': len(eligible)}
    if not eligible:
        return incumbent, facts
    code, observations, positives, mean = eligible[0]
    return _single(code), {**facts, 'selected_unit': code, 'opening_observations': observations,
                           'positive_gaps': positives, 'positive_gap_intraday_mean': mean}


def _run_open(values, *, confirm_followthrough, role, policy_config_sha256, source_gate_sha256):
    return calculate_prepared_trend_targets(
        values, _prepare_open, lambda view, state, day: _overseas_open(
            state, day, confirm_followthrough=confirm_followthrough),
        symbols=SYMBOLS, role=role, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256)


def trend_overseas_open_followthrough(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run_open(values, confirm_followthrough=True, role=role,
                     policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_overseas_positive_open_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run_open(values, confirm_followthrough=False, role=role,
                     policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _older_holding_segments(state, day):
    incumbent, facts = held_commodity_protection(state, day)
    if not facts['hedge_trigger']:
        return incumbent, facts
    calendar = state['prices'].index
    end = calendar.get_loc(day) - 63
    if end < 120:
        return incumbent, facts
    commodity = facts['commodity_parent']
    older_end = calendar[end]
    history = _window(state, older_end, (commodity,), 120)
    if history is None:
        return incumbent, facts
    losses = history[commodity].iloc[::20].pct_change(fill_method=None).iloc[1:].lt(0.)
    facts = {**facts, 'older_commodity_loss_segments': int(losses.sum())}
    if losses.sum() < 2:
        return incumbent, facts

    eligible = []
    for code, _ in _ranked_hedges(state, day, commodity):
        history = _window(state, older_end, (code,), 120)
        if history is not None:
            returns = history[code].iloc[::20].pct_change(fill_method=None).iloc[1:]
            mean = float(returns.loc[losses].mean())
            if np.isfinite(mean) and mean >= 0.:
                eligible.append((code, mean))
    if not eligible:
        return incumbent, {**facts, 'older_eligible_hedges': 0}
    partner, mean = eligible[0]
    return _hedge_target(commodity, partner), {
        **facts, 'older_eligible_hedges': len(eligible),
        'incumbent_hedge': facts['selected_hedge'], 'selected_hedge': partner,
        'older_conditional_return': mean,
    }


def trend_hedge_older_holding_segments(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, _older_holding_segments, role=role,
                                    policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def _commodity_jump(state, day, *, allow_gold):
    incumbent, facts = _deep_loss_hedge(state, day)
    transfers = {}
    for code in (FUTURE_METAL, FUTURE_CHEMICAL):
        if incumbent[code] <= 0.:
            continue
        history = _window(state, day, (code,), 146)
        if history is None:
            continue
        prices = history[code].to_numpy()
        returns = np.log(prices[1:] / prices[:-1])
        earlier, recent = returns[:126], returns[126:]
        if prices[-1] > prices[-21] and recent.max() > max(0., earlier.max()):
            transfers[code] = float(incumbent[code]) * .5
    if not transfers:
        return incumbent, facts

    target = incumbent.copy()
    for code, amount in transfers.items():
        target[code] -= amount
    gold_slow = _score(state, day, 126, GOLD)
    gold_recent = _score(state, day, 20, GOLD)
    gold_eligible = (gold_slow is not None and gold_slow > 0.
                     and gold_recent is not None and gold_recent > 0.)
    if allow_gold and gold_eligible:
        target[GOLD] += sum(transfers.values())
    return target, {**facts, 'commodity_jump_transfers': transfers,
                    'gold_eligible': gold_eligible, 'gold_funded': allow_gold and gold_eligible}


def trend_commodity_jump_gold(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_commodity_jump, allow_gold=True),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_commodity_jump_cash_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_listed_targets(values, partial(_commodity_jump, allow_gold=False),
                                    role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


CLOSE_RULES = (
    trend_hedge_upside_participation,
    trend_metal_equity_residual_handoff,
    trend_metal_equity_raw_handoff_control,
    trend_cross_region_equity_challenger,
    trend_equity_challenger_control,
    trend_hedge_older_holding_segments,
    trend_commodity_jump_gold,
    trend_commodity_jump_cash_control,
)
OPEN_RULES = (trend_overseas_open_followthrough, trend_overseas_positive_open_control)
