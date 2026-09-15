"""Source163: restore the full actual Base and complete household input scope."""
from copy import deepcopy
from pathlib import Path
import json, re, shutil, subprocess, time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_survey_source import ref

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-household-input-source-v1';PREP=ROOT/'artifacts/aer-household-input-preparation-v1'
BEFORE='36e7ad65f0d865f05afc0ff9c6f2c87db401e0e0fac48e9b3d25f27684e69c8a';PARENT='08dca59b51d5568a8e0256c9b5f349e6ee623c09'
TRIAL='AER-HOUSEHOLD-INPUT-SOURCE-163';DIRECTION='nbs-household-actual-daily-input';OLD_DIRECTION='nbs-household-report-clock-alias-source'
SECONDS=900;CAP=300*1024**2;EXTRA_STORAGE=256*1024**2
TAIL_URL='https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202607/t20260715_1964129.html'
PERIODS=[f'{y}Q{q}' for y in range(2021,2027) for q in range(1,5) if (y,q)<=(2026,2)]
REAL_ROWS=[1,2,3,11,12,13]
FIELDS=[f'row_{i:02}_{suffix}' for i in range(1,50) for suffix in ['yuan','nominal_yoy']+(['real_yoy'] if i in REAL_ROWS else [])]
CODE=['tools/aer_household_input_source.py','tools/aer_household_input_prepare.py','tools/aer_safe_input_prepare.py','tools/aer_household_survey_source.py',
    'tools/aer_energy_output_source.py','tools/aer_treasury_calendar_source.py','docs/adaptive-etf-household-input-source.md']


