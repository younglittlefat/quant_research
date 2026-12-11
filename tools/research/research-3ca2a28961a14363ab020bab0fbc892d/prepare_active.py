"""Seal five return-blind, capital-feasible AER226 comparisons."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-3ca2a28961a14363ab020bab0fbc892d"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
first = read_json(ART / "frozen-designs.json")["definitions"]
extra = read_json(ART / "frozen-extension.json")["definitions"]
assert len(first) == 5 and len(extra) == 1
assert read_json(ART / "pre-return-capital-failure-05.json")["candidate_accounts"] == 0
rows = first[:4] + extra
assert [d["item_id"] for d in rows] == ["AER226-01", "AER226-02", "AER226-03", "AER226-04", "AER226-06"]
audit_rows = []
for d in rows:
    folder = ART / "candidates" / d["item_id"]
    assert (folder / "plan-input.json").exists()
    probe = read_json(folder / "target-probe.json")
    assert probe["maximum_candidate_control_gap"] > 0
    assert probe["candidate_accounts"] == 0
    assert probe["prefix_invariant"]
    assert all(role["capital_feasibility"]["passed"] for role in probe["roles"].values())
    audit_rows.append(probe)
original = read_json(REPORT / "receipts/target-audit-extension.json")
write_json(REPORT / "receipts/actual-target-audit.json", {
    "rows": audit_rows,
    "preflight": original["preflight"],
    "returns_computed": False,
    "excluded": [session.reference(ART / "pre-return-capital-failure-05.json")],
})
write_json(ART / "active-designs.json", {
    "definitions": rows,
    "frozen_refs": [session.reference(ART / "frozen-designs.json"),
                    session.reference(ART / "frozen-extension.json")],
    "target_audit_ref": session.reference(REPORT / "receipts/actual-target-audit.json"),
    "allocation": "two historical improvements, two independent explorations, one flexible candidate",
    "excluded_item": "AER226-05: unregistered pre-return capital failure, zero accounts",
    "candidate_accounts_before_registration": 0,
})
print(json.dumps([d["item_id"] for d in rows]))