"""Retry native closeout with immutable documents and diagnostic-only errors."""
import json
from quant_research.continuity import session
from quant_research.adapters.storage import write_json, file_hash
from quant_research.continuity.session import reference, close_session
from study_v2 import ROOT, RUN, OUT, REPORT, ledger
from finish import CONCLUSION

l=ledger()
frozen={str(p.relative_to(ROOT)):file_hash(p) for p in sorted(REPORT.rglob('*.md'))}
write_json(REPORT/'receipts/final-document-freeze.json',{'run_id':RUN,'documents':frozen})
refs=[reference(REPORT/'candidate-summary.json'),reference(REPORT/'cash-control-summary.json'),reference(OUT/'close.log')]
refs += [reference(p) for pattern in ['*designs.json','*feasibility.json','*preflight.json','*availability.json','actual-mandate.json','yield-precheck-failure.json','pool-diagnostics.json'] for p in OUT.glob(pattern)]
refs += [reference(p) for p in (ROOT/'tools/research'/RUN).glob('*.py')]
refs += [reference(p) for p in (REPORT/'receipts').glob('*.json')]
original_verify=session.verify_ref
def diagnostic_verify(ref, workspace):
    try:return original_verify(ref,workspace)
    except Exception:
        print('EXACT_FAILED_REFERENCE '+json.dumps(ref,ensure_ascii=False),flush=True)
        raise
session.verify_ref=diagnostic_verify
try:
    rec=close_session(l,evidence_refs=refs,conclusion=CONCLUSION)
finally:
    session.verify_ref=original_verify
assert all(file_hash(ROOT/path)==sha for path,sha in frozen.items())
write_json(REPORT/'receipts/closeout.json',rec)
print('closed '+rec['task_status'],flush=True)
