"""Compare independently signed dividend accounts against their frozen research references."""
from __future__ import annotations

import argparse
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core.audit import audit_cash_account
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.markets.trading_units import BOARD
from quant_research_backtest_service.dividend_first_round import COHORTS, SCENARIOS, TABLES
from quant_research_backtest_service.parquet_ledger import read_ledger, read_verified_tables
from quant_research_backtest_service.protocol import parse_json, plan_filename, require, verify_attestation, receipt_authority
from .dividend_service_results import current_signed
from .dividend_features import sector_at
from .dividend_market_lineage import PARENT_PACKET, PARENT_ZIP, review_market_lineage


FULL_YEARS = tuple(map(str, range(2020, 2026)))
PAY_PHASES = ("pay_close", "weekend_pay_open")
ACTIVE_REFERENCE_SHA = "9aa941079fc2f5ab82faca227405f3343e4fdeb5169ed9071ad8548cae30fb39"
ACTIVE_ROLE_MARKER = "- 主动基准复现角色："
REFERENCE_MARKER = "- 主动基准证书："
REFERENCE_STATUS = "historically_qualified_research_comparator"
DUAL_PATH_MARKER = "- 研究判据：DSV03 双路径 v1"
DUAL_PATH_CRITERIA = "DSV03 双路径 v1"
CALENDAR_YEAR_DAYS = 365.2425


def frozen_active_control(freeze, definition):
    lines = [line for line in freeze.decode("utf8").splitlines() if ACTIVE_ROLE_MARKER in line]
    if not lines:
        return None
    require(len(lines) == 1, "dividend_review_duplicate_active_control")
    match = re.fullmatch(ACTIVE_ROLE_MARKER + r"`(control_[A-Z0-9]+)`", lines[0])
    require(match is not None and match[1] in definition["controls"], "dividend_review_invalid_active_control")
    return match[1]


def frozen_active_comparison(freeze, definition):
    role = frozen_active_control(freeze, definition)
    lines = [line for line in freeze.decode("utf8").splitlines() if REFERENCE_MARKER in line]
    if not lines:
        return {"batch_role": role, "reference_sha256": ACTIVE_REFERENCE_SHA} if role else None
    require(role is not None and len(lines) == 1, "dividend_review_invalid_reference_declaration")
    match = re.fullmatch(REFERENCE_MARKER + r"`(a_share_dividend_income/historical-research-reference/[A-Za-z0-9_-]+)`"
                         r" `([0-9a-f]{64})`", lines[0])
    require(match is not None, "dividend_review_invalid_reference_declaration")
    return {"batch_role": role, "reference_key": match[1], "reference_sha256": match[2]}


def frozen_research_criteria(freeze, comparison):
    lines = [line for line in freeze.decode("utf8").splitlines() if "研究判据" in line]
    if not lines:
        return None
    require(lines == [DUAL_PATH_MARKER] and comparison is not None and "reference_key" in comparison,
            "dividend_review_invalid_research_criteria")
    return DUAL_PATH_CRITERIA


def calendar_cagr(account):
    elapsed = (pd.Timestamp(account["end"]) - pd.Timestamp(account["start"])).days
    return (account["ending_nav"] / account["initial_cash"]) ** (CALENDAR_YEAR_DAYS / elapsed) - 1


def calendar_sensitivity(candidate, base):
    c, b = (books["normal", "continuous"] for books in (candidate, base))
    if c["status"] != "verified" or b["status"] != "verified":
        return None
    annual = {"candidate": calendar_cagr(c), "comparator": calendar_cagr(b)}
    gap = Decimal(str(annual["candidate"])) - Decimal(str(annual["comparator"]))
    return {**annual, "gap": float(gap), "at_least_2pp": gap >= Decimal(".02")}


def _difference(candidate, base, field):
    # Compare decimal representations of the full reported precision. No presentation rounding.
    return Decimal(str(candidate[field])) - Decimal(str(base[field]))


