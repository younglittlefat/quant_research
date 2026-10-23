"""Read-only native-history reconciliation; no financial execution or PUBLIC.

Batch policy comes from Round13 section 17.  The frozen account/review readers
remain the authority; this tool only selects, checks and projects their receipts.
"""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

from validate_round13_aer_preparation import read, reference, save
from quant_research.continuity import period_coverage as pc
from quant_research.continuity.contracts import verify_ref


WORKSPACE = Path.cwd()
STATUS = WORKSPACE / 'reports/native-period-status.json'


def resolved(ref):
    """Resolve an original logical ref through the existing archive API."""
    return json.loads(verify_ref(ref, WORKSPACE).read_bytes())


def key(row):
    return row['candidate_id'] + '/' + row['cohort']


def inputs(root):
    original = read(reference(root / 'native-period-status.json'))
    last = read(original['round13']['latest_native_history_batch_ref'])
    raw = read(last['raw_period_check_ref'])
    queue = read(reference(root.parent / 'source191-active-native-queue-readonly-attempt01/result.json'))
    body = read(queue['source_body_ref'])
    plan = pc.load_plan(body['period_plan_ref'], WORKSPACE, lane=body['lane'], started_at=body['started_at'])
    ids, _ = pc.load_scope(body, plan[0], WORKSPACE)
    aliases, _ = pc.definition_bindings(body, plan[0], WORKSPACE)
    assert len(ids) == 209 and raw['coverage']['planned'] == 1672
    assert raw['coverage']['completed'] == 902 and not raw['coverage']['errors']
    return original, last, raw, queue, body, plan, ids, aliases


def classify(root):
    started = time.perf_counter()
    old, last, raw, queue, body, plan, ids, aliases = inputs(root)
    # Queue absence alone never proves that a comparison was not run.
    windows = pc.cohorts(plan[0])
    registered = {}
    names = {}
    for spec in body['comparisons']:
        cid = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
        if cid not in ids:
            continue
        names[cid] = spec['item_id']
        matched = [c for c, days in windows.items() if spec['window'] == dict(start=days[0], end=days[-1])]
        assert len(matched) == 1
        registered.setdefault(cid + '/' + matched[0], []).append(spec)
    queued = {}
    for row in queue['queue']:
        assert row['candidate_id'] in ids
        for cohort in row['cohorts']:
            queued.setdefault(row['candidate_id'] + '/' + cohort, []).append(row)
    rows = []
    for missing in raw['coverage']['missing_cohorts']:
        cell = {**missing, 'cell_key': key(missing), 'item': names.get(missing['candidate_id'])}
        candidates = queued.get(cell['cell_key'], [])
        ready = [r for r in candidates if r['completed_delivery_present']]
        if ready:
            cell.update(classification='NAS_recoverable', queue_row=ready[0],
                        evidence='Original completed delivery; closure requires full original NAS/account/review readback')
        elif cell['cell_key'] not in registered:
            cell.update(classification='requires_new_M', evidence='No registered comparison for this native definition and exact frozen cohort in Source191; not merely absent from the queue')
        else:
            specs = registered[cell['cell_key']]
            deliveries = [d for d in body['deliveries'] if d.get('comparison_id') in {s['comparison_id'] for s in specs}]
            blocked = [d for d in deliveries if d['status'] == 'blocked']
            assert blocked, ('Registered incomplete cell requires original failure evidence', cell)
            failures = []
            for delivery in blocked:
                document = resolved(delivery['result_ref'])
                failures.append(dict(delivery=delivery, failure=document))
            cell.update(classification='evidence_blocked', original_failure_evidence=failures,
                        evidence='Original blocked delivery, incomplete accounts/review; retained in denominator, not permanent impossibility')
        assert missing['candidate_id'] in ids
        rows.append(cell)
    assert len(rows) == len({r['cell_key'] for r in rows}) == 770
    counts = dict(Counter(r['classification'] for r in rows))
    counts['outside_native_scope'] = 0
    assert sum(counts.values()) == 770
    # Use only the latest comparable historical readback workload, not new-M time.
    medians = []
    for number in range(63, 68):
        m = read(reference(root.parent / f'source191-native-history-batch{number:02}-coverage/milestone.json'))
        medians.append(m['readback_median_seconds'])
    pending = read(reference(root.parent / 'source191-native-history-batch68-coverage/milestone.json'))
    assert pending['old_certified_closed'] == 902 and pending['new_native_closed'] == 10
    pending_keys = {r['cell_key'] for r in pending['cells']}
    ready_keys = {r['cell_key'] for r in rows if r['classification'] == 'NAS_recoverable'}
    assert pending_keys <= ready_keys
    median = statistics.median(medians)
    estimate = dict(
        NAS_recoverable_count=counts.get('NAS_recoverable', 0), already_read_back_pending=10,
        remaining_readbacks=counts.get('NAS_recoverable', 0)-10,
        historical_readback_seconds_per_cell=median, measured_batch_medians=medians,
        NAS_readback_machine_seconds_scenario=(counts.get('NAS_recoverable', 0)-10)*median,
        scope='Planning scenario from last five 9-NI batch medians; excludes Root sampling, incremental checks and pauses; larger NI and continuous accounts may cost more',
        new_M_count=counts.get('requires_new_M', 0), new_M_total_seconds=None,
        new_M_reference_n=3, new_M_reference_median_seconds=old['normal_cell_timing_summary']['median_whole_seconds'],
        new_M_reference_scope='Three 2024 9-NI Source190 cells only; not a calibrated rate for 2020, continuous or special NI; no all-AER ETA',
        blocked_count=counts.get('evidence_blocked', 0), blocked_resolution_seconds=None,
        all_AER_elapsed_estimate_seconds=None)
    result = dict(schema='native_AER_remaining_classification', status='classified_original_scope_and_registered_comparisons',
                  before_closed=902, remaining=770, denominator=1672, counts=counts,
                  cohort_counts={c: dict(Counter(r['classification'] for r in rows if r['cohort']==c)) for c in windows},
                  source_body_ref=queue['source_body_ref'], original_coverage_ref=last['raw_period_check_ref'],
                  rows=rows, estimate=estimate, production_SQL_writes=0, financial_calls=0,
                  wall_seconds=time.perf_counter()-started, code_ref=reference(__file__))
    ref = save(root / 'AER-770-classification.json', result)
    print(json.dumps(dict(counts=counts, estimate=estimate, wall_seconds=result['wall_seconds'], ref=ref), ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('command', choices=['classify'])
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    assert str(args.root).casefold().startswith('\\\\fnos\\backtesting_archive\\')
    classify(args.root)


if __name__ == '__main__':
    main()
