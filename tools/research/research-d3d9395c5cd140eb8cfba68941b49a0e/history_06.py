"""Bounded central historical recall before a sixth independent AER243 design."""
from pathlib import Path
import json
import subprocess
import sys

from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path.cwd().resolve()
ART = ROOT / "artifacts/research-sessions/research-d3d9395c5cd140eb8cfba68941b49a0e"
queries = ("股债相关", "国债对冲", "股票国债协方差")
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
before = ledger.status()["sha256"]
rows = []
for index, query in enumerate(queries):
    cmd = [sys.executable, "-B", "-m", "quant_research.cli", "storage", "search",
           "--lane", "adaptive_etf_rotation", "--query", query, "--limit", "12"]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=180)
    assert run.returncode == 0, run.stderr.decode("utf-8", errors="replace")[-2000:]
    body = json.loads(run.stdout.decode("utf-8-sig"))
    path = ART / ("history-search-6-" + str(index) + ".json")
    write_json(path, body)
    row = {
        "query": query, "path": str(path),
        "legacy_matches": len(body["legacy"]["matches"]),
        "continuous_matches": [x["trial_id"] for x in body["continuous"]["matches"]],
        "document_matches": [x.get("path") for x in body["documents"]["matches"]],
        "truncated": body["legacy"]["results_truncated"],
        "scope_complete": body["legacy"]["external_scan"]["eligible_scope_complete"],
    }
    rows.append(row)
    print(json.dumps(row, ensure_ascii=False), flush=True)
after = ledger.status()["sha256"]
write_json(ART / "history-06-summary.json", {
    "queries": rows, "before_sha256": before, "after_sha256": after,
    "note": "Read-only bounded lexical recall; other trial progress may change ledger revision during searches.",
})
