"""Rebuild the two original trend period carriers from their admitted input recipes."""
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
import shutil
import socket
import sys
from tempfile import mkdtemp
from types import MethodType, ModuleType
from unittest.mock import patch
from uuid import uuid4

import pandas as pd

from quant_research.adapters import central
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require, verify_provider, verify_ref
from quant_research.core.experiment import EvidenceError


TREND_CARRIERS = {
    'PeriodTrend': 'trend_period_provider.py',
    'ImportedPeriodTrend': 'imported_trend_period_provider.py',
}


def supports_legacy_trend_carrier(engine, provider):
    entry = provider['entrypoint']
    name = Path(entry['path']).name
    if TREND_CARRIERS.get(engine) == name:
        return True
    from .historical_trend_routers import ANNUAL_ROUTER, C292, C487, GAP_2024

    return ((engine == 'PeriodTrend' and name == 'runtime_carrier.py' and entry['sha256'] == C292)
            or (engine == 'ImportedPeriodTrend' and name == 'source_router.py'
                and entry['sha256'] in (C487, ANNUAL_ROUTER))
            or (engine == 'Gap2024' and name == 'source_router.py' and entry['sha256'] == GAP_2024))


def _module(name, source):
    module = ModuleType(name)
    module.__file__ = str(source)
    exec(compile(source.read_bytes(), str(source), 'exec'), module.__dict__)
    return module


def _stage(source, destination, digest):
    require(not destination.is_symlink(), 'historical trend staging path is not a regular file')
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        temporary = destination.with_name(f'{destination.name}.partial-{uuid4().hex}')
        try:
            shutil.copyfile(source, temporary)
            require(file_hash(temporary) == digest, 'historical archived trend input differs')
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
    require(file_hash(destination) == digest, 'historical staged trend input differs')
    return destination


def _deny_network(*args, **kwargs):
    raise RuntimeError('Archived trend strategy attempted an online connection')


@contextmanager
def _memoized_market(runtime, history):
    """Reuse the original per-symbol row transforms while releasing only the requested dates."""
    from etf_trend_following_v2.src import data_loader

    loader = data_loader.load_single_etf
    market = Path(runtime['root']) / 'new-market'
    require(Path(data_loader.__file__).is_relative_to(runtime['engine']), 'memoized market loaded another native engine')

    @lru_cache(maxsize=2)
    def bind_market(data_dir):
        require(Path(data_dir).resolve() == market.resolve(), 'native replay requested an unpinned market path')

    @lru_cache(maxsize=1024)
    def date(value):
        return pd.Timestamp(value)

    def bounded(symbol, data_dir, start_date, end_date, use_adj):
        bind_market(data_dir)
        require(start_date is not None and end_date is not None, 'native replay requested an unbounded market view')
        key = symbol, use_adj
        if key not in history:
            raw = market / 'etf' / f'{symbol}.csv'
            require(raw.name in runtime['new_market_identity'], 'native replay requested an unpinned symbol', symbol=symbol)
            columns = ['open', 'high', 'low', 'close']
            if use_adj:
                columns += ['adj_' + field for field in columns]
            source = pd.read_csv(raw, usecols=columns)
            # The archived loader validates prices after clipping. On this pinned
            # source every raw row passes its filter, so the per-row transforms commute.
            require(source.gt(0).all().all(), 'native market contains rows which require window-local price filtering', symbol=symbol)
            frame = loader(symbol, data_dir, use_adj=use_adj)
            require(frame.index.is_unique and frame.index.is_monotonic_increasing and frame.index.notna().all(),
                    'native market dates cannot be sliced exactly', symbol=symbol)
            history[key] = frame
        frame = history[key]
        first, last = frame.index.searchsorted(date(start_date)), frame.index.searchsorted(date(end_date), side='right')
        if first >= last:
            raise ValueError(f'{symbol}: No data in date range [{start_date}, {end_date}]')
        return frame.iloc[first:last].copy(deep=True)

    # The legacy loader skips unavailable instruments. Contract failures from
    # this adapter must still fail the account as a whole.
    blockers = []

    def load(symbol, data_dir, start_date=None, end_date=None, use_adj=True):
        try:
            return bounded(symbol, data_dir, start_date, end_date, use_adj)
        except EvidenceError as error:
            blockers.append(error)
            raise

    with patch.object(data_loader, 'load_single_etf', load):
        yield
    if blockers:
        raise blockers[0]


