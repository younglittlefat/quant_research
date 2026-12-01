"""Read and explain frozen dividend-income engineering account evidence."""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from pathlib import Path
import argparse
import json
import math
import re

import numpy as np
import pandas as pd

from quant_research.core.evaluation import metrics, session_returns
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.lanes.dividend_income import MECHANISMS
from quant_research_observatory.benchmarks import CATALOG

from .dividend_features import sector_at
from .dividend_sources import digest


PRIMARY = (*MECHANISMS, "base", "ttm")
CONTROLS = {
    "DIV01": ("sector_ttm", "ttm", "stable_ex_bank"),
    "DIV02": ("same_sector",),
    "DIV03": ("ttm",),
    "DIV04": ("etf_equal",),
    "DIV05": ("fixed_mix",),
}
ROLES = (*PRIMARY, "sector_ttm", "same_sector", "stable_ex_bank", "etf_equal", "fixed_mix")
SCENARIOS = ("normal", "high_cost", "delayed", "capital_500k")
COHORTS = ("continuous", *map(str, range(2020, 2027)))
LABELS = {
    **{k: f"{k} {v[0]}" for k, v in MECHANISMS.items()},
    "base": "510880 被动 Base", "ttm": "TTM 股票对照", "sector_ttm": "行业上限 TTM",
    "same_sector": "同行业席位 TTM", "stable_ex_bank": "持续派息去银行",
    "etf_equal": "派现 ETF 等权", "fixed_mix": "固定 50/50",
}
STATUS = {
    "engineering_verified": "工程核账通过",
    "service_verified": "独立服务核验通过",
    "source_unqualified": "来源待证",
    "failed": "账户失败",
    "missing": "缺回执",
    "invalid": "回执核验失败",
}
REQUIRED_TABLES = ("daily_equity", "positions", "orders", "accounting",
                   "corporate_actions", "corporate_action_issues", "tax_ledger", "targets")
PAY_PHASES = ("pay_close", "weekend_pay_open")


def _read_json(path):
    return json.loads(path.read_text("utf-8"))


def _date(value):
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def _risk(returns):
    row = metrics(returns)
    row["max_drawdown"] = abs(row["max_drawdown"])
    return row


def _sum(frame, column):
    return float(frame[column].sum()) if len(frame) else 0.


def _held_issues(path):
    table = pd.read_parquet(path / "corporate_action_issues.parquet")
    if table.empty:
        return []
    cols = ["event_id", "ts_code", "record_date", "ex_date", "error", "source_ref"]
    return json.loads(table.loc[table.affects_positions, cols].to_json(orient="records", date_format="iso"))


def read_account(path, *, release, role, scenario, cohort, sessions, capital, details=False, signed=None):
    """An audit or source failure cannot contribute to a return comparison."""
    key = dict(release=release, role=role, scenario=scenario, cohort=cohort)
    try:
        if signed is None:
            receipt_file = path / "receipt.json"
            if not receipt_file.is_file():
                return _issue(key, "missing", "账户回执尚未交付"), None
            receipt = _read_json(receipt_file)
            if not all(receipt.get(k) == v for k, v in key.items()) or receipt.get("environment") != "engineering_diagnostic":
                raise ValueError("账户回执身份或环境不符")
            get_path = lambda name: path / name
            receipt_sha = digest(receipt_file)
        else:
            receipt, get_path, receipt_sha = signed.account(role, scenario, cohort)
        key.update(receipt_sha256=receipt_sha, machine_seconds=receipt.get("machine_seconds"), audit=receipt.get("audit"))
        if receipt.get("failure"):
            return _issue(key, "failed", receipt["failure"]), None
        files = receipt["files"]
        if not set(f"{name}.parquet" for name in REQUIRED_TABLES) <= files.keys():
            raise ValueError("已列出的账表不完整")
        for name, sha in files.items():
            if not re.fullmatch(r"[a-z_]+\.parquet", name):
                raise ValueError("回执账表路径不合法")
            if signed is None and digest(get_path(name)) != sha:
                raise ValueError("账表摘要失配 " + name)
        audit = receipt.get("audit", {})
        diagnostics = receipt["diagnostic"]
        if audit.get("status") == "unresolved_entitlement":
            row = _issue(key, "source_unqualified", audit["reason"])
            row["held_issues"] = _held_issues(path)
            return row, None
        if audit.get("status") != "passed":
            return _issue(key, "failed", "账户核账状态未通过"), None
        vendor_payments = diagnostics.get("vendor_only_etf_payments")
        if vendor_payments is None or vendor_payments != 0:
            return _issue(key, "source_unqualified", f"ETF 投资者到账日证据缺口，事件数 {vendor_payments}"), None
        if not math.isclose(float(diagnostics["initial_cash"]), capital, abs_tol=.001, rel_tol=0):
            raise ValueError("回执本金与情景不符")
        base_orders = None
        if role == "base":
            base_orders = pd.read_parquet(get_path("orders.parquet"))
            if len(base_orders):
                filled = base_orders[base_orders.fill_quantity.ne(0)]
                if filled.fill_quantity.lt(0).any() or not filled.ts_code.eq("510880.SH").all():
                    raise ValueError("被动 Base 成交与 510880 买入持有合同不符")
        daily = pd.read_parquet(get_path("daily_equity.parquet"))
        returns = session_returns(daily, sessions)
        risk = _risk(returns)
        if not math.isclose(capital * (1 + risk["total_return"]), daily.nav_cny.iloc[-1], abs_tol=.01, rel_tol=0):
            raise ValueError("收益无法与回执本金和末日净资产对账")
        values = {
            name: float(diagnostics[name]) for name in (
                "net_cash", "stock_gross", "etf_gross", "tax_paid", "receivable", "pending_tax",
                "potential_tax", "cash_yield", "turnover", "funding_exposure")
        }
        if not all(math.isfinite(v) for v in values.values()):
            raise ValueError("账户摘要含无定义金额")
        if not math.isclose(values["net_cash"], values["stock_gross"] + values["etf_gross"] - values["tax_paid"],
                            abs_tol=.01, rel_tol=0):
            raise ValueError("净分红金额与现金分项不符")
        row = dict(**key, status="engineering_verified" if signed is None else "service_verified", **risk, **values, initial_cash=capital,
                   end_nav=float(daily.nav_cny.iloc[-1]),
                   end_nav_after_liquidation_tax=float(daily.nav_cny.iloc[-1]) - values["potential_tax"],
                   average_cash_weight=float((daily.cash_cny / daily.nav_cny).mean()),
                   net_cash_per_100k=values["net_cash"] * 100_000 / capital,
                   start=_date(sessions[0]), end=_date(sessions[-1]))
        if not details:
            return row, None
        tables = {"daily_equity": daily}
        for name in ("positions", "orders", "corporate_actions", "tax_ledger"):
            if name == "orders" and base_orders is not None:
                tables[name] = base_orders
            else:
                tables[name] = pd.read_parquet(get_path(f"{name}.parquet"))
        return row, tables
    except (FileNotFoundError, KeyError, TypeError, ValueError) as exc:
        return _issue(key, "invalid", str(exc)), None


