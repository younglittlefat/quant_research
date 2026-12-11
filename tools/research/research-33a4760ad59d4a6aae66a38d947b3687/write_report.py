"""Verify the human AER225 report against final machine summary; do not regenerate frozen text."""
from pathlib import Path

from quant_research.adapters.storage import read_json
from quant_research.continuity import session

root = Path.cwd().resolve()
run = "research-33a4760ad59d4a6aae66a38d947b3687"
report = root / "reports" / run
summary = read_json(report / "summary.json")
content = (report / "README.md").read_text(encoding="utf-8")
assert summary["run_id"] == run and summary["round_number"] == 225
assert len(summary["descriptive_comparisons"]) == 5
assert all(row["item_id"] in content for row in summary["descriptive_comparisons"])
assert "N/M/R=5/5/5" in content and "ready=true" in content
print(session.reference(report / "README.md"))