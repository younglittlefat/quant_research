from common import *
import shutil,json
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);s=CentralStore()
with session.session_scope(l) as timer,timer.stage('precise_parent_history_supplement'):
 refs=[]
 for title,sha in [('A197','65ab505bffdb835579f80b917729b7565fa34f138bd3df5aac26ab8c145d1642'),('I77','143da133d4809f963f5a76adae6821163a9eea1e2e4158dd113521c0113062af')]:
  dest=ART/'history-originals'/(title+'.json');dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(s.resolve(sha),dest);assert file_hash(dest)==sha;refs.append({'title':title,'ref':ref(dest)})
 hist=read_json(ART/'history.json');previous=hist.get('previous_completed_task');assert previous is not None,sorted(hist);write_json(ART/'history-predecessor-links.json',{'previous_completed_task':previous,'refs':refs,'scope':'previous task originaltrial/review/closeout links preserved; precise cost-buffer/globalcadence family documents read, no novelty claim'})
 print(json.dumps({'ref':ref(ART/'history-predecessor-links.json'),'refs':refs},ensure_ascii=False))