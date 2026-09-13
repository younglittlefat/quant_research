"""Project the frozen678-definition study without inventing missing outcomes."""
from collections import Counter
from pathlib import Path
import argparse

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'


def build(destination, final=False):
    selection_ref = ref(OUT/'selection-contract.json')
    selection = read_json(verify_ref(selection_ref, ROOT))
    selected = {r['definition_id']:r for r in selection['definitions'] if r['selected']}
    require(len(selected) == 678, 'Frozen selected definition count differs')
    cohorts = {c['window_id']:c for c in selection['cohorts']}
    variants = ['normal', 'cost', 'delay']
    rows = {(did, cid, variant):dict(definition_id=did, category=d['category'], window_id=cid,
        formation_start=c['formation_start'], start_date=c['start_date'], end_date=c['end_date'],
        return_sessions=c['expected_return_sessions'], variant=variant, initial_cash=100000.,
        execution_status='pending', source_or_execution_reason=None, result_evidence_sha256=None,
        account_package_sha256=None, candidate_total_return=None, candidate_annual_return=None,
        candidate_volatility=None, candidate_drawdown=None, candidate_sharpe=None,
        base_annual_return=None, annual_return_gap=None, normal_four_pass=None,
        formal_eligible=False)
        for did,d in selected.items() for cid,c in cohorts.items() for variant in variants}
    evidence = {selection_ref['sha256']:selection_ref}
    scope_results = []

    def cite(reference):
        if reference['sha256'] not in evidence:
            verify_ref(reference, ROOT); evidence[reference['sha256']] = reference
        return reference['sha256']

    def blocked(did, cid, reason, reference, only_variant=None, status='source_blocked'):
        require(reason and reference, 'Missing scope needs a concrete reason and evidence')
        digest = cite(reference)
        for variant in [only_variant] if only_variant else variants:
            row = rows[(did,cid,variant)]
            require(row['execution_status'] in ['pending', 'source_blocked'], 'Cannot erase a completed account')
            row.update(execution_status=status, source_or_execution_reason=reason,
                       result_evidence_sha256=digest)

    def ingest(pointer_name, label):
        path = OUT/pointer_name
        if not path.exists(): return
        pointer = read_json(path)
        reference = pointer['finding']['results_ref']; digest = cite(reference)
        scope_results.append(dict(scope=label, result_ref=reference, pointer_ref=ref(path)))
        for definition in read_json(verify_ref(reference, ROOT)):
            did = definition['definition_id']; require(did in selected, 'Result outside frozen selection')
            for result in definition['cohorts']:
                cid = result['cohort']['window_id']
                comparisons = result.get('comparisons')
                if comparisons is None:
                    reason = '; '.join(result.get('reasons', [])) or str(result.get('reason', result.get('source_block', '')))
                    blocked(did, cid, reason, reference); continue
                package = definition.get('package_ref') or definition.get('packages', {}).get('candidate')
                if package is None:
                    package = result.get('package_ref')
                package_hash = cite(package) if package else None
                for variant in variants:
                    row = rows[(did,cid,variant)]
                    require(row['execution_status'] == 'pending', 'Overlapping candidate result: '+str((did,cid,variant)))
                    pair = comparisons['deployed'][variant]
                    if pair is None:
                        blocked(did,cid,result['variant_block_reasons'][variant],reference,only_variant=variant,
                                status=result.get('variant_block_types',{}).get(variant,'source_blocked'))
                        continue
                    a,b = pair['candidate'],pair['control']
                    require(definition['initial_cash'] == 100000., 'Result capital differs')
                    row.update(execution_status='completed_and_audited', result_evidence_sha256=digest,
                        account_package_sha256=package_hash, candidate_total_return=a['total_return'],
                        candidate_annual_return=a['annual_return'], candidate_volatility=a['annual_volatility'],
                        candidate_drawdown=abs(a['max_drawdown']), candidate_sharpe=a['sharpe'],
                        base_annual_return=b['annual_return'], annual_return_gap=pair['annual_return_gap'],
                        normal_four_pass=result['normal_four_pass'])

    ingest('batch-corrected-latest.json', 'corrected_old_etf_accounts')
    ingest('early-batch-latest.json', 'original_early_funded_accounts')
    ingest('framework-batch-latest.json', 'original_framework_funded_accounts')
    ingest('batch-recent-latest.json', 'recent_etf_accounts')
    # Derivative/routing execution writes the same comparison projection;
    # exact zero-contract aliases retain their parent account references.
    ingest('special-batch-latest.json', 'derivative_and_routing_accounts')
    gate_pointer = read_json(OUT/'corrected-admission37-latest.json')
    gate_ref = gate_pointer['admission_ref']; gate = read_json(verify_ref(gate_ref, ROOT))
    for item in gate['excluded_definitions']:
        for cid in gate['ready_cohorts']:
            blocked(item['definition_id'], cid, item['reason'], gate_ref)
    recent_path = OUT/'input-preparation-final/recent-funded-workload-v1/preparation.json'
    if recent_path.exists():
        recent_ref = ref(recent_path); recent = read_json(recent_path)
        for item in recent['qualification']:
            if item['status'] in ['source_blocked', 'recent_source_formula_chain_unqualified']:
                for cohort in recent['cohorts']:
                    blocked(item['definition_id'], cohort['window_id'], item['reason'], recent_ref)
    # Mechanism-control supplements enrich comparisons without replacing or
    # re-counting the completed old candidate account scopes.
    control_path = OUT/'batch-controls-latest.json'
    if control_path.exists():
        pointer = read_json(control_path); cite(pointer['finding']['results_ref'])
        scope_results.append(dict(scope='additional_original_controls', result_ref=pointer['finding']['results_ref']))
    convergence_path = OUT/'input-finalization/scope-convergence/decision.json'
    if convergence_path.exists():
        cite(ref(convergence_path))
        scope_results.append(dict(scope='optional_controls_prepared_not_executed', reason_ref=ref(convergence_path),
            preparation_ref=ref(OUT/'input-preparation-final/original-control-reconstruction-v3/preparation.json')))
    values = list(rows.values()); counts = dict(Counter(r['execution_status'] for r in values))
    require(len(values) == 678*17*3 and len(rows) == len(values), 'Result index coverage changed')
    if final:
        require(counts.get('pending', 0) == 0, 'Selected account scopes still pending')
        require((OUT/'early-reviewed-latest.json').exists() and (OUT/'framework-reviewed-latest.json').exists()
                and (OUT/'recent-reviewed-latest.json').exists() and (OUT/'special-reviewed-latest.json').exists()
                and convergence_path.exists(),
                'Required executed batches still lack review')
    destination = Path(destination); require(not destination.exists(), 'Index destination already exists')
    destination.mkdir(parents=True)
    pd.DataFrame(values).to_csv(destination/'definition-cohort-path-index.csv', index=False, encoding='utf-8')
    definition_rows = []
    for did,d in selected.items():
        subset = [rows[(did,cid,v)] for cid in cohorts for v in variants]
        status_counts = dict(Counter(r['execution_status'] for r in subset))
        complete = status_counts.get('completed_and_audited',0) == 51
        definition_rows.append(dict(definition_id=did, category=d['category'], execution_counts=status_counts,
            all17_normal_four_pass=all(rows[(did,cid,'normal')]['normal_four_pass'] for cid in cohorts) if complete else None,
            original_metrics=d.get('original_metrics'), original_evidence_refs=d['original_refs'],
            original_selection_reason=d['selection_reason'], formal_eligible=False,
            economic_interpretation='Incomplete scopes are N/A, not failed or zero-return accounts. Completed numerical failures remain. Old/new differences are not a pure capital effect.'))
    write_json(destination/'definition-index.json', definition_rows)
    write_json(destination/'evidence-index.json', dict(evidence=evidence, scope_results=scope_results))
    summary = dict(status='complete_result_coverage' if final else 'interim_result_coverage', selected_definitions=678,
        independent_initializations=17, paths=3, required_definition_cohort_paths=34578,
        execution_counts=counts, initial_cash=100000., formal_eligible=0, selection_ref=selection_ref,
        code_ref=ref(__file__), future_samples_added=0,
        boundary='Results describe post-selection historical independent cash accounts. Overlapping cohorts are not independent new evidence. Source, numerical and archival status remain separate; missing returns are never replaced by zero.')
    write_json(destination/'summary.json', summary)
    print(summary['status'], counts, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--out', required=True)
    parser.add_argument('--final', action='store_true'); args = parser.parse_args()
    build(args.out, final=args.final)
