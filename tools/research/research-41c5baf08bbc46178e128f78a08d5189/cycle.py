from common import *
import sys,subprocess,json
from datetime import datetime,timezone
write_json(REPORT/'receipts/first-reviewed-parent-feedback.json',{'recorded_at':datetime.now(timezone.utc).isoformat(),'first_formal_review_ref':ref(REPORT/'candidates/AER249-01/review.md'),'first_progress':{'N':1,'M':1,'R':1,'rate':1.0},'parent_direct_feedback':'Parent fullyread01review/native18accounts/doubleperiod contributions/fees/fourgates and accepted firstreview. Continue02-05 sequential account->mechanism->review without further per-item waits. Separate01/09 interimfallback formation days for02/03 and source-ready newbuy; new-rule contributions include commonfallbackBase. No newcontrol/formula/nativeevaluator change.','authorization':'Earlier human ten-round authorization and parentexplicitdirection; only this fifthround.'})
for i in range(2,6):
 for prefix,script in [('eval','runner.py'),('audit','mechanism_audit-v3.py'),('analysis','analyze-v5.py'),('review','review.py')]:
  name=prefix+'-%02d'%i;args=[sys.executable,'-B',str(CODE/'run_logged.py'),name,str(CODE/script),str(i)];print(json.dumps({'starting':name,'utc':datetime.now(timezone.utc).isoformat()},ensure_ascii=False),flush=True);r=subprocess.run(args,cwd=ROOT);assert r.returncode==0,(name,r.returncode);print(json.dumps({'finished':name,'utc':datetime.now(timezone.utc).isoformat()},ensure_ascii=False),flush=True)
print('SEQUENTIAL02TO05_COMPLETE',flush=True)
