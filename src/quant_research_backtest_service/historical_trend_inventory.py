"""Resolve the frozen source graph for one historical trend cohort without reading its books."""

from pathlib import Path

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash

from .historical_replay_catalog import freeze_historical_catalog
from .historical_replay_inventory import _ref, legacy_campaign_execution, trend_native_operator_cell
from .historical_trend_signals import _refs, _replace_refs


class TrendInventory:
    def __init__(self, workspace, preparation_root, store):
        self.workspace, self.prep, self.store = Path(workspace), Path(preparation_root), store
        self.documents = {}

    def descriptor(self, recipe):
        provider = recipe['original_base_provider']
        engine = recipe['account_inventory'][0]['engine']
        name = Path(provider['entrypoint']['path']).name
        if name not in ('trend_period_provider.py', 'imported_trend_period_provider.py'):
            return trend_native_operator_cell(recipe, self.workspace, self.prep, store=self.store)
        result = legacy_campaign_execution(recipe, self.workspace)
        execution = result['execution']
        refs = [*provider['dependencies'], *provider.get('reference_refs', []), provider['entrypoint']]
        config = provider['config']['catalog_ref']
        catalog = self._document(config, refs)
        cohort = recipe['cohort']
        period = catalog['cohorts'][cohort]
        item = catalog['items'][recipe['item_id']]
        protocol = self._document(catalog['base_protocol_ref'], refs)
        frozen = self._document(protocol['runtime_ref'], refs)
        runtime_assets = {frozen[key + '_sha256'] for key in ('engine', 'pool', 'configuration')}
        runtime_assets.update(frozen['support_identity'].values())
        runtime_assets.update(frozen['new_market_identity'].values())
        runtime_assets.update(protocol[key]['sha256'] for key in ('scans_ref', 'scan_identity_ref'))
        refs.extend(protocol[key] for key in ('scans_ref', 'scan_identity_ref', 'stateful_boundary_ref', 'account_code_ref'))
        refs.extend(frozen['sources'].values())
        archive = self._document(protocol['runtime_archive_ref'], refs)
        refs.append(archive['archive'])
        refs.append(catalog['account_code_ref'])
        gate = self._document(period['admission_ref'], refs)
        runtime = self._document(gate['runtime_ref'], refs)
        refs.extend(runtime['sources'].values())
        refs.extend(gate['account_code_refs'])
        original = self._document(catalog['native_inputs_ref'], refs)
        roles = set(item['providers'].values())
        refs.extend(_refs([row for pid, row in period['providers'].items() if pid in roles]))
        if engine == 'PeriodTrend':
            self._standard(catalog, period, item, original, refs)
        else:
            self._imported(catalog, original, recipe, refs)
        path = self.prep / 'authorized-objects' / (canonical_hash(execution) + '.json')
        execution['archive_catalog_ref'] = _ref(path) if path.is_file() else freeze_historical_catalog(
            execution, recipe['account_inventory'], path, store=self.store, source_graph=False, register_only=True,
            source_refs=refs, observed_digests=runtime_assets)
        return {**recipe, **result, 'state': 'descriptor_ready', 'original_funded_replays': 0}

    def _document(self, ref, references):
        references.append(ref)
        digest = ref['sha256']
        if digest not in self.documents:
            self.documents[digest] = read_json(verify_ref(ref, self.workspace))
        return self.documents[digest]

    def _standard(self, catalog, period, item, original, refs):
        manifest = self._document(period['target_manifest_ref'], refs)
        protocol = self._document(manifest['protocol_ref'], refs)
        require(protocol['input_catalog_ref'] == catalog['native_inputs_ref'], 'historical target catalog binding differs')
        gate = self._document(protocol['admission_ref'], refs)
        engine = self._document(gate['runtime_ref'], refs)
        refs.extend(engine['sources'].values())
        refs.extend(gate['account_code_refs'])
        definition, = [row for row in original['items'][item['candidate_id']]['definitions'] if row['trial_id'] == item['trial_id']]
        aliases = {digest: row['local_ref'] for digest, row in original['files'].items()}
        for role in item['providers']:
            provider = definition['candidate'] if role == 'candidate' else definition['controls'][role]
            require(canonical_hash(provider) == item['providers'][role], 'historical trend role provider differs in catalog')
            frozen = _replace_refs(provider, aliases)
            frozen['config']['admission_ref'] = protocol['admission_ref']
            digest = frozen['config']['account_code_ref']['sha256']
            frozen['config']['account_code_ref'], = [ref for ref in gate['account_code_refs'] if ref['sha256'] == digest]
            refs.extend(_refs(frozen))

    def _imported(self, catalog, archive, recipe, refs):
        prior = self._document(catalog['previous_native_catalog_ref'], refs)
        old_sources = self._document(prior['native_inputs_ref'], refs)
        expected = recipe['sources']['original_bridge']
        bridge, = [row['local_ref'] for row in old_sources['files'].values()
                   if row['local_ref']['sha256'] == expected and Path(row['local_ref']['path']).suffix == '.py']
        refs.append(bridge)
        protocol = self._document(archive['protocol_ref'], refs)
        refs.append(protocol['old_tie_projection_ref'])
        while True:
            ref = archive['snapshot_ref']
            snapshot = self._document(ref, refs)
            refs.extend({'path': str(Path(ref['path']).parent / item['file']), 'sha256': item['sha256']}
                        for item in snapshot['entries'].values())
            if 'prior_manifest_ref' not in archive:
                refs.append(archive['source_ref'])
                break
            archive = self._document(archive['prior_manifest_ref'], refs)
