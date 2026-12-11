from common import *
from quant_research.continuity.representative import validate_delivery
l=ledger()
with session.session_scope(l) as timer,timer.stage('representative_validation'):
 ref=validate_delivery(base,root=OUT/'representative',reference_root=SETUP/'base-account-v3',reference_account=read_json(SETUP/'base-account-result-v3.json'),cost=1.,delay=1,store=l.store,bindings={'central_base':read_json(OUT/'mandate.json')['benchmarks']['research_base'],'cohort':WINDOW,'initial_cash':1000000,'scope':'EMN56 exact funded Base under current public flow'})
 session.record_validation(l,ref);freeze(REPORT/'receipts/representative.json',ref);print(ref)
