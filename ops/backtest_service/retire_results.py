"""Operator-only, pinned retirement of superseded historical loose result JSONs."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from uuid import uuid4


SOURCES = 'qr-historical-retired-result-sources-v1'
RETIREMENT = 'qr-historical-loose-result-retirement-v1'
FIELD = 'service_supersessions'
CLEANUP = Path('G:/cleanup')


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def identity(raw):
    return {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def expected(ref):
    return {key: ref[key] for key in ('sha256', 'bytes')}


def verified_bytes(path, ref):
    raw = path.read_bytes()
    check(identity(raw) == expected(ref), f'File differs from pinned bytes: {path}')
    return raw


def pinned_file(path, digest, schema):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == digest, f'Pinned operator file digest differs: {path}')
    value = json.loads(raw)
    check(value['schema'] == schema, f'Unexpected operator file schema: {path}')
    return value


def absolute(path):
    return Path(os.path.abspath(path))


def source_path(execution, ref):
    return absolute(Path(execution['workspace']) / ref['path'])


def production_root(store):
    archive = store.archive_root.resolve(strict=True)
    check(store.prefix == 'qr_' and 'tests' not in {p.lower() for p in archive.parts},
          'Retirement requires the production research archive')
    return archive / 'quant_research'


def verified_objects(store, refs):
    ref_sizes = {}
    for ref in refs:
        size = ref_sizes.setdefault(ref['sha256'], ref['bytes'])
        check(type(size) is int and size > 0 and size == ref['bytes'], 'Conflicting result byte counts')
    production_root(store)
    paths = store.resolve_many(ref_sizes, expected_sizes=ref_sizes)
    check(paths.keys() == ref_sizes.keys(), 'Production result archives are incomplete')
    for digest, path in paths.items():
        check(path.resolve(strict=True) == absolute(store.object_path(digest)) == absolute(path),
              'Historical result uses a redirected CAS path')
    return {digest: {'path': str(absolute(path)), 'sha256': digest, 'bytes': ref_sizes[digest]}
            for digest, path in paths.items()}


def plans_at(release):
    from quant_research_backtest_service.protocol import PlanRegistry, parse_json, plan_filename

    settings = parse_json((release / 'installation.json').read_bytes())
    check(settings['environment'] == 'engineering', 'Expected an engineering historical registration')
    registry = PlanRegistry([], plan_dir=release / 'plans')
    plans = {}
    for path in sorted((release / 'plans').glob('*.json')):
        row = parse_json(path.read_bytes())
        if row['runner'] != 'historical' or row['build_sha256'] != settings['build_sha256']:
            continue
        trial, definition = row['trial_id'], row['definition_sha256']
        check(path.name == plan_filename(trial, definition) and trial not in plans and 'research' in row['principals'],
              'Ambiguous historical plan or missing ordinary client access')
        plans[trial] = registry.get(trial, definition, 'research')
    return plans


def source_snapshot(release, selection, store):
    from quant_research_backtest_service.protocol import token

    plans = plans_at(release)
    candidates = [cell for cell in selection['periods'] if cell['census_state'] == 'verified']
    check(candidates and len(candidates) == selection['counts']['verified'], 'Verified census count differs')
    rows = {}
    for cell in candidates:
        trial = cell['comparison_id']
        plan = plans[trial]
        execution = plan['execution']
        check(trial not in rows and plan['definition_sha256'] == cell['candidate_id'].removeprefix('legacy:')
              and plan['lane'] == cell['lane'] and execution['cohort'] == cell['cohort']
              and token(cell['item_id']) and trial.rsplit(':', 1)[-1] == cell['item_id']
              and token(cell['run_id']), 'Selected census row differs from the registered historical plan')
        rows[trial] = {'trial_id': trial, 'definition_sha256': plan['definition_sha256'], 'lane': plan['lane'],
                       'cohort': execution['cohort'], 'task_id': plan['task_id'], 'item_id': cell['item_id'],
                       'service_run_id': cell['run_id'], 'result_ref': execution['result_ref'],
                       'source_path': str(source_path(execution, execution['result_ref']))}
    objects = verified_objects(store, [row['result_ref'] for row in rows.values()])
    return {'schema': SOURCES, 'rows': [{**row, 'cas_ref': objects[row['result_ref']['sha256']]}
                                         for row in sorted(rows.values(), key=lambda row: row['trial_id'])]}


def _references(value):
    if isinstance(value, dict):
        if 'path' in value and 'sha256' in value and isinstance(value['path'], str):
            yield value
        for child in value.values():
            yield from _references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _references(child)


class Bindings:
    """Bind exact result paths previously identified by an operator census."""

    def __init__(self, snapshot, store):
        self.rows = {}
        self.by_path = {}
        self.objects = verified_objects(store, [row['result_ref'] for row in snapshot['rows']])
        for row in snapshot['rows']:
            trial, path, ref = row['trial_id'], Path(row['source_path']), row['result_ref']
            expected_ref = self.objects[ref['sha256']]
            check(trial not in self.rows and row['cas_ref'] == expected_ref and path.is_absolute(),
                  'Retired-result source duplicates a trial or differs from production CAS')
            check(self.by_path.setdefault(path, expected_ref) == expected_ref, 'Conflicting retired result path')
            self.rows[trial] = row
        check(self.rows, 'Empty retired-result source selection')

    def for_plan(self, plan):
        execution = plan['execution']
        row = self.rows.get(plan['trial_id'])
        if row is not None:
            check(all(plan[key] == row[key] for key in ('definition_sha256', 'task_id', 'lane'))
                  and row['cohort'] == execution['cohort'] and row['result_ref'] == execution['result_ref']
                  and source_path(execution, row['result_ref']) == Path(row['source_path']),
                  'Re-admission would change original trial or frozen result')
        matched = {}
        for ref in _references({key: value for key, value in execution.items() if key != 'restored_source_refs'}):
            archived = self.by_path.get(source_path(execution, ref))
            if archived is not None:
                check(archived['sha256'] == ref['sha256'] and ref.get('bytes', archived['bytes']) == archived['bytes'],
                      'Another approved dependency pins different bytes at the old result path')
                matched[archived['sha256']] = archived
        return matched

    def augment(self, plan):
        additions = self.for_plan(plan)
        execution = dict(plan['execution'])
        if additions:
            previous = execution.get('restored_source_refs', {})
            check(all(previous.get(key, ref) == ref for key, ref in additions.items()),
                  'Plan already binds a different restoration object')
            execution['restored_source_refs'] = {**previous, **additions}
        return execution


def check_active_plans(plans, bindings):
    from quant_research_backtest_service.historical_replay_catalog import _ReadOnlyCatalog

    check(bindings.rows.keys() <= plans.keys(), 'Active service lacks a selected historical plan')
    for plan in plans.values():
        matches = bindings.for_plan(plan)
        if not matches:
            continue
        execution = plan['execution']
        restored = execution.get('restored_source_refs', {})
        check(all(restored.get(key) == ref for key, ref in matches.items()),
              f'Active plan lacks exact result fallback: {plan["trial_id"]}')
        catalog = _ReadOnlyCatalog(execution.get('archive_catalog_ref'), restored)
        check(all(catalog.resolve(key) == Path(ref['path']) for key, ref in matches.items()),
              f'Active runtime cannot read original result through production CAS: {plan["trial_id"]}')


def plain_path(path):
    check(path.resolve() == path, f'Path redirected: {path}')
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return False
    check(stat.S_ISREG(metadata.st_mode) and not (
        getattr(metadata, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
        f'Expected a plain result file: {path}')
    return True


def check_loose(store, row):
    source = Path(row['source_path'])
    root = production_root(store)
    allowed = (source.is_relative_to(root / 'research') and not source.is_relative_to(root / 'research/service-results')
               or source.is_relative_to(root / 'working'))
    suffix = (row['lane'], 'items', row['item_id'], 'result.json')
    check(source.is_absolute() and source.parts[-4:] == suffix, f'Unexpected legacy result path: {source}')
    exists = plain_path(source)
    check(not exists or allowed, f'Loose source is outside the production research and working roots: {source}')
    if exists:
        verified_bytes(source, row['result_ref'])
    return exists


def supersession_proof(store, releases, plan, row):
    from quant_research.continuity.session import materialize_session_body
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.historical_replacement import read_replacement

    trial, lane, task, run = (row[key] for key in ('trial_id', 'lane', 'task_id', 'service_run_id'))
    key = f'{lane}/{task}'
    body, revision = store.get('research_session', key)
    active = body.get(FIELD, {}).get(trial)
    check(body['lane'] == lane and body['run_id'] == task and body['scope'] in ('research', 'historical_supplement')
          and body['status'] in ('completed', 'retired') and active is not None
          and active['service_run_id'] == run and active['original_result_ref'] == row['result_ref'],
          f'No matching current official supersession: {trial}')
    originals, _ = store.get('research_session', key, active['source_revision'])
    current = [delivery for delivery in body['deliveries']
               if delivery.get('comparison_id') == trial and delivery['status'] == 'completed']
    former = [{'item_id': delivery['item_id'], 'result_ref': delivery['result_ref']}
              for delivery in originals['deliveries']
              if delivery.get('comparison_id') == trial and delivery['status'] == 'completed']
    ref = active['result_ref']
    selected = [spec for spec in originals['comparisons'] if spec['comparison_id'] == trial]
    check(current and len(selected) == 1 and former == active['replaced_delivery_refs']
          and {d['item_id'] for d in current} == {d['item_id'] for d in former}
          and all(d['result_ref']['sha256'] == row['result_ref']['sha256']
                  and d['result_ref'].get('bytes', row['result_ref']['bytes']) == row['result_ref']['bytes']
                  for d in former)
          and all(d['result_ref'] == ref for d in current), f'Production delivery transition differs: {trial}')
    target = production_root(store) / 'research/service-results' / task / canonical_hash(trial) / run / 'result.json'
    check(Path(ref['path']) == target and plain_path(target), f'Official result path differs: {trial}')
    raw = verified_bytes(target, ref)
    check(verified_bytes(store.resolve(ref['sha256']), ref) == raw, f'Official loose and CAS result differ: {trial}')
    successor = json.loads(raw)
    execution = plan['execution']
    expanded = materialize_session_body({**originals, 'comparisons': selected}, Path(execution['workspace']))
    comparison_digest = canonical_hash(expanded['comparisons'][0])
    review_ref = execution['economic_review_ref']
    review = json.loads(verified_bytes(store.resolve(review_ref['sha256']), review_ref))
    check(review['complete'] is True and review['comparison_id'] == trial
          and review['comparison_sha256'] == comparison_digest
          == successor['service_supersession']['original_comparison_sha256'],
          f'Original comparison hash differs: {trial}')
    report = read_replacement(successor, comparison_id=trial, lane=lane, task_id=task,
                              original_plan_ref=execution['plan_ref'], store=store, release_root=releases)
    check(report['manifest']['run_id'] == run and report['original_result_ref'] == row['result_ref'],
          f'Signed successor and original result differ: {trial}')
    return {'head_revision': revision, **active}


def preflight(release, snapshot, store):
    from quant_research.core.experiment import canonical_hash

    bindings, plans = Bindings(snapshot, store), plans_at(release)
    check_active_plans(plans, bindings)
    return {'schema': RETIREMENT, 'release': str(release), 'sources': snapshot,
            'entries': [{'trial_id': trial, 'original_exists': check_loose(store, row),
                         'active_plan_sha256': canonical_hash(plans[trial]),
                         'proof': supersession_proof(store, release.parent, plans[trial], row)}
                        for trial, row in bindings.rows.items()]}


def save_once(path, raw):
    check(path.resolve() == path, f'Backup destination was redirected: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f'.{uuid4().hex}.partial')
    try:
        if not plain_path(path):
            with partial.open('xb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if os.name == 'nt':
                    partial.rename(path)
                else:
                    os.link(partial, path)
            except FileExistsError:
                pass
        check(plain_path(path) and path.read_bytes() == raw, f'Backup or journal conflicts: {path}')
    finally:
        partial.unlink(missing_ok=True)


def _slot(proof):
    return {key: value for key, value in proof.items() if key != 'head_revision'}


def apply(release, manifest, manifest_digest, store, cleanup):
    from quant_research.core.experiment import canonical_hash

    bindings, plans = Bindings(manifest['sources'], store), plans_at(release)
    check(manifest['release'] == str(release), 'Retirement targets a different service installation')
    check_active_plans(plans, bindings)
    by_trial = {entry['trial_id']: entry for entry in manifest['entries']}
    check(by_trial.keys() == bindings.rows.keys() and len(by_trial) == len(manifest['entries']),
          'Retirement manifest has a missing or repeated trial')
    folder = cleanup / 'backtest-service-retired' / manifest_digest
    pending = []
    for trial, row in bindings.rows.items():
        entry = by_trial[trial]
        check(entry['active_plan_sha256'] == canonical_hash(plans[trial]), f'Active plan changed since preflight: {trial}')
        proof = supersession_proof(store, release.parent, plans[trial], row)
        check(_slot(proof) == _slot(entry['proof']), f'Current official supersession changed since preflight: {trial}')
        exists = check_loose(store, row)
        if not entry['original_exists']:
            check(not exists, f'An originally absent result reappeared: {trial}')
            continue
        source = Path(row['source_path'])
        destination = folder / canonical_hash(trial) / 'result.json'
        check(destination.is_relative_to(cleanup) and destination.resolve() == destination,
              'Backup leaves the named cleanup root')
        pending.append((row, entry['proof'], source, destination, exists))

    for row, _, source, destination, exists in pending:
        if exists:
            save_once(destination, verified_bytes(source, row['result_ref']))
        check(plain_path(destination), f'Result disappeared without a verified backup: {source}')
        verified_bytes(destination, row['result_ref'])

    save_once(folder / 'retirement-plan.json', json.dumps(manifest, sort_keys=True, ensure_ascii=True).encode('utf-8'))
    result_rows = [{'trial_id': trial, 'state': 'already_absent'} for trial, entry in by_trial.items()
                   if not entry['original_exists']]
    for row, proof, source, destination, exists in pending:
        trial = row['trial_id']
        if exists:
            body, _ = store.get('research_session', f'{row["lane"]}/{row["task_id"]}')
            verified_bytes(destination, row['result_ref'])
            check(body.get(FIELD, {}).get(trial) == _slot(proof)
                  and check_loose(store, row), f'Official result or loose source changed before removal: {trial}')
            source.unlink()
        row_receipt = {'trial_id': trial, 'state': 'retired', 'original_ref': row['result_ref'],
                       'original_path': str(source), 'backup': {'path': str(destination), **expected(row['result_ref'])},
                       'supersession': proof}
        raw = json.dumps(row_receipt, sort_keys=True, ensure_ascii=True).encode('utf-8')
        save_once(destination.with_name('retirement.json'), raw)
        result_rows.append(row_receipt)
    return sorted(result_rows, key=lambda row: row['trial_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('sources', 'preflight', 'apply'):
        command = sub.add_parser(action)
        command.add_argument('release', type=Path)
        command.add_argument('input', type=Path)
        command.add_argument('--sha256', required=True, help='Expected digest of the pinned input file')
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
    from quant_research.adapters.central import CentralStore

    release = args.release.resolve(strict=True)
    store = CentralStore()
    if args.action == 'sources':
        selection = pinned_file(args.input, args.sha256, 'qr-service-standard-period-comparisons-v1')
        result = source_snapshot(release, selection, store)
    elif args.action == 'preflight':
        result = preflight(release, pinned_file(args.input, args.sha256, SOURCES), store)
    else:
        supplied = pinned_file(args.input, args.sha256, RETIREMENT)
        active = release.parent.parent / 'active-release.txt'
        check(Path(active.read_text(encoding='utf8').strip()).resolve(strict=True) == release,
              'Retirement requires the currently active ordinary-client release')
        cleanup = CLEANUP.resolve(strict=True)
        check(cleanup == CLEANUP and cleanup.is_dir(), 'G:/cleanup is unavailable or redirected')
        result = apply(release, supplied, args.sha256, store, cleanup)
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))


if __name__ == '__main__':
    main()
