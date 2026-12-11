"""Finish required reflection for preserved blocked AER243-04 partial review."""
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN / "candidates/AER243-04"
TID = "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT"
analysis = read_json(REPORT / "analysis-initial-failure.json")
economic_ref = session.reference(REPORT / "economic-review-initial-failure.json")
review_ref = session.reference(REPORT / "review-initial-failure.md")
summary_ref = session.reference(REPORT / "partial-native-summary.json")
scope = {
    "ref": summary_ref,
    "scope": "Seven original 609-day accounts; matched normal fails ten-year new_trade and matched cost/delay are absent.",
}
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
trial = ledger.status()["state"]["trials"][TID]
assert trial["status"] == "blocked" and trial["outcome"]["status"] == "infrastructure_failure"
ledger.reflect({
    "trial_id": TID,
    "observed": analysis["controls_and_qualification"],
    "explanation": analysis["decision"],
    "next_action": "Linked repair may change matched 511260 from new_trade to holding only; preserve old trial and all accounts.",
    "memory_application": "AER236-05 static-ten strong reference is separate; current fixed-half control has ten-year carried holding while dynamic candidate traded both bonds.",
    "failure_boundary": "Seven partial paths, no complete matched normal/cost/delay qualification; candidate participation declaration stays new_trade.",
    "learning_refs": [economic_ref, review_ref, summary_ref],
    "asset_attribution": scope,
    "regime_attribution": scope,
    "bad_windows": scope,
    "concentration": scope,
    "information_clock": "Retained T-close inputs and T+1/T+2 execution; first-vintage PIT and exact opening depth uncertified.",
    "control_findings": scope,
})
progress = session.task_progress(ledger)
write_json(ART / "progress.json", progress)
print(json.dumps({k: progress[k] for k in ("N", "M", "R", "ready")}, ensure_ascii=False))
