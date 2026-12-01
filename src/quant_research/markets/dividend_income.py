"""Cash dividend tax and evidence for mixed mainland securities accounts."""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
import re
from types import MappingProxyType

import pandas as pd


def money(amount):
    return float(amount.quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class ObservedLot:
    acquired: pd.Timestamp
    available: pd.Timestamp
    quantity: int
    taxable_per_share: float


@dataclass(frozen=True)
class AccountObservation:
    as_of: pd.Timestamp
    nav_cny: float
    cash_cny: float
    receivable_cny: float
    held: Mapping[str, int]
    close: Mapping[str, float]
    lots: Mapping[str, tuple[ObservedLot, ...]]


@dataclass
class _TaxLot:
    acquired: pd.Timestamp
    available: pd.Timestamp
    quantity: int
    dividends: dict[str, Decimal] = field(default_factory=dict)


TAX_COLUMNS = (
    "trade_date ts_code acquired quantity taxable_per_share rate tax_cny "
    "event_id deduction_due_date collection_date"
).split()


class DividendTaxBook:
    """Stock-only tax lots update from net end-of-day settlements."""

    def __init__(self, tax_rate):
        self.tax_rate = tax_rate
        self.lots = defaultdict(list)
        self.pending = []
        self.rows = []
        self._payable = Decimal(0)

    @property
    def payable(self):
        return float(self._payable)

    def acquire(self, code, day, available, quantity):
        self.lots[code].append(_TaxLot(day, available, quantity))

    def record(self, event):
        basis = Decimal(str(event["cash_per_share"])) + Decimal(str(event["taxable_bonus_per_share"]))
        if basis:
            for lot in self.lots.get(event["ts_code"], ()):
                lot.dividends[event["event_id"]] = basis

    def settle(self, day, next_open, stock_fills):
        net = defaultdict(int)
        for code, quantity in stock_fills:
            net[code] += quantity
        assessed = {}
        for code, quantity in net.items():
            if quantity > 0:
                self.acquire(code, day, next_open or pd.Timestamp.max, quantity)
            elif quantity < 0:
                assessed[code] = self._sell(code, day, next_open, -quantity)
        return assessed

    def _sell(self, code, day, next_open, quantity):
        remaining, total = quantity, Decimal(0)
        book = self.lots[code]
        for lot in book:
            if not remaining:
                break
            if lot.available > day:
                continue
            used = min(remaining, lot.quantity)
            rate = self.tax_rate(lot.acquired, day)
            for event_id, basis in lot.dividends.items():
                due = money(basis * used * Decimal(str(rate)))
                row = dict(trade_date=day, ts_code=code, acquired=lot.acquired, quantity=used,
                           taxable_per_share=float(basis), rate=rate, tax_cny=due,
                           event_id=event_id, deduction_due_date=next_open, collection_date=None)
                self.rows.append(row)
                if due:
                    self.pending.append(row)
                    total += Decimal(str(due))
            lot.quantity -= used
            remaining -= used
        if remaining:
            raise RuntimeError(f"{day:%Y-%m-%d} {code}: stock net sale exceeds available tax lots")
        self.lots[code] = [lot for lot in book if lot.quantity]
        self._payable += total
        return float(total)

    def collect(self, day, cash):
        remaining, collected = [], Decimal(0)
        budget = Decimal(str(cash)) + Decimal("0.000001")
        for row in self.pending:
            due = Decimal(str(row["tax_cny"]))
            if row["deduction_due_date"] is not None and row["deduction_due_date"] <= day and budget - collected >= due:
                collected += due
                row["collection_date"] = day
            else:
                remaining.append(row)
        self.pending = remaining
        self._payable -= collected
        return float(collected)

    def potential(self, day):
        total = 0.
        for lots in self.lots.values():
            for lot in lots:
                if lot.dividends:
                    rate = Decimal(str(self.tax_rate(lot.acquired, day)))
                    total += sum(money(basis * lot.quantity * rate) for basis in lot.dividends.values())
        return total

    def observe(self, day, nav, cash, receivable, held, marks, books):
        lots = {
            code: tuple(ObservedLot(lot.acquired, lot.available, lot.quantity,
                                    float(sum(lot.dividends.values()))) for lot in self.lots[code])
            if code in self.lots else
            tuple(ObservedLot(lot.acquired, lot.available, lot.quantity, 0.) for lot in books[code])
            for code in held
        }
        return AccountObservation(day, nav, cash, receivable, MappingProxyType(dict(held)),
                                  MappingProxyType({c: marks[c] for c in held}), MappingProxyType(lots))


ISSUE_COLUMNS = "event_id ts_code record_date ex_date pay_date error source_ref affects_positions".split()
_ACTION_DATE_LITERAL = re.compile(r"[0-9]{8}|[0-9]{4}-[0-9]{2}-[0-9]{2}(?: 00:00:00)?")


def _date(value):
    if type(value) is str and _ACTION_DATE_LITERAL.fullmatch(value):
        try:
            return pd.Timestamp(value).as_unit("ns")
        except (ValueError, OverflowError):
            pass
    return pd.to_datetime(value, errors="coerce")


ETF_REVERSE_SPLIT = "etf_reverse_split"


def reverse_split_quantity(event, quantity):
    exact = event["conversion_ratio"] * quantity
    return int(exact.to_integral_value(rounding=ROUND_CEILING))


def _validate_reverse_split(event, market):
    code = event["ts_code"]
    record, ex = event["record_date"], event["ex_date"]
    if (code in market.stocks or record not in market.day_index or ex not in market.day_index
            or market.day_index[ex] != market.day_index[record]+1):
        raise ValueError("ETF reverse split requires adjacent observed record and effect sessions")
    pre = event.get("source_sha256", "")
    post = event.get("conversion_confirmation_sha256", "")
    if (not str(event.get("source_ref", "")).startswith("https://") or pre == post
            or not all(re.fullmatch(r"[a-f0-9]{64}", str(x)) for x in (pre, post))):
        raise ValueError("ETF reverse split lacks original and confirmation evidence")
    ratio = Decimal(str(event["conversion_ratio"]))
    if (not ratio.is_finite() or not 0 < ratio < 1
            or event.get("conversion_rounding") != "ceil_funded_by_manager"):
        raise ValueError("ETF reverse split requires a supported ratio and account-level ceiling")
    if (any(pd.notna(event[key]) for key in ("pay_date", "pay_session"))
            or any(Decimal(str(event.get(key, 0))) != 0
                   for key in ("cash_per_share", "share_ratio", "taxable_bonus_per_share"))):
        raise ValueError("ETF reverse split requires a separately evidenced noncash event")
    event["conversion_ratio"] = ratio
    event["pay_date"] = event["pay_session"] = pd.NaT


def prepare_actions(market):
    """Check events that the mixed replay can process and preserve source gaps."""
    counts = Counter(row.get("event_id") for row in market.actions)
    issues = list(market.action_issues)
    actions = []
    for raw in market.actions:
        event_id, code = raw.get("event_id"), raw.get("ts_code")
        try:
            if not event_id or counts[event_id] != 1:
                raise ValueError("missing or repeated corporate-action identity")
            if code not in market.code_index:
                raise ValueError("unknown corporate-action instrument")
            event = dict(raw)
            for key in ("record_date", "ex_date", "pay_date", "pay_session", "share_available_date"):
                event[key] = _date(raw.get(key))
            if event.get("action_type") == ETF_REVERSE_SPLIT:
                _validate_reverse_split(event, market)
                if any(other is not raw and other.get("ts_code") == code
                       and _date(other.get("ex_date")) == event["ex_date"] for other in market.actions):
                    raise ValueError("simultaneous ETF distribution and conversion require separate sequence evidence")
                actions.append(event)
                continue
            record, ex, pay = (event[k] for k in ("record_date", "ex_date", "pay_date"))
            if any(pd.isna(d) for d in (record, ex, pay)) or not record < ex <= pay:
                raise ValueError("unresolved record, ex or investor payment chronology")
            if any(market.calendar[0] <= d <= market.calendar[-1] and d not in market.day_index for d in (record, ex)):
                raise ValueError("record or ex date is absent from the observed trading calendar")
            expected_pay_session = pay
            if pay not in market.day_index:
                i = market.calendar.searchsorted(pay)
                if i < len(market.calendar):
                    expected_pay_session = market.calendar[i]
            if event["pay_session"] != expected_pay_session:
                raise ValueError("payment session differs from investor payment date and trading calendar")
            for key in ("cash_per_share", "share_ratio", "taxable_bonus_per_share"):
                value = Decimal(str(event[key]))
                if not value.is_finite() or value < 0:
                    raise ValueError("missing or unsupported cash/share distribution amount")
                event[key] = float(value) if key == "share_ratio" else value
            if event["share_ratio"]:
                listing = event["share_available_date"]
                if pd.isna(listing) or listing < ex or code not in market.stocks:
                    raise ValueError("unresolved stock bonus listing or unsupported ETF share conversion")
        except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
            issues.append({**raw, "error": str(exc)})
        else:
            actions.append(event)
    return actions, issues


class DividendSchedule:
    """Validated terms for independent accounts on one frozen role market."""
    def __init__(self, market):
        self._market = market
        events, issues = prepare_actions(market)
        self._terms = (tuple(map(MappingProxyType, events)),
                       tuple(MappingProxyType(dict(issue)) for issue in issues))

    def for_market(self, market):
        if self._market is not market:
            raise ValueError("Dividend schedule belongs to a different frozen market")
        events, issues = self._terms
        # Holder-dependent fractional allocations append to this account only.
        return events, list(issues)


def action_issues(issues, positions, days):
    """Evaluate unresolved rights against the end-of-record holdings when known."""
    if not issues:
        return pd.DataFrame(columns=ISSUE_COLUMNS)
    affected_codes = {issue.get("ts_code") for issue in issues}
    held = {code: group.set_index("trade_date").position_after
            for code, group in positions.loc[positions.ts_code.isin(affected_codes)].groupby("ts_code")}
    rows = []
    for issue in issues:
        code = issue.get("ts_code")
        record, ex = _date(issue.get("record_date")), _date(issue.get("ex_date"))
        position = held.get(code)
        affects = False
        if position is not None:
            if pd.notna(record):
                if days[0] <= record <= days[-1]:
                    session = days[days.searchsorted(record, side="right") - 1]
                    affects = position.get(session, 0) > 0
            elif pd.notna(ex):
                if days[0] <= ex <= days[-1]:
                    if issue.get("exposure_basis") == "ownership_at_delisting":
                        prior = position.loc[position.index < ex]
                        affects = (not prior.empty and prior.iloc[-1] > 0) or position.get(ex, 0) > 0
                    else:
                        affects = position.loc[position.index <= ex].gt(0).any()
            else:
                affects = position.gt(0).any()
        rows.append({**issue, "record_date": record, "ex_date": ex, "pay_date": _date(issue.get("pay_date")),
                     "affects_positions": bool(affects)})
    return pd.DataFrame(rows, columns=ISSUE_COLUMNS)
