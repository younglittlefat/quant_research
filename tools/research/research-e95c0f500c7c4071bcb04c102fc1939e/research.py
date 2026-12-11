"""Round5 independent trend research; explicit workspace, existing ledger and engine."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.adapters.storage_cli import dispatch as storage_dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference, session_scope

RUN = 'research-e95c0f500c7c4071bcb04c102fc1939e'


def context(workspace):
    root = Path(workspace).resolve()
    return root, root/'artifacts/research-sessions'/RUN, root/'reports'/RUN, MySQLResearchLedger('trend_following', workspace=root)


def inspect(workspace):
    root, out, report, ledger = context(workspace)
    state = ledger.status()['state']; mandate = ledger.mandate(state)
    write_json(out/'mandate-before.json', mandate)
    write_json(out/'handoff-before.json', ledger.handoff(compact=True))
    write_json(out/'trial-index-before.json', [{k:t.get(k) for k in ('trial_id','status','direction_id','experiment','plan_hash','evaluation_ref')} for t in state['trials'].values()])
    base = mandate['benchmarks'][mandate['target']]
    gate_path = verify_ref(base['config']['admission_ref'], root)
    gate = read_json(gate_path)
    runtime = read_json(verify_ref(gate['runtime_ref'], root))
    quotes_path = verify_ref(runtime['sources']['quotes'], root)
    quotes = pd.read_parquet(quotes_path)
    details = []
    for symbol, frame in quotes.groupby('ts_code'):
        details.append({'symbol':symbol,'rows':len(frame),'first':str(frame.trade_date.min()),'last':str(frame.trade_date.max()),
            'source_admitted':bool(frame.source_admitted.all()),'columns':list(frame.columns)})
    result = {'before_strategy_design':True,'base':base['strategy_id'],'initial_cash':mandate['execution']['initial_cash'],
        'admission_ref':base['config']['admission_ref'],'admission_status':gate['status'],'ready_symbols':gate['ready_symbols'],
        'runtime_ref':gate['runtime_ref'],'quotes_ref':runtime['sources']['quotes'],'quotes_verified_path':str(quotes_path),
        'sessions':{'first':runtime['dates'][0],'last':runtime['dates'][-1],'count':len(runtime['dates'])},
        'source_summary':details,'new_data_calls':0}
    write_json(out/'source-before-design.json',result)
    print(json.dumps({'base':result['base'],'initial_cash':result['initial_cash'],'sessions':result['sessions'],
        'ready_symbol_count':len(result['ready_symbols']),'source_rows':len(quotes),'evidence':str(out/'source-before-design.json')},ensure_ascii=False))


def search(workspace, query):
    root,out,report,ledger=context(workspace)
    with session_scope(ledger):
        result=storage_dispatch(SimpleNamespace(action='search',lane='trend_following',query=query,limit=20,run=None))
    name='search-'+''.join(c if c.isalnum() else '-' for c in query)+'.json'
    path=out/'history'/name;write_json(path,result)
    summary={'query':query,'ref':reference(path),'current':result['current'],
        'legacy':[{k:r.get(k) for k in ('run_id','title','status','evidence')} for r in result['legacy']['matches']],
        'continuous':[{k:r.get(k) for k in ('trial_id','direction_id','status','experiment','evidence_refs')} for r in (result.get('continuous') or {}).get('matches',[])],
        'documents':result['documents']}
    write_json(out/'history'/(name.replace('.json','-summary.json')),summary)
    print(json.dumps({'query':query,'ref':reference(path),
        'legacy':[{'run_id':r['run_id'],'title':r.get('title')} for r in summary['legacy']],
        'continuous':[{'trial_id':r['trial_id'],'experiment':r.get('experiment')} for r in summary['continuous']],
        'documents_type':type(summary['documents']).__name__,
        'current':[{'item_id':r['item_id'],'judgment':r.get('judgment')} for r in summary['current']]},ensure_ascii=False))


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['inspect','search']);parser.add_argument('--workspace',required=True);parser.add_argument('--query')
    args=parser.parse_args()
    if args.action=='inspect':inspect(args.workspace)
    else:search(args.workspace,args.query)
