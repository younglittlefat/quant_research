"""Admit eight frozen trend cohorts and retain their service binding.

The operator supplies an installed release and an already frozen financial
definition/provider. Research session creation and mandate revision remain in
the central ledger; resume_trend_round owns dispatch and collection.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZipFile

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.provider_binding import reference
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import plan_filename, receipt_identity
from quant_research_backtest_service.trend_round import COHORTS, LIVE_DAILY_COST, execution_identity_fields, suite_roles


WORKSPACE = Path(__file__).resolve().parents[2]
COHORT_ORDER = ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))


def _retain(path, value):
    if path.exists():
        if read_json(path) != value:
            raise ValueError(f'Existing frozen evidence differs: {path}')
    else:
        write_json(path, value)
    return reference(path)


def _run(command, release):
    env = os.environ.copy()
    env['PYTHONPATH'] = str(release / 'src')
    subprocess.run([str(part) for part in command], cwd=WORKSPACE, env=env, check=True)


def _reference_runs(path):
    if path is None:
        return None
    runs = read_json(path)
    if not isinstance(runs, dict) or set(runs) != set(COHORT_ORDER) or not all(
            isinstance(run, str) and run for run in runs.values()):
        raise ValueError('Reference runs must map all eight cohorts to run IDs')
    return runs


def _suite_cost_policy(release, prefix, digest, requested, reference_runs):
    frozen = set()
    for cohort in COHORT_ORDER:
        trial = prefix + '-' + cohort.replace('_', '-')
        path = release / 'plans' / plan_filename(trial, digest)
        if path.is_file():
            execution = read_json(path)['execution']
            frozen.add(bool(execution_identity_fields(execution, 'normal')))
    if len(frozen) > 1:
        raise ValueError('The already frozen cohort plans use different execution costs')
    if frozen:
        use_live, = frozen
        if requested is not None and requested != use_live:
            raise ValueError('A different cost policy requires a new suite trial prefix')
    else:
        use_live = not reference_runs if requested is None else requested
    if use_live and reference_runs:
        raise ValueError('The live daily cost suite requires funded accounts at the new cost')
    return use_live


def _install(release, previous):
    old = read_json(previous / 'installation.json')
    if old['environment'] != 'engineering':
        raise ValueError('Reference release is not engineering')
    if not (release / 'installation.json').exists():
        profile = old.get('worker_environment', {})
        command = [sys.executable, '-B', WORKSPACE / 'ops/backtest_service/release.py', release,
                   '--state-root', Path(old['key_file']).parent, '--archive-root', old['archive_root'],
                   '--port', old['port'], '--store-prefix', old['store_prefix']]
        if 'PYTHONHASHSEED' in profile:
            command += ['--worker-hash-seed', profile['PYTHONHASHSEED']]
        threads = {value for key, value in profile.items() if key != 'PYTHONHASHSEED'}
        if len(threads) > 1:
            raise ValueError('Reference numeric thread settings differ')
        if threads:
            command += ['--worker-numeric-threads', threads.pop()]
        _run(command, previous)
    settings = read_json(release / 'installation.json')
    trust = ('environment', 'store_prefix', 'archive_root', 'port', 'worker_environment')
    if (receipt_identity(settings) != receipt_identity(old) or any(settings.get(key) != old.get(key) for key in trust) or
            settings['parent_commit'] != subprocess.check_output(
                ['git', 'rev-parse', 'HEAD'], cwd=WORKSPACE, text=True).strip()):
        raise ValueError('New release does not retain the prior protected service identity or source commit')
    return settings


def _freeze_provider(round_dir, previous_provider, release, runtime, definition_path):
    from quant_research_backtest_service.trend_round import computation_files
    from ops.backtest_service.publish_trend_round import _release_source_check

    files = computation_files()
    _release_source_check(release, files)
    old = read_json(previous_provider)
    names = set(old['dependency_modules']) | {
        name for name in files if name.startswith(('quant_research_signals.',
                                                    'quant_research_signal_runtime.'))}
    entry = 'quant_research_signal_runtime.trend_spiral'
    refs = {}
    for name in sorted(names | {entry}):
        relative = Path(*name.split('.')).with_suffix('.py')
        source = release / 'src' / relative
        dest = round_dir / 'provider' / relative
        if not source.is_file():
            raise ValueError(f'Installed provider source missing: {name}')
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copyfile(source, dest)
        if dest.read_bytes() != source.read_bytes():
            raise ValueError(f'Frozen provider source differs: {name}')
        refs[name] = reference(dest)
    provider = {**old, 'entrypoint': refs[entry],
                'dependency_modules': {name: refs[name] for name in sorted(names)},
                'dependencies': [refs[name] for name in sorted(refs)],
                'config': {**old['config'], 'runtime_ref': reference(runtime),
                           'definition_ref': reference(definition_path)},
                'reference_refs': [*old['reference_refs'], reference(definition_path),
                                   reference(round_dir / 'research-plan.md')]}
    _retain(round_dir / 'provider.json', provider)
    return provider, [Path(ref['path']) for ref in refs.values()]


def transport_manifest(task_id, settings, provider, plans, prior=None):
    """Build the exact signed_service_batch_v1 shape from admitted plan refs."""
    if set(plans) != set(COHORT_ORDER) or set(COHORT_ORDER) != set(COHORTS):
        raise ValueError('Trend cohort plan set differs')
    if prior is not None and (prior['schema'] != 'signed_service_batch_v1' or
            receipt_identity(prior) != receipt_identity(settings) or
            any(prior[key] != settings[key] for key in ('store_prefix', 'archive_root'))):
        raise ValueError('Reference transport uses another queue or signing authority')
    return dict(schema='signed_service_batch_v1', task_id=task_id, lane='trend_following',
                environment='engineering', build_sha256=settings['build_sha256'],
                **receipt_identity(settings),
                plan_refs=plans, base_provider_sha256=canonical_hash(provider),
                store_prefix=settings['store_prefix'], archive_root=settings['archive_root'],
                concurrency=1, process_tree_rss_bytes=(prior['process_tree_rss_bytes']
                                                       if prior else 8 << 30))


def _archive(ledger, paths):
    objects = [ledger.store.stage_object(path, file_hash(path)) for path in paths]
    ledger.store.register_objects(objects)
    sizes = {obj['sha256']: obj['byte_size'] for obj in objects}
    ledger.store.resolve_many(sizes, expected_sizes=sizes)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task-id', required=True)
    parser.add_argument('--round-dir', required=True, type=Path)
    parser.add_argument('--prior-release', required=True, type=Path)
    parser.add_argument('--release', required=True, type=Path)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--prior-provider', required=True, type=Path)
    parser.add_argument('--trial-prefix', required=True)
    parser.add_argument('--prior-transport', type=Path)
    parser.add_argument('--reference-release', type=Path)
    parser.add_argument('--reference-runs', type=Path)
    costs = parser.add_mutually_exclusive_group()
    costs.add_argument('--live-daily-cost', dest='live_daily_cost', action='store_true', default=None,
                       help='Use the validated 25/50 bps daily proxy')
    costs.add_argument('--legacy-daily-cost', dest='live_daily_cost', action='store_false',
                       help='Use the original fee and slippage contract')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if not re.fullmatch(r'research-[0-9a-f]{32}', args.task_id):
        parser.error('Expected a central research task ID')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*', args.trial_prefix):
        parser.error('Invalid trial prefix')
    if bool(args.reference_release) != bool(args.reference_runs):
        parser.error('Reference release and eight reference runs must be supplied together')
    round_dir = args.round_dir.resolve(strict=True)
    previous_release = args.prior_release.resolve(strict=True)
    release = args.release.resolve()
    runtime = args.runtime.resolve(strict=True)
    previous_provider = args.prior_provider.resolve(strict=True)
    definition_path = round_dir / 'definition-v1.json'
    definition = read_json(definition_path)
    old = read_json(previous_provider)
    if (definition['task_id'] != args.task_id or old['config']['role'] != 'family_mix' or
            not (round_dir / 'research-plan.md').is_file()):
        raise ValueError('Frozen task, research plan or prior Base provider differs')
    suite_roles(definition, definition['candidate_id'])
    prior = read_json(args.prior_transport) if args.prior_transport else None
    runs = _reference_runs(args.reference_runs)
    digest, runtime_digest = file_hash(definition_path), file_hash(runtime)
    use_live_cost = _suite_cost_policy(release, args.trial_prefix, digest, args.live_daily_cost, runs)
    if prior is not None:
        old_settings = read_json(previous_release / 'installation.json')
        if (prior['schema'] != 'signed_service_batch_v1' or
                receipt_identity(prior) != receipt_identity(old_settings) or
                any(prior[key] != old_settings[key] for key in ('store_prefix', 'archive_root'))):
            raise ValueError('Prior transport differs from its installed service identity')
    if not args.apply:
        print(json.dumps({'task_id': args.task_id, 'candidate': definition['candidate_id'],
                          'cohorts': COHORT_ORDER, 'release': str(release),
                          'cost_policy': LIVE_DAILY_COST if use_live_cost else None,
                          'stage': 'ready_to_admit'}))
        return 0
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    settings = _install(release, previous_release)
    provider, provider_sources = _freeze_provider(round_dir, previous_provider, release,
                                                  runtime, definition_path)
    _retain(round_dir / 'release-path.json', {'path': str(release),
            'build_sha256': settings['build_sha256'], 'parent_commit': settings['parent_commit']})
    if (provider['config']['definition_ref']['sha256'] != file_hash(definition_path) or
            provider['config']['runtime_ref']['sha256'] != file_hash(runtime)):
        raise ValueError('Frozen Base provider points to another runtime or definition')
    ledger = MySQLResearchLedger('trend_following', workspace=WORKSPACE)
    _archive(ledger, [*provider_sources, round_dir / 'provider.json',
                      round_dir / 'release-path.json'])
    plans = {}
    for cohort in COHORT_ORDER:
        trial = args.trial_prefix + '-' + cohort.replace('_', '-')
        command = [sys.executable, '-s', '-B', WORKSPACE / 'ops/backtest_service/admit.py',
                   release, 'trend-round', '--runtime', runtime, '--runtime-sha256', runtime_digest,
                   '--definition', definition_path, '--definition-sha256', digest,
                   '--task-id', args.task_id, '--candidate', definition['candidate_id'],
                   '--cohort', cohort, '--trial-id', trial]
        if runs:
            command += ['--reference-run', runs[cohort], '--reference-release', args.reference_release]
        if use_live_cost:
            command.append('--live-daily-cost')
        _run(command, release)
        plan_path = release / 'plans' / plan_filename(trial, digest)
        plan = read_json(plan_path)
        if (plan['task_id'] != args.task_id or plan['execution']['cohort'] != cohort or
                plan['build_sha256'] != settings['build_sha256']):
            raise ValueError(f'Admitted plan differs: {cohort}')
        plans[cohort] = reference(plan_path)
    transport = transport_manifest(args.task_id, settings, provider, plans, prior)
    transport_path = round_dir / 'service-transport-v1.json'
    _retain(transport_path, transport)
    destination = Path(settings['archive_root']).parent / 'releases' / (release.name + '-plans.zip')
    if not destination.exists():
        _run([sys.executable, '-s', '-B', WORKSPACE / 'ops/backtest_service/freeze_release.py',
              release, destination], release)
    with ZipFile(destination) as bundle:
        manifest = json.loads(bundle.read('release-manifest.json'))
        if manifest['build_sha256'] != settings['build_sha256']:
            raise ValueError('Release archive retains another build')
        for ref in plans.values():
            path = Path(ref['path'])
            if bundle.read('plans/' + path.name) != path.read_bytes():
                raise ValueError(f'Release archive plan differs: {path.name}')
        if manifest['plans'] < len(COHORT_ORDER):
            raise ValueError('Release archive does not retain the admitted cohort plans')
    _archive(ledger, [*(Path(ref['path']) for ref in plans.values()), transport_path, destination])
    print(json.dumps({'task_id': args.task_id, 'plans': plans,
                      'transport_ref': reference(transport_path),
                      'release_archive_ref': reference(destination)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
