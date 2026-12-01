from __future__ import annotations

import numpy as np
import pandas as pd

from .experiment import EvidenceError


def _equal(a, b, *, layer, reason, tolerance=1e-6, **context):
    a, b = np.asarray(a, float), np.asarray(b, float)
    delta = np.abs(a-b)
    if a.shape != b.shape or not np.isfinite(delta).all() or (delta > tolerance).any():
        raise EvidenceError(layer, reason, max_error=float(np.nanmax(delta)) if delta.size else None, **context)
    return float(delta.max()) if delta.size else 0.


def audit_cash_account(result: dict, *, initial_cash: float, execution_units='round_lot_100') -> dict:
    """Independent cash/position/return and contribution reconstruction."""
    daily, orders, positions, accounting = (result[k] for k in ("daily_equity", "orders", "positions", "accounting"))
    if daily.trade_date.duplicated().any() or not daily.trade_date.is_monotonic_increasing:
        raise EvidenceError("accounting", "invalid account calendar")
    residuals = []
    tax_payable = accounting.get("dividend_tax_payable_cny", 0.)
    tax_payable_change = accounting.get("dividend_tax_payable_change_cny", 0.)
    residuals.append(_equal(accounting.cash_before-accounting.signed_fill_notional-accounting.cost
                            +accounting.settlement_cashflow+accounting.external_cashflow+tax_payable_change,
                            accounting.cash_after, layer="cash", reason="cash movement does not reconcile"))
    residuals.append(_equal(accounting.cash_after+accounting.market_value+accounting.receivables-tax_payable,
                            daily.nav_cny, layer="valuation", reason="NAV differs from assets"))
    previous = np.r_[initial_cash, daily.nav_cny.to_numpy()[:-1]]
    residuals.append(_equal((daily.nav_cny+daily.withdrawal_cny)/previous-1, daily.daily_return,
                            layer="returns", reason="withdrawal-adjusted return differs", tolerance=1e-12))
    residuals.append(_equal(np.r_[initial_cash, accounting.cash_after.to_numpy()[:-1]], accounting.cash_before,
                            layer="cash", reason="cash continuity breaks"))
    if len(positions):
        residuals.append(_equal(positions.position_before+positions.fill_quantity+positions.position_adjustment,
                                positions.position_after, layer="positions", reason="share movement differs", tolerance=0))
        residuals.append(_equal(positions.position_after*positions.valuation_price, positions.market_value,
                                layer="valuation", reason="position market value differs"))
        h = positions.groupby("trade_date").market_value.sum().reindex(daily.trade_date, fill_value=0)
        residuals.append(_equal(h, daily.market_value_cny, layer="positions", reason="aggregate holdings differ"))
        contributions = positions.groupby("trade_date").pnl_contribution_cny.sum().reindex(daily.trade_date, fill_value=0)
        residuals.append(_equal(contributions, daily.nav_cny.to_numpy()+daily.withdrawal_cny.to_numpy()-previous,
                                layer="attribution", reason="instrument PnL fails to reconcile"))
    if len(orders):
        if not (pd.to_datetime(orders.formation) < pd.to_datetime(orders.trade_date)).all():
            raise EvidenceError("timing", "execution does not follow signal")
        buys = orders[orders.fill_quantity > 0]
        from ..markets.trading_units import valid_buy
        if any(not valid_buy(r.fill_quantity, r.ts_code, execution_units) for r in buys.itertuples()):
            raise EvidenceError("execution", "non-round-lot buy")
        notional = (orders.fill_quantity*orders.execution_price).fillna(0).groupby(orders.trade_date).sum().reindex(daily.trade_date, fill_value=0)
        residuals.append(_equal(notional, accounting.signed_fill_notional, layer="execution", reason="fills differ from cash ledger"))
        costs = (orders.fee_cny+orders.dividend_tax_cny).groupby(orders.trade_date).sum().reindex(daily.trade_date, fill_value=0)
        residuals.append(_equal(costs, accounting.cost, layer="execution", reason="fees differ from account"))
    if "corporate_action_issues" in result:
        issues = result["corporate_action_issues"]
        affected = issues.loc[issues.affects_positions]
        if len(affected):
            raise EvidenceError("corporate_action", "held corporate action unresolved",
                                count=len(affected), events=affected.head(10).to_dict("records"))
        tax = result["tax_ledger"]
        paid = tax.loc[tax.collection_date.notna()]
        if len(paid) and (pd.to_datetime(paid.collection_date) < pd.to_datetime(paid.deduction_due_date)).any():
            raise EvidenceError("cash", "dividend tax collected before its deduction date")
        assessments = tax.groupby("trade_date").tax_cny.sum().reindex(daily.trade_date, fill_value=0)
        collections = paid.groupby("collection_date").tax_cny.sum().reindex(daily.trade_date, fill_value=0)
        residuals.append(_equal(collections, daily.dividend_tax_paid_cny,
                                layer="cash", reason="dividend tax payments differ from the tax ledger"))
        residuals.append(_equal(assessments.to_numpy()-collections.to_numpy(), tax_payable_change,
                                layer="cash", reason="dividend tax payable movements differ from the tax ledger"))
        residuals.append(_equal(tax_payable, np.cumsum(tax_payable_change),
                                layer="cash", reason="dividend tax payable balance differs from its movements"))
        residuals.append(_equal(daily.net_liquidation_nav_cny, daily.nav_cny-daily.potential_dividend_tax_cny,
                                layer="valuation", reason="net liquidation NAV differs from NAV less potential tax"))
    if daily.cash_cny.lt(-1e-6).any() or daily.nav_cny.le(0).any():
        raise EvidenceError("accounting", "invalid funded account")
    return {"status": "passed", "checks": len(residuals), "max_residual_cny": max(residuals),
            "sessions": len(daily), "filled_orders": int(orders.fill_quantity.ne(0).sum()) if len(orders) else 0,
            "scope": "native account movements, timing, fills, contributions; source truth separately required"}


