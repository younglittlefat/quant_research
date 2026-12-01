from copy import deepcopy
from hashlib import sha256
import json

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_research import summarize
from quant_research_signal_runtime.dividend_search_review import (
    COHORTS, SCENARIOS, TABLES, attribution_sources, calendar_sensitivity, evaluate,
    frozen_active_control, match_active_book, read_signed_table, recalculate,
)
from test_dividend_income_cash_account import PRINCIPAL, STOCK, Orders, buy, event, market, run, sell


def test_table_decoder_uses_the_bytes_compared_with_the_signed_digest(tmp_path):
    path = tmp_path / 'daily_equity.parquet'
    original = pd.DataFrame({'value': [1.25, 2.50]}, index=pd.date_range('2020-01-01', periods=2))
    original.to_parquet(path)
    digest = sha256(path.read_bytes()).hexdigest()
    pd.testing.assert_frame_equal(read_signed_table(path, digest), pd.read_parquet(path), check_exact=True)
    (original + 1).to_parquet(path)
    with pytest.raises(ValueError, match='dividend_review_table_digest_differs'):
        read_signed_table(path, digest)


def books():
    common = {"status": "verified", "annual_return": .08, "max_drawdown": .20, "net_cash": 100.,
              "annual_volatility": .16, "sharpe": .6, "total_return": .08}
    base = {(s, c): common.copy() for s in SCENARIOS for c in COHORTS}
    candidate = deepcopy(base)
    candidate["normal", "continuous"].update(annual_return=.10, max_drawdown=.17, net_cash=110.)
    for scenario in ("high_cost", "delayed"):
        candidate[scenario, "continuous"]["annual_return"] = .085
    for year in ("2020", "2021", "2022", "2023"):
        candidate["normal", year]["total_return"] = .09
    return candidate, base


def test_gate_accepts_the_exact_threshold_with_four_complete_year_wins():
    candidate, base = books()
    result = evaluate(candidate, base)
    assert result["historical_gate_passed"] and result["year_return_wins"] == 4
    assert result["mean_excluding_best_year"] == pytest.approx(.006)


@pytest.mark.parametrize(("scenario", "field", "value", "check"), [
    ("normal", "annual_return", .09999999999, "net_annual_return"),
    ("normal", "max_drawdown", .170000000001, "maximum_drawdown"),
    ("normal", "net_cash", 109.999, "net_cash_dividends"),
    ("normal", "annual_volatility", .1601, "annual_volatility"),
    ("normal", "sharpe", .5999, "sharpe"),
    ("high_cost", "annual_return", .08499999999, "net_annual_return"),
    ("delayed", "net_cash", 99.99, "net_cash_dividends"),
    ("delayed", "max_drawdown", .201, "maximum_drawdown"),
])
def test_gate_rejects_a_single_failing_metric(scenario, field, value, check):
    candidate, base = books()
    candidate[scenario, "continuous"][field] = value
    assert evaluate(candidate, base)["failed"] == [f"{scenario}.{check}"]


def test_best_year_and_incomplete_year_never_stand_in_for_a_complete_year():
    candidate, base = books()
    candidate["normal", "2020"]["total_return"] = .98
    candidate["normal", "2024"]["total_return"] = .05
    assert evaluate(candidate, base)["failed"] == ["full_years.positive_mean_excluding_best"]
    candidate["normal", "2021"]["total_return"] = .08
    candidate["normal", "2026"]["total_return"] = .99
    assert "full_years.at_least_four_wins" in evaluate(candidate, base)["failed"]
    candidate["normal", "2023"] = {"status": "unavailable", "reason": "corporate action"}
    result = evaluate(candidate, base)
    assert not result["historical_gate_passed"] and result["available_full_years"] == 5
    assert "full_years.at_least_four_wins" in result["unavailable"]


def test_size_sensitivity_does_not_change_million_yuan_gate_but_undefined_sharpe_prevents_promotion():
    candidate, base = books()
    candidate["capital_500k", "continuous"] = {"status": "unavailable", "reason": "liquidation"}
    assert evaluate(candidate, base)["historical_gate_passed"]
    candidate["normal", "continuous"]["sharpe"] = None
    assert evaluate(candidate, base)["unavailable"] == ["normal.sharpe"]


def test_active_comparator_must_be_declared_once_and_present_as_a_frozen_control():
    definition = {"controls": ["control_DSF01", "control_DSF02"]}
    frozen = "- 主动基准复现角色：`control_DSF01`\n".encode()
    assert frozen_active_control(b"old freeze", definition) is None
    assert frozen_active_control(frozen, definition) == "control_DSF01"
    with pytest.raises(ValueError, match="duplicate_active_control"):
        frozen_active_control(frozen * 2, definition)
    with pytest.raises(ValueError, match="invalid_active_control"):
        frozen_active_control(frozen.replace(b"control_DSF01", b"control_DSF03"), definition)


