"""Source91: acquire exactly the full observed original DOL release list."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import shutil
import time
import urllib.error
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-history-v1'; PREP=ROOT/'artifacts/aer-claims-history-preparation-v1'
PARSER_CHECK=ROOT/'artifacts/aer-claims-history-parser-check-v1'
OLD=ROOT/'artifacts/aer-claims-source-v1'; CATALOG=ROOT/'artifacts/aer-claims-archive-v1'
TRIAL='AER-CLAIMS-HISTORY-91'; DIRECTION='us-dol-weekly-claims-full-originals'
MAX_CALLS=279; RAW_CAP=201326592; BYTE_CAP=2097152


def allowed(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname=='oui.doleta.gov' and p.path.startswith('/press/') and not p.username and not p.password


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    previous=read_json(ROOT/'reports/aer-claims-archive.json')
    assert before['sha256']==previous['handoff']['ledger_sha256']=='506b25c77b28c237f9594659eb0d83ff162846ca815986e3573888f746900fe0'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==90
    assert state['used']['attempts']==old['budget']['attempts']==89
    assert old['budget']['data_calls']-state['used']['data_calls']==1
    assert old['plan_allocation']=={'engineering':73,'research':17}
    assert not OUT.exists() and not PREP.exists()
    parser_check=read_json(PARSER_CHECK/'result.json')
    parser_ref=ref(ROOT/'tools/aer_claims_pdf_fields.py')
    assert parser_check['parser_sha256']==parser_ref['sha256'] and parser_check['case_count']==8
    assert parser_check['current_prose_to_table_comparisons']==parser_check['arithmetic_checks']==64
    prior_refs=[previous['evidence_ref'],previous['admin_review_ref'],ref(ROOT/'artifacts/aer-history-v34/artifact_bundle.json'),
        ref(ROOT/'artifacts/aer-claims-archive-final-checks-v1/artifact_bundle.json')]
    for item in prior_refs: assert file_hash(store.resolve(item['sha256']))==item['sha256']
    manifest=read_json(store.resolve(previous['evidence_ref']['sha256']))
    catalog_digest=manifest['files']['catalog.json']['sha256']; catalog_path=store.resolve(catalog_digest)
    assert catalog_path.read_bytes()==(CATALOG/'catalog.json').read_bytes()
    catalog=read_json(catalog_path); selected=catalog['selected_source_span_links']
    assert len(selected)==282 and all(allowed(row['url']) for row in selected)
    prior_source=read_json(OLD/'capture-receipt.json')
    reusable={row['url']:row for row in prior_source['sources'] if row['status']=='received'}
    reused=[row for row in selected if row['url'] in reusable]
    assert len(reused)==3 and len(selected)-len(reused)==MAX_CALLS
    contract=ref(ROOT/'docs/adaptive-etf-claims-history.md'); check_ref=store.freeze_tree(PARSER_CHECK)
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    write_json(PREP/'selection.json',{'catalog_source_sha256':catalog_digest,'selected':selected,
        'same_url_reuse':[{'url':r['url'],'sha256':reusable[r['url']]['sha256']} for r in reused]})
    write_json(PREP/'parser-check-ref.json',check_ref)
    for path in [Path(__file__),Path(parser_ref['path']),Path(contract['path'])]: shutil.copyfile(path,PREP/path.name)
    mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',278)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':74,'research':17}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One bounded engineering plan/attempt and278newrequests after282actual original links were fully enumerated;3sameURL originals reused and1oldrequest remains. All prior consumption, failures and science preserved.'})
    after=ledger.status(); write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'all_prior_work_and_usage_preserved':True,
        'budget_delta':{'trials':1,'attempts':1,'data_calls':278},'other_ceilings_and_scientific_rules_unchanged':True})
    prep=store.freeze_tree(PREP)
    memory=read_json(ROOT/'artifacts/aer-history-v34/history-application.json')['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'美国失业保险原周报、公布时点与季调修订来源核对',
        'difference':'Explicit source-only reopening after complete calendar enumeration; read each listed original and preserve separate vintages. No economic rule.',
        'scope':{'assets':['513100.SH','513500.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Missing original, calendar/PDF date mismatch, ambiguous field, unexplained same-document arithmetic or unidentified publication timing prevents full input qualification.',
        'priority_reason':'282individual official links are observed with no unexpected calendar week gaps after7declared cancellations;8existing PDFs pass independent prose/table/arithmetic checks.',
        'memory_query':'initial claims','memory_application':memory,'history_refs':prior_refs+[check_ref,prep],
        'reopening':{'reason':'Full observed-link collection after route review; preserve89/90 and all prior failures.',
            'evidence_refs':prior_refs+[check_ref,prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Verify every original weekly input before daily readiness or economic design.',
        'next_action':'Acquire exactly279new URLs, reuse3NAS originals, and inspect complete PDF fields/clocks with the frozen parser.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Every listed original may be available with consistent literal clocks/fields, while weekly revisions remain distinct and7cancelled reports remain absent.',
        'falsifier':'Any missing/contradictory original, ambiguous date/column or silently synthesized publication. Full PDF access alone does not prove daily readiness or first vintage.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':268435456},
        'diagnostic_question':'Are all282listed original claims releases readable with exact dates and internally consistent24cell national snapshots?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),
        'data_refs':prior_refs+[prep,check_ref,contract,parser_ref],
        'source_contract':{'selected_urls':selected,'reuse_urls':[row['url'] for row in reused],'max_actual_http_requests':MAX_CALLS,
            'automatic_redirects':False,'retries':0,'per_response_bytes':BYTE_CAP,'total_raw_byte_cap':RAW_CAP,'timeout_seconds':20,
            'candidate_designed':False,'source_ready_for_development':False,'first_vintage_certified':False,
            'all_new_storage_roots':[str(OUT),str(PREP),str(PARSER_CHECK)]}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-claims-history',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan)
    for path in [Path(__file__),Path(parser_ref['path'])]: shutil.copyfile(path,OUT/path.name)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl): return None
    opener=urllib.request.build_opener(NoRedirect()); rows=[]; calls=0; received=0
    for item in selected:
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat()}; started=time.perf_counter()
        try:
            if item['url'] in reusable:
                prior=reusable[item['url']]; raw=store.resolve(prior['sha256']).read_bytes()
                row.update(request_performed=False,reused_original_sha256=prior['sha256'],original_capture=prior['captured_at'],
                    http_status=prior['http_status'],content_type=prior['content_type'],final_url=prior['final_url'])
            else:
                assert calls<MAX_CALLS and received<RAW_CAP
                calls+=1; row['request_performed']=True
                request=urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0','Accept':'application/pdf'})
                try: response=opener.open(request,timeout=20)
                except urllib.error.HTTPError as exc: response=exc
                with response:
                    raw=response.read(min(BYTE_CAP,RAW_CAP-received)+1)
                    row.update(http_status=response.code,final_url=response.url,content_type=response.headers.get('Content-Type',''),
                        http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'),
                        location=response.headers.get('Location'))
                received+=len(raw)
            target=OUT/'raw'/f'{item["release_date_from_original_calendar"]}.bin'; target.parent.mkdir(exist_ok=True); target.write_bytes(raw)
            row.update(file=target.relative_to(OUT).as_posix(),bytes=len(raw),sha256=file_hash(target))
            assert len(raw)<=BYTE_CAP and received<=RAW_CAP,'Original response byte limit exceeded'
            assert row['http_status']==200 and raw.startswith(b'%PDF'),'Original URL did not return a200PDF'
            row['status']='received'
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':calls,'received_bytes':received,
            'remaining_originals':len(selected)-len(rows),'complete':len(rows)==len(selected),'automatic_redirects':False})
        if len(rows)%10==0 or row['status']!='received' or len(rows)==len(selected):
            print(json.dumps({'processed':len(rows),'http_calls':calls,'received_bytes':received,
                'failures':sum(r['status']!='received' for r in rows),'last_release':item['release_date_from_original_calendar']}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); receipt=read_json(OUT/'capture-receipt.json'); execution=read_json(OUT/'execution.json')
    assert receipt['complete'] and review['status'] in ['inconclusive','blocked_qualification','infrastructure_failure']
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    size=sum(p.stat().st_size for root in [OUT,PREP,PARSER_CHECK] for p in root.rglob('*') if p.is_file())
    assert size<=268435456,'New planned source artifact roots exceed frozen storage allowance'
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':size},
        reflection={key:review[key] for key in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-claims-history.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','finish']); args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
