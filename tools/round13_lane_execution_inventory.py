"""Read-only, original cross-cohort identity admission before NAS book copies.

This invokes the existing period signature function without changing any
identity, comparison selection, financial code or original period gate.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import time
from unittest.mock import patch

from benchmark_round13_stages import exact
from round13_fixture_storage import ReadOnlyProduction
from round13_native_history import hard_rules
from round13_original_account_recovery import materialized_spec
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.continuity import period_coverage as pc
from quant_research.core.nas_paths import resolved_nas_unc


def run(audit_root, previous_path, root, saved_root=None):
    started = time.perf_counter()
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    (root/'executed-execution-inventory.py').write_bytes(Path(__file__).read_bytes())
    audit_ref, previous_ref = reference(audit_root/'audit-summary.json'), reference(previous_path)
    audit, previous = read(audit_ref), read(previous_ref)
    assert previous['audit_summary_ref'] == audit_ref
    rules = hard_rules(audit_root.parents[2])
    leads = {r['candidate_id'] for r in previous['rows'] if r['classification']=='NAS_recoverable'}
    production = ReadOnlyProduction()
    groups = defaultdict(list)
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        frozen = read(audit['body_ref'])
        body, revision = production.get('research_session', frozen['lane']+'/'+frozen['run_id'])
        assert body == frozen and revision == audit['production_session_revision']
        plan = pc.load_plan(body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
        aliases, _ = pc.definition_bindings(body, plan[0], workspace)
        windows = pc.cohorts(plan[0])
        completed = {d.get('comparison_id') for d in body['deliveries']
                     if d.get('status')=='completed' and d.get('economic_review_ref')}
        for compact in body['comparisons']:
            native = aliases.get(compact['candidate_id'], {}).get('inventory_candidate_id', compact['candidate_id'])
            if native not in leads or compact['comparison_id'] not in completed:
                continue
            cohorts = [name for name, days in windows.items()
                       if compact['window']==dict(start=days[0], end=days[-1])]
            if not cohorts:
                continue
            assert len(cohorts)==1
            spec = materialized_spec(compact, workspace)
            row = dict(comparison_id=spec['comparison_id'], cohort=cohorts[0])
            try:
                row['signature'], row['original_continuity_refs'] = pc._period_execution_signature(
                    body, spec, windows[cohorts[0]], workspace)
                row['raw_execution_payload'] = dict(pairs=spec['pairs'], capital=spec['initial_cash'],
                    roles={role:{key:account['identity'].get(key) for key in pc._EXECUTION_FIELDS}
                           for role, account in spec['accounts'].items()})
            except Exception as exc:
                row['error'] = str(exc)
            groups[native].append(row)
        after, after_revision = production.get('research_session', body['lane']+'/'+body['run_id'])
        assert after==body and after_revision==revision
    passed = {native: bool(rows) and all('error' not in row for row in rows)
              and len({row['signature'] for row in rows})==1 for native, rows in groups.items()}
    saved_checks = []
    if saved_root:
        for path in sorted((saved_root/'cells').glob('*/original-cross-cohort-signature-preflight.json')):
            document = read(reference(path))
            candidates = [rows for rows in groups.values()
                          if rows and rows[0]['comparison_id']==document['rows'][0]['comparison_id']]
            assert len(candidates)==1
            projected = [{key:row[key] for key in ('comparison_id','cohort','signature')}
                         for row in candidates[0]]
            saved_checks.append(dict(saved_ref=reference(path), all_signature_rows_exact=exact(
                document['rows'], projected)))
    rows = [dict(cell_key=cell['cell_key'], candidate_id=cell['candidate_id'],
                 passed=passed.get(cell['candidate_id'],False),
                 comparison_ids=[r['comparison_id'] for r in groups.get(cell['candidate_id'],[])])
            for cell in previous['rows'] if cell['classification']=='NAS_recoverable']
    detail_ref = save(root/'original-execution-signature-inventory.json', dict(
        rows=rows, definitions=dict(groups), original_ordered_classifier_ref=previous_ref,
        audit_ref=audit_ref, original_function_ref=reference(pc.__file__), saved_checks=saved_checks,
        original_identity_fields_rewritten=0, account_copies=0, financial_calls=0, production_SQL_writes=0))
    blocked = {row['cell_key'] for row in rows if not row['passed']}
    classification = deepcopy(previous)
    for cell in classification['rows']:
        if cell['cell_key'] in blocked:
            cell['classification'] = 'evidence_blocked'
            cell['reason'] = 'Original cross-cohort execution signatures conflict or cannot be proved; no engine/role/identity normalization'
            cell['execution_signature_diagnosis_ref'] = detail_ref
    classification['counts'] = {key:0 for key in previous['counts']}
    classification['counts'].update(Counter(row['classification'] for row in classification['rows']))
    assert sum(classification['counts'].values())==classification['planned']-classification['original_machine_completed']
    classification['execution_preflight_previous_classification_ref'] = previous_ref
    classification['execution_signature_diagnosis_ref'] = detail_ref
    classified_ref = save(root/'four-way-classification.json', classification)
    result = dict(schema='round13_original_cross_cohort_execution_identity_classification',
        lane=audit['lane'], audit_ref=audit_ref, classified_ref=classified_ref, detail_ref=detail_ref,
        previous_classification_ref=previous_ref, counts=classification['counts'],
        retained_blocked_cells=sorted(blocked), definitions_checked=len(groups),
        saved_cases_exact=len(saved_checks), original_identity_fields_rewritten=0,
        account_copies=0, financial_calls=0, production_SQL_writes=0,
        hard_rules=rules, wall_seconds=time.perf_counter()-started, adopted_to_status=False)
    save(root/'summary.json', result)
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--classification', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--saved-root', type=Path)
    args = parser.parse_args()
    run(args.audit, args.classification, args.root, args.saved_root)
