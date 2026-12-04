"""Restore signal inputs and actual deployed decisions for frozen trend packets."""

from types import MethodType

import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity, require, verify_ref
from quant_research.continuity.execution import provider_dependencies
from quant_research.core.experiment import canonical_hash
from quant_research.markets import trend_account
from quant_research_signal_runtime import trend_base, trend_provider

from .historical_trend_packet_code import bound_trend_code, declared_trend_code
from .historical_trend_provider_io import verify_trend_provider


_SOURCE85_PROVIDER = 'bdae8902153ffd5e76113632de773afeb171857108bc2fefb72ff00baca7053e'
CONTROLLED_ENGINE = 'd5a5961ccb365d54d5bed71e719c03db3dbdf4d810260f7c0306752597e8394f'


def _replay_frozen_native(self, targets, details, **kwargs):
    with bound_trend_code(self.historical_signal_code, self.historical_signal_refs, self.workspace):
        return self.historical_native_replay(targets, details, **kwargs)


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
