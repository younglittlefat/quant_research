"""Registered, independent-start validation of the frozen17 Base cohorts.

The candidate's original formation anchor is retained. A new empty account
receives the already-known target at its formation date, then follows that
unchanged calendar. Targets are sliced; balances, orders and NAV are not.
"""
from copy import copy, deepcopy
from pathlib import Path
import subprocess
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.continuity.execution import prepare, definitions, provider_call, variants
from quant_research.core.evaluation import paired_metrics, block_evidence
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity, execute_account

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
PARENT = 'TREND-CROSSASSET-18'
TRIAL = 'TREND-COHORT-VALIDATION-19'
DIRECTION = 'trend-crossasset-cohort-validation'
TABLES = ['daily_account','fills','positions','corporate_actions','targets','decisions','execution_contract','daily_equity']


def ref(path):
    return {'path':str(Path(path).resolve()),'sha256':file_hash(path)}


def cohort_prepared(full, cohort, native_root):
    result = dict(full)
    sessions = full['sessions'][(full['sessions'] >= cohort['formation_start']) & (full['sessions'] <= cohort['end_date'])]
    require(len(sessions) == cohort['expected_return_sessions']+1, 'cohort calendar count differs')
    adapter = copy(full['adapter'])
    adapter.sessions = sessions
    adapter.session = {**adapter.session,'calendar':pd.DataFrame({'trade_date':sessions})}
    adapter.config = deepcopy(adapter.config)
    if adapter.mode == 'native':
        adapter.config['base_accounts'] = {variant:{n:ref(native_root/variant/(n+'.parquet')) for n in TABLES}
                                           for variant in ['normal','cost','delay']}
        decisions = sessions[:-1]
    else:
        existing = full['details']['decisions']
        decisions = pd.DatetimeIndex(sorted({sessions[0], *[d for d in existing if sessions[0] <= d < sessions[-1]]}))
    targets = full['targets'].loc[sessions].copy()
    receipt = full['details']['receipt'].copy()
    receipt = receipt[receipt.formation_date.isin(sessions)].copy()
    receipt['cohort_id'] = cohort['window_id']
    receipt['initialization'] = f'{adapter.initial_cash:g}CNY empty; known target on initial formation; retain original global schedule'
    details = {**full['details'],'receipt':receipt,'decisions':decisions}
    adapter.preflight(targets,details)
    result.update(adapter=adapter,targets=targets,details=details,sessions=sessions)
    return result


