"""Use pinned native cohort producers for the supported archival account families."""

from contextlib import contextmanager, nullcontext
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path
import sys

from quant_research.adapters.storage import Snapshot, file_hash, read_json
from quant_research.continuity.contracts import environment_identity, require, verify_provider, verify_ref
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.execution import provider_dependencies

from .historical_native_sources import restore_provider_layout
from .historical_replay_fsta import SCOPED_FSTA_CARRIERS


NATIVE_CARRIERS = {
    'PeriodEMN': {'emn_period_provider.py'},
    'C5PeriodEMN': {'stock_tail_base_provider_v2.py'},
    'PeriodFSTA': {'fsta_period_provider.py', 'source_router.py', 'provider_overlay_v3.py',
                   'c34_fsta_base_dispatch_v3.py', 'combined_first.py', 'associated_scope_provider.py'},
    'PeriodFIRE': {'fire_period_provider_v4.py', 'fire_period_provider_v5.py', 'fire_period_provider_v6.py',
                   'fire_period_provider_c207.py', 'fire_period_provider_c231_v3.py', 'source_carrier_proposed.py',
                   'source_carrier_native197_proposed_v3.py', 'source_carrier_c911_FIRE08_ref.py',
                   'source_carrier_ten_proposed.py', 'fire_annual_entry_v2.py', 'provider.py'},
    'SignalFSTA': {'provider.py'},
}


