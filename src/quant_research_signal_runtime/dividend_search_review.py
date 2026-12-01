"""Compare independently signed dividend accounts against the frozen 510880 research Base."""
from __future__ import annotations

import argparse
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.core.audit import audit_cash_account
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.markets.trading_units import BOARD
from quant_research_backtest_service.dividend_first_round import COHORTS, SCENARIOS, TABLES
from quant_research_backtest_service.parquet_ledger import read_ledger
from quant_research_backtest_service.protocol import parse_json, plan_filename, require, verify_attestation
from .dividend_service_results import current_signed
from .dividend_features import sector_at


FULL_YEARS = tuple(map(str, range(2020, 2026)))
PAY_PHASES = ("pay_close", "weekend_pay_open")


def _difference(candidate, base, field):
    # Compare decimal representations of the full reported precision. No presentation rounding.
    return Decimal(str(candidate[field])) - Decimal(str(base[field]))


def evaluate(candidate, base):
    """Apply the agreed thresholds to verified metrics keyed by (scenario, cohort)."""
    checks = {}
    for scenario in ("normal", "high_cost", "delayed"):
        c, b = (books[scenario, "continuous"] for books in (candidate, base))
        normal = scenario == "normal"
        valid = c["status"] == b["status"] == "verified"
        annual = Decimal(".02" if normal else ".005")
        drawdown = Decimal(".03" if normal else "0")
        cash = Decimal("1.10" if normal else "1")
        checks[scenario] = {
            "net_annual_return": _difference(c, b, "annual_return") >= annual if valid else None,
            "maximum_drawdown": _difference(b, c, "max_drawdown") >= drawdown if valid else None,
            "net_cash_dividends": Decimal(str(c["net_cash"])) >= Decimal(str(b["net_cash"])) * cash if valid else None,
        }
        if normal:
            checks[scenario]["annual_volatility"] = c["annual_volatility"] <= b["annual_volatility"] if valid else None
            defined = valid and c["sharpe"] is not None and b["sharpe"] is not None
            checks[scenario]["sharpe"] = c["sharpe"] >= b["sharpe"] if defined else None

    gaps = {}
    for year in FULL_YEARS:
        c, b = (books["normal", year] for books in (candidate, base))
        if c["status"] == b["status"] == "verified":
            gaps[year] = _difference(c, b, "total_return")
    complete = len(gaps) == len(FULL_YEARS)
    wins = sum(value > 0 for value in gaps.values())
    remaining = (sum(gaps.values()) - max(gaps.values())) / 5 if complete else None
    checks["full_years"] = {"at_least_four_wins": wins >= 4 if complete else None,
                            "positive_mean_excluding_best": remaining > 0 if complete else None}
    failures = [f"{s}.{k}" for s, tests in checks.items() for k, v in tests.items() if v is False]
    unavailable = [f"{s}.{k}" for s, tests in checks.items() for k, v in tests.items() if v is None]
    return {"historical_gate_passed": not failures and not unavailable, "checks": checks,
            "failed": failures, "unavailable": unavailable, "year_return_wins": wins,
            "available_full_years": len(gaps), "annual_total_return_gaps": {k: float(v) for k, v in gaps.items()},
            "mean_excluding_best_year": float(remaining) if complete else None}


def _check_series(observed, expected, name, tolerance=.005):
    a, b = np.asarray(observed, dtype=float), np.asarray(expected, dtype=float)
    require(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
            and np.allclose(a, b, atol=tolerance, rtol=0), "dividend_review_mismatch_" + name)


