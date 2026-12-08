"""Reconcile raw portfolio wealth before rounding. All amounts use account currency."""
from collections import defaultdict
from collections.abc import Mapping
from datetime import date
from math import fsum, isfinite

from .experiment import EvidenceError


INFLOWS = ("price_pnl", "direct_stock_dividend", "etf_distribution", "cash_interest", "external_cashflow")
OUTFLOWS = ("fees", "taxes", "withdrawals")


def _number(value, reason):
    if isinstance(value, bool):
        raise EvidenceError("accounting", reason, value=value)
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise EvidenceError("accounting", reason, value=value) from exc
    if not isfinite(number):
        raise EvidenceError("accounting", reason, value=value)
    return number


def _numeric_ledger(frame, tolerance):
    """Columnar explicit-P&L ledger. Leave derived payouts and error details to the row reader."""
    import numpy as np

    required = ("prior_wealth", "ending_wealth", "price_pnl")
    if (frame.empty or not frame.columns.is_unique or "distribution_per_share" in frame
            or any(key not in frame for key in required)):
        return None
    flows = [key for key in (*INFLOWS, *OUTFLOWS) if key in frame]
    names = ["prior_wealth", "ending_wealth", *flows]
    columns = {}
    for name in names:
        values = frame[name].to_numpy()
        if values.dtype.kind not in "fiu":
            return None
        values = values.astype(float, copy=False)
        if not np.isfinite(values).all():
            return None
        columns[name] = values
    prior, ending = columns["prior_wealth"], columns["ending_wealth"]
    if np.any(np.abs(prior[1:] - ending[:-1]) > tolerance):
        return None
    signed = []
    for key in flows:
        amounts = columns[key]
        if key in OUTFLOWS:
            if np.any(amounts < 0):
                return None
            amounts = -amounts
        signed.append(amounts)
    change = signed[0] if len(signed) == 1 else np.fromiter(map(fsum, zip(*signed)), dtype=float, count=len(frame))
    observed = ending - prior
    if not np.isfinite(observed).all() or np.any(np.abs(change - observed) > tolerance):
        return None
    totals = {key: fsum(columns[key]) if key in columns else 0. for key in (*INFLOWS, *OUTFLOWS)}
    return {**totals, "wealth_delta": fsum(observed), "underlying_dividend": "unknown"}


def decompose_wealth_identity(rows, *, tol=1e-6):
    """Sum reconciled period rows, checking each one against its opening and ending NAV.

    Supply signed price_pnl from positions (including execution P&L), or quantity,
    prior_price and price for a constant holding. Dividends are recognized once at
    entitlement. A per-share distribution uses the record-date entitled_quantity
    (or quantity for a constant holding) and security_type of stock or etf.
    Moving a receivable into cash has zero wealth impact. Fees, taxes
    and withdrawals are positive charges. External cashflow is signed.
    """
    reason = "wealth_identity"
    tolerance = _number(tol, reason)
    if tolerance < 0:
        raise ValueError("Tolerance must be nonnegative")
    if hasattr(rows, "columns"):
        totals = _numeric_ledger(rows, tolerance)
        if totals is not None:
            return totals
        rows = rows.to_dict("records")
    entries = rows
    components = {name: [] for name in (*INFLOWS, *OUTFLOWS, "wealth_delta")}
    last_wealth = None
    for i, row in enumerate(entries):
        try:
            prior = _number(row["prior_wealth"], reason)
            ending = _number(row["ending_wealth"], reason)
            if last_wealth is not None and abs(prior - last_wealth) > tolerance:
                raise EvidenceError("accounting", reason, row=i, prior=prior, previous_ending=last_wealth)
            last_wealth = ending
            observed = ending - prior
            values = {k: _number(row.get(k, 0.), reason) for k in (*INFLOWS, *OUTFLOWS)}
            if "price_pnl" not in row:
                values["price_pnl"] = (_number(row["quantity"], reason) *
                                       (_number(row["price"], reason) - _number(row["prior_price"], reason)))
            if "distribution_per_share" in row:
                component = {"etf": "etf_distribution", "stock": "direct_stock_dividend"}[row["security_type"]]
                shares = _number(row["entitled_quantity"] if "entitled_quantity" in row else row["quantity"], reason)
                payout = shares * _number(row["distribution_per_share"], reason)
                if component in row and abs(values[component] - payout) > tolerance:
                    raise EvidenceError("accounting", reason, row=i, conflicting=component)
                values[component] = payout
        except KeyError as exc:
            raise EvidenceError("accounting", reason, row=i, missing=exc.args[0]) from exc
        change = fsum([*(values[k] for k in INFLOWS), *(-values[k] for k in OUTFLOWS)])
        if (any(values[k] < 0 for k in OUTFLOWS) or not isfinite(observed)
                or not isfinite(change) or abs(observed - change) > tolerance):
            raise EvidenceError("accounting", reason, row=i, observed=observed, accounted=change)
        for name, amount in values.items():
            components[name].append(amount)
        components["wealth_delta"].append(observed)
    if not components["wealth_delta"]:
        raise EvidenceError("accounting", reason, detail="empty period")
    return {**{k: fsum(v) for k, v in components.items()}, "underlying_dividend": "unknown"}


def check_wealth_identity(rows, *, tol=1e-6):
    """Return the reconciled decomposition or raise an accounting EvidenceError."""
    return decompose_wealth_identity(rows, tol=tol)


def verify_fire_withdrawal_schedule(actual_withdrawals, contract_schedule, *, tol=1e-6):
    """Check amounts by contractual date. Accept date/amount mappings or pairs.

    Each period includes payments after the preceding deadline and through the
    current due date. A surplus in one period cannot conceal a skipped period.
    """
    reason = "fire_withdrawal_violation"
    def totals(entries):
        result = defaultdict(list)
        for day, raw in entries.items() if isinstance(entries, Mapping) else entries:
            day = day.date() if hasattr(day, "date") else day
            try:
                key = date.fromisoformat(str(day))
            except ValueError as exc:
                raise EvidenceError("accounting", reason, day=day) from exc
            amount = _number(raw, reason)
            if amount < 0:
                raise EvidenceError("accounting", reason, date=key, amount=amount)
            result[key].append(amount)
        return {day: fsum(values) for day, values in result.items()}

    tolerance = _number(tol, reason)
    if tolerance < 0:
        raise ValueError("Tolerance must be nonnegative")
    payments = iter(sorted(totals(actual_withdrawals).items()))
    payment = next(payments, None)
    for day, required in sorted(totals(contract_schedule).items()):
        paid = 0.
        while payment is not None and payment[0] <= day:
            paid += payment[1]
            payment = next(payments, None)
        if required - paid > tolerance:
            raise EvidenceError("accounting", reason, date=day.isoformat(), required=required, paid=paid)