def dual_path_evaluate(candidate, reference):
    """Score the frozen DSV03 normal continuous account at full reported precision."""
    c, b = (books["normal", "continuous"] for books in (candidate, reference))
    if c["status"] != "verified" or b["status"] != "verified":
        return {"passed": None, "annual_return_gap": None, "drawdown_improvement": None,
                "routes": {"drawdown_first": None, "return_first": None}}
    annual = _difference(c, b, "annual_return")
    drawdown = _difference(b, c, "max_drawdown")
    routes = {"drawdown_first": annual >= 0 and drawdown >= Decimal(".0300"),
              "return_first": annual >= Decimal(".0200") and drawdown >= Decimal("-.0050")}
    return {"passed": any(routes.values()), "annual_return_gap": float(annual),
            "drawdown_improvement": float(drawdown), "routes": routes}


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


def registered_study_plan(bundle, trial, definition_sha):
    original = 'plans/' + plan_filename(trial, definition_sha)
    if original in bundle.namelist():
        plan = parse_json(bundle.read(original))
        require(plan['runner'] == 'dividend_search' and plan['trial_id'] == trial and
                plan['definition_sha256'] == definition_sha, 'dividend_review_plan_differs')
        return plan, plan['execution']
    matches = []
    for name in bundle.namelist():
        if not name.startswith('plans/') or not name.endswith('.json'):
            continue
        plan = parse_json(bundle.read(name))
        execution = plan.get('execution', {})
        source = execution.get('source_execution', {})
        if (plan.get('trial_id') == trial and plan.get('runner') == 'historical' and
                execution.get('schema') == 'qr-cash-orders-v1' and execution.get('formation_contract') == 'dividend_search'
                and execution.get('admission_ref') and source.get('definition_ref', {}).get('sha256') == definition_sha):
            require(name == 'plans/' + plan_filename(trial, plan['definition_sha256']), 'dividend_review_plan_name_differs')
            matches.append((plan,source))
    require(len(matches) == 1, 'dividend_review_order_study_plan_missing_or_ambiguous')
    return matches[0]


def signed_evidence(store, envelope, release_sha, trial, definition_sha, run):
    with ZipFile(store.resolve(release_sha)) as bundle:
        release = parse_json(bundle.read("release-manifest.json"))
        plan, execution = registered_study_plan(bundle, trial, definition_sha)
    require(plan["lane"] == "a_share_dividend_income", "dividend_review_plan_differs")
    raw = {}
    for name in ("definition_ref", "freeze_ref"):
        ref = execution[name]
        raw[name] = store.resolve(ref["sha256"]).read_bytes()
        require(len(raw[name]) == ref["bytes"] and sha256(raw[name]).hexdigest() == ref["sha256"],
                "dividend_review_source_differs")
    require(execution["definition_ref"]["sha256"] == definition_sha, "dividend_review_definition_differs")
    definition = parse_json(raw["definition_ref"])
    require(definition["freeze_sha256"] == execution["freeze_ref"]["sha256"]
            and definition["study_id"] == plan["task_id"], "dividend_review_freeze_differs")
    roles = [*definition["candidates"], "base", *definition["controls"]]
    require(len(set(roles)) == len(roles), "dividend_review_duplicate_role")
    accounts = [dict(role=r, scenario=s, cohort=c) for r, s, c in product(roles, SCENARIOS, COHORTS)]
    require(plan["accounts"] == accounts and plan["build_sha256"] == release["build_sha256"]
            and release["environment"] == "engineering", "dividend_review_scope_differs")
    manifest = verify_attestation(
        envelope, receipt_authority(release, store), environment="engineering",
        trial_id=trial, definition_sha256=plan["definition_sha256"], task_id=plan["task_id"], lane=plan["lane"],
        plan_revision=plan["plan_revision"], expected_accounts=accounts, build_sha256=release["build_sha256"],
        audit_version=("cash_orders_v1" if plan["runner"] == "historical" else "dividend_search_account_v1"),
        run_id=run, plan_sha256=canonical_hash(plan),
        resolve_many=store.resolve_many, resolve_expected=lambda sizes: store.resolve_many(sizes, expected_sizes=sizes))
    return manifest, definition, raw["freeze_ref"], execution


def _account_key(row):
    return row["role"], row["scenario"], row["cohort"]


def _signed_account_digests(entry):
    prefix = "/".join(_account_key(entry)) + "/"
    order_prefix = entry.get("computation_id","") + "/"
    if any(ref["path"] == order_prefix+"order_audit.json" for ref in entry["evidence"]):
        prefix = order_prefix
    return {ref["path"][len(prefix):]: ref["sha256"]
            for ref in entry["evidence"] if ref["path"].startswith(prefix)}


