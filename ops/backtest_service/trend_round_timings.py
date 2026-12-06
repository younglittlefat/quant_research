"""Inspect eight frozen trend service runs without starting financial accounts."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from time import perf_counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import canonical_bytes, parse_json, require, verify_attestation, receipt_identity, receipt_authority


COHORTS = ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))
REPLAY_PARTS = ('prepare_wall_seconds', 'formation_persistence_wall_seconds', 'account_loop_wall_seconds')
VERIFY_PARTS = ('prepare_wall_seconds', 'registry_and_formation_check_wall_seconds',
                'account_read_audit_wall_seconds', 'stress_observe_wall_seconds',
                'fixed_trend_attribution_wall_seconds', 'other_account_loop_wall_seconds',
                'comparison_and_report_wall_seconds')
NATIVE_TABLES = {'manifest.json', 'corporate_actions.parquet', 'daily_account.parquet',
                 'daily_equity.parquet', 'decisions.parquet', 'execution_contract.parquet',
                 'fills.parquet', 'positions.parquet', 'targets.parquet'}


def seconds(start, end):
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def read_ref(ref):
    raw = Path(ref['path']).read_bytes()
    require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'],
            'trend_timing_frozen_reference_changed')
    return raw


def signed_checkpoint(path, job, stage, settings, public):
    raw = path.read_bytes()
    row = parse_json(raw)
    claims = {key: row[key] for key in ('schema', 'stage', 'environment', 'key_id',
                                       'build_sha256', 'run_id', 'plan_sha256', 'sha256')}
    require(row['stage'] == stage and row['environment'] == settings['environment']
            and row['key_id'] == settings['key_id'] and row['build_sha256'] == settings['build_sha256']
            and row['run_id'] == job['run_id'] and row['plan_sha256'] == job['plan_sha256']
            and row['sha256'] == canonical_hash(row['payload']), 'trend_timing_checkpoint_scope_differs')
    public.verify(bytes.fromhex(row['signature']), canonical_bytes(claims))
    return row['payload'], {'path': str(path), 'sha256': sha256(raw).hexdigest(),
                            'bytes': len(raw), 'checkpoint_signature_valid': True}


def queue_intervals(events):
    """One wait per queued transition; a resumed job may begin at any stage."""
    result = []
    for pos, event in enumerate(events):
        if event['state'] != 'queued':
            continue
        following = next((row for row in events[pos+1:]
                          if row['state'] in ('queued', 'replaying', 'verifying', 'sealing', 'succeeded')),
                         None)
        started = following if following and following['state'] in ('replaying', 'verifying', 'sealing') else None
        interval = {'queued_at': event['updated_at'],
                    'started_at': started['updated_at'] if started else None,
                    'start_state': started['state'] if started else None,
                    'seconds': seconds(event['updated_at'], started['updated_at']) if started else None}
        if interval['seconds'] is not None:
            require(interval['seconds'] >= 0, 'trend_timing_negative_queue_wait')
        result.append(interval)
    return result


def diagnostic(item, schema, parts):
    if item is None:
        return None
    require(item['schema'] == schema and item['clock'] == 'process_local_perf_counter',
            'trend_timing_diagnostic_identity_differs')
    require(all(item[name] >= 0 for name in parts)
            and abs(sum(item[name] for name in parts)-item['total_wall_seconds']) < 1e-5,
            'trend_timing_diagnostic_partition_differs')
    return item


def summarize_run(cohort, run_id, job, events, plan, settings, transport, store, work_root, public):
    require(events and events[0]['state'] == 'queued'
            and [e['sequence'] for e in events] == list(range(len(events)))
            and events[-1]['sequence'] == job['sequence'] and events[-1]['state'] == 'succeeded',
            'trend_timing_event_chain_differs')
    require(job['trial_id'] == plan['trial_id'] and job['plan_sha256'] == canonical_hash(plan),
            'trend_timing_job_plan_differs')
    stage_events = {state: [e for e in events if e['state'] == state]
                    for state in ('replaying', 'verifying', 'sealing')}
    # Result disclosure can append another succeeded event with no stage time.
    stage_events['succeeded'] = [e for e in events if e['state'] == 'succeeded'
                                 and e['stage_seconds'] is not None]
    require(all(stage_events.values()), 'trend_timing_success_stages_incomplete')
    replay_event, verify_event, seal_event, success_event = (
        stage_events[state][-1] for state in ('replaying', 'verifying', 'sealing', 'succeeded'))
    require(replay_event['sequence'] < verify_event['sequence'] < seal_event['sequence'] < success_event['sequence'],
            'trend_timing_final_stage_order_differs')
    waits = queue_intervals(events)
    require(waits and waits[-1]['started_at'] is not None, 'trend_timing_final_queue_start_missing')
    failures = [e for e in events if e['failure'] is not None]
    retries = [e for e in events[1:] if e['state'] == 'queued']

    checkpoints = []
    if public is None:
        replay = {'replay_seconds': verify_event['stage_seconds'], 'receipt': {}}
        verification = {'verification_seconds': seal_event['stage_seconds'], 'report': {}}
    else:
        root = work_root / settings['environment'] / run_id
        replay, replay_ref = signed_checkpoint(root/'replay.json', job, 'replay', settings, public)
        verification, verification_ref = signed_checkpoint(root/'verification.json', job, 'verification', settings, public)
        require(verification['replay_sha256'] == canonical_hash(replay)
                and len(replay['receipt']['accounts']) == len(verification['report']['accounts']) == len(plan['accounts'])
                and verification['report']['evaluation']['cohort'] == cohort,
                'trend_timing_checkpoint_account_matrix_differs')
        # A resumed stage can be authenticated by its checkpoint although the event
        # transition reused that checkpoint and therefore recorded no stage duration.
        for event, value in ((verify_event, replay['replay_seconds']),
                             (seal_event, verification['verification_seconds'])):
            require(event['stage_seconds'] is None or event['stage_seconds'] == value,
                    'trend_timing_stage_seconds_differs_from_checkpoint')

        checkpoints = [replay_ref, verification_ref]

    replay_diag = diagnostic(replay['receipt'].get('diagnostic_timing'), 'trend_round_timing_v1', REPLAY_PARTS)
    verify_diag = diagnostic(verification['report'].get('diagnostic_timing'), 'trend_round_timing_v1', VERIFY_PARTS)
    worker_diag = verification.get('diagnostic_timing')
    if worker_diag is not None:
        require(worker_diag['schema'] == 'trend_round_worker_timing_v1'
                and worker_diag['clock'] == 'process_local_perf_counter',
                'trend_timing_worker_diagnostic_differs')
    stress = worker_diag['stress_report_wall_seconds'] if worker_diag else None
    require(stress is None or stress >= 0, 'trend_timing_negative_stress_report')
    replay_outer = replay['replay_seconds']-replay_diag['total_wall_seconds'] if replay_diag else None
    verify_outer = (verification['verification_seconds']-verify_diag['total_wall_seconds']-stress
                    if verify_diag and stress is not None else None)
    require(replay_outer is None or replay_outer >= -1e-5, 'trend_timing_replay_partition_exceeds_stage')
    require(verify_outer is None or verify_outer >= -1e-5, 'trend_timing_verify_partition_exceeds_stage')

    bundle_raw = None if checkpoints else store.resolve(job['attestation']['manifest']['artifact_ref']['sha256']).read_bytes()
    manifest = verify_attestation(
        job['attestation'], receipt_authority(settings, store, job=job),
        environment=settings['environment'], trial_id=job['trial_id'], task_id=transport['task_id'],
        lane=transport['lane'], definition_sha256=job['definition_sha256'],
        plan_revision=plan['plan_revision'], expected_accounts=plan['accounts'],
        resolve_many=store.resolve_many, build_sha256=settings['build_sha256'], run_id=run_id,
        plan_sha256=job['plan_sha256'], audit_version=verification['report'].get('audit_version'),
        resolve_expected=lambda sizes: store.resolve_many(sizes, expected_sizes=sizes, io_workers=4),
        verified_bundle_bytes=bundle_raw)
    if checkpoints:
        require(manifest['evaluation'] == verification['report']['evaluation']
                and {(a['cohort'], a['role'], a['scenario'], a['computation_id']) for a in manifest['accounts']}
                == {(a['cohort'], a['role'], a['scenario'], a['computation_id'])
                    for a in verification['report']['accounts']},
                'trend_timing_attestation_and_checkpoint_differ')
    evidence_paths = [ref['path'] for a in manifest['accounts'] for ref in a['evidence']]
    if checkpoints:
        require(set(evidence_paths) <= set(verification['files']), 'trend_timing_signed_files_incomplete')
        bundle_file_count = len(verification['files'])
    else:
        bundle_file_count = len(parse_json(bundle_raw)['files'])
    for account in manifest['accounts']:
        listed = {Path(ref['path']).name for ref in account['evidence']
                  if ref['path'].startswith('accounts/'+account['computation_id']+'/')}
        require(NATIVE_TABLES <= listed, 'trend_timing_native_tables_incomplete')

    queue_sum = (sum(row['seconds'] for row in waits) if all(row['seconds'] is not None for row in waits)
                 else None)
    replay_work = diagnostic_role_totals([{'replay': replay_diag}], 'replay')
    timing = {
        'queue_wait_seconds': queue_sum,
        'replay_prepare_plus_account_wall_seconds': replay['replay_seconds'],
        'replay_prepare_plus_account_process_cpu_seconds': replay.get('replay_process_cpu_seconds'),
        'verification_prepare_audit_stress_attribution_wall_seconds': verification['verification_seconds'],
        'verification_prepare_audit_stress_attribution_process_cpu_seconds': verification.get('verification_process_cpu_seconds'),
        'seal_wall_seconds': success_event['stage_seconds'],
        'worker_start_to_success_wall_seconds': seconds(waits[-1]['started_at'], success_event['updated_at']),
        'submit_to_success_wall_seconds': seconds(events[0]['updated_at'], success_event['updated_at']),
        'prepare_only_seconds': replay_diag['prepare_wall_seconds'] if replay_diag else None,
        'account_replay_only_seconds': (sum(work['replay_wall_seconds'] for work in replay_work.values())
                                        if replay_work and all('replay_wall_seconds' in work for work in replay_work.values())
                                        else None),
        'stress_only_seconds': None,
        'trend_attribution_only_seconds': verify_diag['fixed_trend_attribution_wall_seconds'] if verify_diag else None,
        'seal_process_cpu_seconds': None,
        'replay_diagnostic': replay_diag, 'verification_diagnostic': verify_diag,
        'worker_stress_report_wall_seconds': stress,
        'replay_outer_unattributed_wall_seconds': replay_outer,
        'verification_outer_unattributed_wall_seconds': verify_outer,
    }
    return {
        'run_id': run_id, 'trial_id': job['trial_id'], 'state': job['state'],
        'account_roles_scenarios': len(manifest['accounts']),
        'signed_bundle_files': bundle_file_count,
        'signed_account_evidence_paths': len(evidence_paths),
        'submitted_at': events[0]['updated_at'], 'worker_started_at': waits[-1]['started_at'],
        'succeeded_at': success_event['updated_at'],
        'failure_events': len(failures), 'retry_queue_events': len(retries),
        'queue_intervals': waits,
        'failed_attempt_events': [{k: e[k] for k in ('sequence', 'state', 'updated_at', 'failure', 'stage_seconds')}
                                  for e in failures],
        'checkpoint_reuse_event_stage_missing': {
            'replay_seconds': verify_event['stage_seconds'] is None,
            'verification_seconds': seal_event['stage_seconds'] is None},
        'events': [{k: e[k] for k in ('sequence', 'state', 'updated_at', 'failure', 'stage_seconds')}
                   for e in events],
        'checkpoint_refs': checkpoints,
        'receipt_verified': True,
        **({'attestation_signature_valid': True} if checkpoints else {}),
        'signed_bundle_and_every_cas_member_readback_valid': True,
        'required_native_account_tables_present': True,
        'timing': timing, 'compute_placement': replay.get('compute_placement'),
    }


def total(stages, key):
    values = [stage[key] for stage in stages]
    return sum(values) if all(value is not None for value in values) else None


def diagnostic_total(stages, group, key):
    values = [(stage[group] or {}).get(key) for stage in stages]
    return sum(values) if all(value is not None for value in values) else None


def diagnostic_role_totals(stages, group):
    """Report a full batch's measured role work, including resumed checkpoints."""
    totals = {}
    for stage in stages:
        roles = (stage[group] or {}).get('account_work_by_role')
        if not isinstance(roles, dict) or not roles:
            return None
        for role, work in roles.items():
            if not isinstance(work, dict) or not all(type(value) in (float, int) and math.isfinite(value)
                                                     for value in work.values()):
                return None
            role_total = totals.setdefault(role, {})
            for metric, value in work.items():
                role_total[metric] = role_total.get(metric, 0) + value
    return totals


