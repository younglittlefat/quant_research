"""Review/delivery succeeded; recover only auxiliary progress projection."""
from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference,task_progress
import ast
for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
p=task_progress(ledger());assert(p['N'],p['M'],p['R'])==(1,1,1)
write_json(OUT/'task-progress-FIRE78-01.json',p)
write_json(REPORT/'receipts/first-review-progress-correction.json',{'scope':'Review human file, machine v2 and completed delivery already succeeded before private path-expression TypeError. Recovered only progress JSON projection; no replay, changed review or duplicate delivery. Old script and true stderr retained.','old_helper_ref':reference(Path(__file__).with_name('review-before-progress-path-correction.py')),'corrected_helper_ref':reference(Path(__file__).with_name('review.py')),'review_receipt_ref':reference(REPORT/'receipts/FIRE78-01-review-order.json'),'progress_ref':reference(OUT/'task-progress-FIRE78-01.json')})
print('FIRE78-01 real progress', {k:p[k]for k in ('N','M','R','ready')},flush=True)
