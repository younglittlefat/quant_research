"""Source161: complete missing household-report originals, without economic design."""
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit
import json, shutil, subprocess, time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_survey_source import inspect, ref, now, CURL, RESPONSE_CAP
from aer_household_full_discovery import ROOT, OUT as DISCOVERY, BEFORE, PARENT

OUT=ROOT/'artifacts/aer-household-full-source-v1'; PREP=ROOT/'artifacts/aer-household-full-preparation-v1'
OLD=ROOT/'artifacts/aer-household-survey-source-v1'
TRIAL='AER-HOUSEHOLD-FULL-SOURCE-161'; DIRECTION='nbs-household-full-period-original-source'
SECONDS=900; CAP=128*1024**2; EXTRA_STORAGE=96*1024**2; MAX_CALLS=18
CODE=['tools/aer_household_full_source.py','tools/aer_household_full_discovery.py','tools/aer_household_survey_source.py',
      'tools/aer_energy_output_source.py','tools/aer_treasury_calendar_source.py','docs/adaptive-etf-household-full-source.md']
ROUTES=[
 ('2021Q2','sj/zxfb/202302/t20230203_1901160.html'),('2021Q3','sj/zxfb/202302/t20230203_1901246.html'),
 ('2022Q1','xxgk/sjfb/zxfb2020/202204/t20220418_1829721.html'),('2022Q2','sj/zxfb/202302/t20230203_1901519.html'),
 ('2022Q3','xxgk/sjfb/zxfb2020/202210/t20221024_1889589.html'),('2022Q4','xxgk/sjfb/zxfb2020/202301/t20230117_1892129.html'),
 ('2023Q1','sj/zxfb/202304/t20230418_1938712.html'),('2023Q2','sj/zxfb/202307/t20230715_1941274.html'),
 ('2023Q3','sj/zxfb/202310/t20231018_1943659.html'),('2023Q4','sj/zxfb/202401/t20240116_1946622.html'),
 ('2024Q1','xxgk/sjfb/zxfb2020/202404/t20240416_1948580.html'),('2024Q2','xxgk/sjfb/zxfb2020/202407/t20240715_1955615.html'),
 ('2024Q3','sj/zxfb/202410/t20241018_1957037.html'),('2024Q4','sj/zxfb/202501/t20250117_1958325.html'),
 ('2025Q1','sj/zxfb/202504/t20250416_1959322.html'),('2025Q2','zwfwck/sjfb/202507/t20250715_1960406.html'),
 ('2025Q3','sj/zxfb/202510/t20251020_1961604.html'),('2025Q4','sj/zxfb/202601/t20260119_1962321.html')]


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and before==read_json(DISCOVERY/'lane-before.json')
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not OUT.exists() and not PREP.exists()
    record=read_json(ROOT/'reports/aer-household-survey-review.json');assert record['ledger_sha256']==BEFORE
    assert s.get('history_review',record['history_review_key'])==(record['central_body'],record['history_review_revision'])
    original=read_json(s.resolve(record['source_ref']['sha256']))['files']
    for name in ['capture.json','review.json']+[f'raw/{i:03}/{n}' for i in range(4) for n in ['response.body','headers.txt','curl-stdout.json','curl-stderr.txt','decoded.html','inspection.json','receipt.json']]:
        assert (OLD/name).read_bytes()==s.resolve(original[name]['sha256']).read_bytes()
    plan0=read_json(ROOT/'artifacts/aer-household-full-discovery-preparation-v1/plan.json')
    assert [r[0] for r in ROUTES]==plan0['missing_periods']
    queries=plan0['web_initial_queries']+[f'site:stats.gov.cn "{title}"' for title in [
        '2022年一季度居民收入和消费支出情况','2022年上半年居民收入和消费支出情况','2022年前三季度居民收入和消费支出情况',
        '2023年一季度居民收入和消费支出情况','2023年上半年居民收入和消费支出情况','2023年前三季度居民收入和消费支出情况',
        '2024年一季度居民收入和消费支出情况','2024年上半年居民收入和消费支出情况','2024年前三季度居民收入和消费支出情况','2025年前三季度居民收入和消费支出情况']]
    assert len(queries)==14<=plan0['max_web_queries']
    for i in range(2):
        result=read_json(DISCOVERY/f'{i:02}-search.json')['result']
        assert result['continuous']['ledger_sha256']==BEFORE and not result['legacy']['results_truncated']
        assert not result['legacy']['matches'] and not result['continuous']['matches']
    evidence_files=list(sorted(DISCOVERY.glob('web-*-output.txt')))+[ROOT/'artifacts/aer-history-v65'/n for n in ['web-discovery-output.txt','web-discovery-tail-output.txt']]
    assert len(evidence_files)==6
    history_manifest=read_json(s.resolve(record['history_ref']['sha256']))['files']
    for p in evidence_files[-2:]:assert p.read_bytes()==s.resolve(history_manifest[p.name]['sha256']).read_bytes()
    pages=[]
    for period,route in ROUTES:
        url='https://www.stats.gov.cn/'+route
        proof=[ref(p) for p in evidence_files if url in p.read_text(encoding='utf-8')];assert proof
        part=urlsplit(url);assert part.scheme=='https' and part.hostname=='www.stats.gov.cn' and not part.query and not part.fragment
        title=period[:4]+'年'+{'1':'一季度','2':'上半年','3':'前三季度','4':''}[period[-1]]+'居民收入和消费支出情况'
        pages.append({'period':period,'title':title,'url':url,'role':'missing_report_original','observed_route_refs':proof,
                      'period_basis':'annual_with_self_consumption' if period[-1]=='4' else 'YTD_without_self_consumption'})
    # A read-only PowerShell schema probe failed before execution; preserve its exact limitation.
    write_json(DISCOVERY/'inspection-probe.json',{'failure':'ConvertFrom-Json cannot parse an empty-string JSON key without -AsHashtable. Failed lane-before key display reused stale PowerShell variable; that displayed key list is invalid.',
        'resolution':'Use Python read_json for central lane schema and exact equality; no mutation, GET, trial, or retry of source occurred.'})
    write_json(DISCOVERY/'routes.json',{'pages':pages,'queries':queries,'query_batches':[4,4,4,2],'web_query_count':14,'central_query_count':2,'formal_GETs':0,'new_plans':0,'new_attempts':0})
    shutil.copyfile(__file__,DISCOVERY/'route-freeze-driver.py');discovery=s.freeze_tree(DISCOVERY)
    mandate=deepcopy(l.mandate(state));assert state['used']['trials']==mandate['budget']['trials']==160 and state['used']['attempts']==mandate['budget']['attempts']==159
    assert mandate['plan_allocation']=={'engineering':136,'research':24} and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']>=MAX_CALLS
    mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['budget']['storage_bytes']+=EXTRA_STORAGE
    mandate['requirements_ref']=ref(ROOT/'docs/adaptive-etf-household-full-source.md');assert h['budget_remaining']['storage_bytes']+EXTRA_STORAGE>=CAP
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h);write_json(PREP/'mandate.json',mandate)
    pf={'pages':pages,'discovery_ref':discovery,'source160_ref':record['source_ref'],'source160_review_ref':record['review_ref'],'history_ref':record['history_ref'],
        'source160_central_record':record,'code_refs':{n:ref(ROOT/n) for n in CODE},'curl_ref':ref(CURL),'git_parent':PARENT,
        'tracked_source_hashes':{n:file_hash(ROOT/n) for n in subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()},
        'input_copy_policy':'Restore only four original raw directories and capture/review metadata from Source160; discovery/history references stay in NAS without recopying their full old ledgers.',
        'full_actual_Base_prepare_completed_for_new_source':False}
    write_json(PREP/'preflight.json',pf)
    for name in CODE:
        p=PREP/'code'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
    prep=s.freeze_tree(PREP);app=read_json(ROOT/'artifacts/aer-history-v65/history-application.json')
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-06-30'},
        'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'All18missing originalperiod reports can be retrieved withtheir actualtablecells andownpublication provenance, completing21reportoriginals alongsideSource160.',
        'falsifier':'Missing/failed response, wrongperiod/title, incomplete tables or unresolvedannual/YTD/clock scope prevent completeoriginal qualification.',
        'diagnostic_question':'Areall21household-survey report originals present withactualcomplete fields, surveybasis andpublication evidence?',
        'memory_application':app['memory_application'],'diagnostic_code_ref':ref(__file__),'data_refs':[discovery,record['source_ref'],record['review_ref'],prep,mandate['requirements_ref']],
        'source_contract':{'pages':pages,'max_GETs':MAX_CALLS,'automatic_retries':0,'automatic_redirects':False,'max_response_bytes':RESPONSE_CAP,
            'transport':'One normalTLS HTTPS HTTP1.1 GET per exactfrozenobservedURL. No attachments,search,guessedURL orautomaticretry.',
            'scope':'Raw national/urban/rural originallevels/growth/text only. AnnualQ4 identityisnot singlequarter; no annualminusQ3 or economicformula.',
            'candidate_designed':False,'source_ready_for_development':False}}
    assert l.status()==before
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source160 actualoriginalaudit and14boundedsearches foundall18missingperiodroutes. Addoneengineeringplan/attempt and96MiBforrawcompleteperiodsource;time/GET ceilings,oldcharges andscience unchanged.'})
    changed=l.status()['state']
    for key in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[key]==state[key]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'统计局住户收支全期间原件与累计年度调查口径核验',
        'difference':'Administrativecontinuation ofSource160 with18specificmissingofficialreports, notanother economicmechanism; successfulfour originals reused withtheir failures andscope preserved.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable',
        'first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'居民收入和消费支出','memory_application':app['memory_application'],'history_refs':plan['data_refs']})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Captureall18frozenmissing report originals; independentfield/clockreview beforefullinput preparation orA215.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-household-full-source',lease_seconds=1050)['token'];started=time.perf_counter();OUT.mkdir()
    write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':now()});shutil.copytree(PREP,OUT/'provenance/preparation')
    reused=[]
    for name in ['capture.json','review.json']+[n for n in original if n.startswith('raw/')]:
        p=OUT/'reused/source160'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.resolve(original[name]['sha256']).read_bytes());reused.append({'name':name,'original_ref':original[name],'copied_ref':ref(p)})
    write_json(OUT/'reused/provenance.json',{'source_ref':record['source_ref'],'members':reused})
    rows=[]
    for i,page in enumerate(pages):
        d=OUT/'raw'/f'{i:03}';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';row={**page,'request_performed':False,'started_at':now()}
        cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',page['url']]
        try:
            assert time.perf_counter()-started<SECONDS-60 and sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())<CAP-16*1024**2,'Bounded resource guard stopped capture'
            row['request_performed']=True;process=subprocess.run(cmd,capture_output=True,timeout=40);(d/'curl-stdout.json').write_bytes(process.stdout);(d/'curl-stderr.txt').write_bytes(process.stderr)
            meta=json.loads(process.stdout.decode('utf-8'));row.update(returncode=process.returncode,http_status=meta['http_code'],redirects=meta['num_redirects'],content_type=meta['content_type'],normal_TLS_verification=True)
            assert process.returncode==0 and meta['http_code']==200 and meta['num_redirects']==0 and meta['ssl_verify_result']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            decoded,inspection=inspect(body.read_bytes(),meta['content_type']);(d/'decoded.html').write_bytes(decoded.encode('utf-8'));write_json(d/'inspection.json',inspection)
            row.update(status='received',inspection_ref=ref(d/'inspection.json'),table_count=inspection['table_count'],cell_count=inspection['cell_count'],two_table_parsers_equal=inspection['two_table_parsers_equal'])
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
        if body.exists():row.update(body_ref=ref(body),bytes=body.stat().st_size)
        if header.exists():row['headers_ref']=ref(header)
        row['finished_at']=now();write_json(d/'receipt.json',row);rows.append(row);write_json(OUT/'capture.json',{'calls':sum(r['request_performed'] for r in rows),'sources':rows,'complete':len(rows)==MAX_CALLS})
        print(json.dumps({k:row.get(k) for k in ['period','status','http_status','bytes','table_count','cell_count','two_table_parsers_equal','error_type']}),flush=True)
    received=sum(r['status']=='received' for r in rows)
    review={'status':'blocked_qualification','execution_completed':True,'received_new_originals':received,'requested_new_originals':MAX_CALLS,'reused_originals':4,
        'report_periods_captured':3+received,'source_ready_for_development':False,'candidate_designed':False,'new_accounts':0,'candidate_full_return':None,'deployment_qualified':False,
        'observed':f'Bounded18URLcapture completed;{received}neworiginals received;four160originals reused. Independentfullperiod field/clockreview andactualBaseinputprepare outstanding.',
        'explanation':'Successful HTTP capture is notfullfield,historyvintage oractual1222dayBasequalification.',
        'memory_application':app['memory_application'],'failure_boundary':'Preserve alloldfailure/exposure/charges andannualself-consumption/urbanweights/firstvintage boundaries. No A215orreturn/power result.',
        'reopen_condition':'Independent audit ofallactual21report originals plusmethodpage, then bounded same-ledger completeactualinput reconstruction; specificfailedsource repair only ifnecessary.',
        'next_action':'Auditallnewraworiginals andSource160reusedbytes againstNAS; independently extractfulltables, periodlabels andownclocks, preserve actualdifferences, beforefull565market/44carrier1222day Baseprepare andanyA215design.'}
    write_json(OUT/'review.json',review)
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    bundle=s.freeze_tree(OUT);usage={'seconds':time.perf_counter()-started,'data_calls':sum(r['request_performed'] for r in rows),'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(token,outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':review['explanation'],'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':prep,'discovery_ref':discovery,'source160_ref':record['source_ref'],'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-full-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':run()
