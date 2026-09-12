"""Source97: fixed official errata attachments after source96 conflicts."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import shutil
import time
import urllib.request
import urllib.error

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-errata-v1'
PREP=ROOT/'artifacts/aer-petroleum-errata-preparation-v1'
TRIAL='AER-PETROLEUM-ERRATA-97'
DIRECTION='us-eia-petroleum-errata-source'


def allowed(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname=='www.eia.gov' and p.username is None and p.password is None


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    assert before['sha256']=='3c5873071e8dfa1678aa4cad3d32bbd2ec729e5258d0ff75aca4cddd22893b2a'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==96 and state['used']['attempts']==old['budget']['attempts']==95
    assert state['used']['data_calls']==old['budget']['data_calls']==3559
    assert old['plan_allocation']=={'engineering':78,'research':18}
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    previous=read_json(ROOT/'reports/aer-petroleum-input.json'); bundle=previous['evidence_ref']
    manifest=read_json(store.resolve(bundle['sha256']))
    diagnosis=read_json(store.resolve(manifest['files']['failed-source-inspection/diagnosis.json']['sha256']))
    seeds=diagnosis['errata_links']; assert len(seeds)==3 and diagnosis['unexplained_arithmetic_differences']==13
    assert not previous['result']['source_ready_for_development']
    contract=ref(ROOT/'docs/adaptive-etf-petroleum-errata.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    write_json(PREP/'original-diagnosis.json',diagnosis)
    code=[Path(__file__),Path(contract['path'])]
    for path in code: shutil.copyfile(path,PREP/path.name)
    mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',3)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':79,'research':18}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Three observed official errata attachments after96verified stock/date conflicts;1engineeringplan1attempt3requests only,all old failures,use and science retained.'})
    after=ledger.status()
    for key in ['used','trials','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'lane-after-revision.json',after)
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'budget_delta':{'trials':1,'attempts':1,'data_calls':3},
        'all_old_state_and_science_preserved':True,'other_resource_ceilings_unchanged':True})
    prep=store.freeze_tree(PREP)
    refs=[bundle,ref(ROOT/'artifacts/aer-petroleum-input-review-v1/artifact_bundle.json'),
        ref(ROOT/'artifacts/aer-history-v36/artifact_bundle.json'),prep,contract]
    memory=read_json(ROOT/'artifacts/aer-history-v36/history-application.json')['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'EIA原周报明确勘误与版本来源核对',
        'difference':'Source-only exact errata stage after verified source96 conflicts; no economic direction or formula.',
        'scope':{'assets':['159981.SZ','511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Errata unavailable or does not identify the relevant field, report period, original/corrected values or publication timing.',
        'priority_reason':'Three exact official attachment links and13original stock differences plus1date contradiction allow bounded falsification.',
        'memory_query':'EIA','memory_application':memory,'history_refs':refs,
        'reopening':{'reason':'Specific official errata evidence after failed96input; no old failure erased.','evidence_refs':refs}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Read explicit official errata before modifying input semantics.',
        'next_action':'Capture and read only the3observed workbook attachments; retain missing correction coverage and all old data.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'expected':'Original errata may explain the exact source96 disagreements with dated correction identities; attachment presence alone proves nothing.',
        'falsifier':'Missing/unrelated correction records, source/date ambiguity or unsupported backfilled revision.',
        'resources':{'seconds':1800.,'data_calls':3,'storage_bytes':67108864},
        'diagnostic_question':'What official correction records actually cover the13stock differences and2026release-date conflict?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs,
        'source_contract':{'seeds':seeds,'allowed_hosts':['www.eia.gov'],'max_logical_requests':3,'retries':0,'timeout_seconds':20,
            'per_response_byte_cap':8388608,'total_raw_byte_cap':25165824,'read_only_workbook':True,
            'source_ready_for_development':False,'candidate_designed':False,'first_vintage_certified':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-petroleum-errata',lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan)
    for path in code: shutil.copyfile(path,OUT/path.name)
    redirects=[]
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            redirects.append({'from':req.full_url,'to':newurl,'code':code,'allowed':allowed(newurl)})
            assert allowed(newurl),'Unexpected redirect host'
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(Redirect()); rows=[]; received=0
    for i,seed in enumerate(seeds):
        assert allowed(seed['url']); start=time.perf_counter(); redirect_start=len(redirects)
        row={**seed,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        try:
            request=urllib.request.Request(seed['url'],headers={'User-Agent':'Mozilla/5.0','Accept':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/octet-stream,*/*'})
            try: response=opener.open(request,timeout=20)
            except urllib.error.HTTPError as exc: response=exc
            with response:
                raw=response.read(8388609)
                row.update(http_status=response.code,final_url=response.url,content_type=response.headers.get('Content-Type',''),
                    http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            received+=len(raw); path=OUT/f'errata-{i}.xlsx'; path.write_bytes(raw)
            row.update(file=path.name,sha256=file_hash(path),bytes=len(raw))
            assert len(raw)<=8388608 and received<=25165824 and row['http_status']==200 and raw.startswith(b'PK')
            row['status']='received'
        except Exception as exc: row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:700])
        row['seconds']=time.perf_counter()-start; row['redirects']=redirects[redirect_start:]; rows.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':len(rows),'received_bytes':received,'redirects':redirects,'complete':len(rows)==3})
        print(json.dumps({k:row.get(k) for k in ['status','http_status','bytes','error_type']}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); receipt=read_json(OUT/'capture-receipt.json'); execution=read_json(OUT/'execution.json')
    assert receipt['complete'] and receipt['calls']==3 and review['status']=='blocked_qualification'
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    size=sum(p.stat().st_size for directory in [OUT,PREP] for p in directory.rglob('*') if p.is_file()); assert size<=67108864
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':3,'storage_bytes':size},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-petroleum-errata.json'; write_json(path,report)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'evidence_ref':bundle,'handoff':report['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','finish']); args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