def optional_json(path):
    return parse_json(path.read_bytes()) if path.is_file() else None


def optional_wall(path):
    record = optional_json(path)
    if record is None:
        return None
    value = record['wall_seconds']
    require(type(value) in (float, int) and math.isfinite(value) and value >= 0,
            'trend_timing_invalid_client_wall')
    return value


@contextmanager
def client_stage(round_dir, stage):
    """Record one actual attempt under the round operator lock; earlier timings are immutable."""
    path = round_dir/f'{stage}-wall.json'
    retry = 0
    while path.exists():
        retry += 1
        path = round_dir/f'{stage}-retry{retry}-wall.json'
    started, tic = datetime.now(timezone.utc), perf_counter()
    code = 1
    try:
        yield
        code = 0
    finally:
        record = dict(started_at=started.isoformat(), ended_at=datetime.now(timezone.utc).isoformat(),
                      returncode=code, wall_seconds=perf_counter()-tic)
        publish_once(path, canonical_bytes(record)+b'\n')


def client_attempt_walls(round_dir, stage):
    first = optional_json(round_dir/f'{stage}-wall.json')
    result = {f'{stage}_entry': first}
    retries = list(round_dir.glob(f'{stage}-retry[0-9]*-wall.json'))
    if not retries:
        return result
    require(first is not None, 'trend_timing_first_attempt_missing')
    entries = [first, *sorted((parse_json(p.read_bytes()) for p in retries),
                              key=lambda e: datetime.fromisoformat(e['started_at']))]
    for i, entry in enumerate(entries):
        wall = entry['wall_seconds']
        require(type(wall) in (int, float) and math.isfinite(wall) and wall >= 0
                and seconds(entry['started_at'], entry['ended_at']) >= 0,
                'trend_timing_invalid_client_wall')
        if i:
            require(seconds(entries[i-1]['ended_at'], entry['started_at']) >= 0,
                    'trend_timing_overlapping_client_attempts')
    result[f'{stage}_attempts'] = {
        'entries': entries, 'failed_attempts': sum(e['returncode'] != 0 for e in entries),
        'active_machine_wall_seconds': sum(e['wall_seconds'] for e in entries),
        'elapsed_start_first_to_finish_last': seconds(first['started_at'], entries[-1]['ended_at']),
    }
    return result


