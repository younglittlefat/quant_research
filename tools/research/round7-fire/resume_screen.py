"""Resume only missing or infrastructure-interrupted frozen screening cells."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from screen import ROOT, OUT, SCREEN, initialize, run_one


def main():
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
    workload=read_json(SCREEN/'workload.json')
    plan=read_json(SCREEN/'plan.json')
    jobs=workload['jobs']; pending=[]
    for job in jobs:
        p=SCREEN/'cells'/(job['strategy_id']+'.json')
        if p.exists() and read_json(p).get('exception')=='MemoryError':
            preserved=SCREEN/'failed-attempts'/job['strategy_id']
            preserved.mkdir(parents=True,exist_ok=True)
            p.rename(preserved/'memory-error.json')
            folder=SCREEN/'accounts'/job['account_id']
            if folder.exists() and not (folder/'manifest.json').exists():
                assert folder.resolve().is_relative_to(SCREEN.resolve())
                folder.rename(preserved/'partial-account')
        if not p.exists():pending.append(job)
    print(json.dumps({'already_recorded':len(jobs)-len(pending),'resuming':len(pending),'workers':2}),flush=True)
    with session.session_scope(ledger):
        with ProcessPoolExecutor(max_workers=2,initializer=initialize,initargs=(plan['snapshot'],)) as pool:
            for f in as_completed([pool.submit(run_one,j) for j in pending]):
                row=f.result();print(row['strategy_id'],row['status'],flush=True)
    results=[read_json(SCREEN/'cells'/(j['strategy_id']+'.json')) for j in jobs]
    write_json(SCREEN/'results-resumed.json',results)
    print(json.dumps({'completed':sum(r['status']=='completed' for r in results),'recorded':len(results)}),flush=True)


if __name__=='__main__':main()
