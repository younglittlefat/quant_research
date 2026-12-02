from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from threading import Event, current_thread
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import canonical_hash
from quant_research.lanes.dividend_income import DividendIncomeResearch, DividendTargets, LANE
from quant_research.markets.book import CashMarket
from quant_research.markets.cash_account import replay
from quant_research.markets.trading_units import BOARD
from quant_research_backtest_service import dividend_first_round as mixed
from quant_research_backtest_service import dividend_search as search
from quant_research_backtest_service import parquet_ledger
from quant_research_backtest_service.protocol import canonical_bytes, parse_json


def test_account_ledger_reads_preserve_order_errors_and_decode_on_the_caller(tmp_path, monkeypatch):
    names = mixed.TABLES
    frames = {name: pd.DataFrame({"row": [i]}) for i, name in enumerate(names)}
    for name, frame in frames.items():
        parquet_ledger.write_ledger(tmp_path / (name + ".parquet"), frame)
    second = Event()
    caller = current_thread()
    original_read, original_decode = Path.read_bytes, pd.read_parquet
    def read(path):
        if path.stem == names[0]:
            assert second.wait(3)
        if path.stem == names[1]:
            second.set()
        assert current_thread() != caller
        return original_read(path)
    def decode(*args, **kwargs):
        assert current_thread() == caller
        return original_decode(*args, **kwargs)
    monkeypatch.setattr(Path, "read_bytes", read)
    monkeypatch.setattr(pd, "read_parquet", decode)
    observed = []
    for name, frame, raw in parquet_ledger.read_ledgers(tmp_path, names):
        observed.append(name)
        pd.testing.assert_frame_equal(frame, frames[name], check_exact=True)
        assert raw == original_read(tmp_path / (name + ".parquet"))
    assert tuple(observed) == names

    # Later I/O failure must not mask a decoding failure earlier in the published order.
    (tmp_path / (names[1] + ".parquet")).write_bytes(b"invalid parquet")
    (tmp_path / (names[2] + ".parquet")).unlink()
    from pyarrow.lib import ArrowInvalid
    rows = parquet_ledger.read_ledgers(tmp_path, names)
    assert next(rows)[0] == names[0]
    with pytest.raises(ArrowInvalid):
        next(rows)
    frames[names[1]].to_parquet(tmp_path / (names[1] + ".parquet"), index=False)
    with pytest.raises(FileNotFoundError):
        list(parquet_ledger.read_ledgers(tmp_path, names))


