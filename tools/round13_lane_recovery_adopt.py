"""Root projection adoption of unchanged original-reader NAS batch proofs.

No central mutation or financial operation is available. Original lane counts,
all per-cell evidence and Root's actual sample review precede this projection.
"""
import argparse
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path

from round13_native_history import hard_rules
from validate_round13_aer_preparation import read, reference, save
from quant_research.core.nas_paths import resolved_nas_unc


FIELDS = {'cohort_capital', 'mechanism_execution', 'Base_and_controls',
          'PnL_risk_cost', 'scientific_limits', 'decision'}
LANES = ('AER', 'FIRE', 'trend', 'stocks', 'FSTA')
COUNTS = ('NAS_recoverable', 'requires_new_M', 'outside_native_scope', 'evidence_blocked')


def adopt(root, review_path, full_paths):
    assert resolved_nas_unc(root) is not None
    workspace = Path.cwd()
    status_path = workspace/'reports/native-period-status.json'
    state_ref = reference(status_path)
    state = read(state_ref)
    m_ref = reference(root/'milestone.json')
    m = read(m_ref)
    assert not read(m['queue_ref']).get('do_not_adopt_probe_as_completed_batch', False), (
        'Saved-reader probe is proof only; reuse it in an authorized full batch')
    assert m['schema']=='round13_original_lane_NAS_fifty_cell_milestone'
    assert m['status']=='passed_original_readers_and_delta_period_checker'
    assert all(m[k]==0 for k in ('production_SQL_writes', 'financial_calls', 'new_PUBLIC', 'normal_samples_added'))
    label = m['lane']
    assert label in LANES and label!='AER'
    audit = read(m['audit_ref'])
    classification = read(m['classification_ref'])
    assert audit['lane']==classification['lane']==label
    before = state['machine_verified_closure'][label]
    assert before['closed']==m['before_closed']
    assert before['denominator']==classification['planned']==m['denominator']
    assert state['lane_workloads'][label]['NAS_recoverable']>=m['new_closed']
    assert m['new_closed']==len(m['cells']) and 0<m['new_closed']<=50
    selected = {r['cell_key'] for r in m['cells']}
    ready = {r['cell_key'] for r in classification['rows'] if r['classification']=='NAS_recoverable'}
    assert len(selected)==m['new_closed'] and selected<=ready
    index = read(state['closure_index_ref'])
    histories = index.setdefault('other_lane_native_closures', {})
    previous = histories.setdefault(label, [])
    assert not selected & {r['cell_key'] for r in previous}
    assert len(previous)+classification['original_machine_completed']==before['closed']
    for entry in m['cells']:
        proof = read(entry['proof_ref'])
        assert proof['status']=='passed_original_account_review_and_period_readers'
        assert proof['cell_key']==entry['cell_key'] and proof['lane']==label
    review_ref = reference(review_path)
    review = read(review_ref)
    samples = read(m['Root_samples_ref'])['rows']
    assert review['author']=='/root' and review['milestone_ref']==m_ref
    assert review['independent_reviewer'] is False
    assert {r['cell_key'] for r in review['samples']}=={r['cell_key'] for r in samples}
    assert len(review['samples']) in (1, 2)
    assert all(set(r['analysis'])==FIELDS and all(isinstance(v,str) and v.strip()
        for v in r['analysis'].values()) for r in review['samples'])
    closed = before['closed']+m['new_closed']
    nas_after = state['lane_workloads'][label]['NAS_recoverable']-m['new_closed']
    global_due = state['execution']['batches_since_full_check']+1>=10
    phase_due = nas_after==0
    full_refs = [reference(path) for path in full_paths]
    full = [read(ref) for ref in full_refs]
    expected = {lane:state['machine_verified_closure'][lane]['closed']
                for lane in LANES if state['machine_verified_closure'][lane] is not None}
    expected[label] = closed
    if global_due or phase_due:
        required = set(expected) if global_due else {label}
        assert required<={r['lane'] for r in full}, 'Original cumulative full check is due before adoption'
        for result in full:
            assert result['schema']=='round13_original_lane_cumulative_account_and_period_check'
            assert result['status']=='passed' and result['closed']==expected[result['lane']]
            assert result['production_SQL_writes']==0 and result['financial_calls']==0
    checks = hard_rules(Path(read(m['queue_ref'])['audit_root']).parents[2])
    assert reference(status_path)==state_ref
    (root/'projection-before-adoption.json').write_bytes(status_path.read_bytes())
    readme = workspace/'reports/round13-production-integration-20261021/README.md'
    (root/'README-before-adoption.md').write_bytes(readme.read_bytes())
    adoption_code = root/'executed-projection-adoption.py'
    adoption_code.write_bytes(Path(__file__).read_bytes())
    for entry in m['cells']:
        previous.append(dict(**deepcopy(entry), closure_ref=m_ref))
    current = dict(closed=closed, remaining=m['denominator']-closed,
                   denominator=m['denominator'], Source_version=audit['source_version'])
    state['machine_verified_closure'][label] = current
    state['lanes'][label] = dict(**current, confirmed=closed)
    state['lane_workloads'][label]['NAS_recoverable'] = nas_after
    assert sum(state['lane_workloads'][label][k] for k in COUNTS)==current['remaining']
    known = all(state['machine_verified_closure'][lane] is not None for lane in LANES)
    global_closed = sum(state['machine_verified_closure'][lane]['closed'] for lane in LANES) if known else None
    state['confirmed'] = state['machine_verified_closure']['global_closed'] = global_closed
    state['remaining'] = state['machine_verified_closure']['global_remaining'] = 3840-global_closed if known else None
    if known:
        workloads = [state['AER_remaining_classification'],
                     *[state['lane_workloads'][lane] for lane in LANES if lane!='AER']]
        state['remaining_workload'] = {key:sum(item[key] for item in workloads) for key in COUNTS}
        assert all(type(value) is int for value in state['remaining_workload'].values())
        assert sum(state['remaining_workload'].values())==state['remaining']
    state['qualification']['descriptive_limited_closed'] += m['new_descriptive_limited']
    state['execution']['batches_since_full_check'] = 0 if global_due else state['execution']['batches_since_full_check']+1
    state['execution']['fifty_cell_batches_completed'] += 1
    # Per-cell pending details live in immutable NAS batch prefixes, rather
    # than becoming stale mutable counters in the compact progress projection.
    state['execution'].pop('trend_verified_pending', None)
    state['execution'].pop('pending_verified_not_credited', None)
    index['machine_verified_closure'] = deepcopy(state['machine_verified_closure'])
    index['machine_verified_closure'][label]['delta_proof_ref'] = m_ref
    index['latest_batch_ref'] = m_ref
    index['previous_closure_index_ref'] = state['closure_index_ref']
    if full_refs:
        index['latest_cumulative_full_check_refs'] = full_refs
        state['execution']['last_full_check_ref'] = full_refs[-1]
    state['closure_index_ref'] = save(root/'closure-index.json', index)
    # The same AER delta is already preserved in the immutable closure index.
    # Keep a single reference here so future lane counts fit the 10KB contract.
    state['machine_verified_closure']['AER'].pop('delta_proof_ref', None)
    state['last_updated_at'] = datetime.now().astimezone().isoformat()
    state['last_milestone'] = f"{label} NAS original-reader batch: +{m['new_closed']}, closed {closed}/{m['denominator']}; no new finance or qualification"
    state['research_state'] = 'Source191_all_lane_original_NAS_recovery_active_new_M_STOP'
    dispatch = read(reference(root/'dispatch.json'))
    queue = read(m['queue_ref'])
    qualified_classification = read(queue['ordered_inventory_classification_ref'])
    ordered_classification_ref = qualified_classification.get(
        'execution_preflight_previous_classification_ref', queue['ordered_inventory_classification_ref'])
    preparation_path = Path(ordered_classification_ref['path']).parent/'summary.json'
    preparation_ref = reference(preparation_path)
    preparation = read(preparation_ref)
    execution_preparation_ref = None
    execution_preparation_seconds = None
    if 'execution_signature_diagnosis_ref' in qualified_classification:
        execution_preparation_ref = reference(
            Path(queue['ordered_inventory_classification_ref']['path']).parent/'summary.json')
        execution_preparation_seconds = read(execution_preparation_ref)['wall_seconds']
    origin = read(queue['previous_dispatch_ref']) if queue.get('previous_dispatch_ref') else dispatch
    now = datetime.now().astimezone()
    latest_wall = (now-datetime.fromisoformat(dispatch['started_at'])).total_seconds()
    wall = (now-datetime.fromisoformat(origin['started_at'])).total_seconds()
    fresh = [r for r in m['cells'] if not r['reused']]
    timing_ref = save(root/'batch-elapsed-through-projection.json', dict(
        dispatch_started_at=dispatch['started_at'], first_dispatch_started_at=origin['started_at'],
        previous_dispatch_ref=queue.get('previous_dispatch_ref'),
        adopted_at=state['last_updated_at'], elapsed_wall_seconds=wall,
        latest_attempt_wall_seconds=latest_wall,
        latest_attempt_machine_through_Root_ready_seconds=m['elapsed_to_Root_review_seconds'],
        latest_attempt_residual_seconds=latest_wall-m['elapsed_to_Root_review_seconds'],
        residual_scope='Includes Root review/adoption and other Root work; all-attempt wall also includes preserved failure/diagnosis/reused work. Neither is a pure waiting or financial whole-cell timer.',
        fresh_original_readbacks=len(fresh), reused_successful_readbacks=len(m['cells'])-len(fresh),
        normal_sample=False))
    state['latest_history_batch_metrics'] = dict(lane=label, closed=m['new_closed'],
        fresh_readbacks=len(fresh), reused=len(m['cells'])-len(fresh),
        readback_median_seconds=m['readback_median_seconds'],
        incremental_check_seconds=m['original_incremental_check_seconds'],
        machine_seconds=m['elapsed_to_Root_review_seconds'], through_projection_seconds=wall, normal_sample=False)
    report_path = readme.parent/(root.name+'-closure.json')
    state['machine_verified_closure']['report'] = report_path.relative_to(workspace).as_posix()
    payload = (json.dumps(state,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode('utf-8')
    assert len(payload)<10000
    report = dict(schema='round13_original_lane_NAS_batch_Root_adoption', author='/root',
        milestone_ref=m_ref, Root_review_ref=review_ref, closure_index_ref=state['closure_index_ref'],
        previous_projection_ref=reference(root/'projection-before-adoption.json'),
        lane=label, closed=closed, remaining=current['remaining'], new_closed=m['new_closed'],
        NAS_remaining=nas_after, Root_full_sample_count=len(samples), Root_full_review_all=False,
        full_check_refs=full_refs, global_full_check_due=global_due, lane_NAS_phase_complete=phase_due,
        ordered_inventory_preparation_ref=preparation_ref,
        ordered_inventory_preparation_seconds=preparation['elapsed_seconds'],
        execution_identity_preparation_ref=execution_preparation_ref,
        execution_identity_preparation_seconds=execution_preparation_seconds,
        preparation_scope='Separate read-only classification before this attempt; not a financial normal sample',
        batch_timing_ref=timing_ref, status_bytes=len(payload), hard_rules=checks,
        new_financial_calls=0, new_PUBLIC=0, normal_samples_added=0, new_scientific_promotions=0,
        new_descriptive_limited=m['new_descriptive_limited'], scientifically_qualified_total=None,
        new_AB=False, financial_stage_changes=False, adoption_code_ref=reference(adoption_code))
    save(report_path, report)
    assert reference(status_path)==state_ref
    pending = status_path.with_suffix('.json.pending')
    with pending.open('xb') as stream:
        stream.write(payload)
    os.replace(pending, status_path)
    with readme.open('a',encoding='utf-8') as stream:
        stream.write(f"\n{label}原账恢复批：新增闭合{m['new_closed']}，累计{closed}/{m['denominator']}，余{current['remaining']}；"
            f"Root完整抽核{len(samples)}格，逐格原账户/复盘/周期机器检查，新增正常/科学晋升/PUBLIC/研究脚本均0。"
            f"回读中位{m['readback_median_seconds']:.3f}秒，增量原检查{m['original_incremental_check_seconds']:.3f}秒，"
            f"批外钟{wall:.3f}秒（非正常格）；[原件和抽核]({report_path.name})。\n")
    print(json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--review',type=Path,required=True)
    parser.add_argument('--full-check',type=Path,action='append',default=[])
    args = parser.parse_args()
    adopt(args.root,args.review,args.full_check)
