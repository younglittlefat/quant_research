"""Read verified reserve batches and report original-contract economics and clocks.

Run from the repository with src on PYTHONPATH. The report records the
verified receipts, frozen plans, and CAS evidence for subsequent archive
or adoption by the operator.
"""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import pandas as pd

from ops.backtest_service.reserve_closeout import active_releases, frozen_cells, releases_root
from ops.backtest_service.retire_results import save_once
from ops.backtest_service.supersede import read_ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_replay import logical_account
from quant_research_backtest_service.historical_replay_cache import CHECKPOINT_SCHEMA
from quant_research_backtest_service.historical_replay_inventory import ANNUAL_WINDOWS, COHORTS, SELECTED_AER_GAPS
from quant_research_backtest_service.historical_reserve_original import FIELD, PREFIX
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, ServiceError, canonical_bytes, exact_fields, parse_json
from tools.review_t43_reconstruction import ref, verified_cells


def retained_batch(preferred, batch):
    selection = read_json(batch / 'batch-selection.json')
    require(selection['schema'] == 'qr-backtest-period-batch-v1', 'batch schema differs')
    root = releases_root()
    for release in [preferred, *(p for p in sorted(root.glob('reserves-*')) if p != preferred)]:
        metadata = release / 'installation.json'
        if release.resolve().parent != root or not metadata.is_file():
            continue
        settings = read_json(metadata)
        if settings['store_prefix'] != PREFIX or not all(settings[k] == selection[k] for k in (
                'environment', 'build_sha256', 'key_id')):
            continue
        registry = PlanRegistry([], plan_dir=release / 'plans')
        try:
            plans = [(row, registry.get(row['trial_id'], row['definition_sha256'], 'research'))
                     for row in selection['plans']]
        except ServiceError as exc:
            if exc.status != 404:
                raise
            continue
        if all(row['plan_sha256'] == canonical_hash(plan) for row, plan in plans):
            return release, settings, registry, plans
    raise ValueError(f'No retained reserves installation has the frozen batch plans: {batch}')


def plan_scope(plan, contract, cutoff):
    cohort = plan['execution']['cohort']
    require(FIELD in plan['execution'] and plan['runner'] == 'historical' and cohort in COHORTS,
            'batch cell is outside an exact original reserves contract')
    days = contract['delivery_contract']['sessions']
    windows = {**ANNUAL_WINDOWS, 'continuous': ('2020-01-02', cutoff), 'cash_start_2026': ('2026-01-05', cutoff)}
    require(days and days == sorted(set(days)) and (days[0], days[-1]) == windows[cohort]
            and contract['initial_cash'] > 0 and contract['lane'] == plan['lane'],
            'frozen trading calendar, initial capital or lane differs', trial=plan['trial_id'])
    return cohort, days, contract['initial_cash']


def checkpoint(path, settings, signed):
    value = read_json(path)
    payload = value['payload']
    claims = {key: signed[key] for key in ('environment', 'build_sha256', 'key_id', 'run_id', 'plan_sha256')}
    claims.update(schema=CHECKPOINT_SCHEMA, stage=path.stem, sha256=canonical_hash(payload))
    exact_fields(value, (*claims, 'payload', 'signature'), 'invalid_reserve_checkpoint')
    require(all(value[k] == v for k, v in claims.items()), 'reserve checkpoint belongs to another run')
    public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(settings['public_key_hex']))
    public_key.verify(bytes.fromhex(value['signature']), canonical_bytes(claims))
    return payload


def journal(batch, row):
    result = []
    for path in sorted((batch / row['plan_sha256']).glob('*.json')):
        event = read_json(path)
        require(all(event.get(key) == value for key, value in row.items()), 'journal event differs from frozen batch')
        result.append((path, event))
    require(len({e['run_id'] for _, e in result if e.get('run_id')}) <= 1, 'journal changes the idempotent run')
    return result


