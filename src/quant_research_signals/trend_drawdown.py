"""Drawdown hypotheses on the frozen Round 82, 29-ETF formation carrier.

All observations end at the formation close. Controls are funded targets, not
ex post return transformations.
"""

from quant_research_signals.trend_global_rotation import GROUPS
from quant_research_signals.trend_growth import GROWTH, GOLD
from quant_research_signals.trend_listed_industries import (
    FUTURE_CHEMICAL, FUTURE_METAL, METAL, _cyclical, _run, _score, metal_equity_decision,
    _single, _zeros,
)


MARKET_CLASSES = (*GROUPS, (GROWTH,))


def _opponent(state, day):
    """The unmodified TS82-05 target and its original commodity parent."""
    target, _, winner, parent, confirmed = metal_equity_decision(state, day)
    return target, winner, parent, confirmed


def trend_drawdown_metal_half(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Share a confirmed same-chain equity substitution with its commodity."""
    def policy(state, day):
        opponent, winner, _, confirmed = _opponent(state, day)
        target = .5 * (_single(METAL) + _single(FUTURE_METAL)) if confirmed else opponent
        return target, {'trigger': confirmed, 'commodity_parent': winner}
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                       source_gate_sha256=source_gate_sha256)


def trend_drawdown_metal_divergence(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Use recent equity strength when the same-chain commodity turns down."""
    def policy(state, day):
        winner, parent = _cyclical(state, day)
        equity126, equity20 = _score(state, day, 126, METAL), _score(state, day, 20, METAL)
        commodity20 = _score(state, day, 20, FUTURE_METAL)
        triggered = (winner == FUTURE_METAL and equity126 is not None and equity126 > 0
                     and equity20 is not None and equity20 > 0
                     and commodity20 is not None and commodity20 <= 0)
        target = _single(METAL) if triggered else parent[0]
        return target, {'trigger': triggered, 'commodity_parent': winner}
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                       source_gate_sha256=source_gate_sha256)


def _market_leaders(state, day):
    ranked = []
    for class_number, members in enumerate(MARKET_CLASSES):
        for code in members:
            long, recent = _score(state, day, 126, code), _score(state, day, 20, code)
            if long is not None and recent is not None and long > 0 and recent > 0:
                ranked.append((long, code, class_number))
    return sorted(ranked, key=lambda row: (-row[0], row[1]))


def _cross_market_pair(state, day, *, two):
    leaders = _market_leaders(state, day)
    chosen, classes = [], set()
    for _, code, class_number in leaders:
        if class_number in classes:
            continue
        chosen.append(code)
        classes.add(class_number)
        if len(chosen) == (2 if two else 1):
            break
    target = _zeros()
    if chosen:
        target.loc[chosen] = 1. / len(chosen)
    return target, {'eligible': len(leaders), 'selected': tuple(chosen)}


def trend_drawdown_cross_market_pair(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Fund the two strongest positive trends from distinct market classes."""
    return _run(values, lambda s, d: _cross_market_pair(s, d, two=True), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_drawdown_cross_market_single(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Same eligible set and capital, concentrated in the first market."""
    return _run(values, lambda s, d: _cross_market_pair(s, d, two=False), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _class_breadth(state, day, *, diversified):
    rows = []
    for members in MARKET_CLASSES:
        scores = [(_score(state, day, 126, code), _score(state, day, 20, code)) for code in members]
        if any(slow is None or fast is None for slow, fast in scores):
            continue
        slow = sum(pair[0] for pair in scores) / len(scores)
        fast = sum(pair[1] for pair in scores) / len(scores)
        if slow > 0 and fast > 0:
            active = tuple(code for code, pair in zip(members, scores) if pair[0] > 0 and pair[1] > 0)
            if active:
                rows.append((slow, tuple(members), active))
    rows.sort(key=lambda row: (-row[0], row[1]))
    chosen = rows[:2 if diversified else 1]
    target = _zeros()
    for _, _, active in chosen:
        target.loc[list(active)] += 1. / (len(chosen) * len(active))
    return target, {'eligible_classes': len(rows), 'selected_classes': tuple(row[1] for row in chosen)}


def trend_drawdown_cross_market_breadth(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Split capital across two independently rising economic classes."""
    return _run(values, lambda s, d: _class_breadth(s, d, diversified=True), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_drawdown_cross_market_one_class(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _class_breadth(s, d, diversified=False), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _gold_break(state, day, *, half):
    opponent, winner, _, confirmed = _opponent(state, day)
    commodity20 = _score(state, day, 20, winner) if winner in (FUTURE_METAL, FUTURE_CHEMICAL) else None
    gold126, gold20 = _score(state, day, 126, GOLD), _score(state, day, 20, GOLD)
    triggered = (winner in (FUTURE_METAL, FUTURE_CHEMICAL) and not confirmed
                 and commodity20 is not None and commodity20 <= 0
                 and gold126 is not None and gold126 > 0 and gold20 is not None and gold20 > 0)
    target = ((.5 * opponent + .5 * _single(GOLD)) if half else _single(GOLD)) if triggered else opponent
    return target, {'trigger': triggered, 'commodity_parent': winner}


def trend_drawdown_gold_break(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Share a weakening commodity winner with independently rising gold."""
    return _run(values, lambda s, d: _gold_break(s, d, half=True), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_drawdown_gold_full(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _gold_break(s, d, half=False), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


DRAWDOWN_RULES = (
    trend_drawdown_metal_half, trend_drawdown_metal_divergence,
    trend_drawdown_cross_market_pair, trend_drawdown_cross_market_single,
    trend_drawdown_cross_market_breadth, trend_drawdown_cross_market_one_class,
    trend_drawdown_gold_break, trend_drawdown_gold_full,
)
