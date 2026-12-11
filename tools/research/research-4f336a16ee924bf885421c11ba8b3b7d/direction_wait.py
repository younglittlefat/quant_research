from common import *
import shutil
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import stage_session,reference
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
for source,dest in [('round-07-initial-direction-review.md','parent-initial-feedback.md'),('receipts/round-07/initial-direction-review.json','receipts/parent-initial-direction.json')]:shutil.copy2(parent/source,REPORT/dest)
write_json(OUT/'phase-history-ended.json',stage_session(ledger(),span_id=read_json(OUT/'phase-history.json')['span_id']))
write_json(OUT/'phase-direction-wait.json',stage_session(ledger(),phase='waiting_parent_direction_with_independent_source_checks'))
write_json(REPORT/'receipts/direction-submission.json',{'plan_ref':reference(REPORT/'plan-draft.md'),'source_audit_ref':reference(OUT/'source-audit-v2.json'),'source_semantics_ref':reference(OUT/'source-semantics.json'),'history_ref':reference(OUT/'history-originals.json'),'representative_ref':reference(REPORT/'receipts/representative.json'),'targets_generated':False,'returns_observed':False,'extra_history_and_component_proof':'already running independent sourceonly processes, willattach whenended'})
print('FIRE75 source/plan submitted; actualwaiting phase started',flush=True)
