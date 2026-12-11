from pathlib import Path
from copy import deepcopy
import json
from quant_research.adapters.storage import read_json,write_json,file_hash,Snapshot
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';C=R/'tools/research'/run;A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;ref=session.reference
original=C/'provider.py';bound=C/'provider-bound.py';l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);state=l.status()['state'];defs=read_json(A/'active-designs.json');old_tid=defs['definitions'][0]['trial_id'];old_ref=read_json(A/'history-readback-v2.json')['frozen_AER240_provider'];checks=[]
newdefs=[{**d,'trial_id':d['trial_id']+'-BOUND'} if d['item_id']=='AER245-01' else d for d in defs['definitions'] if not d.get('not_new_candidate')]
body=(C/'dependency_repair.py').read_text(encoding='utf-8');tail=body.split('# Actual strict loader is checked before repair claim;',1)[1];tail=tail[tail.index('mandate='):];tail=tail.replace("req={'workspace'","req={'lane':'adaptive_etf_rotation','workspace'")
exec(compile(tail,str(C/'dependency_repair.py')+'::completion', 'exec'))