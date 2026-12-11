from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-33a4760ad59d4a6aae66a38d947b3687"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
rows = read_json(ART / "frozen-designs.json")["definitions"]
assert len(rows) == 5
for row in rows:
    folder = ART / "candidates" / row["item_id"]
    assert (folder / "plan-input.json").exists()
    probe = read_json(folder / "target-probe.json")
    assert probe["maximum_candidate_control_gap"] > 0
    assert probe["candidate_accounts"] == 0
write_json(ART / "active-designs.json", {
    "definitions": rows,
    "frozen_ref": session.reference(ART / "frozen-designs.json"),
    "target_audit_ref": session.reference(REPORT / "receipts/actual-target-audit.json"),
    "direct_parent_ref": session.reference(REPORT / "receipts/direct-parent-target-identity.json"),
    "allocation": "two historical improvements, two independent explorations, one flexible allocation",
    "candidate_accounts_before_registration": 0,
})
print([row["item_id"] for row in rows])