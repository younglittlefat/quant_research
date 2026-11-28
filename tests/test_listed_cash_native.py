from copy import deepcopy
from datetime import date
from decimal import Decimal

import pytest

from engineering.listed_cash_fixture import DAYS, fixture_documents
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.listed_cash_runner import (
    _market_inputs, generate_native_signal, replay_cash_group, verify_cash_group,
)
from quant_research_backtest_service.protocol import ServiceError, parse_json
from test_backtest_service import ArchiveFixture


@pytest.mark.parametrize(("country", "treaty", "ending_nav", "fills"), [
    ("CN", False, "10067.13", [500, 1000]),
    ("US", False, "10069.68", [500, 7, 1007]),
    ("US", True, "10089.68", [500, 9, 1009]),
])
def test_native_cash_accounts_replay_from_frozen_source_and_audit(tmp_path, country, treaty, ending_nav, fills):
    archive = ArchiveFixture(tmp_path / "archive")
    definition, history, data = fixture_documents(country, treaty=treaty)
    source = {
        "schema": "qr-listed-cash-native-source-v1",
        "definition_ref": archive.save_input(definition),
        "history_ref": archive.save_input(history),
    }
    input_ref = archive.save_input({**data, "signal_ref": archive.save_input(source)})
    execution = {
        "schema": "qr-listed-cash-group-v1",
        "accounts": [{"role": "candidate", "cohort": "sample", "scenario": "normal",
                      "input_ref": input_ref, "signal_definition_sha256": canonical_hash(definition)}],
    }
    work = tmp_path / "work"
    work.mkdir()
    receipt = replay_cash_group(execution, work, archive, "0" * 64, native=True)
    review = verify_cash_group(execution, work, receipt, archive, "0" * 64, native=True)
    account = review["evaluation"]["accounts"][0]
    assert account["ending_nav"] == ending_nav
    assert account["currency"] == ("CNY" if country == "CN" else "USD")
    assert account["fills"] == len(fills)
    output = work / "account-0000"
    signal = parse_json((output / "approved_targets.json").read_bytes())
    decisions = signal["signal_evidence"]["decisions"]
    code = f"{country}-A"
    assert [decision["formation"] for decision in decisions] == [DAYS[1], DAYS[4], DAYS[5]]
    assert decisions[1]["scores"][code]["return_numerator"] == 0
    assert decisions[1]["scores"][code]["adjustments"] == ["SPLIT"]
    assert Decimal(decisions[2]["targets"][code]) == 0
    assert [row["quantity"] for row in parse_json((output / "fills.json").read_bytes())] == fills
    assert parse_json((output / "independent_audit.json").read_bytes())["passed"] is True


def test_late_revision_future_prices_and_future_listing_do_not_rewrite_pit_prefix():
    definition, history, market = fixture_documents("US")
    original = generate_native_signal({"definition": definition, "history": history, "market": market})
    newer = deepcopy(history)
    old = newer["closes"][0]
    newer["closes"].append({**old, "available_at": "2025-03-12T17:00:00-04:00", "close": "99",
                             "source_ref": "fixture later correction"})
    newer["listings"].append({
        "instrument_id": "US-NEW", "listed_from": "2025-03-12", "listing_visible_at": "2025-03-11T08:00:00-04:00",
        "last_trade_day": None, "last_trade_visible_at": None, "source_ref": "fixture future listing",
    })
    changed_market = deepcopy(market)
    changed_market["instruments"].append({"instrument_id": "US-NEW", "listed_from": "2025-03-12",
                                           "issuer_country": "US", "venue": "XNYS"})
    assert generate_native_signal({"definition": definition, "history": newer, "market": changed_market}) == original
    changed_market["sessions"] = market["sessions"][:3]
    prefix = generate_native_signal({"definition": definition, "history": history, "market": changed_market |
                                     {"instruments": market["instruments"]}})
    assert prefix["signal_evidence"]["decisions"] == original["signal_evidence"]["decisions"][:1]
    assert prefix["targets"] == original["targets"][:1]


def test_native_signal_rejects_unknown_vintage_price_split_and_post_delisting_hold(tmp_path):
    definition, history, market = fixture_documents("CN")
    bad_history = deepcopy(history)
    bad_history["closes"][1]["available_at"] = "2025-03-04T16:00:00+08:00"
    with pytest.raises(ValueError, match="CN-A: no authorized close observation visible"):
        generate_native_signal({"definition": definition, "history": bad_history, "market": market})
    bad_market = deepcopy(market)
    bad_market["splits"][0]["available_at"] = "2025-03-07T15:00:00+08:00"
    with pytest.raises(ValueError, match="SPLIT: execution split lacks PIT timing"):
        generate_native_signal({"definition": definition, "history": history, "market": bad_market})

    archive = ArchiveFixture(tmp_path / "archive")
    changed = deepcopy(market)
    last = next(row for row in changed["quotes"] if row["instrument_id"] == "CN-A" and row["day"] == DAYS[6])
    last["halted"] = True
    assert (date.fromisoformat(DAYS[6]), "CN-A") in _market_inputs(changed)["quotes"]
    changed["signal_ref"] = archive.save_input({
        "schema": "qr-listed-cash-native-source-v1", "definition_ref": archive.save_input(definition),
        "history_ref": archive.save_input(history),
    })
    run = {"schema": "qr-listed-cash-group-v1", "accounts": [{
        "role": "candidate", "cohort": "sample", "scenario": "normal",
        "input_ref": archive.save_input(changed), "signal_definition_sha256": canonical_hash(definition),
    }]}
    work = tmp_path / "work"
    work.mkdir()
    with pytest.raises(ValueError, match="CN-A: quote or position extends past last trade"):
        replay_cash_group(run, work, archive, "0" * 64, native=True)


def test_native_cash_requires_the_operators_frozen_dividend_publication(tmp_path):
    archive = ArchiveFixture(tmp_path / "archive")
    definition, history, market = fixture_documents("CN")
    del market["dividends"][0]["available_at"]
    market["signal_ref"] = archive.save_input({
        "schema": "qr-listed-cash-native-source-v1", "definition_ref": archive.save_input(definition),
        "history_ref": archive.save_input(history),
    })
    execution = {"schema": "qr-listed-cash-group-v1", "accounts": [{
        "role": "candidate", "cohort": "sample", "scenario": "normal",
        "input_ref": archive.save_input(market), "signal_definition_sha256": canonical_hash(definition),
    }]}
    work = tmp_path / "work"
    work.mkdir()
    with pytest.raises(ServiceError, match="native_dividend_publication_missing"):
        replay_cash_group(execution, work, archive, "0" * 64, native=True)
    assert not (work / "account-0000" / "signal-replay.log").exists()