def compare(cohort, request, prepared, native_root, root, contract_ref, ledger, token):
    store = RunStore(root)
    accounts, tables, audits = {}, {}, {}
    providers = definitions(request)
    local = {role:cohort_prepared(full,cohort,native_root) for role,full in prepared.items()}
    auditor = local['deployed']['adapter']
    for role, p in local.items():
        require(p['adapter'].sources == auditor.sources, 'cohort sources differ')
        require(p['sessions'].equals(auditor.sessions), 'cohort sessions differ')
        for variant,(cost,delay) in variants(request['execution']).items():
            key=role+':'+variant
            computation = {**runtime_identity(),'parent_provider':canonical_hash(providers[role]),
                'cohort_contract':contract_ref['sha256'],
                'provider':canonical_hash({'parent':providers[role],'cohort':cohort,
                    'native_account_refs':p['adapter'].config.get('base_accounts') if role=='deployed' else None})}
            identity=account_identity(p['adapter'],p['targets'],p['details'],cost=cost,delay=delay,
                withdrawal=False,computation_files=computation)
            _,accounts[key]=execute_account(p['adapter'],store,store,canonical_hash(identity),identity,
                p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
            # Independent fixed Base auditor reopens the persisted account;
            # the target provider never supplies accepted economic metrics.
            t,_=store.load_account(accounts[key]['account_id'],identity,required=True)
            audits[key]=auditor.audit(t,p['targets'],cost)
            series=t['daily_equity'].copy()
            series['trade_date']=pd.to_datetime(series.trade_date)
            series=series.set_index('trade_date').daily_return
            series=series.loc[cohort['start_date']:cohort['end_date']]
            require(len(series)==cohort['expected_return_sessions'],'cohort return sample differs')
            tables[key]=series
            ledger.heartbeat(token,lease_seconds=3600)
    write_json(root/'accounts.json',{'accounts':accounts,'cohort':cohort,'contract_ref':contract_ref})
    comparisons={}
    for role in providers:
        if role=='candidate':continue
        comparisons[role]={variant:paired_metrics(tables['candidate:'+variant],tables[role+':'+variant])
            for variant in variants(request['execution'])}
    criteria=request['mandate']['criteria'];checks={}
    for variant,pair in comparisons['deployed'].items():
        checks[variant+':return']=pair['annual_return_gap'] >= (criteria['min_annual_return_gap'] if variant=='normal' else criteria['min_stress_return_gap'])
        checks[variant+':volatility']=pair['volatility_increment'] <= criteria['max_volatility_increment']
        checks[variant+':drawdown']=pair['drawdown_increment'] <= criteria['max_drawdown_increment']
        if variant=='normal':
            a,b=pair['candidate']['sharpe'],pair['control']['sharpe']
            checks['normal:sharpe']=a is not None and b is not None and a-b >= criteria['min_sharpe_gap']
    for role in ['control:cash','control:no_trend']:
        checks[role]=all(p['annual_return_gap']>0 for p in comparisons[role].values())
    qualification=provider_call(request['mandate']['qualification'],{**request,
        'accounts_root':str(root),'accounts':accounts,'comparisons':comparisons,'audits':audits},ROOT)
    evidence=block_evidence(tables['candidate:normal']-tables['deployed:normal'],
        block=request['mandate']['statistics']['block_sessions'],draws=request['mandate']['statistics']['bootstrap_draws'],seed=731)
    result={'cohort':cohort,'comparisons':comparisons,'numeric_checks':checks,
        'numeric_pass':all(checks.values()),'qualification':qualification,'inference':evidence,
        'execution':'independent empty-start accounts; never sliced NAV',
        'sample':'post-selection historical validation; overlaps are retained, no new OOS or independent mechanism',
        'status':'blocked_qualification','deployment_allowed':False}
    write_json(root/'cohort-evaluation.json',result)
    return result


def register(ledger):
    state=ledger.status()['state'];parent=state['trials'][PARENT]
    require(parent['status']=='completed' and not parent['reflection'].get('pending'),'reflect the completed parent first')
    mandate=deepcopy(ledger.mandate(state))
    gate=read_json(verify_ref(mandate['data_admission_ref'],ROOT))
    require(gate['status']=='passed','cohort data must already be admitted')
    windows=read_json(OUT/'base-recovery/base_contract.json')['windows']
    contract={'parent_trial':PARENT,'parent_plan_hash':parent['plan_hash'],
        'source_admission_ref':mandate['data_admission_ref'],'windows':windows,
        'initial_cash':10000.,'initial_positions':{},'variants':['normal','cost','delay'],
        'candidate_policy':parent['candidate'],'controls':parent['controls'],
        'formation_anchor':'2020-08-13; original every20-session signal and covariance decisions retained',
        'initial_target':'At each cohort formation_start, establish its previously-known frozen target at next open; do not import balances or slice NAV.',
        'return_sample':'Exclude the initial zero-return formation marker for all roles; exact original expected_return_sessions.',
        'judgment':'Original numerical thresholds reported for every cohort; no best-cohort selection, no gate relaxation, no promotion from this diagnostic.',
        'sample_status':'Post-selection historical robustness using all17 old Base windows; not prospective confirmation and not17 new economic mechanisms.',
        'implementation_refs':[ref(ROOT/'tools'/name) for name in ['trend_cohort_native.py','trend_cohort_validation.py',
            'trend_native_accounts.py','trend_native_runtime.py','trend_account.py','trend_provider.py']]}
    contract_path=OUT/'cohort-validation-contract.json';write_json(contract_path,contract)
    mandate['historical_validation_contract_ref']=ref(contract_path)
    write_json(OUT/'mandate-v4.json',mandate)
    ledger.revise({'mandate':mandate,'authorization_ref':mandate['requirements_ref'],
        'reason':'Add bounded post-selection validation of the unchanged candidate across the original17 cohorts; retain all comparison providers, rules, thresholds, statistics and cumulative budgets. Runtime now records historical-validation parentage explicitly.'})
    original=state['directions'][parent['direction_id']]
    direction={k:deepcopy(original[k]) for k in ['mechanism','difference','scope','data_status','first_falsifier','priority_reason','memory_query','memory_application']}
    direction.update(direction_id=DIRECTION,parent_mechanism=parent['direction_id'],
        reopening={'reason':'Same candidate historical cohort validation requested by the current research question, not a new economic mechanism.',
                   'evidence_refs':[ref(contract_path)]})
    ledger.direction(direction)
    ledger.decide({'mode':'focused','direction_id':DIRECTION,
        'reason':'The single continuous account does not establish cohort robustness; verify all17 frozen windows with actual fresh balances.',
        'next_action':'Run17 candidate/Base/control cohorts, archive all accounts and report every result.'})
    card=deepcopy(parent['selection_card'])
    card.update(observations={'windows':windows,'sample_status':contract['sample_status'],'parent_observed':PARENT},
        mechanism_difference='None: unchanged parent policy; only independent initial account balances and predeclared cohort boundaries are validated.',
        stop_condition='Report every frozen cohort once; preserve all failures; no parameter or window selection.')
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'historical_validation',
        'validation_of':PARENT,'parent_plan_hash':parent['plan_hash'],
        'validation_windows':[{'start':w['formation_start'],'end':w['end_date']} for w in windows],
        'validation_contract_ref':ref(contract_path),'diagnostic_code_ref':ref(__file__),
        'diagnostic_question':'Does the frozen candidate outperform the actual daily Base when each original cohort starts with independent10000-CNY cash and no inherited holdings?',
        'window':parent['window'],'candidate':parent['candidate'],'controls':parent['controls'],'experiment':parent['experiment'],
        'selection_card':card,'data_refs':parent['data_refs']+[ref(contract_path)],
        'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':1073741824},
        'expected':'Historical full-account improvement should not depend on an inherited portfolio or one starting date.',
        'falsifier':'Any cohort violating return/risk, cash or mechanism controls is retained as a failure of that robustness condition; source/account errors are separate.',
        'memory_application':parent['memory_application']+' Cohorts do not count as new mechanisms or future evidence.'}
    ledger.plan(plan)
    return contract,ref(contract_path)


