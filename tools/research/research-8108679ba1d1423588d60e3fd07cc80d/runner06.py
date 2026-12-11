"""Sequential registered AER254 descriptive evaluation."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-8108679ba1d1423588d60e3fd07cc80d';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import Snapshot,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from aer_development_evaluation import evaluate
ref=session.reference
def main(index):
 d=read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'frozen-designs06.json'))['definitions'][int(index)-1]
 folder=ART/'candidates'/d['item_id'];l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('development_evaluation'):
  l.preflight();state=l.status()['state'];tid=d['trial_id']
  if tid not in state['trials']:
   direction=read_json(folder/'direction-final.json')
   if direction['direction_id'] not in state['directions']:l.direction(direction)
   l.decide({'mode':'focused','direction_id':direction['direction_id'],
     'reason':'Next prespecified distinct hypothesis with real pre-return target and lot checks after history and representative validation.',
     'next_action':'Complete all descriptive paths and economic review before advancing.'})
   plan=read_json(folder/'plan-input.json')
   plan['diagnostic_code_ref']=ref(Path(__file__))
   plan['data_refs'] += [ref(Path(__file__))]
   write_json(folder/'registered-plan.json',plan)
   l.plan(plan)
  state=l.status()['state'];trial=state['trials'][tid]
  registered=read_json(folder/'registered-plan.json')
  assert all(trial[k]==v for k,v in registered.items())
  if trial['status']=='completed':
   print(json.dumps({'already_completed':tid}));return
  out=folder/'evaluation';out.mkdir(parents=True,exist_ok=True)
  actual_providers=read_json(folder/'providers-final.json')
  actual_evaluate=evaluate
  if len(actual_providers)>3:
   from multi_control_evaluation06 import evaluate as actual_evaluate
  with Snapshot.reuse_scope():
   result,bundle,development,review=actual_evaluate(l,ROOT,out,l.mandate(state),
     read_json(folder/'providers-final.json'),trial,'matched')
  receipt={'trial_id':tid,'result_ref':ref(out/'result.json'),'bundle':bundle,
    'metrics_ref':ref(out/'development-metrics.json'),'review_ref':ref(out/'development-review.json')}
  write_json(folder/'evaluation-receipt.json',receipt)
  session.record_delivery(l,item_id=d['item_id'],trial_id=tid,
    classification=d['classification'],status='completed' if result['descriptive_comparison_complete'] else 'blocked',result_ref=ref(out/'result.json'))
  print(json.dumps({'trial_id':tid,'accounts':result['development_accounts'],
    'status':result['status'],'stop_stage':result['stop_stage'],'bundle':bundle},ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1])