def normalized_label(label):return re.sub(r'^[（(][一二三四五六七八九十]+[）)]','',re.sub(r'\s+','',label))


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not PREP.exists() and not OUT.exists()
    prior=read_json(ROOT/'reports/aer-household-clock-review.json');assert prior['ledger_sha256']==BEFORE and s.get('history_review',prior['history_review_key'])==(prior['central_body'],prior['history_review_revision'])
    post=read_json(s.resolve('8375f1098848af613fd7c1c70c897b3486ad1effe71246f47165c85fe19ee770'))['files'];accepted=read_json(s.resolve(post['validation.json']['sha256']))
    assert accepted['git_head']==PARENT and accepted['ledger_sha256']==BEFORE and accepted['git_clean']
    sources={k:state['trials'][t]['outcome']['evidence_refs'][0] for k,t in [('market158','AER-EXTERNAL-INPUT-SOURCE-158'),('source161','AER-HOUSEHOLD-FULL-SOURCE-161'),('source162','AER-HOUSEHOLD-CLOCK-SOURCE-162')]}
    sources.update(review161=read_json(ROOT/'reports/aer-household-full-review.json')['review_ref'],review162=prior['review_ref'])
    manifests={k:read_json(s.resolve(obj['sha256']))['files'] for k,obj in sources.items()}
    market=read_json(s.resolve(manifests['market158']['market-validation.json']['sha256']))
    selections={'market150':{n:o for n,o in manifests['market158'].items() if n.startswith('inputs/market150/')},
        'source161':{n:o for n,o in manifests['source161'].items() if n.startswith('raw/') or n.startswith('reused/source160/raw/')},
        'source162':{n:o for n,o in manifests['source162'].items() if any(n.startswith(f'raw/{i:03}/') for i in range(4,8))},
        'review161':{n:manifests['review161'][n] for n in ['original-review.json','original-statistics.json','component-equations.json','readback.json']},
        'review162':{n:manifests['review162'][n] for n in ['publication-clock-registry.json','alias-comparison.json','readback.json']}}
    assert len(selections['market150'])==565 and sum(o['byte_size'] for o in selections['market150'].values())==193932447
    targets_obj=next(o for o in selections['market150'].values() if o['sha256']=='ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    actual_targets=pd.read_parquet(s.resolve(targets_obj['sha256']));dates=pd.to_datetime(actual_targets.formation_date)
    window={'start':dates.min().strftime('%Y-%m-%d'),'end':dates.max().strftime('%Y-%m-%d')};assert window=={'start':'2021-07-01','end':'2026-07-16'} and len(dates)==1222 and actual_targets.shape[1]==45
    hm=read_json(s.resolve('afa10765706bece533bc162cbcc9d2a7336ff75909ebbb8c6f90cbaa92a9796d'))['files'];route_obj=hm['web-discovery-output.txt'];route_text=s.resolve(route_obj['sha256']).read_text(encoding='utf-8');assert TAIL_URL in route_text
    old_review=read_json(s.resolve(selections['review161']['original-review.json']['sha256']))['sources'];statistics=read_json(s.resolve(selections['review161']['original-statistics.json']['sha256']))['rows']
    clocks=read_json(s.resolve(selections['review162']['publication-clock-registry.json']['sha256']))['reports'];assert [r['period'] for r in clocks]==PERIODS[:-1]
    originals=[]
    for r in clocks:
        primary=[n for n,o in selections['source161'].items() if n.endswith('/response.body') and o['sha256']==r['primary_original']['sha256']];assert len(primary)==1
        group='source161' if r['clock_source']['sha256']==r['primary_original']['sha256'] else 'source162'
        clock=[n for n,o in selections[group].items() if n.endswith('/response.body') and o['sha256']==r['clock_source']['sha256']];assert len(clock)==1
        originals.append({**r,'primary_member':primary[0],'clock_group':group,'clock_member':clock[0]})
    first=[r for r in statistics if r['period']=='2021Q1'];registry=[]
    for i,row in enumerate(first,1):
        rows=[next(r for j,r in enumerate([x for x in statistics if x['period']==p],1) if j==i) for p in PERIODS[:-1]]
        assert len(rows)==21 and {normalized_label(r['label']) for r in rows}=={normalized_label(row['label'])}
        assert all(len(r['numeric_rates'])==(2 if i in REAL_ROWS else 1) for r in rows)
        registry.append({'numeric_row':i,'field_prefix':f'row_{i:02}','normalized_label':normalized_label(row['label']),'label_variants':sorted({r['label'] for r in rows}),
            'table':1 if i<=21 else 2,'value_unit':'yuan_per_person','nominal_rate_unit':'year_on_year_percent','real_rate_present':i in REAL_ROWS,
            'scope':'Original reported population/category andYTD/annualbasis,not singlequarter orbankcash. Duplicate national-table/urban-rural-table means preserved.'})
    assert len(registry)==49 and len(FIELDS)==104
    correction={'old_household_claim':'1222day market tail is2026-06-30;2026H1July15outsidewindow','actual_window':window,'actual_dates':1222,'actual_target_ref':targets_obj,
        'actual_source158_ref':sources['market158'],'actual_source158_plan':read_json(s.resolve(manifests['market158']['plan.json']['sha256']))['window'],
        'consequence':'Source160-162 coverage of21reports isreal butinsufficientforactualfullBase;2026H1insidewindow andmustbe added. No oldevidence overwrite ormarketwindow truncation.',
        'extra_required_period':'2026Q2','observed_url':TAIL_URL,'observed_route_ref':route_obj,'new_candidate_designed':False}
    old=deepcopy(l.mandate(state));assert state['used']['trials']==old['budget']['trials']==162 and state['used']['attempts']==old['budget']['attempts']==161 and old['plan_allocation']=={'engineering':138,'research':24}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']>=1 and h['budget_remaining']['storage_bytes']+EXTRA_STORAGE>=CAP
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['storage_bytes']+=EXTRA_STORAGE;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(ROOT/CODE[-1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h);write_json(PREP/'mandate.json',mandate);write_json(PREP/'actual-window-correction.json',correction)
    (PREP/'observed-tail-route.txt').write_bytes(s.resolve(route_obj['sha256']).read_bytes())
    pf={'sources':sources,'selections':selections,'market':market,'originals':originals,'field_registry':registry,'actual_window':window,'tail_url':TAIL_URL,
        'window_correction':correction,'code_refs':{n:ref(ROOT/n) for n in CODE},'git_parent':PARENT,'source162_post':accepted,
        'tracked_source_hashes':{n:file_hash(ROOT/n) for n in subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()}}
    write_json(PREP/'preflight.json',pf)
    for name in CODE:
        p=PREP/'code'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
    prep=s.freeze_tree(PREP);memory=state['trials']['AER-HOUSEHOLD-CLOCK-SOURCE-162']['reflection']['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':window,'resources':{'seconds':float(SECONDS),'data_calls':1,'storage_bytes':CAP},
        'expected':'Completeactual44carrier1222date Base andalllatesthouseholdrawfields arecomputable with22reportperiods andexplicitpage/captureversions.',
        'falsifier':'Missing2026H1,wrongrawfield/clock,Baseparity/permissionfailure orfuture/staleinput blocksclaimedcomputability.',
        'diagnostic_question':'Are104originalhouseholdfields andallactualmarketdependencies complete throughoutactualBasewindowbeforeA215design?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[*sources.values(),prep,mandate['requirements_ref']],
        'source_contract':{'periods':PERIODS,'field_registry':registry,'raw_fields':FIELDS,'max_publication_age_calendar_days':120,'cutoff':'23:59 Asia/Shanghai',
            'selection':'Latest visible reportperiod only; publication age0..120days. Missing/future/stale staysNaN,neverzero/futurefill.',
            'page_clock':'Ownvisible/metadata timestamp. Exactsamefieldalias suppliesfourclocks; no composition/URL dateimputation.',
            'captured_version_clock':'max(primary/clock pagepublication,responsefinished_at,allvalidHTTP Last-Modified). Actualcaptureorder doesnotchange reportperiodorder.',
            'scope':'YTD_without_self_consumption forQ1/Q2/Q3;annual_with_self_consumption forQ4. Noextra lag/difference/seasonalratio orsinglequarter qualification.',
            'tail_request':{'url':TAIL_URL,'title':'2026年上半年居民收入和消费支出情况','max_GETs':1,'automatic_retries':0,'automatic_redirects':False,'max_response_bytes':4*1024**2},
            'actual_market_members':565,'actual_window':window,'first_vintage_certified':False,'candidate_designed':False,'new_accounts':0}}
    assert l.status()==before
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'ActualNAS targetwindow isJuly16,nothouseholdprojectionJune30;add2026H1andrestoreall565marketmembers. Oneengineeringplan/attempt+256MiB;existingtime/GETceilings,alloldcharges andsciencepreserved.'})
    changed=l.status()['state'];expected=deepcopy(state['directions'])
    for d in expected.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    assert changed['directions']==expected and changed['versions'][:-1]==state['versions']
    for k in ['used','trials','exposures','rounds','confirmations']:assert changed[k]==state[k]
    d={k:deepcopy(state['directions'][OLD_DIRECTION][k]) for k in ['mechanism','scope','data_status']};d.update(direction_id=DIRECTION,
        difference='Samehouseholdsource reopened foractualfullBasepreparation andone missing2026H1report dueevidencedwindowcorrection,not another economicmechanism.',
        first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_query='居民收入和消费支出',memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Source162 clockscomplete,butactualtargettailreveals22ndrequiredreport andallmarketinputs stillmustbe prepared.','evidence_refs':[sources['source162'],sources['review162'],sources['market158'],prep]})
    l.direction(d);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Executeactualwholemarket andhouseholdfield/clockpreparation;noA215formula.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-household-input',lease_seconds=1200)['token'];started=time.perf_counter();OUT.mkdir()
    write_json(OUT/'execution.json',{'token':token});write_json(OUT/'plan.json',plan);shutil.copytree(PREP,OUT/'provenance/preparation')
    try:
        from aer_household_input_prepare import execute
        execute(s,pf,plan)
    except Exception as exc:
        import traceback
        write_json(OUT/'execution-failure.json',{'error_type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()})
        write_json(OUT/'review.json',{'status':'blocked_qualification','execution_completed':False,'source_ready_for_development':False,'candidate_designed':False,'new_accounts':0,'candidate_full_return':None,
            'observed':'Fullactualinput execution stopped withpreservederror; no rerun/refund.','explanation':str(exc),'memory_application':memory,
            'failure_boundary':'Preserveallraw/provenance andpriorfailures; nofalseinputqualification orcandidate.','reopen_condition':'Inspectactualfailedstage andcode/data evidence beforeboundedrecovery.',
            'next_action':'Independentlyinspectpreserved execution-failure andsettledsource. Repairprecisesource/field/marketdefect only;noA215untilfullactualinputready.'})
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    review=read_json(OUT/'review.json');calls=read_json(OUT/'tail-capture.json')['calls'] if (OUT/'tail-capture.json').exists() else 0
    bundle=s.freeze_tree(OUT);usage={'seconds':time.perf_counter()-started,'data_calls':calls,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP and calls<=1
    l.finish(token,outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    if review['source_ready_for_development']:
        l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    else:l.decide({'mode':'waiting_data','reason':review['explanation'],'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':prep,'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-input-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256'],'source_ready':review['source_ready_for_development']}),flush=True)


if __name__=='__main__':run()