def audit_etf_account(result: dict, targets: pd.DataFrame, quotes: dict, *, initial_cash: float) -> dict:
    daily = result["daily_equity"].set_index("trade_date")
    holdings, orders, actions = (result[k] for k in ("holding_ledger", "order_ledger", "corporate_action_ledger"))
    residuals = []
    mv = holdings.groupby("trade_date").market_value_cny.sum().reindex(daily.index, fill_value=0) if len(holdings) else pd.Series(0., index=daily.index)
    residuals.append(_equal(mv+daily.cash_cny+daily.receivable_cny, daily.nav_cny, layer="valuation", reason="ETF NAV differs from marked assets"))
    previous_nav = np.r_[initial_cash, daily.nav_cny.to_numpy()[:-1]]
    residuals.append(_equal(daily.nav_cny/previous_nav-1, daily.daily_return, layer="returns", reason="ETF return differs", tolerance=1e-12))
    for row in holdings.itertuples():
        residuals.append(_equal(row.shares*quotes["close"].at[row.trade_date, row.ts_code], row.market_value_cny,
                                layer="valuation", reason="ETF mark differs from source", instrument=row.ts_code, day=str(row.trade_date)))
    if len(orders):
        if not (pd.to_datetime(orders.signal_date) < pd.to_datetime(orders.trade_date)).all():
            raise EvidenceError("timing", "ETF execution does not follow signal")
        filled = orders[orders.filled_shares.ne(0)].copy()
        filled["signed"] = filled.filled_shares
        fills = filled.groupby(["trade_date", "ts_code"]).signed.sum().to_dict()
        for row in filled.itertuples():
            residuals.append(_equal(row.execution_price, quotes["open"].at[row.trade_date, row.ts_code], layer="execution", reason="fill does not match raw open"))
            expected = max(abs(row.filled_shares)*row.execution_price*.0003, 5.)+abs(row.filled_shares)*row.execution_price*(row.cost_bps-3)/10000
            residuals.append(_equal(expected, row.commission_cny, layer="execution", reason="ETF fee differs from contract"))
        if filled.loc[filled.side.eq("buy"), "filled_shares"].mod(100).ne(0).any():
            raise EvidenceError("execution", "ETF non-round-lot buy")
    else:
        filled = orders
        fills = {}
    held = {}
    for row in holdings.itertuples():
        held.setdefault(row.trade_date, {})[row.ts_code] = row.shares
    split = actions[actions.phase.eq("split_pre_open")] if len(actions) and "phase" in actions else pd.DataFrame()
    # A split ledger is invariant throughout this audit. Repeated DataFrame
    # filtering for every holding/day was the measured dominant cost.
    split_deltas = split.groupby(['trade_date', 'ts_code']).shares_delta.sum().to_dict() if len(split) else {}
    # The imported event ledger names are normalized by callers when needed.
    prior = {}
    for day in daily.index:
        after = held.get(day, {})
        for code in set(prior)|set(after):
            adjustments = split_deltas.get((day, code), 0)
            residuals.append(_equal(prior.get(code, 0)+fills.get((day, code), 0)+adjustments, after.get(code, 0),
                                    layer="positions", reason="ETF shares differ from fills/actions", day=str(day), instrument=code, tolerance=0))
        prior = after
    settlements = pd.Series(0., index=daily.index)
    if len(actions):
        payments = actions[actions.phase.isin(["pay_close", "pay_close_non_session"])]
        settlements = payments.groupby("posting_session").entitlement_cny.sum().reindex(daily.index, fill_value=0)
    signed_notional = (orders.filled_shares*orders.execution_price).fillna(0).groupby(orders.trade_date).sum().reindex(daily.index, fill_value=0) if len(orders) else pd.Series(0., index=daily.index)
    fees = orders.groupby("trade_date").commission_cny.sum().reindex(daily.index, fill_value=0) if len(orders) else pd.Series(0., index=daily.index)
    prior_cash = np.r_[initial_cash, daily.cash_cny.to_numpy()[:-1]]
    residuals.append(_equal(prior_cash-signed_notional-fees+settlements, daily.cash_cny,
                            layer="cash", reason="ETF cash differs from fills and cash settlements"))
    return {"status": "passed", "checks": len(residuals), "max_residual_cny": max(residuals), "sessions": len(daily),
            "scope": "source-price marks, return, fills, fees and shares; dividend source audited separately"}
