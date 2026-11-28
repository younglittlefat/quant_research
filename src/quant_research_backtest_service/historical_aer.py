"""Bind the four archived AER carrier routes to their original account inputs."""

from contextlib import contextmanager
import importlib.util
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
from shutil import copyfileobj
import sys
import uuid

from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.adapters import central
from quant_research.adapters.cas_io import replace_staged_object
from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.models.period_aer_selection import ANNUAL_SHA, FINITE_SHA, require_original_class
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc


_ANNUAL = 'aer_period_provider.py'
_DISPATCH = 'aer_period_base_dispatch.py'
_AVAILABLE = 'aer_available_base_dispatch_v2.py'
_FINITE = 'finite_provider_v3.py'
_ROUTERS = {
    _ANNUAL: ('PeriodAER', ANNUAL_SHA, 'prepare'),
    _DISPATCH: ('PeriodAER', '32549c8ea84d24f1a8d30639fe99abc14be7fc88dc0b54ff6f5a22ef185e2dcb', 'prepare'),
    _AVAILABLE: ('PeriodAER', 'c9334517d7bf88bda5a931b636113f68d6d8bc4bbecd60fd8d2bad51aa32118b', 'prepare'),
    _FINITE: ('FiniteC889PeriodAER', FINITE_SHA, 'prepare_target_dispatch'),
}
AER_NATIVE_ROUTES = {'PeriodAER': frozenset(_ROUTERS), 'FiniteC889PeriodAER': frozenset({_FINITE})}
_ACCOUNT_SOURCE = 'lanes/aer_actual.py'
_SCHEMA = 'backtest_historical_aer_inputs_v1'


def supports_aer_carrier(engine, provider):
    entry = provider['entrypoint']
    name = Path(entry['path']).name
    return name in AER_NATIVE_ROUTES.get(engine, ()) and _ROUTERS[name][1:] == (entry['sha256'], provider['function'])


def _read(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref.get('bytes', path.stat().st_size), 'historical AER source bytes differ')
    return read_json(path)


def _expected_provider(ref, name, workspace):
    require(Path(ref['path']).name == name and ref['sha256'] == _ROUTERS[name][1], 'historical AER route source differs')
    return verify_ref(ref, workspace)


def _original_or_i70(config, candidate, definition):
    for kind in ('original', 'i70'):
        if candidate in config[f'{kind}_design_hashes']:
            require(config[f'{kind}_design_hashes'][candidate] == definition,
                    'historical AER route requires the complete archived experiment', family=kind)
            return config[kind]
    require(False, 'historical AER route has no exact definition', candidate=candidate)


def _route(provider, request, engine, workspace):
    require(supports_aer_carrier(engine, provider), 'unsupported archived AER carrier', engine=engine)
    require(request['lane'] == 'adaptive_etf_rotation' and request['execution']['initial_cash'] == 50000
            and not request['execution'].get('initial_positions'), 'historical AER funding differs')
    entry = provider['entrypoint']
    name = Path(entry['path']).name
    _expected_provider(entry, name, workspace)
    dependencies = provider['dependencies']
    parent = entry if name == _ANNUAL else None
    if parent is None:
        parent_refs = [ref for ref in dependencies if Path(ref['path']).name == _ANNUAL and ref['sha256'] == ANNUAL_SHA]
        require(len(parent_refs) == 1, 'archived AER route has no unique original account parent')
        parent = parent_refs[0]
    parent_path = _expected_provider(parent, _ANNUAL, workspace)
    config = provider['config']
    if name != _ANNUAL:
        definition = canonical_hash(request['experiment'])
        candidate = candidate_identity(request['experiment'])
        if name == _FINITE:
            matches = [row for row in config['finite_routes']
                       if row['candidate_id'] == candidate and row['window'] == request['window']]
            if matches:
                require(engine == 'FiniteC889PeriodAER' and len(matches) == 1 and matches[0]['experiment_sha256'] == definition,
                        'archived C889 route requires the complete original experiment and cohort')
                config = matches[0]['config']
            else:
                previous = config.get('previous_provider')
                require(engine == 'PeriodAER' and previous and Path(previous['entrypoint']['path']).name != _FINITE,
                        'archived C889 route requires the complete original experiment and cohort')
                return _route(previous, request, engine, workspace)
        elif name == _AVAILABLE:
            _expected_provider(config['previous_entrypoint_ref'], _DISPATCH, workspace)
            if request['window'] == config['available_window']:
                require(config['available_design_hashes'].get(candidate) == definition,
                        'historical AER available interval requires the admitted archived definition')
                config = config['available_config']
            else:
                config = _original_or_i70(config['previous_config'], candidate, definition)
        else:
            config = _original_or_i70(config, candidate, definition)
    require(set(config) == {'catalog_ref'}, 'archived AER carrier configuration differs')
    return config, parent_path


