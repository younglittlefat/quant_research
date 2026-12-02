"""Deterministic, raw-price next-open replay for the two listed cash profiles."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, localcontext
from fractions import Fraction
from zoneinfo import ZoneInfo

from .listed_cash_rules import (
    A_SHARE, CN_TAX_FIFO_SOURCE, US_DIVIDEND_SOURCE, US_DIVIDEND_T1, US_DIVIDEND_TRANSITION_SOURCE,
    US_SETTLEMENT_CHANGE, US_STOCK, ZERO, BrokerTerms, CashProfile, a_share_profile,
    cn_dividend_tax_rate, fixed, money, trade_fees, us_stock_profile,
)


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    venue: str
    security_type: str = "common_stock"
    board: str = "main"
    issuer_country: str | None = None
    listed_from: date | None = None
    last_trade_day: date | None = None


@dataclass(frozen=True)
class OpenQuote:
    open_price: Decimal | None
    close_price: Decimal | None
    lagged_shares: int
    source_ref: str
    tick: Decimal = Decimal("0.01")
    lower_limit: Decimal | None = None
    upper_limit: Decimal | None = None
    restricted: bool = False
    halted: bool = False
    price_band_exempt: bool = False


@dataclass(frozen=True)
class CashOrder:
    order_id: str
    instrument_id: str
    day: date
    formed_on: date
    side: str
    quantity: int
    limit_price: Decimal | None = None


@dataclass(frozen=True)
class CashTarget:
    target_id: str
    instrument_id: str
    day: date
    formed_on: date
    weight: Decimal


@dataclass(frozen=True)
class CashDividend:
    action_id: str
    instrument_id: str
    record_day: date
    ex_day: date
    pay_day: date
    per_share: Decimal
    source_ref: str
    distribution_type: str = "ordinary_cash"
    available_at: datetime | None = None


@dataclass(frozen=True)
class StockSplit:
    action_id: str
    instrument_id: str
    ex_day: date
    numerator: int
    denominator: int
    source_ref: str
    available_at: datetime | None = None


@dataclass(frozen=True)
class Slippage:
    half_spread_bps: Decimal
    impact_bps: Decimal
    participation: Decimal
    source_ref: str

    def __post_init__(self) -> None:
        for key in ("half_spread_bps", "impact_bps", "participation"):
            fixed(getattr(self, key), key)
        if (not self.source_ref or self.half_spread_bps + self.impact_bps >= 10_000
                or not ZERO < self.participation <= 1):
            raise ValueError("Invalid execution cost, capacity or source")


@dataclass(frozen=True)
class CashReplay:
    profile_id: str
    broker_id: str
    currency: str
    account_id: str
    daily: tuple[dict, ...]
    orders: tuple[dict, ...]
    fills: tuple[dict, ...]
    fees: tuple[dict, ...]
    positions: tuple[dict, ...]
    actions: tuple[dict, ...]
    tax_lots: tuple[dict, ...]
    journal: tuple[dict, ...]
    targets: tuple[dict, ...]


@dataclass
class _TaxLot:
    lot_id: str
    acquired: date
    quantity: int
    dividend_basis: dict[str, Decimal] = field(default_factory=dict)


def _unique_ids(items: Sequence, key: str, label: str) -> dict:
    indexed = {getattr(item, key): item for item in items}
    if len(indexed) != len(items) or any(type(k) is not str or not k for k in indexed):
        raise ValueError(f"{label} requires distinct, nonempty IDs")
    return indexed


def _calendar(days: Sequence[date], label: str) -> tuple[date, ...]:
    result = tuple(days)
    if not result or any(type(day) is not date for day in result) or tuple(sorted(set(result))) != result:
        raise ValueError(f"{label} must contain ascending unique dates")
    return result


def _quote(profile: CashProfile, item: OpenQuote, day: date, code: str) -> None:
    label = f"{day} {code}"
    if not item.source_ref or type(item.lagged_shares) is not int or not 0 <= item.lagged_shares <= 1_000_000_000:
        raise ValueError(f"{label}: missing opening liquidity or quote source")
    fixed(item.tick, f"{label}: tick")
    if not item.tick or (profile.profile_id == A_SHARE and item.tick != Decimal("0.01")):
        raise ValueError(f"{label}: unsupported price tick")
    for price in (item.open_price, item.close_price, item.lower_limit, item.upper_limit):
        if price is not None:
            fixed(price, f"{label}: raw price")
            if price <= 0:
                raise ValueError(f"{label}: invalid raw price")
    if item.halted:
        return
    if item.open_price is None or item.close_price is None:
        raise ValueError(f"{label}: active security requires raw open and close prices")
    if item.lower_limit is not None or item.upper_limit is not None:
        if (item.lower_limit is None or item.upper_limit is None or item.price_band_exempt
                or not item.lower_limit <= item.open_price <= item.upper_limit):
            raise ValueError(f"{label}: inconsistent opening price bands")
    elif profile.profile_id == A_SHARE and not item.price_band_exempt:
        raise ValueError(f"{label}: A-share active quote requires observed price bands or an explicit exemption")


def _quantity_bands(cn, side, capacity, held):
    """Legal fill progressions as (least quantity, increment, largest index)."""
    if not cn:
        return ((1, 1, capacity - 1),)
    # The complete odd remainder may be sold alone or together with whole round lots.
    odd = held % 100 if side == "sell" else 0
    return tuple((base, 100, (capacity - base) // 100) for base in (100, odd) if 0 < base <= capacity)


def _action_inputs(profile, sessions, settlements, instruments, dividends, splits):
    _unique_ids((*dividends, *splits), "action_id", "Corporate actions")
    active = set(sessions)
    by_ex, by_split = defaultdict(list), defaultdict(list)
    timezone = ZoneInfo("Asia/Shanghai" if profile.profile_id == A_SHARE else "America/New_York")
    for event in sorted(dividends, key=lambda x: x.action_id):
        code = event.instrument_id
        label = f"{event.ex_day} {code} {event.action_id}"
        if (code not in instruments or not event.source_ref or event.distribution_type != "ordinary_cash"
                or any(type(day) is not date for day in (event.ex_day, event.record_day, event.pay_day))
                or event.pay_day < max(event.ex_day, event.record_day)):
            raise ValueError(f"{label}: unsupported or incomplete cash distribution")
        fixed(event.per_share, f"{label}: dividend per share")
        if event.per_share <= 0:
            raise ValueError(f"{label}: invalid dividend per share")
        if event.available_at is not None and (type(event.available_at) is not datetime
                or event.available_at.utcoffset() is None or event.available_at.astimezone(timezone).date() >= event.ex_day):
            raise ValueError(f"{label}: dividend notice requires an offset-aware timestamp before the ex session")
        if sessions[0] <= event.ex_day <= sessions[-1] and event.ex_day not in active:
            raise ValueError(f"{label}: ex date missing from market session calendar")
        if event.ex_day in active and profile.profile_id == A_SHARE:
            index = bisect_left(sessions, event.ex_day) - 1
            if event.record_day >= event.ex_day or (index >= 0 and sessions[index] != event.record_day):
                raise ValueError(f"{label}: unsupported gap between record date and ex session")
        if event.ex_day in active and profile.profile_id == US_STOCK:
            idx = bisect_left(settlements, event.record_day)
            delivering = idx < len(settlements) and settlements[idx] == event.record_day
            if event.record_day < US_DIVIDEND_T1:
                idx -= 1 if delivering else 2
            elif not delivering:
                idx -= 1
            if (idx < 0 or idx >= len(settlements) or settlements[idx] != event.ex_day
                    or event.ex_day == US_SETTLEMENT_CHANGE):
                raise ValueError(f"{label}: ex date differs from the ordinary US dividend calendar")
        if event.ex_day in active:
            by_ex[event.ex_day].append(event)
    for event in sorted(splits, key=lambda x: x.action_id):
        label = f"{event.ex_day} {event.instrument_id} {event.action_id}"
        if (event.instrument_id not in instruments or not event.source_ref or type(event.ex_day) is not date
                or any(type(x) is not int or not 1 <= x <= 10_000 for x in (event.numerator, event.denominator))):
            raise ValueError(f"{label}: unsupported or incomplete split")
        if sessions[0] <= event.ex_day <= sessions[-1] and event.ex_day not in active:
            raise ValueError(f"{label}: split date missing from market session calendar")
        if event.ex_day in active:
            by_split[event.ex_day].append(event)
    for day in by_split.keys() & by_ex.keys():
        if {e.instrument_id for e in by_split[day]} & {e.instrument_id for e in by_ex[day]}:
            raise ValueError(f"{day}: same-instrument split and dividend ordering requires a specific contract")
    return by_ex, by_split


class _Account:
    def __init__(self, profile, account_id, initial_cash, sessions, settlements, instruments, quotes, slippage):
        self.profile = profile
        self.account_id = account_id
        self.settled = initial_cash
        self.sessions = sessions
        self.settlements = settlements
        self.instruments = instruments
        self.quotes = quotes
        self.slippage = slippage
        self.cn = profile.profile_id == A_SHARE
        self.holdings = defaultdict(int)
        self.tax = defaultdict(list)
        self.pending_trades = []
        self.pending_dividends = []
        self.pending_tax = []
        self.marks = {}
        self.daily, self.orders, self.fills, self.fees = [], [], [], []
        self.positions, self.actions, self.tax_lots, self.journal, self.targets = [], [], [], [], []

    def post(self, day, kind, amount=ZERO, *, phase, effective_day=None, instrument_id=None, source_ref, **links):
        self.journal.append({
            "event_id": len(self.journal) + 1, "account_id": self.account_id,
            "day": day, "effective_day": effective_day or day, "posting_day": day, "phase": phase,
            "instrument_id": instrument_id, "currency": self.profile.currency, "amount": amount,
            "type": kind, "rule_version": self.profile.profile_id, "source_ref": source_ref, **links,
        })

    def settlement_day(self, day, code):
        index = bisect_right(self.settlements, day) - 1 + self.profile.settlement_lag(day)
        if index >= len(self.settlements):
            raise ValueError(f"{day} {code}: settlement calendar does not cover the trade")
        return self.settlements[index]

    def cash_state(self):
        receivable = sum((amount for _, amount, _ in self.pending_trades if amount > 0), ZERO)
        payable = -sum((amount for _, amount, _ in self.pending_trades if amount < 0), ZERO)
        tax = sum((amount for _, _, amount, _, _ in self.pending_tax), ZERO)
        withdrawable = max(ZERO, self.settled - payable - tax)
        available = max(ZERO, self.settled - payable - tax + (receivable if self.cn else ZERO))
        return receivable, payable, tax, available, withdrawable

    def open_cash(self, day):
        remaining = []
        for due, amount, fill in self.pending_trades:
            if due <= day:
                self.settled += amount
                self.post(day, "trade_settlement", amount, phase="before_open", effective_day=due,
                          instrument_id=fill["instrument_id"], source_ref=fill["source_ref"], order_id=fill["order_id"])
            else:
                remaining.append((due, amount, fill))
        self.pending_trades = remaining
        self.pay_dividends(day, "before_open")
        reserved = self.cash_state()[1]
        outstanding = []
        for sale_day, code, amount, action, lots in self.pending_tax:
            # ChinaClear transmits a sale's withholding instruction before the next trading open.
            if sale_day < day and self.settled - reserved >= amount:
                self.settled -= amount
                self.post(day, "deferred_tax_collection", -amount, phase="before_open", effective_day=sale_day,
                          instrument_id=code, source_ref=CN_TAX_FIFO_SOURCE, action_id=action, lot_ids=lots)
            else:
                outstanding.append((sale_day, code, amount, action, lots))
        self.pending_tax = outstanding

    def pay_dividends(self, day, phase):
        remaining = []
        for event, quantity, gross, withheld, rate, tax_source in self.pending_dividends:
            due = event.pay_day < day if phase == "before_open" else event.pay_day <= day
            if not due:
                remaining.append((event, quantity, gross, withheld, rate, tax_source))
                continue
            self.settled += gross - withheld
            self.post(day, "dividend_payment", gross, phase=phase, effective_day=event.pay_day,
                      instrument_id=event.instrument_id, source_ref=event.source_ref, action_id=event.action_id)
            self.post(day, "dividend_withholding", -withheld, phase=phase, effective_day=event.pay_day,
                      instrument_id=event.instrument_id, source_ref=tax_source, action_id=event.action_id)
            self.actions.append({
                "day": day, "action_id": event.action_id, "instrument_id": event.instrument_id, "type": "payment",
                "quantity": quantity, "gross": gross, "withholding": withheld, "net": gross - withheld,
                "rate": rate, "record_day": event.record_day, "effective_day": event.pay_day,
                "source_ref": event.source_ref, "tax_source_ref": tax_source,
                "information_at": event.available_at.isoformat() if event.available_at is not None else None,
                "entitlement_rule_ref": self.entitlement_rule_ref(event),
            })
        self.pending_dividends = remaining

    def ex_dividend(self, day, event):
        code = event.instrument_id
        quantity = self.holdings[code]
        if not quantity:
            return
        if not self.profile.broker.valid_from <= event.pay_day <= self.profile.broker.valid_through:
            raise ValueError(f"{day} {code} {event.action_id}: payment lies outside verified broker, withholding and rules coverage")
        self.profile.check_session(event.pay_day)
        rate, tax_source = self.profile.withholding(event.pay_day)
        gross = money(event.per_share * quantity)
        withheld = money(gross * rate)
        self.pending_dividends.append((event, quantity, gross, withheld, rate, tax_source))
        if self.cn:
            for lot in self.tax[code]:
                lot.dividend_basis[event.action_id] = event.per_share * lot.quantity
        self.post(day, "dividend_entitlement", gross, phase="before_open", instrument_id=code,
                  source_ref=event.source_ref, action_id=event.action_id, quantity=quantity,
                  information_at=event.available_at.isoformat() if event.available_at is not None else None)
        self.post(day, "withholding_liability", -withheld, phase="before_open", instrument_id=code,
                  source_ref=tax_source, action_id=event.action_id)
        self.actions.append({
            "day": day, "action_id": event.action_id, "instrument_id": code, "type": "entitlement",
            "quantity": quantity, "gross": gross, "withholding": withheld, "net": gross - withheld,
            "rate": rate, "record_day": event.record_day, "effective_day": day,
            "source_ref": event.source_ref, "tax_source_ref": tax_source,
            "information_at": event.available_at.isoformat() if event.available_at is not None else None,
            "entitlement_rule_ref": self.entitlement_rule_ref(event),
        })

    def entitlement_rule_ref(self, event):
        if self.cn:
            return CN_TAX_FIFO_SOURCE
        if event.record_day == US_SETTLEMENT_CHANGE:
            return US_DIVIDEND_TRANSITION_SOURCE
        return US_DIVIDEND_SOURCE

    def split(self, day, event):
        code = event.instrument_id
        quantity = self.holdings[code]
        if not quantity:
            return
        result, residual = divmod(quantity * event.numerator, event.denominator)
        if residual:
            raise ValueError(f"{day} {code} {event.action_id}: fractional split or cash-in-lieu lacks a contract")
        for lot in self.tax[code]:
            lot.quantity, residual = divmod(lot.quantity * event.numerator, event.denominator)
            if residual:
                raise ValueError(f"{day} {code} {event.action_id}: fractional split tax lot lacks a contract")
        self.holdings[code] = result
        # The old mark is on the pre-split share basis, even when the security is suspended.
        if code in self.marks:
            mark, mark_day = self.marks[code]
            self.marks[code] = (mark * event.denominator / event.numerator, mark_day)
        self.post(day, "split", phase="before_open", instrument_id=code, source_ref=event.source_ref,
                  action_id=event.action_id, quantity=result - quantity)
        self.actions.append({
            "day": day, "action_id": event.action_id, "instrument_id": code, "type": "split",
            "old_quantity": quantity, "quantity": result, "source_ref": event.source_ref,
        })

    def book_tax_movement(self, day, code, quantity):
        if quantity > 0:
            self.tax[code].append(_TaxLot(f"{code}:{day}", day, quantity))
            self.post(day, "tax_lot_acquisition", phase="close", instrument_id=code,
                      source_ref=CN_TAX_FIFO_SOURCE, lot_id=f"{code}:{day}", quantity=quantity)
            return
        net_sale = -quantity
        reductions = defaultdict(list)
        for lot in self.tax[code]:
            if not net_sale:
                break
            sold = min(net_sale, lot.quantity)
            rate = cn_dividend_tax_rate(lot.acquired, day)
            self.post(day, "tax_lot_disposition", phase="close", instrument_id=code,
                      source_ref=CN_TAX_FIFO_SOURCE, lot_id=lot.lot_id, quantity=-sold, rate=rate)
            for action_id, basis in lot.dividend_basis.items():
                released = basis if sold == lot.quantity else basis * sold / lot.quantity
                lot.dividend_basis[action_id] -= released
                reductions[action_id].append((lot.lot_id, sold, released, rate))
            lot.quantity -= sold
            net_sale -= sold
        if net_sale:
            raise AssertionError("Tax net share movement exceeds FIFO inventory")
        self.tax[code] = [lot for lot in self.tax[code] if lot.quantity]
        for action_id, dispositions in sorted(reductions.items()):
            amount = money(sum((basis * rate for _, _, basis, rate in dispositions), ZERO))
            lot_ids = tuple(item[0] for item in dispositions)
            self.post(day, "deferred_tax_accrual", -amount, phase="close", instrument_id=code,
                      source_ref=CN_TAX_FIFO_SOURCE, action_id=action_id, lot_ids=lot_ids,
                      dispositions=tuple(dispositions))
            if amount:
                self.pending_tax.append((day, code, amount, action_id, lot_ids))

    def price(self, quote, side, quantity, full_capacity):
        spread = self.slippage.half_spread_bps
        impact = self.slippage.impact_bps * quantity / full_capacity
        cost = (Fraction(spread) + Fraction(self.slippage.impact_bps) * quantity / full_capacity) / 10_000
        if side == "sell":
            cost = -cost
        exact_ticks = Fraction(quote.open_price) * (1 + cost) / Fraction(quote.tick)
        ticks, residual = divmod(exact_ticks.numerator, exact_ticks.denominator)
        price = (ticks + int(side == "buy" and residual > 0)) * quote.tick
        return price, spread, impact

    def execute(self, day, order, sellable, remaining):
        code, side = order.instrument_id, order.side
        venue = self.instruments[code].venue
        requested = order.quantity
        quote = self.quotes.get((day, code))
        if quote is None:
            raise ValueError(f"{day} {code}: opening quote missing")
        if order.limit_price is not None and order.limit_price % quote.tick:
            return 0, "invalid_limit_tick"
        sellable_shares = sellable.get(code, 0)
        if self.cn and (requested > 1_000_000 or (requested % 100 and (
                side == "buy" or requested % 100 != sellable_shares % 100))):
            return 0, "invalid_trading_unit"
        if quote.halted or quote.restricted:
            return 0, "halted" if quote.halted else "restricted"
        if ((side == "buy" and quote.open_price == quote.upper_limit)
                or (side == "sell" and quote.open_price == quote.lower_limit)):
            return 0, "limit_queue_unknown"
        full_capacity = int(quote.lagged_shares * self.slippage.participation)
        remaining.setdefault(code, full_capacity)
        maximum = min(requested, remaining[code], sellable.get(code, 0) if side == "sell" else requested)
        if not maximum:
            return 0, "no_sellable_shares" if side == "sell" and not sellable.get(code, 0) else "no_open_capacity"
        settlement = self.settlement_day(day, code)
        available = self.cash_state()[3]

        def cost(quantity):
            price, spread, impact = self.price(quote, side, quantity, full_capacity)
            # Adverse rounding or impact can consume the price allowance. Resize at the legal tick.
            if (price <= 0 or (quote.lower_limit is not None and not quote.lower_limit <= price <= quote.upper_limit)
                    or (order.limit_price is not None
                        and (price > order.limit_price if side == "buy" else price < order.limit_price))):
                return None, "price_constraint"
            notional = money(price * quantity)
            fees = trade_fees(self.profile, venue=venue, day=day, settlement_day=settlement,
                              side=side, quantity=quantity, price=price)
            total_fee = sum((fee.amount for fee in fees), ZERO)
            cash_effect = money((notional if side == "sell" else -notional) - total_fee)
            if side == "buy" and cash_effect >= 0:
                raise ValueError(f"{day} {code}: modeled buyer rebate exhausts its trade value")
            if cash_effect < -available:
                return None, "insufficient_buying_power"
            return (price, spread, impact, notional, fees, total_fee, cash_effect), None

        reason = "cash_capacity_or_sellable"
        best = None
        quantity = 0
        for base, step, hi in _quantity_bands(self.cn, side, maximum, sellable_shares):
            greatest = base + hi * step
            if greatest <= quantity:
                continue
            trial, blocked = cost(greatest)
            if trial is not None:
                quantity, best = greatest, trial
                continue
            reason = blocked
            lo, hi = max(0, (quantity - base) // step + 1), hi - 1
            while lo <= hi:
                middle = (lo + hi) // 2
                size = base + middle * step
                trial, blocked = cost(size)
                if trial is None:
                    # For a sell, minimum commission can consume the smallest proceeds.
                    if side == "sell" and blocked == "insufficient_buying_power":
                        lo = middle + 1
                    else:
                        hi = middle - 1
                    reason = blocked
                else:
                    quantity, best = size, trial
                    lo = middle + 1
        if best is None:
            return 0, reason
        price, spread, impact, notional, fees, total_fee, cash_effect = best
        signed = quantity if side == "buy" else -quantity
        fill = {
            "day": day, "order_id": order.order_id, "instrument_id": code, "venue": venue, "side": side,
            "quantity": quantity, "signed_quantity": signed, "reference_price": quote.open_price,
            "price": price, "slippage": money((price - quote.open_price) * signed),
            "half_spread_bps": spread, "impact_bps": impact, "lagged_shares": quote.lagged_shares,
            "execution_source_ref": self.slippage.source_ref, "notional": notional,
            "settlement_day": settlement, "fees": total_fee, "cash_effect": cash_effect,
            "source_ref": quote.source_ref, "formed_on": order.formed_on,
        }
        self.fills.append(fill)
        self.fees.extend({"day": day, "order_id": order.order_id, "instrument_id": code, **vars(fee)} for fee in fees)
        self.post(day, "fill", notional if side == "sell" else -notional, phase="open", instrument_id=code,
                  source_ref=quote.source_ref, order_id=order.order_id, quantity=signed)
        for fee in fees:
            self.post(day, "trade_fee", -fee.amount, phase="open", effective_day=fee.charge_day,
                      instrument_id=code, source_ref=fee.source_ref, order_id=order.order_id, fee=fee.name)
        self.pending_trades.append((settlement, cash_effect, fill))
        self.holdings[code] += signed
        if side == "sell" or not self.cn:
            sellable[code] = sellable.get(code, 0) + signed
        remaining[code] -= quantity
        return quantity, reason if quantity < requested else None

    def value(self, day, session_index, sellable, max_stale):
        positions = ZERO
        liquidation_tax = ZERO
        for code, quantity in sorted(self.holdings.items()):
            if not quantity:
                continue
            quote = self.quotes.get((day, code))
            if quote is None:
                raise ValueError(f"{day} {code}: held security has no valuation or status")
            if quote.close_price is not None:
                self.marks[code] = (quote.close_price, session_index)
            if code not in self.marks or session_index - self.marks[code][1] > max_stale:
                raise ValueError(f"{day} {code}: required closing valuation or authorized stale mark missing")
            mark, mark_index = self.marks[code]
            value = money(quantity * mark)
            positions += value
            self.positions.append({
                "day": day, "instrument_id": code, "quantity": quantity, "sellable_quantity": sellable.get(code, 0),
                "close_price": mark, "mark_day": self.sessions[mark_index], "stale_sessions": session_index - mark_index,
                "market_value": value, "source_ref": self.quotes[(self.sessions[mark_index], code)].source_ref,
            })
            by_dividend = defaultdict(Decimal)
            for lot in self.tax[code]:
                rate = cn_dividend_tax_rate(lot.acquired, day)
                for action_id, basis in lot.dividend_basis.items():
                    by_dividend[action_id] += basis * rate
                self.tax_lots.append({
                    "day": day, "instrument_id": code, "lot_id": lot.lot_id, "acquired": lot.acquired,
                    "quantity": lot.quantity, "dividend_basis": dict(sorted(lot.dividend_basis.items())),
                })
            liquidation_tax += sum((money(value) for value in by_dividend.values()), ZERO)
        trade_receivable, trade_payable, tax, available, withdrawable = self.cash_state()
        div_receivable = sum((gross for _, _, gross, _, _, _ in self.pending_dividends), ZERO)
        div_tax = sum((tax for _, _, _, tax, _, _ in self.pending_dividends), ZERO)
        nav = money(self.settled + trade_receivable - trade_payable + div_receivable - div_tax - tax + positions)
        self.daily.append({
            "day": day, "settled_cash": money(self.settled), "available_cash": available,
            "withdrawable_cash": withdrawable, "trade_receivable": trade_receivable, "trade_payable": trade_payable,
            "dividend_receivable": div_receivable, "withholding_payable": div_tax, "deferred_tax_payable": tax,
            "market_value": positions, "nav": nav, "hypothetical_liquidation_tax": liquidation_tax,
            "nav_after_hypothetical_liquidation_tax": money(nav - liquidation_tax),
        })


def _validate_next_open(sessions, symbols, item, identifier):
    label = f"{item.day} {item.instrument_id} {identifier}"
    if type(item.day) is not date or type(item.formed_on) is not date:
        raise ValueError(f"{label}: market clocks must be exchange-local dates")
    i = bisect_left(sessions, item.day)
    if (item.instrument_id not in symbols or i == len(sessions) or sessions[i] != item.day
            or item.formed_on >= item.day or (i and sessions[i - 1] != item.formed_on)):
        raise ValueError(f"{label}: invalid next-open order or target")


def _target_orders(targets, quotes, held, nav, splits, cn):
    orders, rows = [], []
    ratios = {}
    for event in splits:
        numerator, denominator = ratios.get(event.instrument_id, (1, 1))
        ratios[event.instrument_id] = numerator * event.numerator, denominator * event.denominator
    for target in sorted(targets, key=lambda x: x.target_id):
        code = target.instrument_id
        quote = quotes.get((target.formed_on, code))
        prior_price = quote.close_price if quote is not None else None
        if target.weight:
            if prior_price is None or not quote.source_ref:
                raise ValueError(f"{target.formed_on} {code}: frozen formation closing price and source required for target")
            fixed(prior_price, f"{target.formed_on} {code}: target formation price")
            if prior_price <= 0:
                raise ValueError(f"{target.formed_on} {code}: target formation price must be positive")
        if prior_price is not None:
            numerator, denominator = ratios.get(code, (1, 1))
            exact_price = Fraction(prior_price) * denominator / numerator
            prior_price = prior_price * denominator / numerator
        desired = int(Fraction(max(ZERO, nav) * target.weight) / exact_price) if target.weight else 0
        old = held.get(code, 0)
        delta = desired - old
        if cn and desired:
            rounded = abs(delta) // 100 * 100
            delta = rounded if delta > 0 else -rounded
        if abs(delta) > 1_000_000_000:
            raise OverflowError(f"{target.day} {code}: generated target quantity exceeds the account range")
        rows.append({
            **vars(target), "formation_close": prior_price, "formation_nav": nav,
            "formation_quote_source": quote.source_ref if quote is not None else None,
            "target_shares_before_lot_rounding": desired, "shares_before_order": old, "signed_order_quantity": delta,
        })
        if delta:
            orders.append(CashOrder(
                target.target_id, code, target.day, target.formed_on, "buy" if delta > 0 else "sell", abs(delta),
            ))
    return orders, rows


def replay_cash(
    profile: CashProfile, *, initial_cash: Decimal, sessions: Sequence[date],
    settlement_sessions: Sequence[date], instruments: Sequence[Instrument],
    quotes: Mapping[tuple[date, str], OpenQuote], orders: Sequence[CashOrder] = (),
    slippage: Slippage, dividends: Sequence[CashDividend] = (), splits: Sequence[StockSplit] = (),
    max_stale_sessions: int = 0, account_id: str = "cash", targets: Sequence[CashTarget] = (), execution_fault=None,
) -> CashReplay:
    """Replay one independent, empty-start account under a frozen next-open contract.

    The trusted caller supplies unadjusted prices, a lagged opening capacity input and
    historical event vintages. The settlement calendar must include the needed tail.
    Parent-session orders are consumed at their explicit next open, sell then buy,
    and each side is ordered by ID. Any residual expires at that open.
    """
    fixed(initial_cash, "Initial cash")
    if initial_cash <= 0 or money(initial_cash) != initial_cash:
        raise ValueError("Initial cash must be a positive whole-cent amount")
    if type(account_id) is not str or not account_id or type(max_stale_sessions) is not int or max_stale_sessions < 0:
        raise ValueError("Account ID and a nonnegative stale valuation limit are required")
    sessions = _calendar(sessions, "Trade sessions")
    settlements = _calendar(settlement_sessions, "Settlement sessions")
    for day in sessions:
        profile.check_session(day)
    if settlements[0] > sessions[0]:
        raise ValueError("Settlement calendar must cover the first trade session")
    symbols = _unique_ids(instruments, "instrument_id", "Instruments")
    for item in instruments:
        country = "CN" if profile.profile_id == A_SHARE else "US"
        if (item.venue not in profile.venues or item.security_type != "common_stock"
                or item.board != "main" or item.issuer_country != country
                or any(x is not None and type(x) is not date for x in (item.listed_from, item.last_trade_day))
                or (item.listed_from and item.last_trade_day and item.listed_from > item.last_trade_day)):
            raise ValueError(f"{item.instrument_id}: unsupported venue, board, issuer domicile or security type")
    if orders and targets:
        raise ValueError("Use either frozen target weights or explicit engineering orders")
    _unique_ids(orders, "order_id", "Orders")
    _unique_ids(targets, "target_id", "Targets")
    by_day = defaultdict(list)
    for order in orders:
        _validate_next_open(sessions, symbols, order, order.order_id)
        if (order.side not in ("buy", "sell") or type(order.quantity) is not int
                or not 0 < order.quantity <= 1_000_000_000):
            raise ValueError(f"{order.day} {order.instrument_id} {order.order_id}: invalid next-open order")
        if order.limit_price is not None:
            fixed(order.limit_price, f"{order.order_id}: order limit")
            if order.limit_price <= 0:
                raise ValueError(f"{order.order_id}: invalid order limit")
        by_day[order.day].append(order)
    target_days = defaultdict(list)
    seen = set()
    for target in targets:
        _validate_next_open(sessions, symbols, target, target.target_id)
        fixed(target.weight, f"{target.target_id}: target weight")
        if target.weight > 1 or (target.day, target.instrument_id) in seen:
            raise ValueError(f"{target.day} {target.instrument_id}: invalid or duplicate target weight")
        seen.add((target.day, target.instrument_id))
        target_days[target.day].append(target)
    for day, day_targets in target_days.items():
        if sum(t.weight for t in day_targets) > 1:
            raise ValueError(f"{day}: target weights exceed one")
    dividend_days, split_days = _action_inputs(profile, sessions, settlements, symbols, dividends, splits)
    with localcontext() as context:
        context.prec = 48
        account = _Account(profile, account_id, initial_cash, sessions, settlements, symbols, quotes, slippage)
        account.post(sessions[0], "initial_capital", initial_cash, phase="before_open", source_ref="account_contract")
        for session_index, day in enumerate(sessions):
            account.open_cash(day)
            for event in split_days[day]:
                account.split(day, event)
            for event in dividend_days[day]:
                account.ex_dividend(day, event)
            before = dict(account.holdings)
            if day in target_days:
                prior_nav = account.daily[-1]["nav"] if account.daily else initial_cash
                by_day[day], rows = _target_orders(target_days[day], quotes, before, prior_nav, split_days[day], account.cn)
                account.targets.extend(rows)
            sellable = before.copy()
            remaining = {}
            for code in sorted({order.instrument_id for order in by_day[day]} | {c for c, q in before.items() if q}):
                security = symbols[code]
                if security.last_trade_day is not None and day > security.last_trade_day:
                    raise ValueError(f"{day} {code}: quote or position extends past last trade; delisting consideration unsupported")
                if security.listed_from is not None and day < security.listed_from:
                    raise ValueError(f"{day} {code}: order or position precedes the first eligible listing")
                if (day, code) not in quotes:
                    raise ValueError(f"{day} {code}: required quote or suspension status missing")
                _quote(profile, quotes[(day, code)], day, code)
            for order in sorted(by_day[day], key=lambda x: (x.side != "sell", x.order_id)):
                if execution_fault is not None and execution_fault(day, order.instrument_id, order.side == "buy"):
                    filled, reason = 0, "stress_order_omitted"
                else:
                    filled, reason = account.execute(day, order, sellable, remaining)
                account.orders.append({
                    **vars(order), "filled_quantity": filled, "unfilled_quantity": order.quantity - filled,
                    "status": "filled" if filled == order.quantity else ("partial_expired" if filled else "expired"),
                    "reason": reason,
                })
            if account.cn:
                for code in sorted(account.holdings):
                    delta = account.holdings[code] - before.get(code, 0)
                    if delta:
                        account.book_tax_movement(day, code, delta)
            account.pay_dividends(day, "close")
            account.value(day, session_index, sellable, max_stale_sessions)
    return CashReplay(
        profile.profile_id, profile.broker.broker_id, profile.currency, account_id,
        *(tuple(getattr(account, table)) for table in (
            "daily", "orders", "fills", "fees", "positions", "actions", "tax_lots", "journal", "targets",
        )),
    )


def verify_cash(*args, **kwargs):
    """Reconcile account outputs against service-supplied inputs."""
    from .listed_cash_audit import verify_cash as verify
    return verify(*args, **kwargs)
