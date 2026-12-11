from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import load_session,task_logs,reference
l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
s=summarize(task_logs(body,path));export(s,OUT/'efficiency-final');full=OUT/'final-clock-summary.json';write_json(full,s)
write_json(REPORT/'receipts/final-timing.json',{'run_id':RUN,'original_started_at':body['started_at'],'overview':s['overview'],'full_clock_ref':reference(full),'closeout_ref':body['closeout_ref'],'interpretation':'Actual original task clock and inclusive completed stages; do not sum stages as wallclock. Early uncovered wrapper/CPU attribution remain unknown. All self stages ended beforecloseout. Postfinished archiving/commit is delivery work, no backfill.'})
print('Original finished task timing exported',flush=True)
