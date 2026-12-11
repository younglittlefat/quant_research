from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;folder=ART/'candidates/AER226-07'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);l.preflight();s=l.status()['state']
assert s['lease'] is None and not any(t['status'] in ('planned','retryable','running') for t in s['trials'].values())
d=read_json(folder/'direction-final.json');p=read_json(folder/'plan-input.json')
assert p['trial_id'] not in s['trials'] and read_json(folder/'target-probe.json')['candidate_accounts']==0
l.direction(d)
l.decide({'mode':'focused','direction_id':d['direction_id'],'reason':'Additional independent gold-versus-bond opportunity-cost question after completed reviews; own target and capital probe passed before returns.','next_action':'Run all nine normal/cost/delay native books and economic review before any further hypothesis.'})
p['diagnostic_code_ref']=session.reference(Path(__file__));p['data_refs'] += [session.reference(Path(__file__))]
write_json(folder/'registered-plan.json',p);l.plan(p)
print(json.dumps({'trial_id':p['trial_id'],'status':l.status()['state']['trials'][p['trial_id']]['status']}))