def recalculate(tables, initial, signed, calendar):
    daily = tables["daily_equity"]
    days = pd.DatetimeIndex(daily.trade_date)
    require(days.equals(calendar), "dividend_review_calendar_differs")
    audit_cash_account(tables, initial_cash=initial, execution_units=BOARD)
    _check_series(daily.withdrawal_cny, np.zeros(len(days)), "external_withdrawals", 0)
    _check_series(tables["accounting"].external_cashflow, np.zeros(len(days)), "external_cashflow", 0)
    actions, orders, tax = (tables[name] for name in ("corporate_actions", "orders", "tax_ledger"))
    paid = actions.loc[actions.phase.isin(PAY_PHASES)] if len(actions) else actions
    require(not len(paid) or not paid.distribution_type.eq("fund_vendor_schedule").any(), "unverified_fund_payment")
    cash = pd.Series(0., index=days)
    if len(paid):
        cash += paid.groupby("trade_date").cash.sum().reindex(days, fill_value=0)
    gross = float(cash.sum())
    fund = float(paid.loc[paid.distribution_type.str.startswith("fund"), "cash"].sum()) if len(paid) else 0.
    collected = tax.loc[tax.collection_date.notna()]
    if len(collected):
        cash -= collected.groupby("collection_date").tax_cny.sum().reindex(days, fill_value=0)
    if len(orders):
        spend = (orders.fill_quantity * orders.execution_price).fillna(0.) + orders.fee_cny
        cash -= spend.groupby(orders.trade_date).sum().reindex(days, fill_value=0)
    _check_series(initial + cash.cumsum(), daily.cash_cny, "settled_cash")
    nav = daily.nav_cny.to_numpy()
    actual = metrics(pd.Series(nav / np.r_[initial, nav[:-1]] - 1))
    tax_paid = float(collected.tax_cny.sum())
    actual.update(initial_cash=initial, net_cash=gross-tax_paid, stock_gross=gross-fund, etf_gross=fund,
                  tax_paid=tax_paid, potential_tax=float(daily.potential_dividend_tax_cny.iloc[-1]),
                  turnover=float(daily.traded_cny.sum()/daily.nav_cny.mean()),
                  funding_exposure=float(daily.exposure.mean()), start=str(days[0].date()), end=str(days[-1].date()))
    for key, value in actual.items():
        if value is None or isinstance(value, str):
            require(signed[key] == value, "dividend_review_mismatch_" + key)
        else:
            tolerance = 1e-6 if key in ("net_cash", "stock_gross", "etf_gross", "tax_paid", "potential_tax") else 1e-10
            _check_series(signed[key], value, key, tolerance)
    actual.update(status="verified", max_drawdown=abs(actual["max_drawdown"]), ending_nav=float(nav[-1]),
                  pending_tax=float(daily.dividend_tax_payable_cny.iloc[-1]), receivable=float(daily.receivable_cny.iloc[-1]),
                  fees=float(orders.fee_cny.sum()) if len(orders) else 0.,
                  slippage=float(orders.slippage_cny.sum()) if len(orders) else 0.)
    return actual


def signed_evidence(store, envelope, release_sha, trial, definition_sha, run):
    with ZipFile(store.resolve(release_sha)) as bundle:
        release = parse_json(bundle.read("release-manifest.json"))
        plan = parse_json(bundle.read("plans/" + plan_filename(trial, definition_sha)))
    require(plan["runner"] == "dividend_search" and plan["lane"] == "a_share_dividend_income"
            and plan["trial_id"] == trial and plan["definition_sha256"] == definition_sha,
            "dividend_review_plan_differs")
    execution = plan["execution"]
    for name in ("definition_ref", "freeze_ref"):
        ref = execution[name]
        require(store.resolve(ref["sha256"]).stat().st_size == ref["bytes"], "dividend_review_source_differs")
    require(execution["definition_ref"]["sha256"] == definition_sha, "dividend_review_definition_differs")
    definition = parse_json(store.object_path(definition_sha).read_bytes())
    require(definition["freeze_sha256"] == execution["freeze_ref"]["sha256"]
            and definition["study_id"] == plan["task_id"], "dividend_review_freeze_differs")
    roles = [*definition["candidates"], "base", *definition["controls"]]
    require(len(set(roles)) == len(roles), "dividend_review_duplicate_role")
    accounts = [dict(role=r, scenario=s, cohort=c) for r, s, c in product(roles, SCENARIOS, COHORTS)]
    require(plan["accounts"] == accounts and plan["build_sha256"] == release["build_sha256"]
            and release["environment"] == "engineering", "dividend_review_scope_differs")
    manifest = verify_attestation(
        envelope, {release["key_id"]: release["public_key_hex"]}, environment="engineering",
        trial_id=trial, definition_sha256=definition_sha, task_id=plan["task_id"], lane=plan["lane"],
        plan_revision=plan["plan_revision"], expected_accounts=accounts, build_sha256=release["build_sha256"],
        audit_version="dividend_search_account_v1", run_id=run, plan_sha256=canonical_hash(plan),
        resolve_many=store.resolve_many, resolve_expected=lambda sizes: store.resolve_many(sizes, expected_sizes=sizes))
    return manifest, definition


def _account_key(row):
    return row["role"], row["scenario"], row["cohort"]


def read_signed_table(path, expected_sha):
    return read_ledger(path, expected_sha=expected_sha)[0]


