from pathlib import Path
import json
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
R=Path(__file__).resolve().parents[3];A=R/'artifacts/research-sessions/research-0569e0df063a4635a2c1510dca665e11';l=MySQLResearchLedger('financial_sector_tactical_allocation',workspace=R)
write_json(A/'transition-preflight-observation.json',{'action':'study_v2.py freeze before c2eb4c synchronization','error':'continuity: frozen evaluator/runtime changed; files=[continuity/implementation.py]','stage':'preflight before freeze','accounts_created':0,'new_design_written':False,'original_tool_output_retained_in_thread':True})
p=l.preflight();write_json(A/'preflight-after-monthly-fix.json',p)
s=session.prepare_session(l,resume=True);write_json(A/'continue-after-monthly-fix.json',s)
print(json.dumps({'preflight':p,'run_id':s['run_id'],'round':s['round_number']}))
