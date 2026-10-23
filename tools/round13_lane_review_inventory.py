"""Diagnose original ordered review inventories before copying account tables.

This is read-only workload classification, not a replacement review validator.
No original reference is sorted, normalized, rewritten, or declared equivalent.
"""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import time
from unittest.mock import patch

from benchmark_round13_stages import exact
from round13_fixture_storage import ReadOnlyProduction
from round13_native_history import hard_rules
from round13_original_account_recovery import materialized_spec, original_json
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc


def inventory(spec, review, workspace):
    frozen = {str(Path(r['path']).resolve()):r['sha256'] for r in review['account_refs']}
    expected = []
    for account in spec['accounts'].values():
        logical = Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json'
        ref = dict(path=str(logical),sha256=frozen[str(logical.resolve())])
        manifest = original_json(ref,workspace)
        exact(manifest['identity'],account['identity'])
        expected.append(ref)
        expected.extend(dict(path=str(logical.parent/table['file']),sha256=table['sha256'])
                        for table in manifest['tables'].values())
    return expected


def run(audit_root, root, saved_root):
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    (root/'executed-ordered-inventory-classification.py').write_bytes(Path(__file__).read_bytes())
    started = time.perf_counter()
    workspace = Path.cwd()
    audit_ref = reference(audit_root/'audit-summary.json')
    audit = read(audit_ref)
    previous_ref = reference(audit_root/'four-way-classification.json')
    previous = read(previous_ref)
    body = read(audit['body_ref'])
    specs = {s['comparison_id']:s for s in body['comparisons']}
    saved_cases = {}
    if saved_root is not None:
        for saved in sorted(saved_root.glob('cells/*/original-full-comparison.json')):
            saved_spec = read(reference(saved))
            observed_path = saved.parent/'actual-original-reader-observed.json'
            if observed_path.exists():
                saved_cases[saved_spec['comparison_id']] = dict(spec=saved_spec,
                    observed=read(reference(observed_path)), observed_ref=reference(observed_path))
    rules = hard_rules(audit_root.parents[2])
    production = ReadOnlyProduction()
    results, retained, positive = [], [], []
    with patch.object(central,'CentralStore',lambda *a,**k:production), central.read_evidence_operation():
        for cell in previous['rows']:
            if cell['classification']!='NAS_recoverable':
                continue
            reviews = []
            for compact in cell['registered_comparisons']:
                cid = compact['comparison_id']
                spec = materialized_spec(specs[cid],workspace)
                for delivery in cell['deliveries']:
                    ref = delivery.get('economic_review_ref')
                    if delivery.get('comparison_id')!=cid or not ref:
                        continue
                    row = dict(comparison_id=cid,original_review_ref=ref,passed=False)
                    try:
                        document = original_json(ref,workspace)
                        assert document['comparison_sha256']==canonical_hash(spec)
                        expected = inventory(spec,document,workspace)
                        row['passed'] = expected==document['account_refs']
                        row['expected_account_refs'] = expected
                        row['same_unordered_path_SHA_inventory'] = (
                            Counter((r['path'],r['sha256']) for r in expected)==
                            Counter((r['path'],r['sha256']) for r in document['account_refs']))
                    except Exception as exc:
                        row['error'] = str(exc)
                        row['passed'] = False
                    if cid in saved_cases:
                        assert 'error' not in row, 'Saved-case inventory prediction must pass before classification'
                        saved = saved_cases[cid]
                        row['saved_spec_exact'] = exact(spec,saved['spec'])
                        row['saved_actual_reader_exact'] = exact(expected,saved['observed']['account_refs'])
                        row['saved_actual_reader_ref'] = saved['observed_ref']
                    reviews.append(row)
            accepted = any(r['passed'] for r in reviews)
            result = dict(cell_key=cell['cell_key'],passed_original_ordered_inventory=accepted,
                          original_review_checks=reviews)
            results.append(result)
            (positive if accepted else retained).append(cell['cell_key'])
            if len(results)%25==0:
                print(json.dumps(dict(lane=audit['lane'],metadata_cells_checked=len(results),
                    ordered_inventory_STOP=len(retained),elapsed_seconds=time.perf_counter()-started)),flush=True)
    detail_ref = save(root/'all-original-ordered-review-inventory-checks.json',dict(rows=results,
        original_classifier_ref=previous_ref, audit_ref=audit_ref, all_tables_read=False,
        positive_is_only_a_retrieval_lead=True, production_SQL_writes=0,financial_calls=0))
    classification = deepcopy(previous)
    for cell in classification['rows']:
        if cell['cell_key'] in retained:
            cell['classification']='evidence_blocked'
            cell['reason']='Original ordered account_refs do not pass the unchanged review validator; no sorting or reference-rule change adopted'
            cell['ordered_original_review_inventory_diagnosis_ref']=detail_ref
    classification['counts'] = {k:0 for k in previous['counts']}
    classification['counts'].update(Counter(r['classification'] for r in classification['rows']))
    assert sum(classification['counts'].values())==classification['planned']-classification['original_machine_completed']
    classification['previous_classification_ref']=previous_ref
    classification['ordered_inventory_diagnosis_ref']=detail_ref
    classified_ref = save(root/'four-way-classification.json',classification)
    summary = dict(schema='round13_original_ordered_review_inventory_classification',
        lane=audit['lane'],audit_ref=audit_ref,previous_classification_ref=previous_ref,
        classified_ref=classified_ref,detail_ref=detail_ref,metadata_cells_checked=len(results),
        ordered_inventory_STOP=len(retained),retained_blocked_cells=retained,
        counts=classification['counts'],original_references_rewritten=0,production_SQL_writes=0,
        financial_calls=0,new_PUBLIC=0,normal_samples_added=0,hard_rules=rules,
        elapsed_seconds=time.perf_counter()-started,adopted_to_status=False)
    save(root/'summary.json',summary)
    print(json.dumps(summary,ensure_ascii=False),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',type=Path,required=True)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--saved-root',type=Path)
    args=parser.parse_args()
    run(args.audit,args.root,args.saved_root)
