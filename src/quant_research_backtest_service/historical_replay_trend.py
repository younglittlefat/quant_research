"""Restore signal inputs and actual deployed decisions for frozen trend packets."""

from contextlib import contextmanager
from types import MethodType
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import ContentCache, file_hash
from quant_research.continuity.contracts import environment_identity, require, verify_ref
from quant_research.continuity.execution import provider_dependencies
from quant_research.core.experiment import canonical_hash
from quant_research.markets import trend_account
from quant_research_signal_runtime import trend_base, trend_provider

from .historical_trend_packet_code import bound_trend_code, declared_trend_code
from .historical_trend_provider_io import verify_trend_provider


_SOURCE85_PROVIDER = 'bdae8902153ffd5e76113632de773afeb171857108bc2fefb72ff00baca7053e'
CONTROLLED_ENGINE = 'd5a5961ccb365d54d5bed71e719c03db3dbdf4d810260f7c0306752597e8394f'
_REUSABLE_BRIDGE = '2a1555e50da38e4a9c6b2b2e1600470984d62f9facf14e0a73434986e24c7ffa'
_REUSABLE_POLICY = '9bee93edfa515b42e3a56a03889a1a8ca1b17eac266e2d0641f8e11186c9e817'


def _replay_frozen_native(self, targets, details, **kwargs):
    with bound_trend_code(self.historical_signal_code, self.historical_signal_refs, self.workspace):
        if self.historical_market is not None:
            with self.historical_market.bind(self.quotes, self.native_decision):
                return self.historical_native_replay(targets, details, **kwargs)
        return self.historical_native_replay(targets, details, **kwargs)


class _HistoricalMarket:
    """Share account-invariant facts across variants of one byte-pinned Base."""

    def __init__(self):
        self.source = None
        self.market = None
        self.days = ContentCache(64 << 20)

    @contextmanager
    def bind(self, quotes, settings):
        from quant_research.runner import frame_identity
        from quant_research_signal_runtime import trend_deployed as bridge
        from quant_research_signals import trend_deployed as policy

        require(bridge.family_mix_target is policy.family_mix_target,
                'frozen trend bridge imports a different account policy')
        source = canonical_hash({
            'quotes': frame_identity(quotes), 'columns': list(quotes.columns),
            'types': list(map(str, quotes.dtypes)), 'settings': settings,
        })
        if self.source != source:
            market = bridge.prepare_market(quotes, settings['symbols'])
            # The next historical binding may reload the module and its dataclass.
            self.market = market.symbols, market.frames, market.scan_identity
            self.source = source
        market = bridge.PreparedTrendMarket(*self.market)
        effective = bridge.effective_config(settings['config'])
        components = effective['production']['manifest']['family_mix_config']['components']
        momentum = policy.momentum_scores
        cluster = policy.cluster_assignments

        def prepare(input_quotes, symbols):
            require(input_quotes is quotes and tuple(symbols) == market.symbols,
                    'frozen trend market request differs from the bound input')
            return market

        def decide(day, portfolio, *, quotes, symbols, config):
            require(quotes is market and tuple(symbols) == market.symbols and config == settings['config'],
                    'frozen trend decision differs from the bound input')
            frames = bridge.market_frames(market, symbols, day)
            key = source, day
            daily = self.days.get(key)
            if daily is None:
                signals = {c['component_id']: {
                    symbol: int(bridge.native_scan_component(c['strategy'], frame, day, c))
                    for symbol, frame in frames.items()
                } for c in components}
                scores = momentum(frames, day, effective['scoring']['momentum_weights'])
                c = effective['clustering']
                clusters = cluster(frames, window=c['correlation_window'], threshold=c['cut_threshold'],
                                   method=c['linkage_method'])
                daily = signals, scores, clusters
                size = int(scores.memory_usage(index=True, deep=True).sum())
                size += 2048 + 128 * (len(clusters) + sum(map(len, signals.values())))
                self.days.put(key, daily, size)
            signals, scores, clusters = daily
            # The original body still receives this account's actual portfolio.
            with (patch.object(policy, 'momentum_scores', lambda *args: scores.copy(deep=True)),
                  patch.object(policy, 'cluster_assignments', lambda *args, **kwargs: dict(clusters))):
                return bridge.complete_decision(day, portfolio, frames=frames,
                                                component_signals=signals, config=effective)

        with (patch.object(bridge, 'prepare_market', prepare),
              patch.object(bridge, 'decision', decide)):
            yield


