# Adapted from backtesting/scripts/research/bank_fire_cashflow/fire_iter39_account.py; see docs/migration-source-manifest.json.
"""FIRE raw-price cash account: integer fills, entitlements, FIFO taxes and withdrawals.

Compatible mechanics reuse the repository's explicit dividend event clocks. The
older iter24 tax overlay is not an account and is not used for strategy returns.
"""
from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import math
from typing import Any

import numpy as np
import pandas as pd
from quant_research.markets.execution_policy import (ExecutionPolicyConfig, _history_row_is_deferred,
    _history_row_is_executed, _normalize_action, _normalize_order, _normalize_symbol, _row_date,
    _row_shares, apply_daily_signal_execution_policy, build_execution_policy_history_entries)
from quant_research.core.experiment import EvidenceError
from quant_research.markets.book import PreOpenQuote
from quant_research.markets.trading_units import LEGACY, units, target_quantity, buy_quantity, sale_quantity
from quant_research.markets.share_exchange import ShareExchangeState, StockShareExchange601989, LEDGER_COLUMNS
from quant_research.markets.dividend_income import (
    ETF_REVERSE_SPLIT, TAX_COLUMNS, DividendSchedule, DividendTaxBook, action_issues, money, prepare_actions, reverse_split_quantity,
)


@lru_cache(maxsize=2048)
def _tax_anniversaries(bought):
    return bought + pd.DateOffset(months=1), bought + pd.DateOffset(years=1)


def tax_rate(bought, sold):
    month, year = _tax_anniversaries(pd.Timestamp(bought))
    sold = pd.Timestamp(sold)
    if sold <= month:
        return .2
    if sold <= year:
        return .1
    return 0.


def transaction_cost(notional, day, stock, sale, multiple=1., *, statutory_fixed=False):
    if notional <= 0:
        return 0.
    commission = max(5., notional*.001)
    stamp = notional*(.001 if day < pd.Timestamp("2023-08-28") else .0005) if stock and sale else 0.
    transfer = notional*(.00002 if day < pd.Timestamp("2022-04-29") else .00001) if stock else 0.
    if statutory_fixed:
        return max(5., notional*.001*multiple)+stamp+transfer
    return multiple*(commission+stamp+transfer)


@dataclass
class Lot:
    code: str
    quantity: int
    acquired: pd.Timestamp
    available: pd.Timestamp
    taxable_per_share: float = 0.


