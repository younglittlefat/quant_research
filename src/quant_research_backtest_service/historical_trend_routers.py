"""Recover the admitted prediction/execution split and imported historical routers."""
import socket
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from quant_research.adapters import central
from quant_research.continuity.contracts import require, verify_provider
from quant_research.continuity.delivery import candidate_identity
from quant_research.core.experiment import canonical_hash

from .historical_trend_legacy import _deny_network, _module
from .historical_trend_signals import _period_signal_module, _refs, _replace_refs, _Snapshot


C292 = '4da7063c97923f76ca4ac0bcb09a7a68285e91e0a7eaba1262b4e082277e6d8d'
C487 = 'd7845807791fb09d5936996fa6f5582b340732b054cd02e152c96026411e8053'
ANNUAL_ROUTER = '8eedaa10a2caec790c9af169fd9de99b066d4e91cb0138fabae48c4ee49e628e'
GAP_2024 = '06a8652272ac1f327fe6a7b08ee635b10e26b517638eeadd077eece6f91f794c'


class DualSourceTrend:
    def __init__(self, owner):
        self.owner = owner
        self.config = owner.provider['config']
        self.proposal = owner.document(self.config['proposal_ref'])
        self.proposal_ref = self.config['proposal_ref']
        admission = owner.document(self.config['parent_source_admission_ref'])
        require(admission['status'] == 'passed' and admission['task'] == 'C292'
                and admission['proposal_ref'] == self.proposal_ref,
                'legacy dual-source trend family did not pass parent admission')
        self.catalog_ref = self.proposal['original_catalog_ref']
        self.period_ref = self.proposal['original_period_provider_ref']
        self.bridge_ref = self.proposal['original_execution_bridge_ref']
        self.imported_ref = None
        self.modules = {}

    def bind(self, original):
        owner = self.owner
        entry = owner.provider['entrypoint']
        self.module = _module('_service_c292_paid_carrier', owner.resolve(entry))
        # Resolve the same immutable bytes even when the old checkout is gone.
        self.module.exact = owner.resolve
        self.module.original = lambda proposal: original

    def make_account(self, item):
        return self.module.construct(self.config, self.owner.cohort, item_id=item)

    def signal(self, role):
        owner = self.owner
        job, = [j for j in self.proposal['jobs']
                if (j['item'], j['cohort'], j['role']) == (owner.row['experiment']['item_id'], owner.cohort, role)]
        frozen = owner.document(job['request_ref'])
        config = frozen['config']
        require(frozen['window'] == owner.request['window']
                and frozen['execution']['initial_cash'] == owner.plan['initial_cash']
                and canonical_hash(config) == job['new_config_identity']
                and canonical_hash(frozen['old_config']) == job['original_provider_config_identity'],
                'archived dual-source trend request differs from the admitted role')
        gate = owner.document(config['admission_ref'])
        source = owner.document(gate['runtime_ref'])
        require(source['sources']['quotes'] == self.proposal['execution_quote_ref']
                and config['c237_binding']['prediction_quote_ref'] == self.proposal['prediction_quote_ref'],
                'archived trend sources cross the signal and execution boundary')
        for ref in [*_refs(config), gate['runtime_ref'], *source['sources'].values(),
                    self.bridge_ref, job['entrypoint_ref']]:
            owner.resolve(ref)

        def pinned(ref, workspace):
            require(ref['sha256'] in owner.paths, 'dual-source trend policy requested an unpinned source', path=ref['path'])
            return owner.paths[ref['sha256']]

        entry = job['entrypoint_ref']['sha256']
        request = {**frozen, 'workspace': str(owner.workspace)}
        with (patch.object(central, 'resolve_evidence', pinned),
              patch.object(socket.socket, 'connect', _deny_network),
              patch.object(socket.socket, 'connect_ex', _deny_network),
              patch.object(socket, 'create_connection', _deny_network)):
            if entry not in self.modules:
                self.modules[entry] = _module('_service_c292_signal_' + entry, pinned(job['entrypoint_ref'], None))
            prepared = self.modules[entry].prepare(request)
        prepared['adapter'].preflight(prepared['targets'], prepared['details'])
        details = prepared['details']
        receipt = owner.account.receipt(details['receipt'])
        return prepared['targets'], details['decisions'], receipt, {
            'original_signal_entrypoint': entry, 'original_signal_request': job['request_ref']['sha256'],
            'original_prediction_source': self.proposal['prediction_quote_ref']['sha256'],
            'original_prediction_bridge': config['bridge_ref']['sha256'],
        }


