"""Same frozen strategy and17 cohorts, independently funded at100000CNY."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref,runtime_identity
from quant_research.continuity.execution import definitions,prepare,request_for
from quant_research.lanes.capital import trend_backtest_settings
from trend_cohort_validation import compare,ref

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'artifacts/trend-continuous-v1'
OUT=ROOT/'artifacts/trend-capital-v1'
PARENT='TREND-CROSSASSET-18'
TRIAL='TREND-CAPITAL-VALIDATION-22'
DIRECTION='trend-crossasset-capital-100k-validation'


def updated_provider(provider,base):
    result=deepcopy(provider)
    for key in ['admission_ref','account_code_ref','base_accounts']:
        result['config'][key]=deepcopy(base['config'][key])
    result['config']['bridge_ref']=ref(ROOT/'tools/trend_provider.py')
    result['dependencies']=[result['config']['bridge_ref'],result['config']['account_code_ref']]
    return result


def register(ledger):
    state=ledger.status()['state'];parent=state['trials'][PARENT]
    require(state['lease'] is None and TRIAL not in state['trials'],'inspect existing capital trial; no duplicate execution')
    require(parent['status']=='completed' and not parent['reflection'].get('pending'),'complete parent reflection first')
    mandate=deepcopy(ledger.mandate(state));capital=trend_backtest_settings()['initial_cash']
    require(mandate['execution']['initial_cash']==capital==100000.,'new capital must be admitted before comparison')
    base=mandate['benchmarks']['deployed']
    candidate=updated_provider(parent['candidate'],base)
    controls={name:updated_provider(p,base) for name,p in parent['controls'].items()}
    windows=read_json(OLD/'base-recovery/base_contract.json')['windows']
    change={'parent_trial':PARENT,'previous_initial_cash':10000.,'initial_cash':capital,
        'authorization_ref':mandate['requirements_ref'],'account_admission_ref':mandate['data_admission_ref']}
    write_json(OUT/'capital-change-contract.json',change)
    contract={'parent_trial':PARENT,'parent_plan_hash':parent['plan_hash'],
        'source_admission_ref':mandate['data_admission_ref'],'windows':windows,
        'initial_cash':capital,'initial_positions':{},'variants':['normal','cost','delay'],
        'candidate_policy':candidate,'controls':controls,'capital_change_ref':ref(OUT/'capital-change-contract.json'),
        'formation_anchor':'2020-08-13; unchanged every20-session signal and covariance decisions',
        'initial_target':'Every cohort starts empty with100000CNY; the target known at formation_start is placed at next open. No inherited holdings or scaled/sliced NAV.',
        'return_sample':'Same17 original windows and exact return-session counts; initial zero-return formation marker excluded equally.',
        'judgment':'All original normal/stress/control gates retained, every cohort reported, no parameters selected from new capital outcomes.',
        'sample_status':'User-selected capital sensitivity after seeing10000-CNY results; same parent and economic round, no new OOS, mechanism or prospective confirmation.',
        'implementation_refs':[ref(ROOT/'tools'/name) for name in ['trend_capital_validation.py','trend_cohort_native.py',
            'trend_cohort_validation.py','trend_native_accounts.py','trend_native_runtime.py','trend_account.py','trend_provider.py']]}
    write_json(OUT/'capital-validation-contract.json',contract);contract_ref=ref(OUT/'capital-validation-contract.json')
    mandate['capital_validation_contract_ref']=contract_ref
    ledger.revise({'mandate':mandate,'authorization_ref':mandate['requirements_ref'],
        'reason':'Freeze all17 original cohorts with the execution-admitted100000-CNY capital, unchanged formula, source vintage, fees, risk limits, gates and cumulative budget. No independent economic mechanism is added.'})
    history=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following',
        '--query','capital','--limit','4'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    import json
    write_json(OUT/'capital-validation-history.json',json.loads(history.stdout))
    original=state['directions'][parent['direction_id']]
    direction={k:deepcopy(original[k]) for k in ['mechanism','difference','scope','data_status','first_falsifier','priority_reason','memory_query','memory_application']}
    direction.update(direction_id=DIRECTION,parent_mechanism=parent['direction_id'],
        history_refs=[ref(OUT/'capital-validation-history.json')],
        reopening={'reason':'Explicit user request for100000-CNY same-cohort comparison of the unchanged parent, after old outcomes were viewed.',
            'evidence_refs':[contract_ref,change['authorization_ref'],change['account_admission_ref']]})
    ledger.direction(direction)
    ledger.decide({'mode':'focused','direction_id':DIRECTION,
        'reason':'Both frozen strategies must trade actual independent100000-CNY accounts on the same17 cohort dates.',
        'next_action':'Verify fixed signal equality, execute204 accounts, audit/restore/archive them and compare all17 cohorts.'})
    card=deepcopy(parent['selection_card'])
    card.update(observations={'windows':windows,'sample_status':contract['sample_status'],'parent_observed':PARENT},
        mechanism_difference='None: only the explicitly requested initial cash changes. Same formula, controls and source vintage.',
        stop_condition='Report all17 frozen windows once. Preserve failures and oldcapital results; no formula or window selection.')
    ledger.plan({'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'capital_validation',
        'validation_of':PARENT,'parent_plan_hash':parent['plan_hash'],
        'validation_windows':[{'start':w['formation_start'],'end':w['end_date']} for w in windows],
        'validation_contract_ref':contract_ref,'capital_change_ref':contract['capital_change_ref'],
        'diagnostic_code_ref':ref(__file__),
        'diagnostic_question':'How does the unchanged candidate compare with the actual daily deployed strategy when every original cohort starts independently with100000CNY?',
        'window':parent['window'],'candidate':candidate,'controls':controls,'experiment':parent['experiment'],
        'selection_card':card,'data_refs':parent['data_refs']+[contract_ref,contract['capital_change_ref']],
        'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':1073741824},
        'expected':'Larger initial cash reduces integer-lot and minimum-ticket distortions; whether the unchanged candidate improves actual return/risk is unknown.',
        'falsifier':'Any failed normal/stress/risk/mechanism-control gate is reported for its cohort; source or accounting errors block completion.',
        'memory_application':parent['memory_application']+' The user chose capital after old outcomes; same exposed samples and round, no new independent mechanism.'})
    return contract,contract_ref


def verify_fixed_targets(prepared,parent_root,root):
    references=read_json(parent_root/'accounts.json')['accounts'];store=RunStore(parent_root);records=[]
    for role in ['candidate','control:no_trend','control:cash']:
        reference=references[role+':normal']
        tables,_=store.load_account(reference['account_id'],reference['identity'],required=True)
        original=tables['targets'].copy();original['formation_date']=pd.to_datetime(original.formation_date)
        actual=prepared[role]['targets'].iloc[:-1].stack().rename('target_weight')
        original=original.set_index(['formation_date','ts_code']).target_weight
        pd.testing.assert_series_equal(actual.sort_index(),original.sort_index(),check_exact=True,check_names=False)
        records.append({'role':role,'target_cells':len(actual),'status':'exact_match','parent_account':reference})
    write_json(root/'fixed-target-parity.json',{'status':'passed','comparison':'Exact daily date/symbol weights before any new candidate account is computed.','records':records})


def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    contract,contract_ref=register(ledger)
    state=ledger.status()['state'];request=request_for(state,TRIAL,ROOT)
    parent_root=verify_ref(state['trials'][PARENT]['evaluation_ref'],ROOT).parent
    runtime_ref=read_json(OUT/'capital-admission-latest.json')['runtime_ref']
    runtime=read_json(verify_ref(runtime_ref,ROOT))
    lease=ledger.claim(TRIAL,owner='trend-continuous',lease_seconds=3600)
    root=OUT/TRIAL/lease['token'];root.mkdir(parents=True)
    started=time.perf_counter();pending=list(contract['windows']);active=[];results=[]
    try:
        for reference in contract['implementation_refs']:verify_ref(reference,ROOT)
        write_json(root/'request.json',request)
        write_json(root/'execution-receipt.json',{'contract_ref':contract_ref,'runtime_ref':runtime_ref,'runtime':runtime_identity()})
        full={role:prepare(provider,request,ROOT) for role,provider in definitions(request).items()}
        verify_fixed_targets(full,parent_root,root)
        print('Candidate and both control target grids match the frozen parent exactly.',flush=True)
        while pending or active:
            while pending and len(active)<4:
                cohort=pending.pop(0);folder=root/cohort['window_id'];folder.mkdir()
                scoped={**runtime,'dates':[d for d in runtime['dates'] if cohort['formation_start']<=d<=cohort['end_date']],
                    'parent_runtime_ref':runtime_ref}
                write_json(folder/'native-runtime.json',scoped)
                log=open(folder/'native.log','w',encoding='utf-8')
                process=subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/trend_cohort_native.py'),
                    '--runtime',str(folder/'native-runtime.json'),'--output',str(folder/'native'),
                    '--recovery',str(OLD/'base-recovery')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                active.append((cohort,process,log))
            completed=[x for x in active if x[1].poll() is not None]
            if not completed:time.sleep(2)
            for cohort,process,log in completed:
                active.remove((cohort,process,log));log.close()
                require(process.returncode==0,'native100k cohort failed',cohort=cohort['window_id'])
                folder=root/cohort['window_id']
                result=compare(cohort,request,full,folder/'native',folder/'evaluated',contract_ref,ledger,lease['token'])
                results.append(result)
                print('100k cohort '+cohort['window_id']+' completed and audited ('+str(len(results))+'/17).',flush=True)
            ledger.heartbeat(lease['token'],lease_seconds=3600)
            require(time.perf_counter()-started<6900,'capital comparison exceeded its frozen wall-time limit')
        results.sort(key=lambda r:next(i for i,w in enumerate(contract['windows']) if w['window_id']==r['cohort']['window_id']))
        write_json(root/'cohort-results.json',results)
        finding={'status':'inconclusive','execution_status':'completed','initial_cash':runtime['initial_cash'],
            'cohorts':17,'accounts':204,'independent_economic_mechanisms_added':0,
            'numeric_pass_count':sum(r['numeric_pass'] for r in results),'source_gate_ref':contract['source_admission_ref'],
            'results_ref':ref(root/'cohort-results.json'),'future_confirmations':0,'replacement_eligible':False}
        write_json(root/'summary.json',finding)
        bundle=ledger.store.freeze_tree(root)
        ledger.finish(lease['token'],outcome={'finding':finding,'evidence_refs':[bundle,ref(root/'summary.json')]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'pending':True,'observed':'All17 independent100000-CNY cohorts and204 accounts passed fixed source/cash/share audits.',
                'explanation':'Every outcome is archived; detailed economic/attribution review pending.',
                'next_action':'Compare all cohorts, stress variants and controls with10000-CNY evidence; append review and pause.',
                'memory_application':'Same parent, formula and exposed history; capital sensitivity is not new OOS or a deployment qualification.'})
        write_json(OUT/'cohort-validation-latest.json',{'finding':finding,'bundle':bundle,'root':str(root)})
        print('All17 new-capital cohorts and204 accounts archived; review pending.',flush=True)
    except BaseException as exc:
        for _,process,log in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',{'type':type(exc).__name__,'reason':str(exc)})
        ledger.store.freeze_tree(root)
        current=ledger.status()['state']
        if current['lease'] and current['lease']['token']==lease['token']:
            ledger.fail(lease['token'],kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':main()
