"""Registered execution of the original funded early portfolios and controls."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref,runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import paired_metrics,block_evidence
from trend_early_definitions import file_ref,read_reference
from trend_funded_packages import load_book
from trend_history_batch import frozen_references
from trend_history_early_worker import package_identity
from trend_history_early_portfolios import child_key,portfolio_identity,funded_mappings
from trend_history_worker import central_operation

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
NATIVE='D:/miniconda3/envs/backtesting/python.exe'


def control_manifest(request):
    workload=read_reference(request['config']['workload_ref'])
    return [dict(definition_id=r['definition_id'],hold_sleeves=r['pool_buy_hold_sleeves'],funding_matched_hold_sleeves=r['sleeves'],
        static_allocation_required=bool(r['allocation_policy']),deployed_base='corrected_common38',cash=100000.)
        for r in workload['records']]


def register(ledger,trial,seconds,repair_ref=None):
    state=ledger.status()['state'];require(state['lease'] is None and trial not in state['trials'],'Inspect the active or prior trial first')
    mandate=deepcopy(ledger.mandate(state));gate_ref=mandate['historical_early_admission_ref']
    gate=read_reference(gate_ref);require(gate['status']=='passed','Early funded interface not admitted')
    workload=read_reference(gate['workload_ref']);cohorts=workload['cohorts']
    ids=[r['definition_id'] for r in workload['records']]
    require(set(ids)==set(gate['ready_definition_ids']) and len(ids)==130,'Early selection changed')
    implementations=gate['execution_implementation_refs'];repair={};reuse=None
    if repair_ref:
        evidence=read_reference(file_ref(repair_ref))
        require(evidence['status']=='passed' and evidence.get('cash_fills_daily_returns_exact',evidence['changed_economic_tables']==0),'Funded repair not verified')
        prior=state['trials'][evidence['failed_trial']]
        require(prior['status']=='blocked' and prior['outcome']['status']=='infrastructure_failure','Repair is not an infrastructure failure')
        old=read_reference(evidence.get('baseline_contract_ref',prior['legacy_retest_ref']))
        require(read_reference(prior['legacy_retest_ref'])['execution_admission_ref']==gate_ref,'Repair changed source admission')
        require(old['execution_admission_ref']==gate_ref and old['implementation_refs']==implementations,'Repair source or prior implementation changed')
        current=[]
        for reference in implementations:
            actual=file_ref(reference['path'])
            if actual!=reference:
                name=Path(reference['path']).name
                require(name in ['trend_family_cash.py','trend_history_early_batch.py','trend_history_early_portfolios.py'],'Unexpected repair dependency change',file=name)
                require(evidence['prior_code_refs'][name]['sha256']==reference['sha256'] and evidence['current_code_refs'][name]==actual,'Repair code proof differs')
            current.append(actual)
        implementations=current
        repair=dict(repair_of=evidence['failed_trial'],repair_reason=evidence['reason'],repair_refs=[file_ref(repair_ref),prior['legacy_retest_ref']])
        reuse=dict(prior_contract_ref=evidence.get('baseline_contract_ref',prior['legacy_retest_ref']),prior_computation_identity=canonical_hash(old['implementation_refs']),repair_ref=file_ref(repair_ref),
            scope='Reuse only source-identical native/hold sleeves and static aggregation; dynamic family portfolios execute the repaired serializer.')
        reuse['additional_static_computation_identities']=[]
        for reference in evidence.get('static_reuse_contract_refs',[]):
            previous=read_reference(reference)
            require(all(previous[k]==old[k] for k in ['workload_ref','execution_admission_ref','cohorts','initial_cash']), 'Static reuse source or scope changed')
            reuse['additional_static_computation_identities'].append(canonical_hash(previous['implementation_refs']))
    for reference in implementations:verify_ref(reference,ROOT)
    contract=dict(selection_ref=workload['selection_ref'],definition_ids=ids,cohorts=cohorts,
        execution_admission_ref=gate_ref,implementation_refs=implementations,initial_cash=100000.,
        workload_ref=gate['workload_ref'],common_comparison_ref=mandate['historical_common_comparison_ref'],
        formula_changes=False,sample_status='post_selection_historical',independent_mechanisms_added=0,deployment_allowed=False,
        variants=['normal','cost','delay'],judgment_criteria=mandate['criteria'],statistics=mandate['statistics'],
        source_scope=gate['ready_definition_cohorts'],source_blocked=gate['blocked_definition_cohorts'],
        comparison_policy='Actual deployed Base, cash and equal-CNY buy-and-hold once per original-pool symbol. Mixtures also retain a same-family-funding hold control. Each dynamic mixture also compares with the same original native sleeves held at fixed initial fractions.',
        funding_policy=workload['aggregation'],initialization=workload['initialization'],
        original_evidence_boundary='Historical per-strategy code hashes were not retained. Old pooled averages and native final liquidation differ from funded independent CNY books; descriptive old/new differences cannot isolate a pure capital effect.',
        blocked_policy='Record source-semantic blocks per original definition/cohort/path with N/A metrics; preserve all other windows and controls. No zero-return surrogate.',
        alias_policy=workload['equality_policy'],serialization_repair_reuse=reuse)
    path=OUT/(trial+'-contract.json');require(not path.exists(),'Frozen early contract already exists');write_json(path,contract)
    response=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following',
        '--query','early funded capital','--limit','5'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    search=OUT/(trial+'-history.json');write_json(search,json.loads(response.stdout));direction='trend-original-early-funded-portfolios'
    new_direction=not repair or state['directions'].get(direction,{}).get('status')!='active'
    if repair and new_direction:direction+='-'+trial
    if new_direction:
      ledger.direction(dict(direction_id=direction,mechanism='Original native early strategies with independently funded original-pool sleeves',
        difference='No new mechanism. Restore actual CLI effective parameters and original allocation formulas; replace pooled percentage averages with funded CNY cash/share execution at100000 total.',
        scope=dict(assets=mandate['constraints']['assets'],holding_sessions=1,max_gross=1.,tushare_points=8000),
        data_status='available',first_falsifier='Any source, funded sizing, native lifecycle or aggregation error blocks the affected execution; poor numerical outcomes remain completed failures.',
        priority_reason='Complete the same frozen678-definition historical capital task, including these130 early definitions.',
        memory_query='early funded capital',memory_application='Retain original low-capital frictions, control failures, old pooled-average boundary and missing original source-code hashes.',
        history_refs=[file_ref(search),file_ref(path),gate_ref,workload['selection_ref']],
        reopening=dict(reason='A separate nonoverlapping original-definition subset now has a registered native funded interface.',evidence_refs=[gate_ref,file_ref(path)])))
    ledger.decide(dict(mode='focused',direction_id=direction,reason='Execute the original early definitions after funded interface admission.',
        next_action='Complete130 definitions and matched controls across17 cohorts/three paths, preserving every explicit source block.'))
    control=dict(entrypoint=file_ref(__file__),function='control_manifest',config=dict(workload_ref=gate['workload_ref']),dependencies=implementations)
    card=dict(history_refs=[file_ref(search),file_ref(path),gate_ref],history_application=contract['original_evidence_boundary'],
        mechanism_difference='None. Restore original strategy code interface and formula with fixed100000-CNY total funding.',
        data_availability=dict(status='passed_execution_coverage_with_explicit_cohort_blocks',admission_ref=gate_ref),
        matched_controls=dict(manifest_provider=control,deployed_base=contract['common_comparison_ref']),
        observations=dict(definition_ids=ids,cohorts=cohorts,sample_status='post_selection_historical'),
        active_risk_assumptions=contract['funding_policy'],effect_threshold=mandate['criteria']['min_annual_return_gap'],
        power_method='Same fixed descriptive block bootstrap. Overlapping already-viewed samples are not independent prospective evidence.',
        falsifier='Audit/source failures remain distinct from economic misses. Original risk/return/control thresholds are unchanged.',
        stop_condition='Complete all registered definitions/scopes and controls once, then review every outcome without winner-dependent continuation.')
    ledger.plan(dict(trial_id=trial,direction_id=direction,kind='diagnostic',stage='legacy_capital_validation',**repair,
        legacy_retest_ref=file_ref(path),diagnostic_code_ref=file_ref(__file__),selection_card=card,
        controls=dict(frozen_legacy_controls=control),window=dict(start='2020-08-13',end='2026-09-08'),
        diagnostic_question='How do all130 frozen early definitions and their original pool/allocation controls behave as actual100000-CNY independently initialized accounts?',
        data_refs=[file_ref(path),gate_ref,workload['selection_ref'],contract['common_comparison_ref'],*implementations],
        resources=dict(seconds=seconds,data_calls=0,storage_bytes=4294967296 if repair else 17179869184),
        expected='Small funded sleeves can remain cash or suffer minimum-fee/round-lot drag; exact aggregation can differ materially from old pooled averages.',
        falsifier='Any fixed return/risk/control gate miss remains visible; unknown source meaning or incoherent accounting produces no candidate return.',
        memory_application='No new parameter, independent mechanism, sample, future confirmation or deployment authority. Preserve all old metrics and current source restrictions.'))
    return contract,file_ref(path),gate,workload


def verify_package(result,key,*,full=True):
    path=verify_ref(result['package_ref'],ROOT)
    with zipfile.ZipFile(path) as archive:
        manifest=json.loads(archive.read('manifest.json'))
        require(canonical_hash(manifest['identity'])==key,'Package computation identity differs')
        require(set(archive.namelist())==set(manifest['files'])|{'manifest.json','summary.json'},'Package inventory differs')
        require(len(archive.namelist())==len(set(archive.namelist())),'Duplicate ZIP entry')
        require(len(manifest['accounts'])==result['summary']['accounts'],'Package account count differs')
        if full:
            for name,digest in manifest['files'].items():require(sha256(archive.read(name)).hexdigest()==digest,'Persisted book bytes changed')
    return path


def curves(result):
    with zipfile.ZipFile(verify_ref(result['package_ref'],ROOT)) as archive:
        data={}
        for row in result['summary']['cohorts']:
            if not row['variants']:continue
            values=pd.DataFrame()
            for variant in ['normal','cost','delay']:
                tables,_=load_book(archive,row['cohort']['window_id'],variant)
                values[variant]=tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
            data[row['cohort']['window_id']]=values
        return data


def evaluate(contract,workload,portfolios,root):
    common=frozen_references(contract['cohorts'],contract['common_comparison_ref'])
    selected={r['definition_id']:r for r in read_reference(workload['selection_ref'])['definitions']}
    criteria=contract['judgment_criteria'];rows=[]
    for record in workload['records']:
        did=record['definition_id'];candidate=portfolios[did+':candidate'];value=curves(candidate)
        controls={'buy_hold':curves(portfolios[did+':buy_hold'])}
        if len(record['components'])>1:controls['funding_matched_hold']=curves(portfolios[did+':funding_matched_hold'])
        if record['allocation_policy']:controls['static_allocation']=curves(portfolios[did+':static_allocation'])
        summaries={r['cohort']['window_id']:r for r in candidate['summary']['cohorts']};cohort_results=[]
        for cohort in contract['cohorts']:
            cid=cohort['window_id']
            if cid not in value:
                cohort_results.append(dict(cohort=cohort,execution_status='blocked_source_semantics',
                    reasons=summaries[cid]['reasons'],comparisons=None,numeric_checks=None,normal_four_pass=None,
                    stress_and_available_controls_pass=None,replacement_eligible=False))
                continue
            available={**common[cid]['values'],**{name:series[cid] for name,series in controls.items()}}
            pairs={name:{v:paired_metrics(value[cid][v],series[v]) for v in ['normal','cost','delay']} for name,series in available.items()}
            checks={}
            for variant,pair in pairs['deployed'].items():
                checks[variant+':return']=pair['annual_return_gap']>=(criteria['min_annual_return_gap'] if variant=='normal' else criteria['min_stress_return_gap'])
                checks[variant+':volatility']=pair['volatility_increment']<=criteria['max_volatility_increment']
                checks[variant+':drawdown']=pair['drawdown_increment']<=criteria['max_drawdown_increment']
                if variant=='normal':
                    a,b=pair['candidate']['sharpe'],pair['control']['sharpe']
                    checks['normal:sharpe']=a is not None and b is not None and a-b>=criteria['min_sharpe_gap']
            for name in ['control:cash',*controls]:checks[name]=all(p['annual_return_gap']>0 for p in pairs[name].values())
            evidence=block_evidence(value[cid]['normal']-available['deployed']['normal'],block=contract['statistics']['block_sessions'],
                draws=contract['statistics']['bootstrap_draws'],seed=731)
            cohort_results.append(dict(cohort=cohort,execution_status='completed_and_audited',comparisons=pairs,numeric_checks=checks,
                normal_four_pass=all(v for k,v in checks.items() if k.startswith('normal:')),
                stress_and_available_controls_pass=all(checks.values()),inference=evidence,replacement_eligible=False,
                account_summary=summaries[cid]))
        original=selected[did]
        row=dict(definition_id=did,initial_cash=100000.,execution_status=candidate['summary']['status'],cohorts=cohort_results,
            completed_cohorts=sum(c['execution_status']=='completed_and_audited' for c in cohort_results),
            blocked_cohorts=sum(c['execution_status']!='completed_and_audited' for c in cohort_results),
            normal_four_pass_count=sum(c['normal_four_pass'] is True for c in cohort_results),
            stress_and_available_controls_pass_count=sum(c['stress_and_available_controls_pass'] is True for c in cohort_results),
            package_ref=candidate['package_ref'],controls={name:portfolios[did+':'+name]['package_ref'] for name in controls},
            original_metrics=original['original_metrics'],original_refs=original['original_refs'],
            old_new_difference_boundary=contract['original_evidence_boundary'],formal_eligible=False)
        write_json(root/'definitions'/(did+'.json'),row);rows.append(row)
    write_json(root/'comparison-reference-manifests.json',{k:dict(refs=v['refs'],bundle=v['bundle']) for k,v in common.items()})
    write_json(root/'definition-results.json',rows)
    return rows


def execute(ledger,contract,contract_ref,gate,workload,trial,seconds,workers):
    lease=ledger.claim(trial,owner='trend-continuous',lease_seconds=3600);token=lease['token'];root=OUT/trial/token
    root.mkdir(parents=True);started=time.perf_counter();last_beat=started;written=0;active=[];finished_results={}
    runtime=read_reference(workload['runtime_ref']);reuse_receipts=[]
    common_request=dict(trial_id=trial,token=token,contract_ref=contract_ref,cohorts=contract['cohorts'],workload_ref=contract['workload_ref'],
        dates=runtime['dates'],events_ref=workload['events_ref'],core_runtime_hash=canonical_hash(runtime_identity()),
        native_code_identity=canonical_hash(workload['code_refs']),computation_identity=canonical_hash(contract['implementation_refs']))
    sources={s['symbol']:s for s in workload['sources']}

    def run(jobs,phase):
        nonlocal last_beat,written
        pending=list(jobs);result={};total=len(jobs)
        while pending or active:
            require(time.perf_counter()-started<seconds-180,'Early batch exhausted declared runtime')
            while pending and len(active)<workers:
                label,request,identity,worker=pending.pop(0);key=canonical_hash(identity)
                path=OUT/'packages'/(key+'.result.json')
                reuse=contract.get('serialization_repair_reuse')
                if reuse and request.get('portfolio_role')!='dynamic_native' and not path.exists():
                    cached=None
                    prior_versions=[reuse['prior_computation_identity']]
                    if request.get('portfolio_role'):prior_versions+=reuse.get('additional_static_computation_identities',[])
                    for version in prior_versions:
                        old_identity=deepcopy(identity);old_identity['computation_identity']=version
                        old_key=canonical_hash(old_identity);old_path=OUT/'packages'/(old_key+'.result.json')
                        if old_path.exists() and read_json(old_path).get('archived_package_ref'):
                            cached=(read_json(old_path),old_key);break
                    if cached:
                        value,old_key=cached;verify_package(value,old_key,full=False)
                        # Reuse binds the original audited package; it never relabels its identity.
                        require(value.get('archived_package_ref') and value['archived_package_ref']['sha256']==value['package_ref']['sha256'],'Reuse requires an archived original package')
                        # The full local ZIP hash equals the already audited NAS object.
                        # Representative NAS bytes are restored and reaudited at review.
                        require(Path(value['archived_package_ref']['path']).is_file(),'Reused NAS package unavailable')
                        result[label]=value;finished_results[label]=value
                        reuse_receipts.append(dict(label=label,original_identity_sha256=old_key,new_request_identity_sha256=key,package_ref=value['package_ref'],repair_ref=reuse['repair_ref']))
                        if time.perf_counter()-last_beat>30:
                            central_operation(lambda:ledger.heartbeat(token,lease_seconds=3600));last_beat=time.perf_counter()
                        continue
                if path.exists():
                    value=read_json(path);verify_package(value,key);result[label]=value;finished_results[label]=value
                    continue
                request.update(package_path=str(OUT/'packages'/(key+'.zip')),result_path=str(path))
                request_path=root/'requests'/(key+'.json');write_json(request_path,request)
                log_path=root/'logs'/(key+'.log');log_path.parent.mkdir(parents=True,exist_ok=True);log=log_path.open('w',encoding='utf-8')
                process=subprocess.Popen([NATIVE,'-B',str(ROOT/'tools'/worker),'--request',str(request_path)],cwd=ROOT,
                    stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                active.append((label,key,process,log,path,log_path))
            finished=[job for job in active if job[2].poll() is not None]
            for job in finished:
                active.remove(job);label,key,process,log,path,log_path=job;log.close()
                require(process.returncode==0,'Funded worker failed',identity=label,log=str(log_path))
                value=read_json(path);package=verify_package(value,key)
                obj=ledger.store.stage_object(package);obj['sources']=['quant-research:trend-history-capital-v1/packages/'+key+'.zip']
                central_operation(lambda:ledger.store.register_objects([obj]))
                value['archived_package_ref']=dict(path=str(ledger.store.resolve(obj['sha256'])),sha256=obj['sha256'],uri=obj['uri'])
                write_json(path,value);result[label]=value;finished_results[label]=value;written+=package.stat().st_size
                write_json(root/'progress.json',dict(phase=phase,completed_phase=len(result),total_phase=total,
                    completed_packages=len(finished_results),completed_accounts=sum(v['summary']['accounts'] for v in finished_results.values()),
                    elapsed_seconds=time.perf_counter()-started,new_package_bytes=written))
                print(f'Funded {phase}: {len(result)}/{total}; {label}',flush=True)
            if time.perf_counter()-last_beat>30:
                central_operation(lambda:ledger.heartbeat(token,lease_seconds=3600));last_beat=time.perf_counter()
            if not finished:time.sleep(2)
        return result

    try:
        write_json(root/'dispatch.json',dict(contract_ref=contract_ref,common_request=common_request,counts=workload['counts'],workers=workers))
        jobs=[]
        for kind,field in [('native','unique_native_sleeves'),('hold','unique_buy_hold_sleeves')]:
            for spec in workload[field]:
                request=dict(common_request,kind=kind,specification=spec)
                jobs.append((kind+':'+spec['sleeve_key'],request,package_identity(request,sources[spec['symbol']],contract['cohorts']),'trend_history_early_worker.py'))
        sleeves=run(jobs,'sleeves');write_json(root/'sleeve-package-index.json',sleeves)
        jobs=[]
        for record in workload['records']:
            did=record['definition_id'];roles=[('candidate','dynamic_native' if record['allocation_policy'] else 'static_native'),('buy_hold','buy_hold')]
            if len(record['components'])>1:roles.append(('funding_matched_hold','funding_matched_hold'))
            if record['allocation_policy']:roles.append(('static_allocation','static_allocation_control'))
            for label,role in roles:
                request=dict(common_request,record=record,portfolio_role=role)
                if role!='dynamic_native':
                    kind='hold' if role in ['buy_hold','funding_matched_hold'] else 'native'
                    request['children']={child_key(m,role):sleeves[kind+':'+child_key(m,role)]['package_ref'] for m in funded_mappings(record,role)}
                jobs.append((did+':'+label,request,portfolio_identity(request,gate),'trend_history_early_portfolios.py'))
        portfolios=run(jobs,'portfolios');write_json(root/'portfolio-package-index.json',portfolios)
        write_json(root/'serialization-repair-reuse.json',dict(records=reuse_receipts,reused_packages=len(reuse_receipts)))
        # The comparisons can take longer than a worker heartbeat interval.
        central_operation(lambda:ledger.heartbeat(token,lease_seconds=3600))
        rows=evaluate(contract,workload,portfolios,root)
        for reference in contract['implementation_refs']:verify_ref(reference,ROOT)
        require(common_request['core_runtime_hash']==canonical_hash(runtime_identity()),'Frozen runtime changed')
        finding=dict(status='inconclusive',execution_status='completed_with_explicit_source_blocks',definitions=len(rows),
            completed_definition_cohorts=sum(r['completed_cohorts'] for r in rows),blocked_definition_cohorts=sum(r['blocked_cohorts'] for r in rows),
            candidate_accounts=sum(r['completed_cohorts'] for r in rows)*3,source_blocked_candidate_accounts=sum(r['blocked_cohorts'] for r in rows)*3,
            sleeve_packages=len(sleeves),sleeve_accounts=sum(v['summary']['accounts'] for v in sleeves.values()),
            portfolio_packages=len(portfolios),portfolio_accounts=sum(v['summary']['accounts'] for v in portfolios.values()),formal_eligible=0,
            results_ref=file_ref(root/'definition-results.json'),sleeve_index_ref=file_ref(root/'sleeve-package-index.json'),
            portfolio_index_ref=file_ref(root/'portfolio-package-index.json'),scope='All130 original early definitions,17 cohorts,three paths; source blocks are N/A rather than economic failures.')
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        ledger.finish(token,outcome=dict(finding=finding,evidence_refs=[bundle]),
            usage=dict(seconds=time.perf_counter()-started,data_calls=0,storage_bytes=written+sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(pending=True,observed='All130 original early funded portfolios and matched controls evaluated or explicitly source-blocked by cohort.',
                explanation='Independent native funded sleeves are summed in CNY; seven dynamic mixtures execute actual cash transfers and unitized component states.',
                next_action='Review all early results, restore representative child/portfolio packages from NAS, then continue the remaining selected definitions.',
                memory_application='Preserve original code/vintage gaps, old pooled-average metrics and current flow-source restrictions. No retuning or formal promotion.'))
        write_json(OUT/'early-batch-latest.json',dict(root=str(root),bundle=bundle,finding=finding,contract_ref=contract_ref))
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        for _,_,process,log,_,_ in active:
            if process.poll() is None:process.kill();process.wait()
            log.close()
        write_json(root/'failure.json',dict(type=type(exc).__name__,reason=str(exc),completed_packages=list(finished_results)))
        ledger.store.freeze_tree(root);state=ledger.status()['state']
        if state['lease'] and state['lease']['token']==token:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--trial',required=True)
    parser.add_argument('--seconds',type=float,default=43200.);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--repair-ref');args=parser.parse_args()
    assert 1<=args.workers<=8
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    contract,reference,gate,workload=register(ledger,args.trial,args.seconds,args.repair_ref)
    execute(ledger,contract,reference,gate,workload,args.trial,args.seconds,args.workers)


if __name__=='__main__':main()