@pytest.mark.parametrize("batch,observer_name", [
    ("round-a", "SearchFormations"), ("round-b", "BroaderFormations"), ("round-c", "SectorFormations"),
    ("round-a-r1", "SearchFormations"), ("round-b-r1", "BroaderFormations"), ("round-c-r1", "SectorFormations"),
    ("round-d", "IncomeRiskFormations"), ("round-f", "ChallengerFormations"),
    ("round-g", "DividendCompetitionFormations"), ("round-h", "DividendCalendarIncomeFormations"),
    ("round-i", "DividendSectorLeadershipFormations"),
    ("round-j", "DividendIntramonthFormations"),
    ("round-k", "DividendCapitalQualityFormations"),
    ("round-l", "DividendRelativeValueFormations"),
    ("round-m", "DividendProfitLeaderFormations"),
    ("round-n", "DividendLeaderConfirmationFormations"),
    ("round-o", "DividendIndexIncomeFormations"),
    ("round-m-r3", "DividendProfitLeaderFormations"),
    ("round-n-r3", "DividendLeaderConfirmationFormations"),
    ("round-p-r3", "DividendSleeveLeadershipFormations"),
    ("round-q", "DividendGrowthBudgetFormations"),
    ("round-r", "DividendTrendDiversificationFormations"),
    ("round-t", "DividendCoreRiskBudgetFormations"),
    ("round-u", "DividendCashCoverageFormations"),
    ("round-v", "DividendDefensiveDiversificationFormations"),
    ("round-w", "DividendTrailingRiskFormations"),
    ("round-z", "DividendFrontierZFormations"),
    ("round-y", "DividendFrontierYFormations"),
    ("round-x", "DividendFrontierFormations"),
])
def test_batch_definition_and_card_are_checked_and_no_result_can_be_injected(batch, observer_name, monkeypatch):
    frontier = batch in ("round-x", "round-z", "round-y",)
    revised_leader_source = frontier or batch.endswith("-r3") or batch in (
        "round-q", "round-r", "round-t", "round-u", "round-v", "round-w",
    )
    challenger = revised_leader_source or batch in (
        "round-f", "round-g", "round-h", "round-i", "round-j", "round-k", "round-l", "round-m", "round-n", "round-o",
    )
    report = "dividend-active-challenger-20261201" if challenger else "dividend-advantage-search-20261201"
    if frontier:
        report = "dividend-frontier-20261202"
    docs = Path(__file__).resolve().parents[1] / "reports" / report / batch
    data = {}

    def ref(path):
        content = path.read_bytes()
        digest = sha256(content).hexdigest()
        data[digest] = path
        return dict(sha256=digest, bytes=len(content))

    class Store:
        resolve = staticmethod(data.__getitem__)

    definition = parse_json((docs / "definition.json").read_bytes())
    revised_source = batch.endswith("-r1") or batch == "round-d" or challenger
    market = search.REVISED_MARKET if revised_source else (mixed.INPUT, mixed.PACKET)
    other = (mixed.INPUT, mixed.PACKET) if revised_source else search.REVISED_MARKET
    if batch in ("round-m", "round-n", "round-o"):
        market, other = search.LEADER_MARKET, search.REVISED_MARKET
    if revised_leader_source:
        market, other = search.CORRECTED_LEADER_MARKET, search.LEADER_MARKET
    assert market[0] != other[0] and market[1] != other[1]
    execution = dict(input_zip_sha256=market[0], packet_sha256=market[1],
                     definition_ref=ref(docs / "definition.json"), freeze_ref=ref(docs / "freeze.md"))
    roles = [*definition["candidates"], "base", *definition["controls"]]
    study = definition["study_id"]
    plan = dict(task_id=study, trial_id=study + ":batch", lane=LANE, definition_sha256=execution["definition_ref"]["sha256"],
                plan_revision=canonical_hash(execution), accounts=mixed.matrix(roles), execution=execution)
    assert search.approved_roles(Store(), plan) == roles and len(plan["accounts"]) == 352
    with pytest.raises(ValueError):
        search.validate_definition(dict(definition, targets=[{"weight": 1}]))
    with pytest.raises(ValueError):
        search.validate_definition(dict(definition, candidates=definition["candidates"][::-1]))
    with pytest.raises(ValueError, match="unapproved_dividend_search_contract"):
        search.validate_definition(dict(definition, study_id=(study[:-3] if batch.endswith("-r1") else study + "-r1")))
    with pytest.raises(ValueError):
        search.validate_definition(dict(definition, freeze_sha256=(
            search.BROAD_POOL if batch == "round-a" else search.NARROW_POOL)))
    for field, value in (("accounts", plan["accounts"][:-1]), ("trial_id", study + ":other")):
        with pytest.raises(ValueError):
            search.approved_roles(Store(), {**plan, field: value})
    swapped = deepcopy(plan)
    swapped["execution"]["freeze_ref"] = execution["definition_ref"]
    with pytest.raises(ValueError):
        search.approved_roles(Store(), swapped)
    replay_hook, verify_hook = search.runner(Store(), None, plan)
    for source, packet in ((other[0], market[1]), (market[0], other[1]), other):
        injected = dict(execution, input_zip_sha256=source, packet_sha256=packet)
        with pytest.raises(ValueError, match="dividend_search_market_differs"):
            search.approved_roles(Store(), dict(plan, execution=injected, plan_revision=canonical_hash(injected)))
        with pytest.raises(ValueError, match="dividend_search_execution_differs"):
            replay_hook(injected, None)
        with pytest.raises(ValueError, match="dividend_search_execution_differs"):
            verify_hook(injected, None, None)

    @contextmanager
    def inputs(_archive, source, *, approved):
        assert approved == market
        assert source == {"input_zip_sha256": market[0], "packet_sha256": market[1]}
        yield docs

    def signals(root, observer):
        assert root == docs and observer.__name__ == observer_name
        if batch in ("round-j", "round-w"):
            return pd.DataFrame([(role, code, day, 1., 0) for role in roles for day in calendar],
                                columns=["role", "ts_code", "formation_date", "target_weight", "priority"]), {}
        return pd.DataFrame({"role": roles, "ts_code": code, "formation_date": "2019-12-31"}), {}

    code = "fixture"
    calendar = pd.date_range("2019-12-31", periods=84, freq=pd.offsets.MonthEnd())
    monkeypatch.setattr(mixed, "inputs", inputs)
    monkeypatch.setattr(mixed, "_signals", signals)
    monkeypatch.setattr(search, "DividendIncomeResearch",
                        lambda *_: SimpleNamespace(market=SimpleNamespace(codes={code}, calendar=calendar), packet={}))
    with search.prepared_adapter(Store(), execution, roles) as adapter:
        assert list(adapter.packet["targets"].role.drop_duplicates()) == roles
    if batch == "round-l":
        code = "511010.SH"
        with pytest.raises(ValueError, match="unexpected_dividend_observation_bond_target"):
            with search.prepared_adapter(Store(), execution, roles):
                pytest.fail("observation-only ETF targeted for trading")


