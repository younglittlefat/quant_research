"""Complete selected option/routing accounts and exact zero-contract aliases."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import paired_metrics, block_evidence
from trend_history_inventory import ref
from trend_history_batch import frozen_references, returns_from_package
from trend_history_supplement_batch import read_package
from trend_history_extended_event_targets import target_frame
from trend_funded_packages import load_book
from trend_history_worker import central_operation

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'


def control_manifest(request):
    workload = read_json(verify_ref(request['config']['workload_ref'], ROOT))
    return [dict(definition_id=r['definition_id'], kind=r['kind'], original_controls=r['controls'],
        primary_control='same_original_ETF_parent_without_derivative_or_routing_overlay', original_refs=r['original_refs'])
        for r in workload['records']]


def register(ledger, trial, seconds, repair_ref=None):
    state = ledger.status()['state']
    require(state['lease'] is None and trial not in state['trials'], 'Inspect active or previous execution')
    require(not any(t.get('reflection',{}).get('pending') for t in state['trials'].values()), 'Previous review pending')
    mandate = ledger.mandate(state); gate_ref = mandate['historical_special_admission_ref']
    gate = read_json(verify_ref(gate_ref, ROOT)); workload = read_json(verify_ref(gate['workload_ref'], ROOT))
    require(gate['status'] == 'passed', 'Special interfaces not admitted')
    selection = read_json(verify_ref(workload['selection_ref'], ROOT))
    recent = read_json(OUT/'batch-recent-latest.json')
    recent_contract = read_json(verify_ref(recent['contract_ref'], ROOT))
    recent_gate = read_json(verify_ref(recent_contract['execution_admission_ref'], ROOT))
    recent_policies = read_json(verify_ref(recent_gate['policy_manifest_ref'], ROOT))['records']
    recent_parent = next(r for r in recent_policies if r['definition_id'] == 'I09-A01' and r['role'] == 'candidate')
    a,b = target_frame(workload['recent_parent_ref']),target_frame(recent_parent['targets_ref'])
    pd.testing.assert_frame_equal(a.reindex(columns=b.columns), b, check_exact=True, check_names=False)
    future = read_json(verify_ref(workload['future_evidence_ref'], ROOT))
    implementations = [*gate['execution_implementation_refs'], ref(__file__)]
    repair={}
    if repair_ref:
        evidence=read_json(repair_ref)
        require(evidence['failed_trial'] in ['TREND-HISTORY-SPECIAL-BATCH-52','TREND-HISTORY-SPECIAL-BATCH-52B'],'Unexpected special repair ancestor')
        worker=ROOT/'tools/trend_history_special_worker.py'
        implementations=[ref(worker) if Path(r['path'])==worker else r for r in implementations]
        repair=dict(repair_of=evidence['failed_trial'],repair_reason=evidence['reason'],repair_refs=[ref(repair_ref)])
    contract = dict(selection_ref=workload['selection_ref'], definition_ids=gate['ready_definition_ids'],
        cohorts=selection['cohorts'], execution_admission_ref=gate_ref, workload_ref=gate['workload_ref'],
        option_quotes_ref=gate['option_quotes_ref'], implementation_refs=implementations, initial_cash=100000.,
        formula_changes=False, independent_mechanisms_added=0, deployment_allowed=False, sample_status='post_selection_historical',repair=repair,
        variants=['normal','cost','delay'], judgment_criteria=mandate['criteria'], statistics=mandate['statistics'],
        common_comparison_ref=mandate['historical_common_comparison_ref'],
        old_parent_package_ref=future['parent_package_ref'], recent_parent_results_ref=recent['finding']['results_ref'],
        recent_parent_target_equality=dict(special_parent_ref=workload['recent_parent_ref'],account_target_ref=recent_parent['targets_ref'],exactly_equal=True),
        scope_convergence_ref=ref(OUT/'input-finalization/scope-convergence/decision.json'),
        boundary=workload['boundary'],
        comparison_policy='Same-cohort actual deployed Base, cash, exact underlying ETF parent and original embedded option or route controls. Recent derivative gaps and per-path execution/source blocks have N/A metrics. Additional optional mechanisms do not receive superiority claims.')
    path = OUT/(trial+'-contract.json'); require(not path.exists(),'Special contract exists');write_json(path,contract)
    history=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following',
        '--query','funded special original accounts','--limit','4'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    history_path=OUT/(trial+'-history.json');write_json(history_path,json.loads(history.stdout))
    direction='trend-special-funded-completion-'+trial
    ledger.direction(dict(direction_id=direction,mechanism='Complete the57 selected derivative/routing definitions at fixed capital',
        difference='Original selection and route functions, actual shared cash and dated units; zero derivative overlays reuse pointwise-proven parent books.',
        scope=dict(assets=mandate['constraints']['assets'],holding_sessions=1,max_gross=1.,tushare_points=8000),data_status='available',
        first_falsifier='Audit/source failures block affected paths; any fixed economic criterion or mechanism-control miss remains visible.',
        priority_reason='Finish the remaining selected special interfaces with primary mechanism comparisons.',
        memory_query='funded special original accounts',memory_application=contract['boundary'],history_refs=[ref(path),ref(history_path),gate_ref],
        reopening=dict(reason='Real-source account interfaces and exact parent equivalence are now admitted.',evidence_refs=[gate_ref,ref(path)])))
    ledger.decide(dict(mode='focused',direction_id=direction,reason='Complete admitted special accounts and explicit derivative source blocks.',
        next_action='Execute every registered scope once, preserve partial failures, and publish all57 definitions.'))
    provider=dict(entrypoint=ref(__file__),function='control_manifest',config=dict(workload_ref=gate['workload_ref']),dependencies=implementations)
    card=dict(history_refs=[ref(path),ref(history_path),gate_ref],history_application=contract['boundary'],mechanism_difference='None; fixed original mechanisms and common cash.',
        data_availability=dict(status='passed_with_explicit_scoped_blocks',admission_ref=gate_ref),
        matched_controls=dict(manifest_provider=provider,deployed_base=contract['common_comparison_ref']),
        observations=dict(definition_ids=contract['definition_ids'],cohorts=contract['cohorts'],sample_status='post_selection_historical'),
        active_risk_assumptions=contract['comparison_policy'],effect_threshold=mandate['criteria']['min_annual_return_gap'],
        power_method='Descriptive fixed-cohort comparisons; no new independent or prospective observations.',
        falsifier='Fixed return/risk/control misses retained; source/cash-model failures do not become economic negative returns.',
        stop_condition='Finish the registered scopes once without tuning or replacing missing data.')
    ledger.plan(dict(trial_id=trial,direction_id=direction,kind='diagnostic',stage='legacy_capital_validation',**repair,
        legacy_retest_ref=ref(path),diagnostic_code_ref=ref(__file__),selection_card=card,controls=dict(frozen_legacy_controls=provider),
        window=dict(start='2020-08-13',end='2026-09-08'),data_refs=[ref(path),gate_ref,gate['workload_ref'],*implementations],
        diagnostic_question='How do all57 original derivative/routing definitions and primary controls behave as actual100000-CNY accounts or exact zero-contract aliases?',
        resources=dict(seconds=seconds,data_calls=0,storage_bytes=1073741824),expected='Integer lots, common cash and original control/source failures may preserve closures.',
        falsifier='Every numerical miss, zero-lot limitation and source/execution block is retained.',memory_application=contract['boundary']))
    return contract,ref(path),workload


def package_curves(value):
    result={}
    with zipfile.ZipFile(verify_ref(value['package_ref'],ROOT)) as archive:
        for scope in value['summary']['cohorts']:
            cid=scope['cohort']['window_id'];result[cid]={}
            for role,variants in scope['roles'].items():
                result[cid][role]={}
                for variant,row in variants.items():
                    if row['status']!='completed_and_audited':continue
                    tables,_=load_book(archive,cid,row['book_variant'])
                    result[cid][role][variant]=tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
    return result


def evaluate(contract,workload,index,root):
    common=frozen_references(contract['cohorts'],contract['common_comparison_ref'])
    parent=read_package(contract['old_parent_package_ref']);parent_curves=returns_from_package(parent)
    recent=next(r for r in read_json(verify_ref(contract['recent_parent_results_ref'],ROOT)) if r['definition_id']=='I09-A01')
    parent_curves.update(returns_from_package(read_package(recent['package_ref'])))
    futures=read_json(verify_ref(workload['future_evidence_ref'],ROOT));proofs={r['definition_id']:r for r in futures['records']}
    results=[];criteria=contract['judgment_criteria']
    for record in workload['records']:
        did=record['definition_id'];alias=record['kind']=='zero_contract_alias'
        if alias:
            curves={};summaries={};package_ref=contract['old_parent_package_ref']
            bound={(p['cohort'],p['variant']):p for p in proofs[did]['paths']}
        else:
            curves=package_curves(index[did]);summaries={s['cohort']['window_id']:s for s in index[did]['summary']['cohorts']}
            package_ref=index[did]['archived_package_ref']
        rows=[]
        for scope in record['cohorts']:
            cohort=scope['cohort'];cid=cohort['window_id']
            if scope['status']=='source_blocked':
                rows.append(dict(cohort=cohort,execution_status='source_blocked',reason=scope['reason'],comparisons=None,normal_four_pass=None));continue
            controls=dict(common[cid]['values']);controls['parent_etf_open']=parent_curves[cid]
            pairs={name:{} for name in controls};reasons={};block_types={};checks={};embedded={};inference=None
            for variant in contract['variants']:
                if alias:
                    proof=bound[(cid,variant)]
                    require(proof['status']=='zero_contract_equivalence_proved' and proof['missing_active_cells']==proof['nonzero_requested_cells']==0,
                            'Active future source/lot proof failed')
                    values=parent_curves[cid][variant]
                else:
                    summary=summaries[cid]['roles']['candidate'][variant]
                    if summary['status']!='completed_and_audited':
                        reasons[variant]=summary['reason']
                        block_types[variant]=summary['failure_category']
                        for name in pairs:pairs[name][variant]=None
                        for role in record['controls']:embedded.setdefault(role,{})[variant]=None
                        continue
                    values=curves[cid]['candidate'][variant]
                    for role in record['controls']:
                        embedded.setdefault(role,{})[variant]=paired_metrics(values,curves[cid][role][variant]) if variant in curves[cid].get(role,{}) else None
                for name,data in controls.items():pairs[name][variant]=paired_metrics(values,data[variant])
                p=pairs['deployed'][variant]
                checks[variant+':return']=p['annual_return_gap']>=criteria['min_annual_return_gap' if variant=='normal' else 'min_stress_return_gap']
                checks[variant+':volatility']=p['volatility_increment']<=criteria['max_volatility_increment']
                checks[variant+':drawdown']=p['drawdown_increment']<=criteria['max_drawdown_increment']
                if variant=='normal':
                    a,b=p['candidate']['sharpe'],p['control']['sharpe'];checks['normal:sharpe']=a is not None and b is not None and a-b>=criteria['min_sharpe_gap']
                    inference=block_evidence(values-controls['deployed'].normal,block=contract['statistics']['block_sessions'],
                        draws=contract['statistics']['bootstrap_draws'],seed=731)
            pairs.update(embedded)
            normal=None if 'normal' in reasons else all(v for k,v in checks.items() if k.startswith('normal:'))
            rows.append(dict(cohort=cohort,execution_status='completed_with_explicit_path_blocks' if reasons else 'completed_and_audited',
                comparisons=pairs,variant_block_reasons=reasons,variant_block_types=block_types,numeric_checks=checks,normal_four_pass=normal,inference=inference,
                account_summary=None if alias else summaries[cid],
                zero_contract_proof=dict(evidence_ref=workload['future_evidence_ref'],paths={v:bound[(cid,v)] for v in contract['variants']}) if alias else None,
                replacement_eligible=False))
        results.append(dict(definition_id=did,initial_cash=100000.,kind=record['kind'],cohorts=rows,package_ref=package_ref,
            exact_parent_account_alias=alias,formal_eligible=False,original_refs=record['original_refs'],boundary=contract['boundary']))
    write_json(root/'definition-results.json',results);return results


def main(trial,seconds,workers,repair_ref=None):
    require(1<=workers<=16,'Special worker bound exceeded')
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    contract,contract_ref,workload=register(ledger,trial,seconds,repair_ref)
    lease=ledger.claim(trial,owner='trend-continuous',lease_seconds=3600)
    root=OUT/trial/lease['token'];root.mkdir(parents=True)
    pending=[r for r in workload['records'] if r['kind']!='zero_contract_alias']
    active=[];index={};started=last_beat=time.perf_counter();written=0
    write_json(root/'dispatch.json',dict(contract_ref=contract_ref,worker_count=workers,
        actual_engine_definitions=len(pending),zero_contract_alias_definitions=37,runtime_identity=runtime_identity()))
    try:
        while pending or active:
            require(time.perf_counter()-started<seconds-120,'Special execution time bound reached')
            while pending and len(active)<workers:
                specification=pending.pop(0);did=specification['definition_id']
                request=dict(trial_id=trial,token=lease['token'],contract_ref=contract_ref,kind='policy',
                    core_runtime_hash=canonical_hash(runtime_identity()),specification=specification,
                    package_path=str(root/'packages'/(did+'.zip')),result_path=str(root/'results'/(did+'.json')))
                path=root/'requests'/(did+'.json');write_json(path,request)
                log_path=root/'logs'/(did+'.log');log_path.parent.mkdir(parents=True,exist_ok=True)
                log=log_path.open('w',encoding='utf-8')
                process=subprocess.Popen([sys.executable,'-B',str(ROOT/'tools/trend_history_special_worker.py'),'--request',str(path)],
                    cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                active.append((did,process,log,request,log_path))
            for job in list(active):
                did,process,log,request,log_path=job
                if process.poll() is None:continue
                active.remove(job);log.close();require(process.returncode==0,'Special account worker failed',item=did,log=str(log_path))
                value=read_json(request['result_path']);obj=ledger.store.stage_object(verify_ref(value['package_ref'],ROOT))
                obj['sources']=['quant-research:trend-history-capital-v1/special-accounts/'+trial+'/'+did+'.zip']
                central_operation(lambda:ledger.store.register_objects([obj]))
                value['archived_package_ref']=dict(path=str(ledger.store.resolve(obj['sha256'])),sha256=obj['sha256'],uri=obj['uri'])
                index[did]=value;write_json(request['result_path'],value);written+=obj['byte_size']
                write_json(root/'progress.json',dict(completed_definitions=len(index),total_engine_definitions=20,
                    completed_accounts=sum(r['summary']['accounts'] for r in index.values()),seconds=time.perf_counter()-started))
                print(f'Special accounts: {len(index)}/20 definitions archived',flush=True)
            if time.perf_counter()-last_beat>30:
                central_operation(lambda:ledger.heartbeat(lease['token'],lease_seconds=3600));last_beat=time.perf_counter()
            if active:time.sleep(2)
        rows=evaluate(contract,workload,index,root);write_json(root/'package-index.json',index)
        finding=dict(status='inconclusive',definitions=len(rows),execution_status='completed_with_explicit_source_and_path_blocks',
            newly_executed_accounts=sum(r['summary']['accounts'] for r in index.values()),
            exact_parent_account_aliases=1665,results_ref=ref(root/'definition-results.json'),
            package_index_ref=ref(root/'package-index.json'),formal_eligible=0)
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        ledger.finish(lease['token'],outcome=dict(finding=finding,evidence_refs=[bundle]),
            usage=dict(seconds=time.perf_counter()-started,data_calls=0,
                storage_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(pending=True,observed='All57 special definitions have actual books, exact parent aliases or explicit scoped source/execution blocks.',
                explanation=contract['boundary'],next_action='Review all special results and complete the678-definition evidence index.',
                memory_application='Retain partial failures, old source/route clocks, zero-lot limits and all original closures. No zero-return substitution or promotion.'))
        write_json(OUT/'special-batch-latest.json',dict(root=str(root),contract_ref=contract_ref,finding=finding,bundle=bundle))
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        for _,process,log,_,_ in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',dict(type=type(exc).__name__,reason=str(exc)))
        ledger.store.freeze_tree(root)
        current=ledger.status()['state']['lease']
        if current and current['token']==lease['token']:ledger.fail(lease['token'],kind='implementation',reason=str(exc))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--trial',required=True)
    parser.add_argument('--seconds',type=float,default=7200.);parser.add_argument('--workers',type=int,default=16)
    parser.add_argument('--repair-ref');args=parser.parse_args();main(args.trial,args.seconds,args.workers,args.repair_ref)