class GapRiskTrend:
    def __init__(self, owner):
        self.owner = owner
        provider = owner.document(owner.provider['config']['gap_provider_ref'])
        verify_provider(provider, owner.workspace)
        self.config = provider['config']
        self.entry = provider['entrypoint']
        self.proposal = owner.document(self.config['proposal_ref'])
        require(self.proposal['window'] == owner.request['window']
                and self.proposal['original_experiment'] == owner.request['experiment']
                and self.proposal['cohort'] == 'cash_start_2024'
                and self.entry['sha256'] == owner.plan['source_identities']['c315_carrier'],
                'archived gap-risk source router leaves its selected annual identity')
        self.period_ref = self.proposal['original_period_provider_ref']
        self.catalog_ref = self.proposal['original_catalog_ref']
        self.bridge_ref, = [ref for ref in provider['dependencies'] if Path(ref['path']).name == 'trend_provider.py']
        self.imported_ref = None
        self.modules = {}

    def bind(self, original):
        source = self.owner.resolve(self.entry)
        self.module = _module('_service_c315_gap_risk', source)
        self.module.exact = self.owner.resolve
        self.module.original = lambda proposal: original
        original_ref = self.module.ref
        self.module.ref = lambda path: self.entry if Path(path) == source else original_ref(path)
        authority = self.module.approval(self.config, self.proposal)
        require(authority is not None, 'archived gap-risk trading source was not admitted')

    def make_account(self, item):
        account = self.module.construct(self.config, self.owner.cohort, item_id=item)
        router = self.owner.provider['entrypoint']['sha256']
        account.sources['c336_router'] = account.session['c336_router'] = router
        return account

    def signal(self, role):
        owner = self.owner
        job, = [record for record in self.proposal['jobs'] if record['role'] == role]
        pid = owner.row['providers'][role]
        original = owner.original
        provider = original['providers'][pid]['original_provider']
        require(job['provider_id'] == pid and canonical_hash(provider) == pid,
                'gap-risk formation differs from its original provider')
        aliases = {sha: row['local_ref'] for sha, row in original['files'].items()}
        config = _replace_refs(provider['config'], aliases)
        config['admission_ref'] = owner.period['admission_ref']
        gate = owner.document(config['admission_ref'])
        config['account_code_ref'], = [ref for ref in gate['account_code_refs']
                                       if ref['sha256'] == config['account_code_ref']['sha256']]
        require(job['source_ref'] == _replace_refs(provider['entrypoint'], aliases)
                and canonical_hash(config) == job['old_config_identity_exact'],
                'archived gap-risk signal identity changed')
        runtime = owner.document(gate['runtime_ref'])
        execution = owner.resolve(runtime['sources']['quotes'])
        require(runtime['sources']['quotes'] == self.proposal['execution_quote_ref'],
                'archived gap-risk execution quote identity changed')
        for ref in [*_refs(config), gate['runtime_ref'], *runtime['sources'].values()]:
            owner.resolve(ref)
        entry = owner.resolve(job['source_ref'])

        def pinned(ref, workspace):
            require(ref['sha256'] in owner.paths, 'gap-risk policy requested an unpinned source', path=ref['path'])
            return owner.paths[ref['sha256']]

        original_read = pd.read_parquet

        def formation_read(path, *args, **kwargs):
            if Path(path) == execution:
                return owner.account.prediction_quotes.copy()
            return original_read(path, *args, **kwargs)

        request = {**owner.request, 'workspace': str(owner.workspace), 'config': config,
                   'constraints': {'assets': gate['ready_symbols']}}
        with (patch.object(central, 'resolve_evidence', pinned),
              patch.object(pd, 'read_parquet', formation_read),
              patch.object(socket.socket, 'connect', _deny_network),
              patch.object(socket.socket, 'connect_ex', _deny_network),
              patch.object(socket, 'create_connection', _deny_network)):
            if entry not in self.modules:
                self.modules[entry] = _module('_service_c315_signal_' + job['source_ref']['sha256'], entry)
            prepared = self.modules[entry].prepare(request)
        details = prepared['details']
        receipt = details['receipt'].copy()
        receipt['c315_prediction_protocol_sha256'] = self.config['source_protocol_ref']['sha256']
        receipt['c315_prediction_quote_sha256'] = self.proposal['prediction_quote_ref']['sha256']
        receipt['c315_source_status'] = 'CODEPREP_pending_parent_SOURCE'
        receipt['source_qualified'] = 0
        return prepared['targets'], details['decisions'], owner.account.receipt(receipt), {
            'original_signal_provider': pid,
            'original_signal_entrypoint': job['source_ref']['sha256'],
            'original_signal_config': job['old_config_identity_exact'],
            'original_prediction_source': self.proposal['prediction_quote_ref']['sha256'],
        }