def clocks(store, settings, signed, observation, events, replay, audit):
    run = signed['run_id']
    jobs = MySQLJobs(store, settings['environment'])
    job = jobs.get(run)
    require(job and job['state'] == 'succeeded' and job['attestation'] == observation['envelope'] and job['exposed_at'],
            'verified batch outcome differs from the exposed service job')
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        cursor.execute(f'SELECT event_no,sha256,body FROM {jobs.event_table} '
                       'WHERE environment=%s AND run_id=%s ORDER BY event_no', (settings['environment'], run))
        timeline = []
        for sequence, sha, raw in cursor.fetchall():
            record = parse_json(raw)
            require(record['sequence'] == sequence and canonical_hash(record) == sha, 'service timing journal changed')
            timeline.append(record)
    first_verified = next(event for _, event in events if event['event'] == 'verified')
    created = datetime.fromisoformat(job['created_at'])
    return {'service_created_at': job['created_at'], 'service_exposed_at': job['exposed_at'],
            'service_created_to_first_verified_seconds': (datetime.fromisoformat(first_verified['observed_at']) - created).total_seconds(),
            'first_verified_at': first_verified['observed_at'], 'client_started_at': observation['client_started_at'],
            'client_invocation_seconds_including_readback': observation['client_seconds_including_readback'],
            'client_independent_readback_seconds': observation['independent_readback_seconds'],
            'replay_stage_seconds': replay['replay_seconds'], 'replay_reported_wall_seconds': replay['receipt']['wall_seconds'],
            'replay_cpu_seconds': replay['receipt'].get('cpu_seconds'), 'verification_stage_seconds': audit['verification_seconds'],
            'verification_reported_wall_seconds': audit['report']['wall_seconds'],
            'verification_cpu_seconds': audit['report'].get('cpu_seconds'),
            'sealing_stage_seconds': next((e['stage_seconds'] for e in timeline
                                           if e['state'] == 'succeeded' and e['stage_seconds'] is not None), None),
            'service_events': timeline}


def check_books(accounts, resolved, contract, cohort, days, cash):
    rows, unique = {}, {}
    required = set(contract['delivery_contract']['required_tables'])
    for (role, scenario), account in accounts.items():
        computation = account['computation_id']
        require(account['cohort'] == cohort, 'signed account cohort differs')
        members = {Path(r['path']).name: r for r in account['evidence']}
        manifest = read_json(resolved[members['manifest.json']['sha256']])
        proof, = [r for name, r in members.items() if name.startswith('verification-') and name.endswith('.json')]
        checked = read_json(resolved[proof['sha256']])
        files = manifest['tables']
        require(canonical_hash(manifest['identity']) == computation and manifest['identity']['initial_cash'] == cash
                and required <= files.keys() and manifest['audit']['status'] == 'passed'
                and checked['new_account_id'] == computation and checked['independent_audit']['status'] == 'passed'
                and checked['exact_table_comparison']['status'] == 'passed'
                and checked['exact_table_comparison']['tables'] == len(files)
                and all(members[t['file']]['sha256'] == t['sha256'] for t in files.values()),
                'signed account table, starting capital, or exact audit differs', role=role, scenario=scenario)
        if computation not in unique:
            nav = files['daily_equity']
            actual = pd.read_parquet(resolved[nav['sha256']], columns=['trade_date'])
            require(pd.to_datetime(actual['trade_date']).dt.strftime('%Y-%m-%d').tolist() == days,
                    'signed daily ledger calendar differs', computation=computation)
            unique[computation] = len(files)
        rows[role + '/' + scenario] = {'computation_id': computation, 'original_account_id': checked['original_account_id'],
                                        'audit_ref': proof, 'account_table_count': len(files)}
    return rows, unique