def test_intramonth_dates_keep_monthly_anchors_and_exact_control_streams():
    monthly = pd.date_range("2019-12-31", periods=84, freq=pd.offsets.MonthEnd())
    extra = pd.Timestamp("2020-01-10")
    calendar = monthly.union([extra])
    roles = ["base", *(f"DSJ{i:02}" for i in range(1, 6)), *(f"control_DSJ{i:02}" for i in range(1, 6))]
    fields = ["role", "formation_date", "ts_code", "target_weight", "priority"]
    targets = pd.DataFrame([(role, day, "510880.SH", 1., 0) for role in roles for day in monthly], columns=fields)
    changed = pd.DataFrame([(role, extra, "510880.SH", .5, 0) for role in
                            ("DSJ02", "control_DSJ04", "control_DSJ05")], columns=fields)
    valid = pd.concat([targets, changed], ignore_index=True)
    days = set(monthly)
    search.check_intramonth_calendar(valid, days, calendar)
    for invalid, reason in (
        (valid.drop(1), "formation_calendar_differs"),
        (valid.assign(formation_date=valid.formation_date.replace(extra, pd.Timestamp("2020-01-11"))), "formation_calendar_differs"),
        (pd.concat([valid, changed.iloc[[0]]]), "duplicate_dividend_intramonth_targets"),
        (pd.concat([valid, changed.iloc[[0]].assign(role="control_DSJ01")]), "formation_calendar_differs"),
        (pd.concat([targets, changed.assign(target_weight=1.)]), "repeated_dividend_intramonth_target"),
        (pd.concat([targets, changed.iloc[:2]]), "control_targets_differ"),
    ):
        with pytest.raises(ValueError, match=reason):
            search.check_intramonth_calendar(invalid, days, calendar)


