"""FIRE78 independent current-runtime native Base seven-step delivery."""
from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import session_scope,reference,record_validation
from quant_research.continuity.representative import validate_delivery
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31');t,d=a.base_targets()
refroot=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4/study-representative-v3/reference');mp=next((refroot/'accounts').glob('*/manifest.json'));prior=read_json(mp)
with session_scope(l):
    rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':prior['identity']},cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,'scope':'FIRE78 CNY1m trueBase January2019 representative','reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
    record_validation(l,rec)
write_json(REPORT/'receipts/representative.json',rec);print('seven-step passed',flush=True)
