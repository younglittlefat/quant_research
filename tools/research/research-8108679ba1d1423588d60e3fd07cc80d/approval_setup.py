from common import *
import json
l=MySQLResearchLedger(LANE,workspace=ROOT);closed=session.stage_session(l,span_id=read_json(ART/'waiting-span.json')['span_id'])
write_json(REPORT/'receipts/parent-direction-approval.json',{'parent':'/root','approval':'v2 five directions uniformly approved; freeze and boundary QA then targets/capital and first complete accounts; first six-field review parent read before02; after02 autonomous serial','clarifications':'02 weakest20 original formula reimplemented under common83 ready/phase; not full provider/targets/account identity; 01 squared positive+negative;03 exactDecimal;04 daily dynamic','draft_ref':ref(REPORT/'plan-draft-v2.md'),'definitions_ref':ref(ART/'draft-definitions-v2.json'),'candidate_targets_or_returns_before_approval':False,'actual_waiting_closed':closed})
print(json.dumps(closed))
