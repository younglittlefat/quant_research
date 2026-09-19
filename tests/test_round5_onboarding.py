import importlib.util
import json
from pathlib import Path
import zipfile

import pytest

from quant_research.core.experiment import EvidenceError


ROOT = Path(__file__).resolve().parents[1]
ONBOARDING = ROOT / "tools/research/round5-onboarding"


def load(name):
    spec = importlib.util.spec_from_file_location("round5_" + name, ONBOARDING / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_drafts_preserve_lane_native_contracts_and_block_unsupported_initialization():
    contracts = load("contracts")
    drafts = contracts.validate_drafts(contracts.lane_drafts())
    fire = drafts["bank_fire_cashflow"]
    assert fire["replacement_target"] == "deployed"
    assert fire["base"]["initial_cash_cny"] == 50_000
    assert fire["execution"]["cashflow_stress"]["year_one_withdrawal_cny"] == 2_000
    assert len(fire["execution"]["required_account_roles"]) == 11
    emn = drafts["equity_market_neutral"]
    assert emn["base"]["frontier_anchor"] == "EMN42-B1"
    assert emn["replacement_target"] is None
    assert emn["base"]["control_is_replacement_base"] is False
    fsta = drafts["financial_sector_tactical_allocation"]
    assert fsta["replacement_target"] == "research_base"
    assert fsta["base"]["role"] == "research_base"
    assert fsta["base"]["initial_cash_cny"] == 100_000_000
    assert len(fsta["execution"]["required_account_roles"]) == 14
    assert fsta["execution"]["native_tables"] == [
        "daily_equity", "holdings", "trade_ledger", "frozen_targets", "formation_receipt"
    ]
    assert fsta["central_init_ready"] is True
    assert not fire["central_init_ready"] and not emn["central_init_ready"]


def test_provider_refuses_emn_before_reading_snapshots():
    provider = load("provider")
    with pytest.raises(EvidenceError, match="no certified onboarding Base provider"):
        provider.prepare({"lane": "equity_market_neutral", "config": {"lane": "equity_market_neutral"},
                          "execution": {"initial_cash": 1_000_000},
                          "window": {"start": "2022-01-04", "end": "2026-09-08"}})


@pytest.mark.parametrize("entry_key", ["entries", "tables"])
def test_archive_manifest_verification_checks_member_hashes(tmp_path, entry_key):
    prepare = load("prepare")
    payload = b"frozen table bytes"
    import hashlib
    manifest = {entry_key: {"daily": {"file": "daily.bin", "sha256": hashlib.sha256(payload).hexdigest(), "rows": 1}},
                "identity": {"lane": "fixture"}, "audit": {"status": "passed"}}
    path = tmp_path / "evidence.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("snapshot/manifest.json", json.dumps(manifest))
        archive.writestr("snapshot/daily.bin", payload)
    with zipfile.ZipFile(path) as archive:
        receipt = prepare._verify_manifest(archive, "snapshot/manifest.json")
    assert receipt["audit_status"] == "passed"
    assert receipt["tables"][0]["bytes"] == len(payload)


def test_restore_rejects_path_traversal(tmp_path):
    prepare = load("prepare")
    path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("snapshot/../escape", b"bad")
    with zipfile.ZipFile(path) as archive:
        with pytest.raises(EvidenceError, match="unsafe restored member"):
            prepare._restore_prefix(archive, "snapshot/", tmp_path / "out")


def test_cli_requires_explicit_workspace_and_output():
    prepare = load("prepare")
    with pytest.raises(SystemExit):
        prepare.parse_args([])