def active_reference_books(store, comparison, market=None, *, central=None):
    central = CentralStore() if central is None else central
    certificate_sha = comparison["reference_sha256"]
    reference_key = comparison.get("reference_key")
    if reference_key:
        record, _ = central.get("operational_review", reference_key)
        ref = record.get("result_ref", {})
        require(record.get("schema") == "dividend_active_historical_reference_registration_v1"
                and record.get("status") == REFERENCE_STATUS and record.get("source") == "independent_engineering_service"
                and ref.get("sha256") == certificate_sha, "dividend_review_reference_registration_differs")
    raw = central.resolve(certificate_sha).read_bytes()
    require(sha256(raw).hexdigest() == certificate_sha and (not reference_key or len(raw) == ref.get("bytes")),
            "dividend_review_reference_certificate_differs")
    reference = parse_json(raw)
    role = reference["research_reference_role"]
    require(reference["fixed_passive_role"] == "base" and reference["fixed_passive_instrument"] == "510880.SH"
            and reference["status"] == REFERENCE_STATUS, "dividend_review_wrong_active_reference")
    if reference_key:
        qualified = reference.get("qualified_roles", {}).get(role, {})
        require(reference.get("schema") == "dividend_historical_comparison_reference_v1"
                and reference.get("lane") == "a_share_dividend_income" and reference.get("environment") == "engineering"
                and reference["session"].startswith("a_share_dividend_income/") and record.get("session") == reference["session"]
                and record.get("study") == reference["study"] and record.get("prior_reference_sha256") == reference["previous_active_reference_sha256"]
                and record.get("role") == role and qualified.get("preregistered_role") == "candidate"
                and qualified.get("gate", {}).get("historical_gate_passed") is True,
                "dividend_review_reference_candidate_differs")
    else:
        require(certificate_sha == ACTIVE_REFERENCE_SHA and role == "control_DSD01", "dividend_review_wrong_active_reference")
    receipt = reference["service_receipt"]
    raw = central.resolve(receipt["sha256"]).read_bytes()
    require(len(raw) == receipt["bytes"] and sha256(raw).hexdigest() == receipt["sha256"],
            "dividend_review_active_envelope_differs")
    trial, identity = reference["study"] + ":batch", reference["frozen_definition"]["sha256"]
    manifest, definition, _, execution = signed_evidence(store, parse_json(raw), reference["release_sha256"], trial,
                                                         identity, reference["study_run"])
    require(manifest["artifact_ref"] == reference["ledger_artifact"], "dividend_review_active_artifact_differs")
    require(not reference_key or role in definition["candidates"], "dividend_review_reference_signed_role_differs")
    lineage = review_market_lineage(store, execution, market) if market else None
    if market and reference_key and lineage is None:
        lineage = review_market_lineage(store, {"input_zip_sha256": PARENT_ZIP, "packet_sha256": PARENT_PACKET}, market)
    books = {(_account_key(entry)[1:]): _signed_account_digests(entry)
             for entry in manifest["accounts"] if entry["role"] == role}
    rows = {(_account_key(row)[1:]): row for row in manifest["evaluation"]["accounts"] if row["role"] == role}
    require(books.keys() == rows.keys() == set(product(SCENARIOS, COHORTS)), "dividend_review_active_matrix_differs")
    for key, row in rows.items():
        require(row["status"] == "verified" and row["audit"]["status"] == "passed" and
                set(books[key]) >= {"audit.json", *(name + ".parquet" for name in TABLES)} and
                parse_json(store.object_path(books[key]["audit.json"]).read_bytes()) == row,
                "dividend_review_original_active_unavailable")
    provenance = {"reference_sha256": certificate_sha, "role": role, "trial_id": trial,
                  "run_id": manifest["run_id"], "definition_sha256": identity,
                  "release_sha256": reference["release_sha256"], "artifact_ref": manifest["artifact_ref"]}
    if reference_key:
        provenance["reference_key"] = reference_key
    if lineage:
        provenance["market_lineage"] = lineage
    return books, provenance


def read_signed_table(path, expected_sha):
    return read_ledger(path, expected_sha=expected_sha)[0]


