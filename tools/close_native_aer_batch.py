"""Project an accepted native batch; never computes or writes central state."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re


def ref(path):
    path = Path(path)
    raw = path.read_bytes()
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))


def load(value):
    if isinstance(value, dict):
        actual = ref(value['path'])
        assert all(actual[k] == v for k, v in value.items())
        value = value['path']
    return json.loads(Path(value).read_bytes())


def save(path, value):
    path = Path(path)
    assert not path.exists(), str(path)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2), encoding='utf-8')
    assert load(path) == value
    return ref(path)


def main(request_path):
    q = load(request_path)
    assert q['author'] == '/root' and q['schema'] == 'Root_native_batch_projection_request_v1'
    assert q['central_writes_authorized'] is False
    root = Path(q['output_root'])
    assert str(root).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\maintenance\\')
    assert not root.exists()
    status_path = Path('reports/native-period-status.json')
    prior_bytes = status_path.read_bytes()
    status = json.loads(prior_bytes)
    pub_q = load(q['PUBLIC_owner_request_ref'])
    owner_root = Path(pub_q['output_root'])
    completed = load(owner_root/'batch-closed.json')
    public_ref = ref(Path(pub_q.get('retained_PUBLIC_output_root',str(owner_root/'PUBLIC')))/'result.json')
    native_ref = ref(owner_root/'native-closure/result.json')
    public, native = load(public_ref), load(native_ref)
    assert public['status'] == 'passed' and public['scientific_promotion'] is False
    assert native['status'] == 'passed_original_batch_native_closure_checks'
    assert native['source_version'] == status['round13']['current_technical_runtime']['Source']
    assert native['scientific_promotions'] == native['financial_calls'] == 0
    assert public['archive_readback_calls'] == 1 and public['record_deliveries_calls'] in (0, 1)
    accepted = load(public['accepted_deliveries_ref'])
    archive = load(public['archive_ref'])
    assert accepted['status'] == archive['status'] == 'passed'
    computed = load(pub_q['M_N_result_ref'])
    authority = load(pub_q['Root_batch_review_authority_ref'])
    preparation = load(q['preparation_ref'])
    assert authority['actual_Root_all_summaries_and_exceptions_reviewed'] is True
    records = {r['item']: r for r in computed['records']}
    failures = {r['item']: r for r in computed['failures']}
    cells = {r['item']: r for r in native['cells']}
    assert set(records) == set(cells) == {r['item'] for r in public['bindings']}
    assert not set(records) & set(failures)
    assert public['exceptions'] == len(failures)
    assert public['closed'] == native['newly_closed'] == len(cells)
    assert all(not r['already_in_prior_index'] and not r['normal_sample'] for r in cells.values())
    assert set(q['failure_categories']) == set(failures)
    prior_index_ref = status['closure_index_ref']
    assert pub_q['prior_closure_index_ref'] == prior_index_ref
    prior_index = load(prior_index_ref)
    assert prior_index['machine_verified_closure']['global_closed'] == status['confirmed']
    old_keys = {r['cell_key'] for r in prior_index.get('historical_native_closures', [])}
    old_keys.update(r['cell_key'] for r in prior_index.get('new_native_closures', []))
    assert len({r['cell_key'] for r in cells.values()}) == len(cells)
    assert not old_keys & {r['cell_key'] for r in cells.values()}
    old_class_ref = status['AER_remaining_classification']['classified_ref']
    classification = load(old_class_ref)
    baseline = classification['denominator'] - len(classification['rows'])
    assert baseline + classification['counts']['machine_verified_closed'] == status['lanes']['AER']['closed']
    assert classification.get('current_closed', classification['before_closed']) == status['lanes']['AER']['closed']
    rows = {r['cell_key']: r for r in classification['rows']}
    assert len(rows) == len(classification['rows'])
    frozen_cells = {r['item']: r for r in preparation['cells']}
    for item, record in records.items():
        row = rows[cells[item]['cell_key']]
        assert row['classification'] == 'requires_new_M' and record['comparison_id'] == cells[item]['comparison_id']
        row.update(previous_classification=row['classification'], classification='machine_verified_closed',
                   native_closure_ref=native_ref, new_comparison_id=record['comparison_id'])
    for item, record in failures.items():
        candidates = [r for r in rows.values() if r['item'] == item and r['cohort'] == frozen_cells[item]['cohort']]
        assert len(candidates) == 1 and candidates[0]['classification'] == 'requires_new_M'
        failure = load(record['failure_ref'])
        assert failure['stage'] == 'batch_M_N' and failure['automatic_retry'] is False
        assert failure['completed_accounts_preserved'] is True and failure['item'] == item
        assert any(r.get('comparison_id') == failure['delivery_comparison_id'] and r['status'] == 'blocked'
                   and r['result_ref'] == record['failure_ref'] for r in accepted['rows'])
        candidates[0].update(previous_classification='requires_new_M', classification='evidence_blocked',
            failure_ref=record['failure_ref'], failure_category=q['failure_categories'][item],
            technical_repair_pending=True, counted_as_completed=False)
    counts = Counter(r['classification'] for r in rows.values())
    categories = ('NAS_recoverable', 'requires_new_M', 'outside_native_scope', 'evidence_blocked', 'machine_verified_closed')
    assert not set(counts) - set(categories)
    counts = {key: counts[key] for key in categories}
    cohort_counts = defaultdict(Counter)
    for row in rows.values():
        cohort_counts[row['cohort']][row['classification']] += 1
    initial = load(q['initial_owner_process_ref'])
    # PowerShell/CIM preserves seven fractional digits; Python 3.10 accepts six.
    timestamp = re.sub(r'(\.\d{6})\d+(?=[+-]|Z|$)', r'\1', initial['birth'])
    begin = datetime.fromisoformat(timestamp)
    root.mkdir(parents=True)
    (root/'status-before.json').write_bytes(prior_bytes)
    before_ref = ref(root/'status-before.json')
    save(root/'projection-request.json', q)
    save(root/'executed-projection-owner.py.json', dict(code_ref=ref(__file__), central_writes=0))
    end = datetime.fromtimestamp((owner_root/'batch-closed.json').stat().st_mtime, timezone.utc)
    observed_wall = (end-begin).total_seconds()
    assert observed_wall > 0
    monotonic_begin = initial.get('monotonic_start_seconds')
    monotonic_end = completed.get('monotonic_finished_seconds')
    if monotonic_begin is not None and monotonic_end is not None:
        whole = monotonic_end-monotonic_begin
        assert whole > 0
        whole_clock_basis = 'Same-host QueryPerformanceCounter across owner processes'
    else:
        whole = observed_wall if q.get('whole_clock_valid', True) else None
        whole_clock_basis = 'Creation-to-NAS-mtime wall clock; unresolved clock discontinuity' if whole is None else 'Creation-to-NAS-mtime wall clock'
    preparation_stages = load(q['preparation_clocks_ref'])
    public_stages = load(owner_root/'stage-clocks.json')
    public_dispatches = [row for row in public_stages
        if row['stage'] in ('PUBLIC-dispatch', 'PUBLIC-runtime-dispatch')]
    assert len(public_dispatches) == 1, 'one actual PUBLIC dispatcher clock required'
    per_cell = []
    for item, record in records.items():
        m_clock = Path(record['qualification_ref']['path']).parents[4]/'M-clock.json'
        n_clock = Path(record['N_ref']['path']).parent/'performance-observation.json'
        m, n = load(m_clock), load(n_clock)
        assert m['clock'] == 'M_machine' and n['correctness_passed'] and n['status'] == 'completed'
        per_cell.append(dict(item=item, M=m['wall_seconds'], N=n['wall_seconds'],
            M_clock_ref=ref(m_clock), N_observation_ref=ref(n_clock)))
    seconds = dict(preparation=sum(r['seconds'] for r in preparation_stages
        if r['stage'] in ('contract-dispatch', 'preparation-dispatch', 'binding-dispatch', 'binding')),
        M=sum(r['M'] for r in per_cell), N=sum(r['N'] for r in per_cell),
        PUBLIC=public_dispatches[0]['seconds'],
        record_deliveries=accepted['wall_seconds'], archive_readback=archive['seconds'],
        native_closure=native['wall_seconds'],
        native_closure_dispatch=next(r['seconds'] for r in public_stages if r['stage'] == 'native-closure-dispatch'))
    complete_compute = computed.get('wall_seconds')
    seconds['M_N_total'] = complete_compute
    seconds['M_N_other'] = None if complete_compute is None else complete_compute-seconds['M']-seconds['N']
    phases = dict(schema='Root_native_batch_stage_clocks_v1', batch=q['batch'],
        attempted_cells=len(records)+len(failures), machine_closed_cells=len(cells), blocked_cells=len(failures),
        begin=begin.isoformat(), end=end.isoformat(), whole_batch_seconds=whole,
        clock_method=whole_clock_basis, observed_wall_seconds=observed_wall,
        seconds=seconds, preparation_stages=preparation_stages, PUBLIC_stages=public_stages, per_cell=per_cell,
        archive_ref=public['archive_ref'], incomplete_clock_components=q['incomplete_clock_components'],
        supplementary_segment_clocks=q.get('supplementary_segment_clocks', []),
        external_load='Other projects coexist; no process inventory or degradation inference',
        normal_single_cell_whole_times='Not measured individually in a shared batch',
        same_input_AB_claim=False, no_lane_ETA_extrapolation=True,
        closed_per_hour_measured=None if whole is None else len(cells)*3600/whole)
    timing_ref = save(root/'phase-clocks.json', phases)
    new_global = status['confirmed']+len(cells)
    new_aer = status['lanes']['AER']['closed']+len(cells)
    assert baseline+counts['machine_verified_closed'] == new_aer
    milestone = dict(schema='Root_native_batch_machine_milestone_v1', author='/root', batch=q['batch'],
        Source=native['source_version'], attempted=len(records)+len(failures), closed=len(cells), blocked=len(failures),
        global_closed_before=status['confirmed'], global_closed=new_global, remaining=3840-new_global,
        AER_closed_before=status['lanes']['AER']['closed'], AER_closed=new_aer, AER_remaining=1672-new_aer,
        PUBLIC_ref=public_ref, original_native_delta_ref=native_ref, M_N_result_ref=pub_q['M_N_result_ref'],
        Root_batch_review_authority_ref=pub_q['Root_batch_review_authority_ref'], prior_closure_index_ref=prior_index_ref,
        prior_classification_ref=old_class_ref, prior_status_projection_ref=before_ref, timing_ref=timing_ref,
        blocked_items=list(failures), descriptive_limited_items=q['descriptive_limited_items'],
        scientific_promotions=0, normal_samples_added=0, full_samples=authority['full_review_items'],
        history_rewritten=False, financial_replays_during_PUBLIC=0, new_tools_research_scripts=0,
        session_revision=native['session_revision'], cells=list(cells.values()), standing_authority_used=True)
    milestone_ref = save(root/'milestone.json', milestone)
    for key in ('closed', 'confirmed'):
        status['lanes']['AER'][key] = new_aer
    status['lanes']['AER']['remaining'] = 1672-new_aer
    status['machine_verified_closure']['AER'].update(closed=new_aer, remaining=1672-new_aer,
        Source_version=native['source_version'], delta_proof_ref=milestone_ref)
    report_path = 'reports/round13-production-integration-20261021/'+q['report_name']
    status['machine_verified_closure'].update(global_closed=new_global, global_remaining=3840-new_global, report=report_path)
    assert sum(status['lanes'][lane]['closed'] for lane in status['lanes']) == new_global
    added = [{**row, 'closure_ref':native_ref, 'Root_milestone_ref':milestone_ref} for row in cells.values()]
    prior_index['historical_native_closures'].extend(added)
    prior_index.update(machine_verified_closure=deepcopy(status['machine_verified_closure']),
        latest_batch_ref=milestone_ref, previous_closure_index_ref=prior_index_ref)
    index_ref = save(root/'closure-index.json', prior_index)
    classification.update(counts=counts, remaining=1672-new_aer, current_closed=new_aer, scope_baseline_closed=baseline,
        cohort_counts={cohort:{key:values[key] for key in categories} for cohort,values in cohort_counts.items()},
        previous_classification_ref=old_class_ref, closed_index_ref=index_ref, delta_milestone_ref=milestone_ref)
    classification_ref = save(root/'AER-current-classification.json', classification)
    standing = load(status['standing_authorization']['cells_ref'])
    old_standing_ref = status['standing_authorization']['cells_ref']
    standing['cells'].extend(added)
    standing.update(closed=standing['closed']+len(cells), closure_ref=native_ref, milestone_ref=milestone_ref,
        previous_standing_authority_ref=old_standing_ref)
    assert len({r['cell_key'] for r in standing['cells']}) == standing['closed']
    standing_ref = save(root/'standing-authority-closed-cells.json', standing)
    report = dict(schema='Root_native_batch_closeout_projection_v1', author='/root', batch=q['batch'],
        status='machine_closed_'+str(len(cells))+'_blocked_'+str(len(failures)), Source=native['source_version'],
        milestone_ref=milestone_ref, closure_index_ref=index_ref, current_AER_classification_ref=classification_ref,
        standing_authority_ref=standing_ref, closed=len(cells), blocked=len(failures), global_closed=new_global,
        remaining=3840-new_global, timing_ref=timing_ref, timing_seconds=seconds, whole_batch_seconds=whole,
        strategy_promotions=0, descriptive_limited_new=len(q['descriptive_limited_items']), normal_samples_added=0,
        next=q['next'], prior_status_projection_ref=before_ref)
    assert not Path(report_path).exists()
    save(report_path, report)
    status.update(confirmed=new_global, remaining=3840-new_global, closure_index_ref=index_ref,
        last_updated_at=datetime.now(timezone.utc).isoformat(), research_state=q['research_state'],
        last_milestone=q['batch']+':'+str(len(cells))+' closed/'+str(len(failures))+' STOP; global'+str(new_global)+'/3840; no strategy promotion.')
    status['round13']['current_technical_runtime'].update(new_completed_cells=standing['closed'], session_revision=native['session_revision'])
    status['round13']['production_entry']['adoption_scope'] = q.get('production_adoption_scope',
        'Src N/PUBLIC and Root M orchestration; original STOPs preserved.')
    status['round13']['production_entry']['N_PUBLIC_dispatch_status'] = 'Source'+str(native['source_version'])+' native'+str(standing['closed'])+' closed; original STOPs retained; no promotion.'
    status['round13']['next_action'] = q['next']
    status['execution'].pop('automatic_resume_after_external_exit', None)
    status['execution'].update(batches_since_full_check=status['execution']['batches_since_full_check']+1,
        external_process_guard=False)
    status['AER_remaining_classification'].update({key:counts[key] for key in categories if key != 'machine_verified_closed'})
    status['AER_remaining_classification'].update(classified_ref=classification_ref, as_of_AER_closed=new_aer)
    status['remaining_workload'].update(
        requires_new_M=counts['requires_new_M']+sum(r['requires_new_M'] for r in status['lane_workloads'].values()),
        evidence_blocked=counts['evidence_blocked']+sum(r['evidence_blocked'] for r in status['lane_workloads'].values()))
    assert status['remaining_workload']['requires_new_M']+status['remaining_workload']['evidence_blocked'] == status['remaining']
    status['standing_authorization'].update(closed=standing['closed'], cells_ref=standing_ref)
    status['qualification']['descriptive_limited_closed'] += len(q['descriptive_limited_items'])
    status['failure_counts'] = dict(status.get('failure_counts', {}), current_batch=dict(successful_N=len(cells), STOP_cells=len(failures),
        categories=dict(Counter(q['failure_categories'].values())), scope=q['batch']+' only; original cumulative counters preserved'), details=report_path)
    if status.get('pending_saved_tails'):
        retained = []
        for row in status['pending_saved_tails']:
            if row['batch'] == q['batch']:
                assert row['cells'] == len(cells) and not failures, 'partial saved tail must remain explicit'
            else:
                retained.append(row)
        status['pending_saved_tails'] = retained
    status['last_batch'] = dict(id=q['batch'], cells=len(records)+len(failures), closed=len(cells), blocked=len(failures),
        seconds=dict(preparation=seconds['preparation'], M=seconds['M'], N=seconds['N'], PUBLIC=seconds['PUBLIC'],
            closure=seconds['native_closure'], M_N_other=seconds['M_N_other'], whole_batch=whole),
        whole_timing_complete=whole is not None, phase_timing_complete=not bool(q['incomplete_clock_components']),
        timing_ref=timing_ref, report=report_path)
    encoded = json.dumps(status, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')
    assert len(encoded) < 10000, len(encoded)
    after_path = root/'status-after.json'
    assert not after_path.exists()
    after_path.write_bytes(encoded+b'\n')
    after_ref = ref(after_path)
    assert load(after_ref) == status
    assert status_path.read_bytes() == prior_bytes, 'status changed during projection'
    status_path.write_bytes(encoded+b'\n')
    assert load(status_path) == status and status_path.stat().st_size < 10000
    save(root/'projection-result.json', dict(status='passed_projection_only', current_status_ref=after_ref,
        report_ref=ref(report_path), global_closed=new_global, global_remaining=3840-new_global,
        financial_calls=0, central_writes=0, scripts_added_under_tools_research=0))
    print(json.dumps(dict(batch=q['batch'], closed=len(cells), STOP=len(failures), global_closed=new_global,
        remaining=3840-new_global, seconds=seconds, whole_seconds=whole), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', required=True)
    main(parser.parse_args().request)
