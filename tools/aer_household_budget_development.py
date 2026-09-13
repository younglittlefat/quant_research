"""A215 single household-budget development after Source164 and H66."""
from copy import deepcopy
from pathlib import Path
import json,shutil,subprocess,sys,time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import validate_selection
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate,ref
from aer_household_budget_provider import EQUITY,BOND,ROLES

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-household-budget-development-v1';PREP=ROOT/'artifacts/aer-household-budget-preparation-v1'
HISTORY=ROOT/'artifacts/aer-history-v66';TEST=ROOT/'artifacts/aer-household-budget-test-v1'
BEFORE='1a61d4f39dd431631feadfeaecc4808d45b0dfddb05621cd2651b8499e649f94';PARENT='e7a24415a2b7495f405accfcf2a3fe237a46d9a6'
TRIAL='AER-HOUSEHOLD-BUDGET-DEVELOPMENT-165';DIRECTION='household-reported-expenditure-income-budget-allocation';CAP=320*1024**2;SECONDS=600
WINDOW={'start':'2021-07-01','end':'2023-12-29'}
CODE=['tools/aer_household_budget_provider.py','tools/aer_household_budget_development.py','tests/test_aer_household_budget.py','docs/adaptive-etf-household-budget-development.md',
    'tools/aer_development_evaluation.py','tools/aer_a12_decomposition.py','tools/closeout.py']


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()


