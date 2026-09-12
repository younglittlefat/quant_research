"""Source90: explicit read-only archive form and recorded DOL redirects."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urljoin,urlsplit,urlunsplit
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
from aer_claims_source import Links,HOSTS,allowed
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-archive-v1'; PREP=ROOT/'artifacts/aer-claims-archive-preparation-v1'
OLD=ROOT/'artifacts/aer-claims-source-v1'; HISTORY=ROOT/'artifacts/aer-history-v34'
TRIAL='AER-CLAIMS-ARCHIVE-90'; DIRECTION='us-dol-weekly-claims-archive-route'
ARCHIVE='https://oui.doleta.gov/unemploy/archive.asp'
SCRIPT='https://oui.doleta.gov/javascript/selectyear.js'


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); s=before['state']; old=deepcopy(ledger.mandate(s))
    previous=read_json(ROOT/'reports/aer-claims-source.json')
    assert before['sha256']==previous['handoff']['ledger_sha256']=='ddf92740212855875b597f7fec826be90a19c80d5d523ecacb9314333337ad53'
    assert s['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert s['used']['trials']==old['budget']['trials']==89
    assert s['used']['attempts']==old['budget']['attempts']==88
    assert old['budget']['data_calls']-s['used']['data_calls']==6
    assert old['plan_allocation']=={'engineering':72,'research':17}
    assert not OUT.exists() and not PREP.exists()
    prior_refs=[previous['evidence_ref'],previous['admin_review_ref'],ref(HISTORY/'artifact_bundle.json'),
        ref(ROOT/'artifacts/aer-claims-source-finalization-v1/artifact_bundle.json')]
    for item in prior_refs: assert file_hash(store.resolve(item['sha256']))==item['sha256']
    source=read_json(OLD/'capture-receipt.json'); failures=[r for r in source['sources'] if r['status']=='unavailable']
    assert len(failures)==2 and all(r['kind']=='weekly_news' for r in failures)
    seeds=[{'kind':'year_script','url':SCRIPT,'method':'GET','fields':None}]
    seeds += [{'kind':'year_archive','url':ARCHIVE,'method':'POST','fields':{'report':'press','year':str(year),'submit':'Submit'}} for year in range(2021,2027)]
    seeds += [{'kind':'news_location','url':r['url'],'method':'GET','fields':None} for r in failures]
    contract=ref(ROOT/'docs/adaptive-etf-claims-archive.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    write_json(PREP/'source89-outcome.json',s['trials']['AER-CLAIMS-SOURCE-89'])
    write_json(PREP/'seeds.json',seeds)
    for path in [Path(__file__),ROOT/'tools/aer_claims_source.py',Path(contract['path'])]: shutil.copyfile(path,PREP/path.name)
    mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',6)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':73,'research':17}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One engineering plan/attempt and6requests to inspect actual DOL archive form and two observed failed redirects; preserve source89 outcome, failure charges and all scientific rules.'})
    after=ledger.status(); write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']: assert s[key]==after['state'][key]
    assert after['state']['versions'][:-1]==s['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'all_old_work_and_use_preserved':True,
        'budget_delta':{'trials':1,'attempts':1,'data_calls':6},'all_other_ceilings_and_science_unchanged':True})
    prep=store.freeze_tree(PREP)
    memory=read_json(HISTORY/'history-application.json')['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'美国失业保险原周报、公布时点与季调修订来源核对',
        'difference':'Explicit source-only reopening of89: use its actual form/JS and record original Location before any HTTPS route conversion. No new economic mechanism.',
        'scope':{'assets':['513100.SH','513500.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Archive list incomplete or ambiguous; original releases or publication clocks missing; no source readiness from sparse samples.',
        'priority_reason':'Retained source89 HTML contains exact historical form action/fields and script; two rejected redirects can now be diagnosed without hidden following.',
        'memory_query':'initial claims','memory_application':memory,'history_refs':prior_refs+[prep],
        'reopening':{'reason':'Actual source-route increment and explicit qualification enum; preserve89 outcome and rejected convergence.',
            'evidence_refs':prior_refs+[prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Read exact archive metadata/routes before complete original-PDF validation.',
        'next_action':'Enumerate official2021-2026 form responses and preserve observed redirects; no candidate design.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Exact year forms may enumerate full original release routes; explicit redirects may identify why two news pages failed.',
        'falsifier':'Form denies years, response not a real release list, unseen link synthesis or current revised data substituted for original releases.',
        'resources':{'seconds':1200.,'data_calls':12,'storage_bytes':67108864},
        'diagnostic_question':'Can observed official metadata enumerate original weekly releases and explain89redirect failures without rewriting its outcome?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),
        'data_refs':prior_refs+[prep,contract,ref(ROOT/'tools/aer_claims_source.py')],
        'source_contract':{'seeds':seeds,'max_actual_http_requests':12,'automatic_redirects':False,'retries':0,
            'allowed_hosts':sorted(HOSTS),'per_response_bytes':2097152,'total_raw_bytes':25165824,'timeout_seconds':20,
            'allowed_post':'Historical public archive read with report,year,submit only',
            'observed_http_to_https_conversion':'For at most one directly observed Location per failed news route, keep original hostname/path/query and record conversion hypothesis; no automatic certification.',
            'bulk_pdf_fetch':False,'source_ready_for_development':False,'candidate_designed':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-claims-archive',lease_seconds=1200)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); shutil.copyfile(__file__,OUT/Path(__file__).name)
    reused=[]; (OUT/'source89').mkdir()
    for row in source['sources']:
        if row['status']!='received': continue
        original=store.resolve(row['sha256']); target=OUT/'source89'/Path(row['file']).name
        shutil.copyfile(original,target); assert file_hash(target)==row['sha256']
        reused.append({'url':row['url'],'sha256':row['sha256'],'file':target.relative_to(OUT).as_posix(),'actual_nas_bytes_reused':True})
    write_json(OUT/'nas-source-reuse.json',{'source_bundle_ref':previous['evidence_ref'],'files':reused})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl): return None
    opener=urllib.request.build_opener(NoRedirect()); queue=deepcopy(seeds); rows=[]; received=0
    while queue and len(rows)<12:
        item=queue.pop(0); assert allowed(item['url']); start=time.perf_counter()
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        try:
            fields=item['fields']; data=urlencode(fields).encode('ascii') if fields else None
            request=urllib.request.Request(item['url'],data=data,method=item['method'],
                headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/pdf,application/javascript'})
            try: response=opener.open(request,timeout=20)
            except urllib.error.HTTPError as exc: response=exc
            with response:
                raw=response.read(2097153); status=response.code
                row.update(http_status=status,final_url=response.url,location=response.headers.get('Location'),
                    content_type=response.headers.get('Content-Type',''),http_date=response.headers.get('Date'),
                    http_last_modified=response.headers.get('Last-Modified'))
            received+=len(raw); target=OUT/'raw'/f'{len(rows):03}.bin'; target.parent.mkdir(exist_ok=True); target.write_bytes(raw)
            row.update(file=target.relative_to(OUT).as_posix(),bytes=len(raw),sha256=file_hash(target))
            assert len(raw)<=2097152 and received<=25165824
            row['status']='received' if 200<=status<300 else ('redirect_observed' if 300<=status<400 else 'http_error')
            if row['status']=='received' and item['kind']=='year_archive':
                parser=Links(); parser.feed(raw.decode('utf-8'))
                row['visible_release_links']=[{'url':urljoin(row['final_url'],link['href']),'text':' '.join(link['text'].split())}
                    for link in parser.links if '/press/' in urljoin(row['final_url'],link['href'])]
            if item['kind']=='news_location' and row.get('location'):
                location=urljoin(row['final_url'],row['location']); p=urlsplit(location)
                row['original_resolved_location']=location
                if p.scheme in ['http','https'] and p.hostname in HOSTS and not p.username and not p.password:
                    routed=urlunsplit(('https',p.netloc,p.path,p.query,p.fragment))
                    row['explicit_route_hypothesis']=routed
                    queue.append({'kind':'news_location_target','url':routed,'method':'GET','fields':None,
                        'parent':{'source_url':item['url'],'source_response_sha256':row['sha256'],'observed_location':location,
                            'http_to_https_hypothesis':location!=routed}})
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-start; rows.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':len(rows),'received_bytes':received,'queue':queue,
            'complete':not queue,'automatic_redirects':False})
        print(json.dumps({k:row.get(k) for k in ['kind','fields','status','http_status','bytes','location','error_type']}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json'); receipt=read_json(OUT/'capture-receipt.json')
    assert review['status'] in ['inconclusive','blocked_qualification','infrastructure_failure']
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={key:review[key] for key in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-claims-archive.json',summary)
    obj=store.stage_object(ROOT/'reports/aer-claims-archive.json'); store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','finish']); args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
