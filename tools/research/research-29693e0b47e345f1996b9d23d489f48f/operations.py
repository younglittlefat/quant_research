"""Round5 AER acceptance operations; no independent economic state machine."""
from pathlib import Path
from types import SimpleNamespace
import json
import sys

ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import Snapshot, read_json, write_json, file_hash
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage_cli import dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.contracts import validate_mandate

RUN='research-29693e0b47e345f1996b9d23d489f48f'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
LANE='adaptive_etf_rotation'
SOURCE=Path('D:/git/quant-research/artifacts/aer-capacity-input-source-v1')
MARKET=SOURCE/'inputs/market150'
ref=session.reference

def source():
    import pandas as pd
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('source_validation'):
        state=l.status()['state']; m=l.mandate(state)
        validate_mandate(m,ROOT)
        bundle=read_json(SOURCE/'artifact_bundle.json');n=0
        for name,row in bundle['files'].items():
            if name.startswith('inputs/market150/'):
                assert file_hash(SOURCE/name)==row['sha256'];n+=1
        with Snapshot.reuse_scope():
            snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root'])
            quotes=snap.table('base_quotes');more=snap.table('etf_quotes')
        returns=pd.read_parquet(MARKET/'return-library44.parquet')
        seen=pd.read_parquet(MARKET/'observed-components44.parquet')
        basic=pd.read_parquet(MARKET/'market/ready/provider/05-etf_basic.parquet')
        result={'status':'verified existing inputs before candidate design','source_bundle':ref(SOURCE/'artifact_bundle.json'),
          'market_members_verified':n,'returns':ref(MARKET/'return-library44.parquet'),'observed':ref(MARKET/'observed-components44.parquet'),
          'return_dates':len(returns),'quote_columns':list(quotes.columns),'extra_quote_columns':list(more.columns),
          'base_quote_rows':len(quotes),'extra_quote_rows':len(more),'dates':[str(returns.trade_date.min()),str(returns.trade_date.max())],
          'eligible_carrier_metadata':basic[basic.ts_code.isin(m['constraints']['assets'])].to_dict('records'),
          'source_calls':0,'historical_first_vintage_certified':False,'exact_opening_capacity_certified':False,
          'candidate_targets_computed':False,'candidate_returns_computed':False,'initial_cash':m['execution']['initial_cash']}
        write_json(ART/'source-check.json',result)
        print(json.dumps({k:v for k,v in result.items() if k!='eligible_carrier_metadata'},ensure_ascii=False))

def history():
    queries=['gap reversal','path efficiency','drawdown duration','return dispersion','rebalance friction','liquidity attention']
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('history_reading'):
        for i,q in enumerate(queries):
            p=ART/'history'/('query-'+str(i)+'.json')
            if p.exists(): r=read_json(p)
            else:
                r=dispatch(SimpleNamespace(action='search',query=q,lane=LANE,run=None,limit=8));write_json(p,r)
            print(json.dumps({'query':q,'ref':ref(p),'current':r.get('current'),
                'legacy':[{k:x.get(k) for k in ['run_id','title','evidence']} for x in r.get('legacy',{}).get('matches',[])],
                'continuous':[(x.get('trial_id'),x.get('mechanism')) for x in r.get('continuous',{}).get('matches',[])]},ensure_ascii=False),flush=True)

def runtime():
    from quant_research.core.experiment import EvidenceError
    l=MySQLResearchLedger(LANE,workspace=ROOT);before=l.status()['state'];m=l.mandate(before)
    try: check=l.preflight(); needs_revision=False
    except EvidenceError as error:
        check={'status':'rejected','reason':error.reason,'context':error.context}; needs_revision=True
    write_json(ART/'preflight-before.json',check)
    print(json.dumps(check,ensure_ascii=False))
    if needs_revision:
        with session.session_scope(l):
            v=l.revise({'mandate':m,'authorization_ref':ref(ROOT/'AGENTS.md'),
               'reason':'User authorized Round5 real research acceptance and necessary public runtime revision. Preserve every economic provider, criterion, budget, historical failure, exposure and confirmation.'})
        after=l.status()['state'];assert l.mandate(after)==m
        for k in ['used','trials','exposures','confirmations']:assert before[k]==after[k]
        write_json(ART/'runtime-revision.json',{'before_version':before['active_version'],'after_version':after['active_version'],
            'mandate_unchanged':True,'economic_history_unchanged':True,'authorization_ref':ref(ROOT/'AGENTS.md')})
        session.prepare_session(l,resume=True)
    check=l.preflight();write_json(ART/'preflight-after.json',check);print(json.dumps(check,ensure_ascii=False))

def representative():
    import research_efficiency_round2 as previous
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('representative_validation'):
        receipt=previous.representative(Path('D:/git/quant-research'),ART/'representative')
        session.record_validation(l,receipt)
        write_json(REPORT/'receipts/representative.json',receipt)
        print(json.dumps(receipt))

if __name__=='__main__':globals()[sys.argv[1]]()