def test():
    assert not TEST.exists();TEST.mkdir();cmd=[sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider','tests/test_aer_household_budget.py']
    p=subprocess.run(cmd,cwd=ROOT,capture_output=True);(TEST/'stdout.txt').write_bytes(p.stdout);(TEST/'stderr.txt').write_bytes(p.stderr)
    write_json(TEST/'test-receipt.json',{'command':cmd,'returncode':p.returncode,'code_hashes':{n:file_hash(ROOT/n) for n in CODE},'synthetic_only':True,'temporary_directory_created':False})
    print(p.stdout.decode('utf-8-sig'),flush=True);assert p.returncode==0


def prepare():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();h=l.handoff(compact=True)
    history_review=read_json(ROOT/'reports/aer-household-consumption-review.json');assert before['sha256']==BEFORE==history_review['ledger_sha256']
    assert h['lease'] is None and not h['pending_trials'] and h['next_round']==215 and git('rev-parse','HEAD')==PARENT and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']+256*1024**2>=CAP
    assert s.get('history_review',history_review['history_review_key'])==(history_review['central_body'],history_review['history_review_revision'])
    pm=read_json(s.resolve('342e3ae6ee05af438e24e59a5e7b4b3bb98c4895b7f6204be4abc9057e84c52e'))['files'];post=read_json(s.resolve(pm['validation.json']['sha256']))
    assert post['git_head']==PARENT and post['ledger_sha256']==BEFORE and post['git_clean']
    receipt=read_json(TEST/'test-receipt.json');assert receipt['returncode']==0
    for n,sha in receipt['code_hashes'].items():assert file_hash(ROOT/n)==sha
    app=read_json(HISTORY/'history-application.json');specific=read_json(HISTORY/'specific-input-readiness.json')
    assert app['source_ready_for_declared_latest_fields'] and specific['original_values_equal']==44 and specific['daily_values_equal']==2444 and not specific['strict_first_vintage']
    history=history_review['history_ref']
    for name,obj in read_json(s.resolve(history['sha256']))['files'].items():assert file_hash(HISTORY/name)==obj['sha256'] and s.resolve(obj['sha256']).stat().st_size==obj['byte_size']
    source=before['state']['trials']['AER-HOUSEHOLD-INPUT-RECOVERY-164']['outcome']['evidence_refs'][0];members=read_json(s.resolve(source['sha256']))['files']
    market=read_json(s.resolve(members['market-validation.json']['sha256']));q=read_json(s.resolve(members['input-qualification.json']['sha256']))
    assert q['source_ready_for_development'] and q['actual_provider_prepare_completed'] and q['actual_formation_dates']==1222 and q['base_target_cells_equal']==53768
    assert q['captured_version_usable_days']==0 and q['qualification_kind']=='conditional_retained_page_version_only' and q['original_fields']==104 and q['report_periods']==22
    assert len(market['permission_receipts'])==9 and all(r['status']=='verified' and r['points']<=8000 for r in market['permission_receipts'])
    source_review=read_json(ROOT/'reports/aer-household-input-review.json');assert source_review['source_ref']==source and source_review['readback']['original_fields_equal']==2288
    carriers={'consumption':specific['consumption_carriers'][0],'bond':specific['government_bond_carriers'][0],'actual_codes':specific['actual_carriers']}
    assert carriers['consumption']['ts_code']==EQUITY and carriers['bond']['ts_code']==BOND and len(carriers['actual_codes'])==44 and '512600.SH' not in carriers['actual_codes']
    selected={n:o for n,o in members.items() if n.startswith('inputs/market150/')};assert len(selected)==565
    selected.update({n:members[n] for n in ['original-report-input.parquet','daily-page-publication-input.parquet','daily-captured-version-input.parquet','source-validation.json']})
    OUT.mkdir();PREP.mkdir();started=time.perf_counter();proofs=[]
    for n,obj in selected.items():
        p=OUT/'source164'/n;p.parent.mkdir(parents=True,exist_ok=True);raw=s.resolve(obj['sha256']).read_bytes();assert len(raw)==obj['byte_size'];p.write_bytes(raw);assert file_hash(p)==obj['sha256']
        proofs.append({'member':n,'ref':obj,'destination':p.relative_to(OUT).as_posix()})
    oldroot=str(Path(market['actual_relocated_config']['snapshot_root']).parent);newroot=str(OUT/'source164/inputs/market150')
    def relocate(v):
        if isinstance(v,dict):return {k:relocate(x) for k,x in v.items()}
        if isinstance(v,list):return [relocate(x) for x in v]
        if isinstance(v,str) and v.startswith(oldroot):return newroot+v[len(oldroot):]
        return v
    config=relocate(market['actual_relocated_config']);assert config['snapshot_root']==str(Path(newroot)/'snapshot44')
    providers={'deployed':deepcopy(l.mandate(before['state'])['benchmarks']['deployed'])};providers['deployed']['config']=config
    for role in ROLES:
        p=deepcopy(providers['deployed']);p.update(entrypoint=ref(ROOT/'tools/aer_household_budget_provider.py'),strategy_id='A215/household-budget/'+role,dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role,risk_returns_ref=ref(Path(newroot)/'return-library44.parquet'),observed_ref=ref(Path(newroot)/'observed-components44.parquet'),household_report_ref=ref(OUT/'source164/original-report-input.parquet'));providers[role]=p
    write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h)
    write_json(PREP/'input-proofs.json',{'source_ref':source,'selection':selected,'references':proofs,'market565_copied':True,'preparation_seconds':time.perf_counter()-started,'new_candidate_targets':False})
    for n in CODE:
        p=PREP/'code'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/n,p)
    shutil.copytree(TEST,PREP/'test-evidence')
    write_json(PREP/'preflight.json',{'source164_ref':source,'source164_review_ref':source_review['review_ref'],'source164_post_ref':ref(ROOT/'artifacts/aer-household-input-post-v1/artifact_bundle.json'),
        'history_ref':history,'history66_review_ref':history_review['review_ref'],'history66_post':post,'source_qualification':q,'actual_market_validation':market,
        'original_base_provider':l.mandate(before['state'])['benchmarks']['deployed'],'providers':providers,'required_instruments':{r:[EQUITY,BOND] for r in ROLES},
        'carrier_selection':carriers,'specific_input_readiness':specific,'config_relocation':{'source_root':oldroot,'destination_root':newroot},
        'code_refs':{n:ref(ROOT/n) for n in CODE},'tracked_source_hashes':{n:file_hash(ROOT/n) for n in git('ls-files','src').splitlines()},'git_parent':PARENT,'data_ready_before_design':True,'new_targets':False})
    assert l.status()==before;print(json.dumps({'copied_members':len(selected),'market_members':565,'central_unchanged':True,'new_targets':False}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before==read_json(PREP/'lane-before.json') and before['sha256']==BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round']==215 and git('rev-parse','HEAD')==PARENT
    assert state['used']['trials']==old['budget']['trials']==164 and state['used']['attempts']==old['budget']['attempts']==163 and old['plan_allocation']=={'engineering':140,'research':24}
    pf=read_json(PREP/'preflight.json')
    for n,obj in pf['code_refs'].items():assert file_hash(ROOT/n)==obj['sha256']
    for n,sha in pf['tracked_source_hashes'].items():assert file_hash(ROOT/n)==sha
    for r in read_json(PREP/'input-proofs.json')['references']:assert file_hash(OUT/r['destination'])==r['ref']['sha256']
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['storage_bytes']+=256*1024**2;mandate['plan_allocation']['research']+=1;mandate['requirements_ref']=ref(ROOT/'docs/adaptive-etf-household-budget-development.md')
    write_json(PREP/'mandate.json',mandate);prep=s.freeze_tree(PREP);memory=read_json(HISTORY/'history-application.json')['memory_application']
    e=Experiment(item_id='A215-01',lane=mandate['lane'],round_number=215,mechanism=DIRECTION,
        hypothesis='Larger reported household spending relative to disposable income may support consumption demand andmajor-consumption-companycashflow expectations,improving consumer-equity/governmentbond allocation beyond fixed exposure. This is anunproven aggregatebudgetallocation forecast,notmicroMPC,causalincome shockorcompanyrevenueidentity.',
        falsifier='Any original activity,requiredcapital/participation,power orlater aftercost/risk gate fails. Higherfraction mayreflectincomeweakness,savingbufferdepletion,borrowing orrelativeprices;annual/YTDscope,population/industrycoverage andpriorpricing maybreak thecashflowlink.',
        formula='At23:59Shanghai selectlatestSource164reportperiod withownpageclock<=cutoff andpublicationage0..120days. Y=row01nationalpercapitadisposableincome,C=row11nationalpercapitaexpenditure,originalyuan;Y>0,C>=0finite;informationp=min(1,C/Y),fixed_consumptionp=.5. Raw=.8Base+.2BaseGross*(p159928+(1-p)511260). EachroleindependentlyCov63downscales<=BaseRisk/gross,longonly. Missing/stale/source-risk-required-observation=>Base;invalidoriginalsreject. Dailyrecompute,T+1firstprint;no extra lag/difference,threshold orpost-observationretuning.',
        formula_key='a215_household_reported_spending_income_budget_v1',sources=('retained_NBS_household_income_expenditure_originals','fund_daily','fund_div','sourced_share_actions','official_trade_cal'),
        timing='Source164ownpagevisible/metadata/labelledpublicationclock,latestperiod by23:59Shanghai,age<=120days,T+1firstprint. Annualincludes self-consumption,YTDexcludes;actualcapturedversionhistory0days,firstvintageunproven.',
        universe='All44actualqualifiedETFcarriers preserved;20%Basegrossbasket159928.SZmajorconsumption000932 and511260.SH10yeargovernmentbond,bothrequired. Onlyactualqualifiedconsumptioncarrier;no performance ranking or512600/healthcare substitution.',
        comparison='ActualdailyBase andfixed_consumptionp.5 deletingresidentbudgetinformation;samecapital,cost,clock,sourceavailability andindependentBaseexanteriskcaps. Realizedbeta,cash,durationandfeesnotassumedmatched.',
        historical_delta=memory,holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection={'history_refs':[pf['history_ref'],pf['history66_review_ref']],'history_application':memory,'preparation_ref':prep,
        'mechanism_difference':e.hypothesis+' Residentreportedresourceallocation differs fromcinemafoottraffic/ticketpricing,fundsalespenetration,companyproductconcentration,bankborrowercomposition,externaldepositbufferandcommodityflow. Thoseoldfailuresandsourcegapsremain.',
        'data_availability':{'actual_ready_before_design':pf['source164_ref'],'scope':pf['source_qualification'],'specific_input_readiness':pf['specific_input_readiness'],'full_market_members':565,'source164_audit':pf['source164_review_ref']},
        'matched_controls':e.comparison,'observations':'609alreadyexposeddevelopmentdays contain11reports;22fullhistoryreports anddailyrepetitionare notindependentdailysamples.',
        'active_risk_assumptions':'Eachrole separatelyuses63sessioncovariance,downsizesonlytoBaseforecastvariance/gross. No realizedrisk,openingdepth,sourcevintageorfuturepowercertification.',
        'required_instruments':pf['required_instruments'],'effect_threshold':.01,'power_method':'Original20dayblocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier':e.falsifier,'stop_condition':'Anyoriginalgatefails=>nofullreturns andno sign,ratio,clip,carrier,control,capital,frequency,agecap,risklookbackormarketwindowretune.'}
    validate_selection(selection,ROOT);assert selection['effect_threshold']==mandate['criteria']['min_annual_return_gap']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development','window':WINDOW,'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
        'expected':e.hypothesis,'falsifier':e.falsifier,'experiment':e.to_dict(),'candidate':pf['providers']['information'],'controls':{'fixed_consumption':pf['providers']['fixed_consumption']},
        'memory_application':memory,'required_instruments':pf['required_instruments'],'selection_card':selection,
        'data_refs':[pf['source164_ref'],pf['source164_review_ref'],pf['source164_post_ref'],pf['history_ref'],pf['history66_review_ref'],prep,mandate['requirements_ref'],ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'diagnostic_code_ref':ref(__file__)}
    assert l.status()==before
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Source164andH66completeactualnationalincome/expenditure/market plusexacthistory supportone bounded householdbudgetallocation study. Addone researchplan/attempt+256MiB;time,GETs,oldcharges/exposure/confirmations/science unchanged.'})
    changed=l.status()['state'];expected=deepcopy(state['directions'])
    for d in expected.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    assert changed['directions']==expected and changed['versions'][:-1]==state['versions']
    for k in ['used','trials','exposures','rounds','confirmations']:assert changed[k]==state[k]
    l.direction({'direction_id':DIRECTION,'mechanism':'居民调查支出相对可支配收入的预算分配与主要消费股票现金流',
        'difference':selection['mechanism_difference']+' '+memory,'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':e.falsifier,'priority_reason':e.hypothesis,'memory_query':'consumption','memory_application':memory,'history_refs':[pf['history_ref'],pf['history66_review_ref'],pf['source164_ref']]})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':e.hypothesis,'next_action':'Execute frozenA215targetactivity,requiredcapital/participation andfourdevelopmentgates;no retuning.'});l.plan(plan)
    shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(HISTORY,OUT/'provenance/history')
    write_json(OUT/'design.json',{'plan':plan,'providers':pf['providers'],'mandate':mandate});write_json(OUT/'selection.json',selection);write_json(OUT/'experiment.json',e.to_dict())
    result,bundle,development,review=evaluate(l,ROOT,OUT,mandate,pf['providers'],plan,'fixed_consumption')
    report={'result':result,'development_metrics':development,'development_review':review,'evidence_ref':bundle,'preparation_ref':prep,'history_ref':pf['history_ref'],'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-household-budget-development.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'result':result,'evidence_ref':bundle},ensure_ascii=False),flush=True)


if __name__=='__main__':{'test':test,'prepare':prepare,'run':run}[sys.argv[1]]()
