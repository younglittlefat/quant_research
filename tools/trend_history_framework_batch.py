"""Registered T42 funded accounts with original controls and all cohort blocks."""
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

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, runtime_identity, verify_ref
from quant_research.core.evaluation import paired_metrics, block_evidence
from quant_research.core.experiment import canonical_hash
from trend_funded_packages import load_book
from trend_history_batch import frozen_references
from trend_history_inventory import ref
from trend_history_worker import central_operation
from trend_review import attribute

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def control_manifest(request):
    workload = read_json(verify_ref(request['config']['workload_ref'], ROOT))
    return [dict(definition_id=r['definition_id'], role=r['role'], targets_ref=r['targets_ref'])
            for r in workload['records'] if r['role'] != 'candidate']


def register(ledger, trial_id, seconds):
    state = ledger.status()['state']
    require(state['lease'] is None and trial_id not in state['trials'], 'inspect active or previous trial first')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'previous reflection pending')
    mandate = deepcopy(ledger.mandate(state))
    gate_ref = mandate['historical_framework_admission_ref']
    gate = read_json(verify_ref(gate_ref, ROOT))
    require(gate['status'] == 'passed' and gate['framework_funded_interface_status'] == 'passed', 'framework not admitted')
    workload = read_json(verify_ref(gate['workload_ref'], ROOT))
    selection = read_json(verify_ref(workload['selection_ref'], ROOT))
    ids = sorted({r['definition_id'] for r in workload['records']})
    require(len(ids) == 15 and ids == gate['ready_definition_ids'], 'framework selection changed')
    implementations = [*gate['execution_implementation_refs'], ref(__file__), ref(ROOT / 'tools/trend_history_framework_review.py')]
    for reference in implementations:
        verify_ref(reference, ROOT)
    contract = dict(schema='framework_funded_batch_contract.v1', selection_ref=workload['selection_ref'], definition_ids=ids,
        cohorts=selection['cohorts'], execution_admission_ref=gate_ref, implementation_refs=implementations,
        workload_ref=gate['workload_ref'], common_comparison_ref=mandate['historical_common_comparison_ref'], initial_cash=100000.,
        formula_changes=False, sample_status='post_selection_historical', independent_mechanisms_added=0, deployment_allowed=False,
        variants=['normal', 'cost', 'delay'], judgment_criteria=mandate['criteria'], statistics=mandate['statistics'],
        ready_policy_cohorts=gate['ready_policy_cohorts'], blocked_policy_cohorts=gate['blocked_policy_cohorts'],
        comparison_policy='Corrected actual deployed Base and cash plus original no_confirmation and inverse_confirmation accounts. All independently initialized CNY100000, normal/double-slippage/T+2; missing scopes have N/A metrics.',
        boundary=gate['boundary'], old_new_difference_boundary='Original T42 feature/formation targets and decision failures retained. Corrected market sources, fixed capital/cost and independent cohort initialization jointly change old/new numbers; not a pure capital effect or prospective evidence.')
    path = OUT / (trial_id + '-contract.json')
    require(not path.exists(), 'framework contract already exists')
    write_json(path, contract)
    response = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'trend_following',
        '--query', 'T42 funded capital', '--limit', '5'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    search = OUT / (trial_id + '-history.json')
    write_json(search, json.loads(response.stdout))
    direction = 'trend-original-framework-funded-accounts'
    ledger.direction(dict(direction_id=direction, mechanism='Original T42 confirmation definitions with funded execution and original mechanism controls',
        difference='No new mechanism; retest selected original targets and execution policies with the frozen common cash/cost contract.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000), data_status='available',
        first_falsifier='Source, cash/share, execution-clock or archive inconsistency blocks the affected account; economic gate misses remain results.',
        priority_reason='Complete the15 selected framework definitions within the same678-definition task.', memory_query='T42 funded capital',
        memory_application='Retain all15 original close decisions, confirmation-control failures, source clocks and missing-date/feature boundaries.',
        history_refs=[ref(search), ref(path), gate_ref, workload['selection_ref']],
        reopening=dict(reason='Original selected definitions now have a separately registered funded interface and scoped source admission.', evidence_refs=[gate_ref, ref(path)])))
    ledger.decide(dict(mode='focused', direction_id=direction, reason='Execute the original framework subset after funded source admission.',
        next_action='Complete all15 definitions and original controls once in admitted scopes, retaining every blocked cohort/path.'))
    control = dict(entrypoint=ref(__file__), function='control_manifest', config=dict(workload_ref=gate['workload_ref']), dependencies=implementations)
    card = dict(history_refs=[ref(search), ref(path), gate_ref], history_application=contract['old_new_difference_boundary'],
        mechanism_difference='None; original T42 target and execution policy under fixed100000 cash and common costs.',
        data_availability=dict(status='passed_execution_coverage_with_explicit_cohort_blocks', admission_ref=gate_ref),
        matched_controls=dict(manifest_provider=control, deployed_base=contract['common_comparison_ref']),
        observations=dict(definition_ids=ids, cohorts=contract['cohorts'], sample_status='post_selection_historical'),
        active_risk_assumptions=contract['comparison_policy'], effect_threshold=mandate['criteria']['min_annual_return_gap'],
        power_method='Fixed descriptive block bootstrap; overlapping already-viewed cohorts do not create independent evidence.',
        falsifier='Preserve fixed return, Sharpe, risk and control gates; source/audit failures produce no economic judgment.',
        stop_condition='Complete every registered scope once and review all outcomes without tuning or winner-dependent continuation.')
    ledger.plan(dict(trial_id=trial_id, direction_id=direction, kind='diagnostic', stage='legacy_capital_validation', legacy_retest_ref=ref(path),
        diagnostic_code_ref=ref(__file__), selection_card=card, controls=dict(frozen_legacy_controls=control),
        window=dict(start='2020-08-13', end='2026-09-08'), diagnostic_question='How do all15 original T42 definitions and both mechanism controls behave as actual100000-CNY independent accounts?',
        data_refs=[ref(path), gate_ref, workload['selection_ref'], contract['common_comparison_ref'], *implementations],
        resources=dict(seconds=seconds, data_calls=0, storage_bytes=4294967296),
        expected='Minimum fees, cash constraints and confirmation timing can preserve original control/risk failures.',
        falsifier='Any fixed metric/control miss remains visible; incomplete sources or incoherent accounting block returns.',
        memory_application='No formula, threshold, sample, mechanism or deployment change; all original negative decisions and missing scopes retained.'))
    return contract, ref(path), gate, workload