def _issue(key, status, reason):
    return {**key, "status": status, "reason": reason}


def _available(row):
    return row.get("status") in ("engineering_verified", "service_verified")


def _status(row):
    return STATUS.get(row["status"], row["status"])


def compare(candidate, base):
    evidence = {"candidate_status": candidate["status"], "control_status": base["status"]}
    if not (_available(candidate) and _available(base)):
        gaps = [f"{label}{_status(row)}" for label, row in (("候选", candidate), ("对照", base)) if not _available(row)]
        return {**evidence, "status": "unavailable", "reason": "、".join(gaps),
                "candidate_reason": candidate.get("reason"), "control_reason": base.get("reason")}
    if any(candidate[k] != base[k] for k in ("start", "end", "sessions", "initial_cash")):
        return {**evidence, "status": "unavailable", "reason": "实算日历或本金无法配对"}
    result = {**evidence, "status": "available",
              **{f"{field}_gap_pp": 100 * (candidate[field] - base[field])
                 for field in ("annual_return", "total_return", "max_drawdown", "annual_volatility")},
              **{f"{field}_gap": candidate[field] - base[field] for field in (
                  "net_cash", "net_cash_per_100k", "tax_paid", "potential_tax", "turnover", "average_cash_weight")}}
    better = (result["net_cash_gap"], result["total_return_gap_pp"], -result["max_drawdown_gap_pp"])
    result["cash_wealth_risk_improvement"] = all(x >= -1e-8 for x in better) and any(x > 1e-8 for x in better)
    return result


def _cash_flows(actions, tax, days, stock_codes):
    flow = pd.DataFrame(0., index=days, columns=["stock_paid", "etf_paid", "tax_paid", "receivable_change"])
    if len(actions):
        actions = actions.copy()
        actions["trade_date"] = pd.to_datetime(actions.trade_date)
        paid = actions.loc[actions.phase.isin(PAY_PHASES)].copy()
        for name, flag in (("stock_paid", True), ("etf_paid", False)):
            piece = paid[paid.ts_code.isin(stock_codes).eq(flag)]
            flow[name] = piece.groupby("trade_date").cash.sum().reindex(days, fill_value=0.)
        ex = actions.loc[actions.phase.eq("ex_entitlement")]
        flow["receivable_change"] = (ex.groupby("trade_date").cash.sum().reindex(days, fill_value=0.)
                                     - flow.stock_paid - flow.etf_paid)
    else:
        paid, ex = actions, actions
    if len(tax):
        collected = tax[tax.collection_date.notna()].copy()
        collected["collection_date"] = pd.to_datetime(collected.collection_date)
        flow["tax_paid"] = collected.groupby("collection_date").tax_cny.sum().reindex(days, fill_value=0.)
    else:
        collected = tax
    flow["net_cash"] = flow.stock_paid + flow.etf_paid - flow.tax_paid
    return flow, paid, ex, collected


def _pnl_sleeves(positions, orders, ex, stock_codes):
    """Reconcile price and separately marked share awards using realized executions."""
    def select(frame, equity):
        return frame[frame.ts_code.isin(stock_codes).eq(equity)] if len(frame) else frame

    results = []
    for equity in (True, False):
        pos, book, entitled = (select(frame, equity) for frame in (positions, orders, ex))
        share_mark = float((pos.position_adjustment * pos.valuation_price).sum()) if len(pos) else 0.
        contribution = _sum(pos, "pnl_contribution_cny")
        commission = _sum(book, "fee_cny")
        tax_assessment = _sum(book, "dividend_tax_cny")
        dividends = _sum(entitled, "cash")
        price = contribution + commission + tax_assessment - dividends - share_mark
        results.append(dict(price=price, share_award_mark=share_mark, fee=commission,
                            slippage=_sum(book, "slippage_cny"), tax_assessed=tax_assessment,
                            entitlement=dividends, contribution=contribution))
    return dict(stock=results[0], etf=results[1])


def _realized_positions(positions, orders):
    """Match FIFO price lots. Share awards enter at their separately credited raw mark."""
    if positions.empty:
        return {"status": "available", "realized": 0., "unrealized": 0.}
    if positions.position_adjustment.lt(0).any():
        return {"status": "unavailable", "reason": "存在负向非现金份额调整，估值贡献保留总额"}
    lots = defaultdict(deque)
    fees_excluded = 0.
    closing = positions.sort_values("trade_date").groupby("ts_code").tail(1).set_index("ts_code")
    offers = orders.loc[orders.fill_quantity.ne(0)].set_index(["trade_date", "ts_code"]).execution_price if len(orders) else {}
    for row in positions.sort_values(["trade_date", "ts_code"]).itertuples(index=False):
        book = lots[row.ts_code]
        if row.position_adjustment:
            book.append((row.position_adjustment, row.valuation_price))
        quantity = row.fill_quantity
        if not quantity:
            continue
        price = offers[row.trade_date, row.ts_code]
        if quantity > 0:
            book.append((quantity, price))
        else:
            remaining = -quantity
            while remaining and book:
                opened, basis = book.popleft()
                take = min(opened, remaining)
                fees_excluded += take * (price - basis)
                remaining -= take
                if opened > take:
                    book.appendleft((opened - take, basis))
            if remaining:
                raise ValueError("FIFO 价差账存在未匹配销量")
    unrealized = 0.
    for code, book in lots.items():
        end = closing.loc[code]
        if sum(quantity for quantity, _ in book) != end.position_after:
            raise ValueError("FIFO 价差账持仓与期末份额不符")
        unrealized += sum(quantity * (end.valuation_price - basis) for quantity, basis in book)
    return {"status": "available", "realized": float(fees_excluded), "unrealized": float(unrealized)}


