"""Freeze original campaign clocks and merge read-only service timing observations."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


PHASES = ('replaying', 'verifying', 'sealing')
TERMINAL = {'succeeded', 'replay_failed', 'verification_failed', 'seal_failed'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(Path(path).read_bytes())


def archive_bytes(ref, store=None):
    path = Path(ref['path']) if 'path' in ref else None
    if path is None or not path.is_file():
        require(store is not None, 'referenced source file is unavailable')
        path = store.resolve(ref['sha256'])
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == ref['sha256'] and len(raw) == ref.get('bytes', ref.get('byte_size', len(raw))),
            'source byte count or SHA differs')
    return raw


def archive_json(ref, store=None):
    return json.loads(archive_bytes(ref, store))


def document_with_ref(path):
    """Return a JSON document and the digest of the exact bytes used to decode it."""
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return json.loads(raw), {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def reference(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def publish(path, value):
    from quant_research.adapters.storage import write_json
    from quant_research.core.nas_paths import resolved_nas_unc

    path = Path(path).resolve()
    require(resolved_nas_unc(path) is not None and 'tests' in [part.casefold() for part in path.parts]
            and not path.exists(), 'census output requires a fresh engineering NAS file')
    write_json(path, value, compact=True)


def scope_rows(index):
    main, supplement = map(archive_json, index['scope_refs'])
    completed, gaps = {}, {}
    for definition in main['definitions'] + main['partial'] + supplement['partial']:
        for period in definition['periods']:
            key = period['comparison_id']
            require(key not in completed or completed[key] == period, 'original comparison identity changed in the scope')
            completed[key] = period
        for cohort in definition.get('missing', []):
            key = (definition['lane'], definition['candidate_id'], cohort)
            gaps[key] = {'lane': key[0], 'candidate_id': key[1], 'item_id': definition['item_id'], 'cohort': cohort,
                         'cutoff': definition.get('cutoff'), 'comparison_id': None, 'source_turn': definition['source_turn'],
                         'original_state': definition.get('gap_status', {}).get(cohort, 'original_unavailable_or_failed')}
    return completed, list(gaps.values())


def delta(start, end):
    if start is None or end is None:
        return None
    observed = (datetime.fromisoformat(end.replace('Z', '+00:00')) - datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds()
    return observed if observed >= 0 else None


def seconds(value):
    return value if type(value) in (float, int) and math.isfinite(value) and value >= 0 else None


def original_cell(row, store):
    meta = {k: row[k] for k in ('comparison_id', 'run_id', 'lane', 'item_id', 'candidate_id', 'cohort', 'start', 'end', 'initial_cash')}
    result_ref = row['result_ref']
    try:
        result = archive_json(result_ref, store)
        require(result['delivery_comparison_id'] == row['comparison_id'] and result['item_id'] == row['item_id']
                and result['status'] == 'completed', 'original result belongs to another completed comparison')
        elapsed = seconds(result.get('elapsed_seconds'))
        error = None if elapsed is not None else 'elapsed_seconds_missing'
    except (ValueError, OSError, KeyError, TypeError) as exc:
        error = type(exc).__name__
        elapsed = None
    return {**meta, 'original_state': 'completed', 'historical_item_wall_seconds': elapsed,
            'historical_item_wall_source': {'ref': result_ref, 'field': 'elapsed_seconds'},
            'historical_timing_error': error, 'original_task_started_at': row.get('started_at'),
            'historical_item_started_at': None, 'historical_item_finished_at': None,
            'comparability': 'recorded item interval excludes some preparation and differs from the service queue and signed path'}


def _shared(run, source, level, label, wall, start=None, end=None, status=None, item_id=None):
    return {'run_id': run['run_id'], 'lane': run['lane'], 'boundary': level, 'label': label, 'wall_seconds': seconds(wall),
            'started_at': start, 'finished_at': end, 'state': status, 'source_ref': source,
            'item_id': item_id, 'attribution': 'shared_scope_no_cell_allocation'}


def _overview(run, ref, data):
    overview = data.get('overview')
    rows = overview if isinstance(overview, list) else [overview] if isinstance(overview, dict) else []
    for row in rows:
        if row.get('run_id', run['run_id']) == run['run_id']:
            wall = row.get('wall_seconds')
            if wall is not None:
                yield _shared(run, ref, 'official_task', 'recorded task wall', wall,
                              row.get('started_at'), row.get('finished_at'), row.get('status'))


def _official_clock(run, ref, store):
    rows = [json.loads(line) for line in archive_bytes(ref, store).splitlines() if line.strip()]
    anchors = {name: [event for event in rows if event.get('run_id') == run['run_id'] and event['event'] == name]
               for name in ('task_started', 'task_finished')}
    start, finish = anchors['task_started'], anchors['task_finished']
    require(len(start) == len(finish) == 1 and not finish[0].get('clock_anomaly'),
            'official clock has missing, ambiguous or anomalous task endpoints')
    begin, end = start[0]['at'], finish[0]['at']
    observed, published = delta(begin, end), seconds(finish[0]['wall_seconds'])
    require(observed is not None and published is not None and abs(observed - published) < 0.01,
            'official task elapsed differs from its own timestamps')
    yield _shared(run, ref, 'official_task', 'recorded task wall', published, begin, end, finish[0]['status'])
    for row in rows:
        if (row.get('run_id') == run['run_id'] and row['event'] == 'finished' and not row.get('parent_span_id')
                and row.get('phase') not in (None, 'shared_prepare')):
            yield _shared(run, ref, 'official_task_phase', row['phase'], row.get('wall_seconds'),
                          row.get('started_at'), row.get('finished_at'), row.get('status'))


def original_shared(index, store):
    rows, errors = [], []
    for run in index['official_run_refs']:
        for ref in run['timing_refs']:
            try:
                data = archive_json(ref, store)
                name = Path(ref['path']).name
                if name == 'root-closeout-readback.json' and data.get('final_clock'):
                    clock = data['final_clock']
                    rows.extend(_official_clock(run, clock, store))
                elif name in ('timing-before-closeout.json', 'final-timing-archive.json'):
                    rows.extend(_overview(run, ref, data))
                elif name == 'machine-observations-five-v1.json':
                    for item in data.get('items', []):
                        candidate = item.get('candidate') or item.get('item_id') or item.get('item')
                        values = [(key, value) for key, value in item.items()
                                  if key.endswith('_seconds') and type(value) in (float, int)]
                        for key, value in values:
                            rows.append(_shared(run, ref, 'strategy_stage_or_subtotal', f'{candidate} {key}', value,
                                                item_id=candidate))
                        if metric := item.get('dispatch_measurement') or item.get('public_operation'):
                            rows.append(_shared(run, ref, 'strategy_dispatch', candidate, metric['wall_seconds'],
                                                metric.get('started_at'), metric.get('finished_at'), metric.get('status'),
                                                item_id=candidate))
                        if inner := item.get('inner_dispatch'):
                            rows.append(_shared(run, ref, 'strategy_stage_or_subtotal', f'{candidate} inner dispatch',
                                                inner.get('wall_seconds'), status=inner.get('status'), item_id=candidate))
                        if collection := item.get('collection'):
                            rows.append(_shared(run, ref, 'strategy_stage_or_subtotal', f'{candidate} inner collection',
                                                collection.get('seconds'), item_id=candidate))
                    for event in data.get('operation_events', []):
                        if event.get('wall_seconds') is not None:
                            phase = event.get('stage') or event.get('phase')
                            rows.append(_shared(run, ref, 'operation_interval', phase, event['wall_seconds'],
                                                event.get('started_at'), event.get('finished_at'), event.get('status')))
                    for key, value in data.items():
                        if key.endswith('_seconds') or key.endswith('_seconds_sum'):
                            if seconds(value) is not None:
                                rows.append(_shared(run, ref, 'run_subtotal', key, value))
                elif 'wall_seconds' in data or 'seconds' in data:
                    exit_code = data.get('exit_code')
                    status = data.get('status') if exit_code is None else 'completed' if exit_code == 0 else 'failed'
                    start, end = data.get('started_at'), data.get('finished_at')
                    item_id, _, version = name.partition('-command-observation-v')
                    rows.append(_shared(run, ref, 'shared_command', name, data.get('wall_seconds', data.get('seconds')),
                                        start, end, status, item_id=item_id if version else None))
            except (ValueError, OSError, KeyError, TypeError) as exc:
                errors.append({'run_id': run['run_id'], 'source_ref': ref, 'error': type(exc).__name__})
    return rows, errors


def freeze_historical(index_path, output, store, reuse_cells=None):
    index_ref = reference(index_path)
    index = archive_json(index_ref)
    completed, gaps = scope_rows(index)
    started = now()
    reused_ref = reference(reuse_cells) if reuse_cells else None
    old = archive_json(reused_ref) if reused_ref else None
    if old:
        require(old['schema'] == 'qr-original-wall-census-v1' and old['source_index_ref'] == index_ref and old['gaps'] == gaps,
                'reused original clock has a different frozen scope')
    saved = {row['comparison_id']: row for row in old['cells'] if row['historical_item_wall_seconds'] is not None} if old else {}
    with store.batch_connections():
        rows = []
        for cid, item in completed.items():
            if cid in saved:
                require(saved[cid]['historical_item_wall_source']['ref'] == item['result_ref'], 'reused original timing reference differs')
            rows.append(saved[cid] if cid in saved else original_cell(item, store))
        shared, errors = original_shared(index, store)
    publish(output, {'schema': 'qr-original-wall-census-v1', 'source_index_ref': index_ref, 'started_at': started,
                     'finished_at': now(), 'reused_cells_ref': reused_ref, 'cells': rows, 'gaps': gaps,
                     'shared': shared, 'shared_source_errors': errors})
    return {'completed': len(rows), 'with_original_item_wall': sum(row['historical_item_wall_seconds'] is not None for row in rows),
            'gaps': len(gaps), 'shared_observations': len(shared), 'shared_source_errors': len(errors)}


def signed_comparison(event, selection, trusted_keys):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.protocol import canonical_bytes

    envelope = event['envelope']
    manifest = envelope['manifest']
    key = trusted_keys[manifest['key_id']]
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
        bytes.fromhex(envelope['signature']), canonical_bytes(manifest))
    require(all(manifest[field] == event[field] for field in ('trial_id', 'definition_sha256', 'plan_sha256', 'run_id'))
            and all(manifest[field] == selection[field] for field in ('environment', 'build_sha256', 'key_id')),
            'signed economic comparison belongs to another observation')
    evaluation = manifest['evaluation']
    require(canonical_hash(evaluation) == event['outcome_sha256'], 'signed economic evaluation digest differs')
    # Both names occur in original plans. Do not replace a missing Base with a control or a stress case.
    choices = [key for key in ('base:candidate:normal', 'base:candidate') if key in evaluation['comparisons']]
    require(len(choices) == 1, 'historical comparison lacks a unique normal candidate versus Base')
    name, = choices
    return {'scenario': name, 'cohort': evaluation['cohorts'][name], 'comparison': evaluation['comparisons'][name],
            'original_review_sha256': evaluation['original_review_sha256'], 'qualification': evaluation.get('qualification')}


def collect_batches(paths, trusted_keys=None):
    batches, observations = [], defaultdict(list)
    for root in paths:
        selection, selection_ref = document_with_ref(root / 'batch-selection.json')
        require(selection['schema'] == 'qr-backtest-period-batch-v1', 'batch selection schema differs')
        boundaries = []
        verified_plans = set()
        for plan in selection['plans']:
            identity = plan['plan_sha256']
            last = None
            for p in sorted((root / identity).glob('*.json')):
                event, ref = document_with_ref(p)
                require(all(event.get(key) == plan[key] for key in ('plan_sha256', 'trial_id', 'definition_sha256')),
                        'batch observation does not belong to its frozen plan')
                if trusted_keys and event['event'] == 'verified':
                    event['normal_vs_base'] = signed_comparison(event, selection, trusted_keys)
                event.pop('envelope', None)  # The bound source file retains the full signed receipt.
                event.update(source_ref=ref, service_environment=selection['environment'],
                             service_build_sha256=selection.get('build_sha256'))
                observations[plan['trial_id']].append(event)
                boundaries.append(event['observed_at'])
                last = event
            if last and last['event'] == 'verified':
                verified_plans.add(identity)
        first, last = min(boundaries, default=None), max(boundaries, default=None)
        batches.append({'batch_ref': selection_ref, 'ordered_plans': len(selection['plans']),
                        'verified_plans': len(verified_plans), 'first_observed_at': first, 'latest_observed_at': last,
                        'observed_extent_seconds': delta(first, last),
                        'state': 'complete' if len(verified_plans) == len(selection['plans']) else 'partial',
                        'boundary': 'collector observation span, includes idle gaps between invocations'})
    return batches, observations


def service_events(store, environment, run_ids):
    """Read append-only job transitions without storing signed bodies or credentials."""
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.jobs import MySQLJobs
    from quant_research_backtest_service.protocol import run_id_valid

    jobs = MySQLJobs(store, environment)
    ids = sorted(set(run_ids))
    require(all(run_id_valid(run_id) for run_id in ids), 'invalid service run identity')
    results = defaultdict(list)
    if not ids:
        return results
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        for start in range(0, len(ids), 250):
            group = ids[start:start + 250]
            marker = ','.join(['%s'] * len(group))
            cursor.execute(f'SELECT run_id,event_no,sha256,body FROM {jobs.event_table} WHERE environment=%s '
                           f'AND run_id IN ({marker}) ORDER BY run_id,event_no', (environment, *group))
            for run_id, sequence, digest, body in cursor.fetchall():
                event = json.loads(body)
                require(event['sequence'] == sequence and sequence == len(results[run_id]) and canonical_hash(event) == digest,
                        f'service event failed readback for {run_id}/{sequence}')
                results[run_id].append({**event, 'event_sha256': digest})
    return results


def attempts(events):
    result = []
    current = None
    previous = None
    for event in events:
        state, stamp = event['state'], event['updated_at']
        if state == 'queued':
            if current is not None:
                result.append(current)
            current = {'queued_at': stamp, 'worker_started_at': None, 'terminal_at': None, 'state': state,
                       'queue_seconds': None, 'worker_elapsed_seconds': None, 'stage_measurements': []}
        require(current is not None, 'job event stream does not start with queued')
        if state in PHASES + tuple(TERMINAL) and current['terminal_at'] is None:
            if current['worker_started_at'] is None and state in PHASES:
                current.update(worker_started_at=stamp, queue_seconds=delta(current['queued_at'], stamp))
            if (duration := seconds(event['stage_seconds'])) is not None:
                current['stage_measurements'].append({'reported_phase': previous, 'transition': state,
                    'seconds': duration, 'event_sequence': event['sequence'], 'event_sha256': event['event_sha256']})
            current['state'] = state
            if state in TERMINAL:
                current.update(terminal_at=stamp, worker_elapsed_seconds=delta(current['worker_started_at'], stamp),
                               failure=event['failure'])
        previous = state
    if current is not None:
        result.append(current)
    return result


def summarize(original, batches, observations, journals):
    rows = []
    scope_ids = {row['comparison_id'] for row in original['cells']}
    for old in original['cells'] + original['gaps']:
        records = sorted(observations.get(old['comparison_id'], []), key=lambda item: item['observed_at'])
        by_run = defaultdict(list)
        for event in records:
            if event.get('run_id'):
                by_run[event['run_id']].append(event)
        runs = []
        for rid, observed in by_run.items():
            env = observed[-1]['service_environment']
            events = journals.get(env, {}).get(rid)
            receipts = [item for item in observed if item['event'] == 'verified']
            finished = next((event['updated_at'] for event in events or () if event['state'] == 'succeeded'), None)
            created = events[0]['updated_at'] if events else None
            requests = {(request['started_at'], request['action'], request['attempt']): request
                        for item in observed for request in item.get('http_requests', [])}
            sources = {'segments': [{'event': item['event'], 'started_at': item.get('client_started_at'),
                         'observed_at': item['observed_at'], 'wall_seconds': item.get('client_seconds_including_readback'),
                         'independent_readback_seconds': item.get('independent_readback_seconds')}
                        for item in observed if item['event'] in {'verified', 'collection_failed', 'service_failed', 'waiting'}],
                       'requests': sorted(requests.values(), key=lambda row: row['started_at']) if requests else None}
            runs.append({'run_id': rid, 'state': events[-1]['state'] if events else 'server_clock_unavailable',
                         'authoritative_events': events, 'attempts': attempts(events or ()), 'server_created_at': created,
                         'server_succeeded_at': finished, 'created_to_succeeded_seconds': delta(created, finished),
                         'verified': bool(receipts) and observed[-1]['event'] == 'verified',
                         'verified_receipts': receipts, 'client_http': sources})
        state = ('original_gap' if old['comparison_id'] is None else 'verified' if any(r['verified'] for r in runs)
                 else 'observed' if records else 'not_yet_observed')
        rows.append({**old, 'census_state': state, 'service_runs': runs, 'client_observations': records,
                     'paired_speed_ratio': None})

    shared_by_strategy = defaultdict(list)
    for fact in original['shared']:
        if fact.get('item_id'):
            shared_by_strategy[fact['run_id'], fact['item_id']].append(fact)
    groups = {}
    for axis, keys in {'lane': ('lane',), 'strategy': ('lane', 'candidate_id'), 'period': ('lane', 'cohort')}.items():
        grouped = defaultdict(list)
        for row in rows:
            grouped[tuple(row[key] for key in keys)].append(row)
        items = []
        for key, members in sorted(grouped.items()):
            old = [value for row in members if (value := row.get('historical_item_wall_seconds')) is not None]
            # Only one current comparison can represent each cell in roll-ups. All attempts remain above.
            latest = [max(row['service_runs'], key=lambda run: run['server_created_at'] or '', default=None) for row in members]
            service = [r['created_to_succeeded_seconds'] for r in latest if r and r['verified'] and r['created_to_succeeded_seconds'] is not None]
            starts = [r['server_created_at'] for r in latest if r and r['server_created_at'] is not None]
            finishes = [r['server_succeeded_at'] for r in latest if r and r['verified'] and r['server_succeeded_at'] is not None]
            scoped = sum(row['original_state'] == 'completed' for row in members)
            complete = bool(scoped) and len(starts) == len(finishes) == scoped
            item_ids = sorted({row['item_id'] for row in members})
            group = dict(zip(keys, key)) | {'states': dict(Counter(row['census_state'] for row in members)),
                         'historical_individual_wall': {'n': len(old), 'median_seconds': median(old) if old else None},
                         'service_individual_created_to_success': {'n': len(service), 'median_seconds': median(service) if service else None},
                         'service_scope_completion_span': {'earliest_created_at': min(starts, default=None),
                             'latest_verified_job_completion_at': max(finishes, default=None),
                             'elapsed_seconds': delta(min(starts), max(finishes)) if complete else None,
                             'scope_complete': complete, 'includes_inter_job_wait': True},
                         'observed_service_failures': sum(event['event'] in {'service_failed','request_failed','collection_failed'}
                                                          for row in members for event in row['client_observations']),
                         'paired_speed_ratio': None}
            if axis == 'strategy':
                original_items = sorted({(row['run_id'], row['item_id']) for row in members if row.get('run_id')})
                group.update(item_ids=item_ids, historical_strategy_shared_timings=[fact for identity in original_items
                             for fact in shared_by_strategy.get(identity, ())])
            items.append(group)
        groups[axis] = items
    return {'schema': 'qr-service-wall-census-v1', 'observed_at': now(), 'counts': dict(Counter(r['census_state'] for r in rows)),
            'groups': groups, 'cells': rows, 'batches': batches, 'shared_original_timings': original['shared'],
            'original_shared_source_errors': original['shared_source_errors'],
            'outside_frozen_scope': {trial: evidence for trial, evidence in observations.items() if trial not in scope_ids},
            'comparison_boundary': 'original item wall and service queue/verified archival footprints differ; use frozen representative ABBA for ratios'}


def comparison_table(census):
    """One row per original window, including failed and missing windows."""
    result = []
    for cell in census['cells']:
        row = {k: cell.get(k) for k in ('lane', 'item_id', 'candidate_id', 'cohort', 'comparison_id', 'original_state',
                                        'census_state', 'start', 'end', 'initial_cash', 'historical_item_wall_seconds')}
        runs = cell['service_runs']
        latest = max(runs, key=lambda r: r['server_created_at'] or '', default=None)
        row['latest_service_attempt'] = {'id': latest['run_id'], 'state': latest['state']} if latest else None
        signed = [(r, e) for r in runs if r['verified'] for e in r['verified_receipts']]
        if signed:
            run, event = max(signed, key=lambda pair: pair[1]['observed_at'])
            economics = event['normal_vs_base']
            for _, observation in signed:
                prior = observation['normal_vs_base']
                require(all(economics[k] == prior[k] for k in ('scenario', 'cohort', 'comparison', 'original_review_sha256')),
                        'verified reruns disagree on original financial outcomes')
            row.update(normal_vs_base=economics, run_id=run['run_id'], build_sha256=event['service_build_sha256'],
                       role_accounts=event['role_accounts'], distinct_computations=event['distinct_computations'],
                       new_accounts=event['new_accounts'], reused_verified_accounts=event['reused_verified_accounts'],
                       server_wall_seconds=run['created_to_succeeded_seconds'], worker_attempts=run['attempts'],
                       client_wall_seconds=event['client_seconds_including_readback'],
                       signed_receipt_ref=event['source_ref'], artifact_ref=event['artifact'])
        result.append(row)
    return {'schema': 'qr-service-standard-period-comparisons-v1', 'observed_at': census['observed_at'],
            'counts': census['counts'], 'comparison_boundary': census['comparison_boundary'], 'periods': result}


def main():
    from quant_research.adapters.central import CentralStore

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    freeze = sub.add_parser('freeze-original')
    freeze.add_argument('index', type=Path)
    freeze.add_argument('output', type=Path)
    freeze.add_argument('--reuse-cells', type=Path)
    census = sub.add_parser('summarize')
    census.add_argument('original', type=Path)
    census.add_argument('output', type=Path)
    census.add_argument('--batch', type=Path, action='append', default=[])
    census.add_argument('--release', type=Path, action='append', default=[],
                        help='Read actual events from these installations using SELECT-only credentials')
    census.add_argument('--comparison-output', type=Path, help='Write a compact, signature-checked original-period table')
    args = parser.parse_args()
    if args.command == 'freeze-original':
        print(json.dumps(freeze_historical(args.index, args.output, CentralStore(), reuse_cells=args.reuse_cells)))
        return
    old = read(args.original)
    require(not args.comparison_output or args.release, 'financial report requires an installed signing trust anchor')
    require(old['schema'] == 'qr-original-wall-census-v1', 'original frozen clock schema differs')
    settings_by_release = [read(release / 'installation.json') for release in args.release]
    trusted_keys = {}
    for settings in settings_by_release:
        key_id, public = settings['key_id'], settings['public_key_hex']
        require(trusted_keys.setdefault(key_id, public) == public, 'installed verification keys disagree')
    batches, observations = collect_batches(args.batch, trusted_keys)
    journals = {}
    sources = set()
    for settings in settings_by_release:
        env = settings['environment']
        location = (env, settings['store_prefix'])
        if location in sources:
            continue
        sources.add(location)
        ids = [e['run_id'] for records in observations.values() for e in records
               if e.get('run_id') and e['service_environment'] == env]
        store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
        observed = service_events(store, env, ids)
        group = journals.setdefault(env, {})
        require(all(rid not in group or group[rid] == events for rid, events in observed.items()), 'service clock sources conflict')
        group.update(observed)
    receipt = summarize(old, batches, observations, journals)
    receipt['original_frozen_clock_ref'] = reference(args.original)
    compact = comparison_table(receipt) if args.comparison_output else None
    publish(args.output, receipt)
    if args.comparison_output:
        compact['wall_census_ref'] = reference(args.output)
        publish(args.comparison_output, compact)
    print(json.dumps(receipt['counts']))


if __name__ == '__main__':
    main()