def _ref(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': file_hash(path)}


def _copy_verified(source, target, digest):
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        staged = target.with_name(target.name + '.' + uuid.uuid4().hex + '.partial')
        with staged.open('xb') as out, source.open('rb') as original:
            copyfileobj(original, out)
        require(file_hash(staged) == digest, 'historical AER staged source differs', file=str(staged))
        if not target.exists():
            replace_staged_object(staged, target, {})
    require(target.is_file() and file_hash(target) == digest, 'historical AER recovered file differs', file=str(target))


def freeze_aer_inputs(execution, recipe, destination, *, store):
    """Operator preflight. Reuse verified input bytes and write only to the engineering NAS."""
    destination = Path(destination).resolve()
    require(resolved_nas_unc(destination) is not None and any(part.casefold() == 'tests' for part in destination.parts),
            'historical AER input recovery requires an engineering NAS root')
    from .historical_replay import _load

    workspace, plan, request, _, accounts, *_ = _load(execution)
    original = plan['delivery_contract']['base_provider']
    require(original == recipe['original_base_provider'], 'archived AER plan binds another Base')
    engines = {ref['identity']['engine'] for ref in accounts.values()}
    require(len(engines) == 1, 'archived AER comparison contains more than one engine')
    engine = next(iter(engines))
    config, _ = _route(original, request, engine, workspace)
    catalog = _read(config['catalog_ref'], workspace)
    snapshot = Snapshot(Path(catalog['snapshot_root']))
    require(snapshot.identity == catalog['snapshot_identity'], 'archived AER snapshot identity differs')
    cohort = execution['cohort']
    require(catalog['cohorts'][cohort]['window'] == request['window'], 'archived AER source cohort differs')
    engine_digests = {ref['identity']['computation_files'][_ACCOUNT_SOURCE] for ref in accounts.values()}
    require(len(engine_digests) == 1, 'archived AER account source revisions differ within one comparison')
    model_sha = next(iter(engine_digests))
    source = store.resolve(model_sha)
    engine_path = destination.parent / 'engines' / f'{model_sha}.py'
    _copy_verified(source, engine_path, model_sha)
    snapshot_root = destination.parent / 'snapshots' / snapshot.identity
    manifest = snapshot.root / 'manifest.json'
    for entry in snapshot.manifest['entries'].values():
        relative = Path(entry['file'])
        require(not relative.is_absolute() and '..' not in relative.parts,
                'archived AER market member leaves the snapshot root')
        _copy_verified(snapshot.root / relative, snapshot_root / relative, entry['sha256'])
    _copy_verified(manifest, snapshot_root / 'manifest.json', file_hash(manifest))
    require(Snapshot(snapshot_root).identity == snapshot.identity, 'historical AER recovered snapshot differs')
    body = {'schema': _SCHEMA, 'catalog_sha256': config['catalog_ref']['sha256'], 'cohort': cohort, 'engine': engine,
            'engine_ref': _ref(engine_path), 'snapshot_root': str(snapshot_root), 'snapshot_identity': snapshot.identity}
    if destination.exists():
        require(read_json(destination) == body, 'refusing to replace archived AER inputs')
    else:
        write_json(destination, body)
    return _ref(destination)


def freeze_aer_read_catalog(execution, destination, *, store, reuse=None):
    """Freeze exact observed historical reads and original books for this comparison."""
    from .historical_replay import _Accounts, _document, _manifest
    from .historical_replay_catalog import _SCHEMA as read_schema

    destination = Path(destination).resolve()
    require(resolved_nas_unc(destination) is not None and any(part.casefold() == 'tests' for part in destination.parts)
            and not destination.exists(), 'historical AER read catalog requires a fresh engineering NAS path')
    object_root = store.object_path('0'*64).parents[2].resolve()
    objects = {}
    cache = {} if reuse is None else reuse

    class ReadTracker:
        def resolve(self, digest):
            if digest not in objects:
                key = object_root, digest
                if key in cache:
                    path, observed = cache[key]
                    stat = path.stat()
                    require(observed == (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns),
                            'historical source changed across immutable archive preparation', digest=digest)
                else:
                    path = store.resolve(digest).resolve()
                    stat = path.stat()
                    cache[key] = (path, (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
                objects[digest] = {'path': str(path), 'bytes': stat.st_size}
            return Path(objects[digest]['path'])

    with central.read_evidence_operation():
        state = central._EVIDENCE_READ.get()
        previous = state['store']
        state['store'] = ReadTracker()
        try:
            workload = _Accounts(execution)
            lane = workload.plan['lane']
            require(workload.legacy_packet and lane in ('adaptive_etf_rotation', 'equity_market_neutral'),
                    'specialized read catalog requires an archived AER or C5 comparison')
            if lane == 'equity_market_neutral':
                from .historical_emn_c5 import ArchivedC5Campaign, supports_c5_carrier

                provider = workload.plan['delivery_contract']['base_provider']
                engines = {row['identity']['engine'] for row in workload.gold.values()}
                require(engines == {'C5PeriodEMN'} and supports_c5_carrier('C5PeriodEMN', provider),
                        'archived stock comparison is outside the C5 scope')
                workload.legacy = ArchivedC5Campaign(workload.plan, workload.request, provider, workload.workspace,
                                                      execution=execution)
            unique = set()
            for name, original in workload.gold.items():
                if original['account_id'] in unique:
                    continue
                unique.add(original['account_id'])
                workload.by_name(name)
                folder, manifest = _manifest(workload.source_root, original, workload.workspace)
                for item in manifest['tables'].values():
                    filename = item['file']
                    require(Path(filename).name == filename, 'historical AER book leaves its account root')
                    verify_ref({**item, 'path': str(folder / filename)}, workload.workspace)
            _document(execution['economic_review_ref'], workload.workspace)
        finally:
            state['store'] = previous
    write_json(destination, {'schema': read_schema, 'object_root': str(object_root), 'objects': objects})
    return _ref(destination)


@contextmanager
def _working_directory(workspace):
    origin = Path.cwd()
    try:
        os.chdir(workspace)
        yield
    finally:
        os.chdir(origin)


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


@contextmanager
def _module_binding(name, module):
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        yield
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


class ArchivedAERCampaign:
    def __init__(self, plan, request, provider, workspace, *, execution=None):
        self.plan, self.request, self.provider, self.workspace = plan, request, provider, workspace
        self.execution = execution or {}
        self.native = self.base = None
        self.computation_files = {}

    def _load(self, engine):
        config, parent_path = _route(self.provider, self.request, engine, self.workspace)
        source_ref = self.execution.get('aer_inputs_ref')
        require(source_ref is not None, 'historical AER engineering input recovery is required')
        source = _read(source_ref, self.workspace)
        require(source['schema'] == _SCHEMA and source['catalog_sha256'] == config['catalog_ref']['sha256']
                and source['cohort'] == self.execution['cohort'] and source['engine'] == engine,
                'archived AER input descriptor differs from the selected native route')
        catalog = _read(config['catalog_ref'], self.workspace)
        require(source['snapshot_identity'] == catalog['snapshot_identity'], 'archived AER snapshot binding differs')
        engine_ref = source['engine_ref']
        require(engine_ref['sha256'] == self.execution.get('aer_account_source_sha256'),
                'archived AER code revision differs from the original account identity')
        path = verify_ref(engine_ref, self.workspace)
        require(path.stat().st_size == engine_ref['bytes'], 'archived AER model size differs')
        actual_module = 'quant_research.lanes.aer_actual'

        def frozen_snapshot(root):
            require(Path(root) == Path(catalog['snapshot_root']), 'historical AER constructor requests another market')
            result = Snapshot(Path(source['snapshot_root']))
            require(result.identity == catalog['snapshot_identity'], 'historical AER recovered market changed')
            return result

        with _working_directory(self.workspace), _module_binding(actual_module, _load_module(actual_module, path)):
            annual = _load_module('aer_period_provider', parent_path)
            annual.Snapshot = frozen_snapshot
            if engine == 'FiniteC889PeriodAER':
                finite_path = _expected_provider(self.provider['entrypoint'], _FINITE, self.workspace)
                with _module_binding('aer_period_provider', annual):
                    model = _load_module('_archived_finite_aer', finite_path).FiniteC889PeriodAER
            else:
                model = annual.PeriodAER
            cohort, window = source['cohort'], self.request['window']
            item = self.request['experiment']['item_id']
            self.native = model(config, window, item_id=item, cohort=cohort)
            self.base = model(config, window, cohort=cohort)
        require_original_class(self.native)
        require_original_class(self.base)
        require(self.native.specs[0].to_dict() == self.request['experiment'] and self.base.item_id is None
                and self.native.sources == self.base.sources and self.native.sessions.equals(self.base.sessions)
                and [str(day.date()) for day in self.native.sessions] == self.plan['delivery_contract']['sessions']
                and list(self.native.account_jobs) == [tuple(row) for row in self.plan['account_jobs']]
                and self.native.target_directions == self.plan['target_directions'],
                'archived AER candidate, true Base, role matrix or exact cohort calendar changed')
        self.computation_files = {_ACCOUNT_SOURCE: engine_ref['sha256'], 'archived_period_provider': ANNUAL_SHA,
                                  'archived_aer_base_router': self.provider['entrypoint']['sha256']}

    def prepare(self, role, engine):
        if self.native is None:
            self._load(engine)
        require(type(self.native).__name__ == engine, 'archived AER comparison changed account engine')
        with _working_directory(self.workspace):
            if role == '__base__':
                targets, details = self.base.base_targets()
                return self.base, targets, dict(details)
            key, = self.native.keys
            targets, details = self.native.targets(key, self.plan['target_directions'][role])
            return self.native, targets, dict(details)
