from common import *
from copy import deepcopy
import json
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('receipt_encoding_repair_before_accounts'):
 evidence={'old_provider':ref(CODE/'provider.py'),'new_provider':ref(CODE/'provider-v2.py'),'old_probe':ref(CODE/'probe.py'),'failed_stdout':ref(ART/'target-probe.stdout.txt'),'failed_stderr':ref(ART/'target-probe.stderr.txt'),'change':'Only nested source audit dicts in receipt are encoded as deterministic JSON for existing public frame_identity hash. Formula/targets/sourceclock/role declarations unchanged; no public changes.01 successful old target/provider kept, no01 recomputation.','candidate_accounts_at_repair':0}
 write_json(REPORT/'receipts/receipt-encoding-amendment.json',evidence)
 for d in read_json(ART/'frozen-designs.json')['definitions'][1:]:
  f=ART/'candidates'/d['item_id'];p=read_json(f/'providers.json')
  for role,z in p.items():
   if role!='deployed':z['entrypoint']=ref(CODE/'provider-v2.py')
  plan=read_json(f/'probe-plan.json');plan['candidate']=p['information'];plan['controls']={r:z for r,z in p.items() if r not in ('deployed','information')};plan['data_refs'] += [ref(REPORT/'receipts/receipt-encoding-amendment.json'),ref(CODE/'provider-v2.py')];write_json(f/'providers-receipt-v2.json',p);write_json(f/'probe-plan-receipt-v2.json',plan)
 print(json.dumps(evidence,ensure_ascii=False))
