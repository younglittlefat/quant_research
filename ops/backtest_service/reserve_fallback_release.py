"""Prepare a retained default release with exact CAS fallbacks for reserve predecessors."""

import argparse
from collections import defaultdict
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

from ops.backtest_service import reserve_closeout as closeout, retire_results as retire
from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_replay_catalog import _ReadOnlyCatalog
from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, parse_json, plan_filename


check = retire.check


def proposed_fallbacks(source, rows, store):
    registry = retire.plans_at(source)
    plans, files, deferred = {}, {}, []
    shared = set()
    for row in rows:
        trial = row['comparison_id']
        result = row['original_refs']['result_ref']
        members = [member for member in row['files'] if member['present']
                   and retire.plain_path(Path(member['path']))]
        if not members:
            continue
        original = registry.get(trial)
        if not original:
            deferred.extend({'path': m['path'], 'reason': 'No exact trial in default registry'} for m in members)
            continue
        execution = original['execution']
        check((original['lane'], original['task_id'], execution['result_ref'], execution['original_account_root']) ==
              (row['lane'], row['task_id'], result, row['original_account_root']), f'Default plan differs: {trial}')
        name = plan_filename(trial, original['definition_sha256'])
        check(Path(row['registered_plan']) == source / 'plans' / name
              and canonical_hash(original) == row['approved_plan_sha256'], f'Predecessor plan identity differs: {trial}')
        frozen = closeout.account_members(store, row)
        frozen[Path(result['path'])] = result['sha256']
        catalog = _ReadOnlyCatalog(execution.get('archive_catalog_ref'), execution.get('restored_source_refs'))
        additions = {}
        for member in members:
            path = closeout.permitted_path(store, row, member)
            sha = member['sha256']
            check(frozen.get(path) == sha, f'Fallback file is outside the frozen account manifest: {path}')
            retained = member.get('production_cas')
            if not retained:
                deferred.append({'path': str(path), 'reason': 'No registered exact CAS copy'})
                continue
            retire.verified_bytes(path, member)
            entry = {**member, 'session': closeout.scope_key(row), 'trial': trial, 'original_result_ref': result}
            previous = files.setdefault(path, entry)
            if (previous['session'], previous['trial']) != (entry['session'], entry['trial']):
                shared.add(path)
            ref = {'sha256': sha, **retained}
            prior = catalog.restored.get(sha) or catalog.objects.get(sha)
            if prior and Path(prior['path']) == Path(ref['path']) and catalog.resolve(sha) == Path(ref['path']):
                continue
            check(sha not in catalog.restored, f'Existing restored binding to another object: {sha}')
            additions[sha] = ref
        if additions:
            updated = {**original, 'execution': {**execution, 'restored_source_refs': {**catalog.restored, **additions}}}
            PlanRegistry([updated])
            plans[name] = (updated, len(additions))
    verified = retire.verified_objects(store, files.values())
    check(all(closeout.same_retained(verified[m['sha256']], m['production_cas']) for m in files.values()),
          'Exact CAS records differ')
    for path in sorted(shared):
        deferred.append({'path': str(path), 'reason': 'Multiple predecessor inventories still identify the same loose path'})
        files.pop(path)
    return plans, files, deferred


def clone(source, destination, patches):
    if destination.exists():
        return confirm_clone(source, destination, patches)
    with TemporaryDirectory(prefix='.reserve-fallback-', dir=source.parent) as temporary:
        staged = Path(temporary) / 'release'
        staged.mkdir()
        changed = installation_files(source, destination, staged, patches)
        check(closeout.active_releases()['active-release'] == source, 'Default changed during preparation')
        staged.rename(destination)
        return changed


def installation_sources(source):
    yield from sorted(p for p in (source / 'src').rglob('*') if p.is_file() and p.suffix in ('.py', '.json'))
    yield from (source / name for name in ('host.py', 'hidden_task_runner.py', 'installation.json'))


