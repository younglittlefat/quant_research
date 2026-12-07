"""Frozen Wave 5 signal definitions. All windows end at the formation close."""
import numpy as np
import pandas as pd

from quant_research_signals.trend_growth import prepare_growth_state
from quant_research_signals.trend_listed_industries import METAL, _prepare, metal_equity_decision
from quant_research_signals.trend_market_confirmation import loss_day_hedge_candidates
from quant_research_signals.trend_offensive_protection import _deep_loss_hedge, _half_hedge
from quant_research_signals.trend_opportunity_followup import _window
from quant_research_signals.trend_spiral import calculate_prepared_trend_targets


def symmetric_jump(state, day):
    target, _ = _deep_loss_hedge(state, day)
    target = target.copy()
    for code in target.index[target.gt(0)]:
        path = _window(state, day, (code,), 146)
        if path is None:
            continue
        prices = path[code].to_numpy()
        steps = np.log(prices[1:] / prices[:-1])
        if prices[-1] > prices[-21] and steps[-20:].max() > max(0., steps[:-20].max()):
            target[code] *= .5
    return target


def no_exemption(state, day):
    target, _, _, _, confirmed = metal_equity_decision(state, day)
    if not confirmed:
        return _deep_loss_hedge(state, day)[0]
    _, rows = loss_day_hedge_candidates(state, day, METAL, deepest_half=True)
    eligible = {code: deep for code, mean, _, deep in rows if code != METAL and min(mean, deep) >= 0}
    partner = min(eligible, key=lambda code: (-eligible[code], code)) if eligible else None
    return _half_hedge(target, partner)


def generic(state, day, hedge):
    scores = state['momentum'][126].loc[day]
    target = pd.Series(0., index=scores.index)
    positive = scores[scores.gt(0)]
    if positive.empty:
        return target
    # Stable input column order resolves exact ties under any bijective rename.
    leader = positive.idxmax()
    target[leader] = 1.
    if hedge:
        returns = np.log(state['prices'].loc[:day].tail(64)).diff().iloc[1:]
        losses = returns[leader][returns[leader].lt(0)]
        if len(losses) >= 10:
            pool = positive.index.drop(leader)
            pool = returns[pool].dropna(axis=1)
            mean = pool.loc[losses.index].mean()
            deep = pool.loc[losses.sort_values(kind='stable').index[:(len(losses)+1)//2]].mean()
            eligible = deep[mean.ge(0) & deep.ge(0)]
            if not eligible.empty:
                target[leader] = target[eligible.idxmax()] = .5
    return target


ROLES = ('S2_symmetric_jump_cash', 'S3_no_512400_exemption',
         'S4_u6_clean_generic_trend_with_symmetric_hedge', 'S5_u6_clean_generic_top1_pure')


def form(view, role):
    ix = ROLES.index(role)
    def policy(_, state, day):
        if ix == 0:
            target = symmetric_jump(state, day)
        elif ix == 1:
            target = no_exemption(state, day)
        else:
            target = generic(state, day, hedge=ix == 2)
        return target, {}
    return calculate_prepared_trend_targets(view, _prepare if ix < 2 else prepare_growth_state,
        policy, symbols=tuple(view['prices'].columns), role=role, policy_config_sha256='',
        source_gate_sha256='').targets[role]