class ExecutionPolicyHistory:
    """Repeated execution_policy.merge_execution_policy_history over one account, kept incrementally (EP-3).

    Each merge returns the same rows in the same order as
    merge_execution_policy_history(previous result, new_entries). The kept rows are
    normalized once and their keys cached, so the rows must not be mutated afterwards.
    """

    def __init__(self, *, max_entries=200):
        self.max_entries = max_entries
        self._entries: list[tuple[dict[str, Any], tuple, tuple, tuple, bool]] = []
        self._canonical_dates = True

    @staticmethod
    def _entry(row: dict[str, Any]) -> tuple[dict[str, Any], tuple, tuple, tuple, bool]:
        strategy, date = str(row.get("strategy_id") or ""), str(row.get("as_of_date") or "")
        symbol, action = _normalize_symbol(row), _normalize_action(row)
        return (row, (strategy, date, symbol, action, _row_shares(row)), (date, symbol),
                (strategy, symbol, action), _history_row_is_deferred(row))

    @property
    def rows(self) -> list[dict[str, Any]]:
        return [entry[0] for entry in self._entries]

    def merge(self, new_entries: Iterable[Any]) -> list[dict[str, Any]]:
        incoming = [self._entry(_normalize_order(row)) for row in list(new_entries or [])]
        for entry in incoming:
            parsed = _row_date(entry[0])
            if parsed is None or entry[2][0] != parsed.strftime('%Y-%m-%d'):
                self._canonical_dates = False
        executed_keys = {entry[3] for entry in incoming if _history_row_is_executed(entry[0])}
        entries = ([entry for entry in self._entries if not (entry[4] and entry[3] in executed_keys)]
                   if executed_keys else list(self._entries))
        entries.extend(incoming)
        keyed: dict[tuple, tuple] = {}
        for entry in entries:
            keyed[entry[1]] = entry
        self._entries = sorted(keyed.values(), key=lambda entry: entry[2], reverse=True)[:self.max_entries]
        return self.rows

    def check_intent(self, intent, day, config, strategy_id):
        """Evaluate the original policy on its exact prior-date windows in original order."""
        current = _row_date(intent, fallback=day)
        if current is None or not self._canonical_dates:
            rows = self.rows
        else:
            cutoff = current.strftime('%Y-%m-%d')
            symbol = _normalize_symbol(intent)
            executed_days, all_days, rows = set(), set(), []
            deferred_days = config.deferred_accumulation_days if config.deferred_accumulation_enabled else 0
            for entry in self._entries:
                row, date = entry[0], entry[2][0]
                if date >= cutoff:
                    continue
                new_date = date not in all_days
                if (new_date and len(all_days) >= deferred_days
                        and len(executed_days) >= config.reversal_lookback_days):
                    break
                all_days.add(date)
                new_execution_date = date not in executed_days and _history_row_is_executed(row)
                if new_execution_date:
                    executed_days.add(date)
                # Other symbols only establish the two ordered date calendars.
                # Keep every row of this symbol and one witness for each date.
                if new_date or new_execution_date or entry[3][1] == symbol:
                    rows.append(row)
        result = apply_daily_signal_execution_policy([intent], as_of_date=day, strategy_id=strategy_id,
                                                    history_orders=rows, config=config)
        result['execution_policy']['history_order_count'] = len(self._entries)
        return result


class _Books(dict):
    """Lot books by code, created on first use like a defaultdict(list), with running totals (EP-3).

    ``totals`` is each book's lot quantity sum, kept at every place a lot is added or reduced, and
    ``positive`` the codes whose sum is positive. ``held`` gives what summing every lot of every
    book gave, in the books' first-use order, without visiting closed books or open lots."""

    def __init__(self):
        super().__init__()
        self.rank, self.totals, self.positive = {}, {}, set()

    def __missing__(self, code):
        self.rank[code], self.totals[code] = len(self.rank), 0
        book = self[code] = []
        return book

    def add(self, code, quantity):
        self[code]
        self.totals[code] += quantity
        (self.positive.add if self.totals[code] > 0 else self.positive.discard)(code)

    def recount(self, codes):
        """Resum books changed outside this module; never creates a book."""
        for code in codes:
            if code in self:
                self.totals[code] = 0
                self.add(code, sum(lot.quantity for lot in self[code]))

    def held(self):
        return {code: self.totals[code] for code in sorted(self.positive, key=self.rank.__getitem__)}


def audit_pre_open_quantity(requested, view: PreOpenQuote, *, allocation, held, day, code, stock,
                           execution_units=LEGACY, slippage=0., cost_multiple=1., statutory_fixed=False):
    """Recompute a target-weight request from its pre-open budget and board rules."""
    price = view.pre_close
    expected = None
    if allocation == 0:
        expected = -held
    elif np.isfinite(price) and price > 0:
        minimum, step, _ = units(code, execution_units)
        low, high = 0, math.floor(allocation / price / step)
        while low < high:
            mid = (low + high + 1) // 2
            value = mid * step * (price * (1 + slippage))
            fee = transaction_cost(value, day, stock, False, cost_multiple, statutory_fixed=statutory_fixed)
            if value + fee <= allocation + 1e-8:
                low = mid
            else:
                high = mid - 1
        expected = (low * step if low * step >= minimum else 0) - held
    if not ((expected is None and pd.isna(requested)) or requested == expected):
        raise EvidenceError("accounting", "pre_open_quantity", expected=expected, requested=requested)


