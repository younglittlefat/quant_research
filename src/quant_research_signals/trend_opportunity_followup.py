"""Conditional R85 pure target rules on the admitted 29 ETF formation view.

This draft has no source IO or execution code. A formation sees only closes,
observed CNY amounts, and NAV announcements available by that close.
"""

import numpy as np

from quant_research_signals.trend_growth import (
    GOLD, GROWTH, NINE_SYMBOLS, _nav_panel, _nav_score,
)
from quant_research_signals.trend_listed_industries import (
    FUTURE_CHEMICAL, FUTURE_METAL, SYMBOLS, _prepare, _score, _single,
    _zeros, metal_equity_decision,
)
from quant_research_signals.trend_spiral import calculate_prepared_trend_targets


INDUSTRIAL = (FUTURE_METAL, FUTURE_CHEMICAL)
NONINDUSTRIAL = tuple(code for code in NINE_SYMBOLS if code not in INDUSTRIAL)
DEFENSIVE = (GOLD, '159985.SZ')  # gold and soybean, frozen carriers


def _run(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    def prepare(view):
        state = _prepare(view)
        state['amount'] = view['amount']
        state['published_nav'] = view.get('published_nav')
        return state

    return calculate_prepared_trend_targets(
        values, prepare, lambda view, state, day: policy(state, day),
        symbols=SYMBOLS, role=role, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256,
    )


def _opponent(state, day):
    target, _, winner, _, confirmed = metal_equity_decision(state, day)
    return target, winner, confirmed


def _window(state, day, codes, length):
    rows = state['prices'].loc[:day, list(codes)].tail(length + 1)
    if (len(rows) != length + 1 or not np.isfinite(rows.to_numpy()).all()
            or not rows.gt(0).all().all()):
        return None
    return rows


def _basket_momentum(state, day, target, length, *, lag=0):
    held = tuple(target.index[target.gt(0)])
    if not held:
        return None
    pos = state['prices'].index.get_loc(day) - lag
    if pos < length:
        return None
    end = state['prices'].index[pos]
    scores = [_score(state, end, length, code) for code in held]
    if any(score is None for score in scores):
        return None
    return float(np.dot(target.loc[list(held)].to_numpy(), scores))


def _opportunity(state, day, *, disjoint):
    incumbent, _, _ = _opponent(state, day)
    old_inc = _basket_momentum(state, day, incumbent, 126, lag=20)
    recent_inc = _basket_momentum(state, day, incumbent, 20)
    if old_inc is None or recent_inc is None:
        return incumbent, {'trigger': False, 'ready': False}
    challengers = []
    for code in NONINDUSTRIAL:
        old = _basket_momentum(state, day, _single(code), 126, lag=20)
        recent = _score(state, day, 20, code)
        current = _score(state, day, 126, code)
        if old is not None and recent is not None and current is not None and old > 0 and recent > 0:
            challengers.append((code, old, recent, current))
    superior = [row for row in challengers if row[1] > old_inc and row[2] > recent_inc]
    if not superior:
        return incumbent, {'trigger': False, 'ready': True, 'challengers': len(challengers)}
    pool = superior if disjoint else challengers
    chosen = sorted(pool, key=lambda row: (-(row[1] + row[2]) if disjoint else -row[3], row[0]))[0]
    return _single(chosen[0]), {'trigger': True, 'ready': True,
                                'challengers': len(challengers), 'superior': len(superior),
                                'selected': chosen[0]}


def trend_full_nonindustrial_challenger(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _opportunity(state, day, disjoint=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_current_strength_challenger_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _opportunity(state, day, disjoint=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _breakout(state, day, *, cash):
    incumbent, _, _ = _opponent(state, day)
    held = tuple(incumbent.index[incumbent.gt(0)])
    history = _window(state, day, held, 20) if held else None
    if history is None:
        return incumbent, {'trigger': False, 'ready': False}
    broken = tuple(code for code in held if history[code].iloc[-1] < history[code].iloc[:-1].min())
    if not broken:
        return incumbent, {'trigger': False, 'ready': True}
    defensive = [(code, _score(state, day, 126, code)) for code in DEFENSIVE
                 if _score(state, day, 126, code) is not None
                 and _score(state, day, 126, code) > 0
                 and _score(state, day, 20, code) is not None
                 and _score(state, day, 20, code) > 0]
    selected = (None if cash else sorted(defensive, key=lambda row: (-row[1], row[0]))[0][0]
                if defensive else None)
    return (_single(selected) if selected else _zeros()), {
        'trigger': True, 'ready': True, 'broken': broken, 'selected': selected,
        'defensive_ready': len(defensive)}


def trend_held_downside_breakout(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _breakout(state, day, cash=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_held_breakout_cash_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _breakout(state, day, cash=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def positive_market_units(state, day):
    """Mature nine-market and listed-industry units with positive M126 and M20."""
    units = {code: (code,) for code in NINE_SYMBOLS}
    units.update(state['groups'])
    price_ready = []
    for key, group in units.items():
        members = tuple(code for code in group if _score(state, day, 126, code) is not None
                        and _score(state, day, 20, code) is not None)
        if not members:
            continue
        slow = float(np.mean([_score(state, day, 126, code) for code in members]))
        recent = float(np.mean([_score(state, day, 20, code) for code in members]))
        if slow <= 0 or recent <= 0:
            continue
        price_ready.append((key, members, slow))
    return price_ready


def _market_participation(state, day, *, require_amount):
    price_ready = positive_market_units(state, day)
    flow_ready = []
    for row in price_ready:
        _, members, _ = row
        close = _window(state, day, members, 40)
        amount = state['amount'].loc[:day, list(members)].tail(41)
        if (close is None or len(amount) != 41 or not np.isfinite(amount.to_numpy()).all()
                or not amount.gt(0).all().all()):
            continue
        group_log_price = np.log(close).mean(axis=1)
        group_amount = amount.sum(axis=1)
        last_amount = group_amount.iloc[-20:]
        up = group_log_price.diff().iloc[-20:].gt(0)
        if (last_amount.mean() > group_amount.iloc[-40:-20].mean()
                and float(last_amount.loc[up].sum()) > .5 * float(last_amount.sum())):
            flow_ready.append(row)
    pool = flow_ready if require_amount else price_ready
    selected = sorted(pool, key=lambda row: (-row[2], row[0]))[0] if pool else None
    target = _zeros()
    if selected:
        target.loc[list(selected[1])] = 1. / len(selected[1])
    return target, {'price_ready': len(price_ready), 'flow_ready': len(flow_ready),
                    'selected_unit': selected[0] if selected else None}


def trend_market_liquidity_participation(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _market_participation(state, day, require_amount=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_market_price_leader_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _market_participation(state, day, require_amount=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _nasdaq_premium(state, day, *, gate_premium):
    incumbent, _, _ = _opponent(state, day)
    incumbent126 = _basket_momentum(state, day, incumbent, 126)
    incumbent20 = _basket_momentum(state, day, incumbent, 20)
    nasdaq126 = _score(state, day, 126, GROWTH)
    nasdaq20 = _score(state, day, 20, GROWTH)
    if (incumbent126 is None or incumbent20 is None or nasdaq126 is None
            or nasdaq20 is None or nasdaq126 <= incumbent126 or nasdaq20 <= incumbent20
            or nasdaq126 <= 0 or nasdaq20 <= 0):
        return incumbent, {'trigger': False, 'price_superior': False}
    nav = state['published_nav']
    if nav is None:
        return incumbent, {'trigger': False, 'price_superior': True, 'nav_ready': False}
    nav = _nav_panel({'published_nav': nav, 'prices': state['prices']})
    nav_gain, end, anchor = _nav_score(nav, state, day, market=False)
    price_gain, _, _ = _nav_score(nav, state, day, market=True)
    ready = np.isfinite(nav_gain) and np.isfinite(price_gain) and nav_gain > 0
    eligible = ready and (not gate_premium or price_gain <= nav_gain)
    return (_single(GROWTH) if eligible else incumbent), {
        'trigger': bool(eligible), 'price_superior': True, 'nav_ready': bool(ready),
        'premium_expanding': bool(price_gain > nav_gain) if ready else None,
        'nav_end': str(end.date()) if end is not None else None,
        'nav_anchor': str(anchor.date()) if anchor is not None else None}


def trend_nasdaq_nav_premium_challenger(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _nasdaq_premium(state, day, gate_premium=True),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_nasdaq_nav_only_control(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda state, day: _nasdaq_premium(state, day, gate_premium=False),
                role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _exhaustion(state, day):
    incumbent, winner, confirmed = _opponent(state, day)
    recent = _score(state, day, 20, winner) if winner in INDUSTRIAL else None
    gold126, gold20 = _score(state, day, 126, GOLD), _score(state, day, 20, GOLD)
    original = (winner in INDUSTRIAL and not confirmed and recent is not None and recent <= 0
                and gold126 is not None and gold126 > 0 and gold20 is not None and gold20 > 0)
    if not original:
        return incumbent, {'trigger': False, 'gold_ready': False}
    history = _window(state, day, (winner,), 63)
    if history is None:
        return incumbent, {'trigger': False, 'gold_ready': True, 'history_ready': False}
    log_price = np.log(history[winner].to_numpy())
    surge = float(log_price.max() - log_price[0])
    retreat = float(log_price.max() - log_price[-1])
    triggered = surge > 0 and retreat >= .5 * surge
    return (_single(GOLD) if triggered else incumbent), {
        'trigger': bool(triggered), 'gold_ready': True, 'history_ready': True,
        'surge': surge, 'retreat': retreat}


def trend_commodity_surge_exhaustion(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _exhaustion, role=role,
                policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


FOLLOWUP_RULES = (
    trend_full_nonindustrial_challenger, trend_current_strength_challenger_control,
    trend_held_downside_breakout, trend_held_breakout_cash_control,
    trend_market_liquidity_participation, trend_market_price_leader_control,
    trend_nasdaq_nav_premium_challenger, trend_nasdaq_nav_only_control,
    trend_commodity_surge_exhaustion,
)
