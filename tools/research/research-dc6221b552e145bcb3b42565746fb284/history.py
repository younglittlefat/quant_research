"""Exact local historical originals and bounded central queries for AER237."""
from pathlib import Path
import json

from quant_research.adapters.storage import write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-dc6221b552e145bcb3b42565746fb284"
ART = ROOT / "artifacts/research-sessions" / RUN
RUNS = {
    "AER236-01": "research-f639779ade4b4ff2b87f42f33ff0b9b3",
    "AER236-03": "research-f639779ade4b4ff2b87f42f33ff0b9b3",
    "AER236-04": "research-f639779ade4b4ff2b87f42f33ff0b9b3",
    "AER236-05": "research-f639779ade4b4ff2b87f42f33ff0b9b3",
    "AER235-02-R2": "research-1583e8987c014d4fa4baabee11314095",
    "AER233-01": "research-159ec417706143a3af219664fa9a9c41",
    "AER232-04": "research-725ec2dc664145598be516f7f71d94b5",
    "AER222-01": "research-47c857de41fc4649acc0af245b2c6426",
    "AER221-05": "research-b6082933c3a34069906a2dc5988c3ced",
}
rows = []
for item, run in RUNS.items():
    folder = ROOT / "reports" / run / "candidates" / item
    for name in ("plan.md", "review.md"):
        path = folder / name
        assert path.is_file(), path
        rows.append({"item": item, "name": name, "ref": session.reference(path)})
    result = folder / "result-reference.json"
    if result.is_file():
        rows.append({"item": item, "name": result.name, "ref": session.reference(result)})
prior = ROOT / "reports" / RUNS["AER236-01"]
for name in ("README.md", "README-addendum.md", "plan.md",
             "strong-controls/AER236-01/plan.md",
             "strong-controls/AER236-01/review.md",
             "strong-controls/AER236-02/plan.md",
             "strong-controls/AER236-02/review.md",
             "strong-controls/registration-rejection.md",
             "receipts/account-readback.json",
             "receipts/summary-data.json"):
    path = prior / name
    assert path.is_file(), path
    rows.append({"item": "AER236-whole", "name": name, "ref": session.reference(path)})
for i in (0, 4, 5, 6, 7):
    path = ART / "history-search" / ("q%d.json" % i)
    assert path.is_file(), path
    rows.append({"item": "bounded-central-search", "name": path.name,
                 "ref": session.reference(path)})
write_json(ART / "history-readback.json", {
    "rows": rows, "last_completed": RUNS["AER236-01"],
    "coverage": "Exact Git originals and bounded central lexical searches; two legacy objects were missing in selected scan, so no global novelty assertion.",
    "prior_scope": "AER236 was complete N/M/R=5/5/5; six fixed-reference accounts are descriptive appendices, not new candidates. The original README03 high-cost wording is corrected by README-addendum without changing the frozen README.",
})
print(json.dumps({"originals": len(rows), "last_completed": RUNS["AER236-01"]}, ensure_ascii=False))