def review_cell(plan, signed, accounts, resolved, observation, events, store, settings, contract, cohort, days, cash):
    execution, evaluation = plan['execution'], signed['evaluation']
    require(signed['audit_version'] == 'historical_exact_native_v1' and observation['artifact'] == signed['artifact_ref']
            and observation['outcome_sha256'] == canonical_hash(evaluation)
            and evaluation['original_review_sha256'] == execution['economic_review_ref']['sha256']
            and evaluation.get('independent_signal_source_ref') == execution.get('independent_signal_source_ref'),
            'signed economic review does not bind the original cell')
    span = {'start': days[0], 'end': days[-1], 'sessions': len(days), 'initial_cash': cash}
    comparisons = evaluation['comparisons']
    require(comparisons.keys() == evaluation['cohorts'].keys()
            and all(v == span for v in evaluation['cohorts'].values()), 'signed comparison span differs from frozen books')
    pairs = {}
    terms = {row[0]: row[2:] for row in contract['account_jobs']}
    for name, metrics in comparisons.items():
        role, scenario = logical_account(name, contract)
        cost, delay, withdrawals = terms[name.removeprefix('base:')]
        require((role, scenario) in accounts, 'signed metric has no frozen role or scenario', pair=name)
        pairs[name] = {'kind': 'actual_base' if role.startswith('base:') else 'frozen_control', 'role': role,
                       'scenario': scenario, 'cost_multiplier': cost, 'execution_delay': delay, 'withdrawals': withdrawals,
                       'signed_metrics': metrics}
    require(any(p['kind'] == 'actual_base' and p['scenario'] == 'normal' for p in pairs.values()),
            'frozen signed evaluation lacks a normal same-cohort actual Base')
    roles, unique = check_books(accounts, resolved, contract, cohort, days, cash)
    run_dir = Path(settings['work_root']) / settings['environment'] / signed['run_id']
    replay, audit = [checkpoint(run_dir / name, settings, signed) for name in ('replay.json', 'verification.json')]
    receipt, audited = replay['receipt'], audit['report']
    # The worker applies process settings outside the child execution payload.
    child_execution = {key: value for key, value in execution.items() if key != 'process_environment'}
    bundle = read_json(resolved[signed['artifact_ref']['sha256']])['files']
    members = {name: {'sha256': entry['sha256'], 'bytes': entry['byte_size']} for name, entry in bundle.items()}
    require(audit['replay_sha256'] == canonical_hash(replay) and audited['evaluation'] == evaluation
            and audited['audit_version'] == signed['audit_version'] and audit['attested_at'] == signed['attested_at']
            and audit['files'] == members and receipt['execution_sha256'] == canonical_hash(child_execution)
            and Counter(r['account_id'] for r in receipt['accounts'].values()) == Counter(a['computation_id'] for a in accounts.values()),
            'operator checkpoint differs from the audited and issued economics')
    new, reused = receipt['new_accounts'], receipt['reused_verified_accounts']
    require(type(new) is int and type(reused) is int and min(new, reused) >= 0 and new + reused == len(unique)
            and (observation.get('new_accounts') is None or observation['new_accounts'] == new)
            and (observation.get('reused_verified_accounts') is None or observation['reused_verified_accounts'] == reused),
            'funded account work differs from signed role inventory')
    receipt_path = next(path for path, event in reversed(events) if event == observation)
    return {'window': span, 'calendar_sha256': canonical_hash(days), 'original_task': plan['task_id'],
            'original_plan': execution['plan_ref'], 'original_review': execution['economic_review_ref'],
            'independent_signal_source': execution.get('independent_signal_source_ref'),
            'run_id': signed['run_id'], 'trial_id': signed['trial_id'], 'plan_sha256': signed['plan_sha256'],
            'audit_version': signed['audit_version'], 'artifact': signed['artifact_ref'],
            'ordinary_verify_receipt': ref(receipt_path),
            'signed_stage_checkpoints': {name: ref(run_dir / (name + '.json')) for name in ('replay', 'verification')},
            'qualification': evaluation.get('qualification'), 'pairs': pairs, 'roles': roles,
            'work': {'role_accounts': len(roles), 'distinct_accounts': len(unique), 'new_accounts': new,
                     'reused_accounts': reused, 'logical_aliases': len(roles) - len(unique),
                     'distinct_account_tables_checked': sum(unique.values()), 'archive_members_checked': len(audit['files'])},
            'timing': clocks(store, settings, signed, observation, events, replay, audit)}


