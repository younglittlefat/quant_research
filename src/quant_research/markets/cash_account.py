# Adapted from backtesting/scripts/research/bank_fire_cashflow/fire_iter39_account.py; see docs/migration-source-manifest.json.
"""FIRE raw-price cash account: integer fills, entitlements, FIFO taxes and withdrawals.

Compatible mechanics reuse the repository's explicit dividend event clocks. The
older iter24 tax overlay is not an account and is not used for strategy returns.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np
import pandas as pd
from quant_research.markets.execution_policy import apply_daily_signal_execution_policy, build_execution_policy_history_entries, merge_execution_policy_history
from quant_research.markets.trading_units import LEGACY, units, target_quantity, buy_quantity, sale_quantity
from quant_research.core.experiment import EvidenceError


def tax_rate(bought, sold):
    bought, sold = pd.Timestamp(bought), pd.Timestamp(sold)
    if sold <= bought + pd.DateOffset(months=1):
        return .2
    if sold <= bought + pd.DateOffset(years=1):
        return .1
    return 0.


def transaction_cost(notional, day, stock, sale, multiple=1.):
    if notional <= 0:
        return 0.
    commission = max(5., notional*.001)
    stamp = notional*(.001 if day < pd.Timestamp("2023-08-28") else .0005) if stock and sale else 0.
    transfer = notional*(.00002 if day < pd.Timestamp("2022-04-29") else .00001) if stock else 0.
    return multiple*(commission+stamp+transfer)


@dataclass
class Lot:
    code: str
    quantity: int
    acquired: pd.Timestamp
    available: pd.Timestamp
    taxable_per_share: float = 0.


def exchange_lots(lots, event, day):
    """Atomic integer-only lot transfer under an explicitly selected tax model."""
    if day != event.release_date:
        raise EvidenceError('timing', 'native exchange release clock differs')
    transfers = []
    for index, lot in enumerate(lots[event.old_code]):
        if not lot.quantity:
            continue
        exact = lot.quantity * Fraction(event.ratio)
        if exact.denominator != 1:
            raise EvidenceError('corporate_action', 'native exchange fractional lot requires allocation evidence', event=event.event_id)
        quantity = int(exact)
        taxable = lot.quantity * lot.taxable_per_share
        new = Lot(event.new_code, quantity, lot.acquired, max(lot.available, day), taxable / quantity)
        transfers.append((index, lot, new, lot.quantity, taxable))
    # Validate all tails before touching any lot, including a later FIFO lot.
    for _, old, new, _, _ in transfers:
        old.quantity = 0
        lots[event.new_code].append(new)
    return transfers


def replay(market, policy, *, initial_cash=50000., start="20190102", end="20251231",
           cost_multiple=1., withdrawal=False, delay=1, execution_units=LEGACY,
           liquidity_mode="adv20_1pct"):
    """Policy reads prior-session information; all order requests receive a ledger row."""
    if liquidity_mode not in ("adv20_1pct", "theoretical_treasury"):
        raise ValueError("unknown liquidity mode")
    days = market.calendar[(market.calendar >= pd.Timestamp(start)) & (market.calendar <= pd.Timestamp(end))]
    if len(days) < 2:
        raise ValueError("Insufficient account calendar")
    units('', execution_units)
    cash, last_nav, receivable = float(initial_cash), float(initial_cash), 0.
    reserve = initial_cash*.08 if withdrawal else 0.
    lots, last_marks = defaultdict(list), {}
    events = {row["event_id"]: dict(row, entitlement=0., recognized=False, paid=False, record_lots=[]) for row in market.actions}
    exchanges = getattr(market, 'share_exchanges', ())
    if set(events) & {e.event_id for e in exchanges}:
        raise EvidenceError('corporate_action', 'exchange and dividend event identity collision')
    by_release = {e.release_date: [] for e in exchanges}
    for event in exchanges:
        prior = market.arrays['close'][market.calendar < event.lock_start, market.code_index[event.old_code]]
        prior = prior[np.isfinite(prior) & (prior > 0)]
        if not len(prior) or abs(prior[-1] - event.last_old_price) > 1e-9:
            raise EvidenceError('valuation', 'locked carry is not the last then-known raw old close', event=event.event_id)
        by_release[event.release_date].append(event)
    by_record, by_ex, by_pay = defaultdict(list), defaultdict(list), defaultdict(list)
    for event in events.values():
        by_record[event["record_date"]].append(event)
        by_ex[event["ex_date"]].append(event)
        by_pay[event["pay_session"]].append(event)
    daily, orders, positions, actions, tax_rows, reconciliations, target_rows = [], [], [], [], [], [], []
    all_withdrawals = unmet = 0.
    issues_by_day = defaultdict(list)
    for issue in getattr(market,"action_issues",[]):
        if issue.get("ex_date"):
            issues_by_day[pd.Timestamp(issue["ex_date"])].append(issue)
    previous_month = None
    execution_history = []
    for day in days:
        before = {code: sum(lot.quantity for lot in book) for code, book in lots.items() if sum(lot.quantity for lot in book) > 0}
        for issue in issues_by_day[day]:
            if before.get(issue["ts_code"],0):
                raise RuntimeError("Held corporate action unresolved: "+str(issue))
        cash_before = cash
        settlement = costs = signed_notional = posted = forced_sales = 0.
        adjustments, fills, attribution = defaultdict(int), defaultdict(int), defaultdict(float)
        # Non-session payments become available at the next opening. Session
        # payments are deliberately posted at close, after the day's purchases.
        for event in by_pay[day]:
            if event["pay_date"] < day and event["recognized"] and not event["paid"]:
                cash += event["entitlement"]
                settlement += event["entitlement"]
                receivable -= event["entitlement"]
                event["paid"] = True
                actions.append({"trade_date": day, "event_id": event["event_id"], "ts_code": event["ts_code"], "phase": "weekend_pay_open", "cash": event["entitlement"], "shares": 0})
        for event in by_ex[day]:
            code = event["ts_code"]
            record_quantity = sum(qty for _, qty in event["record_lots"])
            event["entitlement"] = record_quantity*event["cash_per_share"]
            event["recognized"] = True
            receivable += event["entitlement"]
            attribution[code] += event["entitlement"]
            for lot, entitled in event["record_lots"]:
                if entitled != lot.quantity:
                    raise RuntimeError("Unsupported trading interval between record and ex-date: "+event["event_id"])
                lot.taxable_per_share += event["cash_per_share"]+event["taxable_bonus_per_share"] if code in market.stocks else 0.
            new_exact = record_quantity*event["share_ratio"]
            new_quantity = int(math.floor(new_exact+1e-9))
            if new_quantity:
                lots[code].append(Lot(code, new_quantity, day, event["share_available_date"]))
                adjustments[code] += new_quantity
            if record_quantity:
                actions.append({"trade_date": day, "event_id": event["event_id"], "ts_code": code, "phase": "ex_entitlement", "cash": event["entitlement"], "shares": new_quantity, "fractional_share_lower_bound_loss": max(0., new_exact-new_quantity)})
        for exchange in by_release.get(day, ()):
            if any(lot.quantity for lot in lots[exchange.old_code]):
                release_close = market.quote(day, exchange.new_code)['close']
                if not np.isfinite(release_close) or release_close <= 0:
                    raise EvidenceError('valuation', 'native exchange requires actual new raw release-day close', event=exchange.event_id)
            if any(not e['recognized'] and any(lot.code == exchange.old_code and qty for lot, qty in e['record_lots']) for e in events.values()):
                raise EvidenceError('corporate_action', 'unrecognized cross-exchange entitlement requires explicit mapping', event=exchange.event_id)
            for index, old, new, old_quantity, taxable in exchange_lots(lots, exchange, day):
                value = old_quantity * exchange.last_old_price
                adjustments[exchange.old_code] -= old_quantity
                adjustments[exchange.new_code] += new.quantity
                # Remove the internal book-value transfer from per-security PnL;
                # only the release-day remark is a change in account wealth.
                attribution[exchange.old_code] += value
                attribution[exchange.new_code] -= value
                for code, shares, sign, available in ((exchange.old_code, -old_quantity, -1, old.available),
                                                       (exchange.new_code, new.quantity, 1, new.available)):
                    actions.append({'trade_date': day, 'event_id': exchange.event_id, 'ts_code': code,
                                    'phase': 'share_exchange_out' if sign < 0 else 'share_exchange_in',
                                    'cash': 0., 'shares': shares, 'lot_index': index, 'acquired': old.acquired,
                                    'available': available, 'transferred_book_value_cny': sign * value,
                                    'taxable_total_cny': sign * taxable, 'tax_model': exchange.tax_model,
                                    'source_sha256': exchange.source_sha256})
        quantities = {code: sum(lot.quantity for lot in book) for code, book in lots.items() if sum(lot.quantity for lot in book) > 0}
        formation = market.prior_session(day, delay)
        requests = policy.requests(formation, day, quantities)
        if liquidity_mode == "theoretical_treasury" and (set(requests) | set(quantities)) - {"511010.SH"}:
            raise ValueError("theoretical treasury reference only supports 511010.SH")
        # A common reserve rule attempts to restore two initial years of reserve
        # before monthly spending; failed sale requests stay visible as shortfalls.
        month = (day.year, day.month)
        monthly_due = 0.
        if withdrawal and month != previous_month:
            years = (day.year-days[0].year)+(day.month < days[0].month)*(-1)
            monthly_due = initial_cash*.04*(1.02**max(0, years))/12
            if cash < reserve+monthly_due:
                required = reserve+monthly_due-cash
                for code in sorted(quantities, key=lambda c: (-quantities[c]*last_marks.get(c,0.), c)):
                    quote = market.quote(day, code)
                    price = quote["open"]
                    if not np.isfinite(price) or price <= 0:
                        continue
                    quantity = min(quantities[code], math.ceil((required+5)/(price*.997)/100)*100)
                    prior_request = requests.get(code, {})
                    requested_sale = quantities[code] if prior_request.get("target_weight") == 0 else 0
                    requests[code] = {"sale_quantity": max(quantity, requested_sale), "reason": "reserve_refill", "forced": True}
                    required -= quantity*price*.997-5
                    if required <= 0:
                        break
        executable_requests = []
        investable = max(0., last_nav-reserve)
        for code, request in requests.items():
            old = quantities.get(code, 0)
            quote = market.quote(day, code)
            price = quote["open"]
            if "sale_quantity" in request:
                delta = -min(old, int(request["sale_quantity"]))
            elif request.get("target_weight") == 0:
                delta = -old
            elif not np.isfinite(price) or price <= 0:
                delta = None
            else:
                allocation = investable*request["target_weight"]
                target = target_quantity(allocation/price, code, execution_units)
                minimum, step, _ = units(code, execution_units)
                while target > 0 and target*price+transaction_cost(target*price, day, code in market.stocks, False, cost_multiple) > allocation+1e-8:
                    target -= step
                    if target < minimum:
                        target = 0
                delta = target-old
            executable_requests.append((code, request, old, quote, delta))
        # Sales precede buys; priority among buys is the frozen signal rank.
        executable_requests.sort(key=lambda row: (0 if row[4] is not None and row[4] < 0 else 1, row[1].get("priority", 999999), row[0]))
        for code, request, old, quote, delta in executable_requests:
            price = quote["open"]
            reason = market.execution_block(day, code, quote)
            if request.get('target_weight', 0) > 0 and any(e.old_code == code and day >= e.lock_start for e in exchanges):
                reason = 'retired_old_positive_target'
            if delta is None:
                reason = reason or "missing_execution_quote"
            if not reason and delta:
                active_slots = sum(any(lot.quantity > 0 for lot in book) for book in lots.values())
                if delta>0 and old==0 and active_slots>=getattr(policy,"slot_limit",100000):
                    reason = "occupied_position_slots"
            if not reason and delta:
                intent = {"symbol":code,"action":"buy" if delta>0 else "sell","shares":abs(delta),"estimated_value":abs(delta)*price,"execution_price":price,"reason":"target_out_exit" if delta<0 and (request.get("target_weight")==0 or request.get("forced")) else "rebalance"}
                policy_check = apply_daily_signal_execution_policy([intent],as_of_date=day.strftime("%Y-%m-%d"),strategy_id="common_fire_account",history_orders=execution_history,config={"min_notional":500})
                if policy_check["deferred_orders"]:
                    reason = policy_check["deferred_orders"][0]["defer_reason"]
            target_id = f"{day:%Y%m%d}:{code}"
            target_rows.append({"target_id": target_id, "formation": formation, "trade_date": day, "ts_code": code, "target_weight": request.get("target_weight", np.nan), "requested_quantity": delta, "reason": request["reason"]})
            filled, fee, tax = 0, 0., 0.
            if not reason and delta:
                _, step, _ = units(code, execution_units)
                # The explicit opportunity-cost reference keeps source prices
                # and ledgers, but makes no claim of available execution size.
                capacity = (abs(delta) if liquidity_mode == "theoretical_treasury" else
                            math.floor(quote["adv20"]*.01/price/step)*step)
                if delta > 0:
                    # A pre-existing bonus-share remainder never licenses an
                    # odd-lot buy (e.g. 130 held, target 200 cannot buy 70).
                    quantity = buy_quantity(min(delta, capacity), code, execution_units)
                    available_cash = max(0., cash-reserve)
                    while quantity > 0 and quantity*price+transaction_cost(quantity*price, day, code in market.stocks, False, cost_multiple) > available_cash+1e-8:
                        quantity = buy_quantity(quantity-step, code, execution_units)
                    filled = max(0, quantity)
                    if filled:
                        lots[code].append(Lot(code, filled, day, market.next_session(day)))
                else:
                    available = sum(lot.quantity for lot in lots[code] if lot.available <= day)
                    quantity = sale_quantity(min(-delta, capacity), available, code, execution_units)
                    # Keep any odd remainder in a single closing sale.
                    remaining = quantity
                    for lot in sorted(lots[code], key=lambda lot: (lot.acquired, lot.available)):
                        if not remaining:
                            break
                        if lot.available > day or lot.quantity == 0:
                            continue
                        used = min(remaining, lot.quantity)
                        rate = tax_rate(lot.acquired, day) if code in market.stocks else 0.
                        due = used*lot.taxable_per_share*rate
                        tax += due
                        if due or lot.taxable_per_share:
                            tax_rows.append({"trade_date": day, "ts_code": code, "acquired": lot.acquired, "quantity": used, "taxable_per_share": lot.taxable_per_share, "rate": rate, "tax_cny": due})
                        lot.quantity -= used
                        remaining -= used
                    filled = -(quantity-remaining)
                if filled:
                    fee = transaction_cost(abs(filled)*price, day, code in market.stocks, filled < 0, cost_multiple)
                    cash -= filled*price+fee+tax
                    costs += fee+tax
                    signed_notional += filled*price
                    fills[code] += filled
                    attribution[code] -= fee+tax
                    forced_sales += int(filled < 0 and request.get("forced", False))
                    filled_intent = dict(intent,shares=abs(filled),estimated_value=abs(filled)*price)
                    entries = build_execution_policy_history_entries([filled_intent],as_of_date=day.strftime("%Y-%m-%d"),strategy_id="common_fire_account")
                    execution_history = merge_execution_policy_history(execution_history,entries)
                reason = "filled" if filled == delta else "partial_capacity_or_cash" if filled else "lot_cash_or_t1"
            elif not reason:
                reason = "no_quantity_change"
            orders.append({"target_id": target_id, "trade_date": day, "formation": formation, "ts_code": code, "old_quantity": old, "requested_quantity": delta, "fill_quantity": filled, "execution_price": price, "fee_cny": fee, "dividend_tax_cny": tax, "cash_after": cash, "status": reason, "reason": request["reason"], "adv20_cny": quote["adv20"]})
            policy.on_fill(code, day, filled, sum(lot.quantity for lot in lots[code]))
        for event in by_pay[day]:
            if event["recognized"] and not event["paid"]:
                cash += event["entitlement"]
                settlement += event["entitlement"]
                receivable -= event["entitlement"]
                event["paid"] = True
                if event["entitlement"]:
                    actions.append({"trade_date": day, "event_id": event["event_id"], "ts_code": event["ts_code"], "phase": "pay_close", "cash": event["entitlement"], "shares": 0})
        if monthly_due:
            posted = min(max(cash, 0.), monthly_due)
            cash -= posted
            unmet += monthly_due-posted
            all_withdrawals += posted
        market_value = 0.
        current = {code: sum(lot.quantity for lot in book) for code, book in lots.items() if sum(lot.quantity for lot in book) > 0}
        valuation_codes = set(before)|set(current)|set(fills)|set(adjustments)
        # Preserve frozen legacy behavior. New board-aware accounts must have
        # identical table order and accumulation order across Python processes.
        if execution_units != LEGACY:
            valuation_codes = sorted(valuation_codes)
        for code in valuation_codes:
            quantity = current.get(code, 0)
            close = market.mark(day, code, last_marks) if quantity or before.get(code, 0) else 0.
            price_before = last_marks.get(code, close)
            op = market.quote(day, code)["open"]
            price_pnl = before.get(code, 0)*(close-price_before)
            if fills[code]:
                price_pnl += fills[code]*(close-op)
            price_pnl += adjustments[code]*close
            attribution[code] += price_pnl
            value = quantity*close
            market_value += value
            positions.append({"trade_date": day, "ts_code": code, "position_before": before.get(code, 0), "fill_quantity": fills[code], "position_adjustment": adjustments[code], "position_after": quantity, "valuation_price": close, "market_value": value, "pnl_contribution_cny": attribution[code], "weight": value/last_nav if last_nav else 0., "stale_valuation": market.stale(day, code) if quantity else False})
            if quantity:
                last_marks[code] = close
        nav = cash+market_value+receivable
        if cash < -1e-6 or nav <= 0:
            raise RuntimeError("Account cash or NAV invalid")
        change = (nav+posted)/last_nav-1
        for event in by_record[day]:
            event["record_lots"] = [(lot, lot.quantity) for lot in lots[event["ts_code"]] if lot.quantity]
        reconciliation = {"trade_date": day, "cash_before": cash_before, "signed_fill_notional": signed_notional, "cost": costs, "cash_after": cash, "market_value": market_value, "reported_nav": nav, "external_cashflow": -posted, "settlement_cashflow": settlement, "receivables": receivable}
        reconciliations.append(reconciliation)
        daily.append({"trade_date": day, "daily_return": change, "nav_cny": nav, "cash_cny": cash, "receivable_cny": receivable, "market_value_cny": market_value, "exposure": market_value/nav, "cost_cny": costs, "traded_cny": sum(abs(fills[c])*market.quote(day, c)["open"] for c in fills if fills[c]), "withdrawal_cny": posted, "unmet_withdrawal_cny": monthly_due-posted, "forced_sale_count": forced_sales, "reserve_breach": bool(withdrawal and cash < max(0., reserve-monthly_due)-1e-6), "positions": len(current), "total_wealth_cny": nav+all_withdrawals})
        last_nav, previous_month = nav, month
    result = {"daily_equity": pd.DataFrame(daily), "orders": pd.DataFrame(orders), "positions": pd.DataFrame(positions), "corporate_actions": pd.DataFrame(actions), "tax_ledger": pd.DataFrame(tax_rows), "accounting": pd.DataFrame(reconciliations), "targets": pd.DataFrame(target_rows)}
    empty_schemas = {
        "positions": "trade_date ts_code position_before fill_quantity position_adjustment position_after valuation_price market_value pnl_contribution_cny weight stale_valuation",
        "orders": "trade_date target_id ts_code fill_quantity execution_price cash_after adv20_cny requested_quantity status formation",
        "targets": "trade_date target_id",
    }
    for name, columns in empty_schemas.items():
        if result[name].empty:
            result[name] = pd.DataFrame({col: pd.Series(dtype="object" if col in ("trade_date","ts_code","target_id","status","formation") else "float64") for col in columns.split()})
    return result
