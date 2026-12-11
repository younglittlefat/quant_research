from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.adapters.research_efficiency import summarize
from quant_research.continuity.session import stage_session,load_session,task_logs,reference,record_review
from quant_research.core.experiment import canonical_hash
import argparse
p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','wait','end']);x=p.parse_args();l=ledger()
def finish(name):
 z=stage_session(l,span_id=read_json(REPORT/'receipts'/(name+'-stage.json'))['span_id']);write_json(REPORT/'receipts'/(name+'-stage-ended.json'),z)
 for a in z['alerts']:record_review(l,trigger=canonical_hash(a),reason='五个冻结问题已经完整同cohort比较及全复盘，现按实际父核验完成归档收口。',gap='原PIT、独立确认和未来未授权研究不因收口补足；当前仍核实际归档和原钟。',alternative='如真实账或归档受阻，保留原件，只补受影响交付，不重跑参考或放宽资格。')
if x.action=='prepare':write_json(REPORT/'receipts/closeout-preparation-stage.json',stage_session(l,phase='closeout_preparation'))
elif x.action=='wait':
 finish('closeout-preparation');write_json(REPORT/'receipts/parent-final-wait-stage.json',stage_session(l,phase='waiting_parent_final_economic_review'))
else:
 assert read_json(REPORT/'receipts/parent-final-feedback.json')['status']=='passed';finish('parent-final-wait')
 body,path,_=load_session(l);s=summarize(task_logs(body,path));ids={'e6556f4f83384c34b3ae852b1e9d84e2','4357575205d0469cac8fe35ad821ce48'}
 for p in(REPORT/'receipts').glob('*stage.json'):
  r=read_json(p)
  if 'span_id'in r:ids.add(r['span_id'])
 ended={r['span_id']:r for r in s['attempts']if r.get('span_id')in ids};openids={r['record'].get('span_id')for r in s['incomplete']if r['reason']=='unclosed_span'}
 assert ids.issubset(ended)and not(ids&openids)
 full=OUT/'own-stage-closure-full.json';write_json(full,{'started_known_ids':sorted(ids),'ended':ended,'unclosed_all':s['incomplete'],'method':'Actual original timer records only. Unknown CPU/uncovered timing are not filled; all explicitly started own spans have actual finish records.'})
 write_json(REPORT/'receipts/all-self-stages-ended.json',{'all_known_self_stages_ended':True,'known_started_count':len(ids),'finished_count':len(ended),'open_known_count':len(ids&openids),'detail_ref':reference(full)})
print('FIRE78 finalstage',x.action,'actualrecorded',flush=True)
