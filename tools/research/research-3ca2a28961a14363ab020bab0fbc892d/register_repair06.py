from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);l.preflight()
p=read_json(ART/'candidates/AER226-06-R1/plan-input.json');s=l.status()['state']
assert s['mode']=='paused' and s['lease'] is None and s['trials'][p['repair_of']]['status']=='blocked'
l.decide({'mode':'focused','direction_id':p['direction_id'],'reason':'Resume active direction for evidence-linked implementation repair; original failed comparison remains untouched.','next_action':'Run original candidate and corrected static holding control in all three native scenarios; retain separate review debt.'})
l.plan(p)
write_json(ART/'candidates/AER226-06-R1/registered-plan.json',p)
print(json.dumps({'trial_id':p['trial_id'],'status':l.status()['state']['trials'][p['trial_id']]['status']}))
