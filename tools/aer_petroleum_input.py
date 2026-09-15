"""Source96 bounded capture and admission of original petroleum stock inputs."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit
import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_petroleum_source import Links

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-input-v1'
PREP=ROOT/'artifacts/aer-petroleum-input-preparation-v1'
CHECK=ROOT/'artifacts/aer-petroleum-parser-check-v1'
RECOVERY=ROOT/'artifacts/aer-petroleum-input-recovery-v1'
RECOVERY2=ROOT/'artifacts/aer-petroleum-input-startup-v2'
TRIAL='AER-PETROLEUM-INPUT-96'
DIRECTION='us-eia-weekly-petroleum-complete-input'
MAX_CALLS=566
BYTE_CAP=8388608
RAW_CAP=83886080
STORAGE_CAP=335544320


def allowed(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname=='www.eia.gov' and p.username is None and p.password is None


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state)); handoff=ledger.handoff(compact=True)
    assert before['sha256']=='befc4f4fe66d9c3a2a17d61ba27cf76c0c0da44676f6c22891b8626772c89e71'
    assert handoff['lease'] is None and not handoff['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==95 and state['used']['attempts']==old['budget']['attempts']==94
    assert state['used']['data_calls']==2993 and old['budget']['data_calls']==2996
    assert old['plan_allocation']=={'engineering':77,'research':18}
    assert not OUT.exists() and not PREP.exists()
    source95=read_json(ROOT/'reports/aer-petroleum-source.json'); manifest95=read_json(store.resolve(source95['evidence_ref']['sha256']))
    selection=read_json(store.resolve(manifest95['files']['inspection/archive-rows.json']['sha256']))['records']
    selection=sorted([r for r in selection if '2021-01-01'<=r['release_date']<='2026-07-16'],key=lambda r:(r['release_date'],r['data_week']))
    assert len(selection)==289 and len({r['data_week'] for r in selection})==289
    samples=read_json(store.resolve(manifest95['files']['capture-receipt.json']['sha256']))['sources']
    reusable={r['url']:r for r in samples if r['status']=='received' and (r['kind'].startswith('sample_') or r['kind']=='table1_pdf')}
    assert len(reusable)==12
    parser_check=read_json(CHECK/'validation.json')
    assert parser_check['sample_count']==6 and parser_check['cells_checked']==798
    assert parser_check['parser_sha256']==file_hash(ROOT/'tools/aer_petroleum_fields.py')
    source93=ref(ROOT/'artifacts/aer-claims-input-v1/artifact_bundle.json'); market_manifest=read_json(store.resolve(source93['sha256']))
    market={k:v for k,v in market_manifest['files'].items() if k.startswith('market/') or k=='market-input-check.json'}
    assert len(market)==617 and sum(v['byte_size'] for v in market.values())==197549784
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    search=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','EIA','--limit','50'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    assert search.returncode==0,'Current central history retrieval failed'
    result=json.loads(search.stdout); write_json(PREP/'central-history-search.json',result)
    assert result['continuous']['ledger_sha256']==before['sha256'] and not result['legacy']['results_truncated']
    assert ledger.status()==before
    contract=ref(ROOT/'docs/adaptive-etf-petroleum-input.md')
    code=[Path(__file__),ROOT/'tools/aer_petroleum_fields.py',ROOT/'tools/aer_petroleum_daily.py',
        ROOT/'tools/aer_petroleum_inspect.py',Path(contract['path'])]
    for path in code: shutil.copyfile(path,PREP/path.name)
    check_ref=store.freeze_tree(CHECK)
    refs=[source95['evidence_ref'],ref(ROOT/'artifacts/aer-petroleum-source-review-v1/artifact_bundle.json'),
        ref(ROOT/'artifacts/aer-history-v36/artifact_bundle.json'),source93,check_ref]
    write_json(PREP/'source-selection.json',{'releases':selection,'reusable':reusable,'source95_ref':source95['evidence_ref'],
        'market_source93_ref':source93,'market_selection':market,'sample_check_ref':check_ref})
    mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',563),('storage_bytes',STORAGE_CAP)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':78,'research':18}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old and mandate['budget']['seconds']==old['budget']['seconds']
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Complete289observed original petroleum releases after95sixPDFchecks;1engineeringplan1attempt563newcalls plus3existing,320MiB measured raw/market capacity. Preserve all prior failures,usage and scientific rules.'})
    after=ledger.status()
    for key in ['used','trials','exposures','confirmations','rounds']: assert state[key]==after['state'][key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'lane-after-revision.json',after)
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'budget_delta':{'trials':1,'attempts':1,'data_calls':563,'storage_bytes':STORAGE_CAP},
        'all_old_used_trials_exposure_confirmations_rounds_and_science_unchanged':True})
    prep=store.freeze_tree(PREP)
    execute_registered(store,ledger,source95,selection,reusable,code,refs,prep,contract)


def execute_registered(store,ledger,source95,selection,reusable,code,refs,prep,contract,*,already_focused=False):
    source93=ref(ROOT/'artifacts/aer-claims-input-v1/artifact_bundle.json')
    memory=read_json(ROOT/'artifacts/aer-history-v36/history-application.json')['memory_application']
    if not already_focused:
        ledger.direction({'direction_id':DIRECTION,'mechanism':'EIA美国石油原周报、延期发布日期及载体来源核对',
            'difference':'Same source direction, now validate all289original report identities and daily inputs; no new economic mechanism.',
            'scope':{'assets':['159981.SZ','511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
            'data_status':'backfillable','first_falsifier':'Any missing original, inconsistent stock identity, metadata beyond conditional date bound or changed Base input blocks admission.',
            'priority_reason':'Actual six PDF stock panels and289consecutive archive weeks make a bounded complete source check possible.',
            'memory_query':'EIA','memory_application':memory,'history_refs':refs+[prep],
            'reopening':{'reason':'Concrete full original PDF route after95; preserve CSV406 and all prior source/strategy failures.','evidence_refs':refs+[prep]}})
        ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Complete actual historical inputs before any A209 formula.',
            'next_action':'Read283new release pages and their observedTable1PDFs, reuse12NASobjects, then conditional full-field and market validation.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'expected':'All289retained report stock tables may support conditional daily input; full source must pass without metadata or identity gaps.',
        'falsifier':'Missing/ambiguous source, unparsed date/field, metadata later than conditional bound, inconsistent original arithmetic or altered market semantics.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':STORAGE_CAP},
        'diagnostic_question':'Can all original stock fields and1222Base-day inputs be independently verified under actual8000point permissions?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs+[prep,contract],
        'source_contract':{'selected_releases':selection,'reuse_urls':list(reusable),'max_new_logical_requests':MAX_CALLS,
            'allowed_hosts':['www.eia.gov'],'timeout_seconds':20,'retries':0,'response_byte_cap':BYTE_CAP,'raw_byte_cap':RAW_CAP,
            'only_observed_table1_pdf_links':True,'stock_rows':19,'columns_per_row':7,
            'fields_parser_ref':ref(ROOT/'tools/aer_petroleum_fields.py'),'daily_validator_ref':ref(ROOT/'tools/aer_petroleum_daily.py'),
            'shared_sample_parser_ref':ref(ROOT/'tools/aer_petroleum_inspect.py'),'market_source93_ref':source93,
            'conditional_availability':'Own release date+1calendar day00:00America/New_York; reject later/unknownPDFmetadata; China23:59cutoff; maxage21days; latestdataweekwins equalclock.',
            'source_ready_for_development':False,'first_vintage_certified':False,'candidate_designed':False,
            'all_new_storage_roots':[str(OUT),str(PREP),str(CHECK),str(RECOVERY),str(RECOVERY2)]}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-petroleum-input',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); write_json(OUT/'selected-releases.json',selection)
    for path in code: shutil.copyfile(path,OUT/path.name)
    redirects=[]
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            redirects.append({'from':req.full_url,'to':newurl,'code':code,'allowed':allowed(newurl)})
            assert allowed(newurl),'Unexpected redirect host'
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(RestrictedRedirect()); rows=[]; calls=0; received=0
    def fetch(item):
        nonlocal calls,received
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':False}
        started=time.perf_counter(); redirect_start=len(redirects)
        try:
            assert allowed(item['url'])
            if item['url'] in reusable:
                prior=reusable[item['url']]; raw=store.resolve(prior['sha256']).read_bytes()
                row.update(status='nas_reused',original_capture=prior['captured_at'],original_source95=source95['evidence_ref']['sha256'],
                    http_status=prior['http_status'],content_type=prior['content_type'],final_url=prior['final_url'],reused_sha256=prior['sha256'])
            else:
                assert calls<MAX_CALLS and received<RAW_CAP,'Frozen request/raw cap reached'
                calls+=1; row['request_performed']=True
                req=urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/pdf'})
                try: response=opener.open(req,timeout=20)
                except urllib.error.HTTPError as exc: response=exc
                with response:
                    raw=response.read(min(BYTE_CAP,RAW_CAP-received)+1)
                    row.update(http_status=response.code,final_url=response.url,content_type=response.headers.get('Content-Type',''),
                        http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
                received+=len(raw); row['status']='received'
            path=OUT/'raw'/f'{item["data_week"]}-{item["kind"]}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw))
            assert len(raw)<=BYTE_CAP and received<=RAW_CAP and row['http_status']==200
            if item['kind']=='table1_pdf': assert raw.startswith(b'%PDF')
        except Exception as exc: row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:700])
        row['seconds']=time.perf_counter()-started; row['redirects']=redirects[redirect_start:]; rows.append(row)
        return row
    for index,identity in enumerate(selection):
        page=fetch({**identity,'kind':'release_page'})
        if page['status'] in ['received','nas_reused']:
            try:
                parser=Links(); parser.feed((OUT/page['file']).read_text(encoding='utf-8'))
                urls=list(dict.fromkeys(urljoin(page['final_url'],r['href']) for r in parser.links
                    if urlsplit(urljoin(page['final_url'],r['href'])).path.lower().endswith('/table1.pdf')))
                assert len(urls)==1 and allowed(urls[0]),'Missing/ambiguous originalTable1PDF link'
                page['selected_pdf_link']=urls[0]
                fetch({'kind':'table1_pdf','url':urls[0],'release_date':identity['release_date'],'data_week':identity['data_week'],
                    'parent':{'url':identity['url'],'sha256':page['sha256']}})
            except Exception as exc: page.update(link_error_type=type(exc).__name__,link_error=str(exc)[:700])
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':calls,'received_bytes':received,'redirects':redirects,
            'processed_release_pages':index+1,'complete':index+1==len(selection),'logical_request_definition':True})
        if (index+1)%10==0 or page['status']=='unavailable' or index+1==len(selection):
            print(json.dumps({'release_pages_processed':index+1,'calls':calls,'raw_bytes':received,
                'failed_sources':sum(r['status']=='unavailable' or bool(r.get('link_error')) for r in rows)}),flush=True)


def resume_after_direction_rejection():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    current=ledger.status(); expected=read_json(PREP/'lane-after-revision.json')
    assert current==expected and current['sha256']=='0e5b6cca79a4843fe7f93b3ab7124909339b34eb98f719fb57200866e89180b8'
    assert current['state']['lease'] is None and TRIAL not in current['state']['trials']
    assert not OUT.exists() and not RECOVERY.exists()
    selected=read_json(PREP/'source-selection.json'); source95={'evidence_ref':selected['source95_ref']}
    selection=selected['releases']; reusable=selected['reusable']
    assert len(selection)==289 and len(reusable)==12
    contract=ref(ROOT/'docs/adaptive-etf-petroleum-input.md')
    assert contract==ledger.mandate(current['state'])['requirements_ref']
    code=[Path(__file__),ROOT/'tools/aer_petroleum_fields.py',ROOT/'tools/aer_petroleum_daily.py',ROOT/'tools/aer_petroleum_inspect.py',Path(contract['path'])]
    for path in code[1:]: assert path.read_bytes()==(PREP/path.name).read_bytes()
    refs=[selected['source95_ref'],ref(ROOT/'artifacts/aer-petroleum-source-review-v1/artifact_bundle.json'),
        ref(ROOT/'artifacts/aer-history-v36/artifact_bundle.json'),selected['market_source93_ref'],selected['sample_check_ref']]
    prep=ref(PREP/'artifact_bundle.json'); store.resolve(prep['sha256'])
    RECOVERY.mkdir(); write_json(RECOVERY/'lane-before-resume.json',current)
    write_json(RECOVERY/'startup-rejection.json',{'error':'direction exists; converge or introduce an explicit new direction',
        'stage':'ledger.direction after successful bounded revision and preparation archive',
        'original_controller_ref':ref(PREP/'aer_petroleum_input.py'),'actual_controller_ref':ref(__file__),
        'resolution':'Unique complete-input engineering-stage direction identity; same petroleum source, selected files, parser, clock and budget.',
        'no_plan_attempt_or_http_before_rejection':True,'revision_repeated':False,'old_directions_and_failures_retained':True})
    shutil.copyfile(__file__,RECOVERY/Path(__file__).name)
    recovery_ref=store.freeze_tree(RECOVERY); refs.append(recovery_ref)
    execute_registered(store,ledger,source95,selection,reusable,code,refs,prep,contract)


def resume_focused():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    current=ledger.status()
    assert current['sha256']=='765b0b1c488cc45e7ea099de966e72e1c83c2b697e9185171a9793b1910e654a'
    assert current['state']['lease'] is None and TRIAL not in current['state']['trials']
    assert current['state']['mode']=='focused' and DIRECTION in current['state']['directions']
    assert not OUT.exists() and not RECOVERY2.exists()
    selected=read_json(PREP/'source-selection.json'); source95={'evidence_ref':selected['source95_ref']}
    contract=ref(ROOT/'docs/adaptive-etf-petroleum-input.md')
    assert contract==ledger.mandate(current['state'])['requirements_ref']
    code=[Path(__file__),ROOT/'tools/aer_petroleum_fields.py',ROOT/'tools/aer_petroleum_daily.py',ROOT/'tools/aer_petroleum_inspect.py',Path(contract['path'])]
    for path in code[1:]: assert path.read_bytes()==(PREP/path.name).read_bytes()
    refs=[selected['source95_ref'],ref(ROOT/'artifacts/aer-petroleum-source-review-v1/artifact_bundle.json'),
        ref(ROOT/'artifacts/aer-history-v36/artifact_bundle.json'),selected['market_source93_ref'],selected['sample_check_ref'],ref(RECOVERY/'artifact_bundle.json')]
    prep=ref(PREP/'artifact_bundle.json'); store.resolve(prep['sha256'])
    RECOVERY2.mkdir(); write_json(RECOVERY2/'lane-before-resume.json',current)
    write_json(RECOVERY2/'startup-error.json',{'error':'NameError:source93 while constructing plan payload',
        'stage':'after successful direction/decide, before plan/claim/HTTP',
        'failed_actual_controller_ref':ref(RECOVERY/'aer_petroleum_input.py'),'actual_controller_ref':ref(__file__),
        'resolution':'Resolve same frozen source93 reference inside extracted execution function; resume existing focused direction.',
        'revision_direction_plan_claim_or_http_repeated':False,'no_attempt_or_source_call_before_failure':True})
    shutil.copyfile(__file__,RECOVERY2/Path(__file__).name)
    recovery_ref=store.freeze_tree(RECOVERY2); refs.append(recovery_ref)
    execute_registered(store,ledger,source95,selected['releases'],selected['reusable'],code,refs,prep,contract,already_focused=True)


def market():
    assert read_json(OUT/'field-review.json')['all_original_fields_valid']
    store=CentralStore(); selection=read_json(PREP/'source-selection.json'); reused=[]
    assert not (OUT/'market').exists()
    for name,obj in selection['market_selection'].items():
        actual=store.resolve(obj['sha256']); dest=OUT/('prior-market-input-check.json' if name=='market-input-check.json' else name)
        dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(actual,dest); assert file_hash(dest)==obj['sha256']
        reused.append({'source_file':name,'destination':dest.relative_to(OUT).as_posix(),**obj,'actual_nas_read':True})
        if len(reused)%200==0: print(json.dumps({'market_members_reused':len(reused)}),flush=True)
    write_json(OUT/'market-reuse.json',{'source_ref':selection['market_source93_ref'],'members':reused,'count':len(reused),'bytes':197549784})
    print(json.dumps({'market_members_reused':len(reused),'new_http_requests':0}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); receipt=read_json(OUT/'capture-receipt.json'); execution=read_json(OUT/'execution.json')
    assert receipt['complete'] and review['status'] in ['inconclusive','blocked_qualification','infrastructure_failure']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    if review['source_ready_for_development']:
        assert read_json(OUT/'daily-validation.json')['full_daily_and_market_validation_passed']
        assert read_json(OUT/'field-review.json')['all_original_fields_valid']
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    size=sum(p.stat().st_size for directory in [OUT,PREP,CHECK,RECOVERY,RECOVERY2] for p in directory.rglob('*') if p.is_file())
    assert size<=STORAGE_CAP
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':size},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-petroleum-input.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'source_ready_for_development':review['source_ready_for_development'],'evidence_ref':bundle,'handoff':summary['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','resume-direction','resume-focused','market','finish']); args=parser.parse_args()
    {'capture':capture,'resume-direction':resume_after_direction_rejection,'resume-focused':resume_focused,'market':market,'finish':finish}[args.action]()