def collect(batches, preferred, items, cutoff, frozen, allow_partial):
    production = CentralStore()
    results = {}
    for batch in batches:
        release, settings, registry, plans = retained_batch(preferred, batch)
        engineering = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
        ready = {}
        for row, plan in plans:
            trial = plan['trial_id']
            item = plan['execution'].get('item') or trial.rsplit(':', 1)[-1]
            if items and item not in items:
                continue
            contract = read_ref(production, plan['execution']['plan_ref'])
            cohort, days, cash = plan_scope(plan, contract, cutoff)
            if frozen is not None:
                definition = frozen.get(item) or {}
                source = [p for p in definition.get('plans', []) if p['trial'] == trial]
                require(len(source) == 1 and definition['definition'] == plan['definition_sha256']
                        and (source[0]['lane'], source[0]['task'], source[0]['cohort'], source[0]['capital'],
                             source[0]['start'], source[0]['end'], source[0]['sessions'], source[0]['roles'], source[0]['sha']) ==
                        (plan['lane'], plan['task_id'], cohort, cash, days[0], days[-1], len(days), len(plan['accounts']),
                         plan['execution'][FIELD]['sha256']), 'batch trial differs from the pinned reserve freeze', trial=trial)
            key = (plan['lane'], item, plan['definition_sha256'], cash)
            result = results.setdefault(key, {'cohorts': {}, 'batch_cells': {}, 'calendars': {}})
            require(result['calendars'].setdefault(cohort, days) == days,
                    'batch selections disagree on the same original cohort calendar', trial=trial)
            events = journal(batch, row)
            last = events[-1][1] if events else {}
            result['batch_cells'].setdefault(cohort, []).append({'trial_id': trial, 'batch': str(batch),
                'observation': last.get('event', 'unsubmitted'), 'service_state': last.get('state'),
                'failure': last.get('failure'), 'failure_phase': last.get('phase'), 'run_id': last.get('run_id'),
                'journal': [ref(path) for path, _ in events]})
            if any(event['event'] == 'verified' for _, event in events):
                ready[trial] = key, cohort, days, cash, contract, events
        for plan, signed, accounts, resolved, observation, evidence in verified_cells(
                registry, settings, batch, engineering, include=lambda plan: plan['trial_id'] in ready):
            key, cohort, days, cash, contract, events = ready[plan['trial_id']]
            collected = results[key]['cohorts']
            if cohort in collected:
                require(collected[cohort]['run_id'] == signed['run_id'] and collected[cohort]['artifact'] == signed['artifact_ref'],
                        'same scoped cohort has distinct signed runs', item=key[1], cohort=cohort)
                continue
            result = review_cell(plan, signed, accounts, resolved, observation, events, engineering, settings,
                                 contract, cohort, days, cash)
            result['release'] = str(release)
            result['environment'] = settings['environment']
            result['build_sha256'] = signed['build_sha256']
            result['archive_refs'] = list(evidence.values())
            collected[cohort] = result
    require(results and (not items or items <= {key[1] for key in results}), 'requested item has no frozen batch selection')
    reports = []
    for (lane, item, definition, cash), data in sorted(results.items()):
        present, batches = data['cohorts'], data['batch_cells']
        calendars = data.pop('calendars')
        if continuous := calendars.get('continuous'):
            for cohort, days in calendars.items():
                if cohort != 'continuous':
                    require([d for d in continuous if d[:4] == cohort[-4:]] == days,
                            'original cash-start and continuous session lists differ', item=item, cohort=cohort)
        missing = {}
        frozen_original = {p['cohort']: p for p in (frozen or {}).get(item, {}).get('plans', [])
                           if p['end'] <= cutoff and p['capital'] == cash}
        for cohort in COHORTS:
            if cohort in present:
                continue
            original = frozen_original.get(cohort)
            reason = SELECTED_AER_GAPS.get(item, {}).get(cohort)
            if reason is None:
                if cohort in batches:
                    reason = 'no_verified_outcome_in_supplied_batch'
                elif original:
                    reason = 'already_adopted_at_freeze_outside_supplied_batches' if original['active'] else 'original_frozen_cell_outside_supplied_batches'
                else:
                    reason = 'absent_from_supplied_freeze' if frozen is not None else 'not_selected_in_supplied_batches'
            missing[cohort] = {'reason': reason, 'frozen_trial': original['trial'] if original else None}
        require(allow_partial or not missing, 'strict review needs all eight verified original cohorts', item=item, missing=missing)
        reports.append({'lane': lane, 'item': item, 'definition_sha256': definition, 'initial_cash_cny': cash,
                        'contract': 'original_exact', 'cutoff': cutoff, 'verified_cohorts': len(present),
                        'expected_cohorts': list(COHORTS), 'missing_cohorts': missing, **data})
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--batch', type=Path, action='append', required=True)
    parser.add_argument('--item', action='append')
    parser.add_argument('--release', type=Path)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--freeze-sha256')
    parser.add_argument('--allow-partial', action='store_true')
    args = parser.parse_args()
    freeze = None
    require(bool(args.freeze) == bool(args.freeze_sha256), 'freeze path and digest must be supplied together')
    if args.freeze:
        freeze = frozen_cells(args.freeze.resolve(strict=True), args.freeze_sha256)[0]['covered']
    release = args.release.resolve(strict=True) if args.release else active_releases()['active-release-reserves']
    reports = collect([p.resolve(strict=True) for p in args.batch], release, set(args.item or ()), '2026-09-30',
                      freeze, args.allow_partial)
    result = {'schema': 'qr-reserve-signed-economic-timing-review-v1', 'historical_exposure': 'previously_exposed',
              'evidence_scope': 'engineering_readback', 'strategies': reports}
    if args.freeze:
        result['freeze'] = ref(args.freeze)
    path = args.output.absolute()
    save_once(path, canonical_bytes(result) + b'\n')
    for row in reports:
        print(f"{row['lane']} {row['item']} {row['verified_cohorts']}/{len(COHORTS)} {path}")


if __name__ == '__main__':
    main()