def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    require(TRIAL not in ledger.status()['state']['trials'],'Inspect existing cohort trial; no duplicate runs')
    contract,contract_ref=register(ledger)
    state=ledger.status()['state'];parent=state['trials'][PARENT]
    parent_root=verify_ref(parent['evaluation_ref'],ROOT).parent
    request=read_json(parent_root/'request.json')
    request['mandate']=ledger.mandate(state)
    for reference in contract['implementation_refs']:verify_ref(reference,ROOT)
    full={role:prepare(provider,request,ROOT) for role,provider in definitions(request).items()}
    lease=ledger.claim(TRIAL,owner='trend-continuous',lease_seconds=3600)
    root=OUT/TRIAL/lease['token'];root.mkdir(parents=True)
    started=time.perf_counter();pending=list(contract['windows']);active=[];results=[]
    runtime_ref=read_json(OUT/'native-runtime-latest.json')['runtime_ref']
    runtime=read_json(verify_ref(runtime_ref,ROOT))
    write_json(root/'request.json',{'parent_request_ref':ref(parent_root/'request.json'),
        'contract_ref':contract_ref,'runtime_ref':runtime_ref,'frozen_runtime':runtime_identity()})
    try:
        while pending or active:
            while pending and len(active)<4:
                cohort=pending.pop(0);folder=root/cohort['window_id'];folder.mkdir()
                scoped={**runtime,'dates':[d for d in runtime['dates'] if cohort['formation_start']<=d<=cohort['end_date']],
                    'parent_runtime_ref':runtime_ref}
                write_json(folder/'native-runtime.json',scoped)
                log=open(folder/'native.log','w',encoding='utf-8')
                process=subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe','-B',str(ROOT/'tools/trend_cohort_native.py'),
                    '--runtime',str(folder/'native-runtime.json'),'--output',str(folder/'native'),
                    '--recovery',str(OUT/'base-recovery')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                active.append((cohort,process,log))
            completed=[]
            for cohort,process,log in active:
                if process.poll() is not None:completed.append((cohort,process,log))
            if not completed:
                time.sleep(2)
            for cohort,process,log in completed:
                active.remove((cohort,process,log));log.close()
                require(process.returncode==0,'native cohort process failed',cohort=cohort['window_id'])
                folder=root/cohort['window_id']
                result=compare(cohort,request,full,folder/'native',folder/'evaluated',contract_ref,ledger,lease['token'])
                results.append(result)
                print('Cohort '+cohort['window_id']+' accounts audited ('+str(len(results))+'/17).',flush=True)
            ledger.heartbeat(lease['token'],lease_seconds=3600)
            require(time.perf_counter()-started<6900,'cohort validation exceeded its frozen wall-time limit')
        results.sort(key=lambda r:next(i for i,w in enumerate(contract['windows']) if w['window_id']==r['cohort']['window_id']))
        write_json(root/'cohort-results.json',results)
        finding={'status':'inconclusive','execution_status':'completed','cohorts':17,'accounts':17*12,
            'independent_economic_mechanisms_added':0,'numeric_pass_count':sum(r['numeric_pass'] for r in results),
            'source_gate_ref':contract['source_admission_ref'],'results_ref':ref(root/'cohort-results.json'),
            'future_confirmations':0,'replacement_eligible':False}
        write_json(root/'summary.json',finding)
        bundle=CentralStore().freeze_tree(root)
        ledger.finish(lease['token'],outcome={'finding':finding,'evidence_refs':[bundle,ref(root/'summary.json')]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,
                'storage_bytes':sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'pending':True,'observed':'All17 independent-start cohorts and204 accounts completed fixed source/cash/share audits.',
                'explanation':'Economic cohort review is pending; the full17-window result is preserved without selecting winners.',
                'next_action':'Review every cohort and compare asset/risk/cost attribution before continuing.',
                'memory_application':'Same parent formula and economic round, all history exposed; no promotion from a historical diagnostic.'})
        write_json(OUT/'cohort-validation-latest.json',{'finding':finding,'bundle':bundle,'root':str(root)})
        print('All17 cohort results archived; formal qualification remains separate.',flush=True)
    except BaseException as exc:
        for _,process,log in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',{'type':type(exc).__name__,'reason':str(exc)})
        CentralStore().freeze_tree(root)
        ledger.fail(lease['token'],kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
