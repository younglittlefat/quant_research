"""Frozen FSTA qualification bridge for native fourteen-role evidence.

The bridge reports the original economic gates.  It does not turn the fully
viewed historical sample, or a new descriptive five-item campaign, into a
confirmatory family or a deployable strategy.
"""
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.lanes.fsta import FSTAResearch
from quant_research.lanes.fsta_definitions import POLICY


NATIVE_ROLES = tuple(row[0] for row in FSTAResearch.account_jobs)
SPLITS = ("2017_2019", "2020_2022", "2023_end")
REQUIRED_COMPARISONS = ("normal", "cost50", "delay", "reverse", "random", "recent_2y", *SPLITS)
REQUIRED_CHECKS = ("point_in_time", "execution", "capacity", "risk_exposure",
                   "negative_controls", "switching", "multiplicity", "independent_sample")


def _comparison(value, name):
    if not isinstance(value, dict) or "annual_return_gap" not in value:
        raise EvidenceError("continuity", "FSTA native qualification comparison is missing", comparison=name)
    return value


def _policy_identity():
    return canonical_hash(POLICY)


def descriptive_evidence(*, comparisons, audits, capacity, interventions,
                         qualified_formations, formation_count, source):
    """Build the bridge input for a viewed/descriptive campaign.

    Callers must supply metrics recomputed from the native accounts.  This
    helper deliberately fixes the family status to descriptive and supplies no
    path for claiming confirmation or deployment.
    """
    return {
        "roles": list(NATIVE_ROLES),
        "audits": audits,
        "comparisons": comparisons,
        "capacity": capacity,
        "interventions": interventions,
        "qualified_formations": qualified_formations,
        "formation_count": formation_count,
        "source": source,
        "family": {
            "status": "descriptive_exploratory",
            "legacy_exposed_family_size": 15,
            "new_confirmatory_family": None,
            "holm_adjusted_p": None,
        },
        "sample_status": "historically viewed or new descriptive evidence; not independent prospective confirmation",
    }


def assess_native(evidence, *, expected_policy_sha256=None):
    """Apply the old FSTA gates without granting a new confirmation family."""
    if expected_policy_sha256 not in (None, _policy_identity()):
        raise EvidenceError("continuity", "FSTA qualification policy identity changed")
    if not isinstance(evidence, dict):
        raise EvidenceError("continuity", "FSTA native qualification evidence is missing")
    roles = evidence.get("roles", [])
    audits = evidence.get("audits", {})
    comparisons = evidence.get("comparisons", {})
    for name in REQUIRED_COMPARISONS:
        _comparison(comparisons.get(name), name)
    normal = comparisons["normal"]
    candidate = normal.get("candidate", {})
    control = normal.get("control", {})
    sharpe_gap = None
    if candidate.get("sharpe") is not None and control.get("sharpe") is not None:
        sharpe_gap = candidate["sharpe"] - control["sharpe"]
    primary = {
        "return_uplift_1pp": normal["annual_return_gap"] >= POLICY["primary_gate"]["annual_return_gap_min"],
        "sharpe_uplift_0_1": sharpe_gap is not None and sharpe_gap >= POLICY["primary_gate"]["sharpe_gap_min"],
        "volatility_not_worse": normal.get("volatility_increment") is not None and
            normal["volatility_increment"] <= POLICY["primary_gate"]["volatility_increment_max"],
        "drawdown_not_worse": normal.get("drawdown_increment") is not None and
            normal["drawdown_increment"] <= POLICY["primary_gate"]["drawdown_increment_max"],
    }
    split_positive = sum(comparisons[name]["annual_return_gap"] > 0 for name in SPLITS)
    native = {
        **primary,
        "cost50_positive": comparisons["cost50"]["annual_return_gap"] > 0,
        "delay_positive": comparisons["delay"]["annual_return_gap"] > 0,
        "reverse_beaten": comparisons["reverse"]["annual_return_gap"] > 0,
        "random_beaten": comparisons["random"]["annual_return_gap"] > 0,
        "recent_2y_positive": comparisons["recent_2y"]["annual_return_gap"] > 0,
        "fixed_split_breadth": split_positive >= 2 and comparisons["2023_end"]["annual_return_gap"] > 0,
    }
    capacity = evidence.get("capacity", {})
    native["capacity_2pct"] = (capacity.get("adv_coverage") == 1.0 and
                                capacity.get("max_adv_participation") is not None and
                                capacity["max_adv_participation"] <= 0.02)
    source = evidence.get("source", {})
    formations = evidence.get("formation_count")
    qualified = evidence.get("qualified_formations")
    formation_gate = (isinstance(formations, int) and formations > 0 and
                      isinstance(qualified, int) and qualified >= POLICY["minimum_qualified_formations"] and
                      qualified / formations >= POLICY["minimum_qualified_fraction"] and
                      isinstance(evidence.get("interventions"), int) and evidence["interventions"] >= 12)
    # The old rule fixes a fifteen-hypothesis family on an already viewed
    # sample.  It cannot certify a differently sized Round5 family.  A future
    # family needs a separately reviewed qualification protocol and mandate
    # revision, so this bridge intentionally has no automatic confirmation
    # transition.
    family_confirmed = False
    checks = {
        "point_in_time": source.get("point_in_time_certified") is True,
        "execution": roles == list(NATIVE_ROLES) and set(audits) == set(NATIVE_ROLES) and
            all(row.get("status") == "passed" for row in audits.values()),
        "capacity": native["capacity_2pct"],
        "risk_exposure": formation_gate and all(primary.values()),
        "negative_controls": native["reverse_beaten"] and native["random_beaten"],
        "switching": all(native[name] for name in
            ("cost50_positive", "delay_positive", "recent_2y_positive", "fixed_split_breadth")),
        "multiplicity": family_confirmed,
        "independent_sample": family_confirmed and evidence.get("sample_status") == "registered prospective confirmation",
    }
    return {
        "checks": checks,
        "native_gates": native,
        "economic_gate_passed": all(primary.values()),
        "eligible": all(checks.values()),
        "deployment_allowed": False,
        "policy_sha256": _policy_identity(),
        "limitations": [
            "research Base and accounts are not deployment identities",
            "all 2017-01-03 through 2026-06-09 history and the old fifteen-item family are exposed",
            "new Round5 descriptive items are not members of the old family and do not create prospective confirmation",
            POLICY["evidence_scope"],
        ],
    }


def qualify(request):
    """Continuity provider entry point; native evidence is mandatory."""
    config = request.get("config", {})
    expected = config.get("policy_sha256")
    evidence = request.get("native_evidence")
    if evidence is None:
        return {
            "checks": {name: False for name in REQUIRED_CHECKS},
            "native_gates": {},
            "economic_gate_passed": False,
            "eligible": False,
            "deployment_allowed": False,
            "policy_sha256": _policy_identity(),
            "limitations": [
                "FSTA requires the native fourteen-role campaign evidence; generic three-variant accounts cannot qualify it",
                "descriptive research remains reviewable but is not confirmation or deployment evidence",
            ],
        }
    return assess_native(evidence, expected_policy_sha256=expected)
