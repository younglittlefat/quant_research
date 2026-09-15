"""Source164: bounded recovery of a visibly labelled publication clock."""
from copy import deepcopy
from pathlib import Path
import json,re,shutil,subprocess,time,traceback
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_household_input_source as failed
import aer_household_input_prepare as prepare
from aer_household_survey_source import ref

ROOT=failed.ROOT;SOURCE163=failed.OUT;PREP163=failed.PREP
OUT=ROOT/'artifacts/aer-household-input-recovery-source-v1';PREP=ROOT/'artifacts/aer-household-input-recovery-preparation-v1'
TRIAL='AER-HOUSEHOLD-INPUT-RECOVERY-164';DIRECTION='nbs-household-actual-input-clock-parser-recovery';OLD_DIRECTION=failed.DIRECTION
BEFORE='4d8bbe47128cf4e05c460fd28722c91d0fce9f4fa0cb5f0bba6324030134e354';PARENT=failed.PARENT
SECONDS=600;CAP=300*1024**2;EXTRA_STORAGE=256*1024**2
CODE=[*failed.CODE,'tools/aer_household_input_settle.py','tools/aer_household_input_recovery.py','docs/adaptive-etf-household-input-recovery.md']
FIELDS=failed.FIELDS;PERIODS=failed.PERIODS


