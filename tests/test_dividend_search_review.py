from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_research import summarize
from quant_research_signal_runtime import dividend_search_review as reviewer
from quant_research_signal_runtime.dividend_search_review import (
    COHORTS, SCENARIOS, TABLES, attribution_sources, calendar_sensitivity, dual_path_evaluate, evaluate,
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


@pytest.mark.parametrize(('annual', 'drawdown', 'expected', 'route'), [
    (.08, .17, True, 'drawdown_first'),
    (.10, .205, True, 'return_first'),
    (.07999999999, .17, False, None),
    (.09999999999, .205, False, None),
    (.10, .20500000001, False, None),
    (.08, .17000000001, False, None),
])
def test_dsv03_two_routes_use_unrounded_normal_continuous_values(annual, drawdown, expected, route):
    candidate, reference = books()
    candidate['normal', 'continuous'].update(annual_return=annual, max_drawdown=drawdown,
                                              net_cash=0, sharpe=None)
    candidate['high_cost', 'continuous'] = {'status': 'unavailable', 'reason': 'stress'}
    candidate['normal', '2020'] = {'status': 'unavailable', 'reason': 'annual'}
    result = dual_path_evaluate(candidate, reference)
    assert result['passed'] is expected
    if route:
        assert result['routes'][route] is True
    assert not evaluate(candidate, reference)['historical_gate_passed']


def test_dsv03_two_routes_require_verified_comparator_and_candidate():
    candidate, reference = books()
    candidate['normal', 'continuous'] = {'status': 'unavailable', 'reason': 'no account'}
    assert dual_path_evaluate(candidate, reference)['passed'] is None
    candidate, reference = books()
    reference['normal', 'continuous'] = {'status': 'unavailable', 'reason': 'no account'}
    assert dual_path_evaluate(candidate, reference)['passed'] is None


def test_active_comparator_must_be_declared_once_and_present_as_a_frozen_control():
    definition = {"controls": ["control_DSF01", "control_DSF02"]}
    frozen = "- 主动基准复现角色：`control_DSF01`\n".encode()
    assert frozen_active_control(b"old freeze", definition) is None
    assert frozen_active_control(frozen, definition) == "control_DSF01"
    with pytest.raises(ValueError, match="duplicate_active_control"):
        frozen_active_control(frozen * 2, definition)
    with pytest.raises(ValueError, match="invalid_active_control"):
        frozen_active_control(frozen.replace(b"control_DSF01", b"control_DSF03"), definition)


def test_frozen_historical_reference_requires_a_unique_pinned_registration_and_control():
    role = "- 主动基准复现角色：`control_DSX01`\n".encode()
    key = "a_share_dividend_income/historical-research-reference/next"
    cert = f"- 主动基准证书：`{key}` `{'a' * 64}`\n".encode()
    definition = {"controls": ["control_DSX01"]}
    assert reviewer.frozen_active_comparison(role, definition) == {
        "batch_role": "control_DSX01", "reference_sha256": reviewer.ACTIVE_REFERENCE_SHA}
    assert reviewer.frozen_active_comparison(role + cert, definition) == {
        "batch_role": "control_DSX01", "reference_key": key, "reference_sha256": "a" * 64}
    for bad in (cert, role + cert * 2, role + cert.replace(b"a" * 64, b"b" * 63),
                role + cert.replace(b"historical-research-reference", b"invalid")):
        with pytest.raises(ValueError, match="invalid_reference_declaration"):
            reviewer.frozen_active_comparison(bad, definition)


def test_dsv03_criteria_requires_exact_single_line_and_registered_reference():
    comparison = {'batch_role': 'control_DSX01', 'reference_key': 'registered', 'reference_sha256': 'a' * 64}
    marker = (reviewer.DUAL_PATH_MARKER + '\n').encode()
    assert reviewer.frozen_research_criteria(marker, comparison) == reviewer.DUAL_PATH_CRITERIA
    assert reviewer.frozen_research_criteria(b'old freeze', comparison) is None
    for bad, reference in ((marker * 2, comparison), (b' ' + marker, comparison),
                           (marker.replace(b'v1', b'v2'), comparison),
                           (marker, {'batch_role': 'control_DSX01', 'reference_sha256': 'a' * 64})):
        with pytest.raises(ValueError, match='invalid_research_criteria'):
            reviewer.frozen_research_criteria(bad, reference)


def test_registered_reference_pins_real_candidate_books_and_preserves_original_market_attribution(tmp_path, monkeypatch):
    def persist(data):
        raw = json.dumps(data).encode()
        digest = sha256(raw).hexdigest()
        (tmp_path / digest).write_bytes(raw)
        return {"sha256": digest, "bytes": len(raw)}

    role, key = "DSV03", "a_share_dividend_income/historical-research-reference/next"
    session = "a_share_dividend_income/session"
    rows, accounts = [], []
    for scenario in SCENARIOS:
        for cohort in COHORTS:
            row = dict(role=role, scenario=scenario, cohort=cohort, status="verified", audit={"status":"passed"})
            rows.append(row)
            files = {"audit.json": persist(row)["sha256"], **{f"{name}.parquet": "a" * 64 for name in TABLES}}
            accounts.append({**row, "evidence": [{"path": f"{role}/{scenario}/{cohort}/{name}", "sha256": sha}
                                                  for name, sha in files.items()]})
    artifact = {"sha256": "b" * 64, "bytes": 90}
    manifest = dict(accounts=accounts, evaluation={"accounts": rows}, artifact_ref=artifact, run_id="example-run")
    certificate = dict(schema="dividend_historical_comparison_reference_v1", status=reviewer.REFERENCE_STATUS,
                       lane="a_share_dividend_income", study="original", session=session, environment="engineering",
                       research_reference_role=role, fixed_passive_role="base", fixed_passive_instrument="510880.SH",
                       service_receipt=persist({}), frozen_definition={"sha256": "c" * 64}, ledger_artifact=artifact,
                       study_run="example-run", release_sha256="d" * 64, previous_active_reference_sha256=reviewer.ACTIVE_REFERENCE_SHA,
                       qualified_roles={role: {"preregistered_role": "candidate", "gate": {"historical_gate_passed": True}}})
    registered = dict(schema="dividend_active_historical_reference_registration_v1", status=reviewer.REFERENCE_STATUS,
                      source="independent_engineering_service", study="original", session=session, role=role,
                      prior_reference_sha256=reviewer.ACTIVE_REFERENCE_SHA, result_ref=persist(certificate))
    comparison = dict(batch_role="control_DSX01", reference_key=key, reference_sha256=registered["result_ref"]["sha256"])
    def get(kind, record_key):
        if (kind, record_key) != ("operational_review", key):
            raise KeyError(record_key)
        return registered, "registration-revision"

    archive = SimpleNamespace(object_path=lambda sha: tmp_path / sha)
    central = SimpleNamespace(get=get, resolve=archive.object_path)
    signed_definition = {"candidates": [role]}
    market = {"input_zip_sha256": "market", "packet_sha256": "packet"}
    monkeypatch.setattr(reviewer, "signed_evidence", lambda *args: (manifest, signed_definition, b"", market))
    def lineage(_store, old, new):
        assert new is market
        if old is market:
            return None
        assert old == {"input_zip_sha256": reviewer.PARENT_ZIP, "packet_sha256": reviewer.PARENT_PACKET}
        return {"new_stock_codes": ["600938.SH"]}
    monkeypatch.setattr(reviewer, "review_market_lineage", lineage)
    result, proof = reviewer.active_reference_books(archive, comparison, market, central=central)
    assert len(result) == 32 and proof["role"] == role and proof["reference_key"] == key
    assert proof["market_lineage"]["new_stock_codes"] == ["600938.SH"]
    with pytest.raises(KeyError):
        reviewer.active_reference_books(archive, {**comparison, "reference_key": key + "-missing"}, central=central)
    with pytest.raises(ValueError, match="reference_registration_differs"):
        reviewer.active_reference_books(archive, {**comparison, "reference_sha256": "f" * 64}, central=central)
    with pytest.raises(ValueError, match="reference_candidate_differs"):
        registered["role"] = "other"
        reviewer.active_reference_books(archive, comparison, central=central)
    registered["role"] = role
    signed_definition["candidates"] = []
    with pytest.raises(ValueError, match="reference_signed_role_differs"):
        reviewer.active_reference_books(archive, comparison, central=central)
    (tmp_path / comparison["reference_sha256"]).write_bytes(b"{}")
    with pytest.raises(ValueError, match="reference_certificate_differs"):
        reviewer.active_reference_books(archive, comparison, central=central)


def test_report_names_registered_reference_without_changing_legacy_description():
    candidate, base = books()
    for frames in (candidate, base):
        for cell in frames.values():
            cell["calendar_cagr"] = .06
    def nested(frames):
        return {scenario: {cohort: frames[scenario, cohort] for cohort in COHORTS} for scenario in SCENARIOS}
    verdict = evaluate(candidate, base)
    verdict.update(primary_joint_passed=True, natural_year_sensitivity={"gap": .03, "at_least_2pp": True},
                   versus_passive=evaluate(candidate, base), versus_mechanism_control=None)
    active = {"batch_role": "control_DSX01", "books_matched": 32, "tables_per_book": 8, "run_id": "old-run"}
    report = dict(run_id="new-run", base_books_matched=32, candidates={"DSX01":verdict}, controls=[active["batch_role"]],
                  accounts={"base": nested(base), "DSX01": nested(candidate), active["batch_role"]: nested(base)}, explanations={})
    legacy = reviewer.markdown({**report, "active_reference": {**active, "role": "control_DSD01"}})
    assert "主动基准为固定六槽" in legacy and "D 批签名角色 `control_DSD01`" in legacy
    dynamic = {**active, "role":"DSV03", "reference_key":"central-key", "reference_sha256":"b"*64}
    result = reviewer.markdown({**report, "active_reference": dynamic})
    assert "`DSV03`" in result and "`central-key`" in result and "b" * 64 in result
    assert "固定六槽" not in result and "相对 510880" in result
    verdict['research_gate'] = {'passed': False, 'annual_return_gap': 0.01,
                                'drawdown_improvement': 0.01,
                                'routes': {'drawdown_first': False, 'return_first': False}}
    updated = reviewer.markdown({**report, 'active_reference': dynamic,
                                 'research_criteria': reviewer.DUAL_PATH_CRITERIA})
    assert '双路径研究判定' in updated and '原 13 项' in updated
    assert '| DSX01 |' in updated and '| 通过 | 未通过 |' in updated
    assert '不构成生产采用' in updated
    table = next(i for i, line in enumerate(updated.splitlines()) if line.startswith('| 候选或对照 |'))
    lines = updated.splitlines()
    assert lines[table].count('|') == lines[table + 1].count('|') == lines[table + 2].count('|')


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
