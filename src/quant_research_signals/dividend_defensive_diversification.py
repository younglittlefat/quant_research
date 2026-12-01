"""Combine the frozen income and sector strategies as a single executable portfolio."""
from .dividend_income_risk import _ordered
from .dividend_sleeve_leadership import HALF, THIRD, blend, paired_windows


CANDIDATES = tuple(f"DSV0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def defensive_diversification_weights(ordinary, sleeves, history):
    core, income, sector, risk = (sleeves[k] for k in ("D", "E", "H", "L"))
    sector_mix = blend(((HALF, core), (HALF, sector)))
    short, long = (paired_windows(history, ("G", "X"), length, minimum)
                   for length, minimum in ((63, 50), (126, 100)))
    sector_leads = (short and long and short["G"].wealth > max(1., short["X"].wealth)
                    and long["G"].wealth > long["X"].wealth)
    pairs = (
        (blend(((HALF, core), (HALF, income))), ordinary),
        (blend(((HALF, income), (HALF, sector))), income),
        (blend(((1 - THIRD, core), (THIRD, risk))), blend(((1 - THIRD, core), (THIRD, sector)))),
        ({code: weight * .95 for code, weight in core.items()}, core),
        (sector_mix if sector_leads else core, sector_mix),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (target for pair in pairs for target in pair))}