def test_calendar_cagr_sensitivity_does_not_replace_the_252_session_gate():
    candidate, base = books()
    for account, ending in ((candidate, 1_210_000.), (base, 1_170_000.)):
        account["normal", "continuous"].update(
            initial_cash=1_000_000., ending_nav=ending, start="2020-01-02", end="2022-01-02")
    sensitivity = calendar_sensitivity(candidate, base)
    assert sensitivity["candidate"] == pytest.approx((1.21 ** (365.2425 / 731)) - 1)
    assert not sensitivity["at_least_2pp"]
    assert evaluate(candidate, base)["historical_gate_passed"]


def test_active_comparator_rejects_a_change_even_when_daily_nav_is_unchanged(tmp_path):
    from types import SimpleNamespace

    original = pd.DataFrame({"value": [1., 2.]})
    path = tmp_path / "old.parquet"
    original.to_parquet(path, compression=None)
    digest = sha256(path.read_bytes()).hexdigest()
    store = SimpleNamespace(object_path=lambda expected: path)
    expected = {name + ".parquet": digest for name in TABLES}
    current = {**expected, "orders.parquet": "a" * 64}
    tables = {name: original for name in TABLES}
    match_active_book(store, tables, current, expected, "normal", "continuous")
    tables["orders"] = original + 1.
    with pytest.raises(AssertionError, match="normal/continuous/orders"):
        match_active_book(store, tables, current, expected, "normal", "continuous")


def test_raw_readback_separates_entitlement_payment_and_later_stock_tax_collection():
    days = pd.bdate_range("2022-08-01", periods=8)
    dividend = event(STOCK, days[2], days[3], days[5], 1., distribution_type="stock_cash")
    mkt = market(days, {STOCK: [10., 10., 10., 9., 9., 9., 9., 9.]}, actions=[dividend])
    tables = run(mkt, Orders({days[1]: {STOCK: buy(.0105)}, days[6]: {STOCK: sell(1000)}}))
    signed = summarize(tables, PRINCIPAL)
    account = recalculate(tables, PRINCIPAL, signed, days)
    assert account["net_cash"] == 800. and account["tax_paid"] == 200. and account["max_drawdown"] >= 0
    with pytest.raises(ValueError, match="mismatch_net_cash"):
        recalculate(tables, PRINCIPAL, {**signed, "net_cash": 1000.}, days)
    tables["daily_equity"].loc[4, "cash_cny"] += 1
    with pytest.raises(ValueError, match="mismatch_settled_cash"):
        recalculate(tables, PRINCIPAL, signed, days)


def test_attribution_resolves_the_frozen_industry_on_the_record_date(tmp_path):
    (tmp_path / "prepared").mkdir()
    (tmp_path / "input").mkdir()
    name = "input/industry.parquet"
    path = tmp_path / name
    pd.DataFrame([
        (STOCK, "20110101", "20230101", "银行"), (STOCK, "20230101", None, "公用事业"),
        ("600900.SH", "20110101", None, "公用事业"), ("510880.SH", "20110101", None, "基金")],
        columns=["ts_code", "in_date", "out_date", "l1_name"]).to_parquet(path)
    raw = json.dumps({"stocks": [STOCK], "files": {name: sha256(path.read_bytes()).hexdigest()}}).encode()
    (tmp_path / "prepared/manifest.json").write_bytes(raw)
    digest = sha256(raw).hexdigest()
    stocks, sectors, _ = attribution_sources(tmp_path, digest)
    assert stocks == {STOCK}
    assert sectors("2022-12-30") == {STOCK: "银行"} and sectors("2023-01-03") == {STOCK: "公用事业"}
    lineage = {"new_stock_codes": ["600900.SH"], "packet_sha256": "a" * 64,
               "industry_sha256": sha256(path.read_bytes()).hexdigest()}
    expanded, industries, reference = attribution_sources(tmp_path, digest, lineage)
    assert expanded == {STOCK, "600900.SH"} and industries("2022-12-30")["600900.SH"] == "公用事业"
    assert reference["packet_sha256"] == "a" * 64 and reference["original_packet_sha256"] == digest
    with pytest.raises(ValueError, match="industry_differs"):
        attribution_sources(tmp_path, digest, {**lineage, "industry_sha256": "0" * 64})
    with pytest.raises(ValueError, match="attribution_packet_differs"):
        attribution_sources(tmp_path, "f" * 64)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="industry_differs"):
        attribution_sources(tmp_path, digest)


def test_two_reader_signed_tables_preserve_frames_and_reject_wrong_member(tmp_path):
    from quant_research_backtest_service.parquet_ledger import read_verified_tables
    frame = pd.DataFrame({'amount': [1.25, 2.75]})
    members = []
    for name in ('orders', 'cash'):
        path = tmp_path / (name + '.parquet')
        frame.to_parquet(path, index=False)
        members.append((name, path, sha256(path.read_bytes()).hexdigest()))
    loaded = read_verified_tables(iter(members))
    assert list(loaded) == ['orders', 'cash']
    for item in loaded.values():
        pd.testing.assert_frame_equal(item, frame, check_exact=True)
    with pytest.raises(ValueError, match='dividend_review_table_digest_differs'):
        read_verified_tables([members[0], ('cash', members[1][1], '0' * 64)])