def _replay_deployed(self, targets, details, *, cost, delay, withdrawal, account_id):
    require(not withdrawal and (cost, delay) in ((1., 1), (2., 1), (1., 2)),
            'unsupported historical native trend scenario')
    runtime, boundary, quotes, events, dates = self.replay_inputs
    self.replay_scratch.mkdir(parents=True, exist_ok=True)
    scratch = Path(mkdtemp(prefix=account_id + '-', dir=self.replay_scratch))
    with (patch.object(socket.socket, 'connect', _deny_network),
          patch.object(socket.socket, 'connect_ex', _deny_network),
          patch.object(socket, 'create_connection', _deny_network)):
        run = boundary.load_engine(runtime)
        config = boundary.config_for(runtime, scratch, 'new')
        history = getattr(self, 'replay_market_cache', None)
        market = nullcontext() if history is None else _memoized_market(runtime, history)

        def decide(day, portfolio):
            snapshot = scratch / 'portfolio.json'
            write_json(snapshot, portfolio)
            result = run(config_path=str(config), as_of_date=day, portfolio_snapshot=str(snapshot),
                         dry_run=True, strategy_id=boundary.STRATEGY)
            return boundary.normalize(result)['result']

        with boundary.cached_scans(runtime, 'new'), market:
            tables, _ = self.engine.replay(quotes, events, dates, decide, initial_cash=self.initial_cash,
                                          cost=cost, delay=delay)
    return tables, self.audit(tables, targets, cost)