def income_label(*, net_profit, stock_paid, etf_paid, tax_paid, potential_tax, stock_price, etf_price,
                 receivable, other, etf_proved_stock_income=0., etf_proved_other_income=0.):
    """Only explicitly attributed ETF distributions enter the corporate-dividend lower bound."""
    unknown = etf_paid - etf_proved_stock_income - etf_proved_other_income
    if unknown < -1e-6:
        raise ValueError("已拆分 ETF 来源金额超过账面派现")
    unknown = max(0., unknown)
    base = stock_paid + etf_proved_stock_income - tax_paid - potential_tax
    other_positive = sum(max(v, 0.) for v in (stock_price, etf_price, receivable, other, etf_proved_other_income))
    def fraction(d, o):
        return max(0., d) / (max(0., d) + o) if d > 0. else 0.
    lower, upper = fraction(base, other_positive + unknown), fraction(base + unknown, other_positive)
    if net_profit < 0:
        label = "有收入、总财富亏损" if stock_paid + etf_paid - tax_paid > 0. else "总财富亏损"
    elif net_profit == 0:
        label = "总财富持平"
    elif base > 0. and lower >= .5:
        label = "企业股息主导"
    elif unknown and upper >= .5:
        label = "来源待证"
    elif stock_paid + etf_paid - tax_paid > 0.:
        label = "现金分配型"
    else:
        label = "无正净派现"
    return dict(label=label, corporate_income_lower=base, corporate_income_upper=base+unknown,
                other_positive_lower=other_positive, other_positive_upper=other_positive+unknown,
                fraction_lower=lower, fraction_upper=upper, etf_proved_stock_income=etf_proved_stock_income,
                etf_proved_other_income=etf_proved_other_income, etf_origin_unknown=unknown)


def _period(flow, daily, capital):
    row = _risk(daily.daily_return)
    row.update({c: _sum(flow, c) for c in ("stock_paid", "etf_paid", "tax_paid", "net_cash")})
    row.update(start=_date(daily.index[0]), end=_date(daily.index[-1]),
               net_cash_per_100k=row["net_cash"] * 100_000 / capital,
               period_net_cash_yield=row["net_cash"] / float(daily.nav_cny.mean()),
               end_receivable=float(daily.receivable_cny.iloc[-1]),
               end_potential_tax=float(daily.potential_dividend_tax_cny.iloc[-1]))
    return row


def _periods(flow, daily, capital):
    month_ends = daily.groupby(daily.index.to_period("M")).tail(1).index
    monthly = {str(m): _period(flow.loc[d.index], d, capital)
               for m, d in daily.groupby(daily.index.to_period("M")) if len(d) >= 2}
    annual = {str(y): _period(flow.loc[d.index], d, capital)
              for y, d in daily.groupby(daily.index.year) if len(d) >= 2}
    rolling = {}
    for width in (12, 36):
        result = []
        for last in month_ends:
            after = last - pd.DateOffset(months=width)
            # The last session preceding the account or the start-aligned first month
            # may differ by weekends. A complete month is defined by a calendar month.
            if (after.to_period("M") + 1) < daily.index[0].to_period("M"):
                continue
            d = daily.loc[(daily.index.to_period("M") > after.to_period("M")) & (daily.index <= last)]
            result.append(_period(flow.loc[d.index], d, capital))
        rolling[str(width)] = result
    gross_monthly = (flow.stock_paid + flow.etf_paid).groupby(flow.index.to_period("M")).sum() > 0.
    longest = current = 0
    for paid in gross_monthly:
        current = 0 if paid else current + 1
        longest = max(longest, current)
    last_year, last = daily.index[-1].year, daily.index[-1]
    complete_years = [y for y in annual if int(y) != last_year or last.month == 12]
    changes = [(b, annual[b]["net_cash"] / annual[a]["net_cash"] - 1.)
               for a, b in zip(complete_years, complete_years[1:])
               if int(b) == int(a) + 1 and annual[a]["net_cash"] > 0.]
    last_year_cut = last - pd.DateOffset(years=1)
    previous_slice = flow.loc[(flow.index.year == last_year_cut.year) & (flow.index <= last_year_cut)]
    worst = min(changes, key=lambda pair: pair[1], default=None)
    worst_dip = {"end_year": worst[0], "change": worst[1]} if worst and worst[1] < 0. else None
    return dict(monthly=monthly, continuous_annual=annual, rolling=rolling, paid_months=int(gross_monthly.sum()),
                calendar_months=len(gross_monthly), longest_months_without_distribution=longest,
                worst_full_annual_cash_yoy=worst_dip,
                current_ytd_cash=annual.get(str(last_year), {}).get("net_cash"),
                prior_same_cutoff_cash=_sum(previous_slice, "net_cash") if len(previous_slice) else None,
                prior_same_cutoff=_date(last_year_cut))


def _sector_results(paid, collected, positions, daily, stock_codes, sectors, capital, net_cash):
    if not len(paid):
        return {"status": "unavailable", "reason": "连续账户没有派现"}
    stock = paid[paid.ts_code.isin(stock_codes)].copy()
    if not len(stock):
        return {"status": "unavailable", "reason": "实收全部来自底层行业未拆明的基金"}
    stock["sector"] = stock.apply(lambda r: sectors(r.record_date).get(r.ts_code, "未知"), axis=1)
    grouped = stock.groupby("sector").cash.sum()
    known = grouped.drop("未知", errors="ignore")
    if not len(known):
        return {"status": "unavailable", "reason": "直持派现无可核对的行业分类"}
    top, gross = str(known.idxmax()), float(known.max())
    top_events = set(stock.loc[stock.sector.eq(top), "event_id"])
    related_tax = _sum(collected[collected.event_id.isin(top_events)], "tax_cny") if len(collected) else 0.
    contrib = positions.loc[positions.ts_code.isin(stock_codes), ["trade_date", "ts_code", "pnl_contribution_cny"]]
    within = [sectors(day).get(code, "未知") == top for day, code in
              contrib[["trade_date", "ts_code"]].itertuples(index=False, name=None)]
    cum_excluded = contrib.loc[within].groupby("trade_date").pnl_contribution_cny.sum().reindex(
        daily.index, fill_value=0.).cumsum()
    stripped_nav = daily.nav_cny - cum_excluded
    strip = None
    if stripped_nav.gt(0).all():
        lagged = np.r_[capital, stripped_nav.to_numpy()[:-1]]
        strip = _risk(stripped_nav / lagged - 1)
    return {
        "status": "available", "sector": top, "stock_gross_by_industry": grouped.astype(float).to_dict(),
        "share_of_direct_stock_gross": gross / float(stock.cash.sum()),
        "gross_cash": gross, "tax_paid": related_tax,
        "net_cash_reduction_at_half": .5 * (gross - related_tax),
        "net_cash_after_half_payout": net_cash - .5 * (gross - related_tax),
        "net_cash_after_excluding_known_sector": net_cash - gross + related_tax,
        "excluded_net_wealth_contribution": float(cum_excluded.iloc[-1]),
        "contribution_stripped_risk": strip,
    }


