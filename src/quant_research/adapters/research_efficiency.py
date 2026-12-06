"""Read-only aggregation of task and legacy phase logs; no research decisions."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import csv
import json
import re

from .storage import read_json, write_json


# EP-10 (execution-performance record section 8): machine work in a task is the union of these
# stages; unobserved time is unknown, not automatically agent time or waiting.
MACHINE_STAGES = frozenset({
    'account', 'parallel_accounts', 'account_replay_and_audit', 'account_write', 'account_readback', 'account_lookup',
    'account_audit', 'account_cache_publish', 'shared_prepare', 'input_prepare', 'representative_prepare',
    'history_prepare', 'target_preflight', 'frozen_target_precheck', 'worker_compute', 'worker_evaluation',
    'batch_dispatch', 'batch_collect', 'batch_review', 'batch_freeze', 'batch_validate', 'batch_market',
    'provider_freeze', 'batch_review_template', 'batch_freeze_template', 'batch_representative_template', 'batch_inspect',
    'public_closeout_command', 'public_batch_command', 'public_progress_command', 'task_startup', 'batch_input_validation', 'base_stream', 'source_requests', 'parallel_audits', 'feasibility', 'archive_publish', 'research_batch',
    'representative_archive_readback', 'representative_comparison', 'representative_report',
    'task_progress', 'closeout_prepare', 'evidence_collect', 'prearchive_verify',
    'evidence_archive', 'task_archive_readback', 'closeout_finalize',
    'order_form', 'order_signals', 'order_stateful_decisions', 'order_native_formation', 'order_stress_samples',
    'order_input_archive', 'order_register', 'order_submit', 'order_replay', 'order_audit',
    'order_seal', 'order_archive_files', 'order_archive_catalog', 'order_archive_bundle',
    'order_archive_readback', 'order_readback', 'economic_review_register', 'delivery_register', 'representative_register',
    'representative_account', 'representative_reuse', 'history_search', 'research_plan',
    'order_submit_setup', 'order_register_setup', 'order_readback_setup'})
ACCOUNT_STAGES = frozenset({'account', 'parallel_accounts'})

# Workflow attribution and machine/wait attribution are two views of the same seconds.
WORKFLOW_STAGES = {
    'task_and_history': 'task_startup history_prepare history_search reading history_reading',
    'freeze': 'design planning research_plan batch_freeze batch_freeze_template provider_freeze batch_market base_stream feasibility target_preflight',
    'representative': 'batch_validate representative_prepare representative_account representative_reuse representative_comparison representative_report representative_archive_readback representative_register',
    'formation': 'order_form order_signals order_stateful_decisions order_native_formation order_stress_samples order_input_archive',
    'submission': 'order_register_setup order_register order_submit_setup order_submit queue_wait',
    'replay': 'order_replay',
    'audit_and_archive': 'order_audit order_seal order_archive_files order_archive_catalog order_archive_bundle order_archive_readback',
    'review': 'order_readback_setup order_readback batch_collect batch_review research_review economic_review_register',
    'delivery': 'delivery_register task_progress closeout_prepare evidence_collect prearchive_verify evidence_archive task_archive_readback closeout_finalize',
}
STEP_BY_STAGE = {stage: step for step, stages in WORKFLOW_STAGES.items() for stage in stages.split()}


def union_seconds(intervals):
    total = 0.0
    end = None
    for start, stop in sorted(intervals):
        if stop < start:
            continue
        total += max(0.0, stop-max(start, end if end is not None else start))
        end = max(stop, end if end is not None else stop)
    return total



def wall_breakdown(rows, start, end):
    """Attribute each second once. Prefer a measured inner machine operation over its wrapper."""
    if start is None or end is None or end < start:
        return None
    # Ties between concurrent machine stages describe overlap, never an arbitrary CPU owner.
    broad = {'closeout_prepare', 'batch_dispatch', 'batch_freeze', 'research_batch',
             'parallel_accounts', 'account', 'task_progress', 'batch_review', 'batch_collect', 'order_form', 'order_seal', 'representative_account'}
    changes = defaultdict(list)
    changes[start] = []
    changes[end] = []
    unsuccessful = []
    for row in rows:
        if row['start'] is None or row['end'] is None:
            continue
        lo, hi = max(start, row['start']), min(end, row['end'])
        if hi <= lo:
            continue
        stage = row['stage']
        if stage in MACHINE_STAGES:
            group = 'machine'
            priority = (1.5 if stage in {'public_closeout_command','public_batch_command','public_progress_command','task_startup'} else
                        2 if stage in {'closeout_prepare', 'research_batch'} else
                        3 if stage in broad else 4)
        elif stage in ('user_wait', 'resource_wait', 'queue_wait', 'research_review', 'rework',
                       'reading', 'history_reading', 'design', 'planning', 'communication', 'root_mechanical'):
            group, priority = stage, 1
        else:
            group, priority = 'unclassified', 0
        token = (priority, group, stage)
        changes[lo].append((token, 1))
        changes[hi].append((token, -1))
        if row['status'] == 'failed' or stage == 'rework' or row.get('rework_reason'):
            unsuccessful.append((lo, hi))
    active, totals, machine, workflow = Counter(), Counter(), Counter(), Counter()
    previous = start
    for now, updates in sorted(changes.items()):
        seconds = now - previous
        if seconds:
            rank = max((t[0] for t in active), default=0)
            labels = [t for t in active if t[0] == rank]
            groups = {t[1] for t in labels}
            group = groups.pop() if len(groups) == 1 else 'unclassified'
            totals[group] += seconds
            # An inner operation such as account_write can belong to representative
            # validation or real research. Attribute it through its observed wrapper.
            known = [t for t in active if t[2] in STEP_BY_STAGE]
            step_rank = max((t[0] for t in known), default=0)
            steps = {STEP_BY_STAGE[t[2]] for t in known if t[0] == step_rank}
            workflow[next(iter(steps)) if len(steps) == 1 else
                     ('overlap' if steps else 'unattributed')] += seconds
            if group == 'machine':
                label = labels[0][2] if len(labels) == 1 else 'overlapping_machine_stages'
                machine[label] += seconds
        for token, delta in updates:
            active[token] += delta
            if not active[token]:
                del active[token]
        previous = now
    return {'seconds': end-start, 'by_category_seconds': dict(totals),
            'workflow_step_seconds': {k: workflow.get(k) for k in (*WORKFLOW_STAGES, 'overlap', 'unattributed')},
            'exclusive_machine_stages': dict(machine.most_common()),
            'largest_machine_stage': machine.most_common(1)[0][0] if machine else None,
            'failed_or_rework_overlap_seconds': union_seconds(unsuccessful)}


def timestamp(value):
    if value is None:
        return None
    try:
        normalized = re.sub(r'(\.\d{6})\d+(?=Z|[+-]\d\d:\d\d|$)', r'\1', value)
        date = datetime.fromisoformat(normalized.replace('Z', '+00:00'))
    except (ValueError, AttributeError, TypeError):
        return None
    return date.timestamp() if date.tzinfo is not None else None


def summarize(paths, *, lanes=(), task_links=None, as_of=None):
    """Durations are inclusive work; coverage is a union of observed UTC intervals."""
    records, incomplete, tasks, outcomes = [], [], defaultdict(list), defaultdict(list)
    task_links = task_links or {}
    for path in sorted({Path(p).resolve() for p in paths}):
        pending = {}
        try:
            lines = path.read_text(encoding='utf-8-sig').splitlines()
        except OSError:
            incomplete.append({'source': str(path), 'reason': 'missing_or_unreadable_log'})
            continue
        for line_number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                incomplete.append({'source': str(path), 'line': line_number, 'reason': 'invalid_or_partial_json'})
                continue
            if not isinstance(row, dict):
                incomplete.append({'source': str(path), 'line': line_number, 'reason': 'invalid_log_record'})
                continue
            original_run, original_lane = row.get('run_id'), row.get('lane')
            # Explicit metadata or caller-supplied links only, never suffix guessing.
            link = task_links.get(original_run, {})
            root_run = row.get('root_run_id') or link.get('run_id')
            root_lane = row.get('root_lane') or link.get('lane') or original_lane
            if row.get('event') in ('phase_started', 'phase_finished'):
                row['event'] = {'phase_started': 'started', 'phase_finished': 'finished'}[row['event']]
                row['at'] = row.get('at_utc')
            if root_run and original_run != root_run:
                row['run_id'], row['lane'] = root_run, root_lane
                if row.get('event') in ('task_started', 'task_finished'):
                    row.update(event='started' if row['event'] == 'task_started' else 'finished',
                               phase='child_task', span_id='child-clock:'+str(original_run))
            row['original_run_id'] = original_run
            row['original_lane'] = original_lane
            row['source_log'] = str(path)
            if row.get('event', '').startswith('task_'):
                tasks[(row.get('lane', 'unknown'), row.get('run_id', str(path)))].append(row)
                continue
            event = row.get('event', row.get('phase'))
            if event in ('account_result', 'research_delivery', 'evidence_available', 'shared_preparation_used', 'efficiency_review', 'batch_expectation', 'candidate_performance', 'performance_followup'):
                outcomes[(row.get('lane', 'unknown'), row.get('run_id', str(path)))].append(row)
                continue
            stage = row.get('stage') or row.get('phase')
            key = row.get('span_id') or (stage, row.get('item'), row.get('account_id'), row.get('role'))
            if event == 'started':
                if key in pending:
                    incomplete.append({'source': str(path), 'reason': 'duplicate_start', 'record': pending[key]})
                pending[key] = row
                continue
            if event not in ('finished', 'completed', 'failed'):
                continue
            start = pending.pop(key, {})
            seconds = row.get('wall_seconds', row.get('elapsed_seconds'))
            status = row.get('status', 'failed' if event == 'failed' else 'completed')
            a = timestamp(row.get('started_at') or start.get('at') or start.get('started_at'))
            b = timestamp(row.get('finished_at') or row.get('at'))
            if a is None or b is None:
                incomplete.append({'source': str(path), 'line': line_number, 'reason': 'missing_span_boundary',
                                   'span_id': row.get('span_id')})
            if a is not None and b is not None and b < a:
                incomplete.append({'source': str(path), 'reason': 'clock_anomaly', 'span_id': row.get('span_id')})
                a = b = None
            records.append({'lane': row.get('lane', start.get('lane', 'unknown')),
                            'run_id': row.get('run_id', start.get('run_id', str(path))),
                            'trial_id': row.get('trial_id'), 'parent_mechanism': row.get('parent_mechanism') or row.get('item'),
                            'stage': stage, 'span_id': row.get('span_id'), 'parent_span_id': row.get('parent_span_id'),
                            'pid': row.get('pid'), 'status': status, 'wall_seconds': seconds,
                            'comparison_key': row.get('comparison_key'), 'rework_reason': row.get('rework_reason'),
                            'code_ref': row.get('code_ref'), 'input_ref': row.get('input_ref'),
                            'cpu_seconds': row.get('cpu_seconds'), 'start': a, 'end': b, 'processes': row.get('processes'),
                            'account_id': row.get('account_id'), 'role': row.get('role'),
                            'counters': row.get('counters', {}), 'source': str(path),
                            'original_run_id': original_run, 'original_lane': original_lane,
                            'shared_key': row.get('shared_key'),
                            'error_type': row.get('error_type') or (row['error'].get('type') if isinstance(row.get('error'), dict) else None)})
        incomplete.extend({'source': str(path), 'reason': 'unclosed_span', 'record': r} for r in pending.values())
    groups = defaultdict(list)
    for row in records:
        groups[(row['lane'], row['run_id'])].append(row)
    overview, phases = [], []
    for key in sorted(set(groups) | set(tasks) | set(outcomes)):
        lane, run = key
        rows = groups[key]
        starts = [r for r in tasks[key] if r['event'] == 'task_started']
        finishes = [r for r in tasks[key] if r['event'] == 'task_finished']
        a = timestamp(starts[0]['at']) if len(starts) == 1 else None
        b = timestamp(finishes[0]['at']) if len(finishes) == 1 else None
        elapsed = b-a if a is not None and b is not None and b >= a else None
        observed_end = b if elapsed is not None else max([r['end'] for r in rows if r['end'] is not None]+[a or 0])
        intervals = [(max(a, r['start']), min(b, r['end'])) for r in rows
                     if elapsed is not None and r['start'] is not None and r['end'] is not None
                     and r['end'] >= a and r['start'] <= b]
        covered = union_seconds(intervals) if elapsed is not None else None
        accounts = [r for r in outcomes[key] if r.get('event', r.get('phase')) == 'account_result']
        deliveries = [r for r in outcomes[key] if r.get('event', r.get('phase')) == 'research_delivery' and not r.get('reference_matrix')]
        # A result, its economic review and a resumed runner all describe the
        # same candidate. Use registered identities, never item-name suffixes.
        delivery_groups = defaultdict(list)
        for row in deliveries:
            identity = next(((field, row[field]) for field in
                ('candidate_id', 'comparison_id', 'trial_id', 'item_id') if row.get(field)), None)
            if identity is not None:
                delivery_groups[identity].append(row)
        delivered = [next((r for r in reversed(group) if r.get('status') == 'completed'), group[-1])
                     for group in delivery_groups.values()]
        evidence = [timestamp(r.get('at')) for r in outcomes[key]
                    if r.get('event', r.get('phase')) == 'evidence_available' and r.get('evidence_kind', 'returns') == 'returns']
        evidence = [t for t in evidence if t is not None and a is not None and t >= a]
        targets = [timestamp(r.get('at')) for r in outcomes[key]
                   if r.get('event', r.get('phase')) == 'evidence_available' and r.get('evidence_kind') == 'targets']
        targets = [t for t in targets if t is not None and a is not None and t >= a]
        def stage_union(names):
            spans = [(r['start'], r['end']) for r in rows if r['stage'] in names and r['start'] is not None and r['end'] is not None]
            if elapsed is not None:
                spans = [(max(a, x), min(b, y)) for x, y in spans if y >= a and x <= b]
            return union_seconds(spans) if spans else None
        machine, account_wall = stage_union(MACHINE_STAGES), stage_union(ACCOUNT_STAGES)
        wall = elapsed if elapsed is not None else (observed_end-a if a is not None else None)
        processes = [r['processes'] for r in rows if isinstance(r.get('processes'), int)]

        def account_count(name):
            if accounts:
                return sum(r[name] for r in accounts) if all(name in r for r in accounts) else None
            values = [r['counters'][name] for r in rows if name in r['counters']]
            return sum(values) if values else None
        stop = b if elapsed is not None else (as_of if len(starts) == 1 and not finishes else None)
        breakdown = wall_breakdown(rows, a, stop)
        prior = next((r['prior'] for r in reversed(outcomes[key]) if r.get('event') == 'performance_followup'), None)
        followup = None
        if prior:
            stage = prior.get('stage')
            followup = {**prior, 'this_round_stage_seconds': (breakdown or {}).get(
                'exclusive_machine_stages', {}).get(stage), 'this_round_computed': account_count('new_accounts'),
                'this_round_reused': account_count('reused_accounts'), 'comparison': 'observational; workload may differ'}
        overview.append({'lane': lane, 'run_id': run, 'previous_round_followup': followup,
                         'status': finishes[0].get('status') if len(finishes) == 1 else 'unfinished_or_unknown',
                         'task_wall_seconds': elapsed, 'covered_seconds': covered,
                         'observed_elapsed_seconds': observed_end-a if a is not None else None,
                         'observed_end': observed_end,
                         'uncovered_seconds': max(0, elapsed-covered) if elapsed is not None else None,
                         'coverage_fraction': covered/elapsed if elapsed else None,
                         'completed_spans': len(rows), 'failed_spans': sum(r['status'] == 'failed' for r in rows),
                         'new_accounts': account_count('new_accounts'),
                         'reused_accounts': account_count('reused_accounts'),
                         'first_comparable_evidence_seconds': min(evidence)-a if evidence else None,
                         'first_target_evidence_seconds': min(targets)-a if targets else None,
                         'delivered_mechanisms': sum(r.get('status') == 'completed' for r in delivered) if deliveries else None,
                         'blocked_mechanisms': sum(r.get('status') == 'blocked' for r in delivered) if deliveries else None,
                         'mechanism_classes': {kind: sum(r.get('classification') == kind for r in delivered)
                                               for kind in ('new', 'inherited', 'variant', 'reopening', 'duplicate', 'unknown')} if deliveries else None,
                         'expected_seconds': starts[0].get('expected_seconds') if len(starts) == 1 else None,
                         'new_mechanisms': starts[0].get('new_mechanisms') if len(starts) == 1 else None,
                         'inherited_mechanisms': starts[0].get('inherited_mechanisms') if len(starts) == 1 else None,
                         'task_clock_valid': elapsed is not None,
                         'post_clock_machine_seconds': union_seconds(
                             (max(b, r['start']), r['end']) for r in rows if r['stage'] in MACHINE_STAGES
                             and r['start'] is not None and r['end'] is not None and r['end'] > b
                         ) if elapsed is not None and any(r['end'] and r['end'] > b and r['stage'] in MACHINE_STAGES
                                                         for r in rows) else None,
                         'wall_breakdown': breakdown,
                         'machine_seconds': machine, 'machine_fraction': machine/wall if machine is not None and wall else None,
                         'account_seconds': account_wall,
                         'seconds_per_new_account': account_wall/overview_new if account_wall is not None
                             and (overview_new := account_count('new_accounts')) else None,
                         'account_processes': max(processes) if processes else None})
        stage_rows = defaultdict(list)
        for row in rows:
            stage_rows[row['stage']].append(row)
        for stage in sorted(stage_rows):
            subset = stage_rows[stage]
            cpu = [r['cpu_seconds'] for r in subset if r['cpu_seconds'] is not None]
            durations = [r['wall_seconds'] for r in subset if r['wall_seconds'] is not None]
            phases.append({'lane': lane, 'run_id': run, 'stage': stage, 'calls': len(subset),
                           'failed': sum(r['status'] == 'failed' for r in subset),
                           'inclusive_work_seconds': sum(durations) if durations else None,
                           'missing_duration_count': sum(r['wall_seconds'] is None for r in subset),
                           'cpu_seconds': sum(cpu) if cpu else None,
                           'missing_cpu_count': len(subset)-len(cpu)})
    present = {r['lane'] for r in overview}
    overview.extend({'lane': lane, 'run_id': None, 'status': 'no_observations', 'task_wall_seconds': None}
                    for lane in lanes if lane not in present)
    shared = []
    # Index the same decoded events once. Non-string historical keys retain
    # the original equality path, including unusual or unhashable values.
    consumers_by_key = defaultdict(list)
    for group in outcomes.values():
        for event in group:
            if (event.get('phase', event.get('event')) == 'shared_preparation_used'
                    and type(event.get('shared_key')) is str
                    and type(event.get('run_id')) is str):
                consumers_by_key[(event['shared_key'], event['run_id'])].append(event.get('consumer_lane'))
    for row in records:
        if row.get('shared_key') and row['stage'] == 'shared_prepare':
            if type(row['shared_key']) is str and type(row['run_id']) is str:
                consumers = set(consumers_by_key.get((row['shared_key'], row['run_id']), ()))
            else:
                consumers = {e.get('consumer_lane') for group in outcomes.values() for e in group
                             if e.get('phase', e.get('event')) == 'shared_preparation_used'
                             and e.get('shared_key') == row['shared_key'] and e.get('run_id') == row['run_id']}
            shared.append({**row, 'benefiting_lanes': sorted(c for c in consumers if c)})
    diagnostics = performance_diagnostics(records)
    finished_tasks = {(r['lane'], r['run_id']): r for r in overview if r.get('task_clock_valid')}
    for row in diagnostics:
        task = finished_tasks.get((row['lane'], row['run_id']))
        row['logged_machine_union_seconds'] = row['machine_operation_seconds']
        if task:
            row['machine_operation_seconds'] = task['machine_seconds']
    return {'schema': 2, 'overview': overview, 'phases': phases, 'attempts': records, 'shared_preparation': shared,
            'performance_diagnostics': diagnostics,
            'candidate_checkpoints': [candidate_checkpoint(group) for group in outcomes.values()
                                      if any(r.get('event') == 'candidate_performance' for r in group)],
            'incomplete': incomplete, 'outcomes': [r for group in outcomes.values() for r in group],
            'scope': 'Observed tasks only; absent observations do not mean paused or zero cost. Phase work is inclusive; never sum parent and child as task elapsed.'}


def previous_hotspot(previous, lane, workspace):
    from ..continuity.contracts import verify_ref
    from ..core.experiment import EvidenceError
    prior = None
    if previous and previous.get('closeout_ref') and previous.get('lane') == lane:
        # A missing historical timing projection cannot block a new research task.
        prior = {'run_id': previous['run_id'], 'receipt_sha256': previous['closeout_ref']['sha256']}
        try:
            saved = read_json(verify_ref(previous['closeout_ref'], workspace))
            row = next((r for r in saved.get('final_timing', {}).get('overview', [])
                        if r.get('run_id') == previous['run_id'] and r.get('lane') == lane), {})
            wall = row.get('wall_breakdown') or {}
            stage = wall.get('largest_machine_stage')
            prior.update(stage=stage, stage_seconds=wall.get('exclusive_machine_stages', {}).get(stage),
                         task_seconds=row.get('task_wall_seconds'), computed=row.get('new_accounts'),
                         reused=row.get('reused_accounts'))
        except (OSError, ValueError, KeyError, EvidenceError):
            prior['status'] = 'previous_timing_unavailable'
    return prior


def candidate_checkpoint(events):
    """Compare distinct observed candidates, within their frozen Base groups and scenarios."""
    plans = {e['plan_sha256']: e['workload'] for e in events if e.get('event') == 'batch_expectation'}
    visits = sorted((e for e in events if e.get('event') == 'candidate_performance'),
                    key=lambda e: e.get('at') or '')
    candidates, seen, warnings = {}, {}, []
    for e in visits:
        item, cohort = e['item_id'], e['cohort']
        row = candidates.setdefault(item, {'cohorts': set(), 'visits': 0, 'computed': 0, 'reused': 0,
                                         'unknown_origin': 0, 'wall_seconds': 0., 'account_days': 0, 'phase_seconds': Counter(),
                                         'plan_versions': set()})
        row['visits'] += 1
        row['cohorts'].add(cohort)
        row['plan_versions'].add(e['plan_sha256'])
        row['wall_seconds'] += e['wall_seconds']
        row['phase_seconds'].update(e.get('phase_seconds', {}))
        row['account_days'] += e.get('account_days', 0)
        row['computed'] += e['computed']
        row['reused'] += e['reused']
        row['unknown_origin'] += e['unknown_origin']
        group = plans.get(e['plan_sha256'], {}).get('base_groups', {}).get(item, {}).get(cohort)
        if not group:
            continue
        for role, ref in e['base_accounts'].items():
            key = (group, role)
            prior = seen.get(key)
            if prior and prior['item'] != item:
                reason = ('base_address_changed' if ref['account_id'] != prior['id'] else
                          'shared_base_recomputed' if ref['origin'] == 'computed' else None)
                if reason:
                    warnings.append({'reason': reason, 'item_id': item, 'cohort': cohort,
                                     'role': role, 'previous_item': prior['item']})
            else:
                seen[key] = {'item': item, 'id': ref['account_id']}
    for row in candidates.values():
        row['largest_stage'] = row['phase_seconds'].most_common(1)[0][0] if row['phase_seconds'] else None
        row['phase_seconds'] = dict(row['phase_seconds'])
        row['cohorts'] = sorted(row['cohorts'])
        row['plan_versions'] = sorted(row['plan_versions'])
        visits_count = row['computed'] + row['reused'] + row['unknown_origin']
        row['seconds_per_account_visit'] = row['wall_seconds']/visits_count if visits_count else None
        row['seconds_per_account_day'] = row['wall_seconds']/row['account_days'] if row['account_days'] else None
    return {'run_id': visits[0]['run_id'] if visits else None,
            'observed_candidates': list(candidates), 'first_two': list(candidates)[:2],
            'candidates': candidates, 'warnings': warnings,
            'forecasts': {p:{k:v for k,v in w.items() if k != 'base_groups'} for p,w in plans.items()}}


def performance_diagnostics(records):
    """Soft evidence for the next optimization; never an execution/admission gate."""
    grouped = defaultdict(list)
    for row in records:
        grouped[row['lane'],row['run_id']].append(row)
    results = []
    for (lane,run), rows in grouped.items():
        stages = defaultdict(list)
        for row in rows:
            stages[row['stage']].append(row)
        def duration(selected):
            intervals = [(r['start'],r['end']) for r in selected if r['start'] is not None and r['end'] is not None]
            return union_seconds(intervals) if intervals else None
        operations = [r for r in rows if r['stage'] in MACHINE_STAGES]
        dispatch = duration(stages['batch_dispatch'])
        replay = duration(stages['account_replay_and_audit'])
        # Only clips belonging to observed dispatch intervals are comparable.
        replay_inside = []
        for a in stages['batch_dispatch']:
            for b in stages['account_replay_and_audit']:
                if all(x is not None for x in (a['start'],a['end'],b['start'],b['end'])):
                    lo,hi=max(a['start'],b['start']),min(a['end'],b['end'])
                    if hi>=lo:replay_inside.append((lo,hi))
        replay_share = union_seconds(replay_inside)/dispatch if dispatch and replay is not None else None
        top = sorted(({'stage':key,'calls':len(values),'wall_union_seconds':duration(values),
                        'inclusive_work_seconds':(sum(r['wall_seconds'] for r in values)
                            if all(r['wall_seconds'] is not None for r in values) else None),
                        'failed':sum(r['status']=='failed' for r in values)} for key,values in stages.items() if values),
                     key=lambda r:r['wall_union_seconds'] or 0,reverse=True)[:8]
        results.append({'lane':lane,'run_id':run,'machine_operation_seconds':duration(operations),
            'dispatch_seconds':dispatch,'replay_seconds':replay,'replay_fraction_of_dispatch':replay_share,
            'resources':[{'stage':r['stage'],**r['counters']['resources']} for r in operations
                         if r['counters'].get('resources')],
            'investigate':('outside_account_replay' if replay_share is not None and replay_share<.2 else
                           'account_replay' if replay_share is not None and replay_share>.7 else 'inspect_top_stages'),
            'unplaced_machine_observations': [
                {'stage':r['stage'], 'wall_seconds':r['wall_seconds'], 'cpu_seconds':r['cpu_seconds'], 'input_ref':r['input_ref']}
                for r in operations if (r['start'] is None or r['end'] is None) and r['wall_seconds'] is not None],
            'base_streams': [{'wall_seconds': r['wall_seconds'], 'status':r['status'], **r['counters']}
                             for r in stages.get('base_stream', [])],
            'top_stages':top,'reuse':[{'stage':r['stage'],**r['counters']['content_reuse']} for r in operations
                                    if r['counters'].get('content_reuse')],
            'scope':'Advisory only. Stage unions overlap; never sum them. Missing intervals remain unknown.'})
    return results


def export(summary, destination):
    out = Path(destination)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out/'efficiency.json', summary)
    for name in ['overview', 'phases', 'attempts']:
        rows = summary[name]
        fields = sorted({key for row in rows for key in row})
        with (out/(name+'.csv')).open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                             for k, v in row.items()} for row in rows)
    lines = ['# 研究耗时摘要', '', '实际任务历时与阶段工作量分开统计；未知时间不填零。', '',
             '| 研究方向 | 任务 | 状态 | 总历时（秒） | 未覆盖（秒） |', '|---|---|---|---:|---:|']
    for row in summary['overview']:
        def fmt(key):
            value = row.get(key)
            return f'{value:.3f}' if value is not None else '未知'
        lines.append(f"| {row['lane']} | {row.get('run_id') or '—'} | {row['status']} | {fmt('task_wall_seconds')} | {fmt('uncovered_seconds')} |")
    lines += ['', f"未闭合或异常记录：{len(summary['incomplete'])}。详见 efficiency.json 和三份明细 CSV。", '']
    for row in summary['overview']:
        wall = row.get('wall_breakdown')
        if wall:
            categories = ', '.join(f'{k}={v:.1f}s' for k,v in wall['by_category_seconds'].items())
            lines.append(f"{row['lane']} 墙钟归因 {categories}。优先检查 {wall['largest_machine_stage']}。")
    for checkpoint in summary.get('candidate_checkpoints', []):
        lines.append(f"{checkpoint['run_id']} 首两候选 {checkpoint['first_two']}，复用提示 {len(checkpoint['warnings'])} 项。")
    for row in summary.get('performance_diagnostics', []):
        lines += [f"机器诊断 {row['lane']} / {row['run_id']}：{row['investigate']}（仅提示，不阻止研究）。",
                  '热点阶段：'+', '.join(r['stage'] for r in row['top_stages']), '']
    (out/'README.md').write_text('\n'.join(lines), encoding='utf-8')
    return out/'efficiency.json'


def workload_rows(lane, item, roles, identity_factory):
    """Freeze real account addresses before returns; roles are not new mechanisms."""
    rows = []
    for role, target_key, cost, delay, withdrawal in roles:
        identity, account_id = identity_factory(target_key, cost, delay, withdrawal)
        rows.append({'lane': lane, 'item_id': item, 'role': role, 'account_id': account_id,
                     'target_key': target_key, 'cost': cost, 'delay': delay, 'withdrawal': withdrawal,
                     'initial_cash': identity['initial_cash']})
    return {'comparisons': rows, 'unique_accounts': len({r['account_id'] for r in rows}),
            'role_count': len(rows), 'economic_mechanisms': 1}


def efficiency_alerts(summary, *, expected_seconds=None):
    alerts = []
    for row in summary['overview']:
        expected = expected_seconds or row.get('expected_seconds')
        if expected and (row.get('observed_elapsed_seconds') or row.get('task_wall_seconds') or 0) > expected*2:
            alerts.append({'lane': row['lane'], 'run_id': row['run_id'], 'reason': 'elapsed_exceeds_estimate_twice'})
    for row in summary['phases']:
        if row['stage'] in ('source_prepare', 'source_requests', 'input_prepare') and (row['inclusive_work_seconds'] or 0) > 1800:
            alerts.append({'lane': row['lane'], 'run_id': row['run_id'], 'reason': 'source_work_exceeds_30_minutes',
                           'interval': int(row['inclusive_work_seconds']//1800)})
    from statistics import median
    comparable = defaultdict(list)
    for row in summary['attempts']:
        if row.get('comparison_key') and row['stage'] == 'account' and row['wall_seconds'] is not None:
            comparable[(row['lane'], row['comparison_key'])].append(row)
    for (lane, key), rows in comparable.items():
        history = []
        for row in sorted(rows, key=lambda r: r['start'] or 0):
            if len(history) >= 3 and row['wall_seconds'] > median(history)*3:
                alerts.append({'lane': lane, 'run_id': row['run_id'], 'account_id': row['account_id'],
                               'reason': 'account_exceeds_comparable_median_three_times', 'comparison_key': key})
            if row['status'] == 'completed':
                history.append(row['wall_seconds'])
    for row in summary['overview']:
        if (row.get('observed_elapsed_seconds') or row.get('task_wall_seconds') or 0) > 3600:
            evidence = [timestamp(e.get('at')) for e in summary.get('outcomes', [])
                        if e.get('run_id') == row['run_id'] and e.get('event', e.get('phase')) == 'evidence_available']
            ends = [r['end'] for r in summary['attempts'] if r['run_id'] == row['run_id'] and r['end'] is not None]
            valid = [e for e in evidence if e is not None]
            gap = max(ends)-max(valid) if valid and ends else row.get('observed_elapsed_seconds') or 0
            if gap > 3600:
                alerts.append({'lane': row['lane'], 'run_id': row['run_id'], 'reason': 'one_hour_since_evidence',
                               'trigger': max(valid) if valid else 'task_start', 'interval': int(gap//3600)})
    return alerts
