"""Export actual finished task clock, retaining uncovered/unknown time."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import load_session,task_logs,reference
from study import ledger,OUT,REPORT,RUN

def main():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
    rec=read_json(REPORT/'receipts/closeout.json')
    s=summarize(task_logs(body,path));export(s,OUT/'efficiency-final')
    full=OUT/'final-clock-summary.json';write_json(full,s)
    write_json(REPORT/'receipts/final-timing.json',{'run_id':RUN,'original_started_at':body['started_at'],
      'overview':s['overview'],'full_clock_ref':reference(full),'closeout_ref':body['closeout_ref'],
      'interpretation':'Actual original task clock and inclusive stage spans; stages cannot be added as wall-clock time. Early wrapper gap and CPU attribution remain unknown. All researcher self-stages were ended before closeout. After task_finished archive/commit are delivery operation work, never backfilled research time.'})
    print('Original finished task timing exported',flush=True)

if __name__=='__main__':main()
