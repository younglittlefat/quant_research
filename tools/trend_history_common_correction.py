"""Repair the common17-cohort comparison after known source-clock failures."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity, verify_provider
from quant_research.continuity.execution import definitions, prepare, request_for
from quant_research.core.experiment import canonical_hash
from trend_capital_admission import archived_references
from trend_capital_validation import updated_provider, verify_fixed_targets
from trend_cohort_validation import compare, ref
from trend_account import audit
from trend_review import attribute

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
OLD = ROOT / 'artifacts/trend-continuous-v1'
TRIAL = 'TREND-HISTORY-COMMON-CORRECTION-38'
PARENT = 'TREND-CROSSASSET-18'
PREVIOUS = 'TREND-CAPITAL-VALIDATION-22'
DIRECTION = 'trend-corrected-common-cohort-reference-v2'
FILES = ['trend_history_common_correction.py', 'trend_capital_validation.py',
         'trend_cohort_native.py', 'trend_cohort_validation.py', 'trend_native_accounts.py',
         'trend_native_runtime.py', 'trend_account.py', 'trend_provider.py',
         'trend_crossasset_momentum.py', 'trend_review.py']


def register(ledger):
    state = ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'], 'inspect existing common correction before execution')
    mandate = deepcopy(ledger.mandate(state))
    ledger.revise(dict(mandate=mandate, authorization_ref=mandate['requirements_ref'],
        reason='Bind the explicit source-correction validation checks to the same admitted sources, formulas, budgets and historical comparison; no account-engine behavior changes.'))
    state = ledger.status()['state']
    gate_ref = mandate['historical_capital_admission_ref']
    gate = read_json(verify_ref(gate_ref, ROOT))
    require(gate['status'] == 'passed' and gate['native_full_accounts'] == 3 and
            gate['source_transports'] == 94 and gate['independent_audit_ref'], 'corrected native source must pass first')
    previous = state['trials'][PREVIOUS]
    require(previous['status'] == 'completed' and not previous['reflection'].get('pending'), 'original common comparison is unresolved')
    base = mandate['benchmarks']['deployed']
    candidate = updated_provider(previous['candidate'], base)
    controls = {n: updated_provider(p, base) for n, p in previous['controls'].items()}
    windows = read_json(verify_ref(gate['selection_ref'], ROOT))['cohorts']
    require(len(windows) == 17, 'common correction lost a selected cohort')
    references = [ref(ROOT / 'tools' / n) for n in FILES]
    old_latest_ref = ref(ROOT / 'artifacts/trend-capital-v1/cohort-validation-latest.json')
    contract = dict(source_admission_ref=gate_ref, runtime_ref=gate['runtime_ref'],
        windows=windows, initial_cash=100000., initial_positions={}, variants=['normal', 'cost', 'delay'],
        previous_trial=PREVIOUS, original_parent=PARENT, previous_comparison_ref=old_latest_ref,
        source_correction_ref=mandate['historical_source_correction_ref'],
        implementation_refs=references, candidate_policy=candidate, controls=controls,
        formula_changes=False, criteria=mandate['criteria'], statistics=mandate['statistics'],
        purpose='Repair common comparison accounts with corrected known halt/source data; no new economic mechanism or capital scenario.',
        initialization='Each exact original cohort starts with empty holdings and100000CNY. Retain global formation calendar; never slice NAV or inherit positions.',
        judgment='Keep every original numerical criterion, first-vintage and mechanism-control limitation. Compare old/new source results for every cohort and role; no retuning.',
        source_clock='Known opening/full halts block both buys and sells. Signals use actual observed native bars; source-only differences remain documented.',
        sample_status='Previously viewed overlapping historical samples; no independent OOS or deployment qualification.')
    contract_path = OUT / ('common-correction38-' + ref(__file__)['sha256'][:12] + '-contract.json')
    require(not contract_path.exists(), 'common correction contract already frozen')
    write_json(contract_path, contract)
    response = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'trend_following', '--query', 'halt source', '--limit', '4'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    search_path = contract_path.with_name(contract_path.stem + '-history.json')
    write_json(search_path, json.loads(response.stdout))
    old_direction = state['directions'][previous['direction_id']]
    direction = {k: deepcopy(old_direction[k]) for k in ['mechanism', 'difference', 'scope', 'data_status',
        'first_falsifier', 'priority_reason', 'memory_query', 'memory_application']}
    direction.update(direction_id=DIRECTION, parent_mechanism=previous['direction_id'],
        history_refs=[ref(search_path), ref(contract_path), gate_ref],
        reopening=dict(reason='Repair the same common baseline and matched references after documented source-clock invalidation; keep original completion and all charges.',
                       evidence_refs=[ref(contract_path), contract['source_correction_ref'], gate_ref]))
    ledger.direction(direction)
    ledger.decide(dict(mode='focused', direction_id=DIRECTION,
        reason='The corrected source requires fresh empty-start common accounts before historical comparisons.',
        next_action='Rebuild and audit204 common accounts across the exact17 cohorts, preserve source differences, then continue selected historical definitions.'))
    relocations = []
    parent_evidence = archived_references(state['trials'][PARENT]['data_refs'], ledger.store, relocations)
    card = deepcopy(previous['selection_card'])
    card.update(history_refs=[ref(contract_path), gate_ref, contract['source_correction_ref']],
        mechanism_difference='None: repair only the documented source-clock failure of the common comparison.',
        data_availability=dict(status='passed_corrected_execution_admission', admission_ref=gate_ref),
        matched_controls=dict(candidate=candidate, controls=controls, deployed=base),
        observations=dict(windows=windows, sample_status=contract['sample_status']),
        stop_condition='Rebuild all17 frozen cohorts once under the new source; retain every prior and corrected outcome without tuning.')
    for provider in [candidate, *controls.values(), *mandate['benchmarks'].values()]:
        verify_provider(provider, ROOT)
    ledger.plan(dict(trial_id=TRIAL, direction_id=DIRECTION, kind='diagnostic', stage='historical_validation',
        diagnostic_code_ref=ref(__file__), diagnostic_question='Do the corrected common Base and unchanged reference formula yield independently coherent100000-CNY accounts for all17 original cohorts?',
        window=previous['window'], candidate=candidate, controls=controls, experiment=previous['experiment'],
        validation_of=PARENT, parent_plan_hash=state['trials'][PARENT]['plan_hash'],
        validation_windows=[dict(start=w['formation_start'], end=w['end_date']) for w in windows],
        validation_contract_ref=ref(contract_path), selection_card=card,
        data_refs=[ref(contract_path), gate_ref, old_latest_ref, *references, *parent_evidence],
        source_correction_of=[PREVIOUS], source_correction_ref=contract['source_correction_ref'],
        source_correction_refs=[contract['source_correction_ref'], gate_ref],
        common_comparison_contract_ref=ref(contract_path), original_parent=PARENT,
        resources=dict(seconds=10800., data_calls=0, storage_bytes=2147483648),
        expected='204 accounts pass cash/share/fee/source audits; source-driven return differences are reported without changing the frozen formula.',
        falsifier='Any missing quote, prohibited signed fill, changed frozen target, identity mismatch or nonreconstructable account blocks completion.',
        memory_application='Source repair of the same common comparison, not a new efficacy search. Preserve original failed gates, source corrections, historical exposure and all budget consumption.'))
    return contract, ref(contract_path)


def independent(root):
    request = read_json(root / 'request.json')
    gate = read_json(verify_ref(request['mandate']['data_admission_ref'], ROOT))
    runtime = read_json(verify_ref(gate['runtime_ref'], ROOT))
    quotes = pd.read_parquet(verify_ref(runtime['sources']['quotes'], ROOT))
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    events = read_json(verify_ref(runtime['sources']['events'], ROOT))
    source = quotes[['trade_date', 'ts_code', 'opening_halt', 'full_session_halt']]
    records, attributions = [], {}
    for cohort in read_json(root / 'cohort-results.json'):
        cid = cohort['cohort']['window_id']
        folder = root / cid / 'evaluated'
        store = RunStore(folder)
        accounts = read_json(folder / 'accounts.json')['accounts']
        for key, account in accounts.items():
            tables, _ = store.load_account(account['account_id'], account['identity'], required=True)
            checked = audit(tables, quotes, events, cost=2. if key.endswith(':cost') else 1., initial_cash=100000.)
            fills = tables['fills'].copy()
            fills.trade_date = pd.to_datetime(fills.trade_date)
            joined = fills.merge(source, on=['trade_date', 'ts_code'], validate='many_to_one')
            require(len(joined) == len(fills), 'common fill lost its source')
            require(not (joined.fill_quantity.ne(0) & (joined.opening_halt | joined.full_session_halt)).any(),
                    'common reference contains a forbidden opening buy or sell', cohort=cid, role=key)
            attributions[cid + ':' + key] = attribute(tables)[0]
            records.append(dict(cohort=cid, role=key, audit=checked, forbidden_opening_fills=0,
                                manifest_ref=ref(folder / 'accounts' / account['account_id'] / 'manifest.json')))
    require(len(records) == 204, 'common account count differs')
    write_json(root / 'independent-source-audit.json', dict(status='passed', accounts=records, forbidden_opening_fills=0))
    write_json(root / 'all-account-attribution.json', attributions)
    print('All204 common accounts independently reopened and audited; known forbidden opening fills0.', flush=True)


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    contract, contract_ref = register(ledger)
    state = ledger.status()['state']
    request = request_for(state, TRIAL, ROOT)
    runtime_ref = contract['runtime_ref']
    runtime = read_json(verify_ref(runtime_ref, ROOT))
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    root = OUT / TRIAL / lease['token']
    root.mkdir(parents=True)
    started = time.perf_counter()
    pending, active, results = list(contract['windows']), [], []
    core = canonical_hash(runtime_identity())
    try:
        write_json(root / 'request.json', request)
        write_json(root / 'execution-receipt.json', dict(contract_ref=contract_ref, runtime_ref=runtime_ref, runtime_hash=core))
        full = {role: prepare(provider, request, ROOT) for role, provider in definitions(request).items()}
        parent_root = verify_ref(state['trials'][PARENT]['evaluation_ref'], ROOT).parent
        verify_fixed_targets(full, parent_root, root)
        print('Original candidate and both control target grids remain exactly unchanged.', flush=True)
        while pending or active:
            while pending and len(active) < 8:
                cohort = pending.pop(0)
                folder = root / cohort['window_id']
                folder.mkdir()
                scoped = dict(runtime, dates=[d for d in runtime['dates'] if cohort['formation_start'] <= d <= cohort['end_date']], parent_runtime_ref=runtime_ref)
                write_json(folder / 'native-runtime.json', scoped)
                log = open(folder / 'native.log', 'w', encoding='utf-8')
                process = subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe', '-B', str(ROOT / 'tools/trend_cohort_native.py'),
                    '--runtime', str(folder / 'native-runtime.json'), '--output', str(folder / 'native'), '--recovery', str(OLD / 'base-recovery')],
                    cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
                active.append((cohort, process, log))
            completed = [r for r in active if r[1].poll() is not None]
            for cohort, process, log in completed:
                active.remove((cohort, process, log))
                log.close()
                require(process.returncode == 0, 'corrected native cohort failed', cohort=cohort['window_id'])
                folder = root / cohort['window_id']
                results.append(compare(cohort, request, full, folder / 'native', folder / 'evaluated', contract_ref, ledger, lease['token']))
                write_json(root / 'progress.json', dict(completed_cohorts=len(results), total_cohorts=17))
                print(f'Corrected common cohort {cohort["window_id"]} audited ({len(results)}/17).', flush=True)
            ledger.heartbeat(lease['token'], lease_seconds=3600)
            require(time.perf_counter() - started < 10300., 'common correction time limit')
            if not completed:
                time.sleep(10)
        results.sort(key=lambda r: next(i for i, w in enumerate(contract['windows']) if w['window_id'] == r['cohort']['window_id']))
        write_json(root / 'cohort-results.json', results)
        subprocess.run([sys.executable, '-B', __file__, '--verify', str(root)], cwd=ROOT, check=True, timeout=900)
        old_latest = read_json(verify_ref(contract['previous_comparison_ref'], ROOT))
        old_results = {r['cohort']['window_id']: r for r in read_json(Path(old_latest['root']) / 'cohort-results.json')}
        changes = [dict(cohort=r['cohort']['window_id'], old_comparisons=old_results[r['cohort']['window_id']]['comparisons'],
            corrected_comparisons=r['comparisons'], old_numeric_pass=old_results[r['cohort']['window_id']]['numeric_pass'], corrected_numeric_pass=r['numeric_pass']) for r in results]
        write_json(root / 'old-new-source-comparisons.json', changes)
        for reference in contract['implementation_refs']:
            verify_ref(reference, ROOT)
        require(canonical_hash(runtime_identity()) == core, 'core code changed during common correction')
        finding = dict(status='inconclusive', execution_status='completed_and_audited', initial_cash=100000.,
            cohorts=17, accounts=204, known_forbidden_opening_fills=0, source_admission_ref=contract['source_admission_ref'],
            results_ref=ref(root / 'cohort-results.json'), old_new_ref=ref(root / 'old-new-source-comparisons.json'),
            attribution_ref=ref(root / 'all-account-attribution.json'), independent_audit_ref=ref(root / 'independent-source-audit.json'),
            normal_four_pass_count=sum(all(r['numeric_checks'][k] for k in ['normal:return', 'normal:volatility', 'normal:drawdown', 'normal:sharpe']) for r in results),
            numeric_pass_count=sum(r['numeric_pass'] for r in results), formal_eligible=0, original_results_preserved=True)
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, ref(root / 'summary.json')]),
            usage=dict(seconds=time.perf_counter() - started, data_calls=0, storage_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(pending=True, observed='All17 corrected common cohorts and204 accounts passed independent signed-fill/source/cash/share audits.',
                explanation='Every old/new comparison and all-path asset attribution are archived. The source correction retains original formulas and historical exposure.',
                next_action='Review the source differences and restore a NAS account before activating the corrected common references for historical batches.',
                memory_application='Common comparison repair, no new mechanism, future sample or deployment qualification; preserve all old values and source-failure charges.'))
        write_json(OUT / 'common-correction38-latest.json', dict(root=str(root), bundle=bundle, finding=finding, contract_ref=contract_ref))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        for _, process, log in active:
            if process.poll() is None:
                process.kill()
                process.wait()
            log.close()
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc)))
        ledger.store.freeze_tree(root)
        state = ledger.status()['state']
        if state['lease'] and state['lease']['token'] == lease['token']:
            ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    independent(args.verify) if args.verify else main()
