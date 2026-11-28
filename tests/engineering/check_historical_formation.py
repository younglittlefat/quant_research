"""Re-form historical signals from frozen provider inputs, with no funded replay."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from time import perf_counter, process_time


SCRIPT = Path(__file__).resolve()
REPO = SCRIPT.parents[2]
RUNS = {
    'FIRE80-01': ('research-fire-dividend-decomposition-20261118', 'fire_provider'),
    'AER255-01': ('research-aer-core-offense-20261118', 'aer_provider'),
}
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verified_bytes(ref, workspace=REPO):
    path = workspace / ref['path']
    body = path.read_bytes()
    check(len(body) == ref.get('bytes', len(body)) and sha256(body).hexdigest() == ref['sha256'],
          f'frozen evidence differs: {path}')
    return body


def write(path, result):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        stream.write('\n')


def restore(release, destination):
    """Recover exact execution bytes, including the frozen checkout line endings."""
    from quant_research_signal_runtime.release import _committed_files

    files = release['files']
    committed = _committed_files(REPO, release['commit'], list(files))
    for name, metadata in files.items():
        path = destination / name
        check(path.resolve().is_relative_to(destination), 'source release path leaves engineering source')
        blob, raw = committed[name]
        check(blob == metadata['git_blob'], f'old release Git blob differs: {name}')
        ascii_lines = raw.replace(b'\r\n', b'\n')
        for candidate in (raw, ascii_lines, ascii_lines.replace(b'\n', b'\r\n')):
            if len(candidate) == metadata['bytes'] and sha256(candidate).hexdigest() == metadata['sha256']:
                break
        else:
            raise ValueError(f'Git bytes cannot recover the frozen source: {name}')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as f:
            f.write(candidate)
    # The runtime scanner validates the inventory of all quant_research
    # modules, including administrative files outside the executable closure.
    complete = subprocess.check_output(['git', '-C', str(REPO), 'archive', '--format=tar', release['commit'],
                                        'src/quant_research'], creationflags=NO_WINDOW)
    with tarfile.open(fileobj=BytesIO(complete), mode='r:') as archive:
        for entry in archive:
            if not entry.isfile() or entry.name in files:
                continue
            path = destination / entry.name
            check(path.resolve().is_relative_to(destination), 'runtime archive path leaves engineering source')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as f:
                f.write(archive.extractfile(entry).read())


def frames(expected, frame, name):
    import pandas as pd

    report = {'rows': len(frame), 'columns': list(frame.columns), 'dtypes': [str(dtype) for dtype in frame.dtypes]}
    try:
        pd.testing.assert_frame_equal(frame, expected, check_exact=True, check_index_type=True, check_column_type=True)
    except AssertionError as difference:
        return {**report, 'exact': False, 'first_difference': str(difference)[:1250], 'table': name}
    return {**report, 'exact': True}


def original_tables(account, targets, details, *, fire):
    import pandas as pd
    from quant_research.runner import frame_identity

    ref = account['manifest_ref']
    manifest = json.loads(verified_bytes(ref))
    identity = manifest['identity']
    path = Path(ref['path']).parent
    table_results = {}
    for name, output in [('frozen_targets', targets if fire else targets.rename_axis('formation_date').reset_index()),
                         ('formation_receipt', details['receipt'])]:
        desc = manifest['tables'][name]
        check(Path(desc['file']).name == desc['file'], 'original table path leaves its account')
        expected = pd.read_parquet(BytesIO(verified_bytes({**desc, 'path': str(path / desc['file'])})))
        table_results[name] = {**frames(expected, output, name), 'original_sha256': desc['sha256']}
    identities = (frame_identity(targets), frame_identity(details['receipt']))
    return {**table_results, 'original_account_id': account['account_id'], 'original_manifest_ref': ref,
            'generated_targets_identity': identities[0], 'generated_receipt_identity': identities[1],
            'exact_decision_dates': [str(day) for day in details['decisions']] == identity['decision_dates'],
            'exact_formation_identities': identities == (identity['targets'], identity['formation_receipt'])}


def check_runtime(packet):
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research_signal_runtime import adapter

    source = Path(os.environ['PYTHONPATH']).resolve()
    check(Path(adapter.__file__).resolve().is_relative_to(source),
          'formation imported a different runtime')
    observed_environment = environment_identity()
    check(packet['environment'] == observed_environment, f'original interpreter/process environment differs: {observed_environment}')
    observed_runtime = runtime_identity()
    check(packet['runtime'] == observed_runtime, 'frozen financial runtime differs: ' + str(
        sorted(key for key in set(packet['runtime']) | set(observed_runtime)
               if packet['runtime'].get(key) != observed_runtime.get(key))))
    return source


def compute(packet, provider, module, row):
    from importlib import import_module
    from importlib.util import find_spec
    from quant_research_signal_runtime import adapter

    source = check_runtime(packet)
    src = import_module('quant_research_signal_runtime.' + module)
    check(sha256(Path(src.__file__).read_bytes()).hexdigest() == provider['entrypoint']['sha256'],
          'loaded signal provider differs from frozen entrypoint')
    frozen = packet['cohorts'][row['cohort']]
    check(frozen['window'] == {'start': row['start'], 'end': row['end']}, 'cohort calendar mismatch')
    fire = module == 'fire_provider'
    definition = frozen['roles']['candidate']
    for name, digest in definition['code_files'].items():
        module_info = find_spec(name)
        check(module_info is not None and module_info.origin is not None, f'frozen signal module missing: {name}')
        actual = Path(module_info.origin).resolve()
        check(actual.is_relative_to(source) and sha256(actual.read_bytes()).hexdigest() == digest,
              f'signal module leaves frozen code closure: {name}')
        import_module(name)
    spec = src.specification(definition)
    view = adapter.read_inputs(frozen['references'], frozen['formats'], frozen['limitations'])
    bundle = adapter.build_signal_once(spec, view)
    output_role = frozen['signal_roles']['candidate'] if fire else spec.roles[0]
    targets, details = adapter.legacy_output(bundle, output_role)
    # The comparison bytes become visible only after computation returns.
    candidates = [account for account in row['account_inventory'] if account['target'] == 'candidate'
                  and account['name'] == 'candidate:normal']
    check(len(candidates) == 1, 'candidate exact oracle is ambiguous')
    return original_tables(candidates[0], targets, details, fire=fire)


def regenerate_base(packet, module, row, destination, policy_source):
    import pandas as pd

    check_runtime(packet)
    workspace = Path(row['execution']['workspace'])
    cohort = row['cohort']
    frozen = packet['cohorts'][cohort]
    account = next(x for x in row['account_inventory'] if x['name'] == 'base:candidate:normal')
    if module == 'fire_provider':
        from quant_research_signal_runtime import fire_deployed
        from quant_research_signals import fire, fire_deployed as native

        config = frozen['deployed_base']
        check(config['code_files'] == {module.__name__: sha256(Path(module.__file__).read_bytes()).hexdigest()
                                       for module in (fire_deployed, native)}, 'FIRE raw Base code differs')
        raw, _ = fire_deployed.generate(config['source_ref'], end=config['end'], workspace=workspace)
        formation_receipt = raw.groupby('formation_date', as_index=False).agg(
            source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
        calendar = json.loads(verified_bytes(frozen['references']['calendar'], workspace))
        targets = fire.crop_daily_carry_frame(raw, calendar, **frozen['window'])
        receipt = targets.groupby('formation_date', as_index=False).agg(
            source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
        receipt['economic_policy'] = 'deployed_daily_carry'
        raw_checks = {key: frames(pd.read_parquet(BytesIO(verified_bytes(config[key + '_ref'], workspace))), frame, key)
                      for key, frame in [('targets', raw), ('receipt', formation_receipt)]}
        details = {'decisions': pd.DatetimeIndex(receipt.formation_date), 'receipt': receipt}
        return {'source_ref': config['source_ref'], 'raw_stream': raw_checks,
                'account_formation': original_tables(account, targets, details, fire=True)}

    from quant_research_signal_runtime import aer_deployed

    config = frozen['base_config']
    native = json.loads(verified_bytes(config['native_base_ref'], workspace))
    check(native['mode'] == 'c889_deployed_base_only' and native['code_files'] == aer_deployed._native_code_hashes(),
          'AER raw Base mode or code differs')
    policy = c889_policy(native, workspace, policy_source)
    sessions = aer_deployed._c889_sessions(native['calendar_ref'], row['end'], workspace)
    generated = aer_deployed.generate_c889_base_stream(native['source_ref'], sessions, destination / 'raw-prefixes',
        policy_ref=policy, calendar_ref=native['calendar_ref'], cohort='continuous', workspace=workspace)
    actual = verified_bytes(generated['decisions_ref']).splitlines(keepends=True)
    expected = verified_bytes(native['decisions_ref'], workspace).splitlines(keepends=True)[:len(sessions)]
    paths = {key: generated[key] for key in ('decisions_ref', 'batch_result_ref')}
    targets, receipt = aer_deployed.load_c889_base_prefixes(**paths, policy_ref=policy,
        calendar_ref=native['calendar_ref'], cohort='continuous', workspace=workspace)
    targets = targets.loc[row['start']:row['end']].reindex(columns=config['execution_codes'], fill_value=0.).rename_axis(None)
    receipt = receipt.loc[receipt.formation_date.isin(targets.index)].reset_index(drop=True)
    return {'source_ref': native['source_ref'], 'original_policy_ref': native['c889_policy_ref'], 'policy_read_from': policy,
            'raw_stream': {'decisions': {'exact': actual == expected,
            'rows': len(actual), 'no_new_instruction': sum(json.loads(line)['decision'] is None for line in actual),
            'generated_ref': generated['decisions_ref'], 'original_ref': native['decisions_ref']}},
            'account_formation': original_tables(account, targets, {'decisions': targets.index, 'receipt': receipt}, fire=False)}


def cases(inventory, run, item, cohorts):
    rows = {row['cohort']: row for row in json.loads((inventory / (run + '.json')).read_bytes())['rows']
            if row['item_id'] == item and row['state'] == 'descriptor_ready'}
    for cohort in cohorts:
        row = rows[cohort]
        workspace = Path(row['execution']['workspace'])
        request = json.loads(verified_bytes(row['execution']['request_ref'], workspace))
        provider = request['providers']['candidate']
        ref = provider['config']['packet_ref']
        check(provider['config']['cohort'] == cohort and provider['config']['role'] == 'candidate',
              'candidate provider does not bind its original cohort')
        yield row, provider, ref, json.loads(verified_bytes(ref, workspace))


def c889_policy(native, workspace, source_override):
    reference = native['c889_policy_ref']
    if source_override is not None:
        reference = {**reference, 'path': str(source_override.resolve(strict=True))}
    verified_bytes(reference, workspace)
    return reference


def raw_source(frozen, module, workspace, policy_source):
    if module == 'fire_provider':
        ref = frozen['deployed_base']['source_ref']
    else:
        native_ref = frozen['base_config']['native_base_ref']
        native = json.loads(verified_bytes(native_ref, workspace))
        ref = native['source_ref']
        verified_bytes(native['calendar_ref'], workspace)
        c889_policy(native, workspace, policy_source)
    manifest = json.loads(verified_bytes(ref, workspace))
    tables = {name: item['ref'] for name, item in manifest['tables'].items()}
    for item in tables.values():
        path = workspace / item['path']
        check(path.stat().st_size == item['bytes'], f'raw Base source size differs: {path}')
    return {'source_ref': ref, 'source_tables': tables, 'source_visibility': manifest['visibility']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('item', choices=RUNS)
    parser.add_argument('cohort', help='Cohort or comma-separated cohorts in serial order')
    parser.add_argument('output', type=Path)
    parser.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--reuse-source', type=Path)
    parser.add_argument('--base-only', action='store_true', help='Explicit raw deployed Base regeneration for one cohort')
    parser.add_argument('--policy-source', type=Path, help='Hash-identical recovery of the original AER C889 policy file')
    arguments = parser.parse_args()
    run, module = RUNS[arguments.item]
    cohorts = arguments.cohort.split(',')
    check(len(cohorts) == len(set(cohorts)), 'duplicate requested cohort')
    check(not arguments.base_only or len(cohorts) == 1, 'raw Base validation takes one cutoff')
    check(arguments.policy_source is None or (arguments.base_only and module == 'aer_provider'),
          'a policy override is supported only for the raw AER Base')
    all_cases = list(cases(arguments.inventory, run, arguments.item, cohorts))
    row, _, _, packet = all_cases[0]
    workspace = Path(row['execution']['workspace'])
    release = packet['source_release']
    destination = arguments.output.resolve()
    from quant_research.core.nas_paths import resolved_nas_unc

    check(resolved_nas_unc(destination) is not None and 'tests' in {part.lower() for part in destination.parts},
          'historical formation evidence requires isolated NAS tests output')
    check(all(body['source_release'] == release and body['environment'] == packet['environment']
              and Path(cell['execution']['workspace']) == workspace for cell, _, _, body in all_cases),
          'requested cohorts do not share one verified runtime and process environment')
    if arguments.child:
        failures = 0
        for cell, provider, ref, body in all_cases:
            cohort = cell['cohort']
            frozen = body['cohorts'][cohort]
            started, begin, cpu_begin = datetime.now(timezone.utc), perf_counter(), process_time()
            try:
                result = (regenerate_base(body, module, cell, destination, arguments.policy_source) if arguments.base_only else
                          compute(body, provider, module, cell))
            except Exception as exc:
                import traceback
                traceback.print_exc()
                result = {'error': f'{type(exc).__name__}: {exc}'}
            formation = result.get('account_formation', {}) if arguments.base_only else result
            raw = result.get('raw_stream', {})
            exact = (formation.get('exact_formation_identities') is True and formation.get('exact_decision_dates') is True
                     and all(formation.get(name, {}).get('exact') is True for name in ('formation_receipt', 'frozen_targets'))
                     and (not arguments.base_only or bool(raw) and all(result['exact'] is True for result in raw.values())))
            failures += not exact
            filename = 'receipt.json' if len(cohorts) == 1 else f'{cohort}.json'
            write(destination / filename, {'item': arguments.item, 'cohort': cohort,
                  'mode': 'deployed_base_from_raw_sources' if arguments.base_only else 'candidate_from_frozen_causal_view',
                  'packet_ref': ref, 'commit': release['commit'],
                  'frozen_common_base': None if arguments.base_only else
                  frozen['references']['base_targets' if module == 'fire_provider' else 'base'],
                  'source_limitations': frozen['limitations'], 'exact': exact,
                  'utc_start': started.isoformat(), 'utc_end': datetime.now(timezone.utc).isoformat(),
                  'wall_seconds': perf_counter() - begin, 'cpu_seconds': process_time() - cpu_begin, 'checks': result})
        check(failures == 0, f'{failures} candidate formation cohorts were not exact')
        return
    for cell, _, ref, body in all_cases:
        frozen = body['cohorts'][cell['cohort']]
        if arguments.base_only:
            inputs = raw_source(frozen, module, workspace, arguments.policy_source)
        else:
            for reference in frozen['references'].values():
                verified_bytes(reference, workspace)
            inputs = {'candidate_input_refs': frozen['references']}
        if arguments.preflight:
            print(json.dumps({'item': arguments.item, 'cohort': cell['cohort'], 'packet': ref,
                              'commit': release['commit'], 'release_files': len(release['files']), **inputs}))
    if arguments.preflight:
        return
    destination.mkdir(parents=True, exist_ok=False)
    if arguments.reuse_source:
        source = arguments.reuse_source.resolve(strict=True)
        check(resolved_nas_unc(source) is not None and 'tests' in {part.lower() for part in source.parts},
              'restored signal source is outside the independent NAS tests output')
        for name, meta in release['files'].items():
            verified_bytes({**meta, 'path': name}, source)
    else:
        source = destination / 'source'
        restore(release, source)
    process = packet['environment']['process']
    env = {name: os.environ[name] for name in ('PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'PROCESSOR_ARCHITECTURE',
                                               'PROCESSOR_ARCHITEW6432') if name in os.environ}
    env.update(PYTHONPATH=str(source / 'src'), PYTHONHASHSEED=process['python_hash_seed'], PYTHONNOUSERSITE='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1', QR_STORAGE_BACKEND='offline', **process['numeric_threads'])
    command = [sys.executable, '-s', '-B', str(SCRIPT), str(arguments.inventory), arguments.item,
               arguments.cohort, str(destination), '--child']
    if arguments.base_only:
        command.append('--base-only')
    if arguments.policy_source is not None:
        command.extend(('--policy-source', str(arguments.policy_source.resolve(strict=True))))
    with (destination / 'child.log').open('xb') as output:
        result = subprocess.run(command, env=env, cwd=workspace,
                                stdout=output, stderr=subprocess.STDOUT, creationflags=NO_WINDOW, check=False)
    check(result.returncode == 0, f'formation child failed: {destination / "child.log"}')


if __name__ == '__main__':
    main()
