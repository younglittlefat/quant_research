"""Correct AER243-02 contribution attribution while preserving prior reflection."""
from pathlib import Path
import json

from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN / "candidates" / "AER243-02"
TID = "AER243-FINANCIAL_UNPRICED_ATTENTION-DEVELOPMENT"
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
old = ledger.status()["state"]["trials"][TID]["reflection"]
assert old and not old.get("pending")
ref = session.reference(REPORT / "decision-addendum-v2.md")
assert ref not in old.get("learning_refs", [])
explanation = (
    "v2 correction supersedes the interpretation in v1: bank ETF net contribution delta +899.67 CNY "
    "was substantially offset by broker delta -725.96 CNY; lower broker weight and lower volatility do not "
    "establish positive broker PnL or unpriced-attention predictive power. All three stress scenarios improved "
    "versus the exact parent as account results, but normal and T+2 lost to Base; ordinary effective events 11 "
    "and 1pp design power 7.558% fail original gates."
)
ledger.reflect({
    **old,
    "trial_id": TID,
    "observed": explanation,
    "explanation": explanation,
    "memory_application": old["memory_application"] + " Corrected v2: " + explanation,
    "next_action": (
        "Preserve original nine candidate/old-parent/Base paths and the fixed-half extra reference separately. "
        "Reopen only on independent first-vintage 63/20 OHLCV with T+1/T+2 capacity and actual conditional fills, "
        "then the original event, active-day, power, cost, return and risk gates."
    ),
    "failure_boundary": (
        "Current account result cannot isolate unpriced attention from sector market path, changed weights, "
        "risk cap, cash, round lots or fees. The v1 addendum's positive-broker-contribution implication and "
        "four-role-as-nine-path wording are superseded by decision-addendum-v2.md."
    ),
    "learning_refs": old.get("learning_refs", []) + [ref],
})
progress = session.task_progress(ledger)
write_json(ART / "progress.json", progress)
print(json.dumps({"N": progress["N"], "M": progress["M"], "R": progress["R"]}, ensure_ascii=False))
