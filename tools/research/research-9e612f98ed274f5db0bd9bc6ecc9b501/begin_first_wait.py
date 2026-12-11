from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import stage_session
l=ledger();p=REPORT/'receipts/first-comparison-stage-ended.json'
assert not p.exists();write_json(p,stage_session(l,span_id=read_json(REPORT/'receipts/first-comparison-stage.json')['span_id']))
write_json(REPORT/'receipts/parent-first-wait-stage.json',stage_session(l,phase='waiting_parent_first_economic_review'))
print('First corrected human/26role v2 review complete; waiting parentfirst gate; no remaining returns',flush=True)
