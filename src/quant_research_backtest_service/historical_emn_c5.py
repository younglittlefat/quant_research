"""Recover the archived C5 tail correction for its registered original stock family."""

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.delivery import candidate_identity
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research.adapters.storage import Snapshot, read_json, write_json

from .historical_aer import _copy_verified, _load_module, _module_binding, _read, _ref, _working_directory


_BASE_ROUTER = ('stock_tail_base_provider_v2.py', '0d20c302d2ad1d7b88cdd401e374c8f891458793b733833c41e9a449c4afd353')
_TAIL_MODEL = ('candidate_tail_prepare.py', 'ed01cff43936e16d79f379fbc234be210a7b6c0da4aff746a64cec787fd9c170')
_LEGACY_DISPATCH = ('emn_period_base_dispatch_v25.py', 'fc52e169e4790cdbc986a68870fbbe71ccbed619b704c31dd9dc56157884c6d7')
_PERIOD_MODEL = ('emn_period_provider.py', 'd83cb8b453c154496f7df397a0b5d6b4e637d099bf205dff940272f4c426a1c0')
_CASH_MODEL = ('provider.py', '1136284c08a6b8759d5dd8b7da153a3787e03fbf7011f0184330ecd15cea4a34')
_SCHEMA = 'backtest_historical_c5_inputs_v1'
_PREPARATION_CONTEXT = ContextVar('archived_c5_input_scope', default=None)


@contextmanager
def c5_input_scope():
    """Share verified immutable market data during sequential operator-only prep."""
    token = _PREPARATION_CONTEXT.set({})
    try:
        with Snapshot.reuse_scope():
            yield
    finally:
        _PREPARATION_CONTEXT.reset(token)


def _matches(ref, source):
    return (Path(ref['path']).name, ref['sha256']) == source


def supports_c5_carrier(engine, provider):
    return engine == 'C5PeriodEMN' and provider['function'] == 'prepare' and _matches(provider['entrypoint'], _BASE_ROUTER)


def _route(provider, request, workspace):
    require(supports_c5_carrier('C5PeriodEMN', provider), 'archived C5 Base router differs')
    require(request['lane'] == 'equity_market_neutral' and request['execution']['initial_cash'] == 1_000_000
            and not request['execution'].get('initial_positions'), 'archived C5 funding differs')
    verify_ref(provider['entrypoint'], workspace)
    binding = provider['config']
    cfg = binding['candidate_config']
    require(_matches(binding['candidate_entrypoint_ref'], _TAIL_MODEL) and _matches(cfg['previous_provider_ref'], _LEGACY_DISPATCH),
            'archived C5 target or prior dispatch code differs')
    verify_ref(cfg['previous_provider_ref'], workspace)
    prior = _read(cfg['previous_definition_ref'], workspace)
    require(prior['entrypoint'] == cfg['previous_provider_ref'], 'archived C5 prior provider changed')
    experiment = request['experiment']
    digest, candidate = canonical_hash(experiment), candidate_identity(experiment)
    dispatch = prior['config']
    choices = [key for key in dispatch if dispatch.get(key + '_design_hashes', {}).get(candidate) == digest]
    require(choices == ['original'], 'archived C5 requires its exact original registered definition')
    sources = dispatch['original']
    catalog = _read(sources['target_catalog_ref'], workspace)
    rows = [(key, row) for key, row in catalog['items'].items() if row['experiment'] == experiment]
    require(len(rows) == 1, 'archived C5 target catalogue changed its complete definition')
    impact = _read(cfg['family_map_ref'], workspace)
    route_rows = [row for row in impact['rows'] if row['family'] == 'original' and row['candidate_id'] == candidate
                  and row['full_definition_sha256'] == digest]
    model_rows = [row for row in impact['family_summary'] if row['family'] == 'original']
    require(len(route_rows) == len(model_rows) == 1 and route_rows[0]['routed_provider'] == 'emn_period_provider'
            and model_rows[0]['adapter_class'] == 'PeriodEMN' and _matches(model_rows[0]['module_ref'], _PERIOD_MODEL),
            'archived C5 family association differs')
    refs = {'tail': binding['candidate_entrypoint_ref'], 'period': model_rows[0]['module_ref']}
    cash = [ref for ref in provider['dependencies'] if _matches(ref, _CASH_MODEL)]
    require(len(cash) == 1 and refs['period'] in provider['dependencies'] and refs['tail'] in provider['dependencies'],
            'archived C5 required account code dependencies differ')
    refs['cash'] = cash[0]
    return sources, rows[0][0], rows[0][1], refs


