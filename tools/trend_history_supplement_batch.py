"""Execute recent policies or additional controls with the admitted ETF worker."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zipfile

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import paired_metrics, block_evidence
from trend_history_inventory import ref
from trend_history_batch import FILES, verify_package, returns_from_package, frozen_references
from trend_history_worker import central_operation

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'


def control_manifest(request):
    gate = read_json(verify_ref(request['config']['gate_ref'], ROOT))
    return [r for r in read_json(verify_ref(gate['policy_manifest_ref'], ROOT))['records'] if r['role'] == 'control']


def register(ledger, kind, trial, seconds):
    require(kind == 'recent', 'Optional control supplement excluded by the converged execution scope')
    state = ledger.status()['state']
    require(state['lease'] is None and trial not in state['trials'], 'Inspect active or previous execution')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'Prior review pending')
    mandate = ledger.mandate(state)
    gate_ref = read_json(OUT/'remaining-admission-latest.json')['gates'][kind]
    gate = read_json(verify_ref(gate_ref, ROOT))
    require(gate['status'] == 'passed', 'Remaining target scopes not admitted')
    selection = read_json(verify_ref(gate['selection_ref'], ROOT))
    cohorts = [c for c in selection['cohorts'] if c['window_id'] in gate['ready_cohorts']]
    records = read_json(verify_ref(gate['policy_manifest_ref'], ROOT))['records']
    implementations = [ref(ROOT/'tools'/name) for name in FILES] + [ref(__file__)]
    contract = dict(selection_ref=gate['selection_ref'], definition_ids=gate['ready_definition_ids'], cohorts=cohorts,
        execution_admission_ref=gate_ref, implementation_refs=implementations, initial_cash=100000.,
        runtime_ref=gate['runtime_ref'], common_comparison_ref=mandate['historical_common_comparison_ref'],
        judgment_criteria=mandate['criteria'], statistics=mandate['statistics'], variants=['normal', 'cost', 'delay'],
        formula_changes=False, independent_mechanisms_added=0, deployment_allowed=False, sample_status='post_selection_historical',
        account_scope='controls_only' if kind == 'controls' else 'recent_candidates_and_controls',
        control_manifest_ref=gate['policy_manifest_ref'], workload_ref=gate['workload_ref'],
        scope_convergence_ref=gate['scope_convergence_ref'], prepared_optional_controls_executed=False,
        comparison_policy='Actual deployed Base, cash and same-gross equal-weight control in the same independently initialized recent cohort. Additional prepared mechanism controls remain unexecuted under the explicit scope-convergence decision.',
        boundary='Original source vintages, next-day availability masks, calibration exposure and old failures remain. All473 completed old definitions already miss the all-window mandatory gate. Extra mechanism controls cannot rescue that miss and remain unverified; no mechanism superiority or formal eligibility is inferred. Candidate coverage, capital, formulas and fixed gates are unchanged.')
    if kind == 'controls':
        parent = read_json(OUT/'batch-corrected-latest.json')
        parent_trial = Path(parent['root']).parent.name
        require(state['trials'][parent_trial]['status'] == 'completed', 'Control parent is incomplete')
        contract['control_supplement_of'] = dict(trial_id=parent_trial, results_ref=parent['finding']['results_ref'])
        require(all(r['role'] == 'control' for r in records), 'Supplement contains a candidate execution')
    path = OUT/(trial+'-contract.json'); require(not path.exists(), 'Contract exists'); write_json(path, contract)
    history = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane',
        'trend_following', '--query', 'historical '+kind+' funded accounts', '--limit', '4'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    history_path = OUT/(trial+'-history.json'); write_json(history_path, json.loads(history.stdout))
    direction = 'trend-history-'+kind+'-funded-completion'
    ledger.direction(dict(direction_id=direction, mechanism='Complete the selected original '+kind+' funded comparison scopes',
        difference='No new strategy or formula. Extend the frozen account coverage after explicit source reuse admission.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='available', first_falsifier='Any audit/source mismatch blocks execution; economic misses remain results.',
        priority_reason='Complete the existing678-definition task with applicable controls and two recent cohorts.',
        memory_query='historical '+kind+' funded accounts', memory_application=contract['boundary'],
        history_refs=[ref(history_path), ref(path), gate_ref],
        reopening=dict(reason='Previously unexecuted selected account scopes now have source and target admission.', evidence_refs=[gate_ref, ref(path)])))
    ledger.decide(dict(mode='focused', direction_id=direction, reason='Execute the admitted remaining account scopes.',
        next_action='Complete the frozen scopes once, retain every numerical and source failure, and review all outcomes.'))
    provider = dict(entrypoint=ref(__file__), function='control_manifest', config=dict(gate_ref=gate_ref), dependencies=implementations)
    card = dict(history_refs=[ref(history_path), ref(path), gate_ref], history_application=contract['boundary'],
        mechanism_difference='None; original selected definitions and controls, fixed capital and costs.',
        data_availability=dict(status='passed_execution_coverage', admission_ref=gate_ref),
        matched_controls=dict(manifest_provider=provider, deployed_base=contract['common_comparison_ref']),
        observations=dict(definition_ids=contract['definition_ids'], cohorts=cohorts, sample_status='post_selection_historical'),
        active_risk_assumptions=contract['comparison_policy'], effect_threshold=mandate['criteria']['min_annual_return_gap'],
        power_method='Fixed descriptive block bootstrap on already viewed overlapping cohorts.',
        falsifier='Fixed return/risk failures remain; audit/source failures produce no economic judgment.',
        stop_condition='Complete the registered scopes once without tuning, selection or deployment changes.')
    ledger.plan(dict(trial_id=trial, direction_id=direction, kind='diagnostic', stage='legacy_capital_validation',
        legacy_retest_ref=ref(path), diagnostic_code_ref=ref(__file__), selection_card=card,
        controls=dict(frozen_legacy_controls=provider), window=dict(start='2020-08-13', end='2026-09-08'),
        data_refs=[ref(path), gate_ref, contract['selection_ref'], contract['common_comparison_ref'], *implementations],
        diagnostic_question='What are the actual100000-CNY outcomes of the unexecuted selected '+kind+' account scopes?',
        resources=dict(seconds=seconds, data_calls=0, storage_bytes=34359738368 if kind == 'controls' else 4294967296),
        expected='Costs, cash and original mechanism comparisons may preserve old failures.',
        falsifier='Every fixed criterion miss is retained; source/audit failures are N/A.', memory_application=contract['boundary']))
    return contract, ref(path), records


def read_package(reference):
    path = verify_ref(reference, ROOT)
    with zipfile.ZipFile(path) as archive:
        summary = json.loads(archive.read('summary.json'))
    return dict(package_ref=reference, summary=summary)


def evaluate(contract, records, results, root):
    baseline = frozen_references(contract['cohorts'], contract['common_comparison_ref'])
    curves = {key: returns_from_package(value) for key, value in results.items()}
    criteria = contract['judgment_criteria']; output = []
    candidates = {r['definition_id']: r for r in records if r['role'] == 'candidate'}
    old = {}
    if contract['account_scope'] == 'controls_only':
        old = {r['definition_id']: r for r in read_json(verify_ref(contract['control_supplement_of']['results_ref'], ROOT))}
    for did in contract['definition_ids']:
        if did in candidates:
            candidate_result = results[candidates[did]['policy_hash']]
            candidate_curves = curves[candidates[did]['policy_hash']]
        else:
            candidate_result = read_package(old[did]['package_ref'])
            candidate_curves = returns_from_package(candidate_result)
        matched = [r for r in records if r['role'] == 'control' and r['parent'] == did]
        evaluations = []
        for cohort in contract['cohorts']:
            cid = cohort['window_id']; candidate = candidate_curves[cid]
            controls = {**baseline[cid]['values'], **{r['definition_id']: curves[r['policy_hash']][cid] for r in matched}}
            comparisons = {name: {v: paired_metrics(candidate[v], data[v]) for v in contract['variants']}
                           for name, data in controls.items()}
            checks = {}
            for variant, pair in comparisons['deployed'].items():
                checks[variant+':return'] = pair['annual_return_gap'] >= criteria['min_annual_return_gap' if variant == 'normal' else 'min_stress_return_gap']
                checks[variant+':volatility'] = pair['volatility_increment'] <= criteria['max_volatility_increment']
                checks[variant+':drawdown'] = pair['drawdown_increment'] <= criteria['max_drawdown_increment']
                if variant == 'normal':
                    a, b = pair['candidate']['sharpe'], pair['control']['sharpe']
                    checks['normal:sharpe'] = a is not None and b is not None and a-b >= criteria['min_sharpe_gap']
            control_gaps = {r['definition_id']: all(p['annual_return_gap'] > 0 for p in comparisons[r['definition_id']].values()) for r in matched}
            evaluations.append(dict(cohort=cohort, execution_status='completed_and_audited', comparisons=comparisons,
                numeric_checks=checks, normal_four_pass=all(v for k,v in checks.items() if k.startswith('normal:')),
                all_paths_four_criteria_pass=all(checks.values()), all_available_controls_positive=all(control_gaps.values()),
                controls_positive_gaps=control_gaps, control_gap_judgment='Descriptive strict positive annual return gaps on all three paths; original mechanism decisions remain preserved.',
                inference=block_evidence(candidate.normal-controls['deployed'].normal, block=contract['statistics']['block_sessions'],
                    draws=contract['statistics']['bootstrap_draws'], seed=731), replacement_eligible=False))
        output.append(dict(definition_id=did, initial_cash=100000., execution_status='completed_and_audited',
            cohorts=evaluations, package_ref=candidate_result['package_ref'],
            candidate_account_reused=did in old, control_packages={r['definition_id']:results[r['policy_hash']]['archived_package_ref'] for r in matched},
            formal_eligible=False, boundary=contract['boundary']))
    write_json(root/'definition-results.json', output)
    return output


def main(kind, trial, seconds, workers):
    require(1 <= workers <= 16, 'Worker bound exceeded')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    contract, contract_ref, records = register(ledger, kind, trial, seconds)
    lease = ledger.claim(trial, owner='trend-continuous', lease_seconds=3600)
    root = OUT/trial/lease['token']; root.mkdir(parents=True)
    runtime = read_json(verify_ref(contract['runtime_ref'], ROOT)); runtime_hash = canonical_hash(runtime_identity())
    computation = {name:file_hash(ROOT/'tools'/name) for name in FILES}
    sources = {k:v['sha256'] for k,v in runtime['sources'].items()}
    unique = {r['policy_hash']:r for r in reversed(records)}
    pending, active, results = list(unique.values()), [], {}
    started = last_beat = time.perf_counter(); written = 0
    write_json(root/'dispatch.json', dict(contract_ref=contract_ref, workers=workers, unique_policies=len(unique),
        runtime_identity=runtime_identity(), computation_files=computation))
    try:
        while pending or active:
            require(time.perf_counter()-started < seconds-120, 'Registered runtime exhausted')
            while pending and len(active) < workers:
                record = pending.pop(0)
                identity = dict(policy_hash=record['policy_hash'], cohorts=contract['cohorts'], sources=sources,
                    computation_files=dict(runtime=runtime_hash, **computation), initial_cash=100000., variants=contract['variants'])
                key = canonical_hash(identity); result_path = OUT/'packages'/(key+'.result.json')
                if result_path.exists():
                    value = read_json(result_path); verify_package(value)
                    require(value['summary']['identity'] == identity and value.get('archived_package_ref'), 'Reuse identity/archive differs')
                    results[record['policy_hash']] = value; continue
                request = dict(trial_id=trial, token=lease['token'], contract_ref=contract_ref, runtime_ref=contract['runtime_ref'],
                    runtime_hash=runtime_hash, computation_files=computation, record=record, cohorts=contract['cohorts'], package_key=key,
                    work_root=str(OUT/'_work'/key), package_path=str(OUT/'packages'/(key+'.zip')), result_path=str(result_path))
                path = root/'requests'/(key+'.json'); write_json(path, request)
                log_path = root/'logs'/(key+'.log'); log_path.parent.mkdir(parents=True, exist_ok=True)
                log = log_path.open('w', encoding='utf-8')
                process = subprocess.Popen([sys.executable, '-B', str(ROOT/'tools/trend_history_worker.py'), '--request', str(path)],
                    cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                active.append((record, process, log, result_path, log_path))
            finished = [job for job in active if job[1].poll() is not None]
            for job in finished:
                active.remove(job); record, process, log, path, log_path = job; log.close()
                require(process.returncode == 0, 'Funded worker failed', item=record['definition_id'], log=str(log_path))
                value = read_json(path); verify_package(value)
                obj = ledger.store.stage_object(verify_ref(value['package_ref'], ROOT))
                obj['sources'] = ['quant-research:trend-history-capital-v1/packages/'+value['summary']['package_key']+'.zip']
                central_operation(lambda:ledger.store.register_objects([obj]))
                value['archived_package_ref'] = dict(path=str(ledger.store.resolve(obj['sha256'])), sha256=obj['sha256'], uri=obj['uri'])
                write_json(path, value); results[record['policy_hash']] = value
                written += value['work_bytes'] + Path(value['package_ref']['path']).stat().st_size
                write_json(root/'progress.json', dict(completed_unique_policies=len(results), total_unique_policies=len(unique),
                    completed_accounts=len(results)*len(contract['cohorts'])*3, elapsed_seconds=time.perf_counter()-started))
                print(f'{kind}: {len(results)}/{len(unique)} audited policy packages', flush=True)
            if time.perf_counter()-last_beat > 30:
                central_operation(lambda:ledger.heartbeat(lease['token'], lease_seconds=3600)); last_beat = time.perf_counter()
            if not finished: time.sleep(2)
        rows = evaluate(contract, records, results, root)
        write_json(root/'package-index.json', {k:{'package_ref':v['package_ref'], 'archived_package_ref':v['archived_package_ref'],
            'summary':v['summary']} for k,v in results.items()})
        finding = dict(status='inconclusive', execution_status='completed_and_audited', definitions=len(rows),
            unique_accounts=len(results)*len(contract['cohorts'])*3, account_scope=contract['account_scope'],
            results_ref=ref(root/'definition-results.json'), package_index_ref=ref(root/'package-index.json'), formal_eligible=0)
        write_json(root/'summary.json', finding); bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle]),
            usage=dict(seconds=time.perf_counter()-started, data_calls=0,
                storage_bytes=written+sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(pending=True, observed=f'Completed {len(rows)} selected {kind} comparison scopes.',
                explanation=contract['boundary'], next_action='Review complete metrics, attribution, control gaps and NAS samples.',
                memory_application='Preserve every original failure and missing source/control scope; no retuning or promotion.'))
        write_json(OUT/('batch-'+kind+'-latest.json'), dict(root=str(root), contract_ref=contract_ref, finding=finding, bundle=bundle))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        for _, process, log, _, _ in active:
            if process.poll() is None: process.kill(); process.wait()
            log.close()
        write_json(root/'failure.json', dict(type=type(exc).__name__, reason=str(exc)))
        ledger.store.freeze_tree(root)
        current = ledger.status()['state']['lease']
        if current and current['token'] == lease['token']: ledger.fail(lease['token'], kind='implementation', reason=str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--kind', choices=['recent'], required=True)
    parser.add_argument('--trial', required=True); parser.add_argument('--seconds', type=float, required=True)
    parser.add_argument('--workers', type=int, default=16)
    args = parser.parse_args(); main(args.kind, args.trial, args.seconds, args.workers)