def _audit_examples(paid, ex, collected, stock_codes):
    examples = {}
    if len(paid):
        funds = paid.loc[~paid.ts_code.isin(stock_codes)].sort_values(["trade_date", "event_id"])
        if len(funds):
            fund = funds.loc[funds.ts_code.eq("510880.SH")].tail(1)
            row = (fund if len(fund) else funds.tail(1)).iloc[0]
            examples["etf_payment"] = dict(ts_code=row.ts_code, event_id=row.event_id,
                record_date=_date(row.record_date), payment_date=_date(row.trade_date),
                gross=float(row.cash), source_ref=row.get("source_ref"),
                entitled_quantity=int(row["entitled_quantity"]) if "entitled_quantity" in row else None)
    if len(collected):
        charges = collected.loc[collected.tax_cny.gt(0)].sort_values(["collection_date", "event_id"])
        if len(charges):
            row = charges.iloc[-1]
            evt = ex.loc[ex.event_id.eq(row.event_id)].tail(1)
            notice = evt.iloc[0] if len(evt) else {}
            examples["stock_collection"] = dict(ts_code=row.ts_code, event_id=row.event_id,
                sale_date=_date(row.trade_date), collection_date=_date(row.collection_date),
                tax=float(row.tax_cny), source_ref=notice.get("source_ref"),
                acquired=_date(row.acquired) if "acquired" in row else None,
                quantity=int(row.quantity) if "quantity" in row else None)
    return examples


def explain_account(row, tables, stock_codes, sectors):
    daily = tables["daily_equity"].set_index("trade_date")
    daily.index = pd.DatetimeIndex(daily.index)
    actions, tax = tables["corporate_actions"], tables["tax_ledger"]
    positions, orders = tables["positions"], tables["orders"]
    flow, paid, ex, collected = _cash_flows(actions, tax, daily.index, stock_codes)
    pnl = _pnl_sleeves(positions, orders, ex, stock_codes)
    capital = row["initial_cash"]
    net_profit = float(daily.nav_cny.iloc[-1] - capital)
    cash_parts = {name: _sum(flow, name) for name in flow}
    price = pnl["stock"]["price"] + pnl["etf"]["price"]
    other = pnl["stock"]["share_award_mark"] + pnl["etf"]["share_award_mark"]
    fee = pnl["stock"]["fee"] + pnl["etf"]["fee"]
    paid_tax, unpaid = cash_parts["tax_paid"], row["pending_tax"]
    reconciliation = net_profit - (cash_parts["net_cash"] + row["receivable"] + price + other - fee - unpaid)
    expected = (("net_cash", row["net_cash"]), ("stock_paid", row["stock_gross"]), ("etf_paid", row["etf_gross"]),
                ("tax_paid", row["tax_paid"]), ("receivable_change", row["receivable"]))
    if abs(reconciliation) > .01 or any(abs(cash_parts[field] - value) > .01 for field, value in expected):
        raise ValueError("现金流与财富归因无法在分级精度内对账")
    if abs(paid_tax + unpaid - _sum(tax, "tax_cny")) > .01:
        raise ValueError("支付加期末应扣无法与已评税账对账")
    realized = _realized_positions(positions, orders)
    if realized["status"] == "available" and abs(price - realized["realized"] - realized["unrealized"]) > .01:
        raise ValueError("已实现和未实现价差未对平")
    periods = _periods(flow, daily, capital)
    for year, annual in periods["continuous_annual"].items():
        def in_year(table):
            return table.loc[pd.to_datetime(table.trade_date).dt.year.eq(int(year))] if len(table) else table

        year_pnl = _pnl_sleeves(in_year(positions), in_year(orders), in_year(ex), stock_codes)
        annual["income"] = income_label(
            net_profit=sum(p["contribution"] for p in year_pnl.values()),
            stock_paid=annual["stock_paid"], etf_paid=annual["etf_paid"], tax_paid=annual["tax_paid"],
            potential_tax=annual["end_potential_tax"], stock_price=year_pnl["stock"]["price"],
            etf_price=year_pnl["etf"]["price"], receivable=_sum(flow.loc[flow.index.year == int(year)], "receivable_change"),
            other=sum(p["share_award_mark"] for p in year_pnl.values()))
    industry = _sector_results(paid, collected, positions, daily, stock_codes, sectors, capital, cash_parts["net_cash"])
    fills = orders.loc[orders.fill_quantity.ne(0)] if len(orders) else orders
    failed_orders = int((orders.fill_quantity.eq(0) & orders.requested_quantity.notna() &
                         orders.requested_quantity.ne(0)).sum()) if len(orders) else 0
    cash_by_security = paid.groupby("ts_code").cash.sum().sort_values(ascending=False).astype(float).to_dict() if len(paid) else {}
    label = income_label(net_profit=net_profit, stock_paid=cash_parts["stock_paid"],
                         etf_paid=cash_parts["etf_paid"], tax_paid=paid_tax, potential_tax=row["potential_tax"],
                         stock_price=pnl["stock"]["price"], etf_price=pnl["etf"]["price"],
                         receivable=row["receivable"], other=other)
    return dict(**cash_parts, net_profit=net_profit, reconciliation_error=float(reconciliation), price_by_sleeve=pnl,
                realized_price=realized, fee=fee, pending_tax=unpaid,
                hold_count=int(positions.loc[positions.position_after.gt(0), "ts_code"].nunique()),
                filled_orders=len(fills), failed_orders=failed_orders, income=label, industry=industry,
                cash_by_security=cash_by_security, audit_examples=_audit_examples(paid, ex, collected, stock_codes),
                **periods)