class LegacyTrendCampaign:
    def __init__(self, plan, request, provider, workspace, output):
        self.plan, self.request, self.provider = plan, request, provider
        self.workspace = Path(workspace)
        self.input_root = Path(output).resolve().parent / 'legacy-trend-inputs'
        self.paths = {}
        self.catalog = self.account = self.base = self.signal = None

    def resolve(self, ref):
        if ref['sha256'] not in self.paths:
            self.paths[ref['sha256']] = verify_ref(ref, self.workspace)
        return self.paths[ref['sha256']]

    def document(self, ref):
        return read_json(self.resolve(ref))

    def _load(self, engine, *, verify_context_refs=True):
        provider = self.provider
        entry = provider['entrypoint']
        require(supports_legacy_trend_carrier(engine, provider),
                'legacy trend source router has no implemented carrier', engine=engine)
        verify_provider(provider, self.workspace)
        if verify_context_refs:
            for ref in provider['reference_refs']:
                self.resolve(ref)
        config = provider['config']
        self.route = None
        if TREND_CARRIERS.get(engine) != Path(entry['path']).name:
            from .historical_trend_routers import DualSourceTrend, GapRiskTrend, RoutedImportedTrend

            routes = {'PeriodTrend': DualSourceTrend, 'ImportedPeriodTrend': RoutedImportedTrend, 'Gap2024': GapRiskTrend}
            self.route = routes[engine](self)
            config = {'catalog_ref': self.route.catalog_ref}
        self.catalog = self.document(config['catalog_ref'])
        item = self.request['experiment']['item_id']
        self.row = self.catalog['items'][item]
        require(self.row['experiment'] == self.request['experiment'],
                'legacy trend catalogue candidate differs from the exact plan')
        window = self.request['window']
        self.cohort, = [key for key, row in self.catalog['cohorts'].items() if row['window'] == window]
        self.period = self.catalog['cohorts'][self.cohort]
        self.original = self.document(self.catalog['native_inputs_ref'])
        self.protocol = self.document(self.catalog['base_protocol_ref'])
        require(self.protocol['cohorts'][self.cohort] == self.plan['delivery_contract']['sessions']
                and self.catalog['account_code_ref']['sha256'] == self.protocol['account_code_ref']['sha256']
                and self.protocol['initial_cash'] == self.plan['initial_cash'],
                'legacy trend Base dates, initial capital or engine differ from the campaign')
        self.gate = self.document(self.period['admission_ref'])
        if self.route is not None:
            bridge, period, imported = self.route.bridge_ref, self.route.period_ref, self.route.imported_ref
        elif engine == 'ImportedPeriodTrend':
            old_config = self.document(self.catalog['previous_native_catalog_ref'])
            old_sources = self.document(old_config['native_inputs_ref'])
            bridge, = [r['local_ref'] for r in old_sources['files'].values()
                       if Path(r['local_ref']['path']).suffix == '.py'
                       and r['local_ref']['sha256'] == self.plan['source_identities']['original_bridge']]
            period, = [r for r in provider['dependencies'] if Path(r['path']).name == 'trend_period_provider.py']
            imported = entry
        else:
            bridge, = [r for r in provider['dependencies'] if Path(r['path']).name == 'trend_provider.py']
            period, imported = entry, None
        require(bridge['sha256'] == self.plan['source_identities']['original_bridge']
                and period['sha256'] == self.plan['source_identities']['period_provider'],
                'legacy trend wrapper sources differ from the planned account')
        layout = self.input_root / 'carriers' / 'tools'
        wrapper = layout / 'research' / 'all-lane-period-coverage-20261006'
        _stage(self.resolve(bridge), layout / 'trend_provider.py', bridge['sha256'])
        ppath = _stage(self.resolve(period), wrapper / 'trend_period_provider.py', period['sha256'])
        primary = _module('trend_period_provider', ppath)
        if imported is not None:
            require(imported['sha256'] == self.plan['source_identities']['imported_period_provider'],
                    'legacy imported trend carrier differs from the planned account')
            path = _stage(self.resolve(imported), wrapper / TREND_CARRIERS[engine], imported['sha256'])
            with patch.dict(sys.modules, {'trend_period_provider': primary}):
                primary = _module('imported_trend_period_provider', path)
        if self.route is not None:
            self.route.bind(primary)
            self.make_account = self.route.make_account
        else:
            account_type = getattr(primary, engine)
            self.make_account = lambda item_id: account_type(config, window, item_id=item_id, cohort=self.cohort)
        self.account = self.make_account(item)
        require(list(self.account.account_jobs) == [tuple(row) for row in self.plan['account_jobs']]
                and self.account.target_directions == self.plan['target_directions']
                and self.account.research_policy['role_mapping'] == self.plan['research_policy']['role_mapping'],
                'legacy trend original role mapping or execution matrix changed')

    def _runtime(self, *, fresh_scans=None, include_archived_scans=True):
        protocol = self.protocol
        frozen = self.document(protocol['runtime_ref'])
        require(frozen['scan_code_sha256'] == protocol['stateful_boundary_ref']['sha256'],
                'legacy trend Base scan code differs from the runtime')
        if fresh_scans is None and include_archived_scans:
            scan_identity = self.document(protocol['scan_identity_ref'])
            require(scan_identity['sha256'] == protocol['scans_ref']['sha256']
                    and scan_identity['runtime_sha256'] == protocol['runtime_ref']['sha256'],
                    'legacy trend Base scan identity differs')
        receipt = self.document(protocol['runtime_archive_ref'])
        require(receipt['status'] == 'passed', 'legacy trend runtime was not read back')
        manifest = self.document(receipt['archive'])
        original_root = Path(frozen['root'])
        assets = {
            (Path(frozen['support']).relative_to(original_root) / name).as_posix(): digest
            for name, digest in frozen['support_identity'].items()
        }
        assets.update({f'new-market/etf/{name}': digest for name, digest in frozen['new_market_identity'].items()})
        rebinding = {}
        for key in ('engine', 'pool', 'configuration', 'support'):
            relative = Path(frozen[key]).relative_to(original_root)
            if key != 'support':
                assets[relative.as_posix()] = frozen[key + '_sha256']
            rebinding[key] = str(self.input_root / 'base-runtime' / relative)
        if fresh_scans is None and include_archived_scans:
            assets.update({'new-scans.parquet': protocol['scans_ref']['sha256'],
                           'new-scans-identity.json': protocol['scan_identity_ref']['sha256']})
        require(all(name in manifest['files'] and manifest['files'][name]['sha256'] == digest
                    for name, digest in assets.items()), 'legacy trend runtime files are absent from the archive inventory')
        root = self.input_root / 'base-runtime'
        missing = {name: digest for name, digest in assets.items() if not (root / name).is_file()}
        resolved = central._evidence_read_store().resolve_many(set(missing.values())) if missing else {}
        for name, digest in assets.items():
            require((root / name).resolve().is_relative_to(root.resolve()),
                    'archived trend runtime path leaves the attempt')
            _stage(resolved.get(digest), root / name, digest)
        if fresh_scans is not None:
            for name, ref in fresh_scans.items():
                _stage(self.resolve(ref), root / name, ref['sha256'])
        runtime = {**frozen, **rebinding, 'root': str(root)}
        boundary = _module('_service_archived_trend_runtime', self.resolve(protocol['stateful_boundary_ref']))
        q = pd.read_parquet(self.resolve(frozen['sources']['quotes']))
        q = q[q.ts_code.isin(protocol['assets'])].copy()
        q.trade_date = pd.to_datetime(q.trade_date)
        events = [event for event in self.document(frozen['sources']['events']) if event['symbol'] in protocol['assets']]
        return runtime, boundary, q, events, protocol['cohorts'][self.cohort]

    def _base(self, *, runtime=None):
        account = self.make_account(None)
        # Bind the true deployed policy to the original account type and audit.
        account.replay = MethodType(_replay_deployed, account)
        account.replay_inputs = self._runtime() if runtime is None else runtime
        account.replay_scratch = self.input_root / 'deployed-accounts'
        account.historical_replay_sources = {
            'deployed_boundary': self.protocol['stateful_boundary_ref']['sha256'],
            'deployed_protocol': self.catalog['base_protocol_ref']['sha256'],
            'deployed_runtime': self.protocol['runtime_ref']['sha256'],
            'deployed_scans': self.protocol['scans_ref']['sha256'],
        }
        targets, details = account.base_targets()
        return account, targets, details

    def prepare(self, role, engine):
        if self.account is None:
            self._load(engine)
        if role == '__base__':
            if self.base is None:
                self.base = self._base()
            return self.base
        from .historical_trend_signals import TrendPeriodSignals

        if self.signal is None:
            self.signal = TrendPeriodSignals(self, engine)
        targets, details = self.signal.prepare(role)
        return self.account, targets, deepcopy(details)
