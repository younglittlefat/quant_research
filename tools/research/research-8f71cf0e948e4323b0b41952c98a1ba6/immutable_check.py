"""Read-only identity check for approved code and immutable formal design bytes."""
from common import *
from quant_research.adapters.storage import read_json,file_hash,write_json
from quant_research.continuity.session import reference
approval=read_json(REPORT/'freeze-approval.json');parent=read_json(REPORT/'parent-direction-check.json')
approved={r['path']:r['sha256']for r in parent['refs']}
rows=[]
for ref in approval['implementation_refs']:
 assert file_hash(Path(ref['path']))==ref['sha256']==approved[ref['path']]
 rows.append(ref)
assert file_hash(REPORT/'plan.md')==file_hash(REPORT/'plan-draft-v2.md')==approval['approved_plan_ref']['sha256']
write_json(OUT/'immutable-definition-check.json',{'code_refs':rows,'plan_ref':reference(REPORT/'plan.md'),'status':'passed','method':'Actual bytes match parent approved hashes; no frozen source overwrite.'})
print('Parent approved four implementation andplan hashes remain identical',flush=True)
