import json

import numpy as np
import pandas as pd
import pytest

from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime.dividend_report import (
    COHORTS, REQUIRED_TABLES, build_report, compare, explain_account, income_label, markdown, read_account,
)
from quant_research_signal_runtime.dividend_sources import digest


STOCK = "600000.SH"
ETF = "510880.SH"
CAPITAL = 1_000_000.
DAYS = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"])


def tables(dates=DAYS):
    d0, d1, d2, d3 = dates[:4]
    daily = pd.DataFrame([
        [d0, 999990., 998790., 0., 10., 0., 0.],
        [d1, 999990., 998790., 70., 10., 0., 0.],
        [d2, 999990., 999815., 0., 0., 10., 0.],
        [d3, 999990., 999805., 0., 0., 0., 10.],
        *[[day, 999990., 999805., 0., 0., 0., 0.] for day in dates[4:]],
    ], columns=["trade_date", "nav_cny", "cash_cny", "receivable_cny", "potential_dividend_tax_cny",
                "dividend_tax_payable_cny", "dividend_tax_paid_cny"])
    daily["daily_return"] = daily.nav_cny / np.r_[CAPITAL, daily.nav_cny.iloc[:-1]] - 1.
    positions = pd.DataFrame([
        [d0, STOCK, 100, 0, 100, 10., -5.],
        [d0, ETF, 100, 0, 100, 2., -5.],
        [d1, STOCK, 0, 0, 100, 9.5, 0.],
        [d1, ETF, 0, 0, 100, 1.8, 0.],
        [d2, STOCK, -100, 0, 0, 9.6, -5.],
        [d2, ETF, 0, 0, 100, 1.85, 5.],
        [d3, ETF, 0, 0, 100, 1.85, 0.],
        *[[day, ETF, 0, 0, 100, 1.85, 0.] for day in dates[4:]],
    ], columns=["trade_date", "ts_code", "fill_quantity", "position_adjustment", "position_after",
                "valuation_price", "pnl_contribution_cny"])
    orders = pd.DataFrame([
        [d0, STOCK, 100, 100, 10., 5., 0., 0.],
        [d0, ETF, 100, 100, 2., 5., 0., 0.],
        [d2, STOCK, -100, -100, 9.6, 5., 10., 0.],
    ], columns=["trade_date", "ts_code", "fill_quantity", "requested_quantity", "execution_price",
                "fee_cny", "dividend_tax_cny", "slippage_cny"])
    actions = pd.DataFrame([
        [d1, "stock_dividend", STOCK, "ex_entitlement", 50., d0],
        [d1, "etf_distribution", ETF, "ex_entitlement", 20., d0],
        [d2, "stock_dividend", STOCK, "pay_close", 50., d0],
        [d2, "etf_distribution", ETF, "pay_close", 20., d0],
    ], columns=["trade_date", "event_id", "ts_code", "phase", "cash", "record_date"])
    tax = pd.DataFrame([[d2, d3, "stock_dividend", STOCK, 10.]],
                       columns=["trade_date", "collection_date", "event_id", "ts_code", "tax_cny"])
    result = {name: pd.DataFrame() for name in REQUIRED_TABLES}
    result.update(daily_equity=daily, positions=positions, orders=orders, corporate_actions=actions, tax_ledger=tax)
    return result


def passive_tables(dates):
    ledger = tables(dates)
    daily = ledger["daily_equity"]
    daily.loc[:, "cash_cny"] = [999795., 999795., *([999815.] * (len(dates) - 2))]
    daily.loc[:, "nav_cny"] = [999995., 999995., *([CAPITAL] * (len(dates) - 2))]
    daily.loc[:, "receivable_cny"] = [0., 20., *([0.] * (len(dates) - 2))]
    daily.loc[:, ["potential_dividend_tax_cny", "dividend_tax_payable_cny", "dividend_tax_paid_cny"]] = 0.
    daily["daily_return"] = daily.nav_cny / np.r_[CAPITAL, daily.nav_cny.iloc[:-1]] - 1.
    for name in ("positions", "orders", "corporate_actions"):
        ledger[name] = ledger[name][ledger[name].ts_code.eq(ETF)]
    ledger["tax_ledger"] = ledger["tax_ledger"].iloc[0:0]
    return ledger


def diagnostic(**changes):
    return dict(initial_cash=CAPITAL, net_cash=60., stock_gross=50., etf_gross=20.,
                tax_paid=10., receivable=0., pending_tax=0., potential_tax=0., cash_yield=.00006,
                turnover=.00216, funding_exposure=.001, vendor_only_etf_payments=0) | changes


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def receipt(path, ledger, *, release="release", role="base", scenario="normal", cohort="continuous",
            audit=None, failure=None, summary=None):
    path.mkdir(parents=True)
    evidence = dict(release=release, role=role, scenario=scenario, cohort=cohort,
                    environment="engineering_diagnostic", machine_seconds=.01, files={})
    if failure:
        evidence["failure"] = failure
    else:
        for name, frame in ledger.items():
            file = path / f"{name}.parquet"
            frame.to_parquet(file)
            evidence["files"][file.name] = digest(file)
        evidence["diagnostic"] = summary or diagnostic()
        evidence["audit"] = audit or {"status": "passed"}
    write_json(path / "receipt.json", evidence)