def test_trailing_risk_uses_trading_fridays_only_for_the_weekly_candidate():
    monthly = pd.date_range("2019-12-31", periods=84, freq=pd.offsets.MonthEnd())
    thursday, friday = pd.Timestamp("2020-01-09"), pd.Timestamp("2020-01-10")
    calendar = monthly.union([thursday, friday])
    candidates = search.CANDIDATES[search.TRAILING_RISK]
    roles = ["base", *candidates, *(f"control_{role}" for role in candidates)]
    fields = ["role", "formation_date", "ts_code", "target_weight", "priority"]
    targets = pd.DataFrame([(role, day, "510880.SH", 1., 0) for role in roles for day in monthly], columns=fields)
    extra = pd.DataFrame([("DSW05", friday, "510880.SH", .25, 1),
                          ("DSW05", friday, "601398.SH", .25, 0),
                          ("control_DSW02", thursday, "510880.SH", .5, 0)], columns=fields)
    days = set(monthly)
    search.check_intramonth_calendar(pd.concat([targets, extra]), days, calendar, family=search.TRAILING_RISK)
    for invalid, reason in (
        (extra.replace(friday, thursday), "weekly_calendar_differs"),
        (extra.replace("DSW05", "control_DSW01"), "formation_calendar_differs"),
        (extra.replace("DSW05", "control_DSW05"), "formation_calendar_differs"),
        (extra.assign(priority=[0, 1, 0]), "target_order_differs"),
    ):
        with pytest.raises(ValueError, match=reason):
            search.check_intramonth_calendar(pd.concat([targets, invalid]), days, calendar,
                                           family=search.TRAILING_RISK)


def test_revised_market_opening_requires_the_bound_packet_and_first_round_remains_pinned(tmp_path):
    source = tmp_path / "market.zip"
    packet = b'{"revision":1}'
    with ZipFile(source, "w") as frozen:
        frozen.writestr("prepared/manifest.json", packet)
    zip_sha, packet_sha = sha256(source.read_bytes()).hexdigest(), sha256(packet).hexdigest()

    class Store:
        def resolve(self, digest):
            assert digest == zip_sha
            return source

    execution = dict(input_zip_sha256=zip_sha, packet_sha256=packet_sha)
    with mixed.inputs(Store(), execution, approved=(zip_sha, packet_sha)) as root:
        assert (root / "prepared/manifest.json").read_bytes() == packet
    with pytest.raises(ValueError, match="first_round_inputs_differ"):
        with mixed.inputs(Store(), execution):
            pytest.fail("first round accepted revised source")
    wrong = "0" * 64
    with pytest.raises(ValueError, match="first_round_manifest_differs"):
        with mixed.inputs(Store(), dict(execution, packet_sha256=wrong), approved=(zip_sha, wrong)):
            pytest.fail("extracted manifest differed from the approved digest")


@pytest.mark.parametrize("scenario,delay", [("normal", 1), ("delayed", 2)])
def test_research_role_targets_match_actual_cash_account_requests_and_delay(scenario, delay):
    calendar = pd.DatetimeIndex(["2019-12-31", "2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"])
    codes = ["600000.SH", "510880.SH"]
    prices = np.array([[10., 4.]] * len(calendar))
    market = CashMarket(calendar, codes, {codes[0]}, dict(open=prices, close=prices, pre_close=prices,
        volume=np.full_like(prices, 1000000.), adv20=np.full_like(prices, 1e9), up_limit=prices*1.1,
        down_limit=prices*.9), [], [], set(), {}, {})
    targets = pd.DataFrame({"formation_date": calendar[[0, 2]], "ts_code": codes,
                            "target_weight": [.6, .7], "priority": [0, 0]})
    row = dict(role="DSS01", cohort="2020", scenario=scenario)
    ledgers = replay(market, DividendTargets(targets), initial_cash=1e6, delay=delay, dividend_income=True,
                     execution_units=BOARD, start="20200101", end="20201231")
    assert search.evaluate(row, ledgers, targets, calendar)["status"] == "verified"
    altered = targets.copy()
    altered.loc[0, "target_weight"] = .55
    with pytest.raises(AssertionError):
        search.evaluate(row, ledgers, altered, calendar)
    other_scenario = "normal" if scenario == "delayed" else "delayed"
    with pytest.raises(AssertionError):
        search.evaluate({**row, "scenario": other_scenario}, ledgers, targets, calendar)
    # An order at the correct price and with a matching request still cannot trade on formation day.
    shifted = {**ledgers}
    for name in ("targets", "orders"):
        shifted[name] = ledgers[name].assign(trade_date=ledgers[name].formation)
    with pytest.raises(AssertionError):
        search.check_orders(row, shifted, targets, calendar)


