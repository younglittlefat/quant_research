# Adapted from backtesting/scripts/research/adaptive_etf_rotation/broad194_replay.py; see docs/migration-source-manifest.json.
"""Iter194 comparison account; strategy generation is deliberately separate.

Derived from frozen cash_entitlement_account.v2 (SHA256
11532ab03e5ab6689c0683fbf5ac5f3d731ce75a0313535c9af7961999dd482d).
Iter194 adds the shared daily order policy, commission minimum plus slippage,
source-declared decimal split rounding, post-split dividend bases and explicit
pre-open/next-session execution timing. This is a new comparison account; the
frozen predecessor and its results are unchanged. Unfilled event requests expire.
The caller must validate the information clock before supplying targets.
Raw daily opens mean first tradable prints, including delayed reopening prints.
The conservative 10 percent opening-limit proxy may block some otherwise legal
ETF orders; it is an execution sensitivity, not an exchange limit reconstruction.

Record-session closing positions AFTER trades determine entitlement. Ex-date
pre-open NAV recognizes a receivable; only cash can fund purchases. Payment at
pay-date CLOSE converts receivables to cash. A weekend payment is available at
the first subsequent session open; a trading-session payment is unavailable for
that session's opening orders. Sales never cancel existing entitlement. Unpaid
receivables remain in final NAV without extending the price calendar.

cash_per_share means CNY actually payable per one raw share. No adjusted prices,
factors, gap-inferred cash, or share/split inference is accepted. The caller's
source gate must establish absence of unsupported splits across the input scope;
this account cannot establish that absence from price gaps.
"""

from __future__ import annotations

from collections import Counter
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR
import math

import numpy as np
import pandas as pd
from quant_research.markets.execution_policy import ExecutionPolicyConfig, apply_daily_signal_execution_policy

ACCOUNT_VERSION = "aer194_same_account_policy.v1"
DECIMAL_ACCOUNT_VERSION = "aer194_same_account_policy.decimal_declared_rounding.v1"
DIVIDEND_COLUMNS = (
    "event_id", "ts_code", "record_date", "ex_date", "pay_date",
    "cash_per_share", "status", "action_type",
)
QUOTE_COLUMNS = frozenset({"open", "close", "pre_close", "volume"})


def commission(quantity: int, price: float, cost_bps: int) -> float:
    # 3 bps brokerage (CNY 5 minimum) plus 2/17 bps adverse slippage.
    notional=abs(quantity)*price
    return max(notional*.0003,5.)+notional*(cost_bps-3)/10000 if quantity else 0.


