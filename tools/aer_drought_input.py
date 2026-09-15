"""Source86: explicit national USDM archive coverage before economic design."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
import argparse
import json
import re
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'artifacts/aer-drought-source-v1'
OUT=ROOT/'artifacts/aer-drought-input-v1'
PREP=ROOT/'artifacts/aer-drought-input-preparation-v1'
TRIAL='AER-DROUGHT-INPUT-86'
OLD_DIRECTION='usdm-retained-weekly-source'
DIRECTION='usdm-full-original-input'
HOSTS={'droughtmonitor.unl.edu','www.droughtmonitor.unl.edu'}
RECEIVE_CAP=1342177280
MAX_CALLS=1438

def allowed(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname in HOSTS and p.username is None and p.password is None

class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='a' and attrs.get('href'): self.links.append(attrs['href'])

class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        assert allowed(newurl),'Unexpected redirect host'
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def request(item):
    started=time.perf_counter(); row={**item,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
    try:
        assert allowed(item['url'])
        opener=urllib.request.build_opener(RestrictedRedirect())
        req=urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0','Accept':'text/csv,text/html,application/xml,application/pdf'})
        with opener.open(req,timeout=20) as response:
            raw=response.read(8388609)
            row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''),
                http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
        path=OUT/'raw'/f"{item['sequence']:04}.bin"; path.write_bytes(raw)
        row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw))
        assert len(raw)<=8388608
        row['status']='received'
    except Exception as exc:
        row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
    row['seconds']=time.perf_counter()-started
    return row

def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state)); handoff=ledger.handoff(compact=True)
    assert state['lease'] is None and not handoff['pending_trials']
    assert before['sha256']=='5c6116ad0b7fa80ea7529c6b7543dd4864f5f7d143eda9f0e648fc40e64ede05'
    assert state['mode']=='focused' and state['current_direction']==OLD_DIRECTION
    assert state['used']['trials']==old['budget']['trials']==85
    assert state['used']['attempts']==old['budget']['attempts']==84
    assert old['plan_allocation']=={'engineering':69,'research':16}
    assert handoff['budget_remaining']['data_calls']==57
    assert not OUT.exists() and not PREP.exists()
    preflight=ledger.preflight()
    original=state['trials']['AER-DROUGHT-SOURCE-85']
    assert original['status']=='completed' and original['outcome']['finding']['status']=='source_inspection_complete_input_not_qualified'
    oldref=original['outcome']['evidence_refs'][0]; manifest=read_json(store.resolve(oldref['sha256']))
    old_files={}
    for rel,obj in manifest['files'].items():
        actual=store.resolve(obj['sha256']); assert file_hash(actual)==obj['sha256'] and actual.stat().st_size==obj['byte_size']
        old_files[rel]=actual
    assert read_json(old_files['retained-inspection.json'])['intended_weeks']==289
    directories=read_json(old_files['observed-week-directories.json']); assert len(directories)==289
    oldreceipt=read_json(old_files['capture-receipt.json'])
    reused={s['url']:s for s in oldreceipt['sources'] if s['status']=='received'}
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',preflight)
    write_json(PREP/'source85-convergence-failure.json',{'finish_succeeded':True,'converge_succeeded':False,
        'error_type':'EvidenceError','error':'inconclusive convergence needs an explicit evidence insufficiency',
        'cause':'finding.status was source_inspection_complete_input_not_qualified, outside accepted statuses',
        'old_trial_unchanged':True,'source85_finish_or_capture_repeated':False,'old_settled_usage':original['attempts'][-1]['settled_usage']})
    write_json(PREP/'source85-nas-verification.json',{'bundle':oldref,'files':len(manifest['files']),'actual_bytes_verified':True})
    write_json(PREP/'observed-week-directories.json',directories)
    for path in [Path(__file__),ROOT/'docs/adaptive-etf-drought-input.md']:
        shutil.copyfile(path,PREP/path.name)
    summary={'result':original['outcome']['finding'],'evidence_ref':oldref,'handoff':handoff,
        'finish_succeeded':True,'convergence_failure':read_json(PREP/'source85-convergence-failure.json')}
    path=ROOT/'reports/aer-drought-source.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1; mandate['budget']['data_calls']+=1381
    mandate['plan_allocation']={'engineering':70,'research':16}; mandate['requirements_ref']=ref(ROOT/'docs/adaptive-etf-drought-input.md')
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One bounded engineering plan/attempt and1381requests for all289observed USDM directories and four original national tables per week; reuse7previous downloads. Preserve85finish/status error and all prior work/scientific rules.'})
    after=ledger.status(); write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'budget_delta':{'trials':1,'attempts':1,'data_calls':1381},
        'other_ceilings_and_scientific_rules_unchanged':True,'all_old_work_and_use_preserved':True})
    prep=store.freeze_tree(PREP)
    execute_capture(store,ledger,state,original,oldref,manifest,old_files,directories,reused,prep)

def resume_after_revision():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    assert not OUT.exists()
    before=read_json(PREP/'lane-before.json'); state=before['state']
    current=ledger.status(); assert current==read_json(PREP/'lane-after-revision.json')
    assert current['state']['mode']=='broad_search' and current['state']['lease'] is None
    assert TRIAL not in current['state']['trials'] and DIRECTION not in current['state']['directions']
    assert not ledger.handoff(compact=True)['pending_trials']
    assert current['state']['used']['trials']==85 and current['state']['used']['attempts']==84
    assert ledger.mandate(current['state'])['budget']['data_calls']-current['state']['used']['data_calls']==MAX_CALLS
    original=state['trials']['AER-DROUGHT-SOURCE-85']; oldref=original['outcome']['evidence_refs'][0]
    manifest=read_json(store.resolve(oldref['sha256'])); old_files={}
    for rel,obj in manifest['files'].items():
        actual=store.resolve(obj['sha256']); assert file_hash(actual)==obj['sha256'] and actual.stat().st_size==obj['byte_size']
        old_files[rel]=actual
    directories=read_json(old_files['observed-week-directories.json'])
    oldreceipt=read_json(old_files['capture-receipt.json']); reused={s['url']:s for s in oldreceipt['sources'] if s['status']=='received'}
    recovery=ROOT/'artifacts/aer-drought-input-preparation-recovery-v1'; assert not recovery.exists(); recovery.mkdir()
    write_json(recovery/'lane-before-resume.json',current)
    write_json(recovery/'preparation-failure.json',{'error_type':'EvidenceError',
        'error':'direction exists; converge or introduce an explicit new direction',
        'phase':'After one successful budget revision and frozen preparation, before plan/claim/HTTP',
        'original_preparation_ref':ref(PREP/'artifact_bundle.json'),'revision_not_repeated':True,
        'trial_or_attempt_not_spent_by_failed_preparation':True,'unique_direction_has_explicit_same_mechanism_reopening':True})
    write_json(recovery/'real-provider-preflight.json',ledger.preflight())
    for path in [Path(__file__),ROOT/'docs/adaptive-etf-drought-input.md']:
        shutil.copyfile(path,recovery/path.name)
    prep=store.freeze_tree(recovery)
    assert ledger.status()==current
    execute_capture(store,ledger,state,original,oldref,manifest,old_files,directories,reused,prep)

def execute_capture(store,ledger,state,original,oldref,manifest,old_files,directories,reused,prep):
    memory=original['memory_application']+' Source85actual289directorylinks and30samplecells justify complete verification only; original wrong status and XML406 remain.'
    direction={k:deepcopy(state['directions'][OLD_DIRECTION][k]) for k in
        ['direction_id','mechanism','difference','scope','data_status','first_falsifier','priority_reason','memory_query']}
    direction.update(direction_id=DIRECTION,memory_application=memory,history_refs=[oldref,prep],
        reopening={'reason':'Source85 identified all289original week directories; verify every field/date and append an explicit insufficiency status without altering85.',
            'evidence_refs':[oldref,prep]})
    ledger.direction(direction)
    ledger.decide({'mode':'focused','direction_id':DIRECTION,
        'reason':'Complete retained original USDM coverage before any economic design; preserve source85 status error.',
        'next_action':'Fetch only explicitly linked full-span national PDFs, then check all original values/releases and daily/market eligibility.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Complete1156national PDFs may match6936originalAPIcells and support full conditional1222day inputs; first-vintage and deployment remain uncertified.',
        'falsifier':'Missing or contradictory original field/geography/release, unresolved publication anomaly, lookahead, market input or source identity gap blocks candidate design.',
        'resources':{'seconds':7200.,'data_calls':MAX_CALLS,'storage_bytes':1610612736},
        'diagnostic_question':'Do every national table/release and all24weekly fields support auditable conditional inputs on the realBase calendar?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[oldref,prep,ref(ROOT/'docs/adaptive-etf-drought-input.md')],
        'source_contract':{'all_observed_directories':289,'exact_national_tables_per_week':4,'total_pdf_tables':1156,
            'max_new_directory_requests':287,'max_new_pdf_requests':1151,'max_calls':MAX_CALLS,'receive_cap':RECEIVE_CAP,
            'response_cap':8388608,'workers':2,'timeout_seconds':20,'retries':0,
            'ready_requires_all_original_tables_and_full_daily_and_market_validation':True,'candidate_designed':False,'first_vintage_certified':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-drought-input',lease_seconds=7200)['token']
    OUT.mkdir(); (OUT/'raw').mkdir(); (OUT/'reuse').mkdir()
    write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); shutil.copyfile(__file__,OUT/Path(__file__).name)
    # Retain all original CSV rows and prior source metadata with verified NAS provenance.
    mapping=[]
    for rel,actual in old_files.items():
        if rel.startswith('raw/') or rel in ['capture-receipt.json','api-original-rows.json','api-year-overlaps.json',
            'retained-inspection.json','observed-week-directories.json','pdf-extraction.json','review.json']:
            dest=OUT/'reuse'/rel; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(actual,dest)
            assert file_hash(dest)==manifest['files'][rel]['sha256']
            mapping.append({'original_bundle':oldref['sha256'],'member':rel,'destination':dest.relative_to(OUT).as_posix(),
                **manifest['files'][rel]})
    write_json(OUT/'nas-reuse-mapping.json',mapping)
    rows=[]; received=0; calls=0; sequence=0; started=time.perf_counter(); skipped=[]
    def save():
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':calls,'received_bytes':received,'complete':False,'skipped':skipped})
    def batch(items):
        nonlocal received,calls,sequence
        jobs=[]
        for item in items:
            if item['url'] in reused:
                oldsrc=reused[item['url']]
                rows.append({**oldsrc,**item,'status':'nas_reused','request_performed':False,'file':'reuse/'+oldsrc['file'],
                    'original_bundle':oldref['sha256']})
            else: jobs.append(item)
        iterator=iter(jobs); exhausted=False
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending={}
            while pending or not exhausted:
                while len(pending)<2 and not exhausted:
                    try: item=next(iterator)
                    except StopIteration: exhausted=True; break
                    if calls>=MAX_CALLS or received+16777218>RECEIVE_CAP or time.perf_counter()-started>6000:
                        skipped.append({**item,'reason':'bounded_capture_cap'}); skipped.extend({**r,'reason':'bounded_capture_cap'} for r in iterator)
                        exhausted=True; break
                    item={**item,'sequence':sequence}; sequence+=1; calls+=1
                    future=pool.submit(request,item); pending[future]=item
                if not pending: break
                done,_=wait(pending,return_when=FIRST_COMPLETED)
                for future in done:
                    row=future.result(); pending.pop(future); rows.append(row); received+=row.get('bytes',0)
                    if len(rows)%20==0:
                        save(); print(json.dumps({'processed':len(rows),'calls_dispatched':calls,'received_bytes':received,
                            'unavailable':sum(r['status']=='unavailable' for r in rows)}),flush=True)
        save()
    batch([{'kind':'week_directory','url':d['url'],'map_date':d['map_date'],
        'parent':{'sha256':d['parent_sha256'],'observed_href':d['observed_href']}} for d in directories])
    pdfjobs=[]; directory_checks=[]
    for row in list(rows):
        if row['kind']!='week_directory' or row['status'] not in ['received','nas_reused']: continue
        parser=Links(); parser.feed((OUT/row['file']).read_text(encoding='utf-8'))
        expected={row['map_date']+'_'+area+'_'+form+'.pdf' for area in ['conus','total'] for form in ['cat','trd']}
        found={}
        for href in parser.links:
            url=urljoin(row.get('final_url',row['url']),href); name=unquote(urlsplit(url).path).rsplit('/',1)[-1]
            if name in expected and allowed(url): found.setdefault(name,set()).add(url)
        valid=set(found)==expected and all(len(values)==1 for values in found.values())
        directory_checks.append({'map_date':row['map_date'],'source_sha256':row['sha256'],
            'exact_four_unique_files':valid,'found':{k:sorted(v) for k,v in found.items()}})
        if valid:
            for name,urls in sorted(found.items()):
                pdfjobs.append({'kind':'national_pdf','url':next(iter(urls)),'map_date':row['map_date'],'pdf_name':name,
                    'parent':{'url':row.get('final_url',row['url']),'sha256':row['sha256']}})
    write_json(OUT/'directory-checks.json',directory_checks)
    assert len(pdfjobs)<=1156 and calls+sum(j['url'] not in reused for j in pdfjobs)<=MAX_CALLS
    batch(pdfjobs)
    write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':calls,'received_bytes':received,
        'complete':not skipped,'skipped':skipped,'directory_checks_complete':len(directory_checks)==289 and all(r['exact_four_unique_files'] for r in directory_checks),
        'pdf_jobs':len(pdfjobs),'successful_pdf_tables':sum(r['kind']=='national_pdf' and r['status'] in ['received','nas_reused'] for r in rows)})
    print(json.dumps({'capture_complete':not skipped,'calls':calls,'received_bytes':received,
        'successful_pdf_tables':sum(r['kind']=='national_pdf' and r['status'] in ['received','nas_reused'] for r in rows)}),flush=True)

def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json'); receipt=read_json(OUT/'capture-receipt.json')
    assert review['status'] in ['inconclusive','blocked_qualification','infrastructure_failure']
    assert not review['candidate_designed'] and review['candidate_returns'] is None and not review['deployment_qualified']
    if review['source_ready_for_development']:
        assert review['full_original_pdf_validation_passed'] and review['full_daily_and_market_validation_passed']
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-drought-input.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'source_ready_for_development':review['source_ready_for_development'],'evidence_ref':bundle,'handoff':summary['handoff']},ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','resume-after-revision','finish']); args=parser.parse_args()
    {'capture':capture,'resume-after-revision':resume_after_revision,'finish':finish}[args.action]()
