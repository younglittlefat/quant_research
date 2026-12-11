from common import *
from quant_research.adapters.storage import write_json
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import load_session,task_logs,reference
l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
s=summarize(task_logs(body,path));export(s,OUT/'efficiency-final');full=OUT/'final-clock-summary.json';write_json(full,s)
write_json(REPORT/'receipts/final-timing.json',{'run_id':RUN,'original_started_at':body['started_at'],'overview':s['overview'],'full_clock_ref':reference(full),'closeout_ref':body['closeout_ref'],'interpretation':'Original task clock and actual inclusive finished spans; never sum phase work as task elapsed. Early terminal evidence is transcript-only, pre-task/uncovered/CPU gaps remain unknown. All own stages ended before closeout. Finished-task archive/commit is delivery work, not backfilled research time.'})
print('FIRE78 originalfinal taskclock saved',flush=True)
