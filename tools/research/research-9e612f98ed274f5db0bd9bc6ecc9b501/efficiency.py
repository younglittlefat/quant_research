from common import *
from quant_research.continuity.session import load_session,record_review
from quant_research.adapters.storage import write_json
l=ledger();s,_,_=load_session(l)
print('sessionkeys',list(s),'alerts',s.get('alerts'),flush=True)
write_json(OUT/'source-phase-efficiency-state.json',s)