class NativeCampaign:
    def __init__(self, plan, request, provider, workspace, *, execution=None):
        self.plan, self.request, self.provider, self.workspace = plan, request, provider, workspace
        self.execution = execution or {}
        self.native = self.base = None
        self.module = None

    def _load(self, engine):
        basename = Path(self.provider['entrypoint']['path']).name
        full_cid_fire = basename in ('source_carrier_native197_proposed_v3.py', 'source_carrier_ten_proposed.py')
        if full_cid_fire:
            # This carrier compares file locations after resolving its original
            # adoption references. An identical staged copy takes another path.
            provider = self.provider
        else:
            provider = restore_provider_layout(self.provider, self.execution.get('native_source_layout_ref'), self.workspace)
        if engine == 'PeriodFIRE' and provider.get('dependency_modules'):
            # The original list records import order. Frozen JSON sorts mapping keys,
            # which would otherwise import FIRE overlays before their base modules.
            order = {r['sha256']: index for index, r in enumerate(provider['dependencies'])}
            declared = sorted(provider['dependency_modules'].items(), key=lambda item: order[item[1]['sha256']])
            provider = {**provider, 'dependency_modules': dict(declared)}
        self.effective_provider = provider
        entry = provider['entrypoint']
        require(basename in NATIVE_CARRIERS.get(engine, ()),
                'historical native carrier requires an unrecovered versioned engine', engine=engine)
        verify_provider(provider, self.workspace)
        path = verify_ref(entry, self.workspace)
        name = '_archived_native_' + entry['sha256']
        spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
        require(spec is not None, 'historical native module cannot be loaded')
        module = importlib.util.module_from_spec(spec)
        # Legacy wrappers have fixed, same-directory imports. Verify every listed
        # dependency that those imports can reach at its actual original location.
        config = provider['config']
        entries = [entry, *provider['dependencies']]
        direct_fire = basename in ('fire_period_provider_v4.py', 'fire_period_provider_v5.py', 'fire_period_provider_v6.py')
        if engine == 'PeriodEMN' or direct_fire:
            for ref in entries:
                require(Path(ref['path']).is_file() and verify_ref(ref, self.workspace) == Path(ref['path']).resolve(),
                        'historical native dependency must be restored at its declared layout')
        if engine == 'SignalFSTA':
            require('mandate' in self.request, 'historical SignalFSTA requires the original governing mandate')
            with provider_dependencies(provider, self.workspace, strict=True):
                exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
                self.native = self._signal_fsta(module, config)
        else:
            sys.path.insert(0, str(Path(entry['path']).parent))
            try:
                scoped_fsta = engine == 'PeriodFSTA' and basename in SCOPED_FSTA_CARRIERS
                fsta_relocation = scoped_fsta or basename == 'provider_overlay_v3.py'
                dependencies = nullcontext() if fsta_relocation else provider_dependencies(provider, self.workspace)
                with dependencies:
                    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
                    native_fire = engine == 'PeriodFIRE' and not full_cid_fire
                    if basename in ('emn_period_provider.py', 'fsta_period_provider.py') or native_fire:
                        self.native = self._native_adapter(getattr(module, engine), config, engine)
                    elif basename == 'c34_fsta_base_dispatch_v3.py':
                        self._c34_native(module, config, entry)
                    elif scoped_fsta:
                        from .historical_replay_fsta import restore_scoped_fsta

                        runtime = self.execution.get('fsta_runtime_refs')
                        require(runtime is not None, 'historical FSTA archived calculation modules are required')
                        self.base = restore_scoped_fsta(self.provider, self.request, self.workspace, runtime)
                        self.native = self.base['adapter']
                    elif basename == 'provider_overlay_v3.py':
                        from .historical_replay_fsta import restore_c290

                        with restore_c290(module, provider, self.request, self.workspace) as (candidate, base):
                            self.native, self.base = candidate, base
                    else:
                        self.base = getattr(module, provider['function'])({**self.request, 'config': config,
                                                                         'workspace': str(self.workspace)})
                        self.native = self.base['adapter']
            finally:
                sys.path.pop(0)
        self.module = module
        jobs = [tuple(row) for row in self.plan['account_jobs']]
        require(type(self.native).__name__ == engine and jobs == list(self.native.account_jobs)
                and self.plan['target_directions'] == self.native.target_directions
                and any(spec.to_dict() == self.request['experiment'] for spec in self.native.specs),
                'historical native carrier role selection differs from its plan')

    @contextmanager
    def _c34_sources(self, module):
        continuation = module.c34_continuation_provider_v3
        require(file_hash(continuation.__file__) == '22270bf633eadcebdc9859d8c947d5c50e5cb457cedfdc434f67d5baf4df52e0',
                'unknown original FSTA locked-share source carrier')
        checked = continuation.verify

        def archived(ref):
            path = verify_ref(ref, self.workspace)
            require('bytes' not in ref or path.stat().st_size == ref['bytes'], 'historical C34 source byte count changed')
            return path

        continuation.verify = archived
        try:
            yield continuation
        finally:
            continuation.verify = checked

    def _c34_native(self, module, config, entry):
        candidate = candidate_identity(self.request['experiment'])
        require(entry['sha256'] == '98719db6281a2d2cb81576fd3d001f76acc738986ec0b57f20fb521134e0def3'
                and candidate not in config['legacy_candidate_ids'], 'historical C34 uses another archived dispatch')
        with self._c34_sources(module) as continuation:
            self.native = self._native_adapter(continuation.PeriodFSTA, config['native'], 'PeriodFSTA')
            self.base = module.prepare({**self.request, 'config': config, 'workspace': str(self.workspace)})

    def _signal_fsta(self, module, config):
        from quant_research.adapters import market_inputs
        from quant_research.lanes import fsta, stocks
        from quant_research_signals import aer, equity, fire, holdouts, native, operators, pit, preparation, sector, trend

        reference = config['packet_ref']
        path = verify_ref(reference, self.workspace)
        require(path.stat().st_size == reference['bytes'], 'historical FSTA packet byte count changed')
        packet = read_json(path)
        item = self.request['experiment']['item_id']
        scope = module._scope(packet['scope'])
        require(packet['schema'] == module.SCHEMA and packet['environment'] == environment_identity()
                and scope['lane'] == self.request['lane'] and scope['initial_cash'] == self.plan['initial_cash'],
                'historical FSTA packet, environment or financing differs')
        cohorts = [name for name, window in packet['cohorts'].items() if window == self.request['window']]
        require(len(cohorts) == 1, 'historical FSTA window is not the original cohort')
        for ref in packet['source_refs']:
            verify_ref(ref, self.workspace)
        manifest = verify_ref(packet['snapshot_manifest'], self.workspace)
        snapshot = Snapshot(Path(packet['snapshot_manifest']['path']).parent)
        require(snapshot.identity == packet['snapshot_identity']
                and file_hash(snapshot.root / 'manifest.json') == file_hash(manifest),
                'historical FSTA account snapshot changed')
        view = module.adapter.read_inputs(packet['references'], packet['formats'], packet['limitations'])
        for name, ref in view.references.items():
            require(snapshot.manifest['entries'][name]['sha256'] == ref['sha256'],
                    'historical FSTA signals and account market inputs differ')
        definitions = [spec for spec in packet['specifications'] if spec['definition']['item_id'] == item]
        require(len(definitions) == 1 and definitions[0]['definition'] == self.request['experiment'],
                'historical FSTA candidate differs from its exact archived definition')
        inputs_name = 'quant_research.adapters.market_inputs'
        inputs_sha = definitions[0]['code_files'][inputs_name]
        with self._historical_fsta_market_inputs(inputs_name, inputs_sha, market_inputs):
            specs = (module.specification(definitions[0]),)
            bundles = module.adapter.build_signals(specs, view)
            policy = self.request['mandate'].get('valuation_policy_refs', {}).get(item)
            cfg = {**config, 'cohort': cohorts[0], 'item_id': item, '_approved_policy_ref': policy}
            result = module.SignalFSTA(snapshot, specs, bundles, packet, cfg)
        result.historical_replay_sources = {'frozen_signal_market_inputs': inputs_sha}
        return result

    @contextmanager
    def _historical_fsta_market_inputs(self, name, expected, current):
        if file_hash(current.__file__) == expected:
            yield
            return
        ref = self.execution.get('fsta_market_inputs_ref')
        require(ref and ref['sha256'] == expected, 'historical FSTA signal requires verified frozen market input code')
        path = verify_ref(ref, self.workspace)
        require(path.stat().st_size == ref['bytes'], 'historical FSTA market input code changed size')
        spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
        frozen = importlib.util.module_from_spec(spec)
        package = sys.modules['quant_research.adapters']
        original = sys.modules[name]
        original_attribute = package.market_inputs
        sys.modules[name] = package.market_inputs = frozen
        try:
            exec(compile(path.read_bytes(), str(path), 'exec'), frozen.__dict__)
            yield
        finally:
            sys.modules[name] = original
            package.market_inputs = original_attribute

    def _native_adapter(self, account_type, config, engine):
        item, window = self.request['experiment']['item_id'], self.request['window']
        if engine == 'PeriodFIRE':
            return account_type(config, window, item=item)
        catalog = config['target_catalog_ref']
        records = read_json(verify_ref(catalog, self.workspace))['items']
        groups = {row['group'] for row in records.values() if row['experiment']['item_id'] == item}
        require(len(groups) == 1, 'historical source catalog does not identify a unique native candidate group')
        return account_type(config, window, group=groups.pop(), item_ids=[item])

    def prepare(self, role, engine):
        if self.module is None:
            self._load(engine)
        if role == '__base__':
            if engine == 'SignalFSTA':
                require(self.provider['config']['role'] == 'control' and self.provider['config']['match_experiment'],
                        'historical FSTA real Base is not the original definition-matched control')
                targets, details = self.native.output(self.native.keys[0], 'control')
                return self.native, targets, details
            if self.base is None:
                with provider_dependencies(self.effective_provider, self.workspace):
                    self.base = self.module.prepare({**self.request, 'config': self.effective_provider['config'],
                                                     'workspace': str(self.workspace)})
            return self.base['adapter'], self.base['targets'], dict(self.base['details'])
        require(type(self.native).__name__ == engine, 'historical native role uses an unrecovered account class')
        key, = self.native.keys
        targets, details = self.native.targets(key, self.plan['target_directions'][role])
        return self.native, targets, dict(details)
