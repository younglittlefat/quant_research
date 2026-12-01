"""Month-end leadership across independently constructed dividend baskets."""
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, log, sqrt

from .dividend_broader import _finite
from .dividend_income_risk import _ordered


CANDIDATES = tuple(f"DSP0{i}" for i in range(1, 6))
ROLES = tuple(role for c in CANDIDATES for role in (c, "control_" + c))
HALF = Fraction(1, 2)
QUARTER = Fraction(1, 4)
THIRD = Fraction(1, 3)


def blend(parts):
    weights = {}
    for fraction, portfolio in parts:
        for code, weight in portfolio.items():
            weights[code] = weights.get(code, 0) + fraction * Fraction(weight).limit_denominator(1_000_000)
    return _ordered(weights)


@dataclass(frozen=True)
class Window:
    wealth: float
    drawdown: float
    from_peak: float
    downside: float


def paired_rows(history, fields, length, minimum):
    rows = [tuple(day[key] for key in fields) for day in history[-length:]
            if all(_finite(day[key]) for key in fields)]
    return rows if len(rows) >= minimum else []


def paired_windows(history, fields, length, minimum):
    rows = paired_rows(history, fields, length, minimum)
    result = {}
    for key, values in zip(fields, zip(*rows)):
        wealth = peak = 1.
        drawdown = 0.
        for r in values:
            wealth *= 1 + r
            peak = max(peak, wealth)
            drawdown = max(drawdown, 1 - wealth / peak)
        downside = sqrt(fsum(min(0, r)**2 for r in values) / len(values))
        result[key] = Window(wealth, drawdown, 1 - wealth / peak, downside)
    return result


def _leader(short, long, anchor, other, neutral):
    if short and long:
        a, b = short['K'].wealth - short['V'].wealth, long['K'].wealth - long['V'].wealth
        if a > 0 and b > 0:
            return anchor
        if a < 0 and b < 0:
            return other
    return neutral


def _network_protection(short, core, network):
    if short and short['K'].wealth < 1:
        protect = short['V'].wealth > 1 and short['K'].from_peak > short['V'].from_peak
        return network if protect else core, network
    return core, core


def _downside_rank(windows, baskets):
    valid = [key for key in ('K', 'V', 'G') if key in windows and windows[key].wealth > 1 and windows[key].downside > 0]
    def choose(by):
        keys = sorted(valid, key=by, reverse=True)[:2]
        keys.extend(['V'] * (2 - len(keys)))
        return blend(((1 - THIRD, baskets[keys[0]]), (THIRD, baskets[keys[1]])))
    return (choose(lambda k: log(windows[k].wealth) / windows[k].downside),
            choose(lambda k: windows[k].wealth))


def _risk_balance(short, long, core, network, neutral):
    if short and long:
        if long['K'].drawdown > 1.5 * long['V'].drawdown and short['V'].wealth >= short['K'].wealth:
            return blend(((QUARTER, core), (1 - QUARTER, network)))
        if long['V'].drawdown > 1.5 * long['K'].drawdown and short['K'].wealth >= short['V'].wealth:
            return blend(((1 - QUARTER, core), (QUARTER, network)))
    return neutral


def _concentrate(short, long, baskets):
    if short and long:
        if short['U'].wealth > max(1, short['K'].wealth) and long['U'].wealth > long['K'].wealth:
            return baskets['U'], baskets['V']
        if (short['K'].wealth > 1 and short['K'].wealth >= short['U'].wealth
                and long['K'].wealth >= long['U'].wealth):
            return baskets['K'], baskets['K']
    return baskets['V'], baskets['V']


def sleeve_leadership_weights(ordinary, baskets, history):
    core, network = baskets['K'], baskets['V']
    neutral = blend(((HALF, core), (HALF, network)))
    def windows(fields, length):
        return paired_windows(history, fields, length, 50 if length == 63 else 100)
    short, long = (windows(('K', 'V'), size) for size in (63, 126))
    pairs = (
        (_leader(short, long, core, network, neutral), ordinary),
        _network_protection(short, core, network),
        _downside_rank(windows(('K', 'V', 'G'), 126), baskets),
        (_risk_balance(short, long, core, network, neutral), neutral),
        _concentrate(windows(('K', 'U'), 63), windows(('K', 'U'), 126), baskets),
    )
    return {role: _ordered(w) for role, w in zip(ROLES, (w for pair in pairs for w in pair))}
