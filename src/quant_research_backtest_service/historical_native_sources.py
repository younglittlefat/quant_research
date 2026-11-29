"""Restore exact historical provider source layouts under the operator's NAS inputs."""

from pathlib import Path
import os.path
import shutil

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash


def _ref(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': file_hash(path)}


def freeze_native_provider_files(recipe, destination, *, store):
    provider = recipe['original_base_provider']
    files = [provider['entrypoint'], *provider['dependencies']]
    require(all(Path(ref['path']).is_absolute() for ref in files),
            'historical native provider layout can restore only explicit same-tree sources')
    common = Path(os.path.commonpath([str(Path(ref['path']).parent) for ref in files]))
    destination = Path(destination).resolve()
    require(not destination.exists(), 'historical native source restore destination exists')
    approved = []
    for ref in files:
        path = Path(ref['path'])
        source = path if path.is_file() and file_hash(path) == ref['sha256'] else store.resolve(ref['sha256'])
        staged = destination / path.relative_to(common)
        require(staged.resolve().is_relative_to(destination), 'restored historical source leaves its isolated root')
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, staged)
        receipt = _ref(staged)
        require(receipt['sha256'] == ref['sha256'] and receipt['bytes'] == source.stat().st_size,
                'restored historical provider bytes changed')
        approved.append(receipt)
    manifest = destination / 'provider-layout.json'
    write_json(manifest, {'schema': 'historical_native_source_layout_v1', 'provider_sha256': canonical_hash(provider),
                          'entrypoint': approved[0], 'dependencies': approved[1:]})
    return _ref(manifest)


def restore_provider_layout(provider, reference, workspace):
    if reference is None:
        return provider
    path = verify_ref(reference, workspace)
    require(path.stat().st_size == reference['bytes'], 'historical native source layout manifest changed')
    layout = read_json(path)
    require(layout['schema'] == 'historical_native_source_layout_v1'
            and layout['provider_sha256'] == canonical_hash(provider), 'historical native source layout leaves its provider')
    old = [provider['entrypoint'], *provider['dependencies']]
    new = [layout['entrypoint'], *layout['dependencies']]
    require([ref['sha256'] for ref in old] == [ref['sha256'] for ref in new],
            'historical native source layout changes pinned dependency bytes')
    replacement = {original['path']: staged for original, staged in zip(old, new, strict=True)}
    effective = {**provider, 'entrypoint': new[0], 'dependencies': new[1:]}
    if provider.get('dependency_modules') is not None:
        effective['dependency_modules'] = {name: replacement[ref['path']] for name, ref in provider['dependency_modules'].items()}
    return effective


def native_target_source_refs(recipe, workspace):
    """List the frozen source reads made by direct stock, financial-sector and FIRE carriers."""
    config = recipe['original_base_provider']['config']
    ref = config.get('target_catalog_ref')
    if not ref:
        return []
    result = [ref]
    result.extend(config[key] for key in ('base_targets_ref', 'source_control_targets_ref', 'share_exchange_ref')
                  if key in config)
    if exchange := config.get('share_exchange_ref'):
        archived = read_json(verify_ref(exchange, workspace))
        result.extend(archived[key] for key in ('protocol_ref', 'source_ref', 'market_admission_ref'))
    catalog = read_json(verify_ref(ref, workspace))
    if recipe['lane'] == 'financial_sector_tactical_allocation':
        # The FSTA producer preflights the complete frozen catalog input inventory.
        result.extend(catalog.get('files', {}).values())
        return result
    item = recipe['item_id']
    rows = [row for row in catalog['items'].values() if row['experiment']['item_id'] == item]
    if len(rows) > 1 and recipe['lane'] == 'bank_fire_cashflow':
        rows = [row for row in rows if row['candidate_id'] == recipe['candidate_id']]
    require(len(rows) == 1, 'historical native target catalog item is ambiguous', item=item)
    for direction in rows[0]['directions'].values():
        if recipe['lane'] == 'equity_market_neutral':
            tables = direction['tables']
            result.extend(catalog['files'][tables[key]] for key in ('targets', 'receipt'))
            result.extend(direction['original_refs'][key] for key in ('frozen_targets', 'formation_receipt'))
        elif recipe['lane'] == 'bank_fire_cashflow':
            result.extend(direction[key] for key in ('targets_ref', 'receipt_ref') if key in direction)
    return result
