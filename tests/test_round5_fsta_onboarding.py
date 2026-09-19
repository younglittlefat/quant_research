import importlib.util
from pathlib import Path

import pytest

from quant_research.continuity.contracts import validate_mandate
from quant_research.core.experiment import EvidenceError


ROOT = Path(__file__).resolve().parents[1]
ONBOARDING = ROOT / "tools/research/round5-onboarding"
SOURCE_ID = "1847067567812d81242b8d5871308f0ebffa5bdec258baa2d8c61ae95ec08433"


def load(name):
    spec = importlib.util.spec_from_file_location("round5_fsta_" + name, ONBOARDING / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def base_receipt():
    return {
        "assets": ["000166.SZ", "600030.SH"],
        "sessions": 2288,
        "first_session": "2017-01-03",
        "last_session": "2026-06-09",
        "formations": 113,
        "target_rows": 8626,
        "max_gross": 1.0,
        "source_identities": {"fsta": SOURCE_ID},
        "snapshot_manifest": {"path": "D:/fixture/fsta/manifest.json", "sha256": "0" * 64},
        "account_replays": 0,
    }


def comparison(gap=0.02, volatility=-0.001, drawdown=-0.001):
    return {
        "annual_return_gap": gap,
        "volatility_increment": volatility,
        "drawdown_increment": drawdown,
        "candidate": {"sharpe": 0.5},
        "control": {"sharpe": 0.3},
    }


def test_research_base_is_a_valid_comparison_role_without_role_promotion(tmp_path):
    contract = load("fsta_contract")
    mandate = contract.build_mandate(ROOT, tmp_path, base_receipt())
    validate_mandate(mandate, ROOT)
    assert mandate["target"] == "research_base"
    assert set(mandate["benchmarks"]) == {"research_base"}
    assert mandate["benchmarks"]["research_base"]["strategy_id"] == contract.BASE_ID
    assert mandate["execution"]["deployment_allowed"] is False
    assert all(value is None for value in mandate["budget"].values())
    assert mandate["statistics"]["legacy_exposed_family_size"] == 15
    assert "descriptive_exploratory" in mandate["statistics"]["round5_family_status"]


def test_unknown_target_role_is_still_rejected(tmp_path):
    contract = load("fsta_contract")
    mandate = contract.build_mandate(ROOT, tmp_path, base_receipt())
    mandate["target"] = "historical_research_base"
    mandate["benchmarks"]["historical_research_base"] = mandate["benchmarks"].pop("research_base")
    with pytest.raises(EvidenceError, match="invalid replacement target"):
        validate_mandate(mandate, ROOT)


def test_descriptive_native_evidence_keeps_confirmation_and_deployment_closed():
    bridge = load("fsta_qualification")
    comparisons = {name: comparison() for name in bridge.REQUIRED_COMPARISONS}
    audits = {name: {"status": "passed"} for name in bridge.NATIVE_ROLES}
    evidence = bridge.descriptive_evidence(
        comparisons=comparisons,
        audits=audits,
        capacity={"adv_coverage": 1.0, "max_adv_participation": 0.01},
        interventions=113,
        qualified_formations=113,
        formation_count=113,
        source={"point_in_time_certified": True, "first_vintage_certified": True},
    )
    result = bridge.assess_native(evidence)
    assert result["economic_gate_passed"] is True
    assert result["checks"]["execution"] is True
    assert result["checks"]["capacity"] is True
    assert result["checks"]["multiplicity"] is False
    assert result["checks"]["independent_sample"] is False
    assert result["eligible"] is False
    assert result["deployment_allowed"] is False


def test_generic_accounts_cannot_bypass_fourteen_role_bridge():
    bridge = load("fsta_qualification")
    result = bridge.qualify({"config": {"policy_sha256": bridge._policy_identity()}})
    assert result["eligible"] is False
    assert result["checks"]["execution"] is False
    assert "fourteen-role" in result["limitations"][0]
