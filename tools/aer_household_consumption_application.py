"""Apply H66 exact history to the already complete household input scope."""
from decimal import Decimal
from pathlib import Path
from collections import Counter
import csv,io,json
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_consumption_history import ROOT,OUT,BEFORE,ref

NEXT=('H66tenfreshcentralqueries andfull164trialscan found115consumptionmatches,65beyondtheCLI50cap. ExactI194R02/R10/R13median hits concernliquidity,subscriptions andmetalcurves,not householdincome distribution. '
    'Iter12P0fivecinema/box-office sourceblockedmethods,P1fund-sales durablehistory/publication/top100limits andP2main-business cap/visibility failures remain;fouroriginalmetadatahashes areunregistered. Source164 doesnotrepair those sources. '
    'Proceed to one separatelyfrozen economiccontract examiningreportedhousehold expenditure relative todisposableincome anda consumption-equity allocation hypothesis. Required national per-capita yuan fields row01/row11arealreadycomplete22periods/44rawvalues and1222days/2444values;whole44carrier Base remainsintact. '
    '159928 isverifiedmajor-consumptionETF,not discretionary/allhouseholdspending;159929 ishealthcare,512600 isnotinactual44scope. Useverifiedavailablecarrieridentity,not guessedticker orreturnranking. '
    'Beforetargets freezeformula/sign,neutralinformation-removalcontrol,carrierselection,fees,riskcap,capitalandoriginalactivity/powergates inonesame-ledger boundedresearchplan. Noformula/targets/returns executedinH66. '
    'Averageexpenditure/incomemeans do notidentifymicroMPC,causal spending shocks,household cashbalances orlistedcompanyprofits; highfraction mayreflectincomeweakness orbufferdepletion. Annual/YTDself-consumption basis differs;latestreportonly,noextra lag/difference/history. '
    'Keepconditionalretainedpageversion,strictcapture0days,609exposeddevelopmentdaysonly11reports,Source163/164failures,H65gaps,A200/A209/A213/A214andalloldcharges/exposure/confirmations. '
    '164plans/163attempts,140engineering/24research remain;newresearchrequiresboundedrevise,noreset. Max2future confirmations each>=252unoccurredtradingdays;noqualifiedreplacement.')


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();assert before==read_json(OUT/'lane-before.json') and before['sha256']==BEFORE
    assert not (OUT/'history-application.json').exists();state=before['state'];exact=read_json(OUT/'exact-review.json');full=read_json(OUT/'full-continuous-recall.json')
    assert exact['exact_documents']==5 and exact['raw_verified']==1 and full['all_trials_scanned']==164 and len(full['rows'])==115
    source_report=read_json(ROOT/'reports/aer-household-input-review.json');assert source_report['ledger_sha256']==BEFORE
    sources={'source164':state['trials']['AER-HOUSEHOLD-INPUT-RECOVERY-164']['outcome']['evidence_refs'][0],'review164':source_report['review_ref']}
    ids={'A200':'AER-SUPPLIER-DELIVERY-DEVELOPMENT-46','A209':'AER-ENERGY-BALANCE-DEVELOPMENT-111','A213':'AER-HOUSEHOLD-MIX-DEVELOPMENT-151','A214':'AER-EXTERNAL-BUFFER-DEVELOPMENT-159'}
    for k,tid in ids.items():sources[k]=state['trials'][tid]['outcome']['evidence_refs'][0]
    selected={'source164':['input-qualification.json','source-validation.json','original-statistics.json','original-report-input.parquet','daily-page-publication-input.parquet','daily-input-review.json','market-validation.json','prepared-base-targets.parquet','inputs/market150/snapshot44/universe_selection.json'],
        'review164':['readback.json'],'A200':['design.json','result.json'],'A209':['experiment.json','result.json'],'A213':['experiment.json','result.json'],'A214':['experiment.json','result.json','target-activity.json']}
    d=OUT/'source-recall';d.mkdir();write_json(d/'plan.json',{'sources':sources,'selection':selected,'max_bytes':16*1024**2,'purpose':'Exactolddefinitions,acceptedfullinput andavailablecarrieridentity beforeA215formula;noadditionaldataquery.','driver_ref':ref(__file__)})
    rows=[];total=0
    for k,names in selected.items():
        members=read_json(s.resolve(sources[k]['sha256']))['files']
        for name in names:
            obj=members[name];raw=s.resolve(obj['sha256']).read_bytes();assert len(raw)==obj['byte_size'];total+=len(raw);assert total<=16*1024**2
            dest=d/k/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw);assert file_hash(dest)==obj['sha256']
            rows.append({'source_key':k,'source_bundle':sources[k],'member':name,'ref':obj,'destination':dest.relative_to(OUT).as_posix()})
    write_json(d/'copy-receipt.json',{'rows':rows,'members':len(rows),'bytes':total})
    cards=list(csv.DictReader(io.StringIO((OUT/'exact-000-original.bin').read_bytes().decode('utf-8-sig'))));median=[r for r in cards if any('中位数' in v for v in r.values())]
    assert [r['item_id'] for r in median]==['R02','R10','R13'] and all(r['budget_action']=='close' for r in median)
    legacy=[]
    for i in range(1,5):
        b=read_json(OUT/f'exact-{i:03}-metadata.json')['body'];assert isinstance(b,dict) and not b['source_gate']['return_smoke_run'] and not b['source_gate']['ready_for_return_smoke']
        legacy.append({'index':i,'run_id':b['run_dir'],'research_item_id':b['research_item_id'],'objective':b['objective'],'conclusion':b['conclusion'],
            'next_step':b['next_step'],'source_gate_summary':b['source_gate_summary'],'lookahead_audit':b['source_gate'].get('lookahead_audit'),
            'ledger_rows':b['source_gate'].get('ledger_rows',[]),'raw_original_registered':False})
    assert len(legacy[-1]['ledger_rows'])==5
    write_json(OUT/'legacy-classification.json',{'median_items':median,'source_only_runs':legacy,'no_household_survey_ratio_experiment_identified':True,'global_novelty_proven':False})
    classified=[]
    household={f'AER-HOUSEHOLD-{name}' for name in ['INPUT-RECOVERY-164','INPUT-SOURCE-163','CLOCK-SOURCE-162','FULL-SOURCE-161','SURVEY-SOURCE-160']}
    other_data={'AER-INFLUENZA-LARGE-ORIGINALS-122','AER-TREASURY-ANNOUNCED-INPUT-63','AER-TREASURY-ANNOUNCED-INPUT-62','AER-CARRIER-FEASIBILITY-33','AER-BROAD-SOURCE-12'}
    for r in full['rows']:
        semantic=[h for h in r['occurrences'] if not h['path'].endswith('.memory_application') and not h['path'].startswith(('.direction.local_lessons','.direction.inherited_lessons'))]
        if not semantic:category='inherited_memory_only'
        elif r['trial_id'] in household:category='household_source_check_only'
        elif r['trial_id'] in [ids['A209'],ids['A213']]:
            category='old_experiment_scope_exclusion';assert all(not h['path'].startswith('.experiment') or h['path']=='.experiment.historical_delta' for h in semantic)
        elif r['trial_id'] in ['AER-CREDIT-TAIL-SOURCE-150','AER-CREDIT-COMPOSITION-SOURCE-47']:category='loan_purpose_is_not_measured_consumption'
        else:assert r['trial_id'] in other_data;category='data_consumption_engineering_language'
        classified.append({'trial_id':r['trial_id'],'query':r['query'],'classification':category,'semantic_occurrences':semantic,'all_occurrence_count':len(r['occurrences'])})
    write_json(OUT/'continuous-classification.json',{'rows':classified,'counts':dict(Counter(r['classification'] for r in classified)),'CLI_cap':50,'full_matches':115,'extra_matches':65,'all_current_trials_scanned':164})
    old_reviews=[]
    for k,tid in ids.items():
        experiment=read_json(d/k/'design.json')['plan']['experiment'] if k=='A200' else read_json(d/k/'experiment.json')
        assert experiment==state['trials'][tid]['experiment'];result=read_json(d/k/'result.json')
        old_reviews.append({'trial_id':tid,'experiment':experiment,'stop_stage':result['stop_stage'],'development_accounts':result['development_accounts'],
            'candidate_full_return':result['candidate_full_return'],'gates':result.get('gates',{}),'target_activity':result.get('target_activity',{})})
    a213=read_json(d/'A213/result.json');a214=read_json(d/'A214/result.json')
    assert a213['development_accounts']==6 and len(a213['gates'])==4 and all(not g['passed'] for g in a213['gates'].values())
    assert a214['stop_stage']=='target_activity' and a214['target_activity']['fixed_bank']['interventions']==10 and a214['development_accounts']==0
    write_json(OUT/'old-economic-definitions.json',{'experiments':old_reviews,'same_risk_failures_unchanged':True,'different_sources_do_not_reopen_old_definitions':True})
    q=read_json(d/'source164/input-qualification.json');original=pd.read_parquet(d/'source164/original-report-input.parquet');daily=pd.read_parquet(d/'source164/daily-page-publication-input.parquet');stats=read_json(d/'source164/original-statistics.json')['rows']
    assert q['source_ready_for_development'] and not q['first_vintage_certified'] and q['qualification_kind']=='conditional_retained_page_version_only'
    pairs=[]
    for row in original.to_dict('records'):
        for i,name in [(1,'national_disposable_income'),(11,'national_consumption_expenditure')]:
            stat=next(v for v in stats if v['period']==row['period'] and v['numeric_row']==i);value=float(Decimal(stat['yuan']));assert row[f'row_{i:02}_yuan']==value and value>0
            pairs.append({'period':row['period'],'field':f'row_{i:02}_yuan','name':name,'printed_yuan':stat['yuan'],'primary_sha256':row['primary_sha256'],'period_basis':row['period_basis']})
    checked=0
    for row in daily.to_dict('records'):
        visible=original.loc[original.available_at.le(row['cutoff'])];selected_row=visible.sort_values('period').iloc[-1]
        assert row['usable'] and row['period']==selected_row.period
        for f in ['row_01_yuan','row_11_yuan']:assert row[f]==selected_row[f];checked+=1
    assert len(pairs)==44 and checked==2444 and len(daily)==1222
    market=read_json(d/'source164/market-validation.json');targets=pd.read_parquet(d/'source164/prepared-base-targets.parquet');carriers=set(targets)-{'formation_date'}
    universe=read_json(d/'source164/inputs/market150/snapshot44/universe_selection.json');available=[r for r in universe['selected'] if r['ts_code'] in carriers]
    consumption=[r for r in available if r['family']=='consumption'];bond=[r for r in available if r['family']=='govt_10y'];health=[r for r in available if r['family']=='healthcare']
    assert [r['ts_code'] for r in consumption]==['159928.SZ'] and [r['ts_code'] for r in bond]==['511260.SH'] and '512600.SH' not in carriers
    assert any(r['ts_code']=='159929.SZ' and '医药' in r['fund_name'] for r in health)
    assert len(carriers)==44 and len(targets)==1222 and market['base_target_cells_equal']==market['component_mask_cells_equal']==53768
    readiness={'source_ref':sources['source164'],'source_review_ref':sources['review164'],'national_fields':pairs,'original_values_equal':44,'daily_values_equal':2444,
        'actual_carriers':sorted(carriers),'consumption_carriers':consumption,'government_bond_carriers':bond,'healthcare_carriers':health,'fullBase_carriers':44,'fullBase_dates':1222,
        'fullBase_window':q['actual_window'],'conditional_page_version_only':True,'strict_first_vintage':False,'extra_lag_or_difference_admitted':False,
        'economic_caution':'Spending relative toincome isaggregate reportedbudgetallocation,notmicroMPC orcausal demandshock;highratio canreflectincome decline orbufferdepletion. Majorconsumptionfund isnotallhouseholdconsumptionorfixedcompanyrevenue weights.',
        'new_candidate_formula_or_targets':False}
    write_json(OUT/'specific-input-readiness.json',readiness)
    summaries=read_json(OUT/'search-summary.json')['queries'];assert len(summaries)==10 and not any(x['truncated'] for x in summaries)
    assert all(len(x['external_scan']['skipped_documents'])==10 for x in summaries)
    app={'schema':1,'lane':'adaptive_etf_rotation','ledger_sha256_before':BEFORE,'finding':'Boundedexactrecall distinguishes oldcinema/fund-sales/main-business sourcegaps andmedian-basedmarketmechanisms fromreportedresidentbudgetallocation. Fullcurrentlane lexicalscan correctsCLIcap;no samehousehold-survey ratio experiment identified. Specificlatestnationalincome/expenditure inputs andoneactualmajorconsumptioncarrier alreadyready forafrozenconditionaldevelopmentquestion.',
        'memory_application':'H66tenfreshqueries,5exactdocuments(1rawverified,4unregistered originals),all164currenttrials with115matches versusCLI50. MedianR02liquidity,R10subscriptions,R13metalcurveclosed;iter12P0fivebox-office/attendance/supply/ticketprice/recovery sources blocked,P1fundsales top100/history/publicationlimits,P2main-business cap/visibilitygap remain. Full115hits classifyhouseholdsourcechecks,oldA209/A213exclusions,loanpurpose/data-consumption languageandmemory;no globalnoveltyclaim. Latestnationaldisposableincome/expenditure44raw/2444dailyvalues andactual44carrierBaseverified.159928majorconsumption,notdiscretionary orallhouseholdspending;159929healthcare and512600notactualscope. AllSource163failures,A200/A209/A213/A214failedgates,oldcharges/exposure/confirmations andconditionalvintagelimits remain. Newincome-spendingallocationhypothesis mustfreezeformula/control/riskandoriginalgates first;noMPC,causalityorprofitidentityclaim.',
        'queries':[{k:v for k,v in r.items() if k!='external_scan'} for r in summaries],'exact_documents':5,'raw_verified':1,'unregistered_originals':4,'full_current_trials_scanned':164,'continuous_matches':115,'CLI_matches':50,'additional_matches':65,
        'classification_counts':dict(Counter(r['classification'] for r in classified)),'source_recall_members':len(rows),'source_recall_bytes':total,'national_original_values':44,'national_daily_values':2444,
        'source_ready_for_declared_latest_fields':True,'candidate_formula_frozen':False,'candidate_designed':False,'new_plans':0,'new_attempts':0,'new_accounts':0,'new_provider_requests':0,'candidate_full_return':None,
        'first_vintage_certified':False,'deployment_qualified':False,'external_missing_documents_per_query':10,'NEXT':NEXT,'next_action':NEXT,
        'failures_preserved':['Fullrecall initialorderassertion usedalphabeticallyserializedtrialorder;freshliveorder matchesCLI. Oldcode/plan/receipt retained.','ThreeWindowsrg literalglobread errorscorrectedwith-gfilters; no source/research impact.'],
        'temporary_cleanup':'No temporary test directory orbrowsercreated;allnewhistoryoutputs areformalNAS evidence.'}
    write_json(OUT/'history-application.json',app);(OUT/'application-driver.py').write_bytes(Path(__file__).read_bytes());assert l.status()==before
    print(json.dumps({k:v for k,v in app.items() if k not in ['queries','finding','memory_application','NEXT','next_action']},ensure_ascii=False),flush=True)


if __name__=='__main__':run()