class FrozenTrend:
    def __init__(self, packet, candidate_provider, request, workspace, *, output=None, code_refs=None,
                 original_engine_ref=None):
        self.packet, self.request, self.workspace = packet, request, workspace
        self.output = output
        self.code_refs = code_refs or {}
        self.provider_entry = candidate_provider['entrypoint']
        self.account_type = None
        require(packet['schema'] == trend_provider.SCHEMA and packet['environment'] == environment_identity(),
                'historical trend packet or interpreter environment differs')
        self.original_engine_ref = original_engine_ref
        if original_engine_ref is None:
            digest = file_hash(trend_account.__file__)
        else:
            digest = original_engine_ref['sha256']
            original = verify_ref(original_engine_ref, workspace)
            require(digest == CONTROLLED_ENGINE and original.stat().st_size == original_engine_ref['bytes'],
                    'historical trend controlled engine witness differs')
        require(packet['engine'] == {'module': trend_account.__name__, 'sha256': digest},
                'historical trend account engine differs')
        config = candidate_provider['config']
        self.cohort = trend_provider._cohort(packet, config, request['window'])
        self.window = packet['cohorts'][self.cohort]
        require(self.window['roles']['candidate']['definition'] == request['experiment'],
                'historical trend candidate differs from frozen packet')
        for ref in trend_provider._cohort_sources(packet, self.cohort):
            verify_ref(ref, workspace)
        self.code = declared_trend_code(self.window)
        with bound_trend_code(self.code, self.code_refs, workspace) as runtime:
            self.view = runtime.read_inputs(self.window['references'], self.window['formats'], self.window['limitations'])
        self.signals = None

    def prepare(self, provider):
        config = provider['config']
        verify_trend_provider(provider, self.workspace)
        with bound_trend_code(self.code, self.code_refs, self.workspace) as runtime, provider_dependencies(
                provider, self.workspace, strict=True):
            if self.account_type is None:
                self.account_type = trend_provider.SignalTrend
                if self.provider_entry['sha256'] == _SOURCE85_PROVIDER:
                    from .historical_trend_legacy import _module

                    path = verify_ref(self.provider_entry, self.workspace)
                    self.account_type = _module('_archived_source85_signal_provider', path).SignalTrend
            role = config['role']
            if role == 'base':
                result = self._base()
            else:
                result = self._weights(role, config, runtime)
            account = result['adapter']
            account.historical_replay_sources = {**getattr(account, 'historical_replay_sources', {}),
                                                 'signal_preparation_code': canonical_hash(self.code)}
            if self.original_engine_ref is not None:
                require(type(account) is trend_provider.SignalTrend and account.market_engine is trend_account,
                        'historical trend role cannot verify the original account under the current engine')
                account.historical_replay_sources['original_trend_account_engine'] = self.original_engine_ref['sha256']
            return result

    def _base(self):
        require(self.packet.get('deployed_base'), 'historical trend Base has no pinned native decision route')
        source = trend_base.resolve(self.packet['deployed_base'], self.request['experiment'],
                                    self.request['window'], self.workspace)
        require(source == self.window['base_policy'], 'historical trend Base differs from its original route')
        prepared = trend_base.prepare(source, self.packet['scope'], self.workspace, account_type=self.account_type)
        if not source.get('native_decision'):
            self._archived_source85_base(source, prepared['adapter'])
        elif self.code_refs:
            account = prepared['adapter']
            account.historical_native_replay = account.replay
            account.historical_signal_code = self.code
            account.historical_signal_refs = self.code_refs
            account.historical_market = (
                _HistoricalMarket()
                if (self.code.get('quant_research_signal_runtime.trend_deployed') == _REUSABLE_BRIDGE
                    and self.code.get('quant_research_signals.trend_deployed') == _REUSABLE_POLICY)
                else None
            )
            account.historical_replay_sources = {'native_account_replay': file_hash(account.replay.__func__.__code__.co_filename)}
            account.replay = MethodType(_replay_frozen_native, account)
        # Older routes included the experiment SHA in the exact address. Keep both
        # admissible addresses tied to this one original frozen route.
        prepared['previous_source85_route'] = canonical_hash({key: source[key] for key in
            ('route', 'catalog_ref', 'experiment_sha256', 'window')})
        return prepared

    def _archived_source85_base(self, source, account):
        from .historical_trend_legacy import LegacyTrendCampaign, _module, _replay_deployed

        require(source.get('schema') == 'source85_base_v1' and source['route'] in ('native_signal', 'imported')
                and source['prediction'] is None and self.output is not None,
                'historical trend Base has no archived deployed decision runtime')
        archive = LegacyTrendCampaign(None, self.request, None, self.workspace, self.output)
        archive.cohort = source['cohort']
        require(archive.cohort == self.cohort, 'historical trend archived Base changed cohort')
        catalog = archive.document(source['catalog_ref'])
        ref = catalog['base_protocol_ref']
        require(ref['sha256'] == source['base_protocol_sha256'], 'historical trend deployed Base protocol changed')
        archive.protocol = protocol = archive.document(ref)
        runtime, boundary, quotes, events, sessions = archive._runtime()
        require(sessions == account.sessions.strftime('%Y-%m-%d').tolist()
                and protocol['initial_cash'] == account.initial_cash
                and set(protocol['assets']) <= set(account.assets)
                and runtime['sources']['events']['sha256'] == source['references']['events']['sha256'],
                'historical trend archived Base differs in sessions, funding, assets or action source')
        require(catalog['account_code_ref']['sha256'] == protocol['account_code_ref']['sha256'],
                'historical trend archived Base engine changed')
        account.engine = _module('_archived_source85_account', archive.resolve(protocol['account_code_ref']))
        account.replay_inputs = runtime, boundary, quotes, events, sessions
        account.replay_scratch = archive.input_root / 'deployed-accounts'
        account.replay = MethodType(_replay_deployed, account)
        account.historical_replay_sources = {
            'archived_source85_account': protocol['account_code_ref']['sha256'],
            'deployed_boundary': protocol['stateful_boundary_ref']['sha256'],
            'deployed_protocol': ref['sha256'], 'deployed_runtime': protocol['runtime_ref']['sha256'],
            'deployed_scans': protocol['scans_ref']['sha256'],
        }

    def _weights(self, role, config, runtime):
        account = self.account_type(self.packet, self.cohort, self.view, config, self.workspace)
        require(list(self.request['constraints']['assets']) == account.assets,
                'historical trend signal asset universe changed')
        if self.signals is None:
            specs = {name: trend_provider.specification(body) for name, body in self.window['roles'].items()}
            if hasattr(runtime, 'build_signals_once'):
                bundles = runtime.build_signals_once(tuple(specs.values()), self.view)
            else:
                bundles = [runtime.build_signal_once(spec, self.view) for spec in specs.values()]
            self.signals = {name: runtime.legacy_output(bundle, spec.roles[0])
                            for (name, spec), bundle in zip(specs.items(), bundles, strict=True)}
        targets, details = self.signals[role]
        require(pd.DatetimeIndex(details['decisions']).isin(account.sessions).all(),
                'historical trend signal formations leave the cohort')
        return {'adapter': account, 'targets': targets.reindex(account.sessions), 'details': details}
