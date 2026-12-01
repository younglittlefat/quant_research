"""Mix frozen capital and earnings portfolios using their lagged risk observations."""
from collections import defaultdict
from math import fsum, prod
from statistics import stdev

from .dividend_broader import _positive
from .dividend_income_risk import _ordered
from .dividend_sleeve_leadership import HALF, QUARTER, THIRD, blend, paired_rows, paired_windows


CANDIDATES = tuple(f"DSQ0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def _continuous_mix(core, growth, budget):
    weights = defaultdict(list)
    for share, sleeve in ((1. - budget, core), (budget, growth)):
        for code, weight in sleeve.items():
            weights[code].append(share * float(weight))
    return {code: fsum(contributions) for code, contributions in weights.items()}


def _risk_share(pairs):
    if pairs:
        sd_core, sd_growth = (stdev(values) for values in zip(*pairs))
        if _positive(sd_core) and _positive(sd_growth):
            return max(.25, min(.5, sd_core / (sd_core + sd_growth)))
    return None


def _growth_protection(core, growth, network, neutral, pairs, history):
    if not pairs:
        return neutral, neutral
    w_core, w_growth = (prod(1. + value for value in values) for values in zip(*pairs))
    if not w_growth < min(1., w_core):
        return neutral, neutral
    basket = ((HALF, core), (QUARTER, growth))
    control = blend((*basket, (QUARTER, network)))
    comparison = paired_windows(history, ("B", "V"), 63, 50)
    return (control if comparison and comparison["V"].wealth > 1. else blend(basket)), control


def growth_budget_weights(ordinary, baskets, history):
    """Form the five matched pairs on one close after observing prior sleeves."""
    core, growth, trend, network = (baskets[key] for key in ("K", "B", "T", "V"))
    one_third_growth = blend(((1 - THIRD, core), (THIRD, growth)))
    half_growth = blend(((HALF, core), (HALF, growth)))
    paired = paired_rows(history, ("K", "B"), 63, 50)
    budget = _risk_share(paired)
    risk_mix = one_third_growth if budget is None else _continuous_mix(core, growth, budget)
    pairs = (
        (one_third_growth, ordinary),
        (risk_mix, half_growth),
        (blend(((HALF, core), (QUARTER, growth), (QUARTER, trend))), half_growth),
        (blend(((THIRD, growth), (THIRD, core), (THIRD, network))), one_third_growth),
        _growth_protection(core, growth, network, half_growth, paired, history),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