def match_active_book(store, tables, current, original, scenario, cohort):
    for name in TABLES:
        filename = name + ".parquet"
        digest = original[filename]
        # The new table and both signed objects were already read and hash-checked.
        if current[filename] != digest:
            previous = read_signed_table(store.object_path(digest), digest)
            pd.testing.assert_frame_equal(tables[name], previous, check_exact=True,
                                          obj=f"{scenario}/{cohort}/{name} active comparator")


def attribution_sources(root, packet_sha, lineage=None):
    raw = (root / "prepared/manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == packet_sha, "dividend_review_attribution_packet_differs")
    packet = parse_json(raw)
    stocks = set(packet["stocks"])
    name = "input/industry.parquet"
    raw = (root / name).read_bytes()
    expected = packet["files"][name]
    require(sha256(raw).hexdigest() == expected, "dividend_review_industry_differs")
    source = {"packet_sha256": packet_sha, "industry_sha256": expected}
    if lineage:
        require(lineage["industry_sha256"] == expected, "dividend_review_industry_differs")
        stocks.update(lineage["new_stock_codes"])
        source.update(original_packet_sha256=packet_sha, packet_sha256=lineage["packet_sha256"])
    industry = pd.read_parquet(BytesIO(raw))
    industry = industry.loc[industry.ts_code.isin(stocks)]

    @lru_cache(maxsize=None)
    def sectors(day):
        return sector_at(industry, pd.Timestamp(day).strftime("%Y%m%d"))

    return stocks, sectors, source


def review(envelope, release_sha, trial, definition_sha, run, original, source_root):
    from .dividend_report import explain_account

    store = original.store
    manifest, definition, freeze, market = signed_evidence(store, envelope, release_sha, trial, definition_sha, run)
    comparison = frozen_active_comparison(freeze, definition)
    criteria = frozen_research_criteria(freeze, comparison)
    active = comparison["batch_role"] if comparison else None
    comparator = active or "base"
    active_books, provenance = active_reference_books(store, comparison, market) if active else ({}, {})
    if criteria:
        require(provenance["role"] == "DSV03", "dividend_review_wrong_research_reference")
    active_matched = 0
    summaries = manifest["evaluation"]["accounts"]
    rows = {_account_key(row): row for row in summaries}
    require(len(rows) == len(summaries) == len(manifest["accounts"]), "dividend_review_summary_matrix_differs")
    calendars = {}
    for scenario, cohort in product(SCENARIOS, COHORTS):
        receipt, path, _ = original.account("base", scenario, cohort)
        require(receipt["audit"]["status"] == "passed", "dividend_review_original_base_unavailable")
        name = "daily_equity.parquet"
        calendars[scenario, cohort] = read_signed_table(path(name), receipt["files"][name])
    stocks, sectors, attribution_ref = attribution_sources(source_root, original.release["sources"]["packet"],
                                                          provenance.get("market_lineage"))
    accounts, explanations = {}, {}
    for entry in manifest["accounts"]:
        role, scenario, cohort = key = _account_key(entry)
        row = rows[key]
        digests = _signed_account_digests(entry)
        require(parse_json(store.object_path(digests["audit.json"]).read_bytes()) == row,
                "dividend_review_account_receipt_differs")
        if row["status"] == "unavailable":
            require(role not in ("base", active) and row["reason"] and "metrics" not in row,
                    "dividend_review_invalid_unavailable")
            account = {"status": "unavailable", "reason": row["reason"]}
        else:
            require(row["status"] == "verified" and row["audit"]["status"] == "passed", "dividend_review_invalid_status")
            members = []
            for name in TABLES:
                digest = digests[name + ".parquet"]
                members.append((name, store.object_path(digest), digest))
            tables = read_verified_tables(members)
            baseline = calendars[scenario, cohort]
            if role == "base":
                pd.testing.assert_frame_equal(tables["daily_equity"], baseline, check_exact=True)
            if role == active:
                match_active_book(store, tables, digests, active_books[scenario, cohort], scenario, cohort)
                active_matched += 1
            account = recalculate(tables, SCENARIOS[scenario][2], row["metrics"], pd.DatetimeIndex(baseline.trade_date))
            if active:
                account["calendar_cagr"] = calendar_cagr(account)
            if scenario == "normal" and cohort == "continuous" and role in ["base", active, *definition["candidates"]]:
                detail = explain_account(account, tables, stocks, sectors)
                detail["mean_full_year_net_cash"] = sum(detail["continuous_annual"][y]["net_cash"] for y in FULL_YEARS) / len(FULL_YEARS)
                explanations[role] = detail
        accounts.setdefault(role, {})[scenario, cohort] = account
    verdicts = {}
    for candidate in definition["candidates"]:
        verdict = evaluate(accounts[candidate], accounts[comparator])
        if criteria:
            verdict["research_gate"] = dual_path_evaluate(accounts[candidate], accounts[comparator])
        if active:
            normal = verdict["checks"]["normal"]
            primary = [normal[key] for key in ("net_annual_return", "maximum_drawdown", "net_cash_dividends")]
            verdict["primary_joint_passed"] = False if False in primary else (None if None in primary else True)
            verdict["natural_year_sensitivity"] = calendar_sensitivity(accounts[candidate], accounts[active])
            verdict["versus_passive"] = evaluate(accounts[candidate], accounts["base"])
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
    if active:
        require(active_matched == len(active_books), "dividend_review_active_matrix_differs")
        provenance.update(batch_role=active, books_matched=active_matched, tables_per_book=len(TABLES))
    return {"study_id": definition["study_id"], "environment": manifest["environment"], "run_id": run,
            "trial_id": trial, "definition_sha256": definition_sha, "freeze_sha256": definition["freeze_sha256"],
            "release_sha256": release_sha, "build_sha256": manifest["build_sha256"], "artifact_ref": manifest["artifact_ref"],
            "review_code_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "original_base_run_id": original.release["run_id"], "base_books_matched": len(calendars),
            **({"active_reference": provenance} if active else {}),
            **({"research_criteria": criteria} if criteria else {}),
            "attribution_sources": attribution_ref, "explanations": explanations,
            "candidates": verdicts, "controls": definition["controls"],
            "accounts": {role: {s: {c: data[s, c] for c in COHORTS} for s in SCENARIOS}
                         for role, data in accounts.items()}}


def markdown(report):
    reference = report.get("active_reference")
    criteria = report.get("research_criteria")
    comparator = reference["batch_role"] if reference else "base"
    lines = ["# 分红策略历史比较", "",
             f"运行 `{report['run_id']}`。{report['base_books_matched']} 个被动账户逐日与首轮签名账本一致。最大回撤按正数列示。", ""]
    if reference and "reference_key" in reference:
        lines += [f"主动基准为已登记历史角色 `{reference['role']}`。中央记录 `{reference['reference_key']}`，证书 SHA-256 `{reference['reference_sha256']}`。",
                  f"`{comparator}` 的 {reference['books_matched']} 个账户各 {reference['tables_per_book']} 张明细表与签名原运行 `{reference['run_id']}` 逐行相等。",
                  "表中净年化、压力与规模情景年化差采用合同的 252 个交易日年化。历史标准与完整年度胜数以该主动基准为参照。", ""]
    elif reference:
        lines += [f"主动基准为固定六槽。`{comparator}` 的 {reference['books_matched']} 个账户，各 {reference['tables_per_book']} 张明细表与 D 批签名角色 `{reference['role']}` 逐行相等。原运行 `{reference['run_id']}`。",
                  "表中净年化、压力与规模情景年化差采用合同的 252 个交易日年化。增益、完整年度胜数和历史标准均相对固定六槽计算。", ""]
    if criteria:
        lines += [f"研究判据：{criteria}。仅比较同批复现 DSV03 的普通连续账户原始数值：年化不低且回撤至少浅 3 pp，或年化至少高 2 pp 且回撤最多深 0.5 pp。原 13 项及其他情景仅供披露；此处不构成生产采用。", ""]
    lines += ["| 候选或对照 | 普通净年化 | 回撤 | 年化波动 | 夏普 | 累计净分红 | 双倍成本年化差 | 延迟年化差 | 50 万元年化差 | 完整年度胜数 | " + ("原 13 项 | 双路径研究判定 |" if criteria else "历史标准 |"),
              "|---|" + "---:|" * 9 + "---|" * (2 if criteria else 1)]
    base = report["accounts"][comparator]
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
        if criteria:
            values.append(({True: "通过", False: "未通过", None: "受限"}[gate["research_gate"]["passed"]]
                           if gate else "对照"))
        lines.append("| " + " | ".join([role, *values]) + " |")
    if reference:
        lines.extend(_active_markdown(report, comparator))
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
    for role in ("base", *([comparator] if reference else []), *report["candidates"]):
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
    benchmark = f"以已登记历史角色 `{reference['role']}` 为参照" if reference and "reference_key" in reference else (
        "以固定六槽为参照" if reference else "以被动 Base 为参照")
    lines += ["", f"完整年度从 2020 至 2025 独立起账。表中扣除最佳年的平均差{benchmark}。2026 年截至 11 月末，50 万元单列为规模敏感性。逐格收益、回撤、税款与全部判定见 [review.json](review.json)。", ""]
    return "\n".join(lines)


def _active_markdown(report, comparator):
    accounts, candidates = report["accounts"], report["candidates"]
    reference = report["active_reference"]
    label = f"已登记历史角色 `{reference['role']}`" if "reference_key" in reference else "固定六槽"
    lines = ["", "## 普通连续账户的自然历与被动参照", "",
             f"自然历 CAGR 以期末净资产除以初始本金，用实际首末日间隔除以 365.2425 折算年数。相对{label}的自然历 +2 个百分点及相对 510880 的原门槛另列供参考。", "",
             f"| 角色 | 自然历 CAGR | 自然历领先{label} | 自然历领先 ≥2 pp | 252 日年化领先 510880 | 相对 510880 原 13 门 |",
             "|---|---:|---:|---|---:|---:|"]
    passive = accounts["base"]["normal"]["continuous"]
    for role in ("base", comparator, *candidates):
        cell = accounts[role]["normal"]["continuous"]
        calendar = f"{cell['calendar_cagr']:.3%}" if cell["status"] == "verified" else "受限"
        gap = f"{100*(cell['annual_return']-passive['annual_return']):+.3f} pp" if cell["status"] == "verified" else "受限"
        gate = candidates.get(role, {})
        natural = gate.get("natural_year_sensitivity")
        values = [f"{100*natural['gap']:+.3f} pp", "通过" if natural["at_least_2pp"] else "未通过"] if natural else ["—", "—"]
        checks = gate.get("versus_passive", {}).get("checks", {})
        passed = sum(value is True for group in checks.values() for value in group.values())
        lines.append("| " + " | ".join([role, calendar, *values, gap, f"{passed}/13" if gate else "—"]) + " |")

    descriptions = {
        "normal": ("普通", ["净年化差 ≥+2 pp", "回撤浅 ≥3 pp", "实收净分红 ≥1.10 倍", "年化波动不高于基准", "夏普不低于基准"]),
        "high_cost": ("双倍成本", ["净年化差 ≥+0.5 pp", "回撤不更深", "实收净分红不少"]),
        "delayed": ("延迟一天", ["净年化差 ≥+0.5 pp", "回撤不更深", "实收净分红不少"]),
        "full_years": ("完整年度", ["独立年度收益至少四胜", "剔除最佳年后平均收益差 >0"]),
    }
    lines += ["", f"## {label}比较的 13 项判据", "",
              "| 情景及判据 | " + " | ".join(candidates) + " |",
              "|---|" + "---|" * len(candidates)]
    statuses = {True: "通过", False: "未通过", None: "受限"}
    first_gate = next(iter(candidates.values()))
    for scenario, (label, thresholds) in descriptions.items():
        for check, threshold in zip(first_gate["checks"][scenario], thresholds, strict=True):
            values = [statuses[gate["checks"][scenario][check]] for gate in candidates.values()]
            lines.append("| " + " | ".join([label + " · " + threshold, *values]) + " |")
    lines.append("| 普通连续账户前三项同时满足 | " +
                 " | ".join(statuses[gate["primary_joint_passed"]] for gate in candidates.values()) + " |")

    lines += ["", "## 按年独立起账的普通成本账户区间收益", "",
              "| 角色 | " + " | ".join(COHORTS[1:]) + " |",
              "|---|" + "---:|" * (len(COHORTS) - 1)]
    for role in ("base", comparator, *candidates):
        annual = accounts[role]["normal"]
        values = [f"{annual[y]['total_return']:.2%}" if annual[y]["status"] == "verified" else "受限" for y in COHORTS[1:]]
        lines.append("| " + " | ".join([role, *values]) + " |")
    return lines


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
    print(json.dumps({k: (v["research_gate"]["passed"] if "research_criteria" in report else v["historical_gate_passed"])
                      for k, v in report["candidates"].items()}))


if __name__ == "__main__":
    main()
