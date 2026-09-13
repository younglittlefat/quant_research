"""Assemble already prepared recent intentions; no source requests or NAV."""
from pathlib import Path
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame
from trend_history_targets import save_policy, equal_gross_targets, formation_availability, cohort_targets

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'
EXTENSIONS = ['input-preparation/extended-price-targets-v1', *[
    'input-preparation-final/' + name for name in [
        'extended-margin-targets-v3', 'extended-event-targets-v2', 'extended-path-targets-v1',
        'extended-macro-targets-v2', 'extended-index-targets-v2', 'extended-covariance-targets-v4',
        'extended-leadlag-targets-v1', 'extended-learning-targets-v2',
        'extended-global-absorption-targets-v3', 'extended-cyq-targets-v3',
        'extended-accounting-targets-v2']]]
SUPPORT = ['global-control-horizon-boundary-v1/boundary.json',
    'macro-control-horizon-boundary-v2/boundary.json', 'index-control-boundary-v1/boundary.json',
    'monthly-index-context-v1/preparation.json', 'financial-single-stock-crosscheck-v1/crosscheck.json']


def main():
    started = time.perf_counter()
    folder = PREP / 'recent-funded-workload-v1'
    require(not folder.exists() or ((folder/'attempt1-failure.json').exists() and
            not (folder/'preparation.json').exists()), 'Recent workload already exists')
    folder.mkdir(exist_ok=True)
    shutil.copyfile(__file__, folder / Path(__file__).name)
    gate_ref = read_json(OUT / 'corrected-admission37-latest.json')['admission_ref']
    gate = read_json(verify_ref(gate_ref, ROOT))
    selection = read_json(verify_ref(gate['selection_ref'], ROOT))
    definitions = {r['definition_id']: r for r in selection['definitions']
                   if r['selected'] and r['category'] == 'frozen_etf_target_policy'}
    require(len(definitions) == 476, 'Selected ETF coverage changed')
    primary = read_json(verify_ref(gate['policy_manifest_ref'], ROOT))
    parents = {r['definition_id']: r for r in primary['records'] if r['role'] == 'candidate'}
    original_controls_ref = ref(PREP / 'original-control-reconstruction-v3/preparation.json')
    original_controls = read_json(verify_ref(original_controls_ref, ROOT))
    runtime = read_json(verify_ref(gate['runtime_ref'], ROOT))
    calendar = pd.DatetimeIndex(runtime['dates'])
    cohorts = [w for w in selection['cohorts'] if w['window_id'] in ['recent_bridge', 'v1_recent']]
    require(len(cohorts) == 2 and str(calendar[-1].date()) == '2026-09-08', 'Recent runtime changed')
    quotes = pd.read_parquet(verify_ref(runtime['sources']['quotes'], ROOT))
    quotes = quotes[quotes.source_admitted].copy()
    available = formation_availability(quotes)
    support_refs = [ref(PREP / name) for name in SUPPORT]
    records, qualification, extensions, code_relocations = [], {}, [], []
    declared = original_controls['control_ids_by_definition']
    for name in EXTENSIONS:
        extension_ref = ref(OUT / name / 'extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        for code_ref in extension['code_refs']:
            path = Path(code_ref['path'])
            if path.exists() and file_hash(path) == code_ref['sha256']:
                verify_ref(code_ref, ROOT)
            else:
                preserved = OUT / name / path.name
                require(preserved.exists() and file_hash(preserved) == code_ref['sha256'],
                        'Original preparation code is not recoverable: ' + str(path))
                code_relocations.append(dict(original_ref=code_ref, preserved_ref=ref(preserved)))
        extensions.append(extension_ref)
        controls = {r['definition_id']: r['targets_ref'] for r in extension.get('controls', [])}
        for row in extension['records']:
            did = row['definition_id']
            if did not in definitions:
                continue
            require(did not in qualification, 'Definition occurs in multiple recent extensions')
            reason = None
            if row.get('depends_on_china_curve') and not row.get('china_curve_tail_complete'):
                reason = 'china_curve_permission_denied_recent_source_incomplete'
            if row.get('status') == 'recent_source_unresolved':
                reason = 'financial_same_key_conflicting_values_reproduced_by_single_stock_endpoint'
            if reason:
                qualification[did] = dict(definition_id=did, status='source_blocked', reason=reason,
                    evidence_refs=[extension_ref, *support_refs], original_evidence_refs=definitions[did]['original_refs'])
                continue
            require(row.get('historical_max_difference', 0.) <= 1e-10,
                    'Recent original target prefix differs: ' + did)
            require(all(v <= 1e-10 for v in row.get('original_and_control_prefix_differences', {}).values()),
                    'Recent accounting prefix differs: ' + did)
            frame = target_frame(row['targets_ref'])
            parent = parents.get(did, parents['I03-C03'])
            symbols = parent['execution_policy']['symbol_order']
            require(set(frame.columns) == set(symbols), 'Recent pool differs: ' + did)
            require(set(symbols) <= set(gate['ready_symbols']), 'Recent policy has an unadmitted execution source: ' + did)
            frame = frame.reindex(columns=symbols)
            require(frame.index[-1] >= pd.Timestamp('2026-08-31'), 'Recent formation coverage incomplete: ' + did)
            source_refs = [extension_ref, row['targets_ref'], *extension.get('source_refs', []),
                           *definitions[did]['original_refs']]

            def save(name, weights, role, extra_refs):
                record = save_policy(folder, name, weights.reindex(columns=symbols), symbols,
                    [*source_refs, *extra_refs], role=role, parent=did if role == 'control' else None)
                record.update(source_end='2026-09-08',
                    information_boundary='Original formula continuation on reconstructed sources. Original next-open masks, calibration exposure and first-vintage limits remain; no prospective or deployment qualification.',
                    extension_ref=extension_ref)
                for cohort in cohorts:
                    targets, decisions = cohort_targets(record, cohort, calendar, ROOT)
                    require(targets.index[-1] == pd.Timestamp(cohort['end_date']) and len(decisions) > 1,
                            'Recent target/cohort preflight failed')
                records.append(record)
                return record

            save(did, frame, 'candidate', [])
            save('equal-gross:' + did, equal_gross_targets(frame, available), 'control', [])
            candidates = dict(controls)
            candidates.update(row.get('all_targets', {}))
            wanted = set(declared.get(did, []))
            # Shared I30 permutation controls are associated by the original
            # contract map in the restored control manifest, not name guessing.
            ready_controls = sorted(wanted & set(candidates))
            for control in ready_controls:
                weights = target_frame(candidates[control])
                require(weights.index.equals(frame.index) and set(weights.columns) == set(symbols),
                        'Recent control calendar/pool differs')
                save(control, weights, 'control', [candidates[control], original_controls_ref])
            qualification[did] = dict(definition_id=did, status='prepared_for_source_reuse_admission',
                evidence_refs=[extension_ref, *support_refs], original_evidence_refs=definitions[did]['original_refs'],
                ready_original_controls=ready_controls, original_controls_without_recent_targets=sorted(wanted-set(candidates)),
                original_historical_hash_unavailable=did not in parents,
                original_history_policy='Reuse completed old cohorts; the three missing original target hashes remain old-cohort N/A. Recent reconstructed formulas have a distinct evidence identity.')
    for did, definition in definitions.items():
        if did not in qualification:
            qualification[did] = dict(definition_id=did, status='recent_source_formula_chain_unqualified',
                reason='No qualified extension of the original consumed source/formula chain through the selected recent cohorts is available in the frozen preparation. Old target horizon cannot be carried forward as a new signal.',
                evidence_refs=[gate_ref, gate['policy_manifest_ref']], original_evidence_refs=definition['original_refs'],
                original_target_evidence=definition['target_documents'])
    ready = [r['definition_id'] for r in records if r['role'] == 'candidate']
    require(len(ready) == 212 and len(qualification) == 476, 'Recent selected preparation count differs')
    result = dict(status='recent_targets_preflight_passed_not_execution_admitted', selection_ref=gate['selection_ref'],
        parent_admission_ref=gate_ref, parent_runtime_ref=gate['runtime_ref'], cohorts=cohorts,
        records=records, qualification=list(qualification.values()), ready_definition_ids=sorted(ready),
        original_controls_ref=original_controls_ref, extension_refs=extensions, support_refs=support_refs,
        code_reference_relocations=code_relocations,
        code_refs=[ref(folder/Path(__file__).name), ref(ROOT/'tools/trend_history_targets.py')],
        counts=dict(selected_definitions=476, ready_definitions=len(ready), blocked_definitions=476-len(ready),
            named_policies=len(records), unique_policies=len({r['policy_hash'] for r in records})),
        seconds=time.perf_counter()-started, data_calls=0, candidate_returns_computed=0,
        boundary='No old account reruns, new source downloads or candidate returns. Reuse corrected full-calendar source/execution admission; only two independently initialized recent cohorts consume extended targets. Actual source differences and missing control qualification remain explicit.')
    write_json(folder/'preparation.json', result)
    print(result['counts'], flush=True)


if __name__ == '__main__':
    main()