def installation_files(source, destination, staged, patches):
    for path in installation_sources(source):
        check(path.is_relative_to(source) and retire.plain_path(path), f'Unsafe installed source: {path}')
        target = staged / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(path, target)
    config = parse_json((source / 'config.json').read_bytes())
    check(config['store_prefix'] == 'qr_bt_eng_' and config['plans'] == []
          and Path(config['plan_dir']) == source / 'plans', 'Unexpected default engineering configuration')
    (staged / 'config.json').write_bytes(canonical_bytes({**config, 'plan_dir': str(destination / 'plans')}))
    (staged / 'plans').mkdir()
    for path in (source / 'plans').glob('*.json'):
        target = staged / 'plans' / path.name
        if path.name in patches:
            target.write_bytes(canonical_bytes(patches[path.name][0]))
        else:
            copy2(path, target)
    return confirm_clone(source, staged, patches, destination=destination)


def confirm_clone(source, staged, patches, *, destination=None):
    paths = sorted((source / 'plans').glob('*.json'))
    check({p.name for p in paths} == {p.name for p in (staged / 'plans').glob('*.json')}, 'Plan file set differs')
    config = parse_json((source / 'config.json').read_bytes())
    expected = {**config, 'plan_dir': str((destination or staged) / 'plans')}
    check(parse_json((staged / 'config.json').read_bytes()) == expected, 'Installed no longer matches default config')
    for path in installation_sources(source):
        check(artifact_file_identity(path) == artifact_file_identity(staged / path.relative_to(source)),
              f'Installed runtime differs: {path}')
    changes = []
    for path in paths:
        target = staged / 'plans' / path.name
        before, after = artifact_file_identity(path), artifact_file_identity(target)
        if path.name in patches:
            plan, count = patches[path.name]
            check(target.read_bytes() == canonical_bytes(plan), f'Patched registry file changed: {path}')
            changes.append({'file': path.name, 'session': closeout.scope_key(plan), 'trial': plan['trial_id'],
                            'old': before, 'new': after, 'new_exact_refs': count})
        else:
            check(before == after, f'Unrelated registry file changed: {path}')
    check(len(changes) == len(patches), 'Some proposed fallback plans were not installed')
    return {'unchanged_plans': len(paths) - len(changes), 'updated_plans': changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('freeze', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--fire-inventory', nargs=2, action='append', default=[], metavar=('PATH', 'SHA256'))
    parser.add_argument('--install', action='store_true', help='Prepare the inactive local release')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    freeze = args.freeze.resolve(strict=True)
    _, cells = closeout.frozen_cells(freeze, args.sha256)
    releases = closeout.active_releases()
    source = releases['active-release']
    destination = source.parent / 'census-11-reserves'
    check(source.name == 'census-10', 'Expected census-10 as the active default release')
    rows = []
    origins = defaultdict(int)
    for cell in cells.values():
        if (freeze.parent / 'predecessors' / (cell['sha'] + '.json')).is_file():
            rows.append(closeout.predecessor(freeze, cell)[0])
            origins[cell['origin']] += 1
    consulted = []
    for name, sha in args.fire_inventory:
        evidence = closeout.read_pinned(Path(name), sha)['periods']
        rows.extend(evidence)
        consulted.append({'sha256': sha, 'comparisons': len(evidence),
                          'loose_files_at_capture': sum(f['present'] for row in evidence for f in row['files'])})
    store = CentralStore()
    updates, files, deferred = proposed_fallbacks(source, rows, store)
    check(updates, 'No exact catalog fallbacks to add')
    totals = defaultdict(int)
    for entry in files.values():
        totals[entry['session']] += 1
    result = {'source_release': str(source), 'new_release': str(destination), 'freeze_sha256': args.sha256,
              'fire_inventory': consulted, 'examined_predecessors': dict(origins), 'exact_file_counts': dict(totals),
              'plan_changes': len(updates), 'deferred': deferred}
    if args.install:
        result.update(clone(source, destination, updates))
        conflicts = closeout.dependency_conflicts(store, files, {**releases, 'active-release': destination},
                                                  require_reserves=False)
        shared = []
        for path, reasons in sorted(conflicts.items()):
            member = files[path]
            original_delivery = f'central:{member["session"]}/{member["trial"]}'
            remaining = [reason for reason in reasons if reason != original_delivery]
            if remaining:
                shared.append({'path': str(path), 'reasons': remaining})
        result['shared_after_prepared_release'] = shared
    raw = closeout.output_bytes(result)
    if args.output:
        retire.save_once(retire.absolute(args.output), raw)
        print(retire.identity(raw)['sha256'])
    else:
        print(raw.decode('utf-8'), end='')


if __name__ == '__main__':
    main()