def test_exact_cash_wealth_and_industry_reconciliation():
    detail = explain_account(diagnostic(), tables(), {STOCK}, lambda day: {STOCK: "银行"})
    assert detail["net_profit"] == -10.
    assert detail["net_cash"] == 60.
    assert detail["price_by_sleeve"]["stock"]["price"] == pytest.approx(-40.)
    assert detail["price_by_sleeve"]["etf"]["price"] == pytest.approx(-15.)
    assert detail["realized_price"]["realized"] == pytest.approx(-40.)
    assert detail["realized_price"]["unrealized"] == pytest.approx(-15.)
    assert detail["reconciliation_error"] == pytest.approx(0.)
    assert detail["income"]["label"] == "有收入、总财富亏损"
    assert detail["income"]["etf_origin_unknown"] == 20.
    assert detail["industry"]["sector"] == "银行"
    assert detail["industry"]["net_cash_reduction_at_half"] == 20.
    assert detail["industry"]["net_cash_after_half_payout"] == 40.
    assert detail["monthly"]["2020-01"]["net_cash"] == 60.
    assert not detail["rolling"]["12"]


def test_corporate_dividend_bounds_account_for_positive_contributions_by_sleeve():
    row = income_label(net_profit=10., stock_paid=40., etf_paid=70., tax_paid=7.,
                       potential_tax=3., stock_price=20., etf_price=-85., receivable=0., other=0.)
    assert row["fraction_lower"] == pytest.approx(.25)
    assert row["fraction_upper"] == pytest.approx(100/120)
    assert row["label"] == "来源待证"
    proven = income_label(net_profit=10., stock_paid=40., etf_paid=70., tax_paid=7.,
                          potential_tax=3., stock_price=20., etf_price=-85., receivable=0., other=0.,
                          etf_proved_stock_income=70.)
    assert proven["fraction_lower"] == proven["fraction_upper"] == pytest.approx(100/120)
    assert proven["label"] == "企业股息主导"


def test_source_pending_failure_and_modified_bytes_never_produce_metrics(tmp_path):
    k = dict(release="release", role="base", scenario="normal", cohort="continuous", sessions=DAYS, capital=CAPITAL)
    pending = tmp_path / "pending"
    ledger = tables()
    ledger["corporate_action_issues"] = pd.DataFrame([{
        "event_id": "D", "ts_code": ETF, "record_date": DAYS[0], "ex_date": DAYS[1],
        "error": "unknown investor payment date", "source_ref": "fixture:notice", "affects_positions": True,
    }])
    receipt(pending, ledger, audit={"status": "unresolved_entitlement", "reason": "Payout date unknown"})
    row, details = read_account(pending, **k)
    assert row["status"] == "source_unqualified" and row["held_issues"][0]["event_id"] == "D"
    assert "total_return" not in row and details is None
    reported_vendor = tmp_path / "vendor"
    receipt(reported_vendor, tables(), summary=diagnostic(vendor_only_etf_payments=1))
    assert read_account(reported_vendor, **k)[0]["status"] == "source_unqualified"
    failed = tmp_path / "failed"
    receipt(failed, {}, failure="split unsupported")
    failed_row, _ = read_account(failed, **k)
    assert failed_row["status"] == "failed"
    gap = compare(row, failed_row)
    assert gap["status"] == "unavailable"
    assert gap["candidate_status"] == "source_unqualified"
    assert gap["control_status"] == "failed"
    assert gap["control_reason"] == "split unsupported"
    assert read_account(tmp_path / "pending_path", **k)[0]["status"] == "missing"
    invalid_base = tmp_path / "invalid_base"
    receipt(invalid_base, tables())
    invalid_base_row, _ = read_account(invalid_base, **k)
    assert invalid_base_row["status"] == "invalid"
    assert "买入持有合同" in invalid_base_row["reason"]
    corrupted = tmp_path / "changed"
    receipt(corrupted, tables())
    (corrupted / "tax_ledger.parquet").write_bytes(b"forged")
    assert read_account(corrupted, **k)[0]["status"] == "invalid"


