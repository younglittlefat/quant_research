"""Freeze real source/specification evidence with the existing archive API."""
import argparse
import ast
from dataclasses import asdict
import json
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime import adapter
from composition_inventory import OUT, ROOT, freeze_json


def archive_readback(root, destination):
    store = CentralStore()
    ref = store.freeze_tree(root)
    manifest = json.loads(store.resolve(ref['sha256']).read_bytes())
    assert manifest['schema'] == 1 and isinstance(manifest['files'], dict)
    restored = store.restore_tree(ref['sha256'], destination)
    for name, obj in manifest['files'].items():
        path = destination/name
        assert path.stat().st_size == obj['byte_size'] and file_hash(path) == obj['sha256']
    return {'bundle': ref, 'restore': restored, 'bytes': sum(x['byte_size'] for x in manifest['files'].values()),
            'schema': 1, 'all_members_sha_and_bytes_verified': True}


def core():
    stage = OUT/'core-freeze/source'
    stage.mkdir(parents=True, exist_ok=False)
    files = adapter.source_identity(shared_preparation=True)
    for name, digest in files.items():
        source = Path(sys.modules[name].__file__)
        relative = source.relative_to(ROOT)
        target = stage/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        assert file_hash(target) == digest
    receipt = archive_readback(stage, OUT/'core-freeze/readback')
    freeze_json(OUT/'core-freeze.json', {**receipt, 'at': datetime.now(timezone.utc).isoformat(),
        'core_files': {k: v for k, v in files.items() if k != 'quant_research_signals.holdouts'},
        'private_extension_before': files['quant_research_signals.holdouts'],
        'inventory_sha256': file_hash(OUT/'inventory.json'),
        'training_passed': 40, 'holdouts_implemented': 0,
        'boundary_tests': '23 passed; tests/test_signal_contracts.py, test_signal_no_tools.py, test_signal_preparation.py',
        'scope': 'Public core immutable for the ten engineering holdouts; only private holdouts.py and engineering recipes may change.'})
    print('core frozen and restored', receipt['bundle']['sha256'], flush=True)


def verify_core():
    frozen = json.loads((OUT/'core-freeze.json').read_bytes())
    current = adapter.source_identity(shared_preparation=True)
    assert {k: v for k, v in current.items() if k != 'quant_research_signals.holdouts'} == frozen['core_files'], 'public core changed after holdout freeze'
    return frozen


def existing_functions_unchanged(before, after):
    def definitions(source):
        return {node.name: ast.dump(node, include_attributes=False) for node in ast.parse(source).body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    original, current = definitions(before), definitions(after)
    changed = [name for name, value in original.items() if current.get(name) != value]
    if changed:
        raise ValueError('frozen private helper changed: '+', '.join(changed))


def verify_frozen_core(path):
    """Check a selected freeze, including existing bodies in the extension file."""
    frozen = json.loads(Path(path).read_bytes())
    current = adapter.source_identity(shared_preparation=True)
    if {k: v for k, v in current.items() if k != 'quant_research_signals.holdouts'} != frozen['core_files']:
        raise ValueError('public core changed after selected freeze')
    previous = Path(path).parent/'core-freeze/readback/src/quant_research_signals/holdouts.py'
    if file_hash(previous) != frozen['private_extension_before']:
        raise ValueError('private helper freeze bytes differ')
    existing_functions_unchanged(previous.read_bytes(), (ROOT/'src/quant_research_signals/holdouts.py').read_bytes())
    return current


def specifications():
    from composition_native import recipe
    from composition_macro import AER, trend_specs
    from composition_validate import LIMITS, spec
    verify_core()
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    records, views = [], {}
    for sample in samples:
        contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
        identity = adapter.fingerprint([contract['references'], contract['formats']])
        if identity not in views:
            views[identity] = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
        view = views[identity]
        if sample['family'].startswith('trend'):
            specs = trend_specs(sample, contract, view)
        elif sample['family'] == 'aer':
            specs = [('all', spec(sample, contract, view, AER[sample['item_id']][0], contract['roles']))]
        else:
            specs = [('all', recipe(sample, contract, view))]
        serialized = []
        for role, definition in specs:
            body = asdict(definition)
            body['mechanism'] = definition.mechanism.__module__+'.'+definition.mechanism.__name__
            body['preparation'] = definition.preparation.__module__+'.'+definition.preparation.__name__
            serialized.append({'role': role, 'spec': body})
        records.append({'item_id': sample['item_id'], 'lane': sample['lane'], 'family': sample['family'],
                        'holdout': sample['holdout'], 'view': identity, 'references': contract['references'],
                        'formats': contract['formats'], 'limitations': LIMITS, 'specs': serialized})
        print(sample['item_id'], 'specification bound', flush=True)
    freeze_json(OUT/'specifications.json', {'schema': 1, 'samples': records,
        'core_freeze_sha256': file_hash(OUT/'core-freeze.json'), 'code_files': adapter.source_identity(shared_preparation=True)})


def batched_specifications():
    from composition_batches import admitted_groups, definitions
    from composition_validate import LIMITS
    verify_core()
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    records = []
    for group in admitted_groups(samples):
        view = adapter.read_inputs(group['references'], group['formats'], LIMITS)
        identity = adapter.fingerprint([group['references'], group['formats']])
        pairs = definitions(group, view)
        for sample in group['samples']:
            serialized = []
            for item, role, definition in pairs:
                if item != sample['item_id']:
                    continue
                body = asdict(definition)
                for field in ('mechanism', 'preparation'):
                    function = getattr(definition, field)
                    body[field] = function.__module__+'.'+function.__name__
                serialized.append({'role': role, 'spec': body})
            records.append({'item_id': sample['item_id'], 'lane': sample['lane'], 'family': sample['family'],
                'holdout': sample['holdout'], 'view': identity, 'references': group['references'],
                'formats': group['formats'], 'limitations': LIMITS, 'specs': serialized})
        print(group['samples'][0]['lane'], len(group['samples']), 'batched specifications bound', flush=True)
    freeze_json(OUT/'specifications-batched.json', {'schema': 1, 'samples': records,
        'core_freeze_sha256': file_hash(OUT/'core-freeze.json'), 'code_files': adapter.source_identity(shared_preparation=True)})


def release(version='release', specifications_file='specifications.json'):
    verify_core()
    assert version.replace('-', '').isalnum() and version.startswith('release'), 'invalid release directory'
    stage = OUT/version/'source'
    stage.mkdir(parents=True, exist_ok=False)
    for source in (ROOT/'src').rglob('*'):
        if source.is_file() and '__pycache__' not in source.parts:
            target = stage/source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    assert specifications_file in ('specifications.json', 'specifications-batched.json')
    shutil.copyfile(OUT/specifications_file, stage/'specifications.json')
    shutil.copyfile(ROOT/'tests/engineering/composition_isolated.py', stage/'composition_isolated.py')
    receipt = archive_readback(stage, OUT/version/'readback')
    freeze_json(OUT/(version+'.json'), {**receipt, 'code_files': adapter.source_identity(shared_preparation=True),
        'specifications_sha256': file_hash(OUT/specifications_file), 'no_tools_directory': not (stage/'tools').exists()})
    print('isolated release frozen and restored', receipt['bundle']['sha256'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['core', 'specifications', 'batched_specifications', 'release', 'verify_core'])
    parser.add_argument('--version', default='release')
    parser.add_argument('--specifications-file', default='specifications.json')
    args = parser.parse_args()
    release(args.version, args.specifications_file) if args.action == 'release' else globals()[args.action]()