def corrected_clock(projection):
    stamps=[]
    for m in projection['metadata']:
        if m.get('name','').lower()=='pubdate':stamps.append(m['content'])
    for h in projection['headings']:
        stamps.extend(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?',h['text']))
    stamps.extend(re.findall(r'发布时间\s*[：:]\s*(20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?)',projection['visible_text']))
    clocks={pd.Timestamp(t).tz_localize('Asia/Shanghai').tz_convert('UTC') for t in stamps}
    assert len(clocks)==1, f'Own publication clock count {len(clocks)}, expected one'
    return clocks.pop()


def precheck(pf):
    checks=[]
    for r in pf['originals']:
        d=(SOURCE163/'inputs'/r['clock_group']/r['clock_member']).parent
        receipt,projection=prepare.load_original(d);stamp=corrected_clock(projection)
        assert stamp==pd.Timestamp(r['publication_clock']).tz_localize('Asia/Shanghai').tz_convert('UTC')
        checks.append({'period':r['period'],'raw_ref':ref(d/'response.body'),'clock':stamp.isoformat()})
    receipt,projection=prepare.load_original(SOURCE163/'raw/000');stamp=corrected_clock(projection)
    assert stamp.tz_convert('Asia/Shanghai').strftime('%Y-%m-%d')=='2026-07-15'
    rows,_=prepare.raw_rows(projection)
    for i,(cells,field) in enumerate(zip(rows,pf['field_registry']),1):
        assert failed.normalized_label(cells[0])==field['normalized_label']
        rates=[v for v in prepare.RATE.fullmatch(cells[2]).groups() if v is not None];assert len(rates)==(2 if i in failed.REAL_ROWS else 1)
    checks.append({'period':'2026Q2','raw_ref':ref(SOURCE163/'raw/000/response.body'),'clock':stamp.isoformat()})
    assert len(checks)==22
    return checks


def execute(s,pf,plan):
    copies=[]
    for name,obj in pf['source163_selection'].items():
        source=s.resolve(obj['sha256']);assert source.stat().st_size==obj['byte_size'] and file_hash(source)==obj['sha256']
        dest=OUT/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest);assert file_hash(dest)==obj['sha256']
        copies.append({'member':name,'ref':obj})
    write_json(OUT/'source163-copy-proofs.json',{'members':copies,'all_NAS_equal':True})
    original_proofs=read_json(SOURCE163/'input-proofs.json');assert file_hash(SOURCE163/'input-proofs.json')==pf['source163_input_proofs_ref']['sha256']
    write_json(OUT/'input-proofs.json',original_proofs);write_json(OUT/'tail-capture.json',{'calls':0,'complete':True,'reused_source163_capture':read_json(SOURCE163/'tail-capture.json'),'source_ref':pf['failed_source163_ref']})
    print(json.dumps({'restored_members':len(copies),'market_members':565,'GETs':0}),flush=True)
    prepare.ROOT=ROOT;prepare.OUT=OUT;prepare.PREP=PREP;prepare.own_clock=corrected_clock
    reports=prepare.household(pf,OUT/'raw/000')
    import aer_safe_input_prepare as helper
    helper.ROOT=ROOT;helper.OUT=OUT;helper.PREP=PREP
    write_json(OUT/'market-invocation.json',{'helper_ref':ref(ROOT/'tools/aer_safe_input_prepare.py'),'function':'market','overrides':{'ROOT':str(ROOT),'OUT':str(OUT),'PREP':str(PREP)},'actual_prepare_not_cached':True})
    dates=helper.market(pf,original_proofs['references']);print(json.dumps({'actual_market_dates':len(dates),'original_report_fields':int(reports[FIELDS].size)}),flush=True)
    page=prepare.daily_view(reports,dates,'available_at','page-publication');version=prepare.daily_view(reports,dates,'version_available_at','captured-version')
    assert page['usable_days']==1222 and page['daily_values_equal']==127088 and page['last_period']=='2026Q2'
    assert version['usable_days']==0 and version['daily_values_equal']==0 and version['unavailable_reasons']=={'no_visible_report':1222}
    write_json(OUT/'daily-input-review.json',{'page_publication':page,'captured_version':version,'first_vintage_certified':False})
    limits=('Only latest104 original per-capita household fields under retained-page publication assumptions. Q1/Q2/Q3 YTD excludes self-consumption,annual includes it. '
        'No single-quarter,lag,difference,extra history,unchanged population/weight orcash-only claim. Capture clocks give0 historically usable days;strict historical PIT,first vintage,production identity,opening depth anddeployment remain unqualified. '
        'Quarterly reports are sparse innovations;1222daily copies are not1222independent observations. Source163 parser/settlementfailures,full900seconds andallolderfailures,charges,exposed history,risk/power andmax2future confirmations >=252unoccurred tradingdays remain.')
    qualification={'source_ready_for_development':True,'qualification_kind':'conditional_retained_page_version_only','actual_provider_prepare_completed':True,'actual_window':pf['actual_window'],
        'market_members_copied':565,'carriers':44,'actual_formation_dates':1222,'base_target_cells_equal':53768,'component_mask_cells_equal':53768,'report_periods':22,
        'original_fields':104,'original_values':2288,'daily_values':127088,'page_clock_usable_days':1222,'captured_version_usable_days':0,
        'strict_historical_PIT_qualified':False,'first_vintage_certified':False,'deployment_allowed':False,'candidate_designed':False,'new_accounts':0,'limits':limits}
    write_json(OUT/'input-qualification.json',qualification)
    write_json(OUT/'review.json',{'status':'inconclusive','execution_completed':True,**qualification,
        'observed':'Source164 usedallSource163originals with0GET,recognizedexisting2025Q2 labelledclock andcompleted22reports2288rawvalues plusactual565marketmembers/44carriers/1222days throughJuly16.53768targets/masks exact;page127088values,capture0.',
        'explanation':'Complete declared inputs arecomputable underexplicit retained-page assumptions afterboundedimplementation recovery. Source163 wasparserfailure,notmissingdata ornegativeeconomicresult;allfailurebytesandcharges retained. Actualfullwindowrequired2026H1;strictfirstvintageandreplacementnotcertified.',
        'memory_application':plan['memory_application'],'failure_boundary':limits,
        'reopen_condition':'Only evidenced consumed-field/clock/market error ornew historical-vintage proof reopenscompletedinputscope;anynewdependency firstmustbecomplete.',
        'next_action':'IndependentlyauditNAS/rawfields/fullactualBaseandbothclocks;thenfreshcentralstorage searchandexactoldmechanisms beforeA215design. NoA200/A213/A214retune,newaccountsorqualifiedreplacement.',
        'candidate_returns':None,'candidate_full_return':None})
    print(json.dumps({'page_usable':page['usable_days'],'version_usable':version['usable_days'],'source_ready_for_conditional_development':True}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not OUT.exists() and not PREP.exists()
    failed_report=read_json(ROOT/'reports/aer-household-input-source.json');assert failed_report['handoff']['ledger_sha256']==BEFORE
    failed_trial=state['trials'][failed.TRIAL];assert failed_trial['status']=='completed' and failed_trial['outcome']['finding']==failed_report['result'] and not failed_report['result']['source_ready_for_development']
    assert failed_trial['attempts'][0]['settled_usage']==failed_report['usage'] and failed_report['usage']['seconds']==900
    manifest=read_json(s.resolve(failed_report['evidence_ref']['sha256']))['files'];selection={n:o for n,o in manifest.items() if n.startswith('inputs/') or n.startswith('raw/')}
    assert sum(n.startswith('inputs/') for n in selection)==754
    basepf=read_json(PREP163/'preflight.json');checks=precheck(basepf);old=deepcopy(l.mandate(state))
    assert state['used']['trials']==old['budget']['trials']==163 and state['used']['attempts']==old['budget']['attempts']==162 and old['plan_allocation']=={'engineering':139,'research':24}
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['seconds']+=SECONDS;mandate['budget']['storage_bytes']+=EXTRA_STORAGE
    mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(ROOT/CODE[-1]);assert h['budget_remaining']['seconds']+SECONDS>=SECONDS and h['budget_remaining']['storage_bytes']+EXTRA_STORAGE>=CAP
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h);write_json(PREP/'mandate.json',mandate)
    pf={**basepf,'source163_selection':selection,'failed_source163_ref':failed_report['evidence_ref'],'source163_settlement_ref':failed_report['settlement_ref'],
        'source163_input_proofs_ref':manifest['input-proofs.json'],'all22_clock_precheck':checks,'code_refs':{n:ref(ROOT/n) for n in CODE}}
    write_json(PREP/'preflight.json',pf);write_json(PREP/'all22-clock-precheck.json',{'reports':checks})
    for name in CODE:
        p=PREP/'code'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
    prep=s.freeze_tree(PREP);memory=failed_trial['reflection']['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':basepf['actual_window'],'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
        'expected':'Existinglabelled2025Q2clock isread withoutchangingpublicationpolicy;all22rawreports andactualfullBase becomecomputable with0GET.',
        'falsifier':'Anyrawfield/clock oractualBase mismatch,unavailable/stale pageinput orpermissionerror blocksqualification.',
        'diagnostic_question':'Does boundedvisiblelabel parser recovery complete thepreviouslydeclaredactualinput scope withalloriginals andfailurecharges preserved?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[failed_report['evidence_ref'],failed_report['settlement_ref'],prep,mandate['requirements_ref']],
        'source_contract':{**read_json(SOURCE163/'plan.json')['source_contract'],'max_GETs':0,'tail_request':'ReuseSource163successful2026H1original;noHTTPrequest.',
            'recovery_scope':'Addactual visiblylabelledpublicationtimestamp toown_clock;all22clocks prechecked againstownbytes. FrozenSource163functions explicitlyoverridden,notedited.'}}
    assert l.status()==before
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source163concretevisiblelabel parseromission andemptyfailuremessage preserved/settled;addoneengineeringplan/attempt+600s+256MiB forboundedactualinput recovery,0GET. Alloldcharges/science unchanged.'})
    changed=l.status()['state'];expected=deepcopy(state['directions'])
    for d in expected.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    assert changed['directions']==expected and changed['versions'][:-1]==state['versions']
    for k in ['used','trials','exposures','rounds','confirmations']:assert changed[k]==state[k]
    d={k:deepcopy(state['directions'][OLD_DIRECTION][k]) for k in ['mechanism','scope','data_status']};d.update(direction_id=DIRECTION,
        difference='Samehouseholdinput scope;repairprovenvisiblelabel clockomission withalloldoriginals,notanothermechanism.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],
        memory_query='居民收入和消费支出',memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':'Source163parsermissed2025Q2knownvisibleclock;all22raworiginals present andprechecked.','evidence_refs':[failed_report['evidence_ref'],failed_report['settlement_ref'],prep]})
    l.direction(d);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'RunboundedSource164reuse/actualprepareandindependentaudit;noA215design.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-household-input-recovery',lease_seconds=900)['token'];started=time.perf_counter();OUT.mkdir()
    write_json(OUT/'execution.json',{'token':token});write_json(OUT/'plan.json',plan);shutil.copytree(PREP,OUT/'provenance/preparation')
    try:execute(s,pf,plan)
    except Exception as exc:
        explanation=f'{type(exc).__name__}: {str(exc) or "assertion failed; see preserved traceback"}'
        write_json(OUT/'execution-failure.json',{'error_type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()})
        write_json(OUT/'review.json',{'status':'blocked_qualification','execution_completed':False,'source_ready_for_development':False,'candidate_designed':False,'new_accounts':0,'candidate_full_return':None,
            'observed':explanation,'explanation':explanation,'memory_application':memory,'failure_boundary':'Preserveactualfailedstage/bytes/charges;nofalsequalification orcandidate.',
            'reopen_condition':'Inspectprecisefailurebeforeanyboundedrecovery.','next_action':'Independentfailedstage inspection;noA215untilfullactualinputready.'})
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    review=read_json(OUT/'review.json');bundle=s.freeze_tree(OUT)
    usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())};assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    # Persist the exact receipt outside the frozen source before central settlement.
    receipt_dir=ROOT/'artifacts/aer-household-input-recovery-usage-v1';receipt_dir.mkdir();write_json(receipt_dir/'usage.json',{'usage':usage,'source_ref':bundle});usage_ref=s.freeze_tree(receipt_dir)
    l.finish(token,outcome={'finding':review,'evidence_refs':[bundle,usage_ref]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    if review['source_ready_for_development']:l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    else:l.decide({'mode':'waiting_data','reason':review['explanation'],'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':prep,'usage_ref':usage_ref,'source163_ref':failed_report['evidence_ref'],'settlement163_ref':failed_report['settlement_ref'],'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-input-recovery-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256'],'source_ready':review['source_ready_for_development']}),flush=True)


if __name__=='__main__':run()
