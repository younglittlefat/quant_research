"""Resume the owned 171 attempt with the original A196 transitive provider version.

The previous process stopped before its first account: a frozen 2026-09-11
provider had imported today's aer_actual rather than its declared dependency.
No criteria are disabled; execute the originally declared dependency bytes.
"""
from pathlib import Path
import sys
import types
from contextlib import contextmanager
from datetime import datetime, timezone
import aer_historical_cohorts_recovery as batch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.execution import prepare as original_prepare
import quant_research.lanes as lanes
import quant_research.lanes.aer_actual as current_actual
import quant_research.lanes.aer_correlation as correlation

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-historical-cohorts-continuation-v1'

class ContinuingLedger(MySQLResearchLedger):
    def claim(self,trial_id,*,owner,lease_seconds=3600,**kwargs):
        state=self.status()['state']; lease=state['lease']
        assert lease['trial_id']==trial_id==batch.TRIAL and lease['owner']==owner
        assert state['trials'][trial_id]['status']=='running'
        self.heartbeat(lease['token'],lease_seconds=lease_seconds)
        return {'token':lease['token']}

def pinned_prepare(provider,request,workspace):
    if len(provider['config'].get('execution_codes',[]))!=50:
        return original_prepare(provider,request,workspace)
    protocol=read_json(batch.PREP/'protocol.json')
    original=protocol['specs'][0]['providers']['deployed']['entrypoint']
    path=verify_ref(original,workspace)
    module=types.ModuleType('quant_research.lanes.aer_actual'); module.__file__=str(path)
    exec(compile(path.read_bytes(),str(path),'exec'),module.__dict__)
    saved=sys.modules['quant_research.lanes.aer_actual']; saved_corr=correlation.aer_actual
    funding=sys.modules.get('aer_funding_provider'); saved_funding=getattr(funding,'aer_actual',None)
    try:
        sys.modules['quant_research.lanes.aer_actual']=module; lanes.aer_actual=module
        correlation.aer_actual=module
        if funding is not None: funding.aer_actual=module
        return original_prepare(provider,request,workspace)
    finally:
        sys.modules['quant_research.lanes.aer_actual']=saved; lanes.aer_actual=saved
        correlation.aer_actual=saved_corr
        if funding is not None: funding.aer_actual=saved_funding

def main():
    OUT.mkdir(exist_ok=False)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status()
    write_json(OUT/'continuation.json',{'started_at':datetime.now(timezone.utc).isoformat(),
        'ledger_sha256':before['sha256'],'original_claim':read_json(batch.OUT/'claim.json'),
        'original_failure':read_json(batch.OUT/'errors.json'),
        'driver_ref':{'path':str(Path(__file__).resolve()),'sha256':file_hash(__file__)},
        'fix':'Use declared 992f4e5 aer_actual for the original 50-carrier A196 providers, including transitive imports. No formula, data or gate change.',
        'attempt':'Continue same owned 171 lease; no new attempt or claim, previous preparation seconds retained separately.'})
    import shutil
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    receipt=CentralStore().freeze_tree(OUT)
    print('CONTINUATION_FROZEN',receipt['sha256'],flush=True)
    batch.prepare=pinned_prepare; batch.MySQLResearchLedger=ContinuingLedger
    batch.run()

if __name__=='__main__': main()