def verify_package(value, identity):
    path = verify_ref(value['package_ref'], ROOT)
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        require(manifest['identity'] == identity, 'framework package identity differs')
        require(set(archive.namelist()) == set(manifest['files']) | {'manifest.json', 'summary.json'}, 'framework ZIP inventory differs')
        require(len(archive.namelist()) == len(set(archive.namelist())), 'duplicate ZIP entry')
        for name, digest in manifest['files'].items():
            require(sha256(archive.read(name)).hexdigest() == digest, 'framework stored member changed')
        require(len(manifest['accounts']) == value['summary']['accounts'], 'framework account inventory differs')
    return path


def curves(value):
    result, attribution = {}, []
    with zipfile.ZipFile(verify_ref(value['package_ref'], ROOT)) as archive:
        for row in value['summary']['cohorts']:
            cohort = row['cohort']
            data = pd.DataFrame()
            for variant in ['normal', 'cost', 'delay']:
                tables, entry = load_book(archive, cohort['window_id'], variant)
                data[variant] = tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
                attr, pnl = attribute(tables)
                require(attr == entry['audit']['attribution'], 'framework serialized attribution changed')
                yearly = []
                for year in sorted(set(pd.to_datetime(pnl.index).year)):
                    yearly.append(dict(year=int(year), pnl_cny={k:float(v) for k,v in pnl[pd.to_datetime(pnl.index).year == year].sum().items()}))
                attribution.append(dict(window_id=cohort['window_id'], variant=variant, attribution=attr, calendar_year_attribution=yearly,
                    fee_cny=row['variants'][variant]['total_fees_cny'], slippage_cny=row['variants'][variant]['total_slippage_cny']))
            result[cohort['window_id']] = data
    return result, attribution


