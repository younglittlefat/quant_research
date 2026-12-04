"""Post-R84 conditional supplement on the same 29-carrier formation view.

These three hypotheses were specified after signed R84 continuous evidence.
They reuse the exact TS84-03 conditional hedge and TS82-05 target policies.
"""

import numpy as np

from quant_research_signals.trend_listed_industries import (
    _run, _score, _single, _zeros,
)
from quant_research_signals.trend_market_confirmation import (
    INDUSTRIAL, METAL_GROUP, NONINDUSTRIAL, _hedge, _opponent, _window,
)


def _downside_rms(values):
    return float(np.sqrt(np.mean(np.minimum(values, 0.) ** 2)))


def _risk_expansion(state, day):
    incumbent, winner = _opponent(state, day)
    if winner not in INDUSTRIAL:
        return incumbent, {'trigger': False, 'commodity_parent': winner}
    prices = _window(state, day, (winner,), 83)
    if prices is None:
        return incumbent, {'trigger': False, 'commodity_parent': winner, 'ready': False}
    daily = np.log(prices[winner]).diff().iloc[1:].to_numpy()
    old, recent = _downside_rms(daily[:63]), _downside_rms(daily[63:])
    expanded = recent > old
    target = _hedge(state, day, conditional=True)[0] if expanded else incumbent
    return target, {'trigger': bool(expanded), 'commodity_parent': winner,
                    'ready': True, 'prior_downside_rms': old, 'recent_downside_rms': recent}


def trend_conditional_hedge_risk_expansion(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _risk_expansion, role=role,
                policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _joint_industrial_reversal(state, day, *, cash):
    incumbent, winner = _opponent(state, day)
    if winner not in INDUSTRIAL:
        return incumbent, {'trigger': False, 'commodity_parent': winner}
    prices = _window(state, day, INDUSTRIAL, 62)
    if prices is None:
        return incumbent, {'trigger': False, 'commodity_parent': winner, 'ready': False}
    joint = all(float(prices[code].iloc[-1]) < float(prices[code].mean()) for code in INDUSTRIAL)
    if not joint:
        return incumbent, {'trigger': False, 'commodity_parent': winner, 'ready': True}
    eligible = [(code, _score(state, day, 126, code)) for code in NONINDUSTRIAL
                if _score(state, day, 126, code) is not None
                and _score(state, day, 126, code) > 0
                and _score(state, day, 20, code) is not None
                and _score(state, day, 20, code) > 0]
    selected = None if cash or not eligible else sorted(eligible, key=lambda row: (-row[1], row[0]))[0][0]
    return (_single(selected) if selected else _zeros()), {
        'trigger': True, 'commodity_parent': winner, 'ready': True,
        'eligible_nonindustrial': len(eligible), 'selected': selected}


def trend_joint_industrial_reversal(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _joint_industrial_reversal(state, day, cash=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_joint_industrial_cash_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _joint_industrial_reversal(state, day, cash=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _nonindustrial_growth(state, day):
    units = {code: (code,) for code in NONINDUSTRIAL}
    units.update({key: members for key, members in state['groups'].items() if key != METAL_GROUP})
    assert len(units) == 19
    eligible = []
    for key, members in units.items():
        ready = tuple(code for code in members if _score(state, day, 126, code) is not None)
        if not ready:
            continue
        slow = float(np.mean([_score(state, day, 126, code) for code in ready]))
        recent = float(np.mean([_score(state, day, 20, code) for code in ready]))
        if slow > 0 and recent > 0:
            eligible.append((key, ready, slow))
    selected = sorted(eligible, key=lambda row: (-row[2], row[0]))[0] if eligible else None
    target = _zeros()
    if selected:
        target.loc[list(selected[1])] = 1. / len(selected[1])
    return target, {'eligible_growth_units': len(eligible),
                    'selected_growth_unit': selected[0] if selected else None}


def _industrial_protection_and_growth(state, day, *, hedge, growth):
    incumbent, winner = _opponent(state, day)
    if winner in INDUSTRIAL:
        target = _hedge(state, day, conditional=True)[0] if hedge else incumbent
        return target, {'commodity_parent': winner, 'industrial_hedge': hedge,
                        'growth_fallback': False}
    if growth:
        target, facts = _nonindustrial_growth(state, day)
        if facts['selected_growth_unit'] is not None:
            return target, {'commodity_parent': winner, 'industrial_hedge': False,
                            'growth_fallback': True, **facts}
    return incumbent, {'commodity_parent': winner, 'industrial_hedge': False,
                       'growth_fallback': False}


def trend_industrial_protection_and_growth(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _industrial_protection_and_growth(state, day, hedge=True, growth=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_industrial_protection_only_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _industrial_protection_and_growth(state, day, hedge=True, growth=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_nonindustrial_growth_only_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _industrial_protection_and_growth(state, day, hedge=False, growth=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


INDUSTRIAL_OPPORTUNITY_RULES = (
    trend_conditional_hedge_risk_expansion,
    trend_joint_industrial_reversal, trend_joint_industrial_cash_control,
    trend_industrial_protection_and_growth, trend_industrial_protection_only_control,
    trend_nonindustrial_growth_only_control,
)