def freeze_c5_inputs(execution, recipe, destination):
    """Operator-only recovery of the original relative Python source layout on NAS."""
    destination = Path(destination).resolve()
    require(resolved_nas_unc(destination) is not None and any(part.casefold() == 'tests' for part in destination.parts),
            'historical C5 input recovery requires an engineering NAS root')
    from .historical_replay import _load

    workspace, plan, request, _, accounts, *_ = _load(execution)
    provider = plan['delivery_contract']['base_provider']
    require(provider == recipe['original_base_provider']
            and {ref['identity']['engine'] for ref in accounts.values()} == {'C5PeriodEMN'},
            'archived C5 plan uses another true Base or another account class')
    cfg, _, _, old = _route(provider, request, workspace)
    layout = {'tail': 'c5/candidate_tail_prepare.py', 'period': 'carrier/emn_period_provider.py',
              'cash': 'round6-emn/provider.py'}
    recovered = {}
    for key, ref in old.items():
        path = destination.parent / 'code' / layout[key]
        _copy_verified(verify_ref(ref, workspace), path, ref['sha256'])
        recovered[key] = _ref(path)
    body = {'schema': _SCHEMA, 'definition': canonical_hash(request['experiment']), 'code': recovered,
            'snapshot_root': cfg['snapshot_root'], 'snapshot_identity': cfg['source_identity']}
    if destination.exists():
        require(read_json(destination) == body, 'refusing to replace archived C5 inputs')
    else:
        write_json(destination, body)
    return _ref(destination)


class ArchivedC5Campaign:
    def __init__(self, plan, request, provider, workspace, *, execution=None):
        self.plan, self.request, self.provider, self.workspace = plan, request, provider, workspace
        self.execution = execution or {}
        self.native = None
        self.computation_files = {}

    def _load(self):
        request = self.request
        source, key, row, original_refs = _route(self.provider, request, self.workspace)
        descriptor = self.execution.get('c5_inputs_ref')
        require(descriptor is not None, 'archived C5 engineering input recovery is required')
        recovery = _read(descriptor, self.workspace)
        require(recovery['schema'] == _SCHEMA and recovery['definition'] == canonical_hash(request['experiment'])
                and recovery['snapshot_root'] == source['snapshot_root'] and recovery['snapshot_identity'] == source['source_identity'],
                'archived C5 input descriptor differs')
        paths = {}
        for name, ref in original_refs.items():
            staged = recovery['code'][name]
            require(staged['sha256'] == ref['sha256'], 'archived C5 code identity differs', source=name)
            path = verify_ref(staged, self.workspace)
            require(path.stat().st_size == staged['bytes'], 'archived C5 source size differs', source=name)
            paths[name] = path
        require(paths['cash'] == paths['period'].parent.parent / 'round6-emn' / 'provider.py',
                'archived C5 original parent module layout differs')

        with _working_directory(self.workspace):
            period = _load_module('emn_period_provider', paths['period'])
            tail = _load_module('_archived_emn_c5_tail', paths['tail'])
            contexts = _PREPARATION_CONTEXT.get()
            if contexts is not None:
                market_root = Path(source['snapshot_root']).resolve(strict=True)
                snapshot = Snapshot(market_root / 'stocks')
                require(snapshot.identity == source['source_identity'], 'historical C5 market snapshot changed')
                cache_key = (market_root, snapshot.identity, _PERIOD_MODEL[1], _CASH_MODEL[1])
                if cache_key not in contexts:
                    contexts[cache_key] = period.context(source['snapshot_root'])

                def shared_context(root):
                    require(Path(root).resolve() == market_root, 'historical C5 constructor requires another market')
                    return contexts[cache_key]

                period.context = shared_context

            def original_definition(config, experiment):
                require(config == self.provider['config']['candidate_config'] and experiment == request['experiment'],
                        'archived C5 constructor attempted another definition')
                return 'original', source, key, row, period.PeriodEMN

            tail.definition = original_definition
            with _module_binding('emn_period_provider', period):
                self.native, receipt = tail.construct(self.provider['config']['candidate_config'],
                                                       request['experiment'], request['window'])
        require(type(self.native).__name__ == 'C5PeriodEMN' and receipt['family'] == 'original'
                and [str(day.date()) for day in self.native.evaluation_sessions] == self.plan['delivery_contract']['sessions']
                and list(self.native.account_jobs) == [tuple(row) for row in self.plan['account_jobs']]
                and self.native.target_directions == self.plan['target_directions'],
                'archived C5 engine, role matrix or exact cohort calendar changed')
        self.computation_files = {'archived_c5_tail': _TAIL_MODEL[1], 'archived_emn_period': _PERIOD_MODEL[1],
                                  'archived_emn_cash': _CASH_MODEL[1], 'archived_c5_true_base': _BASE_ROUTER[1]}

    def prepare(self, role, engine):
        require(engine == 'C5PeriodEMN', 'archived C5 comparison changed account engine')
        if self.native is None:
            self._load()
        with _working_directory(self.workspace):
            if role == '__base__':
                targets, details = self.native.base_targets()
            else:
                key, = self.native.keys
                targets, details = self.native.targets(key, self.plan['target_directions'][role])
        return self.native, targets, dict(details)
