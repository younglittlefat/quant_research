"""Sequential native registered AER evaluation, reusing public plan/claim/finish."""
from study import *

def main(index):
 d=read_json(ART/'frozen-designs.json')['definitions'][int(index)-1];folder=ART/'candidates'/d['item_id'];l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('development_evaluation'):
  l.preflight();state=l.status()['state'];tid=d['trial_id']
  if tid not in state['trials']:
   direction=read_json(folder/'direction-final.json')
   if direction['direction_id'] not in state['directions']:l.direction(direction)
   l.decide({'mode':'focused','direction_id':direction['direction_id'],'reason':'Next distinct pre-frozen hypothesis after original history,return-blind actual target audit and representative validation.','next_action':'Complete all descriptive paths,then economic review before advancing.'})
   plan=read_json(folder/'plan-input.json');plan['diagnostic_code_ref']=ref(Path(__file__));plan['data_refs']+=[ref(Path(__file__)),ref(REPORT/'receipts/preparation-correction.json')]
   write_json(folder/'registered-plan.json',plan);l.plan(plan)
  state=l.status()['state'];trial=state['trials'][tid];assert all(trial[k]==v for k,v in read_json(folder/'registered-plan.json').items())
  if trial['status']=='completed':print(json.dumps({'already_completed':tid}));return
  output=folder/'evaluation';output.mkdir(exist_ok=True)
  with Snapshot.reuse_scope():result,bundle,development,review=evaluate(l,ROOT,output,l.mandate(state),read_json(folder/'providers-final.json'),trial,'matched')
  write_json(folder/'evaluation-receipt.json',{'trial_id':tid,'result_ref':ref(output/'result.json'),'bundle':bundle,'metrics_ref':ref(output/'development-metrics.json'),'review_ref':ref(output/'development-review.json')})
  session.record_delivery(l,item_id=d['item_id'],trial_id=tid,classification='variant',status='completed',result_ref=ref(output/'result.json'))
  print(json.dumps({'trial_id':tid,'accounts':result['development_accounts'],'status':result['status'],'stop_stage':result['stop_stage'],'bundle':bundle},ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1])
