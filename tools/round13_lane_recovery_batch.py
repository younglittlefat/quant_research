"""Fifty-cell Root orchestration around the qualified original NAS reader.

Every cell retains the unchanged original account/review/period checks. This
does not execute M/N or PUBLIC, and does not adopt a performance modification.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import statistics
import time
import traceback
from unittest.mock import patch

from benchmark_round13_stages import exact
from round13_all_lane_history import ReadOnlyLedger, TASKS
from round13_fixture_storage import ReadOnlyProduction
from round13_native_history import hard_rules, original_source_preflight
from round13_original_account_recovery import materialized_spec, original_json, restore_one
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.continuity import delivery, period_coverage as pc
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc


def ordered_comparison_choices(classification):
    details = read(classification['ordered_inventory_diagnosis_ref'])
    assert details['original_classifier_ref']==classification['previous_classification_ref']
    assert details['audit_ref']==classification['audit_summary_ref']
    return {(row['cell_key'],check['comparison_id'])
            for row in details['rows'] for check in row['original_review_checks']
            if check['passed']}


def execution_comparison_choices(classification):
    details = read(classification['execution_signature_diagnosis_ref'])
    assert details['audit_ref']==classification['audit_summary_ref']
    assert details['original_ordered_classifier_ref']==classification['execution_preflight_previous_classification_ref']
    assert details['original_function_ref']==reference(pc.__file__)
    assert details['original_identity_fields_rewritten']==details['financial_calls']==details['production_SQL_writes']==0
    return {(row['cell_key'], cid) for row in details['rows'] if row['passed']
            for cid in row['comparison_ids']}


def original_review_prerequisites(root,body,comparison_ids):
    """Use the original verifier for reports and every detailed evidence ref."""
    started=time.perf_counter();production=ReadOnlyProduction();sources={};reviews=[];failures=[]
    with patch.object(central,'CentralStore',lambda *a,**k:production), central.read_evidence_operation():
        for row in body['deliveries']:
            ref=row.get('economic_review_ref')
            if row.get('comparison_id') not in comparison_ids or not ref:
                continue
            review=original_json(ref,Path.cwd());reviews.append(ref)
            for source in [review['report_ref'],*review['evidence_refs']]:
                sources[(source['path'],source['sha256'])]=source
        for source in sources.values():
            try:
                for resolved in delivery._review_source_refs([source],Path.cwd()):
                    delivery.verify_ref(resolved,Path.cwd())
            except Exception as exc:
                failures.append(dict(original_ref=source,error=str(exc)))
    ref=save(root/'original-batch-full-review-prerequisites.json',dict(
        original_review_refs=reviews,unique_sources=len(sources),failures=failures,
        original_refs_rewritten=0,production_SQL_writes=0,financial_calls=0,
        wall_seconds=time.perf_counter()-started))
    assert not failures, ('Original report/evidence prerequisite STOP before accounts',ref)
    return ref


def proof_row(entry, body, workspace):
    proof = read(entry['proof_ref'])
    assert proof['status']=='passed_original_account_review_and_period_readers'
    assert proof['cell_key']==entry['cell_key'] and proof['comparison_id']==entry['comparison_id']
    assert all(proof[k]==0 for k in ('production_SQL_writes','financial_calls','new_PUBLIC','normal_samples_added'))
    assert proof['production_session_revision']==canonical_hash(body)
    spec = read(proof['original_spec_ref'])
    current = materialized_spec(next(s for s in body['comparisons']
                                    if s['comparison_id']==entry['comparison_id']), workspace)
    exact(spec, current)
    observed = read(proof['observed_ref'])
    assert observed['complete'] and not observed['errors'] and not observed['missing_roles']
    for ref in read(proof['all_original_file_refs']).values():
        assert reference(ref['path'])==ref
    originals = []
    for ref in proof['valid_original_review_refs']:
        delivery.verify_review(ref, spec, observed, workspace)
        originals.append(dict(ref=ref, analysis=original_json(ref, workspace)['analysis']))
    assert originals
    row = dict(comparison_id=spec['comparison_id'], candidate_id=spec['candidate_id'],
        backtested=observed['backtested'], comparable=True, economic_review=True,
        cohorts=observed['cohorts'], period_accounts={role:dict(
            opening_cash_start=a['opening_cash_start'], calendar_sha256=a['periods']['continuous']['calendar_sha256'])
            for role,a in observed['period_analysis'].items()})
    restriction = spec['accounts'][spec['candidate_role']]['identity'].get(
        'implementation_check', {}).get('historical_absence')
    if restriction:
        assert restriction['original_requirement_passed'] is False
        assert restriction['admission']['deployment_allowed'] is False
    detail = dict(cell_key=entry['cell_key'], item=proof['item'], cohort=proof['cohort'],
        NI=proof['original_NI'], roles=proof['roles'], original_spec_ref=proof['original_spec_ref'],
        observed_ref=proof['observed_ref'], original_reviews=originals,
        comparisons=observed['comparisons'], historical_absence=restriction)
    return spec, row, detail


def run(queue_ref):
    queue = read(queue_ref)
    assert queue['author']=='/root' and queue['financial_calls_authorized'] is False
    assert queue['production_mutations_authorized'] is False and queue['automatic_retry'] is False
    workspace = Path.cwd()
    assert workspace==Path(queue['workspace'])
    assert reference(Path(restore_one.__code__.co_filename))==queue['qualified_reader_ref']
    assert reference(__file__)==queue['orchestration_ref']
    root = Path(queue['output_root'])
    assert resolved_nas_unc(root) is not None and not root.exists()
    audit_root = Path(queue['audit_root'])
    audit = read(queue['audit_ref']); classification = read(queue['classification_ref'])
    assert reference(audit_root/'audit-summary.json')==queue['audit_ref']
    assert reference(audit_root/'four-way-classification.json')==queue['classification_ref']
    ordered = read(queue['ordered_inventory_classification_ref'])
    assert ordered['previous_classification_ref']==queue['classification_ref']
    assert ordered['audit_summary_ref']==queue['audit_ref']
    wanted = queue['items']
    assert 0<len(wanted)<=50 and len({r['cell_key'] for r in wanted})==len(wanted)
    ready = {r['cell_key']:r for r in classification['rows'] if r['classification']=='NAS_recoverable'}
    assert all(r['cell_key'] in ready for r in wanted)
    ordered_ready = {r['cell_key'] for r in ordered['rows'] if r['classification']=='NAS_recoverable'}
    assert all(r['cell_key'] in ordered_ready for r in wanted), 'Original classified reader/identity STOP before books'
    choices = ordered_comparison_choices(ordered)
    assert all((r['cell_key'],r['comparison_id']) in choices for r in wanted), (
        'Selected comparison has no original ordered-review proof; a passing sibling comparison does not admit it')
    execution_choices = execution_comparison_choices(ordered)
    assert all((r['cell_key'],r['comparison_id']) in execution_choices for r in wanted), (
        'Original cross-cohort execution identity STOP before books; no identity normalization is available')
    completed = {(r['cell_key'],d.get('comparison_id'))
                 for r in classification['rows'] for d in r['deliveries']
                 if d.get('status')=='completed' and d.get('result_ref') and d.get('economic_review_ref')}
    assert all((r['cell_key'],r['comparison_id']) in completed for r in wanted), (
        'Selected comparison has no original completed economic delivery; a sibling cannot admit a blocked review')
    hard_rules(audit_root.parents[2])
    root.mkdir(parents=True)
    (root/'cells').mkdir()
    save(root/'frozen-queue-reference.json', queue_ref)
    (root/'executed-batch-orchestration.py').write_bytes(Path(__file__).read_bytes())
    started = time.perf_counter(); selected = []
    save(root/'dispatch.json', dict(started_at=datetime.now().astimezone().isoformat(),
        queue_ref=queue_ref, expected=len(wanted), author='/root', financial_calls=0,
        production_SQL_writes=0, normal_samples_added=0))
    # The per-cell original check still runs. Check the whole selected source
    # inventory first so another cell cannot repeat a known archive STOP after
    # successful account copies have already accumulated.
    try:
        source_preflight = original_source_preflight(root,read(audit['body_ref']),
            {item['comparison_id'] for item in wanted})
        evidence_preflight = original_review_prerequisites(root,read(audit['body_ref']),
            {item['comparison_id'] for item in wanted})
    except BaseException as exc:
        save(root/'STOP-preflight.json', dict(error=str(exc), traceback=traceback.format_exc(),
            recorded_at=datetime.now().astimezone().isoformat(),
            elapsed_since_dispatch_seconds=time.perf_counter()-started,
            account_copies=0, automatic_retry=False, production_SQL_writes=0, financial_calls=0))
        raise
    for number, item in enumerate(wanted, 1):
        proof_ref = item.get('reuse_proof_ref')
        reused = proof_ref is not None
        if proof_ref is None:
            directory = root/'cells'/f'{number:02}'
            outcomes = []
            original_review_check = delivery.verify_review

            def observed_review_check(ref, *args, **kwargs):
                try:
                    result = original_review_check(ref, *args, **kwargs)
                except Exception as exc:
                    outcomes.append(dict(ref=ref,passed=False,error=str(exc)))
                    raise
                outcomes.append(dict(ref=ref,passed=True))
                return result

            try:
                with patch.object(delivery,'verify_review',observed_review_check):
                    restore_one(audit_root, queue['lane'], item['comparison_id'], directory)
            except BaseException as exc:
                save(root/'STOP.json',dict(failed_item=item,successful_prefix=selected,
                    observed_original_review_checks=outcomes,error=str(exc),traceback=traceback.format_exc(),
                    recorded_at=datetime.now().astimezone().isoformat(),
                    elapsed_since_dispatch_seconds=time.perf_counter()-started,
                    automatic_retry=False,production_SQL_writes=0,financial_calls=0))
                raise
            save(directory/'observed-original-review-checks.json',dict(rows=outcomes,
                original_function_ref=reference(delivery.__file__),results_or_exceptions_changed=False))
            proof_ref = reference(directory/'result.json')
        proof = read(proof_ref)
        assert proof['status']=='passed_original_account_review_and_period_readers'
        assert proof['cell_key']==item['cell_key'] and proof['comparison_id']==item['comparison_id']
        selected.append(dict(cell_key=item['cell_key'], comparison_id=item['comparison_id'],
            candidate_id=proof['candidate_id'], item=proof['item'], cohort=proof['cohort'],
            proof_ref=proof_ref, reused=reused, seconds=proof['elapsed_seconds'], NI=proof['original_NI']))
        save(root/f'verified-prefix-{number:02}.json', dict(cells=selected, adopted_to_status=False))
        print(json.dumps(dict(lane=queue['lane'], ready=number, expected=len(wanted),
            item=proof['item'], cohort=proof['cohort'], reused=reused)), flush=True)
    lane, run_id, denominator = TASKS[queue['lane']]
    production = ReadOnlyProduction()
    with patch.object(central,'CentralStore',lambda *a,**k:production), central.read_evidence_operation():
        body, revision = production.get('research_session', lane+'/'+run_id)
        assert body==read(audit['body_ref']) and revision==audit['production_session_revision']
        ledger = ReadOnlyLedger(lane, workspace=workspace, store=production)
        assert ledger.status()==read(audit['ledger_ref'])
        specs, rows, details = [], [], []
        for entry in selected:
            spec, row, detail = proof_row(entry, body, workspace)
            specs.append(spec); rows.append(row); details.append(detail)
        t = time.perf_counter()
        coverage, refs = pc.progress(body, specs, rows, workspace)
        check_seconds = time.perf_counter()-t
        coverage_ref = save(root/'original-period-check-new-cells.json',
                            dict(coverage=coverage, source_refs=refs, wall_seconds=check_seconds))
        assert coverage['planned']==denominator and coverage['completed']==len(selected) and not coverage['errors']
        missing = {r['candidate_id']+'/'+r['cohort'] for r in coverage['missing_cohorts']}
        assert all(r['cell_key'] not in missing for r in selected)
        after, after_revision = production.get('research_session', lane+'/'+run_id)
        assert after==body and after_revision==revision and ledger.status()==read(audit['ledger_ref'])
    details_ref = save(root/'all-new-original-review-checks.json', dict(rows=details, Root_full_review_all=False))
    restricted = [r for r in details if r['historical_absence']]
    one = restricted[0] if restricted else max(details, key=lambda r:r['NI'])
    two = next((r for r in reversed(details) if r['cell_key']!=one['cell_key']), None)
    samples_ref = save(root/'Root-full-samples.json', dict(rows=[one]+([two] if two else [])))
    milestone = dict(schema='round13_original_lane_NAS_fifty_cell_milestone',
        status='passed_original_readers_and_delta_period_checker', lane=queue['lane'],
        audit_ref=queue['audit_ref'], classification_ref=queue['classification_ref'],
        ordered_inventory_classification_ref=queue['ordered_inventory_classification_ref'],
        original_batch_source_preflight_ref=source_preflight,
        original_full_review_prerequisites_ref=evidence_preflight,
        queue_ref=queue_ref, before_closed=queue['before_closed'], new_closed=len(selected),
        denominator=denominator, cells=selected, original_period_check_ref=coverage_ref,
        original_incremental_check_seconds=check_seconds, all_new_original_reviews_ref=details_ref,
        Root_samples_ref=samples_ref, new_descriptive_limited=len(restricted),
        readback_median_seconds=statistics.median(r['seconds'] for r in selected),
        elapsed_to_Root_review_seconds=time.perf_counter()-started,
        production_SQL_writes=0, financial_calls=0, new_PUBLIC=0, normal_samples_added=0,
        adopted_to_status=False)
    save(root/'milestone.json', milestone)
    print(json.dumps({k:v for k,v in milestone.items() if k!='cells'},ensure_ascii=False),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queue',type=Path,required=True)
    args = parser.parse_args()
    run(reference(args.queue))


if __name__=='__main__':
    main()