def _benchmarks(root, cohorts):
    path = root / "references.json"
    raw = _read_json(path) if path.is_file() else {}
    results = {}
    for cohort, dates in cohorts.items():
        detail = raw.get(cohort, {})
        items = {row["id"]: row for row in detail.get("items", [])}
        rows = {}
        for entry in CATALOG:
            identifier = entry["id"]
            row = items.get(identifier)
            if row is None:
                rows[identifier] = {**entry, "status": "missing", "reason": "未交付同日历参考序列"}
            elif (row["window"] != {"start": _date(dates[0]), "end": _date(dates[-1])}
                  or row["sessions"] != len(dates)):
                rows[identifier] = {**entry, "status": "unavailable", "reason": "参考日历与账户比较期不符"}
            else:
                rows[identifier] = {**row}
                if row.get("metrics"):
                    rows[identifier]["metrics"] = {**row["metrics"], "max_drawdown": abs(row["metrics"]["max_drawdown"])}
        results[cohort] = {"items": rows, "method": detail.get("method"), "source": detail.get("source")}
    return results, digest(path) if path.is_file() else None


def _coverage(path):
    if not path.is_file():
        return {"status": "missing"}
    frame = pd.read_parquet(path)
    if frame.empty:
        return {"status": "missing", "reason": "未提供月末来源覆盖"}
    return {"status": "available", "formations": len(frame), "first": _date(frame.day.iloc[0]),
            "last": _date(frame.day.iloc[-1]), "sha256": digest(path),
            "counts": {name: {"min": int(frame[name].min()), "max": int(frame[name].max())}
                       for name in frame.select_dtypes(include="number")}}


def _issuer_evidence(root):
    path = root / "protocol" / "issuer-etf" / "manifest.json"
    if not path.is_file():
        return None
    manifest = _read_json(path)
    return {"sha256": digest(path), "location": "protocol/issuer-etf/manifest.json",
            "registry_sha256": manifest["registry_sha256"], "counts": manifest["counts"]}


def build_report(root, release, *, signed=None):
    root = Path(root)
    if not re.fullmatch(r"[0-9a-f]{64}", release):
        raise ValueError("账户发行须用完整 SHA-256")
    accounts = root / "accounts" / release
    if signed is None and (root / "final-audit/current-service.json").is_file():
        from .dividend_service_results import current_report
        return current_report(root, release)
    release_doc = _read_json(accounts / "release.json") if signed is None else signed.release
    if canonical_hash(release_doc) != release:
        raise ValueError("发行描述与指定回执身份不符")
    raw, prepared = root / "input", root / "prepared"
    manifest = prepared / "manifest.json"
    if release_doc["sources"].get("packet") != digest(manifest):
        raise ValueError("分红账户与所给冻结输入不符")
    packet = _read_json(manifest)

    def check_input(path):
        name = path.relative_to(root).as_posix()
        expected = packet["files"].get(name)
        if expected is None or digest(path) != expected:
            raise ValueError("报告输入文件与冻结包不符 " + name)

    coverage_path, calendar_path, industry_path = (
        prepared / "coverage.parquet", raw / "calendar.parquet", raw / "industry.parquet")
    for path in (coverage_path, calendar_path, industry_path):
        check_input(path)
    all_days = pd.DatetimeIndex(pd.to_datetime(pd.read_parquet(calendar_path).cal_date))
    all_days = all_days[(all_days.year >= 2020) & (all_days <= pd.Timestamp(packet["cutoff"]))]
    if not all_days.is_monotonic_increasing or not all_days.is_unique or _date(all_days[-1]) != packet["cutoff"]:
        raise ValueError("冻结日历不全")
    cohorts = {c: all_days if c == "continuous" else all_days[all_days.year == int(c)] for c in COHORTS}
    if any(len(dates) < 2 for dates in cohorts.values()):
        raise ValueError("一个或多个冻结周期缺少有效日历")
    stock_codes = set(packet["stocks"])
    raw_industry = pd.read_parquet(industry_path)
    raw_industry = raw_industry.loc[raw_industry.ts_code.isin(stock_codes)]
    sector_cache = {}

    def sectors(day):
        date = pd.Timestamp(day).strftime("%Y%m%d")
        if date not in sector_cache:
            sector_cache[date] = sector_at(raw_industry, date)
        return sector_cache[date]

    grids, explanations, counts = {}, {}, Counter()
    for role in ROLES:
        variants = grids[role] = {}
        for scenario in SCENARIOS:
            windows = variants[scenario] = {}
            capital = 500_000. if scenario == "capital_500k" else float(release_doc["initial_cash"])
            for cohort in COHORTS:
                row, tables = read_account(accounts / role / scenario / cohort, release=release, role=role,
                                           scenario=scenario, cohort=cohort, sessions=cohorts[cohort],
                                           capital=capital, details=scenario == "normal" and cohort == "continuous", signed=signed)
                if tables is not None:
                    try:
                        explanations[role] = explain_account(row, tables, stock_codes, sectors)
                    except (ValueError, KeyError) as exc:
                        identity = {k: row[k] for k in ("release", "role", "scenario", "cohort",
                                                        "receipt_sha256", "machine_seconds", "audit")}
                        row = _issue(identity, "invalid", "归因核对失败 " + str(exc))
                windows[cohort] = row
                counts[row["status"]] += 1

    comparisons = {}
    for role in PRIMARY:
        refs = tuple(dict.fromkeys(("base", *CONTROLS.get(role, ()))))
        comparisons[role] = {ref: {
            scenario: {cohort: compare(grids[role][scenario][cohort], grids[ref][scenario][cohort])
                       for cohort in COHORTS}
            for scenario in SCENARIOS} for ref in refs if ref != role}
    references, references_sha = _benchmarks(root, cohorts)
    timing = accounts / "timing.json"
    timing_doc = _read_json(timing) if signed is None and timing.is_file() else None
    if timing_doc is not None and timing_doc["release"] != release:
        raise ValueError("计时回执发行不符")
    machine = [row["machine_seconds"] for role in grids.values() for scenario in role.values()
               for row in scenario.values() if row.get("machine_seconds") is not None]
    return {
        "schema": "a_share_dividend_income_engineering_report_v1" if signed is None else "dividend_signed_report_v1",
        **({"service": signed.release} if signed is not None else {}),
        "release": release, "environment": "engineering_diagnostic" if signed is None else "engineering", "source_manifest_sha256": digest(manifest),
        "references_sha256": references_sha, "comparisons": comparisons, "accounts": grids, "explanations": explanations,
        "issuer_evidence": _issuer_evidence(root), "report_code_sha256": digest(Path(__file__)),
        "expected_accounts": len(ROLES) * len(SCENARIOS) * len(COHORTS), "statuses": dict(counts),
        "cohorts": {c: {"start": _date(d[0]), "end": _date(d[-1]), "sessions": len(d)} for c, d in cohorts.items()},
        "references": references, "coverage": _coverage(coverage_path), "timing": timing_doc,
        "machine_seconds_sum": sum(machine) if machine else None,
        "receipt_count_with_time": len(machine),
    }


