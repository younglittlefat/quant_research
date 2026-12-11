from common import *
from quant_research.continuity.session import session_scope,record_evidence
from quant_research.continuity.session import reference
import study
l=ledger()
with session_scope(l):
 study.prepare()
 record_evidence(l,evidence_kind='targets',evidence_refs=[reference(OUT/'target-preflight.json'),reference(OUT/'feasibility.json')])
print('actualtargetproof registered; candidate returns remain unapproved',flush=True)
