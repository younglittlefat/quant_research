from common import *
import ast
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
names=['analyze_one.py','book_checks.py','book_diagnostics.py','reserve_semantics.py','mechanism_diagnostics.py','review.py','summary.py','finalize.py','completion.py','stable_seal.py','final_timing.py','target_weights.py','compact_metrics.py','first_judgment.py','first_explanation_correction.py']
rows=[]
for name in names:
 p=Path(__file__).with_name(name);ast.parse(p.read_text(encoding='utf-8'),filename=str(p));rows.append(reference(p))
write_json(OUT/'review-helpers-ast.json',{'status':'passed','refs':rows,'scope':'report/readonlyaccount/closeout helpers; frozen four economic source files untouched'})
print('Review andcloseout helpers AST passed',flush=True)