def replay(market, policy, *, initial_cash=50000., start="20190102", end="20251231",
           cost_multiple=1., withdrawal=False, delay=1, execution_units=LEGACY,
           liquidity_mode="adv20_1pct", share_exchange=None, dividend_income=False, dividend_schedule=None,
           execution_fault=None, slippage_bps=None, statutory_fixed=False, opening_clock=None):
    """Replay day-net targets and record every requested order.

    The mixed dividend account uses record-close tax lots and distinct ex,
    payment and tax-collection clocks. Its optional policy callback
    requests_with_account(formation, day, observation) sees the exact
    formation-close account state, including when delay exceeds one session.
    """
    if opening_clock is not None:
        market = market.with_opening_clock(opening_clock)
    pre_open = getattr(market, "opening_clock", "legacy_v1") == "pre_open_v2"
    if dividend_income and (share_exchange is not None or type(delay) is not int or delay < 1):
        raise ValueError("Mixed dividend accounting requires a positive session delay and resolved share actions")
    if slippage_bps is not None and (type(slippage_bps) not in (int, float) or not 0 <= slippage_bps < 10000):
        raise ValueError("Invalid cash-security slippage")
    tax_book = DividendTaxBook(tax_rate) if dividend_income else None
    observe = getattr(policy, "requests_with_account", None) if dividend_income else None
    observations = deque(maxlen=delay) if observe is not None else None
    slippage = (slippage_bps / 10000 if slippage_bps is not None
                else .0005 * cost_multiple if dividend_income else 0.)
    capture_prices = dividend_income or slippage_bps is not None

    def fee_for(notional, day, code, sale):
        return transaction_cost(notional, day, code in market.stocks, sale, cost_multiple,
                                statutory_fixed=dividend_income or statutory_fixed)

    def affordable_target(code, price, allocation, day):
        target = target_quantity(allocation/price, code, execution_units)
        minimum, step, _ = units(code, execution_units)
        buy_price = price*(1+slippage)
        while target > 0 and target*buy_price+fee_for(target*buy_price, day, code, False) > allocation+1e-8:
            target -= step
            if target < minimum:
                target = 0
        return target

    if liquidity_mode not in ("adv20_1pct", "theoretical_treasury"):
        raise ValueError("unknown liquidity mode")
    if type(share_exchange) is StockShareExchange601989 and (
            initial_cash != 1_000_000. or execution_units != 'a_share_board_v1' or
            withdrawal or cost_multiple not in (1., 2.) or delay not in (1, 2)):
        raise ValueError('EXCHANGE_STOCK_ACCOUNT_CONTRACT_REQUIRED')
    exchange = ShareExchangeState(share_exchange, market) if share_exchange is not None else None
    if exchange is not None and liquidity_mode != "adv20_1pct":
        raise ValueError("share exchange requires original real liquidity mode")
    days = market.calendar[(market.calendar >= pd.Timestamp(start)) & (market.calendar <= pd.Timestamp(end))]
    if len(days) < 2:
        raise ValueError("Insufficient account calendar")
    units('', execution_units)
    cash, last_nav, receivable = float(initial_cash), float(initial_cash), 0.
    reserve = initial_cash*.08 if withdrawal else 0.
    lots, last_marks = _Books(), {}
    # Only an action with a record, ex or payment session inside the account window can act on it
    # or be read by the exchange guard (its record lots stay empty otherwise), so only those are
    # copied, after the same last-row-wins choice per event id (EP-3).
    first, last = days[0], days[-1]
    if dividend_schedule is None:
        source_events, source_issues = prepare_actions(market) if dividend_income else (market.actions, ())
    else:
        if not dividend_income or type(dividend_schedule) is not DividendSchedule:
            raise ValueError("Expected a validated mixed-dividend schedule")
        source_events, source_issues = dividend_schedule.for_market(market)
    events = {eid: dict(row, entitlement=0., recognized=False, paid=False, record_lots=[])
              for eid, row in {row["event_id"]: row for row in source_events}.items()
              if first <= row["record_date"] <= last or first <= row["ex_date"] <= last or first <= row["pay_session"] <= last}
    by_record, by_ex, by_pay = defaultdict(list), defaultdict(list), defaultdict(list)
    for event in events.values():
        by_record[event["record_date"]].append(event)
        by_ex[event["ex_date"]].append(event)
        if not dividend_income or event.get("action_type") != ETF_REVERSE_SPLIT:
            by_pay[event["pay_session"]].append(event)
    daily, orders, positions, actions, tax_rows, reconciliations, target_rows = [], [], [], [], [], [], []
    all_withdrawals = unmet = 0.
    issues_by_day = defaultdict(list)
    if not dividend_income:
        for issue in getattr(market, "action_issues", []):
            if issue.get("ex_date"):
                issues_by_day[pd.Timestamp(issue["ex_date"])].append(issue)

    def action_row(day, event, phase, shares):
        row = {"trade_date": day, "event_id": event["event_id"], "ts_code": event["ts_code"],
               "phase": phase, "cash": event["entitlement"], "shares": shares}
        if dividend_income:
            row.update({key: event.get(key) for key in (
                "record_date", "ex_date", "pay_date", "pay_session", "source_ref", "distribution_type")})
            row["entitled_quantity"] = sum(qty for _, qty in event["record_lots"])
            row["security_type"] = "stock" if event["ts_code"] in market.stocks else "etf"
        return row
    previous_month = None
    history = ExecutionPolicyHistory()
    execution_policy = ExecutionPolicyConfig(min_notional=500.)
    policy_detail_notional = max(execution_policy.min_notional, execution_policy.reversal_notional)
    for day in days:
        policy_day = day.strftime('%Y-%m-%d')
        before = lots.held()
        for issue in issues_by_day[day]:
            if before.get(issue["ts_code"],0):
                raise RuntimeError("Held corporate action unresolved: "+str(issue))
        cash_before = cash
        tax_payable_before = tax_book.payable if dividend_income else 0.
        settlement = costs = signed_notional = posted = forced_sales = 0.
        adjustments, fills, attribution = defaultdict(int), defaultdict(int), defaultdict(float)
        transfers = exchange.open(day, lots, events, adjustments) if exchange is not None else {}
        if exchange is not None:
            lots.recount((exchange.event.old_code, exchange.event.new_code))
        # Non-session payments become available at the next opening. Session
        # payments are deliberately posted at close, after the day's purchases.
        for event in by_pay[day]:
            if event["pay_date"] < day and event["recognized"] and not event["paid"]:
                cash += event["entitlement"]
                settlement += event["entitlement"]
                receivable -= event["entitlement"]
                event["paid"] = True
                if event["entitlement"] or not dividend_income:
                    actions.append(action_row(day, event, "weekend_pay_open", 0))
        if capture_prices:
            execution_prices = {}
        if dividend_income:
            tax_paid = tax_book.collect(day, cash)
            cash -= tax_paid
            stock_fills = []
            day_orders = {}
        for event in by_ex[day]:
            code = event["ts_code"]
            record_quantity = sum(qty for _, qty in event["record_lots"])
            if dividend_income and event.get("action_type") == ETF_REVERSE_SPLIT:
                current = lots[code]
                if current or record_quantity:
                    record_snapshot = [(id(lot), qty) for lot, qty in event["record_lots"]]
                    current_snapshot = [(id(lot), lot.quantity) for lot in current]
                    if (current_snapshot != record_snapshot or any(lot.available > day for lot in current)
                            or market.stale(day, code)):
                        source_issues.append({**event, "error": "ETF reverse split requires unchanged record lots and a raw effect-session mark"})
                        continue
                    raw_close = market.quote(day, code)["close"]
                    if raw_close <= 0:
                        source_issues.append({**event, "error": "ETF reverse split lacks a positive raw effect-session mark"})
                        continue
                    quantity = reverse_split_quantity(event, record_quantity)
                    delta = quantity - record_quantity
                    acquired = min(lot.acquired for lot in current)
                    lots[code] = [Lot(code, quantity, acquired, day)]
                    lots.add(code, delta)
                    adjustments[code] += delta
                    row = action_row(day, event, ETF_REVERSE_SPLIT, delta)
                    row.update(shares_before=record_quantity, shares_after=quantity,
                               conversion_ratio=str(event["conversion_ratio"]),
                               conversion_rounding=event["conversion_rounding"],
                               source_sha256=event["source_sha256"],
                               conversion_confirmation_sha256=event["conversion_confirmation_sha256"])
                    actions.append(row)
                continue
            if dividend_income:
                event["entitlement"] = money(record_quantity*Decimal(str(event["cash_per_share"])))
            else:
                event["entitlement"] = record_quantity*event["cash_per_share"]
            event["recognized"] = True
            receivable += event["entitlement"]
            attribution[code] += event["entitlement"]
            if not dividend_income:
                for lot, entitled in event["record_lots"]:
                    if entitled != lot.quantity:
                        raise RuntimeError("Unsupported trading interval between record and ex-date: "+event["event_id"])
                    lot.taxable_per_share += event["cash_per_share"]+event["taxable_bonus_per_share"] if code in market.stocks else 0.
            new_exact = record_quantity*event["share_ratio"]
            new_quantity = int(math.floor(new_exact+1e-9))
            if new_quantity:
                lots[code].append(Lot(code, new_quantity, day, event["share_available_date"]))
                lots.add(code, new_quantity)
                adjustments[code] += new_quantity
                if dividend_income:
                    tax_book.acquire(code, day, event["share_available_date"], new_quantity)
            if record_quantity:
                row = action_row(day, event, "ex_entitlement", new_quantity)
                remainder = max(0., new_exact-new_quantity)
                row["fractional_share_lower_bound_loss"] = remainder
                actions.append(row)
                if dividend_income and remainder > 1e-9:
                    source_issues.append({**event, "error": "fractional bonus allocation lacks an investor treatment"})
        quantities = lots.held()
        formation = market.prior_session(day, delay)
        if observe is None:
            requests = policy.requests(formation, day, quantities)
        else:
            observation = (observations[0] if len(observations) == delay else
                           tax_book.observe(formation, float(initial_cash), float(initial_cash), 0., {}, {}, lots))
            requests = observe(formation, day, observation)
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
                    price = market.pre_open_quote(day, code).pre_close if pre_open else market.quote(day, code)["open"]
                    if not np.isfinite(price) or price <= 0:
                        continue
                    sale_estimate = price * .997
                    if slippage_bps is not None:
                        sale_estimate *= 1 - slippage
                    quantity = min(quantities[code], math.ceil((required+5)/sale_estimate/100)*100)
                    prior_request = requests.get(code, {})
                    requested_sale = quantities[code] if prior_request.get("target_weight") == 0 else 0
                    requests[code] = {"sale_quantity": max(quantity, requested_sale), "reason": "reserve_refill", "forced": True}
                    estimated_proceeds = quantity * price * .997 if slippage_bps is None else quantity * sale_estimate
                    required -= estimated_proceeds - 5
                    if required <= 0:
                        break
        executable_requests = []
        investable = max(0., last_nav-reserve)

        for code, request in requests.items():
            old = quantities.get(code, 0)
            price = market.pre_open_quote(day, code).pre_close if pre_open else market.quote(day, code)["open"]
            if "sale_quantity" in request:
                delta = -min(old, int(request["sale_quantity"]))
            elif request.get("target_weight") == 0:
                delta = -old
            elif not np.isfinite(price) or price <= 0:
                delta = None
            elif request.get("invest_available_cash", False):
                allocation = max(0., cash-reserve-(tax_book.payable if dividend_income else 0.))
                delta = affordable_target(code, price, allocation, day) if pre_open else 0
            else:
                delta = affordable_target(code, price, investable*request["target_weight"], day)-old
            executable_requests.append((code, request, old, delta))
        # Sales precede buys; priority among buys is the frozen signal rank.
        executable_requests.sort(key=lambda row: (0 if row[3] is not None and row[3] < 0 else 1, row[1].get("priority", 999999), row[0]))
        for code, request, old, delta in executable_requests:
            quote = market.quote(day, code)
            price = quote["open"]
            if not pre_open and delta == 0 and request.get("invest_available_cash", False):
                allocation = max(0., cash-reserve-(tax_book.payable if dividend_income else 0.))
                delta = affordable_target(code, price, allocation, day)
            reason = market.execution_block(day, code, quote)
            if (exchange is not None and code == exchange.event.old_code
                    and day >= exchange.event.effective_date and request.get("target_weight", 0) > 0):
                reason = "old_share_exchange"
            if delta is None:
                reason = reason or "missing_execution_quote"
            if not reason and delta:
                # Counted only for an opening buy, the one case that reads it.
                if delta>0 and old==0 and len(lots.positive)>=getattr(policy,"slot_limit",100000):
                    reason = "occupied_position_slots"
            if not reason and delta:
                intent = {"symbol":code,"action":"buy" if delta>0 else "sell","shares":abs(delta),"estimated_value":abs(delta)*price,"execution_price":price,"reason":"target_out_exit" if delta<0 and (request.get("target_weight")==0 or request.get("forced")) else "rebalance"}
                # Both deferral rules use strict notional ceilings. Larger orders
                # still enter the history if filled, for later small-order checks.
                if intent["estimated_value"] < policy_detail_notional:
                    policy_check = history.check_intent(intent, policy_day, execution_policy, "common_fire_account")
                    if policy_check["deferred_orders"]:
                        reason = policy_check["deferred_orders"][0]["defer_reason"]
            if (execution_fault is not None and not reason and delta and not request.get("forced")
                    and execution_fault(day, code, delta > 0)):
                reason = "stress_order_omitted"
            if slippage_bps is not None and not reason and delta:
                modeled_price = price * (1 + slippage if delta > 0 else 1 - slippage)
                band = market.execution_block(day, code, {**quote, 'open': modeled_price})
                if band:
                    reason = 'slippage_' + band
            target_id = f"{day:%Y%m%d}:{code}"
            target_rows.append({"target_id": target_id, "formation": formation, "trade_date": day, "ts_code": code, "target_weight": request.get("target_weight", np.nan), "requested_quantity": delta, "reason": request["reason"]})
            filled, fee, tax = 0, 0., 0.
            execution_price = price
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
                    available_cash = max(0., cash-reserve-(tax_book.payable if dividend_income else 0.))
                    execution_price = price*(1+slippage)
                    while quantity > 0 and quantity*execution_price+fee_for(quantity*execution_price, day, code, False) > available_cash+1e-8:
                        quantity = buy_quantity(quantity-step, code, execution_units)
                    filled = max(0, quantity)
                    if filled:
                        lots[code].append(Lot(code, filled, day, market.next_session(day)))
                        lots.add(code, filled)
                else:
                    execution_price = price*(1-slippage)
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
                        if not dividend_income:
                            rate = tax_rate(lot.acquired, day) if code in market.stocks else 0.
                            due = used*lot.taxable_per_share*rate
                            tax += due
                            if due or lot.taxable_per_share:
                                tax_rows.append({"trade_date": day, "ts_code": code, "acquired": lot.acquired, "quantity": used, "taxable_per_share": lot.taxable_per_share, "rate": rate, "tax_cny": due})
                        lot.quantity -= used
                        remaining -= used
                    filled = -(quantity-remaining)
                    lots.add(code, filled)
                    # Emptied lots carry nothing further; dropping them keeps the book order.
                    lots[code] = [lot for lot in lots[code] if lot.quantity]
                if filled:
                    fee = fee_for(abs(filled)*execution_price, day, code, filled < 0)
                    if capture_prices:
                        execution_prices[code] = execution_price
                    if dividend_income and code in market.stocks:
                        stock_fills.append((code, filled))
                    cash -= filled*execution_price+fee+tax
                    costs += fee+tax
                    signed_notional += filled*execution_price
                    fills[code] += filled
                    attribution[code] -= fee+tax
                    forced_sales += int(filled < 0 and request.get("forced", False))
                    filled_intent = dict(intent,shares=abs(filled),estimated_value=abs(filled)*price)
                    entries = build_execution_policy_history_entries([filled_intent],as_of_date=policy_day,strategy_id="common_fire_account")
                    history.merge(entries)
                reason = "filled" if filled == delta else "partial_capacity_or_cash" if filled else "lot_cash_or_t1"
            elif not reason:
                reason = "no_quantity_change"
            orders.append({"target_id": target_id, "trade_date": day, "formation": formation, "ts_code": code, "old_quantity": old, "requested_quantity": delta, "fill_quantity": filled, "execution_price": execution_price, "fee_cny": fee, "dividend_tax_cny": tax, "cash_after": cash, "status": reason, "reason": request["reason"], "adv20_cny": quote["adv20"]})
            if capture_prices:
                orders[-1].update(raw_open_price=price,
                                  slippage_cny=abs(filled)*abs(execution_price-price) if filled else 0.)
            lots[code]  # the book exists from here on, as when its quantities were summed here
            policy.on_fill(code, day, filled, lots.totals[code])
            if dividend_income and filled < 0:
                day_orders[code] = orders[-1]
        if dividend_income and stock_fills:
            next_open_index = market.day_index[day]+1
            next_open = market.calendar[next_open_index] if next_open_index < len(market.calendar) else None
            for code, assessed in tax_book.settle(day, next_open, stock_fills).items():
                day_orders[code]["dividend_tax_cny"] = assessed
                costs += assessed
                attribution[code] -= assessed
        for event in by_pay[day]:
            if event["recognized"] and not event["paid"]:
                cash += event["entitlement"]
                settlement += event["entitlement"]
                receivable -= event["entitlement"]
                event["paid"] = True
                if event["entitlement"]:
                    actions.append(action_row(day, event, "pay_close", 0))
        if monthly_due:
            posted = min(max(cash-(tax_book.payable if dividend_income else 0.), 0.), monthly_due)
            cash -= posted
            unmet += monthly_due-posted
            all_withdrawals += posted
        market_value = 0.
        security_market_value = 0.
        current = lots.held()
        valuation_codes = set(before)|set(current)|set(fills)|set(adjustments)
        if dividend_income:
            valuation_codes.update(code for code, pnl in attribution.items() if pnl)
        # Preserve frozen legacy behavior. New board-aware accounts must have
        # identical table order and accumulation order across Python processes.
        if dividend_income or execution_units != LEGACY:
            valuation_codes = sorted(valuation_codes)
        for code in valuation_codes:
            quantity = current.get(code, 0)
            if exchange is not None and code == exchange.event.old_code and day >= exchange.event.effective_date:
                close = 0.
            else:
                close = market.mark(day, code, last_marks) if quantity or before.get(code, 0) else 0.
            price_before = last_marks.get(code, close)
            op = execution_prices.get(code) if capture_prices else market.quote(day, code)["open"]
            price_pnl = before.get(code, 0)*(close-price_before)
            if fills[code]:
                price_pnl += fills[code]*(close-op)
            price_pnl += adjustments[code]*close
            if exchange is None:
                attribution[code] += price_pnl
            else:
                attribution[code] += price_pnl-transfers.get(code, 0.)
            value = quantity*close
            market_value += value
            security_market_value += value
            positions.append({"trade_date": day, "ts_code": code, "position_before": before.get(code, 0), "fill_quantity": fills[code], "position_adjustment": adjustments[code], "position_after": quantity, "valuation_price": close, "market_value": value, "pnl_contribution_cny": attribution[code], "weight": value/last_nav if last_nav else 0., "stale_valuation": market.stale(day, code) if quantity else False})
            if exchange is not None:
                positions[-1].update(instrument_type="security", exchange_event_id=exchange.event.event_id
                                     if code in (exchange.event.old_code, exchange.event.new_code) else None,
                                     noncash_transfer_cny=transfers.get(code, 0.))
            if quantity:
                last_marks[code] = close
        if exchange is not None:
            rights_row = exchange.close(day, exchange.units_before, transfers)
            if rights_row is not None:
                rights_row["weight"] = rights_row["market_value"]/last_nav if last_nav else 0.
                positions.append(rights_row)
                market_value += rights_row["market_value"]
        tax_payable = tax_book.payable if dividend_income else 0.
        nav = cash+market_value+receivable-tax_payable
        if cash < -1e-6 or nav <= 0:
            raise RuntimeError("Account cash or NAV invalid")
        change = (nav+posted)/last_nav-1
        for event in by_record[day]:
            event["record_lots"] = [(lot, lot.quantity) for lot in lots[event["ts_code"]] if lot.quantity]
            if dividend_income and event["ts_code"] in market.stocks:
                tax_book.record(event)
        if exchange is not None:
            exchange.capture(day, lots, events)
        reconciliation = {"trade_date": day, "cash_before": cash_before, "signed_fill_notional": signed_notional, "cost": costs, "cash_after": cash, "market_value": market_value, "reported_nav": nav, "external_cashflow": -posted, "settlement_cashflow": settlement, "receivables": receivable}
        reconciliations.append(reconciliation)
        daily.append({"trade_date": day, "daily_return": change, "nav_cny": nav, "cash_cny": cash, "receivable_cny": receivable, "market_value_cny": market_value, "exposure": market_value/nav, "cost_cny": costs, "traded_cny": sum(abs(fills[c])*(execution_prices[c] if capture_prices else market.quote(day, c)["open"]) for c in fills if fills[c]), "withdrawal_cny": posted, "unmet_withdrawal_cny": monthly_due-posted, "forced_sale_count": forced_sales, "reserve_breach": bool(withdrawal and cash < max(0., reserve-monthly_due)-1e-6), "positions": len(current), "total_wealth_cny": nav+all_withdrawals})
        if exchange is not None:
            rights_market_value = market_value-security_market_value
            reconciliation.update(security_market_value=security_market_value,
                                  rights_market_value=rights_market_value,
                                  noncash_transfer_net_cny=sum(transfers.values()))
            daily[-1].update(security_market_value_cny=security_market_value,
                             rights_market_value_cny=rights_market_value,
                             security_exposure=security_market_value/nav)
        if dividend_income:
            potential_tax = tax_book.potential(day)
            reconciliation.update(dividend_tax_payable_cny=tax_payable,
                                  dividend_tax_payable_change_cny=tax_payable-tax_payable_before)
            daily[-1].update(potential_dividend_tax_cny=potential_tax,
                             net_liquidation_nav_cny=nav-potential_tax,
                             dividend_tax_payable_cny=tax_payable, dividend_tax_paid_cny=tax_paid)
            if observe is not None:
                observations.append(tax_book.observe(day, nav, cash, receivable, current, last_marks, lots))
        last_nav, previous_month = nav, month
    result = {"daily_equity": pd.DataFrame(daily), "orders": pd.DataFrame(orders), "positions": pd.DataFrame(positions), "corporate_actions": pd.DataFrame(actions), "tax_ledger": pd.DataFrame(tax_rows), "accounting": pd.DataFrame(reconciliations), "targets": pd.DataFrame(target_rows)}
    if exchange is not None:
        result["share_exchange_ledger"] = pd.DataFrame(exchange.ledger, columns=LEDGER_COLUMNS)
    empty_schemas = {
        "positions": "trade_date ts_code position_before fill_quantity position_adjustment position_after valuation_price market_value pnl_contribution_cny weight stale_valuation",
        "orders": "trade_date target_id ts_code fill_quantity execution_price cash_after adv20_cny requested_quantity status formation",
        "targets": "trade_date target_id",
    }
    for name, columns in empty_schemas.items():
        if result[name].empty:
            result[name] = pd.DataFrame({col: pd.Series(dtype="object" if col in ("trade_date","ts_code","target_id","status","formation") else "float64") for col in columns.split()})
    if slippage_bps is not None and result['orders'].empty:
        result['orders'] = result['orders'].assign(raw_open_price=pd.Series(dtype=float),
                                                    slippage_cny=pd.Series(dtype=float))
    if dividend_income:
        result["tax_ledger"] = pd.DataFrame(tax_book.rows, columns=TAX_COLUMNS)
        result["corporate_action_issues"] = action_issues(source_issues, result["positions"], days)
    return result
