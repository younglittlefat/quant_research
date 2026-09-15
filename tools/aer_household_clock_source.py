"""Source162: four observed catalog/detail pairs for real publication-clock gaps."""
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit
import json, shutil, subprocess, time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_survey_source import inspect, ref, now, CURL, RESPONSE_CAP
from aer_household_clock_discovery import ROOT, OUT as DISCOVERY, PREP as DISCOVERY_PREP, BEFORE, PARENT, PERIODS

OUT=ROOT/'artifacts/aer-household-clock-source-v1';PREP=ROOT/'artifacts/aer-household-clock-preparation-v1'
TRIAL='AER-HOUSEHOLD-CLOCK-SOURCE-162';DIRECTION='nbs-household-report-clock-alias-source';OLD_DIRECTION='nbs-household-full-period-original-source'
SECONDS=600;CAP=64*1024**2;MAX_CALLS=8
CODE=['tools/aer_household_clock_source.py','tools/aer_household_clock_discovery.py','tools/aer_household_survey_source.py',
    'tools/aer_energy_output_source.py','tools/aer_treasury_calendar_source.py','docs/adaptive-etf-household-clock-source.md']


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and before==read_json(DISCOVERY/'lane-before.json') and h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not OUT.exists() and not PREP.exists()
    prior=read_json(ROOT/'reports/aer-household-full-review.json');assert prior['ledger_sha256']==BEFORE and s.get('history_review',prior['history_review_key'])==(prior['central_body'],prior['history_review_revision'])
    route_proof=read_json(DISCOVERY/'browser-routes.json');routes=route_proof['routes'];assert [r['period'] for r in routes]==PERIODS and route_proof['navigation_total']==10<=12
    pages=[{'role':'catalog','period':r['period'],'title':r['title'],'url':r['catalog'],'expected_detail_url':r['url']} for r in routes]
    pages += [{'role':'report_alias',**r} for r in routes]
    for page in pages:
        u=urlsplit(page['url']);assert u.scheme=='https' and u.hostname=='www.stats.gov.cn' and not u.query and not u.fragment
    initial=read_json(DISCOVERY_PREP/'plan.json');queries=initial['initial_queries']+[
        '"2022年前三季度居民收入和消费支出情况" "10:00" 国家统计局','"2022年居民收入和消费支出情况" "10:00" 国家统计局',
        '"2022年一季度居民收入和消费支出情况" "202302"','"2024年一季度居民收入和消费支出情况" "2024/04/16"',
        '"2022年前三季度居民收入和消费支出情况" "202302"','"2022年居民收入和消费支出情况" "202302"',*route_proof['final_two_search_variants']['queries']]
    assert len(queries)==initial['max_web_queries']==12 and len(list(DISCOVERY.glob('web-*-output.txt')))==5
    write_json(DISCOVERY/'final-discovery.json',{'queries':queries,'search_query_count':12,'web_open_count':2,'browser_navigation_count':8,'pages':pages,
        'search_results_are_not_route_qualification':True,'formal_catalog_GETs_required':True,'candidate_designed':False})
    shutil.copyfile(__file__,DISCOVERY/'route-freeze-driver.py');discovery=s.freeze_tree(DISCOVERY)
    sm=read_json(s.resolve(prior['source_ref']['sha256']))['files'];rm=read_json(s.resolve(prior['review_ref']['sha256']))['files']
    records=read_json(s.resolve(rm['original-review.json']['sha256']))['sources'];gaps=[r for r in records if r['publication_clock_gap']];assert [r['period'] for r in gaps]==PERIODS
    calls=read_json(s.resolve(sm['capture.json']['sha256']))['sources'];selection={}
    for p in PERIODS:
        index=next(i for i,r in enumerate(calls) if r['period']==p)
        for name,item in sm.items():
            if name.startswith(f'raw/{index:03}/'):selection[name]=item
    review_selection={name:rm[name] for name in ['original-review.json','original-statistics.json','component-equations.json','readback.json']}
    old=deepcopy(l.mandate(state));assert state['used']['trials']==old['budget']['trials']==161 and state['used']['attempts']==old['budget']['attempts']==160 and old['plan_allocation']=={'engineering':137,'research':24}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']>=MAX_CALLS and h['budget_remaining']['storage_bytes']>=CAP
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(ROOT/CODE[-1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h);write_json(PREP/'mandate.json',mandate)
    pf={'pages':pages,'routes':routes,'discovery_ref':discovery,'source161_ref':prior['source_ref'],'review161_ref':prior['review_ref'],
        'source161_selection':selection,'review161_selection':review_selection,'original_gaps':gaps,'code_refs':{n:ref(ROOT/n) for n in CODE},'curl_ref':ref(CURL),'git_parent':PARENT,
        'tracked_source_hashes':{n:file_hash(ROOT/n) for n in subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()}}
    write_json(PREP/'preflight.json',pf)
    for name in CODE:
        p=PREP/'code'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
    prep=s.freeze_tree(PREP);memory=state['trials']['AER-HOUSEHOLD-FULL-SOURCE-161']['reflection']['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-06-30'},
        'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},'expected':'Four exact official same-report aliases supply actualrelease clocks andoriginal tables comparable to Source161 date-only wrappers.',
        'falsifier':'Catalog lacks exactalias, responsefails, titles/tables differ or ownrelease clockabsent; anysuchgap remainsunqualified.',
        'diagnostic_question':'Can four observed officialaliases resolve actualpublication clockgaps whilepreserving originalfield/version identities?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[discovery,prior['source_ref'],prior['review_ref'],prep,mandate['requirements_ref']],
        'source_contract':{'pages':pages,'max_GETs':8,'automatic_retries':0,'automatic_redirects':False,'max_response_bytes':RESPONSE_CAP,
            'catalog_provenance':'Formalrawcatalog mustcontain exactobserved detailURL andtitle. No guessedURLs ornewnavigation.',
            'comparison':'Rawtable comparison withactual Source161 fourwrappers; do not silentlyreplace differingvalues. Preserve original21periodfield/annualscope review.',
            'clock':'Ownvisible/metadata clocks only; composition,URL,HTTP andcapture retainedseparately; nofirstvintagecertification.',
            'candidate_designed':False,'source_ready_for_development':False}}
    assert l.status()==before
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'ActualSource161 fourdate-only gaps andobserved officialcataloglinks justifyonebounded8GET sourcecontinuation. Addoneengineeringplan/attempt only;oldresourceceilings,charges andscience unchanged.'})
    changed=l.status()['state'];expected=deepcopy(state['directions'])
    for d in expected.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    assert changed['directions']==expected and changed['versions'][:-1]==state['versions']
    for k in ['used','trials','exposures','rounds','confirmations']:assert changed[k]==state[k]
    d={k:deepcopy(state['directions'][OLD_DIRECTION][k]) for k in ['mechanism','scope','data_status']}
    d.update(direction_id=DIRECTION,difference='Explicitsame-source reopening forfourdocument-date-only clockgaps; fourcatalogs plusfourfrozenaliases,notnew economicmechanism.',
        first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_query='居民收入和消费支出',memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Fulloriginal auditidentifiedfour preciseclockgaps andactualbrowsercatalogaliases nowobserved; preserveallpriororiginals,failuresandcharges.','evidence_refs':[prior['source_ref'],prior['review_ref'],discovery,prep]})
    l.direction(d);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Captureeightfrozen catalog/detailpages andverifyclock/fieldidentity beforeactualinputprepare orA215.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-household-clock-source',lease_seconds=900)['token'];started=time.perf_counter();OUT.mkdir()
    write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':now()});shutil.copytree(PREP,OUT/'provenance/preparation');copies=[]
    for group,selected in [('source161',selection),('review161',review_selection)]:
        for name,obj in selected.items():
            p=OUT/'inputs'/group/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(obj['sha256']).read_bytes());assert file_hash(p)==obj['sha256'];copies.append({'group':group,'name':name,'original_ref':obj,'copied_ref':ref(p)})
    write_json(OUT/'input-provenance.json',{'copies':copies});rows=[]
    for i,page in enumerate(pages):
        folder=OUT/'raw'/f'{i:03}';folder.mkdir(parents=True);body=folder/'response.body';header=folder/'headers.txt';row={**page,'request_performed':True,'started_at':now()}
        cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',page['url']]
        try:
            p=subprocess.run(cmd,capture_output=True,timeout=40);(folder/'curl-stdout.json').write_bytes(p.stdout);(folder/'curl-stderr.txt').write_bytes(p.stderr)
            meta=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=meta['http_code'],redirects=meta['num_redirects'],content_type=meta['content_type'],normal_TLS_verification=True)
            assert p.returncode==0 and meta['http_code']==200 and meta['num_redirects']==0 and meta['ssl_verify_result']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            decoded,inspection=inspect(body.read_bytes(),meta['content_type']);(folder/'decoded.html').write_bytes(decoded.encode('utf-8'));write_json(folder/'inspection.json',inspection)
            row.update(status='received',inspection_ref=ref(folder/'inspection.json'),table_count=inspection['table_count'],cell_count=inspection['cell_count'],two_table_parsers_equal=inspection['two_table_parsers_equal'])
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(folder/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(folder/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
        if body.exists():row.update(body_ref=ref(body),bytes=body.stat().st_size)
        if header.exists():row['headers_ref']=ref(header)
        row['finished_at']=now();write_json(folder/'receipt.json',row);rows.append(row);write_json(OUT/'capture.json',{'calls':len(rows),'sources':rows,'complete':len(rows)==8})
        print(json.dumps({k:row.get(k) for k in ['period','role','status','http_status','bytes','table_count','cell_count','error_type']}),flush=True)
    received=sum(r['status']=='received' for r in rows)
    review={'status':'blocked_qualification','execution_completed':True,'requested_originals':8,'received_originals':received,'source_ready_for_development':False,'candidate_designed':False,
        'new_accounts':0,'candidate_full_return':None,'deployment_qualified':False,'observed':f'EightfrozenGETs finished;{received}pages received. Source161fourwrapper originals andfullperiodreview reused.',
        'explanation':'Catalog/detailclock andfieldcomparison stillrequires independentaudit; fullactualBaseinputs andfirstvintage notqualified.',
        'memory_application':memory,'failure_boundary':'NoA215orreturn/powerresult. Preserve originaldate-only wrappers, changedcatalogpagination,search/exportfailures,annualscope andalloldfailures/charges.',
        'reopen_condition':'Independentrawcataloglink andsame-reporttable/clock audit,then boundedfullactualinputprepare ifcomplete; onlyspecificsourcefailure recovery otherwise.',
        'next_action':'Auditall8rawresponses againstNAS,verifyfour exactcatalogaliases andalloriginalnumeric/semantic fields; resolveownclockevidence beforecomplete565market/44carrier1222day Baseprepare andanyA215design.'}
    write_json(OUT/'review.json',review)
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    bundle=s.freeze_tree(OUT);usage={'seconds':time.perf_counter()-started,'data_calls':8,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(token,outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':review['explanation'],'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':prep,'discovery_ref':discovery,'source161_ref':prior['source_ref'],'review161_ref':prior['review_ref'],'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-clock-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':run()