class RoutedImportedTrend:
    def __init__(self, owner):
        self.owner = owner
        provider = owner.provider
        cid = candidate_identity(owner.request['experiment'])
        window = owner.request['window']
        annual = self.annual_ref = None
        if provider['entrypoint']['sha256'] == ANNUAL_ROUTER:
            config = provider['config']
            annual = owner.document(config['annual_record_ref'])
            if annual['candidate_id'] == cid and annual['job']['window'] == window:
                self.annual_ref = config['annual_record_ref']
                provider = owner.document(config['annual_provider_ref'])
                require(provider['config']['annual_record_ref'] == self.annual_ref and annual['full_annual_phase'],
                        'original annual imported trend provider differs from the selected annual source')
            else:
                provider = owner.document(config['old_provider_ref'])
        if self.annual_ref is None:
            require(provider['entrypoint']['sha256'] == C487, 'unknown imported trend route')
            verify_provider(provider, owner.workspace)
            config = provider['config']
            matches = [job for job in owner.document(config['selected_jobs_ref'])['jobs']
                       if job['candidate_id'] == cid and job['window'] == window]
            require(len(matches) == 1, 'legacy imported trend target window was not chosen by its source router')
            provider = owner.document(config['c477_provider_ref'])
            self.catalog_ref = provider['config']['catalog_ref']
        else:
            self.catalog_ref = annual['catalog_ref']
        verify_provider(provider, owner.workspace)
        for ref in provider['reference_refs']:
            owner.resolve(ref)
        mapped = provider['dependency_modules']
        self.period_ref = mapped['trend_period_provider']
        self.bridge_ref = mapped['original_trend_bridge']
        self.imported_ref = mapped['imported_trend_period_provider']
        self.annual_callback = provider['entrypoint'] if self.annual_ref else None
        self.callback = mapped['c477_source_entry_v2'] if self.annual_ref else provider['entrypoint']
        self.built = None

    def bind(self, original):
        self.original = original
        owner = self.owner
        catalog = owner.catalog
        self.protocol_ref = catalog['signal_native_protocol_ref']
        self.protocol = owner.document(self.protocol_ref)
        require(self.protocol['signal_ref'] == catalog['signal_native_projection_ref']
                and self.protocol['signal_ref'] == owner.plan['research_policy']['signal_native_projection_ref']
                and self.protocol['execution_ref']['sha256'] == owner.plan['source_identities']['quotes'],
                'imported trend signal and execution projection identities differ')
        owner.resolve(self.protocol['signal_ref'])
        owner.resolve(self.protocol['execution_ref'])
        owner.document(self.protocol['actions_ref'])

    def make_account(self, item):
        owner = self.owner
        account = self.original.ImportedPeriodTrend({'catalog_ref': self.catalog_ref}, owner.request['window'],
                                                      item_id=item, cohort=owner.cohort)
        account.sources.update(signal_native_projection=self.protocol['signal_ref']['sha256'],
                               signal_native_protocol=self.protocol_ref['sha256'],
                               signal_native_callback=self.callback['sha256'])
        if self.annual_ref:
            account.sources.update(annual_2021_catalog=self.catalog_ref['sha256'],
                                   annual_2021_callback=self.annual_callback['sha256'])
        return account

    def signal(self, role):
        if self.built is None:
            owner = self.owner
            snapshot = _Snapshot(owner, owner.original['snapshot_ref'])
            source = self.protocol['original_formula_ref']
            require(source == owner.original['source_ref'], 'imported trend original formula SHA changed')
            module = _period_signal_module(owner.resolve(source), owner.request['window'])
            quote_projection = pd.read_parquet(owner.resolve(self.protocol['signal_ref']))

            class Overlay:
                root = snapshot.root

                def table(self, name):
                    return quote_projection.copy() if name == 'etf_quotes' else snapshot.table(name)

            self.built = module.targets, module.build(Overlay())
        producer, features = self.built
        formula = self.owner.row['experiment']['formula_key'].split(':')[1]
        direction = {'candidate': 1, 'control': 0, 'reverse': -1}[role]
        return (*producer(features, 'trend_following', formula, direction=direction), {
            'original_signal_entrypoint': self.protocol['original_formula_ref']['sha256'],
            'original_signal_snapshot': self.owner.original['snapshot_ref']['sha256'],
            'original_signal_projection': self.protocol['signal_ref']['sha256'],
            'original_signal_protocol': self.protocol_ref['sha256'],
        })
