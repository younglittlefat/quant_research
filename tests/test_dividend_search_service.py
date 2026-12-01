from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from threading import Event, current_thread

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
from quant_research_backtest_service.protocol import parse_json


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


@pytest.mark.parametrize("batch", ["round-a", "round-b", "round-c"])
def test_batch_definition_and_card_are_checked_and_no_result_can_be_injected(batch):
    docs = Path(__file__).resolve().parents[1] / "reports/dividend-advantage-search-20261201" / batch
    data = {}

    def ref(path):
        content = path.read_bytes()
        digest = sha256(content).hexdigest()
        data[digest] = path
        return dict(sha256=digest, bytes=len(content))

    class Store:
        resolve = staticmethod(data.__getitem__)

    definition = parse_json((docs / "definition.json").read_bytes())
    execution = dict(input_zip_sha256=mixed.INPUT, packet_sha256=mixed.PACKET,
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
    assert receipt["replay_work"]["reused_accounts"] == 1
    assert receipt["replay_work"]["ledger_files"] == len(roles) * len(mixed.TABLES)
    def verify(receipt):
        return mixed.verify_accounts(adapter, roles, {}, tmp_path, receipt, accept_gap=mixed.liquidation_gap,
                                     evaluate=evaluate, scope="fixture", audit_version="fixture")
    result = verify(receipt)
    assert audited == list(roles)
    a, b = result["accounts"][:2]
    assert a["computation_id"] == b["computation_id"] and a["evidence"][1:] != b["evidence"][1:]
    path = tmp_path / "alias/normal/2020/accounting.parquet"
    pd.DataFrame({"marker": ["different"]}).to_parquet(path, index=False)
    with pytest.raises(ValueError, match="dividend_shared_account_evidence_differs"):
        verify(receipt)
