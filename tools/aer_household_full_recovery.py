"""Resume Source161 after the sole completed mandate revision; never revise twice."""
from aer_household_full_source import *
from aer_household_full_source import CODE as ORIGINAL_CODE

RECOVERY=ROOT/'artifacts/aer-household-full-recovery-preparation-v1'
AFTER_REVISE='412e44cf1a4d112c6244578a7a7b99fa3d0733144497dcba21098291e1ac254d'


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);revised=l.status();before=read_json(PREP/'lane-before.json');state=before['state']
    assert revised['sha256']==AFTER_REVISE and not OUT.exists() and not RECOVERY.exists()
    h=l.handoff(compact=True);assert h['mode']=='broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert TRIAL not in revised['state']['trials'] and h['budget_remaining']['trials']==h['budget_remaining']['attempts']==1
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT
    for key in ['used','trials','exposures','rounds','confirmations']:assert revised['state'][key]==state[key]
    expected_directions=deepcopy(state['directions'])
    for d in expected_directions.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    assert revised['state']['directions']==expected_directions and revised['state']['versions'][:-1]==state['versions']
    mandate=read_json(PREP/'mandate.json');assert l.mandate(revised['state'])==mandate
    expected=deepcopy(l.mandate(state));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['plan_allocation']['engineering']+=1;expected['budget']['storage_bytes']+=EXTRA_STORAGE;expected['requirements_ref']=mandate['requirements_ref'];assert mandate==expected
    pf=read_json(PREP/'preflight.json');pages=pf['pages'];discovery=pf['discovery_ref'];record=pf['source160_central_record']
    assert s.get('history_review',record['history_review_key'])==(record['central_body'],record['history_review_revision'])
    prep=ref(PREP/'artifact_bundle.json')
    for folder,obj in [(PREP,prep),(DISCOVERY,discovery)]:
        for n,item in read_json(s.resolve(obj['sha256']))['files'].items():assert (folder/n).read_bytes()==s.resolve(item['sha256']).read_bytes()
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    assert pf['code_refs']['tools/aer_household_full_source.py']['sha256']==file_hash(PREP/'code/tools/aer_household_full_source.py')
    original=read_json(s.resolve(record['source_ref']['sha256']))['files'];app=read_json(ROOT/'artifacts/aer-history-v65/history-application.json')
    RECOVERY.mkdir();write_json(RECOVERY/'lane-after-revise.json',revised)
    failure={'failed_stage':'post-revise invariant assertion before direction/plan/claim/GET','process_exit_code':1,
        'failed_code_ref':pf['code_refs']['tools/aer_household_full_source.py'],'frozen_failed_code_ref':ref(PREP/'code/tools/aer_household_full_source.py'),
        'assertion':"for key in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[key]==state[key]",
        'cause':'Existing active direction changes to prior_mandate under ledger.py revise; prior_source160 started from broad_search and did not exhibit this status transition.',
        'actual_changed_direction':'nbs-household-income-consumption-original-source','old_status':'active','new_status':'prior_mandate',
        'ledger_after_sole_revision':AFTER_REVISE,'no_new_trial_attempt_or_GET_before_recovery':True,'resolution':'Accept exactly documented prior_mandate direction status migration; preserve every old trial/usage/exposure/confirmation and do not revise again.'}
    write_json(RECOVERY/'failure-and-recovery.json',failure);write_json(RECOVERY/'preparation-ref.json',prep);shutil.copyfile(__file__,RECOVERY/Path(__file__).name)
    recovery=s.freeze_tree(RECOVERY);recovery_code=ref(__file__)
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-06-30'},
        'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'All18missing report originals supply actualcomplete tablecells andpublication provenance; alongsideSource160 this covers21reportperiods.',
        'falsifier':'Wrongtitle/period,failedresponse,missingtable or unresolvedannual/YTD/clock scope prevents completeoriginal qualification.',
        'diagnostic_question':'Areall21household report originals complete withactualfields andownpublication evidence?',
        'memory_application':app['memory_application'],'diagnostic_code_ref':recovery_code,
        'data_refs':[discovery,record['source_ref'],record['review_ref'],prep,recovery,mandate['requirements_ref']],
        'source_contract':{'pages':pages,'max_GETs':MAX_CALLS,'automatic_retries':0,'automatic_redirects':False,'max_response_bytes':RESPONSE_CAP,
            'transport':'One normalTLS HTTPS HTTP1.1 GET per exactfrozenobservedURL;no attachment,search,guessedURL orautomaticretry.',
            'scope':'Actualraw national/urban/rural levels,growth andsurveytext. Q4identity isannualwithselfconsumption,not singlequarter;no annualminusQ3 oreconomicformula.',
            'candidate_designed':False,'source_ready_for_development':False},'administrative_recovery':failure}
    assert l.status()==revised
    l.direction({'direction_id':DIRECTION,'mechanism':'统计局住户收支全期间原件与累计年度调查口径核验',
        'difference':'Source160 administrativecontinuation for18missingperiodoriginals,not neweconomicmechanism. Preservefouroriginals andoldscope/failures. Solebudgetrevision alreadycompleted;recovery performsno secondrevise.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable',
        'first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'居民收入和消费支出','memory_application':app['memory_application'],'history_refs':plan['data_refs']})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Capture18frozenmissing originals and independentlyreviewfullperiod fields/clocks beforeactualBaseprepare andA215.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-household-full-source',lease_seconds=1050)['token'];started=time.perf_counter();OUT.mkdir()
    write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':now()});shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(RECOVERY,OUT/'provenance/recovery')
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
        'observed':f'All18URLcapture stages completed;{received}neworiginals received andfour160originals reused. Fullfield/clockreview andactualBaseprepare remain.',
        'explanation':'HTTP capture doesnotcertify fullfield,firstvintage oractual1222dayBaseinputqualification.',
        'memory_application':app['memory_application'],'failure_boundary':'Retain priorfailures,exposure,charges,annualselfconsumption,urbanweights andfirstvintage boundaries. NoA215/returns/power. Preparatorypost-revise assertionfailure preservedwithoutduplicatebudget.',
        'reopen_condition':'Independentall21reportoriginalsandmethodpage audit then boundedcompleteactualinputreconstruction; onlyspecificfailedsource repair ifneeded.',
        'next_action':'Auditactualoriginals againstNAS; independentlyextract fulltables,periodsandownclocks andpreserveall differences beforefull565market/44carrier1222dayBaseprepare andanyA215design.'}
    write_json(OUT/'review.json',review)
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    assert file_hash(__file__)==recovery_code['sha256']
    bundle=s.freeze_tree(OUT);usage={'seconds':time.perf_counter()-started,'data_calls':sum(r['request_performed'] for r in rows),'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(token,outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':review['explanation'],'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':prep,'recovery_ref':recovery,'discovery_ref':discovery,'source160_ref':record['source_ref'],'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-full-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':run()
