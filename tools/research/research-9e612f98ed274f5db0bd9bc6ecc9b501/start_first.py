from common import *
from quant_research.adapters.storage import file_hash,write_json
from quant_research.continuity.session import reference,stage_session
import study
l=ledger()
p=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002/receipts/round-10/target-implementation-check.json')
sha=file_hash(p);raw=l.store.resolve(sha);assert file_hash(raw)==sha
dest=REPORT/'receipts/parent-target-check.json';dest.write_bytes(raw.read_bytes())
write_json(REPORT/'target-approval.json',{'approved_before_first_returns':True,'scope':'Only FIRE78-01 26 paths; immediate economic review; remaining four await first economic approval','parent_ref':reference(dest)})
import json
previous=json.loads((REPORT/'receipts/freeze-prepare-stage.json').read_text(encoding='utf-8'))
print('prepare stage',previous,flush=True)
print('stage ended',stage_session(l,span_id=previous['span_id']),flush=True)
write_json(REPORT/'receipts/first-comparison-stage.json',stage_session(l,phase='first_comparison_economic_review'))
study.execute('FIRE78-01')
