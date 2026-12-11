"""FIRE77 independent seven-step native representative validation."""
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import session_scope,reference,record_validation
from quant_research.continuity.representative import validate_delivery
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
ROOT=Path(__file__).resolve().parents[3]
RUN='research-8f71cf0e948e4323b0b41952c98a1ba6'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
l=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6),start='2019-01-02',end='2019-01-31')
t,d=a.base_targets()
refroot=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4/study-representative-v3/reference')
mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
with session_scope(l):
    rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,'scope':'FIRE77 CNY1m Base January2019 representative','reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
    record_validation(l,rec)
write_json(REPORT/'receipts/representative.json',rec)
print('seven step representative passed',flush=True)
