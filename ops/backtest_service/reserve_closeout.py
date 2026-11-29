"""Batch the reserves instance's exact historical adoption and loose-file retirement.

Run from the repository with its src on PYTHONPATH. Keep the JSON from each
planning command and use its SHA256 for the corresponding apply command.
The same pinned manifest resumes an interrupted serial apply.
"""

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys

import pandas as pd

from ops.backtest_service import retire_results as retire, supersede
from quant_research.adapters.central import CentralStore
from quant_research.continuity.owner_lock import exclusive_owner
from quant_research.continuity.session import materialize_session_body
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_replay_catalog import _ReadOnlyCatalog
from quant_research_backtest_service.historical_reserve_original import FIELD as PREDECESSOR, PREFIX
from quant_research_backtest_service.protocol import digest, parse_json
from quant_research_observatory.app import normalized_nav
from quant_research_observatory.data import ObservatoryData
from quant_research_signal_runtime.reporting import current_comparison


ROOT = Path(__file__).resolve().parents[2]
ADOPTION = 'qr-reserves-adoption-v1'
RETIREMENT = 'qr-reserves-retirement-v1'
check = retire.check


def releases_root():
    return (Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering/releases').resolve(strict=True)


def active_releases():
    root = releases_root()
    releases = {}
    for pointer in sorted(root.parent.glob('active-release*.txt')):
        release = Path(pointer.read_text(encoding='utf-8-sig').strip()).resolve(strict=True)
        check(release.parent == root, f'Unmanaged active release: {pointer}')
        releases[pointer.stem] = release
    check('active-release-reserves' in releases, 'The reserves instance is not active')
    return releases


def read_pinned(path, sha):
    raw = path.read_bytes()
    check(retire.identity(raw)['sha256'] == sha, f'Pinned file changed: {path}')
    return parse_json(raw)


def frozen_cells(path, sha):
    frozen = read_pinned(path, sha)
    first = frozen
    if supplement := frozen.get('source_supplement'):
        first = read_pinned(path.with_name('freeze.json'), supplement['original_freeze'])
    initial = {(row['trial'], row['sha']) for definition in first['covered'].values() for row in definition['plans']}
    cells = {}
    for item, definition in frozen['covered'].items():
        if definition['lane'] == 'FIRE':
            continue
        for cell in definition['plans']:
            trial = cell['trial']
            if cell['active'] or cell['end'] > '2026-09-30':
                continue
            check(trial not in cells and cell['item'] == item and digest(cell['sha']),
                  f'Unexpected frozen reserves cell: {trial}')
            origin = 'initial_freeze' if (trial, cell['sha']) in initial else 'origin_supplement'
            cells[trial] = {**cell, 'definition': definition['definition'], 'origin': origin}
    return frozen, cells


def predecessor(path, cell):
    source = path.parent / 'predecessors' / (cell['sha'] + '.json')
    raw = source.read_bytes()
    row = parse_json(raw)
    fields = {'comparison_id': 'trial', 'task_id': 'task', 'lane': 'lane', 'item_id': 'item',
              'cohort': 'cohort', 'revision': 'revision', 'approved_plan_sha256': 'sha',
              'initial_cash': 'capital', 'sessions': 'sessions', 'account_role_count': 'roles'}
    check(all(row[a] == cell[b] for a, b in fields.items()) and row['window'] == {
          'start': cell['start'], 'end': cell['end']}, f'Predecessor differs from the freeze: {source}')
    return row, {'path': str(source), **retire.identity(raw)}


def receipt_files(receipts, batches):
    paths = set(receipts)
    for batch in batches:
        check(batch.is_dir(), f'Missing receipt batch: {batch}')
        paths.update(batch.glob('*/*.json'))
    for path in sorted(paths):
        raw = path.read_bytes()
        row = parse_json(raw)
        if row.get('event') == 'verified':
            yield row, {'path': str(path.resolve(strict=True)), **retire.identity(raw)}


def scope_key(row):
    return row['lane'] + '/' + row['task_id']


def supersede_call(release, key, entries, revision, *, proposal=None):
    lane, task = key.split('/')
    command = [sys.executable, '-B', '-m', 'ops.backtest_service.supersede', '--release', str(release),
               '--lane', lane, '--task', task, '--expected-revision', revision]
    for trial, entry in entries.items():
        source = entry['receipt']
        retire.verified_bytes(Path(source['path']), source)
        command.extend(('--comparison-id', trial, '--receipt', source['path']))
    if proposal is not None:
        command.extend(('--apply', '--expected-proposal', proposal))
    run = subprocess.run(command, cwd=ROOT, check=True, stdout=subprocess.PIPE, encoding='utf-8')
    return json.loads(run.stdout)


def inventory(freeze, cells, release):
    plans = retire.plans_at(release)
    ready = defaultdict(list)
    for trial, cell in cells.items():
        if trial not in plans:
            continue
        row, ref = predecessor(freeze, cell)
        present = [entry for entry in row['files'] if retire.plain_path(Path(entry['path']))]
        ready[scope_key(row)].append({'trial': trial, 'item': cell['item'], 'cohort': cell['cohort'],
                                      'predecessor': ref, 'origin': cell['origin'],
                                      'loose_results': sum(e['kind'] == 'result' for e in present),
                                      'loose_account_files': sum(e['kind'] == 'account' for e in present)})
    return dict(ready)


def plan_adoption(store, freeze, frozen, cells, release, receipts, batches):
    cfg = parse_json((release / 'installation.json').read_bytes())
    check(cfg['store_prefix'] == PREFIX, 'Select an installed reserves release')
    plans = retire.plans_at(release)
    groups = defaultdict(dict)
    for receipt, ref in receipt_files(receipts, batches):
        claims = receipt['envelope']['manifest']
        trial = claims['trial_id']
        check(trial in cells and trial in plans, f'Verified receipt is outside registered frozen reserves: {trial}')
        cell, plan = cells[trial], plans[trial]
        row, source = predecessor(freeze, cell)
        approval = plan['execution'][PREDECESSOR]
        check(approval == {'release': Path(frozen['release']).name, 'sha256': cell['sha']}
              and plan['definition_sha256'] == cell['definition'] == claims['definition_sha256']
              and plan['build_sha256'] == cfg['build_sha256'] == claims['build_sha256']
              and canonical_hash(plan) == claims['plan_sha256']
              and claims['task_id'] == row['task_id'] and claims['lane'] == row['lane']
              and all(plan['execution'][key] == value for key, value in row['original_refs'].items()),
              f'Installed plan or receipt differs from the frozen predecessor: {trial}')
        entry = {'receipt': ref, 'predecessor': source, 'run_id': claims['run_id'], 'cohort': row['cohort'],
                 'artifact': claims['artifact_ref'], 'envelope_sha256': canonical_hash(receipt['envelope']),
                 'origin': cell['origin']}
        scope = groups[scope_key(row)]
        prior = scope.setdefault(trial, entry)
        check(prior['envelope_sha256'] == entry['envelope_sha256'], f'Multiple verified receipts for {trial}')
    check(groups, 'No ordinary verified batch receipts were supplied')
    planned = {}
    for key, entries in sorted(groups.items()):
        current, revision = store.get('research_session', key)
        for trial, entry in entries.items():
            src = entry['predecessor']
            row = read_pinned(Path(src['path']), src['sha256'])
            original, _ = store.get('research_session', key, row['revision'])
            former = [s for s in original['comparisons'] if s['comparison_id'] == trial]
            selected = [s for s in current['comparisons'] if s['comparison_id'] == trial]
            check(len(former) == 1 and former == selected
                  and supersede.completed_rows(original, trial) == row['current_deliveries']
                  and supersede.source_rows(current, trial) == row['current_deliveries'],
                  f'Frozen or current comparison differs from predecessor: {trial}')
        observed = supersede_call(release, key, entries, revision)
        slots = {r['comparison_id']: {k: v for k, v in r.items() if k != 'comparison_id'}
                 for r in observed['verified_results']}
        for trial, entry in entries.items():
            active = slots.get(trial) or current.get(supersede.FIELD, {}).get(trial)
            check(active and active['service_run_id'] == entry['run_id'], f'Proposal did not adopt {trial}')
            entry['slot'] = active
        planned[key] = {'expected_revision': revision, 'proposal': observed['proposal_sha256'], 'entries': entries}
    return {'schema': ADOPTION, 'release': str(release), 'groups': planned}


def adopted(body, group):
    return all(body.get(supersede.FIELD, {}).get(trial) == entry['slot']
               and (rows := supersede.completed_rows(body, trial))
               and all(row['result_ref'] == entry['slot']['result_ref'] for row in rows)
               for trial, entry in group['entries'].items())


def apply_adoption(store, manifest):
    release = Path(manifest['release']).resolve(strict=True)
    check(release.parent == releases_root(), 'Unmanaged reserves release')
    for key, group in sorted(manifest['groups'].items()):
        body, revision = store.get('research_session', key)
        if not adopted(body, group):
            check(revision == group['expected_revision'], f'Task head changed; rerun adoption preflight for {key}')
            result = supersede_call(release, key, group['entries'], revision, proposal=group['proposal'])
            check(result['observed_revision'] == group['proposal'], f'Adoption revision differs: {key}')
            body, revision = store.get('research_session', key)
            check(adopted(body, group), f'Adopted delivery readback differs: {key}')
        yield {'session': key, 'revision': revision, 'comparisons': sorted(group['entries'])}


def readback(store, groups):
    reader = ObservatoryData(store=store)
    snapshot = reader.build_snapshot(include_metrics=False)
    indexed = {(s['lane'] + '/' + s['run_id'], s['comparison_id']): s for s in snapshot['comparisons']}
    proofs = {}
    for key, group in sorted(groups.items()):
        body, revision = store.get('research_session', key)
        check(adopted(body, group), f'Task does not read back the pinned successors: {key}')
        specs = materialize_session_body({**body, 'comparisons': [s for s in body['comparisons']
                                         if s['comparison_id'] in group['entries']]}, ROOT)['comparisons']
        proofs[key] = {'revision': revision, 'comparisons': {}}
        for spec in specs:
            trial = spec['comparison_id']
            entry = group['entries'][trial]
            result, signed = current_comparison(body, spec, store, cohort=entry['cohort'])
            manifest, ref = signed['manifest'], entry['slot']['result_ref']
            named = supersede.target_for(store, body['run_id'], trial, entry['run_id'])
            check(Path(ref['path']) == named and retire.plain_path(named)
                  and retire.verified_bytes(named, ref) == retire.verified_bytes(store.resolve(ref['sha256']), ref)
                  and manifest['run_id'] == result['service_run_id'] == entry['run_id']
                  and manifest['environment'] == 'engineering' and manifest['artifact_ref'] == entry['artifact'],
                  f'Current signed result or CAS differs: {trial}')
            index = indexed[key, trial]
            dashboard = reader.strategy_detail(snapshot, index['lane'], index['candidate_id'], index['cohort'])
            projection, = [s for s in dashboard['comparisons'] if s['comparison_id'] == trial and s['run_id'] == body['run_id']]
            check(projection.get('metrics_source') == ref and projection['service_result']['run_id'] == entry['run_id']
                  and projection['comparability'] == 'same_cohort_base',
                  f'Observatory did not project the signed successor: {trial}')
            nav = {role: book['tables']['daily_equity'] for role, book in signed['accounts'].items()}
            lines = {}
            for label, account in projection['account_refs'].items():
                nav_ref = account['nav_ref']
                check(nav_ref in nav.values(), f'Observatory NAV points outside signed accounts: {trial}/{label}')
                dates, values = normalized_nav(pd.read_parquet(reader.resolve_ref(nav_ref)))
                check(dates == spec['sessions'], f'Observatory NAV calendar differs: {trial}/{label}')
                lines[label] = {'ref': nav_ref, 'series_sha256': canonical_hash(values)}
            proofs[key]['comparisons'][trial] = {'current_ref': ref, 'artifact': entry['artifact'],
                'service_run_id': entry['run_id'], 'qualification': signed['qualification'],
                'signed_roles': len(nav), 'dashboard_default': dashboard['selected']['comparison_id'],
                'dashboard_nav': lines}
        check(proofs[key]['comparisons'].keys() == group['entries'].keys()
              and store.get('research_session', key)[1] == revision, f'Task changed on consumer readback: {key}')
    return proofs


def path_values(value, workspace):
    if isinstance(value, dict):
        for child in value.values():
            yield from path_values(child, workspace)
    elif isinstance(value, list):
        for child in value:
            yield from path_values(child, workspace)
    elif isinstance(value, str) and ('/' in value or '\\' in value):
        path = Path(value)
        if path.is_absolute():
            yield retire.absolute(path)
        elif workspace and not path.drive and ':' not in value:
            yield retire.absolute(workspace / path)


def dependency_references(store):
    reader = ObservatoryData(store=store)
    with store.connection() as conn, conn.cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        tasks = reader._rows(cursor, f"SELECT h.record_key,h.revision,"
            "JSON_UNQUOTE(JSON_EXTRACT(r.body,'$.origin_workspace')) AS workspace "
            f"FROM {store.prefix}head h JOIN {store.prefix}record r USING(kind,record_key,revision) "
            "WHERE h.kind='research_session' ORDER BY h.record_key")
        comparison_fields = [(name, 'TEXT', '$.' + name) for name in ('comparison_id', 'account_root', 'result_path')]
        comparison_fields += [(name, 'JSON', '$.' + name) for name in ('plan_ref', 'workload_ref')]
        delivery_fields = [('comparison_id', 'TEXT', '$.comparison_id')]
        delivery_fields += [(name, 'JSON', '$.' + name) for name in ('result_ref', 'economic_review_ref')]
        comparisons = reader._array_index(cursor, tasks, 'comparisons', comparison_fields)
        deliveries = reader._array_index(cursor, tasks, 'deliveries', delivery_fields)
    return tasks, comparisons, deliveries


def dependency_conflicts(store, files, releases, *, require_reserves=True):
    direct, accounts = set(files), defaultdict(set)
    for path, entry in files.items():
        if entry['kind'] == 'account':
            accounts[path.parent.parent.parent].add(path)
            accounts[path.parent].add(path)

    def hits(paths):
        return {match for path in paths for match in (accounts.get(path, set()) | (direct & {path}))}

    tasks, comparisons, deliveries = dependency_references(store)
    conflicts = defaultdict(set)
    workspaces = {row['record_key']: Path(row['workspace']) if row['workspace'] not in (None, 'null', '') else ROOT
                  for row in tasks}
    for source, frozen in ((comparisons, True), (deliveries, False)):
        for row in source:
            key, trial = row['record_key'], row['comparison_id']
            paths = {k: v for k, v in row.items() if k not in ('record_key', 'comparison_id', 'revision')}
            matched = hits(path_values(paths, workspaces[key]))
            provenance = hits(path_values([row.get('result_path'), row.get('account_root')], workspaces[key]))
            protected = hits(path_values([row.get('plan_ref'), row.get('workload_ref')], workspaces[key]))
            for path in matched:
                owned = (key, trial) == (files[path]['session'], files[path]['trial'])
                if not (frozen and owned and path in provenance and path not in protected):
                    conflicts[path].add(f'central:{key}/{trial}')

    if require_reserves:
        registered = retire.plans_at(releases['active-release-reserves'])
        for path, entry in files.items():
            if entry['trial'] not in registered:
                conflicts[path].add('reserves: exact registered replay is unavailable')

    for release in sorted(set(releases.values())):
        for plan_file in sorted((release / 'plans').glob('*.json')):
            plan = parse_json(plan_file.read_bytes())
            execution, trial = plan['execution'], plan['trial_id']
            workspace = Path(execution['workspace']) if execution.get('workspace') else ROOT
            matched = hits(path_values(execution, workspace))
            if not matched:
                continue
            catalog = None
            for path in sorted(matched):
                item = files[path]
                owner = scope_key(plan) == item['session'] and trial == item['trial']
                if owner and plan['runner'] == 'historical' and execution.get('result_ref') == item['original_result_ref']:
                    if catalog is None:
                        catalog = _ReadOnlyCatalog(execution.get('archive_catalog_ref'), execution.get('restored_source_refs'))
                    sha = item['sha256']
                    ref = catalog.restored.get(sha) or catalog.objects.get(sha)
                    if ref and Path(ref['path']) == Path(item['production_cas']['path']) and catalog.resolve(sha) == Path(ref['path']):
                        continue
                conflicts[path].add(f'active release:{release.name}/{trial}')
    return {path: sorted(reasons) for path, reasons in conflicts.items()}


def permitted_path(store, row, member):
    path = Path(member['path'])
    check(member['kind'] in ('result', 'account'), f'Unexpected retirement file kind: {member["kind"]}')
    if member['kind'] == 'result':
        check(path == Path(row['original_refs']['result_ref']['path']), f'Result scheme differs: {path}')
        retire.check_loose(store, {'source_path': str(path), 'lane': row['lane'], 'item_id': row['item_id'],
                                   'result_ref': row['original_refs']['result_ref']})
    else:
        root = retire.production_root(store)
        check(any(path.is_relative_to(base) for base in (root / 'working', root / 'research'))
              and not path.is_relative_to(root / 'research/service-results')
              and path.parent.parent == Path(row['original_account_root']) / 'accounts'
              and digest(path.parent.name) and path.is_absolute(), f'Unexpected original account path: {path}')
    return path


def account_members(store, row):
    original = supersede.read_ref(store, row['original_refs']['result_ref'])
    roles = {**original['accounts'], **original['base_accounts']}
    ids = {account['account_id']: account['manifest_sha256'] for account in roles.values()}
    manifests = store.resolve_many(set(ids.values()))
    members = {}
    for aid, sha in ids.items():
        raw = manifests[sha].read_bytes()
        check(retire.identity(raw)['sha256'] == sha, f'Original manifest changed: {aid}')
        body = parse_json(raw)
        check(canonical_hash(body['identity']) == aid, f'Original account identity changed: {aid}')
        path = Path(row['original_account_root']) / 'accounts' / aid
        members[path / 'manifest.json'] = sha
        for table in body['tables'].values():
            name = table['file']
            check(Path(name).name == name, f'Original table path leaves its account: {name}')
            members[path / name] = table['sha256']
    return members


def collect_files(store, groups):
    files, deferred = {}, []
    for key, group in groups.items():
        for trial, entry in group['entries'].items():
            src = entry['predecessor']
            row = read_pinned(Path(src['path']), src['sha256'])
            present = [f for f in row['files'] if retire.plain_path(Path(f['path']))]
            if not present:
                continue
            result = row['original_refs']['result_ref']
            originals = account_members(store, row)
            originals[Path(result['path'])] = result['sha256']
            for member in present:
                path = permitted_path(store, row, member)
                check(member['present'] and originals.get(path) == member['sha256']
                      and member.get('production_cas'), f'Loose predecessor differs from pinned original: {path}')
                details = {**member, 'session': key, 'trial': trial, 'original_result_ref': result}
                if path in files:
                    deferred.append({'path': str(path), 'reason': 'Shared by multiple selected predecessor inventories'})
                else:
                    files[path] = details
    for item in deferred:
        files.pop(Path(item['path']), None)
    return files, deferred


def same_retained(registered, inventoried):
    return (Path(registered['path']) == Path(inventoried['path']) and registered['bytes'] == inventoried['bytes']
            and registered['sha256'] == inventoried.get('sha256', registered['sha256']))


def plan_retirement(store, adoption):
    groups = adoption['groups']
    proof = readback(store, groups)
    files, deferred = collect_files(store, groups)
    releases = active_releases()
    conflicts = dependency_conflicts(store, files, releases) if files else {}
    allowed = []
    for path, member in sorted(files.items()):
        default = proof[member['session']]['comparisons'][member['trial']]['dashboard_default']
        if default != member['trial']:
            deferred.append({'path': str(path), 'reason': [f'Observatory default selects {default}']})
        elif path in conflicts:
            deferred.append({'path': str(path), 'reason': conflicts[path]})
        else:
            retire.verified_bytes(path, member)
            allowed.append(member)
    retained = retire.verified_objects(store, allowed)
    check(all(same_retained(retained[entry['sha256']], entry['production_cas']) for entry in allowed),
          'Loose files differ from production CAS records')
    return {'schema': RETIREMENT, 'groups': groups, 'readback': proof, 'files': allowed, 'deferred': deferred}


def stable_readback(before, after):
    return {key: v['comparisons'] for key, v in before.items()} == {key: v['comparisons'] for key, v in after.items()}


def apply_retirement(store, manifest, sha):
    cleanup = retire.CLEANUP.resolve(strict=True)
    check(cleanup == retire.CLEANUP and cleanup.is_dir(), 'G:/cleanup is unavailable or redirected')
    folder = cleanup / 'backtest-service-retired' / sha
    before = readback(store, manifest['groups'])
    check(stable_readback(manifest['readback'], before), 'Current consumer proof changed since retirement preflight')
    files = {Path(member['path']): member for member in manifest['files']}
    check(len(files) == len(manifest['files']), 'Duplicate retirement path')
    active = active_releases()
    conflicts = dependency_conflicts(store, files, active) if files else {}
    check(not conflicts, f'Retirement dependencies changed: {list(conflicts)[:5]}')
    retained = retire.verified_objects(store, files.values())
    pending = defaultdict(list)
    predecessors = {}
    for path, member in sorted(files.items()):
        group = manifest['groups'][member['session']]
        source = group['entries'][member['trial']]['predecessor']
        if source['path'] not in predecessors:
            row = read_pinned(Path(source['path']), source['sha256'])
            predecessors[source['path']] = row, {Path(old['path']): old for old in row['files']}
        row, inventory = predecessors[source['path']]
        old = inventory.get(path, {})
        check(path == permitted_path(store, row, member) and same_retained(retained[member['sha256']], member['production_cas'])
              and old.get('present') and all(member[key] == old[key] for key in ('path', 'sha256', 'bytes', 'kind')),
              f'Retirement member is outside its source inventory: {path}')
        journal = folder / canonical_hash(str(path))
        exists = retire.plain_path(path)
        check(journal.resolve() == journal and journal.is_relative_to(cleanup), f'Journal leaves cleanup: {journal}')
        if exists:
            retire.verified_bytes(path, member)
        receipt = {'path': str(path), 'cas': retained[member['sha256']], 'session': member['session'],
                   'comparison': member['trial']}
        intent = journal / 'intent.json'
        raw = output_bytes(receipt)
        check(exists or (retire.plain_path(intent) and intent.read_bytes() == raw),
              f'Original disappeared before an exact retirement intent was saved: {path}')
        pending[member['session']].append((path, journal, member, exists, receipt))
    retire.save_once(folder / 'retirement-plan.json', output_bytes(manifest))
    check(active_releases() == active, 'An active engineering release changed during retirement')
    receipts = []
    for key, members in sorted(pending.items()):
        body, revision = store.get('research_session', key)
        check(revision == before[key]['revision'] and adopted(body, manifest['groups'][key]),
              f'Task changed during retirement: {key}')
        for path, journal, member, existed, receipt in members:
            raw = output_bytes(receipt)
            if existed:
                retire.verified_bytes(path, member)
                retire.save_once(journal / 'intent.json', raw)
                path.unlink()
            check(not retire.plain_path(path), f'Original still exists: {path}')
            retire.save_once(journal / 'retired.json', raw)
            receipts.append(receipt)
    after = readback(store, manifest['groups'])
    check(stable_readback(before, after), 'Consumer proof changed after retirement')
    return {'files': receipts, 'deferred': manifest['deferred'], 'readback': after}


def output_bytes(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + '\n').encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('inventory', 'plan-adoption'):
        cmd = sub.add_parser(action)
        cmd.add_argument('freeze', type=Path)
        cmd.add_argument('--sha256', required=True)
        cmd.add_argument('--release', type=Path, help='Defaults to the current reserves release')
        if action == 'plan-adoption':
            cmd.add_argument('--receipt', type=Path, action='append', default=[],
                             help='Verified journal JSON with the signed envelope')
            cmd.add_argument('--batch', type=Path, action='append', default=[],
                             help='Ordinary-client service_period_batch.py journal directory')
        cmd.add_argument('--output', type=Path)
    for action in ('apply-adoption', 'plan-retirement', 'apply-retirement'):
        cmd = sub.add_parser(action)
        cmd.add_argument('manifest', type=Path)
        cmd.add_argument('--sha256', required=True)
        cmd.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.action in ('inventory', 'plan-adoption'):
        freeze = args.freeze.resolve(strict=True)
        releases = active_releases()
        release = args.release.resolve(strict=True) if args.release else releases['active-release-reserves']
        check(release.parent == releases_root(), 'Unmanaged reserves release')
        frozen, cells = frozen_cells(freeze, args.sha256)
        if args.action == 'inventory':
            result = inventory(freeze, cells, release)
        else:
            result = plan_adoption(CentralStore(), freeze, frozen, cells, release, args.receipt, args.batch)
            result['freeze'] = {'path': str(freeze), 'sha256': args.sha256}
    else:
        manifest = args.manifest.resolve(strict=True)
        schema = RETIREMENT if args.action == 'apply-retirement' else ADOPTION
        supplied = retire.pinned_file(manifest, args.sha256, schema)
        store = CentralStore()
        if args.action == 'plan-retirement':
            result = plan_retirement(store, supplied)
        else:
            lock = retire.production_root(store) / 'tests/salvage-reserves-20261129/retirement-owner.lock'
            with exclusive_owner(lock, metadata={'operation': args.action, 'manifest_sha256': args.sha256}):
                if args.action == 'apply-adoption':
                    result = list(apply_adoption(store, supplied))
                else:
                    result = apply_retirement(store, supplied, args.sha256)
    raw = output_bytes(result)
    if args.output:
        retire.save_once(retire.absolute(args.output), raw)
        print(retire.identity(raw)['sha256'])
    else:
        sys.stdout.buffer.write(raw)


if __name__ == '__main__':
    main()
