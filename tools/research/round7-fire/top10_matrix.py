"""Freeze the completed-pool Top10, then execute its original 26×6 matrix."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import json
import time
import traceback
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.lanes.adapters import Context
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.runner import account_identity, computation_identity, execute_account
from provider import HistoricalReference

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire'
SCREEN=OUT/'screen'
MATRIX=OUT/'top10-matrix'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
SCENARIOS={'normal':{'cost':1.,'delay':1,'withdrawal':False},
    'cost':{'cost':2.,'delay':1,'withdrawal':False},'delay':{'cost':1.,'delay':2,'withdrawal':False},
    'withdrawal':{'cost':1.,'delay':1,'withdrawal':True},
    'withdrawal_cost':{'cost':2.,'delay':1,'withdrawal':True},
    'withdrawal_delay':{'cost':1.,'delay':2,'withdrawal':True}}
CONTEXT=None


def initialize(snapshot):
    global CONTEXT
    CONTEXT=Context(snapshot)


def freeze():
    source=read_json(SCREEN/'plan.json');results=read_json(SCREEN/'results-resumed.json')
    assert len(results)==len(source['pool'])==68
    ranked=sorted([r for r in results if r['status']=='completed'],
        key=lambda r:(-r['calmar'],-r['metrics']['sharpe'],r['cost_cny'],r['strategy_id']))
    store=RunStore(MATRIX)
    ranking={'schema':'fire_historical_ranking_v1','original_plan_ref':session.reference(SCREEN/'plan.json'),
        'results_ref':session.reference(SCREEN/'results-resumed.json'),'cohort':source['cohort'],
        'scope':'49 completed native-account strategies within frozen68 source-admitted distinct target paths fromIter09–15/BFI33–34.19 strategies unranked foractual511270 held-quote gaps; not all historical strategies.',
        'ranked':[{'rank':i+1,**{k:r[k] for k in ('strategy_id','metrics','calmar','cost_cny','definition_ref')},
                   'account_id':r['account']['account_id']} for i,r in enumerate(ranked)],
        'technical_replacements':[r['strategy_id'] for r in ranked[10:]],
        'unranked':[r for r in results if r['status']!='completed'],
        'replacement_rule':'Only unresolved original source/execution-definition failures; never replace negative or inferior matrix returns.',
        'new_candidate_credit':False}
    store.freeze('ranking.json',ranking)
    cohorts=read_json(R6/'base-matrix/plan.json')['cohorts']
    strategy=ranking['ranked'][:10]
    plan={'schema':'fire_top10_matrix_v1','lane':'bank_fire_cashflow','initial_cash':1_000_000,
        'ranking_ref':session.reference(MATRIX/'ranking.json'),'strategies':strategy,'cohorts':cohorts,
        'scenarios':SCENARIOS,'snapshot':source['snapshot'],
        'provider_ref':session.reference(ROOT/'tools/research/round7-fire/provider.py'),
        'required_tables':list(HistoricalReference.account_tables),'planned':1560,
        'source_qualification':'Historical exposed current-vintage descriptive comparisons only; no future/PIT qualification gained.',
        'quota_credit':False,'production_changes':False}
    store.freeze('plan.json',plan)
    print(json.dumps({'strategies':[x['strategy_id'] for x in strategy],'planned':1560}),flush=True)


def run_one(job):
    strategy,cohort,scenario,settings=job
    sid=strategy['strategy_id']; cid=cohort['cohort_id']
    p=MATRIX/'cells'/sid/cid/(scenario+'.json')
    store=RunStore(MATRIX)
    if p.exists():
        row=read_json(p)
        if row['status']=='completed':
            store.verify_account_files(row['account_id'])
        return row
    started=time.monotonic()
    row={'strategy_id':sid,'cohort_id':cid,'scenario':scenario}
    try:
        adapter=HistoricalReference(CONTEXT,start=cohort['actual_start'],end=cohort['actual_end'],
            definition_path=strategy['definition_ref']['path'])
        targets,details=adapter.base_targets();adapter.preflight(targets,details)
        files={**computation_identity(adapter),'historical_provider':file_hash(ROOT/'tools/research/round7-fire/provider.py')}
        ident=account_identity(adapter,targets,details,**settings,computation_files=files);aid=canonical_hash(ident)
        if (SCREEN/'accounts'/aid/'manifest.json').exists() and not (MATRIX/'accounts'/aid/'manifest.json').exists():
            store.copy_account_from(RunStore(SCREEN),aid,ident)
        values,ref=execute_account(adapter,store,store,aid,ident,targets,details,**settings)
        daily=values['daily_equity']
        row.update({'status':'completed','account_id':aid,'manifest_ref':session.reference(MATRIX/'accounts'/aid/'manifest.json'),
            'metrics':metrics(daily.daily_return),'reused':ref['reused'],
            'terminal_nav_cny':float(daily.nav_cny.iloc[-1]),'total_wealth_cny':float(daily.total_wealth_cny.iloc[-1]),
            'cost_cny':float(daily.cost_cny.sum()),'withdrawn_cny':float(daily.withdrawal_cny.sum()),
            'unmet_withdrawal_cny':float(daily.unmet_withdrawal_cny.sum()),
            'reserve_breaches':int(daily.reserve_breach.sum()),'forced_sales':int(daily.forced_sale_count.sum())})
    except Exception as exc:
        row.update({'status':'blocked','reason':str(exc),'exception':type(exc).__name__,'traceback':traceback.format_exc()})
    row['seconds']=time.monotonic()-started
    write_json(p,row)
    return row


def run():
    plan=read_json(MATRIX/'plan.json')
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
    jobs=[(s,c,name,settings) for s in plan['strategies'] for c in plan['cohorts'] for name,settings in SCENARIOS.items()]
    results=[];started=time.monotonic()
    with session.session_scope(ledger):
        with ProcessPoolExecutor(max_workers=2,initializer=initialize,initargs=(plan['snapshot'],)) as pool:
            for f in as_completed([pool.submit(run_one,j) for j in jobs]):
                r=f.result();results.append(r)
                if len(results)%12==0 or r['status']!='completed':
                    print(json.dumps({'done':len(results),'total':1560,'last':r['strategy_id']+'/'+r['cohort_id']+'/'+r['scenario'],
                        'status':r['status'],'elapsed_seconds':time.monotonic()-started,'reason':r.get('reason')}),flush=True)
                    write_json(MATRIX/'progress.json',{'planned':1560,'recorded':len(results),
                        'completed':sum(r['status']=='completed' for r in results),'elapsed_seconds':time.monotonic()-started})
    write_json(MATRIX/'results.json',sorted(results,key=lambda r:(r['strategy_id'],r['cohort_id'],r['scenario'])))
    print(json.dumps({'planned':1560,'completed':sum(r['status']=='completed' for r in results),
        'blocked':sum(r['status']!='completed' for r in results),'elapsed_seconds':time.monotonic()-started}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['freeze','run']);args=parser.parse_args()
    globals()[args.phase]()
