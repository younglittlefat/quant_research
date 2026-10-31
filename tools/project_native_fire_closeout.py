"""Project a completed FIRE batch's original receipts; never write a ledger.

All counts come from verified native receipts. Financial books and successful
accounts are neither calculated nor changed here. Large proof indexes stay NAS.
"""
import argparse
import csv
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import hashlib
import json
import math
from pathlib import Path
import re


def read(path):
    return json.loads(Path(path).read_bytes().decode('utf-8-sig'))


def reference(path):
    path = Path(path)
    data = path.read_bytes()
    return dict(path=str(path), sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data))


def checked(ref):
    actual = reference(ref['path'])
    assert all(actual[key] == value for key, value in ref.items())
    return read(ref['path'])


def save(path, value):
    path = Path(path)
    data = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf8')
    if path.exists():
        assert path.read_bytes() == data, 'Different immutable projection: ' + str(path)
        return reference(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return reference(path)


def instant(value):
    value = re.sub(r'(\.\d{6})\d+(?=[+-]\d\d:\d\d$)', r'\1',
                   value.replace('Z', '+00:00'))
    return datetime.fromisoformat(value)


def maximum(rows, key):
    values = [row[key] for row in rows if row.get(key) is not None]
    return max(values) if values else None


def sampled_mean(rows, key):
    values = [row[key] for row in rows if row.get(key) is not None]
    return sum(values)/len(values) if values else None


def classified_zero_stops(path, failures, state, closed_keys):
    """Transfer only evidenced, previously-new cells; never turn a STOP into closure."""
    if not failures:
        assert path is None
        return []
    assert path is not None, 'Classify every STOP before changing workload categories'
    proof = checked(reference(path))
    assert proof['schema'] == 'Root_FIRE_new_zero_target_blockers_v1'
    assert proof['author'] == '/root' and proof['transferred_counts'] is False
    before = checked(proof['prior_state_ref'])
    for key in ('closure_index_ref', 'lane_workloads', 'remaining_workload'):
        assert before[key] == state[key], 'Classification was prepared against another frontier'
    preflight = checked(proof['closed_input_preflight_ref'])
    assert preflight['status'] == 'passed'
    intake = checked(proof['prior_intake_ref'])
    assert intake['production_writes'] == intake['financial_calls'] == 0
    rows = [checked(ref) for ref in proof['classifications']]
    assert len(rows) == len(failures) == len({row['cell_key'] for row in rows})
    assert {row['item'] for row in rows} == {row['item'] for row in failures}
    for row in rows:
        failure = next(f for f in failures if f['item'] == row['item'])
        assert row['failure_ref'] == failure['failure_ref']
        original = checked(row['failure_ref'])
        assert original['stage'] == 'FIRE_pool_prepare' and original['financial_calls'] == 0
        assert 'Original zero target-difference STOP retained' in original['error']
        assert row['status'] == 'original_zero_target_gate_retained_no_retry'
        assert row['financial_calls'] == 0 and row['formal_closed'] is False
        assert row['remaining_denominator_retained'] is True
        assert row['classification'] == 'evidence_blocked'
        assert row['repairability'] == 'repairable_only_if_user_chooses_rule_change_no_self_approval'
        assert row['cell_key'] not in closed_keys
        assert row['item'] in preflight['selected_items']
        matches = [v for v in intake['rows'] if v['cell_key'] == row['cell_key']]
        assert len(matches) == 1 and matches[0]['item'] == row['item']
        assert matches[0]['classification'] == 'requires_new_M'
        contract = checked(row['contract_ref'])
        source = next(v for v in contract['rows'] if v['item'] == row['item'])
        assert source['source_only_target_events'] == row['source_only_target_events']
        assert source['source_only_target_events']['count'] == 0
    return rows


def classified_pipeline_stops(path, failures, state, closed_keys, public_ref):
    """Project an already-recorded pipeline STOP, retaining its original evidence."""
    proof = checked(reference(path))
    assert proof['schema'] == 'Root_FIRE_new_pipeline_blockers_v1'
    assert proof['author'] == '/root' and proof['transferred_counts'] is False
    before = checked(proof['prior_state_ref'])
    for key in ('closure_index_ref', 'lane_workloads', 'remaining_workload'):
        assert before[key] == state[key], 'Classification was prepared against another frontier'
    assert proof['PUBLIC_ref'] == public_ref
    public = checked(public_ref)
    accepted = checked(public['accepted_deliveries_ref'])['rows']
    rows = [checked(ref) for ref in proof['classifications']]
    assert len(rows) == len(failures) == len({row['cell_key'] for row in rows})
    assert {row['item'] for row in rows} == {row['item'] for row in failures}
    for row in rows:
        assert row['schema'] == 'Root_FIRE_evidenced_pipeline_cell_block_v1'
        assert row['author'] == '/root' and row['transferred_counts'] is False
        failure = next(f for f in failures if f['item'] == row['item'])
        assert row['failure_ref'] == failure['failure_ref']
        original = checked(row['failure_ref'])
        assert original['status'] == 'blocked' and original['stage'] == 'M'
        assert original['successful_accounts_preserved'] is True
        matches = [v for v in accepted if v['comparison_id'] == original['delivery_comparison_id']]
        assert len(matches) == 1 and matches[0]['status'] == 'blocked'
        assert matches[0]['result_ref'] == row['failure_ref']
        worker = checked(row['worker_failure_ref'])
        assert worker['job_ref'] == row['worker_job_ref']
        checked(row['worker_job_ref'])
        assert worker['error']['type'] == 'PermissionError' and '[WinError 5]' in worker['error']['message']
        gate = checked(row['original_quarantine_ref'])
        assert gate['status'] == 'failed' and gate['correctness_passed'] is False
        assert gate['job_result_ref'] == row['worker_failure_ref']
        saved = checked(row['saved_accounts_ref'])
        assert saved['status'] == 'passed' and saved['item'] == row['item']
        assert saved['financial_replays'] == saved['production_SQL_writes'] == 0
        assert saved['gate_recovered'] is saved['formal_closed'] is False
        assert len(saved['rows']) == 5
        assert all(v['all_ten_tables_typed_exact'] and v['manifest_byte_exact'] for v in saved['rows'])
        assert row['status'] == 'isolated_saved_accounts_valid_original_pool_failed'
        assert row['formal_closed'] is False and row['remaining_denominator_retained'] is True
        assert row['financial_rule_changes'] == row['successful_accounts_recomputed'] == 0
        assert row['classification'] == 'evidence_blocked' and row['repairability'] == 'repairable'
        assert row['cell_key'] not in closed_keys
        preflight = checked(row['closed_input_preflight_ref'])
        assert preflight['status'] == 'passed' and row['item'] in preflight['selected_items']
        intake = checked(row['prior_intake_ref'])
        assert intake['production_SQL_writes'] == intake['financial_calls'] == 0
        matches = [v for v in intake['rows'] if v['cell_key'] == row['cell_key']]
        assert len(matches) == 1 and matches[0]['item'] == row['item']
        assert matches[0]['classification'] == 'requires_new_M'
    return rows


def checked_review_selection(path, original_ref):
    """Validate a Root quarantine; every retained computed record stays exact."""
    proof = checked(reference(path))
    assert proof['schema'] == 'Root_FIRE_saved_N_quarantine_selection_v1'
    assert proof['author'] == '/root'
    assert proof['original_M_N_result_ref'] == original_ref
    assert proof['financial_replays'] == proof['production_SQL_writes'] == 0
    original = checked(original_ref)
    selected = checked(proof['selected_M_N_result_ref'])
    excluded = proof['excluded_items']
    assert excluded and len(excluded) == len(set(excluded))
    assert set(excluded) < {row['item'] for row in original['records']}
    retained = [row for row in original['records'] if row['item'] not in excluded]
    failures = proof['Root_failure_rows']
    assert {row['item'] for row in failures} == set(excluded)
    assert selected['records'] == retained
    assert selected['failures'] == original['failures'] + failures
    assert {k:v for k,v in selected.items() if k not in ('records','failures')} == {
        k:v for k,v in original.items() if k not in ('records','failures')}
    for row in failures:
        stop = checked(row['failure_ref'])
        assert stop['schema'] == 'Root_original_N_unresolved_evidence_STOP_v1'
        assert stop['author'] == '/root' and stop['stage'] == 'Root_N_evidence'
        assert stop['financial_replays'] == stop['production_SQL_writes'] == 0
        assert stop['automatic_retry'] is False and stop['successful_accounts_preserved'] is True
        record = next(x for x in original['records'] if x['item'] == row['item'])
        assert stop['original_record'] == record
        number = checked(record['N_ref'])
        assert number['status'] == 'passed_saved_original_ten_books_pending_economic_review'
        roles = checked(number['numeric_payload_refs']['account-numbers.json'])
        unresolved = {name for name,value in roles.items()
            if value['machine_FIFO_tax_read']['status'] ==
               'unresolved_positive_exchange_requires_separate_ancestry_read'}
        assert set(stop['unresolved_roles']) == unresolved and unresolved
        assert all(roles[name]['machine_FIFO_tax_read']['FIFO_certified'] is False
            and roles[name]['machine_FIFO_tax_read']['pending_tax_lots_certified'] is False
            for name in unresolved)
        assert stop['original_N_unchanged'] is True and stop['formal_closed'] is False
    return proof, selected


def classified_source_stops(path, failures, state, closed_keys):
    """Record an original source STOP as unresolved evidence, never raw-data absence."""
    proof = checked(reference(path))
    assert proof['schema'] == 'Root_FIRE_new_source_gate_blockers_v1'
    assert proof['author'] == '/root' and proof['transferred_counts'] is False
    assert proof['financial_calls'] == proof['production_SQL_writes'] == proof['formal_closed'] == 0
    before = checked(proof['prior_state_ref'])
    for key in ('closure_index_ref', 'lane_workloads', 'remaining_workload'):
        assert before[key] == state[key], 'Classification was prepared against another frontier'
    preflight = checked(proof['closed_input_preflight_ref'])
    assert preflight['status'] == 'passed'
    intake = checked(proof['prior_intake_ref'])
    assert intake['financial_calls'] == intake['production_SQL_writes'] == 0
    rows = [checked(ref) for ref in proof['classifications']]
    assert len(rows) == len(failures) == len({row['cell_key'] for row in rows})
    assert {row['item'] for row in rows} == {row['item'] for row in failures}
    for row in rows:
        assert row['schema'] in ('Root_FIRE_evidenced_source_gate_cell_block_v1', 'Root_FIRE_evidenced_N_scope_cell_block_v1')
        assert row['author'] == '/root' and row['transferred_counts'] is False
        failure = next(f for f in failures if f['item'] == row['item'])
        assert row['failure_ref'] == failure['failure_ref']
        original = checked(row['failure_ref'])
        source_stop = row['schema'] == 'Root_FIRE_evidenced_source_gate_cell_block_v1'
        if source_stop:
            assert original['stage'] == 'FIRE_original_contract'
            assert original['financial_calls'] == original['production_writes'] == 0
            # Report an unchanged original Source failure as unresolved.
            # This does not admit its inputs, run M, or close the failed cell.
            assert any(message in original['error'] for message in (
                'EvidenceError: source: missing original FIRE formation inputs',
                'EvidenceError: continuity: Original formula prerequisite fails in early cohort; a later target stream cannot fill that gap',
            ))
            assert row['status'] == 'original_source_gate_retained_no_retry'
        else:
            assert original['schema'] == 'Root_original_N_unresolved_evidence_STOP_v1'
            assert original['stage'] == 'Root_N_evidence' and original['author'] == '/root'
            assert original['financial_replays'] == original['production_SQL_writes'] == 0
            assert original['formal_closed'] is False and original['successful_accounts_preserved'] is True
            assert row['status'] == 'original_N_unresolved_evidence_retained_no_retry'
        assert row['financial_calls'] == row['production_SQL_writes'] == row['financial_rule_changes'] == 0
        assert row['formal_closed'] is False and row['remaining_denominator_retained'] is True
        assert row['raw_data_absence_proved'] is False
        assert row['classification'] == 'evidence_blocked'
        assert row['repairability'] == 'pending_classification'
        assert row['cell_key'] not in closed_keys and row['item'] in preflight['selected_items']
        matches = [v for v in intake['rows'] if v['cell_key'] == row['cell_key']]
        assert len(matches) == 1 and matches[0]['item'] == row['item']
        assert matches[0]['classification'] == 'requires_new_M'
        assert matches[0]['candidate_id'] == row['candidate_id'] and matches[0]['cohort'] == row['cohort']
        if source_stop:
            contract = checked(row['contract_ref'])
            assert any(v['item'] == row['item'] and v['failure_ref'] == row['failure_ref']
                       for v in contract['failures'])
            assert not any(v['item'] == row['item'] for v in contract['rows'])
        else:
            checked(row['review_selection_ref'])
            checked_review_selection(row['review_selection_ref']['path'],
                row['original_M_N_result_ref'])
    return rows


WORKLOAD_FIELDS = ['cohort', 'trading_days', 'new_NI', 'logical_NI_days', 'new_NI_days',
                   'M_seconds_per_NI_day', 'N_seconds_per_NI_day', 'M_seconds_per_new_NI_day']


def workload_columns(cells, work, seconds):
    """M/N both use per-cell requested NI-days, including verified cache reuse.

    A newly computed NI denominator is separate: an all-cache batch has no
    new-NI rate, never an invented zero. Mixed-cohort durations remain explicit.
    """
    logical = work['logical_requested_NI_days']
    fresh = work['newly_computed_NI_days']
    days = sorted({row['sessions'] for row in work['cells']})
    return dict(cohort=';'.join(sorted({row['cohort'] for row in cells})),
        trading_days=';'.join(map(str, days)), new_NI=work['newly_computed_NI'],
        logical_NI_days=logical, new_NI_days=fresh,
        M_seconds_per_NI_day=seconds['M']/logical if logical and seconds['M'] is not None else None,
        N_seconds_per_NI_day=seconds['N']/logical if logical and seconds['N'] is not None else None,
        M_seconds_per_new_NI_day=seconds['M']/fresh if fresh and seconds['M'] is not None else None)


def project(args):
    prefix = args.prefix
    batch = getattr(args, 'batch_id', None) or prefix.name.removeprefix('batch')
    root = prefix.parent
    mnroot = prefix.with_name(prefix.name + '-M-N')
    public_prefix = getattr(args, 'public_prefix', None) or prefix
    publicroot = public_prefix.with_name(public_prefix.name + '-PUBLIC')
    reviewroot = prefix.with_name(prefix.name + '-Root-review')
    output = args.output_root or prefix.with_name(prefix.name + '-closeout')
    state_path = args.status
    state_bytes = state_path.read_bytes()
    state = read(state_path)
    public_end = read(publicroot.with_name(publicroot.name + '-owner-control') / 'owner-end.json')
    assert public_end['status'] == 'completed'
    result = read(publicroot / 'result.json')
    assert result['status'] == 'passed_original_FIRE_batch_PUBLIC_and_native'
    native = checked(result['native_ref'])
    public = checked(result['PUBLIC_ref'])
    assert native['status'] == 'passed_original_batch_native_closure_checks'
    assert public['status'] == checked(public['archive_ref'])['status'] == 'passed'
    cells = native['cells']
    count = len(cells)
    assert count == native['newly_closed'] == public['closed'] == result['formal_closed_cells']
    assert all(not row['already_in_prior_index'] for row in cells)
    assert native['prior_closure_index_ref'] == state['closure_index_ref']
    outer = read(mnroot / 'result.json')
    original_computed = checked(outer['M_N_result_ref'])
    selection_path = getattr(args, 'review_selection', None)
    selection, computed = (checked_review_selection(selection_path, outer['M_N_result_ref'])
        if selection_path else (None, original_computed))
    reviewed_ref = selection['selected_M_N_result_ref'] if selection else outer['M_N_result_ref']
    assert len(computed['records']) == count
    assert args.planned == count + len(computed['failures'])
    ceiling = state['execution']['admitted_worker_ceiling']
    assert ceiling in (3, 5), 'Unknown admitted ceiling; preserve the receipts'
    configured_workers = checked(read(mnroot/'owner-input-ref.json'))['max_workers']
    assert 1 <= configured_workers <= ceiling
    failures = [checked(row['failure_ref']) for row in computed['failures']]
    execution_failures = sum(row.get('stage') in ('M', 'N') for row in failures)
    unknown_failures = sum(row.get('stage') not in ('M','N','prepare_contract','prepare_pool','Root_N_evidence')
        and not any(part in str(entry['failure_ref']['path']) for part in ('prepare_contract','prepare_pool'))
        for row,entry in zip(failures,computed['failures']))
    assert unknown_failures == 0, 'Classify unknown STOP before projecting'
    assert not any(row['normal_sample'] for row in cells), 'Handle normal qualification explicitly'
    authority_ref = reference(reviewroot / 'authority.json')
    authority = checked(authority_ref)
    assert authority['M_N_result_ref'] == reviewed_ref
    assert authority['actual_Root_all_summaries_and_exceptions_reviewed'] is True
    assert {row['item'] for row in authority['economic_reviews']} == {row['item'] for row in cells}
    old_index = checked(state['closure_index_ref'])
    fire = checked(old_index['latest_lane_closure_indexes']['FIRE'])
    prior_rows = fire['historical_native_closures']
    prior_keys = {row['cell_key'] for row in prior_rows}
    new_keys = {row['cell_key'] for row in cells}
    assert len(prior_keys) == fire['closed'] == state['lanes']['FIRE']['closed']
    assert len(new_keys) == count and not prior_keys & new_keys
    pipeline_stops = getattr(args, 'pipeline_stops', None)
    source_stops = getattr(args, 'source_stops', None)
    assert sum(bool(v) for v in (pipeline_stops, source_stops, getattr(args, 'zero_stops', None))) <= 1
    blocked = (classified_source_stops(source_stops, computed['failures'], state,
                                      prior_keys | new_keys) if source_stops else
               classified_pipeline_stops(pipeline_stops, computed['failures'], state,
                                        prior_keys | new_keys, result['PUBLIC_ref']) if pipeline_stops else
               classified_zero_stops(getattr(args, 'zero_stops', None), computed['failures'],
                                     state, prior_keys | new_keys))
    prior = save(output / 'prior-status.json', state)
    new_fire = dict(schema=fire['schema'],
        historical_native_closures=prior_rows + cells,
        prior_closure_index_ref=old_index['latest_lane_closure_indexes']['FIRE'],
        latest_native_ref=result['native_ref'], closed=fire['closed'] + count)
    fire_ref = save(output / 'FIRE-closure-index.json', new_fire)
    report_relative = args.report.as_posix()
    for target in (state['lanes']['FIRE'], state['machine_verified_closure']['FIRE']):
        target['closed'] += count
        target['remaining'] -= count
        if 'confirmed' in target:
            target['confirmed'] = target['closed']
    state['confirmed'] += count
    state['remaining'] -= count
    state['machine_verified_closure'].update(global_closed=state['confirmed'],
        global_remaining=state['remaining'], report=report_relative)
    index = deepcopy(old_index)
    index.update(previous_closure_index_ref=state['closure_index_ref'],
        prior_projection_ref=prior, machine_verified_closure=deepcopy(state['machine_verified_closure']),
        new_native_closures=cells, latest_batch_ref=result['native_ref'])
    index['latest_lane_closure_indexes']['FIRE'] = fire_ref
    index_ref = save(output / 'closure-index-native-bound.json', index)
    mnlaunch = read(prefix.with_name(prefix.name + '-M-N-launch.json'))
    publaunch = read(public_prefix.with_name(public_prefix.name + '-PUBLIC-launch.json'))
    launch_time = lambda launch: instant(launch.get('launched_at', launch['birth_utc']))
    start, pubstart = launch_time(mnlaunch), launch_time(publaunch)
    mnend = instant(read(mnroot.with_name(mnroot.name + '-owner-control') / 'owner-end.json')['ended_at'])
    end = instant(public_end['ended_at'])
    preparation_lineage_path = getattr(args, 'preparation_recovery_ref', None)
    preparation_recovery = None
    preparation_original_prefix = None
    if preparation_lineage_path:
        lineage = checked(reference(preparation_lineage_path))
        assert lineage['schema'] == 'Root_FIRE_saved_preparation_recovery_lineage_v1'
        assert lineage['author'] == '/root' and lineage['resumed_prefix'] == str(prefix)
        assert lineage['initial_M_executions'] == 0 and lineage['Source_Pure_repeated'] is False
        assert lineage['financial_results_changed'] is False
        preparation_original_prefix = Path(lineage['original_prefix'])
        preparation_original_root = preparation_original_prefix.with_name(preparation_original_prefix.name+'-M-N')
        assert not (preparation_original_root/'compute_batch').exists()
        original_failure = checked(lineage['original_STOP_ref'])
        original_preparation_end = checked(lineage['original_owner_end_ref'])
        assert original_preparation_end['status'] == 'STOP'
        assert 'finish existing comparison observations before extending provider authorization' in original_failure['error']
        administrative = checked(lineage['binding_recovery_result_ref'])
        administrative_end = checked(lineage['binding_recovery_owner_end_ref'])
        assert administrative['status'] == 'passed_original_blocked_observation_and_saved_binding_tail'
        assert administrative_end['status'] == 'completed'
        assert administrative['financial_calls'] == administrative['formal_closed'] == 0
        expected_preparation = administrative['retained_preparation_ref']
        extra_administrative = []
        failed_administrative = []
        interrupted_preM = []
        for item in lineage.get('additional_metadata_owners', []):
            extra_outer = checked(item['outer_result_ref'])
            extra = checked(item['stage_result_ref'])
            extra_end = checked(item['owner_end_ref'])
            assert extra_outer['stage_result_ref'] == item['stage_result_ref']
            assert extra['status'] == item['stage_status'] == 'passed_original_saved_pipeline_plan_binding'
            assert extra_end['status'] == 'completed'
            assert extra['financial_calls'] == extra['formal_closed'] == 0
            extra_proof = checked(extra['proof_ref'])
            assert extra_proof['original_preparation_ref'] == expected_preparation
            assert extra_proof['all_original_jobs_and_full_NI_exact']
            assert extra_proof['all_non_code_plan_fields_exact']
            assert extra_proof['source_Pure_repeated'] is False
            expected_preparation = extra['retained_preparation_ref']
            extra_administrative.append(dict(**item, owner_seconds=extra_end['wall_seconds']))
        for item in lineage.get('interrupted_administrative_owners', []):
            failed_end = checked(item['owner_end_ref'])
            assert failed_end['status'] == 'STOP' and item['stage_invoked'] is False
            assert item['central_body_revision_unchanged'] is True
            checked(item['STOP_ref'])
            failed_administrative.append(dict(**item, owner_seconds=failed_end['wall_seconds']))
        for item in lineage.get('interrupted_preM_owners', []):
            interrupted_launch = checked(item['launch_ref'])
            interrupted_exit = checked(item['exit_observation_ref'])
            interrupted_incident = checked(item['incident_ref'])
            assert item['owner_end_ref'] is None and item['original_owner_end_unknown'] is True
            assert interrupted_exit['OS_handle_exit_observed'] is True
            assert interrupted_exit['financial_workers_terminated'] == 0
            assert interrupted_incident['completed_M'] == interrupted_incident['provider_pool_receipts'] == 0
            assert interrupted_incident['successful_account_manifests'] == 0
            assert not interrupted_incident['worker_peak_rows']
            lower = (instant(interrupted_exit['interrupt_requested_utc'])-launch_time(interrupted_launch)).total_seconds()
            upper = (instant(interrupted_exit['exit_observed_utc'])-launch_time(interrupted_launch)).total_seconds()
            assert 0 <= lower <= upper
            interrupted_preM.append(dict(**item, owner_span_lower_bound_seconds=lower,
                owner_span_upper_bound_seconds=upper, exact_exit_time_unknown=True))
        assert outer['preparation_ref'] == expected_preparation == lineage['recovered_preparation_ref']
        retained_clock = read(mnroot/'retained-preparation.json')
        assert retained_clock['preparation_ref'] == outer['preparation_ref']
        assert retained_clock['status'] == 'passed' and retained_clock['Source_Pure_repeated'] is False
        saved = checked(outer['preparation_ref'])
        assert saved['contract_ref'] == outer['contract_ref'] and saved['financial_calls'] == saved['Source_changes'] == 0
        assert {row['item'] for row in saved['cells']} == {row['item'] for row in original_computed['records']}
        original_preparation_launch = checked(lineage['original_launch_ref'])
        start = launch_time(original_preparation_launch)
        preparation_recovery = dict(lineage_ref=reference(preparation_lineage_path),
            original_launch_ref=lineage['original_launch_ref'], original_owner_end_ref=lineage['original_owner_end_ref'],
            administrative_result_ref=lineage['binding_recovery_result_ref'],
            administrative_owner_end_ref=lineage['binding_recovery_owner_end_ref'],
            original_owner_seconds=original_preparation_end['wall_seconds'],
            administrative_owner_seconds=administrative_end['wall_seconds'],
            stopped_to_resumed_wait_seconds=(launch_time(mnlaunch)-instant(original_preparation_end['ended_at'])).total_seconds()-administrative_end['wall_seconds'],
            financial_calls_before_resumed_M=0, original_Source_Pure_repeated=False)
        if extra_administrative or failed_administrative or interrupted_preM:
            known_admin = sum(row['owner_seconds'] for row in [*extra_administrative, *failed_administrative])
            lower_span = sum(row['owner_span_lower_bound_seconds'] for row in interrupted_preM)
            upper_span = sum(row['owner_span_upper_bound_seconds'] for row in interrupted_preM)
            wait_without_interrupted = preparation_recovery['stopped_to_resumed_wait_seconds']-known_admin
            preparation_recovery.update(
                additional_metadata_owners=extra_administrative,
                interrupted_administrative_owners=failed_administrative,
                interrupted_preM_owners=interrupted_preM,
                stopped_to_resumed_wait_seconds=wait_without_interrupted-upper_span,
                stopped_to_resumed_wait_upper_bound_seconds=wait_without_interrupted-lower_span,
                wait_clock_basis='Residual bounded by actual interrupt-request/exit-observation instants; no forged owner-end.',
                nested_original_Source_seconds=checked(lineage['original_contract_clock_ref'])['wall_seconds'],
                original_failed_pool_subphase_unknown=lineage.get('original_pool_clock_unknown', False))
        assert preparation_recovery['stopped_to_resumed_wait_seconds'] >= 0
    preM_recovery = None
    preM_path = getattr(args, 'pre_m_recovery_ref', None)
    if preM_path:
        assert not preparation_recovery and not getattr(args, 'original_prefix', None)
        preM = checked(reference(preM_path))
        assert preM['schema'] == 'Root_FIRE_preM_metadata_recovery_lineage_v1' and preM['author'] == '/root'
        assert preM['resumed_prefix'] == str(prefix)
        assert preM['initial_M_executions'] == 0 and preM['Source_Pure_repeated'] is False
        assert preM['financial_results_changed'] is False
        preM_original = Path(preM['original_prefix'])
        preM_launch = checked(preM['original_launch_ref'])
        observed_exit = checked(preM['original_interruption_ref'])
        assert observed_exit['schema'] == 'Root_explicit_known_owner_interruption_observation_v1'
        assert observed_exit['pid'] == preM_launch['pid'] and observed_exit['birth_utc'] == preM_launch['birth_utc']
        assert observed_exit['original_owner_end_missing'] and observed_exit['production_worker_terminated'] is False
        zero = checked(preM['post_exit_zero_M_ref'])
        assert zero['status'] == 'passed' and zero['M_clock_count'] == zero['account_manifest_count'] == zero['pool_dispatch_count'] == 0
        preM_root = preM_original.with_name(preM_original.name+'-M-N')
        assert not (preM_root.with_name(preM_root.name+'-owner-control')/'owner-end.json').exists()
        assert not list((preM_root/'compute_batch/output').glob('items/*/M-clock.json'))
        assert not list((preM_root/'compute_batch/output/M').rglob('manifest.json'))
        for failure_ref in zero['failures']:
            assert 'representative validation is stale for this implementation' in checked(failure_ref)['error']
        preM_admin = checked(preM['representative_refresh_result_ref'])
        preM_admin_end = checked(preM['representative_refresh_owner_end_ref'])
        refreshed = checked(preM_admin['stage_result_ref'])
        assert preM_admin_end['status'] == 'completed'
        assert refreshed['status'] == 'passed_saved_account_pipeline_representative_refresh'
        assert refreshed['financial_calls'] == refreshed['source_changes'] == refreshed['new_closed'] == 0
        assert refreshed['all_ten_tables_exact'] and refreshed['all_audit_fields_exact']
        assert outer['preparation_ref'] == preM['recovered_preparation_ref']
        preM_retained = read(mnroot/'retained-preparation.json')
        assert preM_retained['preparation_ref'] == outer['preparation_ref']
        assert preM_retained['Source_Pure_repeated'] is False
        saved = checked(outer['preparation_ref'])
        assert saved['contract_ref'] == outer['contract_ref'] and saved['financial_calls'] == saved['Source_changes'] == 0
        expected = {row['item'] for row in saved['cells']}
        assert expected == {row['item'] for row in original_computed['records']} | {row['item'] for row in original_computed['failures']}
        start = launch_time(preM_launch)
        interrupted_seconds = (instant(observed_exit['OS_exit_utc'])-start).total_seconds()
        wait_seconds = (launch_time(mnlaunch)-instant(observed_exit['OS_exit_utc'])).total_seconds()-preM_admin_end['wall_seconds']
        assert interrupted_seconds >= 0 and wait_seconds >= 0
        preM_recovery = dict(lineage_ref=reference(preM_path),
            interrupted_owner_OS_exit_observation_ref=preM['original_interruption_ref'],
            original_owner_end_missing=True, original_owner_seconds=interrupted_seconds,
            representative_refresh_owner_seconds=preM_admin_end['wall_seconds'],
            recovery_wait_seconds=wait_seconds, financial_calls_before_resumed_M=0,
            Source_Pure_repeated=False, authoritative_owner_end_fabricated=False)
    compute = Path(outer['M_N_result_ref']['path']).parent
    original_prefix = getattr(args, 'original_prefix', None)
    original_compute = None
    recovery = None
    intermediate_prefixes = getattr(args, 'interrupted_prefix', None) or []
    failed_publics = []
    for prior_prefix in getattr(args, 'interrupted_public_prefix', None) or []:
        prior_public = prior_prefix.with_name(prior_prefix.name+'-PUBLIC')
        prior_input = checked(read(prior_public/'owner-input-ref.json'))
        assert prior_input['M_N_result_ref'] == reviewed_ref
        assert prior_input['Root_batch_review_authority_ref'] == authority_ref
        end_ref = reference(prior_public.with_name(prior_public.name+'-owner-control')/'owner-end.json')
        failure = checked(end_ref)
        assert failure['status'] == 'STOP'
        failed_publics.append(dict(end_ref=end_ref, owner_seconds=failure['wall_seconds'],
            launch_ref=reference(prior_prefix.with_name(prior_prefix.name+'-PUBLIC-launch.json'))))
    assert not intermediate_prefixes or original_prefix
    if original_prefix:
        assert outer.get('stage') == 'resume_saved_batch'
        original_root = original_prefix.with_name(original_prefix.name+'-M-N')
        original_launch = read(original_prefix.with_name(original_prefix.name+'-M-N-launch.json'))
        original_end = read(original_root.with_name(original_root.name+'-owner-control')/'owner-end.json')
        assert original_end['status'] == 'STOP'
        saved_request = checked(read(mnroot/'owner-input-ref.json'))
        original_compute = original_root/'compute_batch/output'
        assert Path(saved_request['stage_request']['original_M_root']).resolve() == (original_compute/'M').resolve()
        assert saved_request['stage_request']['financial_calls_authorized'] is False
        proofs = read(compute/'saved-M-proofs.json')
        assert {r['item'] for r in proofs} == {r['item'] for r in cells}
        assert all(r['status'] == 'passed' and r['financial_calls'] == r['successful_accounts_recomputed'] == 0
                   and r['existing_summary_ref'] == r['result_ref'] for r in proofs)
        original_request = checked(read(original_root/'owner-input-ref.json'))
        configured_workers = original_request['max_workers']
        start = launch_time(original_launch)
        recovery = dict(original_owner_end_ref=reference(original_root.with_name(original_root.name+'-owner-control')/'owner-end.json'),
            original_owner_seconds=original_end['wall_seconds'],
            stopped_to_resume_seconds=(launch_time(mnlaunch)-instant(original_end['ended_at'])).total_seconds(),
            resume_owner_seconds=outer['owner_wall_seconds'],
            saved_M_proofs_ref=reference(compute/'saved-M-proofs.json'), successful_accounts_recomputed=0)
        interrupted = []
        for prior_prefix in intermediate_prefixes:
            prior_root = prior_prefix.with_name(prior_prefix.name+'-M-N')
            prior_input = checked(read(prior_root/'owner-input-ref.json'))
            assert prior_input['mode'] == 'resume_saved_batch'
            assert prior_input['stage_request']['preparation_ref'] == saved_request['stage_request']['preparation_ref']
            assert prior_input['stage_request']['original_M_root'] == saved_request['stage_request']['original_M_root']
            assert prior_input['stage_request']['financial_calls_authorized'] is False
            end_ref = reference(prior_root.with_name(prior_root.name+'-owner-control')/'owner-end.json')
            failed = checked(end_ref)
            assert failed['status'] == 'STOP'
            interrupted.append(dict(end_ref=end_ref,owner_seconds=failed['wall_seconds']))
        recovery['interrupted_saved_tails'] = interrupted
        recovery['stopped_to_resume_seconds'] -= sum(row['owner_seconds'] for row in interrupted)
        assert recovery['stopped_to_resume_seconds'] >= 0
    preparation_parts = {}
    phase_root = mnroot
    if original_prefix:
        phase_root = original_root
    if outer.get('cached_binding_result_ref'):
        binding = checked(outer['cached_binding_result_ref'])
        assert binding['status'] == 'passed_original_FIRE_cached_runtime_binding_chain'
        phase_root = mnroot/'first-batch'
        for name in ('prepare_runtime_binding', 'install_runtime_binding'):
            preparation_parts[name] = read(mnroot/name/'phase-clock.json')['wall_seconds']
    contract_receipt = None
    preparation_dispatch_gap = None
    if 'family_binding_result_ref' in outer:
        binding = checked(outer['family_binding_result_ref'])
        assert binding['status'] == 'passed_FIRE_execution_family_binding'
        contract_root = Path(outer['contract_ref']['path']).parents[1]
        contract_result = read(contract_root/'result.json')
        assert contract_result['stage_result_ref'] == outer['contract_ref']
        contract_launch = read(contract_root.with_name(contract_root.name+'-launch.json'))
        start = launch_time(contract_launch)
        contract_end = read(contract_root.with_name(contract_root.name+'-owner-control')/'owner-end.json')
        assert contract_end['status'] == 'completed'
        preparation_dispatch_gap = (launch_time(mnlaunch)-instant(contract_end['ended_at'])).total_seconds()
        assert preparation_dispatch_gap >= 0
        contract_receipt = checked(contract_result['production_receipt_ref'])
        preparation_parts['contract_stage'] = checked(outer['contract_ref'])['wall_seconds']
        for phase in ('prepare_family', 'install_family'):
            preparation_parts[phase] = read(mnroot/phase/'phase-clock.json')['wall_seconds']
        preparation_parts['retained_preparation_read'] = read(mnroot/'first-batch/retained-preparation.json')['wall_seconds']
        if binding.get('admitted_family_transport_ref'):
            transport = checked(binding['admitted_family_transport_ref'])
            assert transport['schema'] == 'Root_FIRE_admitted_annual_model_transport_v1'
            assert transport['financial_replays'] == transport['production_SQL_writes'] == 0
            preparation_parts['admitted_model_metadata_transport'] = transport['wall_seconds']
    elif preparation_recovery:
        if lineage.get('original_pool_profile_clock_ref') is not None:
            preparation_parts['original_contract'] = checked(lineage['original_contract_clock_ref'])['wall_seconds']
            preparation_parts['original_failed_pool_profile'] = checked(lineage['original_pool_profile_clock_ref'])['wall_seconds']
        else:
            assert lineage['original_pool_clock_unknown'] is True
            assert lineage['original_preparation_owner_is_measured_aggregate'] is True
            preparation_parts['original_failed_preparation_owner_measured_aggregate'] = original_preparation_end['wall_seconds']
        preparation_parts['blocked_observation_and_saved_binding_tail_owner'] = administrative_end['wall_seconds']
        preparation_parts['retained_preparation_read'] = retained_clock['wall_seconds']
        for index, item in enumerate(extra_administrative):
            preparation_parts['additional_metadata_owner_'+str(index)] = item['owner_seconds']
        for index, item in enumerate(failed_administrative):
            preparation_parts['failed_noninvoked_metadata_owner_'+str(index)] = item['owner_seconds']
    elif preM_recovery:
        preparation_parts['original_contract'] = checked(preM['original_contract_clock_ref'])['wall_seconds']
        preparation_parts['original_pool_profile'] = checked(preM['original_pool_profile_clock_ref'])['wall_seconds']
        preparation_parts['original_saved_representative_refresh'] = preM_admin_end['wall_seconds']
        preparation_parts['retained_preparation_read'] = preM_retained['wall_seconds']
    else:
        for phase in ('prepare_contract', 'prepare_pool'):
            preparation_parts[phase] = read(phase_root/phase/'phase-clock.json')['wall_seconds']
    clocks = lambda name: sum(read((original_compute if name == 'M-clock.json' and original_compute else compute)/'items'/row['item']/name)['wall_seconds']
                              for row in original_computed['records'])
    nclock = compute/'N-batch-clock.json'
    seconds = dict(preparation=sum(preparation_parts.values()),
        M=clocks('M-clock.json'), N=read(nclock)['wall_seconds'] if nclock.exists() else clocks('N-clock.json'),
        M_archive_readback=read(compute/'M-readback-clock.json')['wall_seconds'],
        PUBLIC=read(publicroot/'publish_batch/phase-clock.json')['wall_seconds'],
        closure=native['wall_seconds'], Root_review_and_dispatch=(pubstart-mnend).total_seconds(),
        whole_batch=(end-start).total_seconds(), M_N_owner=outer['owner_wall_seconds'])
    if outer.get('cached_binding_result_ref'):
        seconds['one_time_runtime_binding'] = sum(preparation_parts[name] for name in
            ('prepare_runtime_binding', 'install_runtime_binding'))
    if preparation_dispatch_gap is not None:
        seconds['preparation_to_M_owner_Root_dispatch'] = preparation_dispatch_gap
    if recovery:
        seconds.update(recovery_owner=recovery['resume_owner_seconds'],
            recovery_wait=recovery['stopped_to_resume_seconds'],
            original_failed_owner=recovery['original_owner_seconds'],
            interrupted_saved_tail_owners=sum(row['owner_seconds'] for row in recovery['interrupted_saved_tails']))
    if preparation_recovery:
        seconds.update(original_failed_preparation_owner=preparation_recovery['original_owner_seconds'],
            administrative_preparation_recovery_owner=preparation_recovery['administrative_owner_seconds'],
            preparation_recovery_wait=preparation_recovery['stopped_to_resumed_wait_seconds'])
    if preparation_recovery and interrupted_preM:
        seconds.pop('preparation_recovery_wait')
        seconds.update(
            preparation_recovery_wait_lower_bound=preparation_recovery['stopped_to_resumed_wait_seconds'],
            preparation_recovery_wait_upper_bound=preparation_recovery['stopped_to_resumed_wait_upper_bound_seconds'],
            interrupted_preM_owner_span_lower_bound=sum(row['owner_span_lower_bound_seconds'] for row in interrupted_preM),
            interrupted_preM_owner_span_upper_bound=sum(row['owner_span_upper_bound_seconds'] for row in interrupted_preM))
        seconds['administrative_preparation_recovery_owner'] += sum(row['owner_seconds'] for row in extra_administrative)
        seconds['noninvoked_administrative_STOP_owner'] = sum(row['owner_seconds'] for row in failed_administrative)
    if preM_recovery:
        seconds.update(original_interrupted_preM_owner=preM_recovery['original_owner_seconds'],
            representative_refresh_owner=preM_recovery['representative_refresh_owner_seconds'],
            preM_recovery_wait=preM_recovery['recovery_wait_seconds'])
    previous_clock = checked(state['last_batch']['timing_ref'])
    previous_end = instant(previous_clock['start_time'])+timedelta(seconds=previous_clock['seconds']['whole_batch'])
    assert start >= previous_end
    interbatch_gap = (start-previous_end).total_seconds()
    timing_ref = save(output/'phase-clocks.json', dict(
        schema='native_FIRE_measured_phase_clocks_v1', seconds=seconds,
        preparation_parts=preparation_parts, recovery=recovery,
        **(dict(pre_M_recovery=preM_recovery) if preM_recovery else {}),
        **(dict(preparation_recovery=preparation_recovery) if preparation_recovery else {}),
        preceding_batch_to_start_seconds=interbatch_gap,
        preceding_closure_to_this_closure_seconds=(end-previous_end).total_seconds(),
        start_time=start.isoformat(),
        launch_clock_basis='Recorded launched_at, or OS process birth where launched_at was not recorded; original launch files unchanged.',
        whole_timing_complete=True, phase_timing_complete=False,
        N_scope='Full parallel N batch span' if nclock.exists() else 'Sum of original serial N clocks',
        scope='Production preparation owner start through PUBLIC completion; family admission included when applicable; wrapper/cache/packet residual unassigned.'))
    telemetry = getattr(args, 'resource_root', None) or root/('resource-batch'+batch)
    telemetry_roots = [telemetry]
    if preparation_recovery:
        telemetry_roots.insert(0, preparation_original_prefix.with_name(preparation_original_prefix.name+'-resource'))
    if original_prefix:
        telemetry_roots.insert(0, original_prefix.parent/('resource-batch'+batch))
        telemetry_roots[1:1] = [p.parent/('resource-batch'+batch) for p in intermediate_prefixes]
    if public_prefix != prefix:
        telemetry_roots.append(public_prefix.parent/('resource-batch'+batch))
    if preM_recovery:
        telemetry_roots.insert(0, Path(preM['original_resource_root']))
    if preparation_recovery and lineage.get('resource_segments'):
        telemetry_roots = [*[Path(item['root']) for item in lineage['resource_segments']], *telemetry_roots]
    telemetry_roots = list(dict.fromkeys(telemetry_roots))
    samples = [json.loads(line) for folder in telemetry_roots
        for line in (folder/'samples.jsonl').read_bytes().splitlines() if line.strip()]
    if preM_recovery:
        switch = instant(read(telemetry/'metadata.json')['started_utc'])
        old_root = Path(preM['original_resource_root'])
        samples = [json.loads(line) for folder in telemetry_roots
            for line in (folder/'samples.jsonl').read_bytes().splitlines() if line.strip()
            and (folder != old_root or instant(json.loads(line)['utc']) < switch)]
    if preparation_recovery and lineage.get('resource_segments'):
        cutoffs = {Path(item['root']):instant(read(item['next_segment_metadata'])['started_utc'])
            for item in lineage['resource_segments']}
        samples = [json.loads(line) for folder in telemetry_roots
            for line in (folder/'samples.jsonl').read_bytes().splitlines() if line.strip()
            and (folder not in cutoffs or instant(json.loads(line)['utc']) < cutoffs[folder])]
    samples = [row for row in samples if start <= instant(row['utc']) <= end]
    assert samples
    meta = read(telemetry/'metadata.json')
    sampling_refs = []
    sampler_peaks = []
    sampling_gaps = []
    for folder in telemetry_roots:
        sample_ref = reference(folder/'samples.jsonl')
        if (folder/'end.json').exists():
            end_ref = reference(folder/'end.json')
            sampler_peaks.extend(checked(end_ref)['process_peaks'])
            sampling_refs.append(dict(samples_ref=sample_ref, end_ref=end_ref))
        else:
            assert preparation_recovery and folder == preparation_original_prefix.with_name(preparation_original_prefix.name+'-resource')
            explicit_path = preparation_original_prefix.with_name(preparation_original_prefix.name+'-original-resource-explicit-stop.json')
            explicit_ref = reference(explicit_path)
            explicit = checked(explicit_ref)
            assert explicit['schema'] == 'Root_own_resource_task_explicit_stop_v1'
            assert explicit['observed_state_after_stop'] == 'Ready' and explicit['samples_ref'] == sample_ref
            preserved = [json.loads(line) for line in (folder/'samples.jsonl').read_bytes().splitlines() if line.strip()]
            last_preserved = preserved[-1]
            assert last_preserved['utc'] == explicit['last_sample_utc']
            sampler_peaks.extend(last_preserved['process_peaks'])
            sampling_refs.append(dict(samples_ref=sample_ref, end_ref=None, explicit_stop_ref=explicit_ref,
                peak_source='Last actual cumulative sampled process_peaks; missing normal sampler end retained.'))
            sampling_gaps.append(dict(resource_root=str(folder), normal_end_receipt_missing=True,
                last_actual_sample_utc=last_preserved['utc'], explicit_stop_ref=explicit_ref,
                scope='Only observed peaks through last saved sample; administrative recovery owner was not sampled.'))
    if preM_recovery:
        sampling_gaps.append(dict(
            scope='Aggregate system metrics cover the representative refresh; its owner peak was not assigned by the original interrupted-owner sampler. No zero owner peak is inferred.',
            representative_refresh_owner_end_ref=preM['representative_refresh_owner_end_ref']))
    if preparation_recovery and (extra_administrative or failed_administrative):
        sampling_gaps.append(dict(
            scope='System aggregates cover metadata recovery owners; their process peaks were not attributed by samplers pinned to the interrupted owners. No zero owner peak inferred.',
            metadata_owner_end_refs=[row['owner_end_ref'] for row in [*extra_administrative, *failed_administrative]],
            original_binding_tail_owner_end_ref=lineage['binding_recovery_owner_end_ref']))
    peaks = sampler_peaks
    for folder in telemetry_roots:
        other = read(folder/'metadata.json')
        assert (other['logical_processors'], other['total_memory_bytes']) == (meta['logical_processors'], meta['total_memory_bytes'])
    workers = [row for row in peaks if row['role'] == 'python_worker' and instant(row['birth_utc']) >= start]
    owner_ids = {mnlaunch['pid'], publaunch['pid']}
    if preM_recovery:
        owner_ids.add(preM_launch['pid'])
    if preparation_recovery:
        owner_ids.add(original_preparation_launch['pid'])
        owner_ids.update(checked(row['launch_ref'])['pid'] for row in interrupted_preM)
    owner_ids.update(checked(row['launch_ref'])['pid'] for row in failed_publics)
    if original_prefix:
        owner_ids.add(original_launch['pid'])
        owner_ids.update(read(p.with_name(p.name+'-M-N-launch.json'))['pid'] for p in intermediate_prefixes)
    owners = [row for row in peaks if row['role'] == 'owner' and row['pid'] in owner_ids]
    assert workers and owners
    worker_peak = max(max(row['peak_working_set_bytes'], row['peak_paged_memory_bytes']) for row in workers)
    available = min(row['interval_min_available_bytes'] for row in samples)
    event_paths = [compute/'resource-dispatch-events.jsonl']
    if original_compute:
        event_paths.insert(0, original_compute/'resource-dispatch-events.jsonl')
        event_paths[1:1] = [p.with_name(p.name+'-M-N')/'stage-output/resource-dispatch-events.jsonl' for p in intermediate_prefixes]
    missing_event_paths = [str(path) for path in event_paths if not path.exists()]
    event_paths = [path for path in event_paths if path.exists()]
    events = [json.loads(line) for path in event_paths for line in path.read_bytes().splitlines() if line.strip()]
    dispatch_available = [row['available_bytes'] for row in events if row.get('available_bytes') is not None]
    minimum_available = min([available, *dispatch_available])
    connections = dict(M_N_parent=checked(outer['production_receipt_ref'])['central_connections'],
        PUBLIC_native_parent=checked(result['production_receipt_ref'])['central_connections'])
    if contract_receipt is not None:
        connections['contract_parent'] = contract_receipt['central_connections']
    if recovery:
        connections['failed_original_owner'] = dict(available=False,connections=None,
            scope='No final connection receipt at archive STOP; not assumed zero.')
    if preparation_recovery:
        connections['failed_preparation_owner'] = dict(available=False, connections=None,
            scope='No final parent connection counter at original failed preparation; not assumed zero.')
        connections['administrative_preparation_recovery_owner'] = dict(available=False, connections=None,
            scope='Original API maintenance owner used batch connections but was not counter-instrumented; not assumed zero.')
    if preparation_recovery:
        if lineage.get('binding_recovery_outer_result_ref'):
            admin_outer = checked(lineage['binding_recovery_outer_result_ref'])
            connections['administrative_preparation_recovery_owner'] = checked(admin_outer['production_receipt_ref'])['central_connections']
        for index, item in enumerate(extra_administrative):
            admin_outer = checked(item['outer_result_ref'])
            connections['additional_metadata_owner_'+str(index)] = checked(admin_outer['production_receipt_ref'])['central_connections']
        for index, item in enumerate(failed_administrative):
            connections['noninvoked_administrative_STOP_'+str(index)] = dict(available=False,connections=None,
                scope='Pre-stage STOP has no final counter; body revision unchanged is not a zero connection count.')
        for index, item in enumerate(interrupted_preM):
            connections['interrupted_preM_owner_'+str(index)] = dict(available=False,connections=None,
                scope='Only OS exit observation retained; no final counter, not assumed zero.')
    if preM_recovery:
        connections['interrupted_preM_owner'] = dict(available=False,connections=None,
            scope='No final parent connection counter after explicit OS interruption; not assumed zero.')
        connections['representative_refresh_owner'] = checked(preM_admin['production_receipt_ref'])['central_connections']
    connections['sum_not_simultaneous'] = sum(row['connections'] for row in connections.values() if row['connections'] is not None)
    connections['all_parent_instances_counted'] = recovery is None and not failed_publics and preparation_recovery is None and preM_recovery is None
    connections['failed_PUBLIC_owner_refs'] = failed_publics
    connections['scope'] = 'Listed parent instances only; independent worker connections excluded; not simultaneous sockets. Resource owner peaks cover M/N and PUBLIC owners only.'
    full_samples = [row for row in samples if not row.get('final_partial_interval')]
    assert full_samples, 'No complete resource sample'
    last = full_samples[-1]
    resources = dict(schema='native_batch_resource_summary_v1',
        scope='Production launch through PUBLIC completion; sampled.', logical_processors=meta['logical_processors'],
        total_memory_bytes=meta['total_memory_bytes'], samples=len(samples),
        sampled_min_available_bytes=available, sampled_min_available_fraction=available/meta['total_memory_bytes'],
        min_available_bytes_including_dispatch=minimum_available,
        dispatch_min_available_bytes=min(dispatch_available) if dispatch_available else None,
        cpu_mean_pct=sampled_mean(samples, 'interval_cpu_mean_pct'),
        cpu_samples_available=sum(row.get('interval_cpu_mean_pct') is not None for row in samples),
        cpu_samples_missing=sum(row.get('interval_cpu_mean_pct') is None for row in samples),
        cpu_mean_scope='Mean of available sampled intervals; missing samples remain unknown, never zero.',
        cpu_peak_pct=maximum(samples,'interval_cpu_peak_pct'),
        external_5min_last_cpu_cores=last['external_cpu_mean_cores'],
        external_5min_last_working_set_bytes=last['external_working_set_mean_bytes'],
        night_5min_last_cpu_cores=last['night_cpu_mean_cores'],
        night_5min_last_working_set_bytes=last['night_working_set_mean_bytes'],
        night_scope='Path/command proxy may be incomplete; null means unidentified.',
        max_sampled_concurrent_workers=maximum(samples,'observed_python_workers'),
        worker_peak_bytes_for_formula=worker_peak, worker_peaks=workers, owner_peaks=owners,
        owner_peak_bytes=max(max(row['peak_working_set_bytes'],row['peak_paged_memory_bytes']) for row in owners),
        system_TCP_peak=maximum(samples,'interval_peak_tcp'),
        system_mysql_established_peak=maximum(samples,'interval_peak_mysql_system'),
        owner_tree_mysql_established_peak=maximum(samples,'sampled_owner_mysql_established'),
        parent_CentralStore_connections=connections,
        dispatch_cap_counts=dict(Counter(str(row['cap']) for row in events if 'cap' in row)),
        downshifts=[row for row in events if row['event'] == 'downshift'],
        dispatch_memory_margin_bytes=minimum_available-worker_peak-meta['total_memory_bytes']*.20,
        current_admitted_max_workers=ceiling, configured_M_workers=configured_workers,
        N_workers=2 if nclock.exists() else 1,
        samples_ref=reference(telemetry/'samples.jsonl'), process_peaks_ref=reference(telemetry/'end.json'),
        all_sampling_refs=sampling_refs,
        **(dict(sampling_gaps=sampling_gaps) if sampling_gaps else {}),
        dispatch_event_refs=[reference(path) for path in event_paths],
        missing_dispatch_event_paths=missing_event_paths,
        limitations='2s memory/CPU/TCP,5s process,15s database samples; working sets may share memory. Configured ceiling is not sampled active workers; this is a production measurement, not paired A/B.')
    resource_ref = save(output/'resource-summary.json', resources)
    if original_compute:
        from observe_native_batch import workload
        work = workload(outer['M_N_result_ref'], outer['preparation_ref'], original_compute_root=original_compute)
        assert not work['unknown_work'] and {row['item'] for row in work['cells']} == {row['item'] for row in original_computed['records']}
        outer['M_workload_ref'] = save(output/'original-M-workload.json', work)
    else:
        work = checked(outer['M_workload_ref'])
    normalized = workload_columns(cells, work, seconds)
    baseline = state['resources']['baseline_comparison_ref']
    if args.baseline_report:
        old = read(args.baseline_report)
        old_work = checked(old['M_normalization'])
        old_resources = checked(old['resource_ref'])
        assert old['blocked'] == 0 and old['closed'] == count
        old_native = checked(old['native_ref'])
        assert {row['cohort'] for row in [*cells, *old_native['cells']]} == {'cash_start_2025'}
        assert work['newly_computed_NI_days'] == 243*work['newly_computed_NI']
        assert old_work['newly_computed_NI_days'] == 243*old_work['newly_computed_NI']
        baseline = save(output/'same-class-worker-baseline.json', dict(
            schema='native_FIRE_adjacent_batch_timing_comparison_v1',
            baseline_ref=reference(args.baseline_report), current_timing_ref=timing_ref,
            baseline_workers=old_resources.get('configured_M_workers', old_resources.get('current_admitted_max_workers')),
            current_workers=configured_workers, baseline_seconds=old['seconds'], current_seconds=seconds,
            ratios_current_over_baseline={key:seconds[key]/old['seconds'][key]
                for key in ('M','N','whole_batch')},
            baseline_new_NI_days=old_work['newly_computed_NI_days'], current_new_NI_days=work['newly_computed_NI_days'],
            normalized_M_ratio=work['M_seconds_per_new_NI_day']/old_work['M_seconds_per_new_NI_day'],
            baseline_resource_ref=old['resource_ref'], current_resource_ref=resource_ref,
            scope='FIRE ordinary cash_start_2025, 243 sessions, same account-role contract; adjacent different candidates.',
            limitations='Not paired A/B or a causal worker-count estimate. Source, cache mix, external load and one-time binding differ; all actual time remains included.'))
    milestone = dict(schema='Root_FIRE_batch_closure_milestone_v1', author='/root', batch='FIRE-'+batch,
        Source=native['source_version'], planned=args.planned, closed=count, blocked=len(computed['failures']),
        execution_failures=execution_failures, global_closed=state['confirmed'], remaining=state['remaining'],
        qualification='Descriptive-limited closure;zero scientific promotions.',
        native_ref=result['native_ref'], PUBLIC_ref=result['PUBLIC_ref'], Root_authority_ref=authority_ref,
        Root_read_observations_ref=reference(reviewroot/'observations.json'),
        Root_full_sample_ref=reference(reviewroot/'full-review-read-receipt.json'),
        FIRE_closure_index_ref=fire_ref, closure_index_ref=index_ref, timing_ref=timing_ref,
        seconds=seconds, M_normalization=outer['M_workload_ref'], workload_normalization=normalized, resource_ref=resource_ref,
        baseline_comparison_ref=baseline, prior_status_ref=prior,
        UTC=end.isoformat(), projection_entry_ref=reference(__file__),
        limitations='Actual original PUBLIC/archive/native checks and Root review; not a3/6 or parallel-N speed claim.')
    if selection:
        milestone['Root_N_quarantine_selection_ref'] = reference(selection_path)
    if preparation_recovery:
        milestone['preparation_recovery'] = preparation_recovery
    if preM_recovery:
        milestone['pre_M_recovery'] = preM_recovery
    if args.prior_incident:
        milestone['prior_preparation_incident_ref'] = reference(args.prior_incident)
    if blocked:
        key = ('classified_source_stops_ref' if source_stops else
               'classified_pipeline_stops_ref' if pipeline_stops else 'classified_zero_stops_ref')
        milestone[key] = reference(source_stops or pipeline_stops or args.zero_stops)
    if recovery:
        milestone['recovery'] = recovery
    if failed_publics:
        milestone['interrupted_PUBLIC_attempts'] = failed_publics
    save(output/'milestone.json', milestone)
    save(args.report, milestone)
    state.update(closure_index_ref=index_ref, research_state='FIRE_Source'+str(native['source_version'])+'_batch'+batch+'_closed',
        last_milestone='FIRE'+batch+':'+str(count)+' descriptive closures.', last_updated_at=milestone['UTC'])
    state['execution']['batches_since_full_check'] += 1
    state['qualification']['descriptive_limited_closed'] += count
    for scope in (state['lane_workloads']['FIRE'], state['remaining_workload']):
        scope['requires_new_M'] -= count+len(blocked)
        scope['evidence_blocked'] += len(blocked)
    if blocked:
        state['blocked_repairability']['FIRE']['pending_classification' if source_stops else 'repairable'] += len(blocked)
        state['blocked_repairability']['FIRE']['latest_evidence_report'] = report_relative
    state.pop('current_incident_ref', None)
    state.pop('current_incident_report', None)
    state['round13']['next_action'] = 'Continue prepared FIRE batches; cumulative check at lane end.'
    state['failure_counts'] = dict(current_batch=dict(scope='FIRE'+batch+' production',
        execution_failures=execution_failures, STOP_cells=len(computed['failures']), successful_N=count,
        pipeline_owner_STOPs=(1+len(intermediate_prefixes) if recovery else 0)+len(failed_publics)+int(preparation_recovery is not None)), details=report_relative)
    if preparation_recovery:
        state['failure_counts']['current_batch']['pipeline_owner_STOPs'] += len(failed_administrative)
        if interrupted_preM:
            state['failure_counts']['current_batch']['pipeline_owner_interrupted_before_M'] = len(interrupted_preM)
    if preM_recovery:
        state['failure_counts']['current_batch']['pipeline_owner_interrupted_before_M'] = 1
    state['last_batch'] = dict(id='FIRE-'+batch, cells=args.planned, closed=count, blocked=len(computed['failures']),
        seconds={key:round(value,3) for key,value in seconds.items()},
        M_workload=dict(new_NI=work['newly_computed_NI'],requested_NI=work['distinct_requested_NI'],
            new_NI_days=work['newly_computed_NI_days'],logical_NI_days=work['logical_requested_NI_days'],
            seconds_per_logical_NI_day=seconds['M']/work['logical_requested_NI_days'],
            seconds_per_new_NI_day=work['M_seconds_per_new_NI_day']),
        whole_timing_complete=True,phase_timing_complete=False,timing_ref=timing_ref,report=report_relative)
    state['resources'] = dict(scope='FIRE'+batch+' production;sampled',logical_processors=meta['logical_processors'],
        total_memory_bytes=meta['total_memory_bytes'],min_available_bytes=minimum_available,
        cpu_mean_pct=round(resources['cpu_mean_pct'],2) if resources['cpu_mean_pct'] is not None else None,
        cpu_peak_pct=round(resources['cpu_peak_pct'],2) if resources['cpu_peak_pct'] is not None else None,
        cpu_missing_samples=resources['cpu_samples_missing'],
        external_5min_cpu_cores=last['external_cpu_mean_cores'],external_5min_memory_bytes=last['external_working_set_mean_bytes'],
        night_cpu_cores=last['night_cpu_mean_cores'],night_memory_bytes=last['night_working_set_mean_bytes'],
        owner_peak_bytes=resources['owner_peak_bytes'],worker_peak_bytes=worker_peak,
        observed_workers=resources['max_sampled_concurrent_workers'],
        dispatch_memory_margin_bytes=resources['dispatch_memory_margin_bytes'],
        TCP_peak=resources['system_TCP_peak'],mysql_peak_system=resources['system_mysql_established_peak'],
        mysql_peak_owner=resources['owner_tree_mysql_established_peak'],parent_connections=connections['sum_not_simultaneous'],
        parent_connections_complete=connections['all_parent_instances_counted'],
        ref=resource_ref,baseline_comparison_ref=baseline)
    assert state['confirmed']+state['remaining'] == 3840
    assert sum(state['remaining_workload'][key] for key in ('requires_new_M','evidence_blocked','NAS_recoverable')) == state['remaining']
    assert sum(state['machine_verified_closure'][lane]['closed'] for lane in ('AER','FIRE','trend','stocks','FSTA')) == state['confirmed']
    data = json.dumps(state,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')
    assert len(data) < 10000 and state_path.read_bytes() == state_bytes
    csv_path = args.report.parent/'batch-timings.csv'
    csv_exists = csv_path.exists()
    fields = ['batch','cells','closed','blocked','preparation_seconds','M_seconds','N_seconds',
        'PUBLIC_seconds','closure_seconds','whole_seconds','recovery_seconds','M_workers','N_workers',
        'worker_peak_bytes','min_available_bytes','CPU_mean_pct','global_closed','remaining', *WORKLOAD_FIELDS,
        'owner_peak_bytes','interbatch_gap_seconds','interbatch_gap_reason']
    if csv_exists:
        with csv_path.open(encoding='utf8',newline='') as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == fields, 'Migrate the preserved timing CSV header before appending'
            old_csv = list(reader)
        assert not any(row['batch'] == 'FIRE-'+batch for row in old_csv), 'Batch already in timing CSV'
    state_path.write_bytes(data)
    with csv_path.open('a',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream)
        if not csv_exists:
            writer.writerow(fields)
        writer.writerow(['FIRE-'+batch,args.planned,count,len(computed['failures']),seconds['preparation'],
            seconds['M'],seconds['N'],seconds['PUBLIC'],seconds['closure'],seconds['whole_batch'],seconds.get('recovery_owner',''),
            configured_workers,resources['N_workers'],worker_peak,minimum_available,resources['cpu_mean_pct'],
            state['confirmed'],state['remaining'], *[normalized[key] for key in WORKLOAD_FIELDS],
            resources['owner_peak_bytes'], interbatch_gap,
            getattr(args, 'interbatch_gap_reason', None) or
                ('Pending classification; see timing_ref' if interbatch_gap > 600 else '')])
    if args.milestone:
        with args.readme.open('a',encoding='utf8') as output_stream:
            output_stream.write('\n'+milestone['UTC'][:10]+' FIRE'+batch+'：'+str(count)+'格描述性闭合，累计'+str(state['confirmed'])+'/3840；阶段、NI工作量与资源原件见 '+args.report.name+'；0科学晋升。\n')
    print(json.dumps(dict(closed=state['confirmed'],remaining=state['remaining'],seconds=seconds,
        worker_peak_GiB=worker_peak/2**30,min_available_GiB=minimum_available/2**30,
        cpu_mean_pct=resources['cpu_mean_pct'],workers=resources['max_sampled_concurrent_workers'],
        parent_connections=connections['sum_not_simultaneous'],status_bytes=len(data)),ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix',type=Path,required=True)
    parser.add_argument('--planned',type=int,required=True)
    parser.add_argument('--batch-id', help='Logical batch ID retained across a preparation-only owner recovery')
    parser.add_argument('--pre-m-recovery-ref',type=Path,help='Pinned explicit OS interruption before any M, saved Source/Pure and original representative refresh')
    parser.add_argument('--preparation-recovery-ref', type=Path, help='Pinned failed preparation, original blocked observation/binding tail, and retained Source/Pure lineage')
    parser.add_argument('--status',type=Path,default=Path('reports/native-period-status.json'))
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--baseline-report',type=Path,help='Completed same-size ordinary FIRE cash2025 batch for an explicitly unpaired timing comparison')
    parser.add_argument('--output-root',type=Path,help='Independent NAS output for saved-receipt projection checks')
    parser.add_argument('--readme',type=Path,default=Path('reports/round13-production-integration-20261021/README.md'))
    parser.add_argument('--prior-incident',type=Path)
    parser.add_argument('--original-prefix',type=Path,help='Original failed owner prefix for a verified saved-tail recovery; never reset its clock')
    parser.add_argument('--interrupted-prefix',type=Path,action='append',help='Additional failed saved-tail owner, retained in time and resource evidence')
    parser.add_argument('--public-prefix',type=Path,help='Fresh PUBLIC owner prefix after a preserved STOP; M/N and Root signature stay at --prefix')
    parser.add_argument('--interrupted-public-prefix',type=Path,action='append',help='Failed PUBLIC attempt bound to the same saved M/N and Root authority')
    parser.add_argument('--zero-stops',type=Path,help='Pinned original zero-target classification and prior-intake proof')
    parser.add_argument('--pipeline-stops',type=Path,help='Pinned pipeline STOP classifications bound to original accepted deliveries')
    parser.add_argument('--review-selection', type=Path, help='Preserved original M/N plus exact retained subset and unresolved N proof')
    parser.add_argument('--source-stops',type=Path,help='Pinned original source-gate STOPs; unresolved diagnosis only, denominator retained')
    parser.add_argument('--resource-root',type=Path,help='Original sampler directory, without moving historical files')
    parser.add_argument('--interbatch-gap-reason',help='Observed cause of a gap over600 seconds; unknown remains pending classification')
    parser.add_argument('--milestone',action='store_true',help='Append README only for a milestone or incident')
    project(parser.parse_args())
