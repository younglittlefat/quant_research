"""Monthly A-share cash-income policies. Inputs are formation-day evidence only."""
from collections import Counter, defaultdict
from math import isfinite


def rank(rows, field):
    return sorted((r for r in rows if isfinite(r[field]) and r[field] > 0),
                  key=lambda r: (-r[field], r["code"]))


def stock_slots(rows, field="yield_ttm", *, sector_slots=None, exclude_bank=False):
    selected = {}
    used = Counter()
    for r in rank(rows, field):
        sector = r["sector"]
        if exclude_bank and sector == "银行":
            continue
        if sector_slots is not None:
            limit = sector_slots.get(sector, 0) if isinstance(sector_slots, dict) else sector_slots
            if sector == "未知" or used[sector] >= limit:
                continue
        selected[r["code"]] = .05
        used[sector] += 1
        if len(selected) == 20:
            break
    return selected


def persistent_income(rows, *, exclude_bank=False):
    return stock_slots(rows, "stable_yield", sector_slots=4, exclude_bank=exclude_bank)


def covered_income(rows):
    return stock_slots([r for r in rows if r["covered"]], sector_slots=4)


def fund_income(rows):
    candidates = sorted((r for r in rows if r["yield_ttm"] > 0 and isfinite(r["paid_years"])),
                        key=lambda r: (-r["paid_years"], -r["yield_ttm"], r["fee"], r["code"]))
    return {r["code"]: 1 / 3 for r in candidates[:3]}


def same_sector_control(rows, chosen):
    quotas = Counter(r["sector"] for r in rows if r["code"] in chosen)
    return stock_slots(rows, sector_slots=dict(quotas))


def mixed_income(stocks, funds, holdings, sectors, *, cap=True):
    """Holdings are reported constituent/NAV fractions. Unreported NAV uses the unknown bucket."""
    weights = {}
    issuer = defaultdict(float)
    industry = defaultdict(float)
    for code, budget in [*funds.items(), *stocks.items()]:
        fraction = budget / 2
        if not cap:
            weights[code] = fraction
            continue
        names = holdings.get(code, {}) if code in funds else {code: 1.}
        known = sum(names.values())
        if any(not isfinite(w) or w < 0 for w in names.values()) or known > 1.000001:
            raise ValueError("invalid constituent weights " + code)
        sector_frac = Counter()
        for symbol, weight in names.items():
            sector_frac[sectors.get(symbol, "未知")] += weight
            if weight > 0:
                fraction = min(fraction, (.075 - issuer[symbol]) / weight)
        sector_frac["未知"] += max(0., 1. - known)
        for bucket, weight in sector_frac.items():
            if weight > 0:
                fraction = min(fraction, (.25 - industry[bucket]) / weight)
        if fraction > 1e-10:
            weights[code] = fraction
            for symbol, weight in names.items():
                issuer[symbol] += fraction * weight
            for bucket, weight in sector_frac.items():
                industry[bucket] += fraction * weight
    return weights


def after_tax_switch(target, trailing, observation, *, estimated_cost, potential_tax):
    """Match weakest outgoing to strongest incoming. Compare two amounts in CNY."""
    weights = target.copy()
    old = sorted(set(observation.held) - target.keys(), key=lambda c: (trailing.get(c, 0.), c))
    new = sorted(target.keys() - observation.held.keys(), key=lambda c: (-trailing[c], c))
    for exit_code, enter_code in zip(old, new):
        price = observation.close.get(exit_code)
        if price and isfinite(price) and exit_code in trailing and isfinite(trailing[exit_code]):
            amount = observation.held[exit_code] * price
            gain = amount * (trailing[enter_code] - trailing.get(exit_code, 0.))
            threshold = potential_tax(exit_code) + estimated_cost(amount)
            if gain > threshold:
                continue
        weights[exit_code] = weights.pop(enter_code)
    return weights