def test_report_grid_preserves_missing_unqualified_and_benchmarks(tmp_path):
    root = tmp_path
    inputs, prepared = root / "input", root / "prepared"
    inputs.mkdir()
    prepared.mkdir()
    dates = DAYS.append(pd.DatetimeIndex([d for year in range(2021, 2027)
                                         for d in pd.bdate_range(f"{year}-01-04", periods=2)]))
    pd.DataFrame({"cal_date": dates.strftime("%Y%m%d")}).to_parquet(inputs / "calendar.parquet")
    pd.DataFrame({"ts_code": [STOCK], "in_date": ["20160101"], "out_date": [None],
                  "l1_name": ["银行"]}).to_parquet(inputs / "industry.parquet")
    pd.DataFrame({"day": ["20191231"], "stock_prices": [1], "fund_prices": [1]}).to_parquet(prepared / "coverage.parquet")
    manifest = prepared / "manifest.json"
    write_json(manifest, dict(files={p.relative_to(root).as_posix(): digest(p)
                                    for folder in (inputs, prepared) for p in folder.glob("*.parquet")},
                              stocks=[STOCK], cutoff=dates[-1].strftime("%Y-%m-%d")))
    release_doc = dict(sources={"packet": digest(manifest)}, code={}, initial_cash=CAPITAL)
    release = canonical_hash(release_doc)
    accounts = root / "accounts" / release
    receipt(accounts / "base" / "normal" / "continuous", passive_tables(dates), release=release,
            summary=diagnostic(net_cash=20., stock_gross=0., tax_paid=0.))
    receipt(accounts / "DIV04" / "normal" / "continuous", tables(dates), release=release, role="DIV04")
    receipt(accounts / "etf_equal" / "normal" / "continuous", tables(dates), release=release, role="etf_equal",
            audit={"status": "unresolved_entitlement", "reason": "unconfirmed cash availability"})
    write_json(accounts / "release.json", release_doc)
    bm_metrics = metrics(pd.Series([.001] * len(dates)))
    write_json(root / "references.json", {"continuous": {"items": [dict(
        id="treasury", code="511010.SH", name="国债参考", status="available", sessions=len(dates),
        metrics=bm_metrics, window={"start": "2020-01-02", "end": dates[-1].strftime("%Y-%m-%d")})]}})
    data = build_report(root, release)
    assert data["cohorts"].keys() == dict.fromkeys(COHORTS).keys()
    assert data["expected_accounts"] == 384
    assert data["statuses"] == {"engineering_verified": 2, "missing": 381, "source_unqualified": 1}
    assert data["accounts"]["base"]["normal"]["continuous"]["net_cash_per_100k"] == 2.
    assert data["accounts"]["DIV04"]["normal"]["continuous"]["status"] == "engineering_verified"
    comparison = data["comparisons"]["DIV04"]["etf_equal"]["normal"]["continuous"]
    assert comparison["control_status"] == "source_unqualified"
    assert comparison["control_reason"] == "unconfirmed cash availability"
    assert "total_return_gap_pp" not in comparison
    assert data["references"]["continuous"]["items"]["treasury"]["metrics"]["max_drawdown"] >= 0.
    assert data["references"]["continuous"]["items"]["nasdaq100"]["status"] == "missing"
    report = markdown(data)
    assert "工程核账通过 2 格" in report
    assert "缺回执 381 格" in report
    assert "候选账本已通过核对。派现 ETF 等权连续格为来源待证" in report
    assert "减派 50%" in report
    assert "100万元累计净分红（元）" in report
    assert "100万元完整年平均净分红（元）" in report
    assert "50 万元独立起账" in report
    json.dumps(data, allow_nan=False)
def test_etf_premium_uses_only_days_with_complete_tradable_marks():
    from quant_research_signal_runtime.dividend_etf_valuation import premium_summary

    days = pd.date_range("2020-01-02", periods=2)
    book = pd.DataFrame({"ts_code": ["A", "B", "A", "B"], "trade_date": days.repeat(2),
                         "market_value": [750., 250., 500., 500.]})
    valuations = book[["ts_code", "trade_date"]].assign(
        unit_nav=[10., 10., 10., 10.], close=[11., 9., 10., 12.], volume=[1, 1, 1, 0])
    evidence = premium_summary(book, valuations)
    assert evidence["matched_fund_days"] == 3
    assert (evidence["fully_matched_days"], evidence["days_with_funds"]) == (1, 2)
    assert abs(evidence["median"] - .05) < 1e-10


def test_replaced_report_reads_the_current_central_revision_and_rejects_a_stale_pointer(tmp_path, monkeypatch):
    from hashlib import sha256
    from quant_research_signal_runtime import dividend_service_results as results

    report = {"environment": "engineering", "service": {"run_id": "signed-run"}, "release": "a" * 64}
    catalog = {}

    def archive(name, value):
        path = tmp_path / name
        write_json(path, value)
        digest = sha256(path.read_bytes()).hexdigest()
        catalog[digest] = path
        return {"sha256": digest}

    delivery = {"run_id": "signed-run", "report": archive("stored-report.json", report)}
    current = archive("stored-delivery.json", delivery)

    class Catalog:
        def get(self, kind, key):
            assert (kind, key) == ("research_session", results.SESSION)
            return {"dividend_service_result": current}, "revision"

        def resolve(self, digest):
            return catalog[digest]

    monkeypatch.setattr(results, "CentralStore", Catalog)
    audit = tmp_path / "final-audit"
    audit.mkdir()
    pointer = audit / "current-service.json"
    pointer.write_bytes(catalog[current["sha256"]].read_bytes())
    assert build_report(tmp_path, results.PREDECESSOR) == report
    assert build_report(tmp_path, report["release"]) == report
    with pytest.raises(ValueError, match="dividend_report_release_differs"):
        build_report(tmp_path, "b" * 64)
    write_json(pointer, {"run_id": "older-run"})
    with pytest.raises(ValueError, match="dividend_current_pointer_differs"):
        build_report(tmp_path, results.PREDECESSOR)

