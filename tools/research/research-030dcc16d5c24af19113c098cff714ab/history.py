"""Bind exact historical originals and verified NAS objects before AER238 allocation freeze."""
from pathlib import Path
import json
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-030dcc16d5c24af19113c098cff714ab"
ART = ROOT / "artifacts/research-sessions" / RUN
RUNS = {
    "AER237-01": "research-dc6221b552e145bcb3b42565746fb284",
    "AER237-02": "research-dc6221b552e145bcb3b42565746fb284",
    "AER237-05": "research-dc6221b552e145bcb3b42565746fb284",
    "AER236-03": "research-f639779ade4b4ff2b87f42f33ff0b9b3",
    "AER236-04": "research-f639779ade4b4ff2b87f42f33ff0b9b3",
    "AER231-04": "research-b6236fd1897e41b797c8c23148980d9f",
    "AER233-04": "research-159ec417706143a3af219664fa9a9c41",
    "AER234-03": "research-83106ab18190477b91e5c172c35b33a3",
    "AER234-04": "research-83106ab18190477b91e5c172c35b33a3",
    "AER227-04": "research-c2994209c37f41c9a99f1aba3e47c66f",
    "AER233-03": "research-159ec417706143a3af219664fa9a9c41",
}
rows = []
for item, run in RUNS.items():
    folder = ROOT / "reports" / run / "candidates" / item
    for name in ("plan.md", "review.md", "result-reference.json"):
        path = folder / name
        assert path.is_file(), path
        rows.append({"item": item, "name": name, "ref": session.reference(path)})
prior = ROOT / "reports" / RUNS["AER237-01"]
for name in ("README.md", "plan.md", "candidates/AER237-01/addendum.md",
             "receipts/parent-target-replay-summary.json", "receipts/summary-data.json"):
    path = prior / name
    assert path.is_file(), path
    rows.append({"item": "AER237-whole", "name": name, "ref": session.reference(path)})
search_path = ART / "history-search/q0.json"
query = read_json(search_path)
assert query["continuity_context"]["next_round"] >= 238
central_docs = {x["path"]: x["sha256"] for x in query["documents"]["matches"]}
for rel in ("README.md", "candidates/AER237-01/addendum.md",
            "candidates/AER237-01/review.md", "candidates/AER237-02/review.md"):
    path = prior / rel
    key = str(path.relative_to(ROOT)).replace("\\", "/")
    assert file_hash(path) == central_docs[key], key
verified = []
for i in range(5):
    result = read_json(ART / "history-nas" / ("object%d.json" % i))
    path = Path(result["verified_path"])
    assert file_hash(path) == result["sha256"]
    verified.append({"sha256": result["sha256"], "ref": session.reference(path)})
assert verified[0]["sha256"] == central_docs[str((prior/"README.md").relative_to(ROOT)).replace("\\", "/")]
strong = []
for i in range(3):
    result = read_json(ART / "history-nas" / ("strong%d.json" % i))
    path = Path(result["verified_path"])
    assert file_hash(path) == result["sha256"]
    strong.append({"sha256": result["sha256"], "ref": session.reference(path)})
rows.append({"item": "bounded-central-search", "name": "AER237", "ref": session.reference(search_path)})
write_json(ART / "history-readback.json", {
    "rows": rows, "last_completed": RUNS["AER237-01"], "nas_verified": verified, "strong_reference_nas_verified": strong,
    "search_scope": query["legacy"]["coverage"],
    "coverage": "AER237 bounded central lexical match, exact Git originals and five NAS SHA reads; neither all synonyms nor full historical novelty certified.",
    "timing": "Historical source/review originals read before AER238 candidate target or return inspection.",
})
print(json.dumps({"originals": len(rows), "nas_reads": len(verified),
                  "previous_run": RUNS["AER237-01"]}, ensure_ascii=False))