def build_report(round_dir, installation=None):
    round_dir = Path(round_dir).resolve(strict=True)
    release = optional_json(round_dir/'release-install.stdout.json')
    installation = installation or (Path(release['release'])/'installation.json' if release else None)
    require(installation is not None, 'trend_timing_installation_required')
    installation = Path(installation)
    settings = parse_json(installation.read_bytes())
    transport = parse_json((round_dir/'service-transport-v1.json').read_bytes())
    runs = parse_json((round_dir/'service-runs.json').read_bytes())
    definition_raw = (round_dir/'definition-v1.json').read_bytes()
    definition = parse_json(definition_raw)
    definition_sha = sha256(definition_raw).hexdigest()
    require(set(runs) == set(transport['plan_refs']) == set(COHORTS)
            and len(set(runs.values())) == len(COHORTS), 'trend_timing_cohort_matrix_differs')
    require(definition.get('task_id', transport['task_id']) == transport['task_id']
            and transport['lane'] == 'trend_following'
            and all(settings[key] == transport[key] for key in
                    ('environment', 'store_prefix', 'archive_root', 'build_sha256')) and receipt_identity(settings) == receipt_identity(transport)
            and (release is None or release['build_sha256'] == transport['build_sha256']),
            'trend_timing_frozen_release_differs')
    if 'research_plan_ref' in definition:
        read_ref(definition['research_plan_ref'])

    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    jobs = MySQLJobs(store, settings['environment'])
    public = (None if 'receipt_schema' in receipt_identity(settings) else
              Ed25519PublicKey.from_public_bytes(bytes.fromhex(transport['public_key_hex'])))
    cohorts = {}
    with store.batch_connections():
        records = {cohort: jobs.get(run_id) for cohort, run_id in runs.items()}
        require(all(job is not None and job['state'] == 'succeeded'
                    and job['run_id'] == runs[cohort] and job['definition_sha256'] == definition_sha
                    and job['attestation'] is not None for cohort, job in records.items()),
                'trend_timing_job_scope_or_state_differs')
        with store.connection() as connection, connection.cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            markers = ','.join(['%s']*len(runs))
            cursor.execute(f'SELECT run_id,event_no,sha256,body FROM {jobs.event_table} '
                           f'WHERE environment=%s AND run_id IN ({markers}) ORDER BY run_id,event_no',
                           (settings['environment'], *runs.values()))
            event_rows = cursor.fetchall()
        events = {run_id: [] for run_id in runs.values()}
        for run_id, sequence, digest, raw in event_rows:
            event = parse_json(raw)
            require(canonical_hash(event) == digest and event['sequence'] == sequence,
                    'trend_timing_event_hash_differs')
            events[run_id].append(event)
        for cohort, run_id in runs.items():
            ref = transport['plan_refs'][cohort]
            plan = parse_json(read_ref(ref))
            require(canonical_hash(plan) == records[cohort]['plan_sha256']
                    and plan['task_id'] == transport['task_id'] and plan['lane'] == transport['lane']
                    and plan['definition_sha256'] == definition_sha
                    and plan['build_sha256'] == settings['build_sha256']
                    and {a['cohort'] for a in plan['accounts']} == {cohort},
                    'trend_timing_plan_scope_differs')
            cohorts[cohort] = summarize_run(cohort, run_id, records[cohort], events[run_id], plan,
                                            settings, transport, store, Path(settings['work_root']), public)

    ordered = sorted(cohorts.values(), key=lambda row: row['worker_started_at'])
    stages = [row['timing'] for row in ordered]
    cpu = (total(stages, 'replay_prepare_plus_account_process_cpu_seconds'),
           total(stages, 'verification_prepare_audit_stress_attribution_process_cpu_seconds'))
    totals = {
        'batch_first_submit_to_last_success_wall_seconds': seconds(
            min(row['submitted_at'] for row in ordered), max(row['succeeded_at'] for row in ordered)),
        'worker_replay_prepare_plus_account_wall_seconds_sum': total(stages, 'replay_prepare_plus_account_wall_seconds'),
        'worker_verification_wall_seconds_sum': total(stages, 'verification_prepare_audit_stress_attribution_wall_seconds'),
        'worker_seal_wall_seconds_sum': total(stages, 'seal_wall_seconds'),
        'replay_and_verification_process_cpu_seconds_sum': sum(cpu) if all(x is not None for x in cpu) else None,
        'queue_wait_seconds_not_additive': {cohort: cohorts[cohort]['timing']['queue_wait_seconds'] for cohort in runs},
        'financial_account_roles_scenarios': sum(row['account_roles_scenarios'] for row in ordered),
        'signed_bundle_files': sum(row['signed_bundle_files'] for row in ordered),
        'failure_event_count': sum(row['failure_events'] for row in ordered),
        'retry_count': sum(row['retry_queue_events'] for row in ordered),
        'replay_diagnostic_wall_seconds_sum': {key: diagnostic_total(stages, 'replay_diagnostic', key)
                                               for key in (*REPLAY_PARTS, 'total_wall_seconds')},
        'verification_diagnostic_wall_seconds_sum': {key: diagnostic_total(stages, 'verification_diagnostic', key)
                                                     for key in (*VERIFY_PARTS, 'total_wall_seconds')},
        'worker_stress_report_wall_seconds_sum': total(stages, 'worker_stress_report_wall_seconds'),
        'replay_outer_unattributed_wall_seconds_sum': total(stages, 'replay_outer_unattributed_wall_seconds'),
        'verification_outer_unattributed_wall_seconds_sum': total(stages, 'verification_outer_unattributed_wall_seconds'),
    }
    role_substages = {
        'replay_account_work_by_role': diagnostic_role_totals(stages, 'replay_diagnostic'),
        'verification_account_work_by_role': diagnostic_role_totals(stages, 'verification_diagnostic'),
        'replay_account_loop_residual_wall_seconds_sum': diagnostic_total(
            stages, 'replay_diagnostic', 'account_loop_residual_wall_seconds'),
        'verification_account_read_audit_residual_wall_seconds_sum': diagnostic_total(
            stages, 'verification_diagnostic', 'account_read_audit_residual_wall_seconds'),
    }
    totals.update({key: value for key, value in role_substages.items() if value is not None})
    # R64 used the shorter spelling. Keep both old consumers' fields exact.
    totals['batch_submit_to_last_success_wall_seconds'] = totals['batch_first_submit_to_last_success_wall_seconds']
    if totals['replay_diagnostic_wall_seconds_sum']['total_wall_seconds'] is not None:
        require(abs(totals['worker_replay_prepare_plus_account_wall_seconds_sum']-
                    totals['replay_diagnostic_wall_seconds_sum']['total_wall_seconds']-
                    totals['replay_outer_unattributed_wall_seconds_sum']) < 1e-4,
                'trend_timing_replay_total_partition_differs')
    if totals['verification_diagnostic_wall_seconds_sum']['total_wall_seconds'] is not None:
        require(abs(totals['worker_verification_wall_seconds_sum']-
                    totals['verification_diagnostic_wall_seconds_sum']['total_wall_seconds']-
                    totals['worker_stress_report_wall_seconds_sum']-
                    totals['verification_outer_unattributed_wall_seconds_sum']) < 1e-4,
                'trend_timing_verify_total_partition_differs')
    worker_pids = {row['compute_placement']['pid'] for row in ordered if row['compute_placement']}
    client_stages = {stage: client_attempt_walls(round_dir, stage) for stage in
                     ('submission', 'collect', 'numeric-review', 'publish', 'closeout',
                      'dispatch-preflight', 'service-wait')}

    def attempted_wall(stage):
        attempts = client_stages[stage].get(stage+'_attempts')
        if attempts:
            return attempts['active_machine_wall_seconds']
        return optional_wall(round_dir/f'{stage}-wall.json')

    publication = client_stages['publish'].get('publish_attempts')
    return {
        'schema': 'trend_signed_service_stage_timings_v1',
        'source': 'MySQL job, stage events and archived account evidence',
        'task_id': transport['task_id'], 'round_number': definition.get('round_number'),
        'definition_sha256': definition_sha, 'build_sha256': transport['build_sha256'],
        'installation_sha256': sha256(installation.read_bytes()).hexdigest(),
        'service_runs_sha256': sha256((round_dir/'service-runs.json').read_bytes()).hexdigest(),
        'transport_sha256': sha256((round_dir/'service-transport-v1.json').read_bytes()).hexdigest(),
        'single_worker': transport['concurrency'] == 1,
        'cohorts': cohorts, 'totals': totals,
        'separate_nonfinancial_wall': {
            **client_attempt_walls(round_dir, 'freeze'),
            'submission_entry': optional_json(round_dir/'submission-wall.json'),
            'continuous_client_result_fetch_wall_seconds': optional_wall(round_dir/'continuous-result-wall.json'),
            'continuous_client_verify_wall_seconds': optional_wall(round_dir/'continuous-verify-wall.json'),
            'other_client_verify_wall_seconds': None,
            'collect_wall_seconds': attempted_wall('collect'),
            'numeric_review_wall_seconds': attempted_wall('numeric-review'),
            'economic_publication_wall_seconds': (publication['active_machine_wall_seconds']
                if publication else optional_wall(round_dir/'publish-wall.json')),
            **({'publish_attempts': publication} if publication else {}),
            'closeout_wall_seconds': attempted_wall('closeout'),
            **{key: value for stage, entries in client_stages.items() if stage != 'publish'
               for key, value in entries.items() if key.endswith('_attempts') or
               (stage in ('dispatch-preflight', 'service-wait') and value is not None)},
        },
        'resource_observation': {
            'observed_at_utc': None, 'worker_pid': next(iter(worker_pids)) if len(worker_pids)==1 else None,
            'worker_pids': sorted(worker_pids), 'worker_working_set_snapshot_bytes': None,
            'worker_process_reported_peak_working_set_bytes_at_snapshot': None,
            'worker_process_started_utc': None,
            'declared_process_tree_limit_bytes': transport.get('process_tree_rss_bytes'),
            'declared_limit_is_not_observed_usage': True,
        },
        'limitations': [
            'Signed checkpoint durations describe successful computation, including a reused checkpoint after retry; earlier failed attempts remain separate events.',
            'A queued interval ends at its first observed stage start. Missing stage start or CPU remains unknown.',
            'Diagnostic substages include account writes or checks and may be absent in older releases; no unobserved substage is inferred.',
            'Queue waits overlap other jobs and are not additive to batch wall. Client, publication and closeout work is separate.',
            'Declared process-tree cap is not an observed memory peak; financial correctness is beyond this timing inspection.',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    location = parser.add_mutually_exclusive_group(required=True)
    location.add_argument('--round-dir', type=Path)
    location.add_argument('--task-id', help='Central trend research task ID')
    parser.add_argument('--installation', type=Path,
                        help='installed release installation.json; inferred from release-install.stdout.json when present')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.task_id is not None:
        require(re.fullmatch(r'research-[0-9a-f]{32}', args.task_id),
                'trend_timing_invalid_task_id')
        task_root = (CentralStore().archive_root / 'quant_research' / 'research' / args.task_id).resolve()
        transports = sorted(task_root.glob('*/service-transport-v1.json'))
        require(len(transports) == 1, 'trend_timing_task_round_directory_ambiguous_or_absent')
        round_dir = transports[0].parent.resolve(strict=True)
        require(round_dir.is_relative_to(task_root), 'trend_timing_task_round_directory_differs')
    else:
        round_dir = args.round_dir.resolve(strict=True)
        task_root = round_dir
    output = args.output.resolve()
    require(not output.is_relative_to(task_root), 'trend_timing_output_inside_frozen_round')
    report = build_report(round_dir, args.installation)
    require(args.task_id is None or report['task_id'] == args.task_id,
            'trend_timing_frozen_task_differs')
    raw = canonical_bytes(report)+b'\n'
    output.parent.mkdir(parents=True, exist_ok=True)
    publish_once(output, raw)
    require(output.read_bytes() == raw, 'trend_timing_output_readback_differs')
    print(json.dumps({'path': str(output), 'sha256': sha256(raw).hexdigest(),
                      'bytes': len(raw), 'totals': report['totals']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
