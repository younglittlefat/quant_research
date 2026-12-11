"""Recheck central delivery after linked explanatory corrections."""
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import task_progress
from study_v2 import REPORT, ledger

p=task_progress(ledger())
write_json(REPORT/'receipts/task-progress-after-corrections.json',p)
print({k:p.get(k) for k in ('N','M','R','research_ready','reference_matrix_ready','ready','unbound_results')},flush=True)
