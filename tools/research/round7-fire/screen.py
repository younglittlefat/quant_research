"""Legal common-cohort screening; frozen workloads and no new-candidate credit."""
from pathlib import Path
import json
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.representative import validate_delivery
from quant_research.adapters.research_efficiency import summarize, efficiency_alerts
from quant_research.lanes.adapters import Context
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from quant_research.runner import account_identity, computation_identity, execute_account
from provider import HistoricalReference

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire'
SCREEN=OUT/'screen'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
CONTEXT=None


def initialize(snapshot):
    global CONTEXT
    CONTEXT=Context(snapshot)


def run_one(job):
    path=SCREEN/'cells'/(job['strategy_id']+'.json')
    store=RunStore(SCREEN)
    if path.exists():
        row=read_json(path)
        if row['status']=='completed':store.load_account(job['account_id'],job['identity'],required=True)
        return row
    try:
        a=HistoricalReference(CONTEXT,start=job['start'],end=job['end'],definition_path=job['definition_ref']['path'])
        t,d=a.base_targets();a.preflight(t,d)
        values,ref=execute_account(a,store,store,job['account_id'],job['identity'],t,d,cost=1.,delay=1,withdrawal=False)
        daily=values['daily_equity'];m=metrics(daily.daily_return)
        row={'strategy_id':job['strategy_id'],'status':'completed','account':ref,'metrics':m,
            'calmar':m['annual_return']/max(abs(m['max_drawdown']),1e-12),'cost_cny':float(daily.cost_cny.sum()),
            'definition_ref':job['definition_ref']}
    except Exception as exc:
        row={'strategy_id':job['strategy_id'],'status':'blocked','reason':str(exc),'exception':type(exc).__name__,'traceback':traceback.format_exc()}
    write_json(path,row)
    return row


def representative(ledger,context):
    root=OUT/'representative-v1'
    root.mkdir(parents=True,exist_ok=True)
    definition={'strategy_id':'engineering_deployed_base','required_instruments':['511010.SH','511260.SH'],
                'targets_ref':session.reference(R6/'reference-snapshot-v2/fire/base_targets.parquet')}
    p=root/'definition.json';write_json(p,definition)
    a=HistoricalReference(context,start='2019-01-02',end='2019-01-31',definition_path=p)
    t,d=a.base_targets()
    previous=read_json(R6/'base-engineering-v4/results.json')[0]['account']
    tables,_=RunStore(R6/'base-engineering-v4/original-policy').load_account('original-policy-normal',previous['identity'],required=True)
    tables['frozen_targets'],tables['formation_receipt']=t,d['receipt']
    identity=account_identity(a,t,d,cost=1.,delay=1,withdrawal=False);aid=canonical_hash(identity)
    target=RunStore(root/'known-reference')
    if target.load_account(aid,identity) is None:target.save_account(aid,tables,identity,a.audit(tables,t))
    proof=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=root/'actual',
        reference_root=target.root,reference_account={'account_id':aid,'identity':identity},cost=1.,delay=1,
        store=ledger.store,bindings={'scope':'Known January Base9-table economics, HistoricalReference loader; no quota/promotion',
            'provider_ref':session.reference(ROOT/'tools/research/round7-fire/provider.py'),
            'original_policy_ref':session.reference(ROOT/'tools/verify_legacy_parity.py'),
            'original_reference_ref':session.reference(R6/'base-engineering-v4/results.json')})
    session.record_validation(ledger,proof)
    write_json(OUT/'representative-ref.json',proof)


def main():
    plan=read_json(SCREEN/'plan.json');context=Context(plan['snapshot'])
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
    representative(ledger,context)
    body,path,_=session.load_session(ledger)
    for alert in efficiency_alerts(summarize(session.task_logs(body,path))):
        session.record_review(ledger,trigger=canonical_hash(alert),
            reason='Recovered both exact target originals; rebuilt original5bps early definitions and exact33/34 formulas with actual sources to20260918.68 distinct source-admitted target policies frozen, no new returns viewed.',
            gap='Top10 legal common ranking and full matrix pending; treasury choice awaits user; historical PIT/current-vintage limitations retained.',
            alternative='Execute only the frozen68 common2019-2025 native million accounts, review every result, freeze10 and technical replacement order before formal26×6.')
    jobs=[]
    for item in plan['pool']:
        a=HistoricalReference(context,start=plan['cohort']['start'],end=plan['cohort']['end'],definition_path=item['definition_ref']['path'])
        t,d=a.base_targets()
        files={**computation_identity(a),'historical_provider':file_hash(ROOT/'tools/research/round7-fire/provider.py')}
        identity=account_identity(a,t,d,cost=1.,delay=1,withdrawal=False,computation_files=files)
        jobs.append({**item,'start':a.start,'end':a.end,'identity':identity,'account_id':canonical_hash(identity)})
    RunStore(SCREEN).freeze('workload.json',{'plan_ref':session.reference(SCREEN/'plan.json'),'jobs':jobs,'new_candidate_credit':False})
    results=[]
    with session.session_scope(ledger):
        with ProcessPoolExecutor(max_workers=8,initializer=initialize,initargs=(plan['snapshot'],)) as pool:
            futures={pool.submit(run_one,j):j for j in jobs}
            for f in as_completed(futures):
                r=f.result();results.append(r)
                write_json(SCREEN/'results.json',results)
                print(r['strategy_id'],r['status'],flush=True)
    order=sorted([r for r in results if r['status']=='completed'],key=lambda r:(-r['calmar'],-r['metrics']['sharpe'],r['cost_cny'],r['strategy_id']))
    write_json(SCREEN/'ranking.json',{'plan_ref':session.reference(SCREEN/'plan.json'),'ranked':order,
        'blocked':[r for r in results if r['status']!='completed'],'top10':[r['strategy_id'] for r in order[:10]],
        'technical_replacements':[r['strategy_id'] for r in order[10:]],'ranking_scope':plan['scope']})
    print(json.dumps({'completed':len(order),'planned':len(jobs),'top10':[r['strategy_id'] for r in order[:10]]}),flush=True)


if __name__=='__main__':main()