def evaluate(contract, workload, index, root):
    common = frozen_references(contract['cohorts'], contract['common_comparison_ref'])
    prepared, all_attribution = {}, []
    for label, value in index.items():
        prepared[label], attrs = curves(value)
        all_attribution.extend(dict(policy=label, **r) for r in attrs)
    write_json(root / 'policy-attribution.json', all_attribution)
    criteria, results = contract['judgment_criteria'], []
    for did in contract['definition_ids']:
        record = next(r for r in workload['records'] if r['definition_id'] == did and r['role'] == 'candidate')
        values, rows = prepared[did + '/candidate'], []
        for cohort in contract['cohorts']:
            cid = cohort['window_id']
            if cid not in values:
                rows.append(dict(cohort=cohort, execution_status='blocked_source_or_feature',
                    source_block=next(r for r in record['cohorts'] if r['window_id'] == cid), comparisons=None, numeric_checks=None,
                    normal_four_pass=None, stress_and_available_controls_pass=None, replacement_eligible=False))
                continue
            controls = dict(common[cid]['values'])
            for role in ['no_confirmation', 'inverse_confirmation']:
                require(cid in prepared[did + '/' + role], 'candidate lacks admitted original control')
                controls[role] = prepared[did + '/' + role][cid]
            pairs = {name:{v:paired_metrics(values[cid][v], data[v]) for v in contract['variants']} for name, data in controls.items()}
            checks = {}
            for variant, pair in pairs['deployed'].items():
                checks[variant + ':return'] = pair['annual_return_gap'] >= criteria['min_annual_return_gap' if variant == 'normal' else 'min_stress_return_gap']
                checks[variant + ':volatility'] = pair['volatility_increment'] <= criteria['max_volatility_increment']
                checks[variant + ':drawdown'] = pair['drawdown_increment'] <= criteria['max_drawdown_increment']
                if variant == 'normal':
                    a, b = pair['candidate']['sharpe'], pair['control']['sharpe']
                    checks['normal:sharpe'] = a is not None and b is not None and a - b >= criteria['min_sharpe_gap']
            for role in ['control:cash', 'no_confirmation', 'inverse_confirmation']:
                checks[role] = all(p['annual_return_gap'] > 0 for p in pairs[role].values())
            inference = block_evidence(values[cid]['normal'] - controls['deployed']['normal'],
                block=contract['statistics']['block_sessions'], draws=contract['statistics']['bootstrap_draws'], seed=731)
            rows.append(dict(cohort=cohort, execution_status='completed_and_audited', comparisons=pairs, numeric_checks=checks,
                normal_four_pass=all(v for k,v in checks.items() if k.startswith('normal:')),
                stress_and_available_controls_pass=all(checks.values()), inference=inference, replacement_eligible=False))
        results.append(dict(definition_id=did, initial_cash=100000., cohorts=rows,
            completed_cohorts=sum(r['execution_status'] == 'completed_and_audited' for r in rows),
            blocked_cohorts=sum(r['comparisons'] is None for r in rows), normal_four_pass_count=sum(r['normal_four_pass'] is True for r in rows),
            stress_and_available_controls_pass_count=sum(r['stress_and_available_controls_pass'] is True for r in rows),
            original_decision=record['original_decision'], old_new_difference_boundary=contract['old_new_difference_boundary'],
            packages={role:index[did + '/' + role]['archived_package_ref'] for role in ['candidate', 'no_confirmation', 'inverse_confirmation']},
            formal_eligible=False))
        write_json(root / 'definition-results.json', results)
    return results


