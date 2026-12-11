"""Restore additional exact historical plans and reviews by central SHA."""
from pathlib import Path
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-725ec2dc664145598be516f7f71d94b5"
ART = ROOT / "artifacts/research-sessions" / RUN
WANTED = {
    "research-b6236fd1897e41b797c8c23148980d9f": (231, {"AER231-04"}),
    "research-c2994209c37f41c9a99f1aba3e47c66f": (227, {"AER227-03"}),
    "research-d0cdf2d5405b44b0bc19731a2ddba6c7": (228, {"AER228-03"}),
    "research-a106f68803e04539a94e9e67f2021f95": (229, {"AER229-01", "AER229-05"}),
}
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
history_path = ART / "history-readback.json"
history = read_json(history_path)
rows = []
existing = {row["name"] for row in history["rows"]}
for run_id, (round_number, items) in WANTED.items():
    record, _ = ledger.store.get("research_session", ledger.central_lane + "/" + run_id)
    assert record["status"] == "completed" and record["round_number"] == round_number
    close = read_json(ledger.store.resolve(record["closeout_ref"]["sha256"]))
    for doc in close["documents"]:
        name = doc["path"].replace("\\", "/")
        if not name.endswith(("/plan.md", "/review.md")):
            continue
        if not any("/" + item + "/" in name for item in items):
            continue
        logical = name.replace("/", "__")
        assert logical not in existing
        dest = ART / "history-originals" / f"AER{round_number}" / logical
        assert not dest.exists()
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ledger.store.resolve(doc["sha256"]), dest)
        assert file_hash(dest) == doc["sha256"]
        rows.append({"round": round_number, "name": logical,
                     "original": {"path": name, "sha256": doc["sha256"]},
                     "restored": session.reference(dest)})
history["rows"] += rows
write_json(history_path, history)
print({"extra_restored": len(rows), "total": len(history["rows"])})