def attribution_sources(root, packet_sha):
    raw = (root / "prepared/manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == packet_sha, "dividend_review_attribution_packet_differs")
    packet = parse_json(raw)
    stocks = set(packet["stocks"])
    name = "input/industry.parquet"
    raw = (root / name).read_bytes()
    expected = packet["files"][name]
    require(sha256(raw).hexdigest() == expected, "dividend_review_industry_differs")
    industry = pd.read_parquet(BytesIO(raw))
    industry = industry.loc[industry.ts_code.isin(stocks)]

    @lru_cache(maxsize=None)
    def sectors(day):
        return sector_at(industry, pd.Timestamp(day).strftime("%Y%m%d"))

    return stocks, sectors, {"packet_sha256": packet_sha, "industry_sha256": expected}


def review(envelope, release_sha, trial, definition_sha, run, original, source_root):
    from .dividend_report import explain_account

    store = original.store
    manifest, definition = signed_evidence(store, envelope, release_sha, trial, definition_sha, run)
    summaries = manifest["evaluation"]["accounts"]
    rows = {_account_key(row): row for row in summaries}
    require(len(rows) == len(summaries) == len(manifest["accounts"]), "dividend_review_summary_matrix_differs")
    calendars = {}
    for scenario, cohort in product(SCENARIOS, COHORTS):
        receipt, path, _ = original.account("base", scenario, cohort)
        require(receipt["audit"]["status"] == "passed", "dividend_review_original_base_unavailable")
        name = "daily_equity.parquet"
        calendars[scenario, cohort] = read_signed_table(path(name), receipt["files"][name])
    stocks, sectors, attribution_ref = attribution_sources(source_root, original.release["sources"]["packet"])
    accounts, explanations = {}, {}
    for entry in manifest["accounts"]:
        role, scenario, cohort = key = _account_key(entry)
        row = rows[key]
        prefix = "/".join(key) + "/"
        digests = {ref["path"][len(prefix):]: ref["sha256"]
                 for ref in entry["evidence"] if ref["path"].startswith(prefix)}
        require(parse_json(store.object_path(digests["audit.json"]).read_bytes()) == row,
                "dividend_review_account_receipt_differs")
        if row["status"] == "unavailable":
            require(role != "base" and row["reason"] and "metrics" not in row, "dividend_review_invalid_unavailable")
            account = {"status": "unavailable", "reason": row["reason"]}
        else:
            require(row["status"] == "verified" and row["audit"]["status"] == "passed", "dividend_review_invalid_status")
            tables = {}
            for name in TABLES:
                digest = digests[name + ".parquet"]
                tables[name] = read_signed_table(store.object_path(digest), digest)
            baseline = calendars[scenario, cohort]
            if role == "base":
                pd.testing.assert_frame_equal(tables["daily_equity"], baseline, check_exact=True)
            account = recalculate(tables, SCENARIOS[scenario][2], row["metrics"], pd.DatetimeIndex(baseline.trade_date))
            if scenario == "normal" and cohort == "continuous" and role in ["base", *definition["candidates"]]:
                detail = explain_account(account, tables, stocks, sectors)
                detail["mean_full_year_net_cash"] = sum(detail["continuous_annual"][y]["net_cash"] for y in FULL_YEARS) / len(FULL_YEARS)
                explanations[role] = detail
        accounts.setdefault(role, {})[scenario, cohort] = account
    verdicts = {}
    for candidate in definition["candidates"]:
        verdict = evaluate(accounts[candidate], accounts["base"])
        verdict["unavailable_accounts"] = [
            {"scenario": s, "cohort": c, "reason": cell["reason"]}
            for (s, c), cell in accounts[candidate].items() if cell["status"] == "unavailable"]
        control = "control_" + candidate
        require(control in definition["controls"], "dividend_review_mechanism_control_absent")
        c, b = (accounts[role]["normal", "continuous"] for role in (candidate, control))
        verdict["mechanism_control"] = control
        verdict["versus_mechanism_control"] = (
            {metric: c[metric] - b[metric] for metric in ("annual_return", "max_drawdown", "net_cash")}
            if c["status"] == b["status"] == "verified" else None)
        verdicts[candidate] = verdict
    return {"study_id": definition["study_id"], "environment": manifest["environment"], "run_id": run,
            "trial_id": trial, "definition_sha256": definition_sha, "freeze_sha256": definition["freeze_sha256"],
            "release_sha256": release_sha, "build_sha256": manifest["build_sha256"], "artifact_ref": manifest["artifact_ref"],
            "review_code_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "original_base_run_id": original.release["run_id"], "base_books_matched": len(calendars),
            "attribution_sources": attribution_ref, "explanations": explanations,
            "candidates": verdicts, "controls": definition["controls"],
            "accounts": {role: {s: {c: data[s, c] for c in COHORTS} for s in SCENARIOS}
                         for role, data in accounts.items()}}


def markdown(report):
    lines = ["# 分红策略历史比较", "",
             f"运行 `{report['run_id']}`。{report['base_books_matched']} 个被动账户逐日与首轮签名账本一致。最大回撤按正数列示。", "",
             "| 候选或对照 | 普通净年化 | 回撤 | 年化波动 | 夏普 | 累计净分红 | 双倍成本年化差 | 延迟年化差 | 50 万元年化差 | 完整年度胜数 | 历史标准 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    base = report["accounts"]["base"]
    for role in ("base", *report["candidates"], *report["controls"]):
        books = report["accounts"][role]
        main = books["normal"]["continuous"]
        values = ([f"{main[k]:.2%}" for k in ("annual_return", "max_drawdown", "annual_volatility")] +
                  [f"{main['sharpe']:.3f}" if main["sharpe"] is not None else "无定义", f"{main['net_cash']:,.2f}"]
                  if main["status"] == "verified" else ["受限"] * 5)
        for scenario in ("high_cost", "delayed", "capital_500k"):
            c, b = (book[scenario]["continuous"] for book in (books, base))
            values.append(f"{100*(c['annual_return']-b['annual_return']):+.3f} pp" if c["status"] == "verified" else "受限")
        gate = report["candidates"].get(role)
        values += ([f"{gate['year_return_wins']}/{gate['available_full_years']}",
                    "通过" if gate["historical_gate_passed"] else "未通过"] if gate else ["—", "对照"])
        lines.append("| " + " | ".join([role, *values]) + " |")
    lines += ["", "| 候选 | 相对去机制对照的年化差 | 回撤差 | 净分红差（元） | 扣除最佳年后的平均区间收益差 |",
              "|---|---:|---:|---:|---:|"]
    for role, gate in report["candidates"].items():
        delta = gate["versus_mechanism_control"]
        values = ([f"{delta['annual_return']*100:+.3f} pp", f"{delta['max_drawdown']*100:+.3f} pp",
                   f"{delta['net_cash']:+,.2f}"] if delta is not None else ["受限"] * 3)
        mean = gate["mean_excluding_best_year"]
        values.append(f"{100*mean:+.3f} pp" if mean is not None else "受限")
        lines.append("| " + " | ".join([role, *values]) + " |")
    lines += ["", "## 100 万元连续账户的分红来源与交易成本", "",
              "| 身份 | 完整年平均净分红（元） | 收款月数 | 最大直持派息行业及占比 | 该行业派息减半少收（元） | ETF 底层来源待核（元） | 换手倍数 | 交易费（元） | 滑点（元） |",
              "|---|---:|---:|---|---:|---:|---:|---:|---:|"]
    for role in ("base", *report["candidates"]):
        detail = report["explanations"].get(role)
        if detail is None:
            lines.append("| " + " | ".join([role] + ["账户受限"] * 8) + " |")
            continue
        main = report["accounts"][role]["normal"]["continuous"]
        group = detail["industry"]
        sector = group.get("reason", "未知")
        loss = "—"
        if group["status"] == "available":
            sector = f"{group['sector']} {group['share_of_direct_stock_gross']:.1%}"
            loss = f"{group['net_cash_reduction_at_half']:,.2f}"
        values = [role, f"{detail['mean_full_year_net_cash']:,.2f}", f"{detail['paid_months']}/{detail['calendar_months']}",
                  sector, loss, f"{detail['income']['etf_origin_unknown']:,.2f}", f"{main['turnover']:.2f}",
                  f"{main['fees']:,.2f}", f"{main['slippage']:,.2f}"]
        lines.append("| " + " | ".join(values) + " |")
    lines += ["", "完整年均分红取连续账户 2020–2025 年实际净到账。行业占比以直持股票税前股息为分母；减半情景保持实际持仓和价格并按关联已缴税调整。ETF 分配已计入实收，底层来源单列。换手倍数为全期成交金额除以日均净资产。"]
    lines += ["", "完整年度从 2020 至 2025 独立起账。表中扣除最佳年的平均差以被动 Base 为参照。2026 年截至 11 月末，50 万元单列为规模敏感性。逐格收益、回撤、税款与全部判定见 [review.json](review.json)。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("envelope", "first-round-root", "out"):
        parser.add_argument("--" + field, required=True, type=Path)
    for field in ("release-sha256", "trial-id", "definition-sha256", "run-id"):
        parser.add_argument("--" + field, required=True)
    args = parser.parse_args()
    report = review(parse_json(args.envelope.read_bytes()), args.release_sha256, args.trial_id, args.definition_sha256,
                    args.run_id, current_signed(args.first_round_root), args.first_round_root)
    args.out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out) as staging:
        for name, body in (("review.json", json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n"),
                           ("review.md", markdown(report))):
            path = args.out / name
            content = body.encode("utf8")
            if not path.exists():
                pending = Path(staging) / name
                pending.write_bytes(content)
                try:
                    pending.rename(path)
                except FileExistsError:
                    pass
            require(path.read_bytes() == content, "dividend_review_output_conflict")
    print(json.dumps({k: v["historical_gate_passed"] for k, v in report["candidates"].items()}))


if __name__ == "__main__":
    main()
