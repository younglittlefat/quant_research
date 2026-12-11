"""Preserve only compact parent event/ended-log receipts through NAS hashes."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
import ast
code=Path(__file__).parent
for path in code.glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002/receipts/round-10')
l=ledger();refs=[]
for name,destination in [('account-event-check.json','parent-account-event-check.json'),('final-review-ended-stdout.json','parent-final-review-ended-stdout.json')]:
    original=parent/name;digest=file_hash(original);raw=l.store.resolve(digest)
    assert file_hash(raw)==digest
    dest=REPORT/'receipts'/destination;assert not dest.exists()
    dest.write_bytes(raw.read_bytes())
    refs.append({'original_ref':reference(original),'preserved_ref':reference(dest)})
event=read_json(REPORT/'receipts/parent-account-event-check.json');inv=read_json(REPORT/'receipts/account-inventory.json')
assert event['status']=='passed' and event['NAS_readback'] and event['run_id']==RUN
for key in ('actual_account_result_events','actual_new_events','actual_reused_events','role_paths'):
    assert event[key]==inv[key]
assert event['unique_campaign_identities']==inv['unique_account_identities']
write_json(REPORT/'receipts/parent-final-auxiliary.json',{'run_id':RUN,'status':'passed','refs':refs,'private_AST_files_now':len(list(code.glob('*.py'))),'scope':'Compact parent receipts only, exact NAS bytes. Expanded matrices remain in parent artifacts/NAS; no target/input/formula/account or prior referenced file changed.'})
print('FIRE78 compact parent event/ended-log receipts SHA preserved; AST',len(list(code.glob('*.py'))),flush=True)
