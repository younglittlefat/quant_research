"""Freeze and independently preflight modern archived AER input catalogs."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter
import uuid


SCRIPT = Path(__file__).resolve()
SOURCE = SCRIPT.parents[2] / 'src'
GROUPS = (
    'research-aer-core-offense-20261118.json',
    'partial/research-selected-history-aer-20261112.json',
    'research-legacy-top10-aer-20261115.json',
)


def reference(path):
    from quant_research.adapters.storage import file_hash

    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        stream.write('\n')


def is_nas(path):
    text = str(path)
    return text.startswith('\\\\') and not text.startswith(('\\\\?\\', '\\\\.\\'))


@contextmanager
def checkout_free_reads():
    """Original non-NAS evidence paths must resolve through authorized objects."""
    from quant_research.adapters import central

    original = central.resolve_evidence

    def resolve(ref, workspace):
        path = Path(workspace) / ref['path']
        if not is_nas(path) or not path.is_file():
            return central._evidence_read_store().resolve(ref['sha256'])
        return original(ref, workspace)

    central.resolve_evidence = resolve
    try:
        yield
    finally:
        central.resolve_evidence = original


def prepare_accounts(execution, stage, *, representative=False):
    from quant_research_backtest_service.historical_replay import _Accounts

    accounts = _Accounts(execution, stage)
    if not accounts.aer_packet or accounts.legacy_packet:
        raise ValueError('AER descriptor does not use the same modern packet carrier')
    by_id = {}
    candidate = next(name for name, role in accounts.role_inputs.items() if role == 'candidate')
    for name in (candidate, *accounts.accounts):
        by_id.setdefault(accounts.gold[name]['account_id'], name)
    checked = []
    for name in ([candidate] if representative else by_id.values()):
        accounts.by_name(name)
        checked.append(accounts.gold[name]['account_id'])
    return {'logical_roles': len(accounts.accounts), 'unique_original_identities': len(by_id),
            'matched_original_identities': checked, 'funded_replays': 0}


def child(descriptor, stage):
    from quant_research.continuity.contracts import environment_identity
    from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope

    if any(name.startswith(('MYSQL_', 'QR_BACKTEST_READ_', 'TUSHARE')) for name in os.environ):
        raise RuntimeError('child inherited source service credentials')
    row = json.loads(descriptor.read_bytes())
    if row['environment'] != environment_identity() or Path.cwd() != stage:
        raise ValueError('child execution environment or checkout-free working directory differs')
    with historical_catalog_scope(row['execution']), checkout_free_reads():
        counts = prepare_accounts(row['execution'], stage)
    print(json.dumps({**counts, 'credential_free': True, 'source_root': str(Path(os.environ['PYTHONPATH'])),
                      'workspace': str(Path.cwd())}, sort_keys=True))


def rows(inventory, item, cohort):
    for filename in GROUPS:
        path = inventory / 'admitted' / filename
        for row in json.loads(path.read_bytes())['rows']:
            if item and row['item_id'] != item or cohort and row['cohort'] != cohort:
                continue
            if (row['state'], row['lane'], row['execution']['schema']) != (
                    'descriptor_ready', 'adaptive_etf_rotation', 'historical_campaign_replay_v1'):
                raise ValueError('row leaves the authorized modern AER scope')
            yield path, row


def freeze_prefix_modules(execution, output, cache):
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.contracts import verify_ref
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.historical_aer_packet import NATIVE_PREFIX_FILES
    from quant_research_signal_runtime.release import _committed_files

    workspace = Path(execution['workspace'])
    request = read_json(verify_ref(execution['request_ref'], workspace))
    provider = request['providers']['candidate']['config']
    packet = read_json(verify_ref(provider['packet_ref'], workspace))
    config = packet['cohorts'][provider['cohort']]['base_config']
    if not config.get('native_base_ref'):
        return
    release = packet['source_release']
    native = read_json(verify_ref(config['native_base_ref'], workspace))
    hashes = native['code_files']
    if set(hashes) != set(NATIVE_PREFIX_FILES):
        raise ValueError('unexpected AER native prefix module set')
    key = (release['commit'], canonical_hash(hashes))
    if key not in cache:
        names = [f'src/{path}' for path in NATIVE_PREFIX_FILES]
        git = _committed_files(SCRIPT.parents[2], release['commit'], names)
        source_refs = {}
        for relative, name in zip(NATIVE_PREFIX_FILES, names):
            record = release['files'][name]
            blob, raw = git[name]
            if record['git_blob'] != blob or record['sha256'] != hashes[relative]:
                raise ValueError(f'AER packet release differs from native Base code: {name}')
            lines = raw.replace(b'\r\n', b'\n')
            for content in (raw, lines, lines.replace(b'\n', b'\r\n')):
                if len(content) == record['bytes'] and sha256(content).hexdigest() == hashes[relative]:
                    break
            else:
                raise ValueError(f'cannot recover frozen AER native prefix bytes: {name}')
            target = output / key[1] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                with target.open('xb') as stream:
                    stream.write(content)
            if target.read_bytes() != content:
                raise ValueError(f'staged AER native prefix bytes changed: {target}')
            source_refs[relative] = reference(target)
        cache[key] = source_refs
    return cache[key]


def run_one(row, original, output, evidence, store, source, code_cache):
    from quant_research.continuity.contracts import environment_identity
    from quant_research_backtest_service.child import _environment
    from quant_research_backtest_service.historical_replay_catalog import freeze_historical_catalog, observe_operator_lookups

    stem = f"{row['item_id']}-{row['cohort']}-packet-input-v2"
    descriptor = output / f'{stem}.json'
    if descriptor.is_file():
        saved = json.loads(descriptor.read_bytes())
        if saved['comparison_id'] != row['comparison_id'] or saved['supersedes_descriptor_group'] != original:
            raise ValueError('already verified AER descriptor differs from the selected source group')
        return {'item_id': row['item_id'], 'cohort': row['cohort'], 'descriptor_ref': reference(descriptor),
                'preflight_ref': saved['catalog_preflight_ref'],
                'unique_original_identities': saved['matched_original_identities'], 'resumed_verified': True}
    stage = evidence / stem / uuid.uuid4().hex
    started, begin = datetime.now(timezone.utc), perf_counter()
    stage.mkdir(parents=True, exist_ok=False)
    execution = {**row['execution'], 'workspace': str(stage)}
    if row['environment'] != environment_identity():
        raise ValueError('operator used a different original interpreter/process configuration')
    if not is_nas(Path(execution['original_account_root'])):
        raise ValueError('original AER account evidence is outside its NAS source')
    with observe_operator_lookups(store) as observed, checkout_free_reads():
        code = freeze_prefix_modules(execution, evidence / 'frozen-code', code_cache)
        if code:
            execution['aer_packet_code_refs'] = code
        representative = prepare_accounts(execution, stage, representative=True)
    catalog = freeze_historical_catalog(execution, row['account_inventory'], stage / 'read-only-catalog.json',
        store=store, source_graph=False, register_only=True, observed_digests=observed)
    execution['archive_catalog_ref'] = catalog
    candidate = {**row, 'execution': execution, 'supersedes_descriptor_group': original}
    draft = stage / 'descriptor.json'
    write(draft, candidate)
    env = _environment(execution['process_environment'], False, source)
    code = [sys.executable, '-s', '-B', str(SCRIPT), '--child', str(draft), str(stage)]
    with (stage / 'child.stderr.log').open('xb') as error_log:
        result = subprocess.run(code, cwd=stage, env=env, stdout=subprocess.PIPE, stderr=error_log,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)
    if result.returncode:
        raise ValueError(f'credential-free child preflight failed: {stage / "child.stderr.log"}')
    counts = json.loads(result.stdout)
    if counts['unique_original_identities'] != len(counts['matched_original_identities']):
        raise ValueError('credential-free comparison missed original account identities')
    receipt = {**counts, 'representative_capture': representative, 'catalog_ref': catalog,
               'observed_digests': sorted(observed), 'started_at': started.isoformat(),
               'finished_at': datetime.now(timezone.utc).isoformat(), 'wall_seconds': perf_counter() - begin}
    path = stage / 'preflight.json'
    write(path, receipt)
    candidate.update(matched_original_identities=counts['unique_original_identities'], original_funded_replays=0,
                     catalog_preflight_ref=reference(path), state='descriptor_ready')
    write(descriptor, candidate)
    return {'item_id': row['item_id'], 'cohort': row['cohort'], 'descriptor_ref': reference(descriptor),
            'preflight_ref': reference(path), 'unique_original_identities': counts['unique_original_identities'],
            'observed_catalog_digests': len(observed)}


def main():
    if sys.argv[1:2] == ['--child']:
        child(*map(Path, sys.argv[2:]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--item')
    parser.add_argument('--cohort')
    args = parser.parse_args()
    inventory, source = args.inventory.resolve(strict=True), args.source.resolve(strict=True)
    if not is_nas(inventory) or 'tests' not in inventory.parts or inventory.name != 'inventory':
        raise ValueError('operator preparation must target an independent engineering NAS inventory')
    from quant_research.adapters.central import CentralStore

    output = inventory / 'execution-ready-v2' / 'adaptive_etf_rotation'
    evidence = inventory / 'aer-modern-catalog-preflight-v2'
    output.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    store = CentralStore()
    originals, code_cache = {}, {}
    failures = 0
    for group, row in rows(inventory, args.item, args.cohort):
        try:
            if group not in originals:
                originals[group] = reference(group)
            result = run_one(row, originals[group], output, evidence, store, source, code_cache)
        except Exception as exc:
            failures += 1
            result = {'item_id': row['item_id'], 'cohort': row['cohort'], 'error': f'{type(exc).__name__}: {exc}'}
        print(json.dumps(result, ensure_ascii=True), flush=True)
    raise SystemExit(bool(failures))


if __name__ == '__main__':
    main()
