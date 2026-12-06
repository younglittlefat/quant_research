"""Replay the current signed dividend studies with their existing trading terms."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
from time import sleep
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.jobs import ACTIVE, MySQLJobs
from quant_research_backtest_service.protocol import (
    PlanRegistry, canonical_bytes, parse_json, plan_filename, receipt_authority, require, verify_attestation_manifest,
)

from .admit import publish
from .collect_live_execution_cost import commit_reports, retry_database
from .compare_trend_execution_cost import issued_round
from .trend_execution_cost_batch import archive_json, registered_archive, verified_comparison_digest


LANE = 'a_share_dividend_income'
RUNNERS = {'dividend_search': 'dividend_search_account_v1', 'dividend_first_round': 'dividend_mixed_history_v1',
           'dividend_core_satellite': 'dividend_core_satellite_v1'}


def read_ref(ref, archive):
    path = Path(ref['path'])
    if not path.is_file():
        path = archive.resolve(ref['sha256'])
    require(file_hash(path) == ref['sha256'] and path.stat().st_size == ref['bytes'], 'dividend_delivery_bytes_differ')
    return read_json(path)


def inventory(central, source):
    tasks = [task for task in read_json(source)['tasks'] if task['lane'] == LANE]
    cohorts = {}
    for task in tasks:
        for row in task['registered_results']:
            for publication in row['public_references']:
                ref = publication['result_ref']
                result = read_ref(ref, central)
                if result['schema'] == 'first_round_signed_historical_delivery_v1':
                    key = ('dividend_first_round', result['trial_id'], result['run_id'])
                    binding = {'envelope': result['envelope'], 'release_sha256': result['release_zip_sha256'],
                               'storage': result['engineering_storage'], 'artifact': result['artifact_ref']['sha256']}
                else:
                    require(result['schema'] == 'dividend_search_signed_historical_candidate_v1',
                            'unknown_dividend_current_result')
                    key = ('dividend_search', result['service_trial_id'], result['service_run_id'])
                    binding = {'envelope': result['signed_envelope'], 'release_sha256': result['operator_release_sha256'],
                               'storage': {'prefix': result['engineering_prefix'], 'archive_root': result['engineering_archive']},
                               'artifact': result['ledger_evidence']['sha256']}
                head = cohorts.setdefault(key, {'binding': binding, 'central_refs': {}})
                require(head['binding'] == binding, 'dividend_current_artifact_ambiguous')
                head['central_refs'][row['comparison_id']] = ref
    return {key: value for key, value in sorted(cohorts.items())}


def baseline(row, central):
    binding = row['binding']
    old = CentralStore(**binding['storage'])
    envelope = read_ref(binding['envelope'], central)
    claims = envelope['manifest']
    filename = 'plans/' + plan_filename(row['trial'], claims['definition_sha256'])
    with ZipFile(old.resolve(binding['release_sha256'])) as archive:
        release = parse_json(archive.read('release-manifest.json'))
        plan = parse_json(archive.read(filename))
    PlanRegistry([plan])
    require(plan['runner'] == row['runner'] and plan['lane'] == LANE and plan['trial_id'] == row['trial']
            and plan['build_sha256'] == release['build_sha256'] and release['environment'] == 'engineering',
            'dividend_replay_plan_scope_differs')
    manifest = verify_attestation_manifest(envelope, receipt_authority(release, old),
        environment='engineering', trial_id=plan['trial_id'], task_id=plan['task_id'], lane=plan['lane'],
        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
        expected_accounts=plan['accounts'], build_sha256=release['build_sha256'], run_id=row['old_run'],
        plan_sha256=canonical_hash(plan), audit_version=RUNNERS[row['runner']])
    require(manifest['artifact_ref']['sha256'] == binding['artifact'], 'dividend_current_artifact_differs')
    return plan, manifest, old


def core_inventory(index, old, release_sha):
    issued = read_json(index)
    study = issued['study_id']
    require(issued['verified_runs'] == len(issued['runs']) and old.resolve(release_sha).is_file(),
            'dividend_core_study_inventory_differs')
    result = {}
    for run in issued['runs']:
        path = index.parent / (run['item'] + '.result.json')
        envelope = {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}
        key = 'dividend_core_satellite', f"{study}:{run['item']}", run['run_id']
        result[key] = {'binding': {'envelope': envelope, 'release_sha256': release_sha,
                                 'storage': {'prefix': old.prefix, 'archive_root': str(old.archive_root)},
                                 'artifact': run['artifact']['sha256']}, 'central_refs': {}}
    return result


def freeze(release, output, source, archive_prefix=None, archive_root=None, release_sha=None):
    settings, archive = registered_archive(release)
    central = CentralStore()
    copied = set()
    rows = []
    if archive_prefix is None:
        deliveries = inventory(central, source)
    else:
        deliveries = core_inventory(source, CentralStore(prefix=archive_prefix, archive_root=archive_root), release_sha)
    for (runner, trial, run), delivery in deliveries.items():
        row = {'runner': runner, 'trial': trial, 'old_run': run, **delivery}
        plan, manifest, old = baseline(row, central)
        execution = plan['execution']
        digests = {ref['sha256'] for ref in execution.get('sources', {}).values()}
        if 'input_zip_sha256' in execution:
            digests.add(execution['input_zip_sha256'])
        for name in ('definition_ref', 'freeze_ref'):
            if name in execution:
                digests.add(execution[name]['sha256'])
        archive.register_objects([archive.stage_object(old.resolve(digest), digest) for digest in digests - copied])
        copied.update(digests)
        current = {**plan, 'build_sha256': settings['build_sha256']}
        PlanRegistry([current])
        publish(release / 'plans', plan_filename(trial, plan['definition_sha256']), canonical_bytes(current))
        rows.append({**row, 'definition_sha256': plan['definition_sha256'], 'old_plan_sha256': manifest['plan_sha256'],
                     'new_plan_sha256': canonical_hash(current), 'logical_accounts': len(plan['accounts']),
                     'idempotency_key': 'lc-dividend-' + manifest['run_id']})
        print(trial, len(plan['accounts']), 'admitted', flush=True)
    payload = {'schema': 'dividend_same_cost_inventory_v1', 'source_sha256': file_hash(source),
               'build_sha256': settings['build_sha256'], 'units': rows}
    digest = archive_json(archive, output, payload)
    print(len(rows), sum(row['logical_accounts'] for row in rows), digest, flush=True)


def submit(release, settings, archive, rows):
    env = {**os.environ, 'QR_BACKTEST_RELEASE_NAME': release.name,
           'QR_BACKTEST_EXPECT_SUBMIT_BUILD': settings['build_sha256']}
    env.pop('QR_BACKTEST_INSTANCE', None)
    pending = MySQLJobs(archive, settings['environment']).find_submissions('research',
                                                                          [row['idempotency_key'] for row in rows])
    for row in rows:
        key = row['idempotency_key']
        if key in pending:
            job = pending[key]
            require(job['trial_id'] == row['trial'] and job['plan_sha256'] == row['new_plan_sha256'],
                    'dividend_existing_submission_differs')
        else:
            raw = subprocess.check_output(['powershell.exe', '-NoProfile', '-File', 'ops/backtest_service/client.ps1',
                'submit', '--trial-id', row['trial'], '--definition-sha256', row['definition_sha256'],
                '--idempotency-key', key], env=env, encoding='utf8')
            job = json.loads(raw)
        print(row['trial'], job['run_id'], job['state'], flush=True)


def ledger_comparison(old, old_archive, current, new_files):
    previous = parse_json(old_archive.resolve(old['artifact_ref']['sha256']).read_bytes())['files']
    refs = {ref['path']: ref for account in old['accounts'] for ref in account['evidence']}
    files = {ref['path']: ref for account in current['accounts'] for ref in account['evidence']}
    require(refs.keys() == files.keys() and all(
            (previous[name]['sha256'], previous[name]['byte_size']) == (ref['sha256'], ref['bytes'])
            for name, ref in refs.items()),
            'dividend_ledger_inventory_differs')
    sizes = {ref['sha256']: ref['bytes'] for ref in refs.values()}
    paths = old_archive.resolve_many(sizes, expected_sizes=sizes, io_workers=4)
    rewritten = 0
    for name, before in refs.items():
        if before['sha256'] == files[name]['sha256']:
            continue
        original = paths[before['sha256']]
        require(name.endswith('.parquet'), 'dividend_non_table_evidence_differs')
        pd.testing.assert_frame_equal(pd.read_parquet(original), pd.read_parquet(new_files[name]), check_exact=True)
        rewritten += 1
    return {'files': len(refs), 'table_serializations_mapped': rewritten}


def compare(row, release, run, central):
    plan, old, old_archive = baseline(row, central)
    fresh_plan, fresh, files = issued_round(release, run, runner=row['runner'])
    require({**plan, 'build_sha256': fresh_plan['build_sha256']} == fresh_plan
            and fresh['plan_sha256'] == row['new_plan_sha256'] and old['plan_sha256'] == row['old_plan_sha256']
            and old['audit_version'] == fresh['audit_version']
            and old['evaluation']['accounts'] == fresh['evaluation']['accounts'], 'dividend_replay_metrics_differ')
    proof = ledger_comparison(old, old_archive, fresh, files)
    return {'schema': 'dividend_same_cost_comparison_v1', 'trial': row['trial'], 'accounts': row['logical_accounts'],
            **proof, 'central_refs': row['central_refs'], 'ordinary': [account for account in fresh['evaluation']['accounts']
                if account['scenario'] == 'normal'],
            **{label: {key: manifest[key] for key in ('run_id', 'build_sha256', 'artifact_ref')}
               for label, manifest in (('before', old), ('after', fresh))}}


def proof_path(folder, trial):
    return folder / (trial.replace(':', '--') + '-comparison.json')


def read_or_compare(release, archive, row, job, path):
    digest = verified_comparison_digest(archive, path, row['old_run'], job['run_id'])
    if digest is None:
        digest = archive_json(archive, path, compare(row, release, job['run_id'], CentralStore()))
    print(row['trial'], job['run_id'], 'verified', digest, flush=True)


def render(rows, checked, folder):
    path = Path('reports/live-execution-cost-20261204/dividend-original-cost.md').resolve()
    verified = sum(status == 'verified' for status in checked.values())
    lines = ['# 股息研究的原成本复跑', '',
             f'已完成 {verified} / {len(rows)} 个作业的验签和逐表对账。普通连续账户的收益和回撤列于下表。'
             '各年度、压力、对照及缺数账户详见签名对账。', '',
             '| 策略 | 原、新共同累计净收益 | 原、新共同最大回撤 | 回执 |', '| --- | ---: | ---: | --- |']
    for row in rows:
        trial = row['trial']
        if checked.get(trial) != 'verified':
            continue
        evidence = proof_path(folder, trial)
        proof = read_json(evidence)
        marker = proof['after']['artifact_ref']['sha256'][:12]
        for account in proof['ordinary']:
            role = account['role']
            if role == 'candidate':
                role = trial.rsplit(':', 1)[-1]
            if account['cohort'] != 'continuous' or not role.startswith(('DIV', 'DCS', 'DS')):
                continue
            metrics = account.get('metrics', account)
            available = account.get('status') != 'unavailable'
            gain = f"{metrics['total_return']:+.4%}" if available else '受限'
            drawdown = f"{abs(metrics['max_drawdown']):.4%}" if available else '受限'
            lines.append(f"| {role} | {gain} | {drawdown} | [{marker}](<{evidence.as_posix()}>) |")
    failed = [trial for trial, status in checked.items() if status != 'verified']
    if failed:
        lines.extend(['', '以下作业待核对失败原因。', '', *(f'- `{trial}`' for trial in failed)])
    body = ('\n'.join(lines) + '\n').encode('utf8')
    if not path.exists() or body != path.read_bytes():
        path.write_bytes(body)
        commit_reports([path], Path.cwd().resolve())


def collect(release, archive, rows, folder, watch):
    jobs = MySQLJobs(archive, 'engineering')
    keys = [row['idempotency_key'] for row in rows]
    checked = {}
    while True:
        offered = retry_database(jobs.find_submissions, 'research', keys)
        for row in rows:
            trial = row['trial']
            job = offered.get(row['idempotency_key'])
            if trial in checked or job is None or job['state'] in ACTIVE:
                continue
            if job['state'] != 'succeeded':
                print(trial, job['run_id'], job['state'], job['failure'], flush=True)
                checked[trial] = job['state']
                continue
            try:
                retry_database(read_or_compare, release, archive, row, job, proof_path(folder, trial))
                checked[trial] = 'verified'
            except (ValueError, AssertionError) as exc:
                print(trial, job['run_id'], 'comparison_failed', str(exc), flush=True)
                checked[trial] = 'comparison_failed'
        print('dividend collection', dict(Counter(checked.values())), len(rows), flush=True)
        if watch:
            render(rows, checked, folder)
        if not watch or len(checked) == len(rows):
            return
        sleep(30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'submit', 'collect'))
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--central-inventory', type=Path)
    parser.add_argument('--core-index', type=Path)
    parser.add_argument('--core-archive-prefix')
    parser.add_argument('--core-archive-root', type=Path)
    parser.add_argument('--core-release-sha256')
    parser.add_argument('--extra-inventory', type=Path)
    parser.add_argument('--watch', action='store_true')
    args = parser.parse_args()
    release, output = args.release.resolve(strict=True), args.inventory.resolve()
    settings, archive = registered_archive(release)
    require(output.is_relative_to(archive.archive_root.resolve()), 'dividend_inventory_outside_engineering')
    if args.action == 'freeze':
        if args.central_inventory is not None and args.core_index is None:
            retry_database(freeze, release, output, args.central_inventory.resolve(strict=True))
        elif args.central_inventory is None and all((args.core_index, args.core_archive_prefix,
                                                     args.core_archive_root, args.core_release_sha256)):
            retry_database(freeze, release, output, args.core_index.resolve(strict=True),
                           args.core_archive_prefix, args.core_archive_root, args.core_release_sha256)
        else:
            parser.error('freeze requires a central inventory or a signed core study index and its archive')
        return
    rows = []
    for path in [output, *([args.extra_inventory] if args.extra_inventory else [])]:
        digest = file_hash(path)
        archive.resolve_many([digest], expected_sizes={digest: path.stat().st_size})
        frozen = read_json(path)
        require(frozen['build_sha256'] == settings['build_sha256'], 'dividend_replay_inventory_build_differs')
        rows.extend(frozen['units'])
    if args.action == 'submit':
        retry_database(submit, release, settings, archive, rows)
    else:
        collect(release, archive, rows, output.parent, args.watch)


if __name__ == '__main__':
    main()