def _table(columns, rows):
    def format_row(row):
        return "| " + " | ".join(str(value).replace("|", r"\|").replace("\n", " ") for value in row) + " |"

    return "\n".join([format_row(columns), format_row(["---"] * len(columns)), *(format_row(row) for row in rows)])


def _number(value, *, places=2, suffix="", scale=1.):
    return "—" if value is None else f"{value * scale:,.{places}f}{suffix}"


def _percent(value):
    return _number(value, suffix="%", scale=100.)


def _money(value):
    return _number(value)


def _risk_cells(row):
    return [_percent(row.get(key)) for key in ("total_return", "annual_return", "max_drawdown", "annual_volatility")
            ] + [_number(row.get("sharpe"))]


def _account_row(label, row, detail):
    return [label, _status(row), *_risk_cells(row), _money(row.get("net_cash")), _money(row.get("net_cash_per_100k")),
            _money(row.get("potential_tax")), _number(detail.get("annual_return_gap_pp")),
            _number(detail.get("max_drawdown_gap_pp"))]


def _reference_rows(data, cohort):
    return [
        [f"{row['name']}（{row['code']}）", "复权参考" if row["status"] == "available" else row.get("reason", "参考缺失"),
         *_risk_cells(row.get("metrics") or {}), "—", "—", "—", "—", "—"]
        for row in data["references"][cohort]["items"].values()
    ]


def _mechanism_lines(role, data):
    accounts, compares, explanation = data["accounts"], data["comparisons"], data["explanations"]
    row = accounts[role]["normal"]["continuous"]
    lines = [f"### {LABELS[role]}", ""]
    if not _available(row):
        lines.extend([f"连续格为{_status(row)}。{row.get('reason', '')}", ""])
    else:
        x = explanation[role]
        dates = x["continuous_annual"]
        complete = {k: v for k, v in dates.items() if k != "2026" or v["end"].endswith("12-31")}
        worst = min(complete, key=lambda k: complete[k]["total_return"], default=None)
        main = (f"持有 {x['hold_count']} 只，成交 {x['filled_orders']} 笔，未成交数量请求 {x['failed_orders']} 笔。"
                f"日均现金占净值 {_percent(row['average_cash_weight'])}，平均投资暴露 {_percent(row['funding_exposure'])}，"
                f"成交额／日均净值 {_number(row['turnover'])} 倍。")
        if worst:
            main += f"连续账户最差完整年为 {worst} 年，区间收益 {_percent(complete[worst]['total_return'])}。"
        lines += [main, ""]
    detail_rows = []
    for control in ("base", *CONTROLS[role]):
        gap = compares[role][control]["normal"]["continuous"]
        detail_rows.append([LABELS[control], STATUS[gap["control_status"]],
                            _number(gap.get("total_return_gap_pp")), _number(gap.get("max_drawdown_gap_pp")),
                            _money(gap.get("net_cash_gap")), _money(gap.get("tax_paid_gap")),
                            _number(gap.get("turnover_gap")), "同窗" if gap["status"] == "available" else gap["reason"]])
    lines += [_table(["对照", "对照账户证据", "累计收益差 pp", "回撤差 pp", "净分红差 元",
                      "已扣税差 元", "换手差", "配对范围"], detail_rows), ""]
    primary_control = CONTROLS[role][0]
    mechanism = compares[role][primary_control]["normal"]["continuous"]
    if _available(row) and mechanism["status"] != "available":
        lines += [f"候选账本已通过核对。{LABELS[primary_control]}连续格为"
                  f"{STATUS[mechanism['control_status']]}，机制增量待该对照完成后判断。", ""]

    key_notes = {
        "DIV01": "行业上限 TTM 用于检验稳定派息筛选，去银行格用于检验对银行暴露的依赖。",
        "DIV02": "同行业席位对照控制配置席位。实际成交、现金闲置及投资暴露可能不同，差值仍含配置变化。",
        "DIV03": "立即换股 TTM 对照用于比较税、费用、换手和实际价差变化。保留持仓期间的价差与其他仓位变化共同进入净财富。",
        "DIV04": "派现 ETF 等权对照用于检验选基规则。历史管理费可见时点待证，费用并列时按代码排序。场内净值路径已含基金运作成本，底层股息与其他分配来源仍待拆明。",
        "DIV05": "固定 50/50 对照使用相同两组排序。基金持仓披露缺口影响穿透上限，行业压力仅能归属已核对的直持收入。",
    }
    lines.append(key_notes[role])
    if _available(row):
        base = compares[role]["base"]["normal"]["continuous"]
        if base["status"] == "available":
            label = ("三项有明确改善" if base["cash_wealth_risk_improvement"] else
                     "三项联合比较未达到明确改善条件")
            lines.append(f"与被动 Base 比较，{label}。")
        control = CONTROLS[role][0]
        xp = explanation
        if control in xp:
            control_delta = xp[role]["fee"] - xp[control]["fee"]
            price_delta = sum(xp[role]["price_by_sleeve"][s]["price"] - xp[control]["price_by_sleeve"][s]["price"]
                              for s in ("stock", "etf"))
            other = accounts[control]["normal"]["continuous"]
            exposure_delta = 100. * (row["funding_exposure"] - other["funding_exposure"])
            lines += [f"相对 {LABELS[control]}，交易费用相差 {_money(control_delta)} 元，"
                      f"执行价口径价差损益相差 {_money(price_delta)} 元，平均投资暴露相差 {_number(exposure_delta)} 个百分点。"]
            if role in ("DIV01", "DIV04"):
                months = xp[role]["paid_months"] - xp[control]["paid_months"]
                gaps = (xp[role]["longest_months_without_distribution"]
                        - xp[control]["longest_months_without_distribution"])
                lines += [f"有派现月份相差 {months:+d} 月，最长断派相差 {gaps:+d} 月。"]
            if role == "DIV05":
                a, b = xp[role]["industry"], xp[control]["industry"]
                if a["status"] == b["status"] == "available":
                    lines += [f"两组各自已知最大派息行业减半时，候选少收 "
                              f"{_money(a['net_cash_reduction_at_half'])} 元，对照少收 "
                              f"{_money(b['net_cash_reduction_at_half'])} 元。"]
    return [*lines, ""]


