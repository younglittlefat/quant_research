from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import canonical_hash
from quant_research.lanes.dividend_income import DividendTargets, LANE
from quant_research.markets.book import CashMarket
from quant_research.markets.cash_account import replay
from quant_research.markets.trading_units import BOARD
from quant_research_backtest_service import dividend_first_round as mixed
from quant_research_backtest_service import dividend_search as search
from quant_research_backtest_service.protocol import parse_json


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
