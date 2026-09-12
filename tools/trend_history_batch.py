"""Registered batches of selected legacy policies; fixed accounts and all outcomes."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref,runtime_identity
from quant_research.core.evaluation import paired_metrics,block_evidence
from quant_research.core.experiment import canonical_hash
from trend_history_inventory import ref
from trend_history_worker import central_operation

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PILOT=['I04-B01','I03-C03','I06-C05','I09-A01']
FILES=['trend_history_batch.py','trend_history_worker.py','trend_history_targets.py','trend_account.py','trend_review.py']


def control_manifest(request):
    config=request['config'];policies=read_json(verify_ref(config['policy_manifest_ref'],ROOT))['records']
    return [r for r in policies if r['role']=='parent' or
        (r['role']=='control' and r.get('parent') in config['definition_ids'])]


def registered_contract(ledger,batch,trial,repair_of=None):
    state=ledger.status()['state'];require(state['lease'] is None and trial not in state['trials'],'inspect existing trial before dispatch')
    mandate=deepcopy(ledger.mandate(state));gate_ref=mandate['historical_capital_admission_ref']
    gate=read_json(verify_ref(gate_ref,ROOT));selection=read_json(verify_ref(gate['selection_ref'],ROOT))
    policies=read_json(verify_ref(gate['policy_manifest_ref'],ROOT))['records']
    ids=(list(gate['ready_definition_ids']) if batch=='corrected' else
         PILOT if batch=='pilot' else [d for d in gate['ready_definition_ids'] if d not in PILOT])
    require(set(ids)<=set(gate['ready_definition_ids']),'requested policy lacks admission')
    cohorts=[w for w in selection['cohorts'] if w['window_id'] in gate['ready_cohorts']]
    require(len(cohorts)==15,'historical batch cohort coverage changed')
    references=[ref(ROOT/'tools'/n) for n in FILES]
    common_ref=mandate.get('historical_common_comparison_ref')
    require(common_ref is not None,'historical batches require the explicitly reviewed corrected common reference')
    common=read_json(verify_ref(common_ref,ROOT))
    require(common['status']=='corrected_common_reference_active' and common['cohorts']==17 and
            common['source_admission_ref']==gate_ref,'common reference uses different execution/source admission')
    contract={'selection_ref':gate['selection_ref'],'definition_ids':ids,'cohorts':cohorts,
        'execution_admission_ref':gate_ref,'implementation_refs':references,'initial_cash':100000.,
        'common_comparison_ref':common_ref,'runtime_ref':gate['runtime_ref'],
        'formula_changes':False,'sample_status':'post_selection_historical','independent_mechanisms_added':0,'deployment_allowed':False,
        'variants':['normal','cost','delay'],'comparison_policy':'Compare every selected policy with actual deployedBase, cash, its same-gross equal-weight control and all four frozen original parents. Report the completed T22 candidate at the same cash separately.',
        'original_control_boundary':'Inverse, lag, permutation, constituent and price controls not represented by archived primary target tables remain unverified; retain original control failures and no formal mechanism promotion.',
        'source_horizon_boundary':'These15 cohorts end by2025-12-01. The other two cohorts remain selected and require original formula/source extension.',
        'judgment_criteria':mandate['criteria'],'statistics':mandate['statistics'],
        'aliases':'Exact policy/source/calendar/cash/execution identities only. One immutable audited package may represent several named identities; correlation cannot establish equivalence.'}
    path=OUT/('batch-'+batch+'-'+file_hash(__file__)[:12]+'-contract.json')
    require(not path.exists(),'batch contract already frozen');write_json(path,contract)
    response=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following','--query','capital','--limit','4'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    search=OUT/('batch-'+batch+'-history-'+file_hash(__file__)[:12]+'.json');write_json(search,json.loads(response.stdout))
    direction='trend-historical-capital-'+batch+('-source37-v2' if batch=='corrected' else '')
    if direction not in state['directions']:
        ledger.direction({'direction_id':direction,'mechanism':'Frozen historicalETF policies at100000CNY',
        'difference':'Restore each original dated weight intention and native order-sizing contract; change cash to100000CNY with explicit corrected source/accounting terms, without tuning.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'A cash/share audit or source identity failure blocks that execution; a poor economic result remains a completed historical result.',
        'priority_reason':'User authorized all historical potential definitions under the frozen678-entry selection.',
        'memory_query':'capital','memory_application':'No new economic mechanism or future observation; keep old failures, capital and availability-mask/accounting differences.',
        'history_refs':[ref(search),gate['selection_ref'],gate_ref,ref(path)],
        'reopening':{'reason':'Execute the next nonoverlapping subset of the already frozen historical capital selection; no independent new mechanism.',
            'evidence_refs':[gate['selection_ref'],gate_ref,ref(path)]}})
    if state.get('current_direction')!=direction or state['mode']!='focused':
        ledger.decide({'mode':'focused','direction_id':direction,'reason':'Execute the fixed historical capital comparison after source and engine admission.',
            'next_action':f'Complete and archive all{len(ids)} definitions across15 independent cohorts and all three paths; preserve every failed gate.'})
    control={'entrypoint':ref(__file__),'function':'control_manifest',
        'config':{'policy_manifest_ref':gate['policy_manifest_ref'],'definition_ids':ids},'dependencies':references}
    contract_controls=control_manifest({'config':control['config']})
    card={'history_refs':[gate['selection_ref'],gate_ref,ref(path)],
        'history_application':'Original failures and corrected sources are retained. The frozen positive-return/capital-friction selection precedes every new account return.',
        'mechanism_difference':'None: same frozen native targets, native order clock, original symbol priority and minimum ticket; cash100000 and explicit official accounting normalization.',
        'data_availability':{'status':'passed_execution_coverage','admission_ref':gate_ref,'recent_cohorts':'not_admitted'},
        'matched_controls':{'manifest_provider':control,'definition_count':len(contract_controls),'deployed_base':common_ref},
        'observations':{'definition_ids':ids,'cohorts':cohorts,'sample_status':'post_selection_historical'},
        'active_risk_assumptions':'Each cohort starts with empty holdings and100000CNY; original clock/control failures and overlapping samples prevent prospective inference.',
        'effect_threshold':mandate['criteria']['min_annual_return_gap'],
        'power_method':'Fixed original block bootstrap reported descriptively for every cohort. No newly independent evidence, multiplicity rescue or parameter selection.',
        'falsifier':'Any source/account mismatch blocks execution; all numerical risk/return/control misses remain completed historical failures.',
        'stop_condition':'Execute all registered identities and paths once, archive every result, then review; no winner-dependent continuation.'}
    seconds=5400. if batch=='pilot' else 32000.
    repair={}
    if repair_of:
        failure=next((OUT/repair_of).glob('*/failure.json'))
        repair={'repair_of':repair_of,'repair_reason':'Retry only MySQL1213 fully-aborted startup/heartbeat transactions; preserve policy, sources, cohorts and all failed budget charges.',
            'repair_refs':[ref(failure)]}
    source_correction={}
    if batch=='corrected':
        superseded=[]
        for previous in state['trials'].values():
            if previous.get('stage')!='legacy_capital_validation':continue
            old=read_json(verify_ref(previous['legacy_retest_ref'],ROOT))
            if set(ids)&set(old['definition_ids']) and {w['window_id'] for w in cohorts}&{w['window_id'] for w in old['cohorts']}:
                superseded.append(previous['trial_id'])
        require(superseded,'corrected batch must name the earlier source-bearing trials')
        source_correction={'source_correction_of':superseded,'source_correction_ref':mandate['historical_source_correction_ref']}
    ledger.plan({'trial_id':trial,'direction_id':direction,'kind':'diagnostic','stage':'legacy_capital_validation',**repair,**source_correction,
        'legacy_retest_ref':ref(path),'diagnostic_code_ref':ref(__file__),
        'selection_card':card,'controls':{'frozen_legacy_controls':control},
        'window':{'start':'2020-08-13','end':'2025-12-01'},
        'diagnostic_question':'How do the frozen historical policies compare at100000CNY under independent initial balances, corrected official accounting, native sizing and fixed controls?',
        'data_refs':[ref(path),gate_ref,gate['selection_ref'],common_ref,*references],
        'resources':{'seconds':seconds,'data_calls':0,'storage_bytes':1073741824 if batch=='pilot' else 17179869184},
        'expected':'Cash and minimum-fee sensitivity may alter ranking; no source, economic or control failure is silently dropped.',
        'falsifier':'Any original return/risk/control gate failure remains visible. Audit/source failures cannot be reported as strategy losses.',
        'memory_application':'Historical diagnostic only; no retuning, new independent round, prospective sample or deployment authority.'})
    selected=[r for r in policies if (r['role']=='candidate' and r['definition_id'] in ids) or
        (r['role']=='control' and r.get('parent') in ids) or r['role']=='parent']
    return contract,ref(path),selected,seconds


def verify_package(result):
    path=verify_ref(result['package_ref'],ROOT)
    with zipfile.ZipFile(path) as archive:
        manifest=json.loads(archive.read('bundle_manifest.json'))
        require(manifest['identity']==result['summary']['identity'],'reused package identity differs')
        require(set(archive.namelist())==set(manifest['files'])|{'bundle_manifest.json'},'reused package inventory differs')
        for name,digest in manifest['files'].items():
            require(sha256(archive.read(name)).hexdigest()==digest,'reused package hash differs',file=name)
    return path


def returns_from_package(result):
    with zipfile.ZipFile(verify_ref(result['package_ref'],ROOT)) as archive:
        return {row['cohort']['window_id']:pd.read_parquet(BytesIO(archive.read(row['returns_file']))).set_index('trade_date')
            for row in result['summary']['cohorts']}


def frozen_references(cohorts,reference):
    common=read_json(verify_ref(reference,ROOT));previous=common['execution'];oldroot=Path(previous['root'])
    require(common['status']=='corrected_common_reference_active' and common['initial_cash']==100000.,'unreviewed common comparison')
    result={}
    for cohort in cohorts:
        folder=oldroot/cohort['window_id']/'evaluated';store=RunStore(folder);records=read_json(folder/'accounts.json')['accounts']
        values={};refs={}
        for role in ['deployed','candidate','control:cash']:
            frame=pd.DataFrame()
            for variant in ['normal','cost','delay']:
                record=records[role+':'+variant];tables,_=store.load_account(record['account_id'],record['identity'],required=True)
                require(float(tables['execution_contract'].iloc[0].initial_cash)==100000.,'common reference capital differs')
                curve=tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
                require(len(curve)==cohort['expected_return_sessions'],'previous reference cohort sample differs')
                frame[variant]=curve;refs[role+':'+variant]=ref(folder/'accounts'/record['account_id']/'manifest.json')
            values[role]=frame
        result[cohort['window_id']]={'values':values,'refs':refs,'bundle':previous['bundle']}
    return result


def evaluate(contract,records,results,root):
    by_name={r['definition_id']:r for r in records};packages={k:returns_from_package(v) for k,v in results.items()}
    baseline=frozen_references(contract['cohorts'],contract['common_comparison_ref']);criteria=contract['judgment_criteria'];rows=[]
    for item in contract['definition_ids']:
        record=by_name[item];candidate=packages[record['policy_hash']];evaluations=[]
        control=by_name['GROSS-EQUAL-'+item]
        for cohort in contract['cohorts']:
            cid=cohort['window_id'];controls={**baseline[cid]['values'],'matched_gross':packages[control['policy_hash']][cid],
                **{r['definition_id']:packages[r['policy_hash']][cid] for r in records if r['role']=='parent'}}
            comparisons={role:{v:paired_metrics(candidate[cid][v],series[v]) for v in ['normal','cost','delay']}
                for role,series in controls.items()}
            checks={}
            for variant,pair in comparisons['deployed'].items():
                checks[variant+':return']=pair['annual_return_gap']>=(criteria['min_annual_return_gap'] if variant=='normal' else criteria['min_stress_return_gap'])
                checks[variant+':volatility']=pair['volatility_increment']<=criteria['max_volatility_increment']
                checks[variant+':drawdown']=pair['drawdown_increment']<=criteria['max_drawdown_increment']
                if variant=='normal':
                    a,b=pair['candidate']['sharpe'],pair['control']['sharpe']
                    checks['normal:sharpe']=a is not None and b is not None and a-b>=criteria['min_sharpe_gap']
            for name in ['control:cash','matched_gross']:
                checks[name]=all(p['annual_return_gap']>0 for p in comparisons[name].values())
            evidence=block_evidence(candidate[cid]['normal']-controls['deployed']['normal'],
                block=contract['statistics']['block_sessions'],draws=contract['statistics']['bootstrap_draws'],seed=731)
            evaluations.append({'cohort':cohort,'comparisons':comparisons,'numeric_checks':checks,
                'normal_four_pass':all(v for k,v in checks.items() if k.startswith('normal:')),
                'stress_and_available_controls_pass':all(checks.values()),'inference':evidence,
                'replacement_eligible':False,'source_or_control_qualification':'Original first-vintage, future-availability and unrerun mechanism control boundaries retained.'})
        summary=results[record['policy_hash']]['summary'];full=next(c for c in summary['cohorts'] if c['cohort']['window_id']=='full_supported')
        row={'definition_id':item,'policy_hash':record['policy_hash'],'execution_status':'completed_and_audited',
            'initial_cash':100000.,'cohorts':evaluations,'normal_four_pass_count':sum(c['normal_four_pass'] for c in evaluations),
            'stress_and_available_controls_pass_count':sum(c['stress_and_available_controls_pass'] for c in evaluations),
            'full_account_metrics':full['metrics'],'package_ref':results[record['policy_hash']]['package_ref'],
            'matched_gross_package_ref':results[control['policy_hash']]['package_ref'],
            'original_information_clock_defects':record.get('original_information_clock_defects',[]),
            'recent_cohorts':'Pending exact original formula and source extension; no implied completion.',
            'formal_eligible':False}
        write_json(root/'definitions'/(item+'.json'),row);rows.append(row)
    write_json(root/'comparison-reference-manifests.json',{k:{'refs':v['refs'],'bundle':v['bundle']} for k,v in baseline.items()})
    write_json(root/'definition-results.json',rows)
    return rows


def main(batch,trial,repair_of=None):
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    contract,contract_ref,records,seconds=registered_contract(ledger,batch,trial,repair_of)
    lease=ledger.claim(trial,owner='trend-continuous',lease_seconds=3600);token=lease['token']
    root=OUT/trial/token;root.mkdir(parents=True);started=time.perf_counter()
    runtime_ref=contract['runtime_ref']
    runtime=read_json(verify_ref(runtime_ref,ROOT));runtime_hash=canonical_hash(runtime_identity())
    computation={n:file_hash(ROOT/'tools'/n) for n in FILES}
    sources={k:v['sha256'] for k,v in runtime['sources'].items()}
    unique={r['policy_hash']:r for r in reversed(records)};pending=list(unique.values());active=[];results={};new_bytes=0;last_beat=started
    write_json(root/'dispatch.json',{'contract_ref':contract_ref,'runtime_ref':runtime_ref,'runtime_hash':runtime_hash,
        'computation_files':computation,'named_records':records,'unique_policies':len(unique)})
    try:
        while pending or active:
            require(time.perf_counter()-started<seconds-120,'batch exceeded its predeclared runtime budget')
            while pending and len(active)<8:
                record=pending.pop(0)
                identity={'policy_hash':record['policy_hash'],'cohorts':contract['cohorts'],'sources':sources,
                    'computation_files':{'runtime':runtime_hash,**computation},'initial_cash':100000.,'variants':['normal','cost','delay']}
                key=canonical_hash(identity);result_path=OUT/'packages'/(key+'.result.json')
                if result_path.exists():
                    result=read_json(result_path);require(result['summary']['identity']==identity,'existing package identity changed');verify_package(result)
                    results[record['policy_hash']]=result
                    print(f"Reused verified policy {record['definition_id']} ({len(results)}/{len(unique)})",flush=True)
                    continue
                request={'trial_id':trial,'token':token,'contract_ref':contract_ref,'runtime_ref':runtime_ref,'runtime_hash':runtime_hash,
                    'computation_files':computation,'record':record,'cohorts':contract['cohorts'],'package_key':key,
                    'work_root':str(OUT/'_work'/key),'package_path':str(OUT/'packages'/(key+'.zip')),'result_path':str(result_path)}
                path=root/'requests'/(key+'.json');write_json(path,request)
                log_path=root/'logs'/(key+'.log');log_path.parent.mkdir(parents=True,exist_ok=True);log=log_path.open('w',encoding='utf-8')
                process=subprocess.Popen([sys.executable,'-B',str(ROOT/'tools/trend_history_worker.py'),'--request',str(path)],cwd=ROOT,
                    stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                active.append((record,process,log,result_path,log_path))
            finished=[r for r in active if r[1].poll() is not None]
            for record,process,log,result_path,log_path in finished:
                active.remove((record,process,log,result_path,log_path));log.close()
                require(process.returncode==0,'historical policy worker failed',item=record['definition_id'],log=str(log_path))
                result=read_json(result_path);verify_package(result)
                archive=ledger.store.stage_object(verify_ref(result['package_ref'],ROOT))
                archive['sources']=['quant-research:trend-history-capital-v1/packages/'+result['summary']['package_key']+'.zip']
                ledger.store.register_objects([archive])
                archive={'path':str(ledger.store.resolve(archive['sha256'])),'sha256':archive['sha256'],'uri':archive['uri']}
                result['archived_package_ref']=archive;write_json(result_path,result)
                results[record['policy_hash']]=result;new_bytes+=result['work_bytes']+Path(result['package_ref']['path']).stat().st_size
                write_json(root/'progress.json',{'completed_unique_policies':len(results),'total_unique_policies':len(unique),
                    'completed_accounts':len(results)*len(contract['cohorts'])*3,'elapsed_seconds':time.perf_counter()-started})
                print(f"Completed policy {record['definition_id']} ({len(results)}/{len(unique)});45 accounts audited",flush=True)
            if time.perf_counter()-last_beat>30:
                central_operation(lambda:ledger.heartbeat(token,lease_seconds=3600));last_beat=time.perf_counter()
            if not finished:time.sleep(2)
        rows=evaluate(contract,records,results,root)
        write_json(root/'package-index.json',{k:{'package_ref':v['package_ref'],'archived_package_ref':v.get('archived_package_ref'),
            'package_key':v['summary']['package_key'],'identity':v['summary']['identity']} for k,v in results.items()})
        finding={'status':'inconclusive','execution_status':'completed_and_audited','definitions':len(rows),
            'unique_policies_including_controls':len(results),'cohorts_per_definition':len(contract['cohorts']),
            'unique_accounts':len(results)*len(contract['cohorts'])*3,'formal_eligible':0,
            'results_ref':ref(root/'definition-results.json'),'package_index_ref':ref(root/'package-index.json'),
            'remaining_scope':'Exact-source extension for recent cohorts and separate selected early/proxy, derivative, routing and framework policies remain to be completed.'}
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        ledger.finish(token,outcome={'finding':finding,'evidence_refs':[bundle,*[v['archived_package_ref'] for v in results.values() if v.get('archived_package_ref')]]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':new_bytes+sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'pending':True,'observed':f'{len(rows)} frozen definitions executed across15 independent cohorts and three paths with complete cash/share audits.',
                'explanation':'All numerical outcomes are preserved; asset/regime/control review will be completed before the next research batch.',
                'next_action':'Review each completed policy and archive the economic findings; continue the remaining frozen coverage.',
                'memory_application':'No retuning or new independent sample; source and mechanism control restrictions remain.'})
        write_json(OUT/('batch-'+batch+'-latest.json'),{'root':str(root),'bundle':bundle,'finding':finding,'contract_ref':contract_ref})
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        for _,process,log,_,_ in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',{'type':type(exc).__name__,'reason':str(exc)})
        ledger.store.freeze_tree(root)
        if ledger.status()['state']['lease']:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--batch',choices=['pilot','remaining','corrected'],required=True)
    parser.add_argument('--trial',required=True);parser.add_argument('--repair-of')
    args=parser.parse_args();main(args.batch,args.trial,args.repair_of)
