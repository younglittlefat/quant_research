"""Independent reconciliation of the listed cash ledgers from frozen inputs and fills."""
from __future__ import annotations

from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from math import ceil, floor

from .listed_cash import (
    CashDividend, CashOrder, CashReplay, CashTarget, Instrument, OpenQuote, Slippage, StockSplit,
    _quantity_bands, _target_orders,
)
from .listed_cash_rules import (
    A_SHARE, CN_TAX_FIFO_SOURCE, US_DIVIDEND_SOURCE, US_DIVIDEND_TRANSITION_SOURCE, US_SETTLEMENT_CHANGE,
    ZERO, CashProfile, cn_dividend_tax_rate, money, trade_fees,
)


def _require(condition, reason):
    if not condition:
        raise ValueError(f"Listed cash reconciliation failed: {reason}")


def _group(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return groups


def _opening_price(quote, slippage, side, quantity, capacity):
    impact = Fraction(slippage.impact_bps) * Fraction(quantity, capacity)
    direction = 1 if side == "buy" else -1
    reference = Fraction(quote.open_price) / Fraction(quote.tick)
    raw_ticks = reference + reference * (Fraction(slippage.half_spread_bps) + impact) * direction / 10_000
    rounded = ceil(raw_ticks) if side == "buy" else floor(raw_ticks)
    return rounded * quote.tick, Decimal(impact.numerator) / impact.denominator


def _extra_fill(profile, quote, slippage, operation, used, held, filled, available, venue, settlements):
    """Challenge undersized/omitted fills at the next legal size and capacity endpoint."""
    cn = profile.profile_id == A_SHARE
    side = operation.side
    requested = operation.quantity
    tick_error = operation.limit_price is not None and operation.limit_price % quote.tick
    if (tick_error or quote.halted or quote.restricted
            or (side == "buy" and quote.open_price == quote.upper_limit)
            or (side == "sell" and quote.open_price == quote.lower_limit)
            or (cn and (requested > 1_000_000
                        or (requested % 100 and (side == "buy" or requested % 100 != held % 100))))):
        return False
    capacity = int(quote.lagged_shares * slippage.participation)
    limit = min(requested, capacity - used, held if side == "sell" else requested)
    if limit <= filled:
        return False
    for base, step, last in _quantity_bands(cn, side, limit, held):
        following = base + max(0, (filled - base) // step + 1) * step
        largest = base + last * step
        if following > largest:
            continue
        for quantity in {following, largest}:
            price, _ = _opening_price(quote, slippage, side, quantity, capacity)
            if (price <= 0 or (quote.lower_limit is not None and not quote.lower_limit <= price <= quote.upper_limit)
                    or (operation.limit_price is not None
                        and (price > operation.limit_price if side == "buy" else price < operation.limit_price))):
                continue
            ix = bisect_right(settlements, operation.day) + profile.settlement_lag(operation.day) - 1
            _require(ix < len(settlements), f"{operation.day} {operation.order_id} missing settlement calendar tail")
            assessments = trade_fees(profile, venue=venue, day=operation.day, settlement_day=settlements[ix],
                                      side=side, quantity=quantity, price=price)
            value = money(price * quantity) * (1 if side == "sell" else -1)
            if value - sum((fee.amount for fee in assessments), ZERO) >= -available:
                return True
    return False


def verify_cash(
    result: CashReplay, profile: CashProfile, *, initial_cash: Decimal, sessions: Sequence[date],
    settlement_sessions: Sequence[date], instruments: Sequence[Instrument],
    quotes: Mapping[tuple[date, str], OpenQuote], orders: Sequence[CashOrder] = (),
    slippage: Slippage, dividends: Sequence[CashDividend] = (), splits: Sequence[StockSplit] = (),
    max_stale_sessions: int = 0, account_id: str = "cash", targets: Sequence[CashTarget] = (),
) -> dict:
    """Use orders, audited fills and dated terms to rebuild monetary balances and positions."""
    with localcontext() as context:
        context.prec = 48
        return _reconcile(result, profile, initial_cash, tuple(sessions), tuple(settlement_sessions),
                          instruments, quotes, orders, slippage, dividends, splits, max_stale_sessions, account_id, targets)


def _reconcile(result, profile, initial, sessions, settlements, instruments, quotes, requests,
               slippage, dividends, splits, max_stale, account_id, targets):
    _require((result.profile_id, result.broker_id, result.currency, result.account_id)
             == (profile.profile_id, profile.broker.broker_id, profile.currency, account_id), "account identity")
    securities = {i.instrument_id: i for i in instruments}
    venue = {i.instrument_id: i.venue for i in instruments}
    cn = profile.profile_id == A_SHARE
    _require(tuple(row["day"] for row in result.daily) == sessions, "daily calendar")
    requests_by_day = _group(list(map(vars, requests)), "day")
    targets_by_day = _group(list(map(vars, targets)), "day")
    target_rows_by_day = _group(result.targets, "day")
    orders_by_day = _group(result.orders, "day")
    fills_by_order = _group(result.fills, "order_id")
    fees_by_order = _group(result.fees, "order_id")
    _require(set(fills_by_order) <= {o["order_id"] for o in result.orders}, "unknown order fill")
    _require(set(fees_by_order) == set(fills_by_order), "fee coverage for fills")
    _require(tuple(result.orders) == tuple(sorted(result.orders, key=lambda o: (o["day"], o["side"] != "sell", o["order_id"])))
             and len({o["order_id"] for o in result.orders}) == len(result.orders), "order ordering and uniqueness")
    _require([f["order_id"] for f in result.fills] == [o["order_id"] for o in result.orders if fills_by_order[o["order_id"]]],
             "fill order")
    position_rows = _group(result.positions, "day")
    lot_rows = _group(result.tax_lots, "day")
    ex_by_day = _group([vars(event) for event in sorted(dividends, key=lambda x: x.action_id)], "ex_day")
    splits_by_day = _group([vars(event) for event in sorted(splits, key=lambda x: x.action_id)], "ex_day")
    balances, tax_fifo, marks = Counter(), defaultdict(list), {}
    pending_trades, pending_dividends, deferred = {}, {}, {}
    journal_amounts = Counter()
    action_rows = []
    settled = initial
    prior_nav = initial

    def post(day, kind, *, amount=ZERO, code=None, order=None, action=None, lot=None, quantity=None,
             effective=None, fee=None, phase):
        journal_amounts[day, kind, code, order, action, lot, quantity, effective or day, fee, phase, amount] += 1

    def funds():
        credit = sum((t["cash_effect"] for t in pending_trades.values() if t["cash_effect"] > 0), ZERO)
        debit = -sum((t["cash_effect"] for t in pending_trades.values() if t["cash_effect"] < 0), ZERO)
        tax = sum(deferred.values(), ZERO)
        return credit, debit, tax, max(ZERO, settled - debit - tax + (credit if cn else ZERO))

    def payment(day, by_open):
        nonlocal settled
        for action, (pay, row) in tuple(pending_dividends.items()):
            if pay < day or (not by_open and pay == day):
                del pending_dividends[action]
                settled += row["net"]
                action_rows.append({**row, "day": day, "type": "payment", "effective_day": pay})
                for kind, amount in (("dividend_payment", row["gross"]), ("dividend_withholding", -row["withholding"])):
                    post(day, kind, amount=amount, code=row["instrument_id"], action=action, effective=pay,
                         phase="before_open" if by_open else "close")

    post(sessions[0], "initial_capital", amount=initial, phase="before_open")
    for index, day in enumerate(sessions):
        day_label = day.isoformat()
        for order_id, fill in tuple(pending_trades.items()):
            if fill["settlement_day"] <= day:
                settled += fill["cash_effect"]
                del pending_trades[order_id]
                post(day, "trade_settlement", amount=fill["cash_effect"], code=fill["instrument_id"],
                     order=order_id, effective=fill["settlement_day"], phase="before_open")
        payment(day, True)
        for (sale_day, code, action), amount in tuple(deferred.items()):
            if sale_day < day and settled - funds()[1] >= amount:
                settled -= amount
                del deferred[sale_day, code, action]
                post(day, "deferred_tax_collection", amount=-amount, code=code, action=action,
                     effective=sale_day, phase="before_open")
        for event in splits_by_day[day]:
            code = event["instrument_id"]
            previous = balances[code]
            if not previous:
                continue
            ratio = event["numerator"], event["denominator"]
            balances[code], residual = divmod(previous * ratio[0], ratio[1])
            _require(not residual, f"{day_label} {code} split remainder")
            for lot in tax_fifo[code]:
                lot["quantity"], residual = divmod(lot["quantity"] * ratio[0], ratio[1])
                _require(not residual, f"{day_label} {code} lot split remainder")
            if code in marks:
                mark, mark_index = marks[code]
                marks[code] = (mark * ratio[1] / ratio[0], mark_index)
            action_rows.append({k: event[k] for k in ("instrument_id", "action_id", "source_ref")} | {
                "day": day, "type": "split", "old_quantity": previous, "quantity": balances[code],
            })
            post(day, "split", code=code, action=event["action_id"], quantity=balances[code] - previous, phase="before_open")
        for event in ex_by_day[day]:
            code, action = event["instrument_id"], event["action_id"]
            quantity = balances[code]
            if not quantity:
                continue
            gross = money(event["per_share"] * quantity)
            rate, tax_source = profile.withholding(event["pay_day"])
            tax = money(rate * gross)
            row = {k: event[k] for k in ("action_id", "instrument_id", "record_day", "source_ref")} | {
                "day": day, "type": "entitlement", "effective_day": day, "quantity": quantity,
                "gross": gross, "rate": rate, "withholding": tax, "net": gross - tax, "tax_source_ref": tax_source,
                "information_at": event["available_at"].isoformat() if event["available_at"] is not None else None,
                "entitlement_rule_ref": (CN_TAX_FIFO_SOURCE if cn else US_DIVIDEND_TRANSITION_SOURCE
                                         if event["record_day"] == US_SETTLEMENT_CHANGE else US_DIVIDEND_SOURCE),
            }
            action_rows.append(row)
            pending_dividends[action] = event["pay_day"], row
            for lot in tax_fifo[code]:
                lot["dividend_basis"][action] = event["per_share"] * lot["quantity"]
            post(day, "dividend_entitlement", amount=gross, code=code, action=action, quantity=quantity, phase="before_open")
            post(day, "withholding_liability", amount=-tax, code=code, action=action, phase="before_open")
        if targets_by_day[day]:
            intended, target_rows = _target_orders(
                [CashTarget(**target) for target in targets_by_day[day]], quotes, balances, prior_nav,
                [StockSplit(**event) for event in splits_by_day[day]], cn,
            )
        else:
            intended = [CashOrder(**order) for order in requests_by_day[day]]
            target_rows = []
        _require(target_rows == target_rows_by_day[day], f"{day_label} target sizing")
        intended.sort(key=lambda o: (o.side != "sell", o.order_id))
        _require(len(intended) == len(orders_by_day[day]), f"{day_label} order count")
        for operation, order in zip(intended, orders_by_day[day]):
            _require(all(order.get(key) == value for key, value in vars(operation).items()), "order identity")
            fills = fills_by_order[operation.order_id]
            filled = sum(f["quantity"] for f in fills)
            expected_status = "filled" if filled == operation.quantity else ("partial_expired" if filled else "expired")
            _require(len(fills) <= 1 and 0 <= filled <= operation.quantity and order.get("filled_quantity") == filled
                     and order.get("unfilled_quantity") == operation.quantity - filled and order.get("status") == expected_status,
                     f"{operation.order_id} fill total")
            _require(not fills or all(fills[0][k] == order[k] for k in ("day", "side", "instrument_id", "formed_on")),
                     f"{operation.order_id} fill identity")
        sold, volume_used, movements = Counter(), Counter(), Counter()
        for operation in intended:
            code, order_id, side = operation.instrument_id, operation.order_id, operation.side
            security = securities[code]
            _require((security.listed_from is None or day >= security.listed_from)
                     and (security.last_trade_day is None or day <= security.last_trade_day),
                     f"{day_label} {code} order outside its listing")
            fills = fills_by_order[order_id]
            filled = fills[0]["quantity"] if fills else 0
            quote = quotes[day, code]
            sellable = balances[code] if not cn else balances[code] - movements[code] - sold[code]
            _require(not _extra_fill(profile, quote, slippage, operation, volume_used[code], sellable, filled,
                                     funds()[3], venue[code], settlements), f"{day_label} {order_id} missing executable shares")
            if not fills:
                continue
            fill, quantity = fills[0], filled
            signed = quantity if side == "buy" else -quantity
            volume_used[code] += quantity
            capacity = int(quote.lagged_shares * slippage.participation)
            _require(type(quantity) is int and 0 < quantity and volume_used[code] <= capacity
                     and not quote.halted and not quote.restricted and (side != "sell" or quantity <= sellable)
                     and not ((side == "buy" and quote.open_price == quote.upper_limit)
                              or (side == "sell" and quote.open_price == quote.lower_limit)),
                     f"{day_label} {order_id} allowed execution")
            _require(not cn or (operation.quantity <= 1_000_000
                                and (not operation.quantity % 100 or side == "sell" and operation.quantity % 100 == sellable % 100)
                                and (not quantity % 100 or side == "sell" and quantity % 100 == sellable % 100)),
                f"{day_label} {order_id} trading lot")
            price, scale = _opening_price(quote, slippage, side, quantity, capacity)
            _require(price > 0 and fill["price"] == price and fill["reference_price"] == quote.open_price
                     and fill["source_ref"] == quote.source_ref and fill["venue"] == venue[code]
                     and fill["lagged_shares"] == quote.lagged_shares and fill["half_spread_bps"] == slippage.half_spread_bps
                     and fill["impact_bps"] == scale and fill["execution_source_ref"] == slippage.source_ref
                     and (quote.lower_limit is None or quote.lower_limit <= price <= quote.upper_limit)
                     and (operation.limit_price is None or (
                         not operation.limit_price % quote.tick
                         and (price <= operation.limit_price if side == "buy" else price >= operation.limit_price))),
                     f"{day_label} {order_id} execution price")
            settle_index = bisect_right(settlements, day) + profile.settlement_lag(day) - 1
            _require(settle_index < len(settlements) and fill["settlement_day"] == settlements[settle_index],
                     f"{day_label} {order_id} settlement calendar")
            notional = money(price * quantity)
            expected_fees = trade_fees(profile, venue=venue[code], day=day, settlement_day=fill["settlement_day"],
                                       side=side, quantity=quantity, price=price)
            _require([dict(day=day, order_id=order_id, instrument_id=code, **vars(fee)) for fee in expected_fees]
                     == fees_by_order[order_id], f"{day_label} {order_id} assessed fee rows")
            fees = sum((fee.amount for fee in expected_fees), ZERO)
            signed_notional = -notional if side == "buy" else notional
            change = signed_notional - fees
            _require(fill["notional"] == notional and fill["fees"] == fees and fill["signed_quantity"] == signed
                     and fill["slippage"] == money((price - quote.open_price) * signed)
                     and fill["cash_effect"] == change and change >= -funds()[3]
                     and (side == "sell" or change < 0), f"{day_label} {order_id} monetary fill")
            post(day, "fill", amount=signed_notional, code=code, order=order_id, quantity=signed, phase="open")
            for fee in expected_fees:
                post(day, "trade_fee", amount=-fee.amount, code=code, order=order_id, effective=fee.charge_day,
                     fee=fee.name, phase="open")
            balances[code] += signed
            movements[code] += signed
            if side == "sell":
                sold[code] += quantity
            pending_trades[order_id] = fill
        if cn:
            for code in sorted(movements):
                net = movements[code]
                if net > 0:
                    lot_id = f"{code}:{day}"
                    tax_fifo[code].append({"lot_id": lot_id, "acquired": day, "quantity": net, "dividend_basis": {}})
                    post(day, "tax_lot_acquisition", code=code, lot=lot_id, quantity=net, phase="close")
                sold_tax = defaultdict(Decimal)
                quantity_left = -net
                while quantity_left > 0:
                    _require(bool(tax_fifo[code]), f"{day_label} {code} empty FIFO")
                    lot = tax_fifo[code][0]
                    units = min(quantity_left, lot["quantity"])
                    rate = cn_dividend_tax_rate(lot["acquired"], day)
                    for action, old_basis in lot["dividend_basis"].items():
                        basis = old_basis if units == lot["quantity"] else old_basis * units / lot["quantity"]
                        lot["dividend_basis"][action] = old_basis - basis
                        sold_tax[action] += rate * basis
                    post(day, "tax_lot_disposition", code=code, lot=lot["lot_id"], quantity=-units, phase="close")
                    lot["quantity"] -= units
                    quantity_left -= units
                    if not lot["quantity"]:
                        tax_fifo[code].pop(0)
                for action, tax in sorted(sold_tax.items()):
                    tax = money(tax)
                    if tax:
                        deferred[day, code, action] = tax
                    post(day, "deferred_tax_accrual", code=code, action=action, amount=-tax, phase="close")
        payment(day, False)
        expected_positions, expected_lots = [], []
        market_value = hypothetical_tax = ZERO
        for code, quantity in sorted(balances.items()):
            if not quantity:
                continue
            last = securities[code].last_trade_day
            _require(last is None or day <= last, f"{day_label} {code} position lacks delisting consideration")
            quote = quotes[day, code]
            if quote.close_price is not None:
                marks[code] = quote.close_price, index
            _require(code in marks and index - marks[code][1] <= max_stale, f"{day_label} {code} missing mark")
            price, mark_index = marks[code]
            value = money(price * quantity)
            market_value += value
            expected_positions.append({
                "day": day, "instrument_id": code, "quantity": quantity,
                "sellable_quantity": quantity - max(0, movements[code] + sold[code]) if cn else quantity,
                "close_price": price, "mark_day": sessions[mark_index], "stale_sessions": index - mark_index,
                "market_value": value, "source_ref": quotes[sessions[mark_index], code].source_ref,
            })
            by_action = defaultdict(Decimal)
            for lot in tax_fifo[code]:
                expected_lots.append({"day": day, "instrument_id": code, **lot})
                rate = cn_dividend_tax_rate(lot["acquired"], day)
                for action, basis in lot["dividend_basis"].items():
                    by_action[action] += basis * rate
            hypothetical_tax += sum((money(tax) for tax in by_action.values()), ZERO)
        _require(expected_positions == position_rows[day], f"{day_label} positions and marks")
        _require(expected_lots == lot_rows[day], f"{day_label} FIFO lot and dividend balances")
        credit, debit, tax, available = funds()
        gross_div = sum((row["gross"] for _, row in pending_dividends.values()), ZERO)
        withholding = sum((row["withholding"] for _, row in pending_dividends.values()), ZERO)
        nav = money(settled + credit - debit - tax + gross_div - withholding + market_value)
        prior_nav = nav
        _require(result.daily[index] == {
            "day": day, "settled_cash": money(settled), "available_cash": available,
            "withdrawable_cash": max(ZERO, settled - debit - tax), "trade_receivable": credit,
            "trade_payable": debit, "dividend_receivable": gross_div, "withholding_payable": withholding,
            "deferred_tax_payable": tax, "market_value": market_value, "nav": nav,
            "hypothetical_liquidation_tax": hypothetical_tax, "nav_after_hypothetical_liquidation_tax": nav - hypothetical_tax,
        }, f"{day_label} cash and NAV")
    _require(tuple(action_rows) == result.actions, "corporate-action ledger")
    _require(all(day in sessions for day in (*position_rows, *lot_rows, *orders_by_day, *target_rows_by_day)),
             "unexpected positions, FIFO, orders or targets dates")
    observed = Counter()
    for index, row in enumerate(result.journal, 1):
        _require(row["event_id"] == index and row["account_id"] == account_id and row["posting_day"] == row["day"]
                 and row["currency"] == profile.currency and row["rule_version"] == profile.profile_id and row["source_ref"],
                 "journal identity and lineage")
        observed[(*[row.get(k) for k in ("day", "type", "instrument_id", "order_id", "action_id", "lot_id", "quantity",
                                         "effective_day", "fee", "phase")], row["amount"])] += 1
    _require(observed == journal_amounts, "journal postings")
    return {"audit_version": "listed_cash_reconciliation_v1", "passed": True, "sessions": len(sessions),
            "orders": len(result.orders), "targets": len(result.targets), "fills": len(result.fills), "fees": len(result.fees),
            "positions": len(result.positions), "actions": len(action_rows), "journal_entries": len(result.journal)}
