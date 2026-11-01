"""Recover frozen data references; all B-side transformations live in src."""
import argparse
import ast
import json
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import canonical_hash
from composition_inventory import OUT, read, freeze_json


def object_ref(store, ref):
    path = store.resolve(ref['sha256'])
    return {'path': str(path), 'sha256': ref['sha256'], 'bytes': path.stat().st_size}


def aer_contract(store, sample):
    original = sample['definition']['definition']['candidate']
    cfg = original['config']
    material = read(store, sample['material_ref'])
    catalog = read(store, material['catalog_ref'])
    protocol_ref = {'sha256': 'fe0c5e298dc4c9be111bdd4978a3d4e4dfdbe2e932e2c6cacf7810a2bbb3b061'}
    protocol = read(store, protocol_ref)
    pid = catalog['items'][sample['item_id']]['providers']['candidate']
    saved = catalog['cohorts'][sample['cohort']]['providers'][pid]
    final_prefix = 'aer-period-targets-v10' in saved['target_ref']['path']
    overrides = {}
    lineage = [sample['material_ref'], material['catalog_ref'], protocol_ref]
    for ref in protocol['extensions']:
        name = Path(ref['path']).parent.name
        include = name in ('aer-return-extensions', 'aer-supplementary-inputs', 'aer-period-raw-inputs', 'aer-boundary-period-inputs')
        include |= 'prefix-inputs' in name and (name not in ('aer-cash-prefix-inputs', 'aer-gold-prefix-inputs-v3') or final_prefix)
        if include:
            lineage.append(ref)
            extension = read(store, ref)
            for group in ('input_extensions', 'overrides', 'early_2021_overrides'):
                overrides.update({old: r['extended_ref'] for old, r in extension.get(group, {}).items()})
    refs = {'base': object_ref(store, sample['base_targets_ref'])}
    formats = {'base': {'format': 'parquet'}}
    mapping = {'risk_returns_ref': ('returns', 'parquet', []), 'observed_ref': ('observed', 'parquet', []),
               'pmi_vintages_ref': ('vintages', 'parquet', ['available_at']),
               'semiconductor_vintages_ref': ('records', 'json', []),
               'claims_release_ref': ('releases', 'parquet', ['available_at'])}
    # Other frozen economic input names remain explicit; no old provider runs.
    for key, ref in cfg.items():
        if not isinstance(ref, dict) or 'sha256' not in ref or key in ('batch_result_ref', 'calendar_ref', 'decisions_ref'):
            continue
        effective = overrides.get(ref['sha256'], ref)
        name, fmt, dates = mapping.get(key, (key.removesuffix('_ref'),
                                           'json' if ref['path'].endswith('.json') else 'parquet', []))
        refs[name] = object_ref(store, effective)
        formats[name] = {'format': fmt}
        if dates:
            formats[name]['dates'] = dates
        if key == 'semiconductor_vintages_ref':
            formats[name]['key'] = 'records'
    roles = {}
    for role in ('candidate', 'control'):
        saved_receipt = pd.read_parquet(store.resolve(sample['accounts'][role]['tables']['formation_receipt']['sha256']))
        metadata = {}
        for col in ('role', 'information_clock', 'source_qualified'):
            if col in saved_receipt:
                assert saved_receipt[col].nunique(dropna=False) == 1
                value = saved_receipt[col].iloc[0]
                metadata[col] = value.item() if hasattr(value, 'item') else value
        roles[metadata['role']] = metadata
    return {'references': refs, 'formats': formats, 'lineage': lineage,
            'preparation_parameters': {'execution_codes': cfg['execution_codes'],
                'window': sample['accounts']['candidate']['identity']['account_window'],
                'output_columns': catalog['codes'],
                'implementation': sample['accounts']['candidate']['identity']['implementation_check']['declaration'],
                'receipt_columns': roles},
            'original_provider': original, 'roles': list(roles)}


def trend_contract(store, sample):
    request = sample['request']
    provider = request['trial']['candidate']
    gate = read(store, provider['config']['admission_ref'])
    runtime = read(store, gate['runtime_ref'])
    refs = {name: object_ref(store, ref) for name, ref in {
        'request': sample['files']['request.json'], 'admission': provider['config']['admission_ref'],
        'runtime': gate['runtime_ref'], 'quotes': runtime['sources']['quotes']}.items()}
    formats = {name: {'format': 'parquet' if name == 'quotes' else 'json'} for name in refs}
    return {'references': refs, 'formats': formats,
            'preparation_parameters': {'symbols': provider['config']['symbols']},
            'original_provider': provider, 'roles': ['trend', 'no_trend', 'cash']}


def native_contract(store, sample):
    family = sample['family']
    discovery = json.loads((OUT/'discovery'/(family+'.json')).read_bytes())
    plan_ref = next(r for r in discovery['evidence_refs']
                    if r['path'].replace('\\', '/').endswith('/'+sample['lane']+'/plan.json'))
    plan = read(store, plan_ref)
    if family.startswith('emn'):
        manifest_path = Path('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/stocks/manifest.json')
        domain = 'stocks'
    elif family.startswith('fire'):
        manifest_path = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks/manifest.json')
        domain = 'stocks'
    else:
        manifest_path = OUT.parent/'signal-layer-20261101/inputs/fsta/manifest.json'
        domain = 'fsta'
    manifest = json.loads(manifest_path.read_bytes())
    assert canonical_hash(manifest) == sample['accounts']['candidate']['identity']['sources'][domain]
    # Resolve each selected table through the authoritative catalog, not the
    # local source location. Original market/action evidence remains separate.
    names = {'stocks': ['balance_detail', 'income_detail', 'income', 'cashflow', 'indicator',
                        'eps_supplement', 'formation_features', 'quotes', 'quote_supplement'],
             'fsta': ['raw_daily', 'memberships', 'state', 'shibor', 'daily_basic',
                      'financial_indicator', 'balance_sheet', 'base_targets', 'financial_targets', 'prices']}[domain]
    refs = {name: object_ref(store, manifest['entries'][name]) for name in names if name in manifest['entries']}
    policy = plan['research_policy']
    source = policy.get('provider_ref', policy.get('study_ref'))
    if source is None:
        if 'round9_design_ref' in policy:
            source = read(store, policy['round9_design_ref'])['code_ref']
        else:
            design_ref = next(r for r in discovery['evidence_refs'] if r['path'].endswith('designs.json'))
            source = read(store, design_ref)['code_ref']
    shared = sample['accounts']['candidate']['identity']['computation_files']
    return {'references': refs, 'formats': {k: {'format': 'parquet'} for k in refs},
            'manifest_identity': canonical_hash(manifest), 'manifest_sha256': file_hash(manifest_path),
            'source_ref': source, 'plan_ref': plan_ref, 'plan': plan,
            'shared_source_refs': {k: {'sha256': v} for k, v in shared.items() if k in ('lanes/stocks.py', 'lanes/fsta.py', 'lanes/fire_complements.py')},
            'roles': plan['target_directions'], 'key': plan['strategy_keys'][sample['item_id']]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('family', choices=['aer', 'trend', 'native'])
    args = parser.parse_args()
    store = CentralStore()
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    with store.batch_connections():
        for sample in samples:
            included = sample['family'].startswith(args.family) if args.family != 'native' else sample['family'].startswith(('emn', 'fire', 'fsta'))
            if not included:
                continue
            contract = globals()[args.family+'_contract'](store, sample)
            path = OUT/'inputs'/sample['item_id']/'contract.json'
            freeze_json(path, contract)
            print(sample['item_id'], file_hash(path), list(contract['references']), flush=True)


if __name__ == '__main__':
    main()
