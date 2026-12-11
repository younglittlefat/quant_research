from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from datetime import datetime,timezone
p=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
j=p/'receipts/round-08/final-direction-check.json';m=p/'round-08-final-direction-review.md';b=read_json(j)
assert b['run_id']==RUN and b['candidate_comparisons_at_read']==0 and b['status'].startswith('approved') and b['NAS_readback']
print('PARENT HUMAN APPROVAL ORIGINAL',m.read_text(encoding='utf-8'),flush=True)
for src,name in ((j,'parent-direction-check.json'),(m,'parent-feedback.md')):
 d=REPORT/name;assert not d.exists();d.write_bytes(src.read_bytes())
plan=REPORT/'plan.md';assert not plan.exists();plan.write_bytes((REPORT/'plan-clarification-v2.md').read_bytes())
write_json(REPORT/'freeze-approval.json',{'run_id':RUN,'approved_before_targets_and_returns':True,'received_at_utc':datetime.now(timezone.utc).isoformat(),'parent_receipt_ref':reference(REPORT/'parent-direction-check.json'),'parent_human_ref':reference(REPORT/'parent-feedback.md'),'approved_plan_ref':reference(plan),'approval_scope':'unchanged economic definitions freeze/prepare only; parenttarget check before first accounts; first reviewed result parent check beforefourremaining'})
print('Formal plan copied identical v2 bytes',file_hash(plan),flush=True)
