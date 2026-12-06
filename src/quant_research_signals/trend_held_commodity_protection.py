"""Ninth conditional R85 rule: hedge only an actually held Q commodity winner."""

from quant_research_signals.trend_listed_industries import (
    FUTURE_CHEMICAL, FUTURE_METAL, _run, _score, metal_equity_decision,
)
from quant_research_signals.trend_market_confirmation import _hedge


INDUSTRIAL = (FUTURE_METAL, FUTURE_CHEMICAL)


def held_commodity_parent(state, day):
    """TS82-05 can enable a commodity hedge only while it targets that Q ETF."""
    incumbent, _, winner, _, _ = metal_equity_decision(state, day)
    positive = _score(state, day, 126, winner) if winner in INDUSTRIAL else None
    actual_q_holding = (winner in INDUSTRIAL and positive is not None and positive > 0
                        and incumbent[winner] == 1.0 and incumbent.sum() == 1.0)
    return incumbent, winner, actual_q_holding


def held_commodity_protection(state, day):
    incumbent, winner, actual_q_holding = held_commodity_parent(state, day)
    if not actual_q_holding:
        return incumbent, {'actual_q_holding': False, 'hedge_trigger': False,
                           'commodity_parent': winner}
    target, hedge_facts = _hedge(state, day, conditional=True)
    return target, {'actual_q_holding': True,
                    'hedge_trigger': bool(hedge_facts['trigger']),
                    'commodity_parent': winner,
                    'selected_hedge': hedge_facts.get('selected_hedge')}


def _held_commodity_protection(state, day):
    return held_commodity_protection(state, day)


def trend_held_commodity_protection(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, held_commodity_protection, role=role,
                policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


HELD_COMMODITY_PROTECTION_RULES = (trend_held_commodity_protection,)