def affordable_quantity(request: int, cash: float, price: float, cost_bps: int) -> int:
    quantity = min(request // 100, math.floor(max(cash - 5, 0) / price / 100)) * 100
    while quantity > 0 and quantity * price + commission(quantity, price, cost_bps) > cash + 1e-9:
        quantity -= 100
    return quantity


def _date(value, field: str) -> pd.Timestamp:
    if value is None or pd.isna(value) or isinstance(value, (int, float, np.number)):
        raise ValueError(f"Missing or invalid {field}")
    try:
        result = pd.Timestamp(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {field}") from exc
    if pd.isna(result) or result.tzinfo is not None or result != result.normalize():
        raise ValueError(f"{field} must be a timezone-naive calendar date")
    return result


def validate_dividends(dividends: pd.DataFrame, calendar: pd.DatetimeIndex,
                       codes: list[str]) -> list[dict]:
    """Require source adjudication; duplicate code/record OR code/ex fails closed."""
    if not isinstance(dividends, pd.DataFrame) or not dividends.columns.is_unique:
        raise ValueError("dividends must be a DataFrame with unique columns")
    if set(dividends.columns) != set(DIVIDEND_COLUMNS):
        raise ValueError("Dividend schema mismatch; no factor/split fields are accepted")
    seen_ids, seen_records, seen_ex = set(), set(), set()
    events = []
    for raw in dividends.to_dict(orient="records"):
        event = dict(raw)
        if not isinstance(event["event_id"], str) or not event["event_id"].strip():
            raise ValueError("Missing event_id")
        if not isinstance(event["ts_code"], str) or event["ts_code"] not in codes:
            raise ValueError("Dividend code must belong to target universe")
        if event["status"] != "confirmed" or event["action_type"] != "cash_dividend":
            raise ValueError("Unconfirmed/cancelled/conflicting event or unsupported split")
        for field in ("record_date", "ex_date", "pay_date"):
            event[field] = _date(event[field], field)
        if not event["record_date"] < event["ex_date"] <= event["pay_date"]:
            raise ValueError("Illegal dividend chronology: record < ex <= pay required")
        for field in ("record_date", "ex_date"):
            if calendar[0] <= event[field] <= calendar[-1] and event[field] not in calendar:
                raise ValueError(f"{field} missing from supplied trading calendar")
        if isinstance(event["cash_per_share"], (bool, np.bool_)):
            raise ValueError("cash_per_share must be positive finite CNY per raw share")
        try:
            cash_per_share = float(event["cash_per_share"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid cash_per_share") from exc
        if not math.isfinite(cash_per_share) or cash_per_share <= 0:
            raise ValueError("cash_per_share must be positive finite CNY per raw share")
        event["cash_per_share"] = cash_per_share
        record_key = (event["ts_code"], event["record_date"])
        ex_key = (event["ts_code"], event["ex_date"])
        if event["event_id"] in seen_ids or record_key in seen_records or ex_key in seen_ex:
            raise ValueError("Duplicate/conflicting dividend identity, code/record or code/ex")
        seen_ids.add(event["event_id"])
        seen_records.add(record_key)
        seen_ex.add(ex_key)
        event.update(entitled_shares=0, entitlement_cny=0., recognized=False, paid=False)
        events.append(event)
    return sorted(events, key=lambda event: (event["record_date"], event["event_id"]))


def _validate_inputs(targets: pd.DataFrame, quotes: dict[str, pd.DataFrame],
                     cost_bps: int, initial_cash: float) -> None:
    if cost_bps not in (5, 8, 13, 20) or isinstance(cost_bps, bool):
        raise ValueError("Frozen cost scope must be 5, 8, 13 or 20 bps")
    if not math.isfinite(initial_cash) or initial_cash <= 0:
        raise ValueError("initial_cash must be positive and finite")
    if not isinstance(targets.index, pd.DatetimeIndex) or targets.empty:
        raise ValueError("Nonempty DatetimeIndex target calendar required")
    if not targets.index.is_unique or not targets.index.is_monotonic_increasing:
        raise ValueError("Trading calendar must be unique and increasing")
    if targets.index.tz is not None or not targets.index.equals(targets.index.normalize()):
        raise ValueError("Trading calendar must contain timezone-naive dates")
    if not targets.columns.is_unique or any(not isinstance(code, str) or not code for code in targets):
        raise ValueError("Target codes must be unique nonempty strings")
    values = targets.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (values.sum(axis=1) > 1 + 1e-12).any():
        raise ValueError("Targets must be finite, nonnegative, unlevered weights")
    if set(quotes) != QUOTE_COLUMNS:
        raise ValueError("Only raw open/close/pre_close/volume quotes are accepted; no factor")
    for name, frame in quotes.items():
        if not frame.index.is_unique or not frame.columns.is_unique:
            raise ValueError(f"Duplicate quote index/columns: {name}")


def share_quantity_after(shares: int, event: dict, *, allow_decimal: bool = False) -> int:
    """Apply an explicit source ratio; vendor adjustment factors are not accepted."""
    ratio = event.get("ratio")
    if isinstance(ratio, int) and not isinstance(ratio, bool) and ratio >= 2:
        return shares * ratio
    if not allow_decimal or not isinstance(ratio, str) or event.get("rounding") not in {
        "ceiling_integer", "ceiling_integer_after_decimal_multiplication", "floor_integer"
    }:
        raise ValueError("Noninteger ratio requires explicit Decimal/ceiling source contract")
    try:
        value = Decimal(ratio)
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal share ratio") from exc
    if not value.is_finite() or value <= 0 or value == 1:
        raise ValueError("Invalid decimal share ratio")
    rounding=ROUND_FLOOR if event.get('rounding')=='floor_integer' else ROUND_CEILING
    return int((Decimal(shares) * value).to_integral_value(rounding=rounding))


def replay_account(targets: pd.DataFrame, quotes: dict[str, pd.DataFrame], *,
                   dividends: pd.DataFrame, item_id: str, cost_bps: int,
                   target_event_dates: pd.DatetimeIndex,
                   split_events: list[dict] | None = None,
                   initial_cash: float = 50_000.,
                   allow_decimal_share_actions: bool = True,
                   dividend_share_actions: dict[str, dict] | None = None,
                   execution_policy: dict | None = None,
                   execution_lag: int = 1,
                   session: dict | None = None) -> dict:
    """Return ledgers in memory only; no I/O, provider calls or strategy signals."""
    _validate_inputs(targets, quotes, cost_bps, initial_cash)
    from .etf_session import session_quotes
    quotes, eligible = session_quotes(quotes, session)
    if execution_lag not in (0,1,2):
        raise ValueError('Execution lag must be pre-open (0), next-session (1), or one additional stress session (2)')
    policy=ExecutionPolicyConfig.from_mapping(execution_policy)
    policy_history=[]
    dividend_share_actions=dividend_share_actions or {}
    calendar, columns = targets.index, list(targets.columns)
    if not isinstance(target_event_dates, pd.DatetimeIndex):
        raise ValueError("Explicit DatetimeIndex signal event dates required")
    if (target_event_dates.tz is not None or target_event_dates.has_duplicates
            or not target_event_dates.is_monotonic_increasing
            or not target_event_dates.isin(calendar).all()):
        raise ValueError("Event dates must be unique sorted calendar members")
    event_set = set(target_event_dates)
    changes = targets.ne(targets.shift(1).fillna(0.)).any(axis=1)
    if not targets.index[changes].isin(target_event_dates).all():
        raise ValueError("Target changed outside an explicitly registered event")
    split_by_date = {}
    split_ids = set()
    for raw in split_events or []:
        split = dict(raw)
        record = _date(split.get("record_date"), "split record_date")
        effective = _date(split.get("effective_date"), "split effective_date")
        known = _date(split.get("known_date"), "split known_date")
        ratio = split.get("ratio")
        try:
            share_quantity_after(0, split, allow_decimal=allow_decimal_share_actions)
        except ValueError as exc:
            raise ValueError("Unconfirmed, noninteger or invalid source/clock for share split") from exc
        if (split.get("status") != "confirmed" or split.get("ts_code") not in columns
                or not split.get("source_uri") or len(split.get("source_sha256", "")) != 64
                or not split.get("event_id") or split["event_id"] in split_ids
                or record not in calendar or effective not in calendar
                or calendar.get_loc(effective) != calendar.get_loc(record) + 1
                or not known <= record < effective):
            raise ValueError("Unconfirmed, noninteger or invalid source/clock for share split")
        key = (effective, split["ts_code"])
        if key in split_by_date:
            raise ValueError("Duplicate share split identity")
        split_ids.add(split["event_id"])
        split_by_date[key] = split
    events = validate_dividends(dividends, calendar, columns)
    column_id = {code: i for i, code in enumerate(columns)}
    matrices = {key: frame.reindex(index=calendar, columns=columns).to_numpy(dtype=float)
                for key, frame in quotes.items()}
    target_values = targets.to_numpy(dtype=float)
    cash = prior_nav = initial_cash
    receivable = 0.
    positions: dict[str, int] = {}
    last_buy: dict[str, pd.Timestamp] = {}
    counter: Counter = Counter()
    equity, orders, holdings, actions = [], [], [], []

    def action(event: dict, phase: str, event_date: pd.Timestamp, session: pd.Timestamp) -> None:
        actions.append({"trade_date": event_date, "posting_session": session,
                        "item_id": item_id, "cost_bps": cost_bps,
                        "event_id": event["event_id"], "ts_code": event["ts_code"],
                        "phase": phase, "entitled_shares": event["entitled_shares"],
                        "cash_per_share": event["cash_per_share"],
                        "entitlement_cny": event["entitlement_cny"],
                        "cash_after": cash, "receivable_after": receivable,
                        "window_id": f"full_cost{cost_bps}"})

    def settle(event: dict, session: pd.Timestamp, phase: str) -> None:
        nonlocal cash, receivable
        amount = event["entitlement_cny"]
        cash += amount
        receivable -= amount
        event["paid"] = True
        action(event, phase, event["pay_date"], session)

    for day_id, day in enumerate(calendar):
        for (effective, code), split in split_by_date.items():
            if day != effective:
                continue
            before = positions.get(code, 0)
            after = share_quantity_after(before, split, allow_decimal=allow_decimal_share_actions)
            if before:
                positions[code] = after
            actions.append({"trade_date": day, "posting_session": day, "item_id": item_id,
                            "cost_bps": cost_bps, "event_id": split["event_id"], "ts_code": code,
                            "phase": "split_pre_open", "entitled_shares": before,
                            "shares_before": before, "shares_after": after,
                            "shares_delta": after - before, "split_ratio": split["ratio"],
                            "cash_per_share": 0., "entitlement_cny": 0.,
                            "cash_after": cash, "receivable_after": receivable,
                            "window_id": f"full_cost{cost_bps}"})
        # Non-session payments happened at their actual calendar-date close.
        for event in events:
            if event["recognized"] and not event["paid"] and event["pay_date"] < day:
                settle(event, day, "pay_close_non_session")
        for event in events:
            if event["ex_date"] == day:
                receivable += event["entitlement_cny"]
                event["recognized"] = True
                action(event, "ex_receivable", day, day)
        cash_available_at_open = cash
        formation_id=day_id-execution_lag
        requested_weights = {} if formation_id < 0 else {
            columns[i]: float(weight) for i, weight in enumerate(target_values[formation_id])
            if weight > 1e-12
        }
        active_codes = sorted(set(positions) | set(requested_weights))
        daily_quotes = {}
        for code in active_codes:
            idx = column_id[code]
            open_price, close_price, pre_close, volume = (
                float(matrices[key][day_id, idx]) for key in ("open", "close", "pre_close", "volume")
            )
            if code in positions and not all(math.isfinite(value) and value > 0
                                            for value in (open_price, close_price, pre_close)):
                raise ValueError(f"Missing held quote: {day}/{code}")
            tradable = math.isfinite(open_price) and open_price > 0 and math.isfinite(volume) and volume > 0
            if eligible is not None: tradable = tradable and bool(eligible.at[day, code])
            ratio = open_price / pre_close if math.isfinite(pre_close) and pre_close > 0 else math.nan
            daily_quotes[code] = (open_price, close_price, pre_close, tradable, ratio)
        open_nav = cash + receivable + sum(
            shares * daily_quotes[code][0] for code, shares in positions.items()
        )
        if not math.isfinite(open_nav) or open_nav <= 0:
            raise ValueError("Nonpositive/nonfinite opening NAV")
        desired = {}
        execute_event = formation_id >= 0 and calendar[formation_id] in event_set
        for code in active_codes:
            open_price = daily_quotes[code][0]
            if not execute_event:
                desired[code] = positions.get(code, 0)
            elif code not in requested_weights:
                desired[code] = 0
            elif not math.isfinite(open_price) or open_price <= 0:
                counter["invalid_open_target_preserve_quantity_count"] += 1
                desired[code] = positions.get(code, 0)
            else:
                desired[code] = math.floor(open_nav * requested_weights[code] / open_price / 100) * 100
        daily_fee = traded = 0.
        for side, ordered_codes in (("sell", sorted(positions)),
                                    ("buy", sorted(requested_weights, key=lambda code: (-requested_weights[code], code)))):
            for code in ordered_codes:
                gap = desired[code] - positions.get(code, 0)
                request = min(gap, 0) if side == "sell" else max(gap, 0)
                if not request:
                    continue
                open_price, _, _, tradable, ratio = daily_quotes[code]
                quantity, reason = 0, "filled"
                reason_text='target_out' if side=='sell' and desired[code]==0 else 'rebalance'
                policy_row={'symbol':code,'action':side,'shares':abs(request),
                    'execution_price':open_price,'estimated_value':abs(request)*open_price,
                    'as_of_date':day.strftime('%Y-%m-%d'),'reason':reason_text}
                policy_result=apply_daily_signal_execution_policy([policy_row],as_of_date=day.strftime('%Y-%m-%d'),
                    strategy_id=item_id,config=policy,history_orders=policy_history)
                if side == "sell" and last_buy.get(code) == day:
                    reason = "t_plus_one_block"
                elif not tradable:
                    reason = 'execution_clock_block' if eligible is not None and not eligible.at[day, code] else "missing_open_or_zero_volume"
                elif side == "sell" and ratio <= .901:
                    reason = "limit_down_proxy_block"
                elif side == "buy" and ratio >= 1.099:
                    reason = "limit_up_proxy_block"
                elif not policy_result['orders']:
                    reason='policy_'+policy_result['deferred_orders'][0]['defer_reason']
                else:
                    quantity = request if side == "sell" else affordable_quantity(request, cash, open_price, cost_bps)
                    if quantity != request:
                        reason = "cash_or_lot_constraint" if quantity == 0 else "partial_cash_or_lot_constraint"
                fee = commission(quantity, open_price, cost_bps)
                if quantity:
                    cash -= quantity * open_price + fee
                    positions[code] = positions.get(code, 0) + quantity
                    if positions[code] == 0:
                        del positions[code]
                    if side == "buy":
                        last_buy[code] = day
                    traded += abs(quantity * open_price)
                    daily_fee += fee
                counter["order_reason_" + reason] += 1
                if quantity:
                    policy_history.append(dict(policy_row,shares=abs(quantity),estimated_value=abs(quantity)*open_price,
                        execution_status='executed'))
                elif reason.startswith('policy_'):
                    policy_history.append(dict(policy_result['deferred_orders'][0],execution_status='deferred'))
                orders.append({"trade_date": day, "signal_date": calendar[formation_id], "item_id": item_id,
                               "cost_bps": cost_bps, "ts_code": code, "side": side, "requested_shares": request,
                               "filled_shares": quantity, "execution_price": open_price, "reason": reason,
                               "commission_cny": fee, "cash_after": cash, "window_id": f"full_cost{cost_bps}"})
        if cash < -1e-6:
            raise ValueError("Negative cash")
        for code in positions:
            if not math.isfinite(daily_quotes[code][1]) or daily_quotes[code][1] <= 0:
                raise ValueError(f"Missing held quote valuation: {day}/{code}")
        for event in events:
            if event["record_date"] == day:
                record_shares=positions.get(event["ts_code"], 0)
                if event['event_id'] in dividend_share_actions:
                    share_action=dividend_share_actions[event['event_id']]
                    if (share_action.get('ts_code')!=event['ts_code'] or
                            _date(share_action.get('record_date'),'record_date')!=day):
                        raise ValueError('Post-split dividend entitlement source mismatch')
                    record_shares=share_quantity_after(record_shares,share_action,allow_decimal=True)
                event["entitled_shares"] = record_shares
                event["entitlement_cny"] = event["entitled_shares"] * event["cash_per_share"]
                if not math.isfinite(event["entitlement_cny"]):
                    raise ValueError("Nonfinite cash entitlement")
                action(event, "record_close", day, day)
            if event["recognized"] and not event["paid"] and event["pay_date"] == day:
                settle(event, day, "pay_close")
        if receivable < -1e-6:
            raise ValueError("Negative dividend receivable")
        nav = cash + receivable + sum(shares * daily_quotes[code][1] for code, shares in positions.items())
        if not math.isfinite(nav) or nav <= 0:
            raise ValueError("Nonpositive/nonfinite closing NAV")
        equity.append({"trade_date": day, "item_id": item_id, "cost_bps": cost_bps, "nav_cny": nav,
                       "nav": nav / initial_cash, "daily_return": nav / prior_nav - 1,
                       "turnover": traded / open_nav, "commission_cny": daily_fee, "cash_cny": cash,
                       "cash_weight": cash / nav, "position_count": len(positions),
                       "window_id": f"full_cost{cost_bps}", "receivable_cny": receivable,
                       "open_nav_cny": open_nav, "cash_available_at_open_cny": cash_available_at_open})
        for code, shares in positions.items():
            value = shares * daily_quotes[code][1]
            holdings.append({"trade_date": day, "item_id": item_id, "cost_bps": cost_bps, "ts_code": code,
                             "shares": shares, "market_value_cny": value, "weight": value / nav,
                             "window_id": f"full_cost{cost_bps}"})
        prior_nav = nav
    return {"daily_equity": pd.DataFrame(equity), "order_ledger": pd.DataFrame(orders),
            "holding_ledger": pd.DataFrame(holdings), "corporate_action_ledger": pd.DataFrame(actions),
            "dividend_entitlements": pd.DataFrame(events), "branch_counts": dict(counter),
            "account_version": DECIMAL_ACCOUNT_VERSION if allow_decimal_share_actions else ACCOUNT_VERSION,
            "execution_policy":policy.to_dict(),"execution_lag":execution_lag,
            "cost_contract":("3bps brokerage/minimum CNY5 plus 2bps or 17bps slippage; cash interest zero"
                             if cost_bps in (5,20) else
                             f"3bps brokerage/minimum CNY5 plus {cost_bps-3}bps slippage; cash interest zero"),
            "target_event_dates": target_event_dates,
            "unexecuted_terminal_event": bool(execution_lag and calendar[-1] in event_set)}
