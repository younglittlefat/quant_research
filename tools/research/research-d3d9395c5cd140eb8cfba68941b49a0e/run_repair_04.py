"""Run linked AER243-04 static-control participation repair in a new directory."""
from pathlib import Path
import json

from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from aer_development_evaluation import evaluate

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
FOLDER = ROOT / "artifacts/research-sessions" / RUN / "candidates/AER243-04-R1"
OUT = FOLDER / "evaluation"
TID = "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT-REPAIR1"
assert OUT.is_dir()
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
ledger.preflight()
state = ledger.status()["state"]
plan = read_json(FOLDER / "registered-plan.json")
assert plan["trial_id"] == TID and state["trials"][TID]["status"] == "planned"
with session.session_scope(ledger) as timer, timer.stage("development_evaluation"), Snapshot.reuse_scope():
    result, bundle, development, review = evaluate(
        ledger, ROOT, OUT, ledger.mandate(state),
        read_json(FOLDER / "providers-final.json"), state["trials"][TID], "matched"
    )
    receipt = {
        "trial_id": TID, "result_ref": session.reference(OUT / "result.json"),
        "bundle": bundle,
        "metrics_ref": session.reference(OUT / "development-metrics.json"),
        "review_ref": session.reference(OUT / "development-review.json"),
    }
    write_json(FOLDER / "evaluation-receipt.json", receipt)
    session.record_delivery(
        ledger, item_id="AER243-04-R1", trial_id=TID,
        classification="variant", status="completed",
        result_ref=session.reference(OUT / "result.json"),
    )
    print(json.dumps({
        "trial_id": TID, "accounts": result["development_accounts"],
        "status": result["status"], "bundle": bundle,
    }, ensure_ascii=False))