def execute(ledger, trial_id, contract, contract_ref, gate, workload, seconds, workers):
    lease = ledger.claim(trial_id, owner='trend-continuous', lease_seconds=3600)
    token, started = lease['token'], time.perf_counter()
    root = OUT / trial_id / token
    root.mkdir(parents=True)
    last_beat, active, index = started, [], {}
    request = dict(trial_id=trial_id, token=token, contract_ref=contract_ref, kind='policy', core_runtime_hash=canonical_hash(runtime_identity()))
    write_json(root / 'dispatch.json', dict(request=request, workers=workers, expected_policy_cohorts=workload['ready_cohort_policies']))
    try:
        pending = list(workload['records'])
        while pending or active:
            require(time.perf_counter() - started < seconds - 240, 'framework declared batch time reached')
            while pending and len(active) < workers:
                specification = pending.pop(0)
                label = specification['definition_id'] + '/' + specification['role']
                cohorts = [c for c in contract['cohorts'] if c['window_id'] in gate['ready_policy_cohorts'][label]]
                require(cohorts, 'framework policy has no admitted cohort')
                key = label.replace('/', '-')
                child = dict(request, specification=specification, cohorts=cohorts,
                    package_path=str(root / 'packages' / (key + '.zip')), result_path=str(root / 'results' / (key + '.json')))
                child_path = root / 'requests' / (key + '.json')
                write_json(child_path, child)
                log_path = root / 'logs' / (key + '.log')
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log = log_path.open('w', encoding='utf-8')
                process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'tools/trend_history_framework_worker.py'), '--request', str(child_path)],
                    cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                active.append((label, process, log, child, log_path))
            finished = [job for job in active if job[1].poll() is not None]
            for job in finished:
                active.remove(job)
                label, process, log, child, log_path = job
                log.close()
                require(process.returncode == 0, 'framework funded worker failed', policy=label, log=str(log_path))
                value = read_json(child['result_path'])
                identity = dict(schema='funded_framework_book.v1', kind='policy', specification=child['specification'],
                    workload_ref=contract['workload_ref'], implementation_refs=contract['implementation_refs'], cohorts=child['cohorts'])
                obj = ledger.store.stage_object(verify_package(value, identity))
                obj['sources'] = ['quant-research:trend-history-capital-v1/framework-batch/' + trial_id + '/' + label + '.zip']
                central_operation(lambda: ledger.store.register_objects([obj]))
                value['archived_package_ref'] = dict(path=str(ledger.store.resolve(obj['sha256'])), sha256=obj['sha256'], uri=obj['uri'])
                index[label] = value
                write_json(root / 'package-index.json', index)
                write_json(root / 'progress.json', dict(completed_policies=len(index), total_policies=45,
                    completed_accounts=sum(v['summary']['accounts'] for v in index.values()), seconds=time.perf_counter() - started))
                print(f'Framework funded policies: {len(index)}/45; {label}', flush=True)
            if time.perf_counter() - last_beat > 30:
                central_operation(lambda: ledger.heartbeat(token, lease_seconds=3600))
                last_beat = time.perf_counter()
            if not finished:
                time.sleep(2)
        central_operation(lambda: ledger.heartbeat(token, lease_seconds=3600))
        rows = evaluate(contract, workload, index, root)
        for reference in contract['implementation_refs']:
            verify_ref(reference, ROOT)
        require(request['core_runtime_hash'] == canonical_hash(runtime_identity()), 'framework frozen runtime changed')
        finding = dict(status='inconclusive', execution_status='completed_with_explicit_source_blocks', definitions=len(rows),
            completed_definition_cohorts=sum(r['completed_cohorts'] for r in rows), blocked_definition_cohorts=sum(r['blocked_cohorts'] for r in rows),
            policy_packages=len(index), policy_accounts=sum(v['summary']['accounts'] for v in index.values()), formal_eligible=0,
            results_ref=ref(root / 'definition-results.json'), package_index_ref=ref(root / 'package-index.json'), attribution_ref=ref(root / 'policy-attribution.json'))
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(token, outcome=dict(finding=finding, evidence_refs=[bundle]),
            usage=dict(seconds=time.perf_counter() - started, data_calls=0, storage_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(pending=True, observed='All15 selected framework definitions and original controls evaluated or explicitly source-blocked by cohort.',
                explanation='Original formation targets and order policy retained with independently initialized cash and actual costs.',
                next_action='Review all framework outcomes, independently restore NAS books and continue remaining selected definitions.',
                memory_application='Preserve original close decisions, feature/missing-date blocks and source-clock limits. No promotion or retuning.'))
        write_json(OUT / 'framework-batch-latest.json', dict(root=str(root), bundle=bundle, finding=finding, contract_ref=contract_ref))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        for _, process, log, _, _ in active:
            if process.poll() is None:
                process.kill()
                process.wait()
            log.close()
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), completed_policies=list(index)))
        ledger.store.freeze_tree(root)
        current = ledger.status()['state']['lease']
        if current and current['token'] == token:
            ledger.fail(token, kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trial', required=True)
    parser.add_argument('--seconds', type=float, default=10800.)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    require(1 <= args.workers <= 8 and 600 <= args.seconds <= 14400, 'framework resource bound invalid')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    contract, contract_ref, gate, workload = register(ledger, args.trial, args.seconds)
    execute(ledger, args.trial, contract, contract_ref, gate, workload, args.seconds, args.workers)
