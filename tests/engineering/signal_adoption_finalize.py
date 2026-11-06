"""Bind the integration to saved golds and a restored src-only release.

The previous fifty golds remain immutable. Rebinding specification source SHAs
here declares a regression on a new implementation, not an unchanged-core claim.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime import adapter
from composition_inventory import OUT as PREVIOUS, ROOT, freeze_json
from composition_release import archive_readback


def validate(manifest, destination):
    from signal_adoption import validate as check
    destination.mkdir(parents=True, exist_ok=False)
    for case in manifest['cases']:
        # FIRE's raw checkpoint is independently restored by the frozen original
        # audit and used in final performance. For this table comparison, reuse
        # its saved intermediate instead of repeating that costly preparation.
        prior = Path(case['contract']).parents[1]/'validation-integrated/result.json'
        raw = case.get('original_requires_actions', False)
        check(case['case'], Path(case['contract']), Path(case['receipt']),
              destination/case['name'], [prior] if prior.exists() else [],
              raw_path=Path(case['raw_contract']) if raw else None,
              raw_receipt=Path(case['raw_receipt']) if raw else None)


def release(manifest, root):
    old = json.loads((PREVIOUS/'specifications-batched.json').read_bytes())
    current = adapter.source_identity(shared_preparation=True)
    records = deepcopy(old['samples'])
    expected = {}
    from composition_benchmark import LANES
    for lane in LANES:
        result = json.loads((PREVIOUS/'benchmark/batched'/(lane+'-1B.json')).read_bytes())
        assert result['status'] == 'passed'
        expected.update(result['signatures'])
    golds = []
    for record in records:
        for entry in record['specs']:
            entry['spec']['code_files'] = {name: current[name] for name in entry['spec']['code_files']}
            roles = entry['spec']['roles']
            signatures = {role: expected[record['item_id']+'/'+(role if entry['role'] == 'all' else entry['role'])]
                          for role in roles}
            golds.append({'item_id': record['item_id'], 'view': record['view'],
                          'original_role': entry['role'], 'signatures': signatures})
    for case in manifest['cases']:
        folder = root/'final-checks'/case['name']
        spec = json.loads((folder/'specifications.json').read_bytes())
        result = json.loads((folder/'result.json').read_bytes())
        assert not result['new_path_legacy_calls_refused']
        assert all(current[name] == digest for name, digest in result['code_files'].items())
        record = spec['samples'][0]
        # The two A197 cohorts admit identical source bytes but different Base
        # windows. Keep their evidence groups distinct without renaming the
        # strategy or changing any SignalSpec input/value binding.
        record['view'] = adapter.fingerprint([record['view'], result['contract_sha256']])
        records.append(record)
        for entry in record['specs']:
            signatures = {role: result['signatures'][role if entry['role'] == 'all' else entry['role']]
                          for role in entry['spec']['roles']}
            golds.append({'item_id': record['item_id'], 'view': record['view'],
                          'original_role': entry['role'], 'signatures': signatures})
    expected_definitions = 50 + len({json.loads(Path(c['contract']).read_bytes())['item_id'] for c in manifest['cases']})
    specification = {'schema': 1, 'samples': records, 'expected_definitions': expected_definitions,
        'shared_preparation': True, 'code_files': current, 'previous_golds_unchanged': True}
    assert len({r['item_id'] for r in records}) == expected_definitions and len(records) == 50+len(manifest['cases'])
    freeze_json(root/'final-specifications.json', specification)
    freeze_json(root/'final-signature-golds.json', {'records': golds,
        'previous_specifications_sha256': file_hash(PREVIOUS/'specifications-batched.json'),
        'new_checks': {case['name']: file_hash(root/'final-checks'/case['name']/'result.json') for case in manifest['cases']}})
    stage = root/'release/source'
    stage.mkdir(parents=True, exist_ok=False)
    for source in (ROOT/'src').rglob('*'):
        if source.is_file() and '__pycache__' not in source.parts:
            target = stage/source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    shutil.copyfile(root/'final-specifications.json', stage/'specifications.json')
    shutil.copyfile(ROOT/'tests/engineering/composition_isolated.py', stage/'composition_isolated.py')
    receipt = archive_readback(stage, root/'release/readback')
    freeze_json(root/'release/receipt.json', {**receipt, 'code_files': current,
        'specifications_sha256': file_hash(stage/'specifications.json'),
        'no_tools_directory': not (stage/'tools').exists(), 'production_installed': False})
    print('release restored', receipt['bundle']['sha256'], flush=True)


def compare(root):
    actual = json.loads((root/'release/isolated.json').read_bytes())
    gold = json.loads((root/'final-signature-golds.json').read_bytes())
    def keyed(records):
        result = {}
        for record in records:
            key = (record['item_id'], record['view'], record['original_role'])
            assert key not in result, 'ambiguous cohort/role record'
            result[key] = record['signatures']
        return result
    assert actual['status'] == 'passed' and actual['legacy_executions'] == 0
    assert keyed(actual['records']) == keyed(gold['records']), 'restored public output differs from original/saved golds'
    freeze_json(root/'release/comparison.json', {'status': 'passed', 'definitions': actual['definitions'],
        'cohort_samples': len(json.loads((root/'final-specifications.json').read_bytes())['samples']),
        'role_payloads_exact': sum(len(r['signatures']) for r in actual['records']),
        'previous_definitions': 50, 'new_definitions': actual['definitions']-50,
        'legacy_executions': 0, 'account_replays': 0,
        'isolated_result_sha256': file_hash(root/'release/isolated.json'),
        'signature_golds_sha256': file_hash(root/'final-signature-golds.json')})
    print(actual['definitions'], 'definitions: restored src-only golds exact', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('validate', 'release', 'compare'))
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_bytes())
    for case in manifest['cases']:
        assert all(file_hash(Path(case[key])) == digest for key, digest in case['file_hashes'].items())
    root = args.manifest.resolve().parent
    if args.action == 'validate':
        validate(manifest, root/'final-checks')
    elif args.action == 'release':
        release(manifest, root)
    else:
        compare(root)


if __name__ == '__main__':
    main()
