"""Execute only the linked implementation repair for frozen AER216B."""
from __future__ import annotations

from pathlib import Path
from copy import deepcopy
import json
import sys

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

from aer_capacity_diffusion_supplement import (
    ARTIFACT,
    DIRECTION,
    ORIGINAL_RUN,
    PREP,
    REPORT,
    ROOT,
    TRIAL,
)
from aer_development_evaluation import evaluate, ref


REPAIR_TRIAL = TRIAL + "-REPAIR1"
REPAIR_PLAN = ARTIFACT / "repair-plan-input.json"
REPAIR_EVALUATION = ARTIFACT / "repair-evaluation"


def create_plan():
    if REPAIR_PLAN.exists():
        raise FileExistsError("capacity diffusion repair plan already exists")
    failure_ref = ref(REPORT / "implementation-failure.json")
    plan = deepcopy(read_json(ARTIFACT / "plan-input.json"))
    plan.update(
        trial_id=REPAIR_TRIAL,
        repair_of=TRIAL,
        repair_reason=(
            "Replace only the invalid pre-target runner plan-hash assertion. "
            "The economic formula, providers, source, window, controls and gates are unchanged."
        ),
        repair_refs=[failure_ref],
        diagnostic_code_ref=ref(Path(__file__)),
    )
    plan["experiment"]["item_id"] = "AER216B-01-REPAIR1"
    plan["data_refs"] = [*plan["data_refs"], failure_ref, ref(Path(__file__))]
    write_json(REPAIR_PLAN, plan)
    print(json.dumps({"repair_plan": ref(REPAIR_PLAN)}, ensure_ascii=False, indent=2))


def main():
    if REPAIR_EVALUATION.exists():
        raise FileExistsError("capacity diffusion repair evaluation already exists")
    ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
    state = ledger.status()["state"]
    original = state["trials"][TRIAL]
    trial = state["trials"][REPAIR_TRIAL]
    plan = read_json(REPAIR_PLAN)

    assert original["status"] == "blocked"
    assert original["outcome"]["status"] == "infrastructure_failure"
    assert trial["status"] in ("planned", "retryable")
    assert trial["repair_of"] == TRIAL
    assert trial["direction_id"] == DIRECTION
    # The ledger plan hash intentionally covers stored metadata too.  Compare
    # every submitted field instead of repeating the invalid hash assertion.
    for key, value in plan.items():
        assert trial[key] == value, key

    mandate = ledger.mandate(state)
    providers = read_json(PREP / "providers.json")
    REPAIR_EVALUATION.mkdir(parents=True)
    result, bundle, development, review = evaluate(
        ledger,
        ROOT,
        REPAIR_EVALUATION,
        mandate,
        providers,
        plan,
        "fixed_breadth",
    )
    receipt = {
        "result": result,
        "evidence_ref": bundle,
        "development_metrics": development,
        "development_review": review,
        "trial_id": REPAIR_TRIAL,
        "repair_of": TRIAL,
        "correction_of": ORIGINAL_RUN,
    }
    write_json(ARTIFACT / "repair-evaluation-receipt.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    {"plan": create_plan, "run": main}[sys.argv[1]]()