def test_batch_reuses_only_identical_ordered_ordinary_targets_and_verifies_every_ledger(tmp_path, monkeypatch):
    days = pd.DatetimeIndex(["2019-12-31", "2020-01-02", "2020-01-03"])
    target = pd.DataFrame(dict(formation_date=[days[0]] * 2, ts_code=["A", "B"],
                               target_weight=[.4, .6], priority=[0, 1]))
    roles = ("ordinary", "alias", "priority", "weight", "base", "DIV03")
    adapter = DividendIncomeResearch.__new__(DividendIncomeResearch)
    frames = [target, target.copy(), target.assign(priority=[1, 0]), target.assign(target_weight=[.39, .6]),
              target, target]
    adapter.packet = {"targets": pd.concat([frame.assign(role=role) for role, frame in zip(roles, frames)],
                                           ignore_index=True)}
    adapter.market = CashMarket(days, ["A", "B"], set(), {}, [], [], set(), {}, {})
    monkeypatch.setattr(mixed, "SCENARIOS", {"normal": (1., 1, 1_000_000.)})
    monkeypatch.setattr(mixed, "COHORTS", ("2020",))
    physical, audited = [], []
    def account(_adapter, row, _target, *, run=None):
        assert callable(run)
        physical.append(row["role"])
        return {key: pd.DataFrame({"marker": [row["role"]]}) for key in mixed.TABLES}
    def evaluate(row, ledgers, _target, _calendar):
        assert ledgers["orders"].marker.item() == ("ordinary" if row["role"] == "alias" else row["role"])
        audited.append(row["role"])
        return {**row, "status": "verified"}
    monkeypatch.setattr(mixed, "_account", account)
    receipt = mixed.replay_accounts(adapter, roles, {}, tmp_path, accept_gap=mixed.liquidation_gap)
    assert physical == ["ordinary", "priority", "weight", "base", "DIV03"]
    receipt = parse_json(canonical_bytes(receipt))
    work = receipt["replay_work"]
    assert work["reused_accounts"] == 1
    assert work["ledger_files"] == len(roles) * len(mixed.TABLES)
    assert set(work["owner_work"]) == set(physical)
    assert work["owner_work"]["ordinary"]["fresh_accounts"] == 1
    assert work["owner_work"]["ordinary"]["reused_accounts_by_role"] == {"alias": 1}
    assert work["owner_work"]["ordinary"]["ledger_write_seconds"] > 0
    def verify(receipt):
        return mixed.verify_accounts(adapter, roles, {}, tmp_path, receipt, accept_gap=mixed.liquidation_gap,
                                     evaluate=evaluate, scope="fixture", audit_version="fixture")
    result = verify(receipt)
    assert audited == list(roles)
    a, b = result["accounts"][:2]
    assert a["computation_id"] == b["computation_id"] and a["evidence"][1:] != b["evidence"][1:]
    older = deepcopy(receipt)
    del older["replay_work"]["owner_work"]
    assert verify(older)["evaluation"]["replay_work"] == older["replay_work"]
    changed = deepcopy(receipt)
    changed["replay_work"]["owner_work"]["ordinary"]["reused_accounts_by_role"] = {"priority": 1}
    with pytest.raises(ValueError, match="dividend_replay_owner_work_differs"):
        verify(changed)
    path = tmp_path / "alias/normal/2020/accounting.parquet"
    pd.DataFrame({"marker": ["different"]}).to_parquet(path, index=False)
    with pytest.raises(ValueError, match="dividend_shared_account_evidence_differs"):
        verify(receipt)
