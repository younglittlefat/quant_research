"""Read captured account events to explain representative versus comparison work."""
from common import *
from quant_research.adapters.storage import read_json,write_json
a=read_json(OUT/'efficiency-before-close/efficiency.json')
events=[z for z in a['outcomes']if z.get('event',z.get('phase'))=='account_result']
print('First actual account result event',events[0],flush=True)
print('Actual account event keys',sorted(events[0]),flush=True)
ids={z['account_id']for z in read_json(REPORT/'receipts/account-inventory.json')['roles']}
other=[z for z in events if z['account_id'] not in ids]
assert len(other)==1 and other[0]['new_accounts']==1 and 'representative' in other[0]['source_log']
print('Outside comparison role identities (representative)',other,flush=True)
write_json(OUT/'account-event-accounting-v2.json',{'run_id':RUN,'account_events':events,'outside_comparison_role_events':other,'scope':'Actual captured account_result events: 125 comparison roleevents plus1 representative. These count computation/reuse events, not extra mechanisms or comparison attempts.'})
