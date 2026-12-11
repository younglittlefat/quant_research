"""Round8 AER acceptance operations; no independent economic state machine."""
from pathlib import Path
import json
import sys

ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import Snapshot, read_json, write_json, file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.contracts import validate_mandate

RUN='research-7ec7c15ba1d446e998a0b04316d757be'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
LANE='adaptive_etf_rotation'
SOURCE=Path('D:/git/quant-research/artifacts/aer-capacity-input-source-v1')
MARKET=SOURCE/'inputs/market150'
ref=session.reference

def runtime():
    from quant_research.core.experiment import EvidenceError
    l=MySQLResearchLedger(LANE,workspace=ROOT);before=l.status()['state'];m=l.mandate(before)
    try: check=l.preflight(); needs_revision=False
    except EvidenceError as error:
        check={'status':'rejected','reason':error.reason,'context':error.context}; needs_revision=True
    write_json(ART/'preflight-before.json',check)
    print(json.dumps(check,ensure_ascii=False))
    if needs_revision:
        with session.session_scope(l):
            v=l.revise({'mandate':m,'authorization_ref':ref(ROOT/'AGENTS.md'),
               'reason':'User authorized Round8 real research acceptance and necessary public runtime revision. Preserve every economic provider, criterion, budget, historical failure, exposure and confirmation.'})
        after=l.status()['state'];assert l.mandate(after)==m
        for k in ['used','trials','exposures','confirmations']:assert before[k]==after[k]
        write_json(ART/'runtime-revision.json',{'before_version':before['active_version'],'after_version':after['active_version'],
            'mandate_unchanged':True,'economic_history_unchanged':True,'authorization_ref':ref(ROOT/'AGENTS.md')})
        session.prepare_session(l,resume=True)
    check=l.preflight();write_json(ART/'preflight-after.json',check);print(json.dumps(check,ensure_ascii=False))

def representative():
    import research_efficiency_round2 as previous
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('representative_validation'):
        receipt=previous.representative(Path('D:/git/quant-research'),ART/'representative')
        session.record_validation(l,receipt)
        write_json(REPORT/'receipts/representative.json',receipt)
        print(json.dumps(receipt))

if __name__=='__main__':globals()[sys.argv[1]]()
