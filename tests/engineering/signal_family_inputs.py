"""Freeze selected existing AER definitions without rebuilding financial inputs."""
import ast
import json
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import runtime_identity
from composition_inputs import aer_contract, object_ref
from composition_inventory import read, freeze_json
from signal_adoption import ROOT, engineering_output, freeze_environment


def freeze_aer_selection(folder, evidence_path, *, item_id, cohort, input_names=None):
    engineering_output(folder)
    environment = freeze_environment()
    evidence = json.loads(Path(evidence_path).read_bytes())
    if evidence['item'] != item_id:
        raise ValueError('selected AER evidence differs')
    matches = [cell for cell in evidence.get('cells', []) if cell['cohort'] == cohort]
    if len(matches) != 1:
        raise ValueError('selected AER cohort must have exactly one evidence cell')
    cell = matches[0]
    store = CentralStore()
    with store.batch_connections():
        material_ref = cell.get('material_ref', evidence.get('material_ref'))
        if material_ref is None:
            candidates = [r for r in cell['source_refs'] if r['path'].endswith('read-material-compact.json')]
            if len(candidates) != 1:
                raise ValueError('original compact material reference missing or ambiguous')
            material_ref = candidates[0]
        material = read(store, material_ref)
        catalog = read(store, material['catalog_ref'])
        original = material['original_definition']
        if 'definition' not in original:
            original = catalog['items'][item_id]
            if original['candidate_id'] != material['original_definition']['candidate_id']:
                raise ValueError('compact material and catalog candidate differ')
        material_cells = [row for row in material['cells'] if row['cohort'] == cohort]
        if len(material_cells) != 1:
            raise ValueError('original material cohort differs')
        result_refs = [r for r in material_cells[0]['source_refs'] if r['path'].endswith('result.json')]
        if len(result_refs) != 1:
            raise ValueError('original account result ambiguous')
        result = read(store, result_refs[0])
        if result['item_id'] != item_id:
            raise ValueError('original result item differs')
        accounts = {}
        for name, row in {**result['accounts'], **result['base_accounts']}.items():
            ref = object_ref(store, {'sha256': row['manifest_sha256']})
            saved = read(store, ref)
            if saved['identity'] != row['identity']:
                raise ValueError('original account identity differs: '+name)
            accounts[name] = {**row, 'tables': saved['tables'], 'manifest_ref': ref}
            for table in ('frozen_targets', 'formation_receipt'):
                saved['tables'][table]['reference'] = object_ref(store, saved['tables'][table])
        sample = {'definition': original, 'material_ref': material_ref,
                  'item_id': item_id, 'cohort': cohort, 'base_targets_ref': material['base_targets_ref'], 'accounts': accounts}
        prepared = aer_contract(store, sample)
        code = object_ref(store, prepared['original_provider']['entrypoint'])
        expected = evidence['original_definition_identity']['original_code_ref']['sha256']
        if code['sha256'] != expected:
            raise ValueError('original generator source differs')
        tree = ast.parse(Path(code['path']).read_bytes())
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'generate')
        args = [a.arg for a in function.args.args]
        if function.args.vararg or function.args.kwarg or function.args.kwonlyargs:
            raise ValueError('explicit generator signature required')
        for name, source in (input_names or {}).items():
            prepared['references'][name] = prepared['references'].pop(source)
            prepared['formats'][name] = prepared['formats'].pop(source)
        if 'calendar' in args and 'calendar' not in prepared['references']:
            prepared['references']['calendar'] = object_ref(store, prepared['original_provider']['config']['calendar_ref'])
            prepared['formats']['calendar'] = {'format': 'json', 'key': 'rows'}
        if set(args)-set(prepared['references']):
            raise ValueError('generator inputs not bound: '+str(set(args)-set(prepared['references'])))
        original_refs = {'code': code, 'material': object_ref(store, material_ref),
                         'result': object_ref(store, result_refs[0]), 'catalog': object_ref(store, material['catalog_ref'])}
        role_map = {}
        for account_role in ('candidate', 'control'):
            raw_receipt = pd.read_parquet(accounts[account_role]['tables']['formation_receipt']['reference']['path'])
            if raw_receipt.role.nunique(dropna=False) != 1:
                raise ValueError('original saved receipt has no unique signal role')
            role = role_map[account_role] = str(raw_receipt.role.iloc[0])
            providers = catalog['items'][item_id]['providers']
            provider = providers.get(role, providers.get(account_role))
            saved = catalog['cohorts'][cohort]['providers'][provider]
            for key in ('target', 'receipt'):
                original_refs[account_role+'_provider_'+('targets' if key == 'target' else 'receipt')] = object_ref(store, saved[key+'_ref'])
    prep = prepared['preparation_parameters']
    contract = {'schema': 1, 'item_id': item_id, 'original_definition': result['design'],
        'inputs': prepared['references'], 'formats': prepared['formats'], 'original_refs': original_refs,
        'accounts': accounts, 'original_roles': role_map, 'indexed_role_mapping': cell['role_mapping'], 'generator_inputs': args,
        'aer_preparation': prep, 'signal_roles': prepared['roles'], 'input_lineage': prepared['lineage'],
        'execution_codes': prep['execution_codes'], 'output_columns': prep['output_columns'],
        'cohort': {**prep['window'], 'name': cohort, 'initial_cash': 50000},
        'environment': environment, 'shared_runtime': runtime_identity(),
        'scope': 'Existing historical generator and saved accounts; no new research or account replay.'}
    target, readback = folder/'freeze', folder/'freeze-readback'
    freeze_json(target/'contract.json', contract)
    (target/'original-evidence-map.json').write_bytes(Path(evidence_path).read_bytes())
    archive = store.freeze_tree(target)
    store.restore_tree(archive['sha256'], readback)
    for name in ('contract.json', 'original-evidence-map.json'):
        if (target/name).read_bytes() != (readback/name).read_bytes():
            raise ValueError('frozen AER readback differs: '+name)
    freeze_json(folder/'freeze-receipt.json', {'schema': 1, 'archive': archive,
                'contract_sha256': file_hash(readback/'contract.json')})
    return {'item_id': item_id, 'cohort': cohort, 'generator_inputs': args,
            'contract': str(target/'contract.json'), 'archive': archive}