def markdown(data):
    accounts, comparisons, explanations = data["accounts"], data["comparisons"], data["explanations"]
    date = data["cohorts"]["continuous"]
    status_text = "、".join(f"{STATUS[name]} {count} 格" for name, count in data["statuses"].items())
    rows = []
    for role in PRIMARY:
        row = accounts[role]["normal"]["continuous"]
        compare_base = comparisons[role].get("base", {}).get("normal", {}).get("continuous", {})
        detail = explanations.get(role, {})
        full_year_cash = [r["net_cash"] for y, r in detail.get("continuous_annual", {}).items()
                          if y != "2026" or r["end"].endswith("12-31")]
        annual_mean = sum(full_year_cash) / len(full_year_cash) if full_year_cash else None
        half_payout = detail.get("industry", {}).get("net_cash_reduction_at_half")
        rows.append([*_account_row(LABELS[role], row, compare_base), _money(annual_mean), _money(half_payout)])
    rows += [[*ref, "—", "—"] for ref in _reference_rows(data, "continuous")]
    risk_cols = ["证据", "累计净收益", "税后年化", "最大回撤", "年化波动", "Sharpe"]
    cash_cols = ["每 10 万元净分红 元", "期末潜在补税 元", "年化差 pp", "回撤差 pp"]
    main_cols = ["身份", *risk_cols, "100万元累计净分红（元）", *cash_cols]
    service = data.get("service")
    source = (f"服务运行 `{service['run_id']}`。已验签并从归档原账复算。"
              if service else "以下已核账结果是历史工程诊断。正式研究准入与实盘判断待独立签发。")
    lines = [
        "# A 股现金分红首轮独立回测结果" if service else "# A 股现金分红首轮工程结果", "",
        f"连续账户覆盖 {date['start']} 至 {date['end']}，{date['sessions']} 个交易日。主账户本金 100 万元。"
        f"本次回读 {data['expected_accounts']} 个预定账户格，{status_text}。"
        + source, "",
        _table([*main_cols, "100万元完整年平均净分红（元）", "最大行业减半少收（元）"], rows), "",
        "净收益采用未复权账户净值。日收益按 252 个交易日复利年化，日收益样本标准差按 252 个交易日年化，"
        "Sharpe 按零无风险利率计算。最大回撤用正值表示跌幅；差值为候选减 510880 被动 Base，"
        "回撤差为负表示改善。主账户分红按 100 万元本金列实际金额，完整年从连续账户逐年金额取均值。"
        "最大行业减半少收和期末补税为完整账户金额。每 10 万元净分红以初始本金折算。"
        "波动为零时 Sharpe 无定义。市场参考采用人民币复权收盘价，首日收盘归一化，"
        "持有估值不计投资者费用及整手限制。", "",
        "## 七个独立自然年账户", "",
    ]
    for cohort in COHORTS[1:]:
        date = data["cohorts"][cohort]
        lines += [f"### {cohort} 年 · {date['start']} 至 {date['end']}", ""]
        year_rows = []
        for role in PRIMARY:
            row = accounts[role]["normal"][cohort]
            comp = comparisons[role].get("base", {}).get("normal", {}).get(cohort, {})
            delta = comp.get("total_return_gap_pp")
            winner = "—" if delta is None else ("胜" if delta > 1e-8 else "负" if delta < -1e-8 else "平")
            year_rows.append([LABELS[role], _status(row), *_risk_cells(row), _money(row.get("net_cash")), winner])
        for ref in data["references"][cohort]["items"].values():
            year_rows.append([ref["name"], "复权参考" if ref["status"] == "available" else ref.get("reason", "参考缺失"),
                              *_risk_cells(ref.get("metrics") or {}), "—", "—"])
        lines += [_table(["身份", "证据", "累计净收益", "年化", "最大回撤", "年化波动", "Sharpe",
                          "净分红 元", "累计收益对 Base"], year_rows), ""]
    lines += ["## 连续账本的现金与财富分解", ""]
    cash_rows = []
    risk_rows = []
    annual_cash_rows = []
    for role in PRIMARY:
        if role not in explanations:
            continue
        x, row = explanations[role], accounts[role]["normal"]["continuous"]
        inc, pnl = x["income"], x["price_by_sleeve"]
        cash_rows.append([LABELS[role], _money(x["stock_paid"]), _money(x["etf_paid"]), _money(x["tax_paid"]),
                          _money(x["pending_tax"]), _money(row["receivable"]), _money(pnl["stock"]["price"]),
                          _money(pnl["etf"]["price"]),
                          _money(pnl["stock"]["share_award_mark"] + pnl["etf"]["share_award_mark"]),
                          _money(x["fee"]), _money(x["net_profit"])])
        annual_cash = [x["continuous_annual"].get(y) for y in COHORTS[1:]]
        annual_cash_rows.append([LABELS[role], *(
            f"{_money(period['net_cash'])} / {period['income']['label']}" if period else "—"
            for period in annual_cash), _money(x["prior_same_cutoff_cash"])])
        i = x["industry"]
        stripped = i.get("contribution_stripped_risk") or {}
        dip = x["worst_full_annual_cash_yoy"]
        risk_rows.append([LABELS[role], inc["label"], f"{_percent(inc['fraction_lower'])}–{_percent(inc['fraction_upper'])}",
                          f"{x['paid_months']}/{x['calendar_months']}", x["longest_months_without_distribution"],
                          "—" if not dip else f"{dip['end_year']} 年 {_percent(dip['change'])}",
                          i.get("sector", i.get("reason", "—")), _money(i.get("net_cash_reduction_at_half")),
                          _percent(stripped.get("total_return")), _percent(stripped.get("max_drawdown"))])
    lines += [_table(["身份", "股票实收", "ETF 实收", "已扣税", "应扣未缴", "待收", "股票价差",
                      "ETF 价差", "非现金份额", "交易费", "净财富变动"], cash_rows), "",
              "金额均为元。价差用实际成交价，已包含滑点。扣除已计入分红净额的税后，财富对账另外扣期末应扣未缴和交易费用。"
              "已实现与未实现价差、12/36 月滚动窗口、逐月实收及连续账户逐年拆解可在数据文件按身份查阅。", "",
              _table(["身份", "股息标签", "企业股息正贡献占比", "有派现月", "最长断派月", "完整年最大收入降幅",
                      "直持最大派息行业", "减派 50% 少收 元", "剔除该行业贡献累计收益", "剔除后回撤"], risk_rows), "",
              "ETF 底层分红归因全额列未拆明；区间下界以可确认企业派息计算，上界把来源待证金额视作企业股息。"
              "剔除行业按账面贡献诊断，同一持仓路径下去掉该行业每日损益；减派只减少已核实直持行业已派现金及相关已扣税。"
              "行业压力没有假设市场价格变化。剔除行业后的股息标签缺少按标的划分的期末潜在税。", "",
              "### 连续账户逐年净分红与标签", "",
              _table(["身份", *COHORTS[1:-1], "2026 年内", "上年同截点 元"], annual_cash_rows), "",
              "表内金额均为元。2026 年按年内截至日列值，仅与上年同截点比较现金流。", "",
              "## 高成本、延迟和本金敏感性", ""]
    sensitivity = []
    scenarios = {"high_cost": "滑点与可变佣金加倍", "delayed": "延迟一交易日", "capital_500k": "50 万元独立起账"}
    for role in PRIMARY:
        for scenario, label in scenarios.items():
            row = accounts[role][scenario]["continuous"]
            gap = comparisons[role].get("base", {}).get(scenario, {}).get("continuous", {})
            sensitivity.append([LABELS[role], label, *_account_row("", row, gap)[1:]])
    lines += [_table(["身份", "情景", *risk_cols, "实际账户净分红（元）", *cash_cols], sensitivity), "",
              "各情景逐年度记录与机制对照留在数据文件。", "", "## 五个机制的经济复盘", ""]
    scope_rows = []
    for role, controls in CONTROLS.items():
        matrix = accounts[role]["normal"]
        implementation = sum(_available(matrix[c]) for c in COHORTS)
        passive = sum(comparisons[role]["base"]["normal"][c]["status"] == "available" for c in COHORTS)
        for control in controls:
            pairs = comparisons[role][control]["normal"]
            matched = sum(pairs[c]["status"] == "available" for c in COHORTS)
            missing = "、".join(f"{'连续' if c == 'continuous' else c}（{pairs[c]['reason']}）"
                               for c in COHORTS if pairs[c]["status"] != "available")
            scope_rows.append([LABELS[role], LABELS[control], f"{implementation}/{len(COHORTS)}",
                               f"{passive}/{len(COHORTS)}", f"{matched}/{len(COHORTS)}", missing or "—"])
    lines += [_table(["候选", "机制对照", "候选核账", "与被动 Base 可配对", "与机制对照可配对",
                      "机制对照待核周期"], scope_rows), "",
              "分母为连续和七个独立年度的普通成本格。候选可列自身历史指标，机制判断还需要对应对照具备可核实账本。", ""]
    for role in MECHANISMS:
        lines.extend(_mechanism_lines(role, data))
    coverage = data["coverage"]
    lines += ["## 股息账本核对样例", ""]
    examples = {name: next((d["audit_examples"][name] for d in explanations.values()
                            if name in d["audit_examples"]), None)
                for name in ("etf_payment", "stock_collection")}
    fund, tax = examples["etf_payment"], examples["stock_collection"]
    if fund:
        lines += [f"ETF {fund['ts_code']} 于 {fund['record_date']} 登记，{fund['payment_date']} 实收 "
                  f"{_money(fund['gross'])} 元，事件 `{fund['event_id']}`。 "
                  + (f"[公告]({fund['source_ref']})" if str(fund["source_ref"]).startswith("https://") else ""), ""]
    if tax:
        lines += [f"A 股 {tax['ts_code']} 于 {tax['sale_date']} 转让，{tax['collection_date']} 现金补扣 "
                  f"{_money(tax['tax'])} 元，关联事件 `{tax['event_id']}`。", ""]
    if not fund and not tax:
        lines += ["可核账的连续账户未交付这两类明细。", ""]
    lines += ["## 证据范围", "",
              f"工程发行 `{data['release']}`。冻结输入清单摘要 `{data['source_manifest_sha256']}`。",
              f"同窗市场参考文件摘要 `{data['references_sha256']}`。" if data["references_sha256"] else "同窗市场参考文件待交付。",
              (f"服务构建 `{service['build_sha256']}`，签名账表清单 `{service['artifact_sha256']}`。"
               if service else f"账户阶段累计秒数 {_number(data['machine_seconds_sum'])}，有计时回执 {data['receipt_count_with_time']} 格。"), ""]
    issuer = data["issuer_evidence"]
    if issuer:
        lines += [f"ETF 公告原件清单位于 NAS 研究协议目录 `{issuer['location']}`，"
                  f"摘要 `{issuer['sha256']}`，已回读登记原件 "
                  f"{issuer['counts']['originals'].get('verified', 0)} 份。", ""]
    if coverage["status"] == "available":
        lines += [f"月末形成观测 {coverage['formations']} 个，从 {coverage['first']} 至 {coverage['last']}。", "",
                  _table(["覆盖项", "最少", "最多"], ([k, v["min"], v["max"]] for k, v in coverage["counts"].items())), ""]
    lines += ["账表覆盖、费用、股息以及失败原因均按冻结回执入表。逐格状态、回执摘要、受影响事件、"
              "同窗比较和金额对账见 [results.json](results.json)。", ""]
    excluded = {(role, scenario, cohort): cell for role, variants in accounts.items()
                for scenario, periods in variants.items() for cohort, cell in periods.items() if not _available(cell)}
    if excluded:
        by_role = Counter((role, cell["status"]) for (role, _scenario, _cohort), cell in excluded.items())
        lines += [_table(["身份", "待核状态", "格数"], ([LABELS[r], STATUS[s], n] for (r, s), n in by_role.items())), ""]
        for role in ROLES:
            cell = accounts[role]["normal"]["continuous"]
            if not _available(cell):
                held = cell.get("held_issues") or []
                example = "。".join(f"{item['ts_code']} {item['error']}" for item in held[:2])
                reason = example or cell.get("reason", "")
                kind = "候选" if role in MECHANISMS else "对照"
                lines.append(f"- {kind} {LABELS[role]}连续格 {_status(cell)}。{reason}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("release")
    parser.add_argument("report_dir", type=Path)
    args = parser.parse_args()
    data = build_report(args.root, args.release)
    args.report_dir.mkdir(parents=True, exist_ok=True)
    for name, content in (("results.json", json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"),
                          ("results.md", markdown(data))):
        path = args.report_dir / name
        pending = path.with_suffix(".pending")
        pending.write_text(content, encoding="utf-8", newline="\n")
        pending.replace(path)


if __name__ == "__main__":
    main()
