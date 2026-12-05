"""Recompute funded historical books against the original registered comparison."""

from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
from time import perf_counter, process_time

import pandas as pd

from quant_research import runner
from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.continuity.contracts import environment_identity, require, verify_ref
from quant_research.continuity.execution import prepare, provider_scope
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.representative import compare_account_tables
from quant_research.core.evaluation import paired_metrics, session_returns
from quant_research.core.experiment import canonical_hash


SCHEMA = 'historical_campaign_replay_v1'
LEGACY_SCHEMA = 'historical_legacy_campaign_replay_v1'
LIVE_COST_EXECUTION_FIELDS = frozenset(('cost_policy', 'baseline_run_id', 'baseline_plan_sha256',
                                       'baseline_artifact_sha256', 'live_cost_catalog_ref', 'trend_original_engine_ref'))


def _document(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref['bytes'], 'historical reference byte count changed')
    return read_json(path)


def _load(execution):
    require(execution['schema'] in (SCHEMA, LEGACY_SCHEMA), 'unknown historical replay schema')
    workspace = Path(execution['workspace']).resolve(strict=True)
    plan, workload, result = (
        _document(execution[key], workspace)
        for key in ('plan_ref', 'workload_ref', 'result_ref')
    )
    plan_id = canonical_hash(plan)
    item = workload['item_id']
    comparison = execution['comparison_id']
    require(workload['plan_id'] == result['plan_id'] == plan_id
            and result['item_id'] == item and result['status'] == 'completed'
            and result['delivery_comparison_id'] == comparison == f'campaign:{plan_id}:{item}',
            'historical campaign documents identify different comparisons')
    binding = plan['delivery_contract']
    window = {'start': binding['sessions'][0], 'end': binding['sessions'][-1]}
    if execution['schema'] == LEGACY_SCHEMA:
        require('evaluation_inputs' not in plan, 'provider campaign cannot use the historical native carrier')
        definitions = [e for e in plan['experiments'] if e['item_id'] == item]
        require(len(definitions) == 1, 'historical native campaign candidate definition is ambiguous')
        request = {'lane': plan['lane'], 'window': window, 'execution': {'initial_cash': plan['initial_cash']},
                   'experiment': definitions[0]}
        if mandate_ref := execution.get('mandate_ref'):
            recovered = _document(mandate_ref, workspace)
            require(recovered['schema'] == 'backtest_historical_mandate_v1', 'historical mandate schema differs')
            mandate = recovered['alternatives'][0]['version']['mandate']
            require(canonical_hash(mandate) == binding['mandate_sha256']
                    and mandate['benchmarks'][binding['base_role']] == binding['base_provider']
                    and mandate['execution']['initial_cash'] == plan['initial_cash'],
                    'historical governing mandate differs from the registered input policy')
            request.update(mandate=mandate, execution=mandate['execution'], constraints=mandate['constraints'])
        providers = {}
    else:
        request_bundle = _document(execution['request_ref'], workspace)
        request, providers = request_bundle['request'], request_bundle['providers']
        inputs = plan['evaluation_inputs']
        require(set(inputs['roles']) == set(providers)
                and inputs['providers'] == {key: canonical_hash(value) for key, value in providers.items()}
                and canonical_hash(request['mandate']) == inputs['mandate_sha256']
                and request['mandate']['target'] == binding['base_role']
                and request['lane'] == plan['lane'] and request['window'] == window
                and request['execution']['initial_cash'] == plan['initial_cash'],
                'historical provider, Base, cohort or capital differs from its plan')
    native, bases = workload['native_accounts'], workload['base_accounts']
    current_native = native
    if recovery := plan.get('execution_recovery_ref'):
        from quant_research.continuity.campaign_recovery import validate_inventory

        validate_inventory(recovery, plan, workload, workspace, None)
        current_native = workload['current_native_accounts']
    jobs = {name: (role, cost, delay, withdrawal) for name, role, cost, delay, withdrawal in plan['account_jobs']}
    require(len(jobs) == len(plan['account_jobs']) and set(jobs) == set(native)
            and set(bases) == {'base:' + name for name, (role, *_) in jobs.items() if role == 'candidate'}
            and set(native) == set(result['accounts']) and set(bases) == set(result['base_accounts'])
            and workload['base_equivalences'] == result['base_equivalences'],
            'historical account inventory is incomplete')
    role_inputs = {name: details[0] for name, details in jobs.items()}
    preparation_refs = {**current_native, **bases}
    for name, reference in bases.items():
        alias = workload['base_equivalences'].get(name)
        if alias is None:
            role_inputs[name] = '__base__'
        else:
            native_name = alias['native_role']
            require(reference == native[native_name], 'historical true Base alias changed')
            prepared = alias['prepared_identity']
            require(prepared['computation_files']['provider'] == canonical_hash(binding['base_provider'])
                    and {key: value for key, value in prepared.items() if key != 'computation_files'}
                    == {key: value for key, value in current_native[native_name]['identity'].items() if key != 'computation_files'},
                    'historical Base alias does not bind the authoritative Base')
            role_inputs[name] = role_inputs[native_name]
            preparation_refs[name] = current_native[native_name]
    accounts = {**native, **bases}
    gold = {**result['accounts'], **result['base_accounts']}
    source_root = Path(execution['original_account_root']).resolve()
    for name, reference in accounts.items():
        identity = reference['identity']
        _, cost, delay, withdrawal = jobs[name.removeprefix('base:')]
        require(canonical_hash(identity) == reference['account_id'] == gold[name]['account_id']
                and identity == gold[name]['identity'] and identity['initial_cash'] == plan['initial_cash']
                and (identity['cost'], identity['delay'], identity['withdrawal']) == (cost, delay, withdrawal)
                and gold[name]['audit']['status'] == 'passed',
                'historical account reference differs from its planned role', role=name)
    return workspace, plan, request, providers, accounts, gold, role_inputs, source_root, preparation_refs


def _read_original_manifest(root, original, workspace):
    folder = root / 'accounts' / original['account_id']
    path = verify_ref({'path': str(folder / 'manifest.json'), 'sha256': original['manifest_sha256']}, workspace)
    manifest = read_json(path)
    require(manifest['identity'] == original['identity'], 'historical manifest changed account identity or audit')
    return folder, manifest


def _manifest(root, original, workspace):
    folder, manifest = _read_original_manifest(root, original, workspace)
    require(manifest['audit'] == original['audit'], 'historical manifest changed account identity or audit')
    return folder, manifest


def _frozen_frame(folder, manifest, table, workspace):
    from hashlib import sha256

    ref = manifest['tables'][table]
    require(Path(ref['file']).name == ref['file'], 'historical table path leaves the account')
    path = folder / ref['file']
    if not path.is_file():
        path = verify_ref({**ref, 'path': str(path)}, workspace)
    payload = path.read_bytes()
    require(sha256(payload).hexdigest() == ref['sha256'], 'historical frozen table bytes changed', table=table)
    value = pd.read_parquet(BytesIO(payload))
    require(len(value) == ref['rows'] and list(value.columns) == ref['columns'],
            'historical frozen table schema changed', table=table)
    return value


def logical_account(name, plan):
    """Decode the original job's semantic role and scenario, including older names."""
    native = name.removeprefix('base:')
    _, role, cost, delay, withdrawal = next(row for row in plan['account_jobs'] if row[0] == native)
    suffix = native.removeprefix(role).lstrip(':_') if native.startswith(role) else ''
    scenario = suffix or ('normal' if native == role else f'cost_{cost:g}_delay_{delay}_withdrawal_{int(withdrawal)}')
    return ('base:' + role if name != native else role), scenario


def _fire_account(provider, request, workspace):
    # This mode starts at the original formation output. It leaves the original
    # feature/strategy compute out of both replay and the corresponding timing.
    from quant_research_signal_runtime.fire_provider import Context, SignalFire

    packet = _document(provider['config']['packet_ref'], workspace)
    require(packet['environment'] == environment_identity(), 'historical FIRE interpreter environment differs')
    frozen = packet['cohorts'][provider['config']['cohort']]
    require(frozen['window'] == request['window'], 'historical FIRE packet calendar changed')
    for ref in [*frozen['snapshot_manifests'].values(), *packet['source_refs']]:
        verify_ref(ref, workspace)
    context = Context(frozen['snapshot_root'], initial_cash=request['execution']['initial_cash'])
    account = (SignalFire.from_coherent_source(context, frozen['window'], frozen['account_source'], workspace)
               if frozen.get('account_source') else SignalFire(context, **frozen['window']))
    require(account.sources == frozen['source_identities'], 'historical FIRE market inputs changed')
    if base := frozen.get('deployed_base'):
        for name, ref in base.items():
            if name.endswith('_ref'):
                verify_ref(ref, workspace)
        account.sources['deployed_i9a3_targets'] = base['targets_ref']['sha256']
        account.session['deployed_i9a3_source'] = base['source_ref']['sha256']
    context.snapshot('stocks').frames.clear()
    context.objects.clear()
    return account


def _aer_account(provider, request, workspace, targets, details, *, historical_code=None):
    from quant_research.lanes import aer_actual
    from quant_research_signal_runtime import aer_provider
    from .historical_aer_packet import native_prefix_runtime

    packet = _document(provider['config']['packet_ref'], workspace)
    require(packet['schema'] == aer_provider.SCHEMA and packet['environment'] == environment_identity(),
            'historical AER packet or interpreter environment differs')
    frozen = packet['cohorts'][provider['config']['cohort']]
    require(frozen['window'] == request['window'], 'historical AER packet calendar changed')
    for ref in [*frozen['dependencies'], *packet['source_refs']]:
        verify_ref(ref, workspace)
    config = frozen['base_config']
    base_request = {**request, 'config': config, 'workspace': str(workspace)}
    prefix_sources = {}
    if config.get('native_base_ref'):
        with native_prefix_runtime(config, workspace, historical_code) as prefix_sources:
            prepared = aer_actual.prepare(base_request, prefix_loader=aer_provider._native_prefixes,
                                          calendar_loader=aer_provider._native_calendar)
    else:
        prepared = aer_actual.prepare(base_request)
    require(prepared['sessions'].equals(targets.index), 'historical AER targets leave the official calendar')
    schema = frozen.get('account_schema')
    if schema is not None:
        columns = list(aer_provider._account_schema(schema, prepared['targets'].rename_axis(None),
            prepared['details']['receipt'], prepared['adapter'].snapshot, workspace)['columns'])
    elif config.get('native_base_ref'):
        schema = {'schema': 'aer_native_account_schema_v1', 'native_base_ref': config['native_base_ref']}
        columns = list(prepared['targets'].columns)
    if schema is not None:
        serialized = {**prepared, 'targets': targets, 'details': details}
        schema_info = {'columns': columns, 'omitted_receipt_fields': []}
        prepared = aer_provider._serialize_account(serialized, schema, schema_info, config, base_request, base=False)
        require(prepared['source_preflight']['execution_inputs_ready'], 'historical AER execution marks are incomplete')
    if prefix_sources:
        prepared['adapter'].historical_replay_sources = prefix_sources
    return prepared['adapter']


class _Accounts:
    def __init__(self, execution, output=None, *, original_tables=None, trend_original_engine_ref=None):
        self.execution = execution
        (self.workspace, self.plan, self.request, self.providers, self.accounts, self.gold,
         self.role_inputs, self.source_root, self.preparation_refs) = _load(execution)
        self.prepared = {}
        self.trend_original_engine_ref = trend_original_engine_ref
        self.computation_file_sets = {}
        self.output = output
        self.original_frame = _frozen_frame if original_tables is None else original_tables.frame
        self.legacy = None
        self.fire = None
        self.fsta08 = None
        self.emn56 = None
        self.legacy_packet = execution['schema'] == LEGACY_SCHEMA
        self.engines = {ref['identity']['engine'] for ref in self.accounts.values()}
        self.fire_account = None
        modern = not self.legacy_packet and bool(self.providers)
        packet_roles = modern and all(p['config'].get('packet_ref') for p in self.providers.values())
        self.fire_packet = packet_roles and self.plan['lane'] == 'bank_fire_cashflow' and self.engines == {'SignalFire'}
        self.aer_account = None
        self.aer253 = None
        self.aer_packet = packet_roles and self.plan['lane'] == 'adaptive_etf_rotation' and self.engines == {'ActualDailyETF'}
        self.trend = None
        self.trend_packet = packet_roles and self.plan['lane'] == 'trend_following' and self.engines == {'SignalTrend'}
        require(trend_original_engine_ref is None or self.trend_packet,
                'the controlled historical engine witness requires a frozen trend signal packet')
        self.emn_source = None
        self.fsta_recovery = None
        if 'independent_signal_source_ref' in execution:
            if self.aer_packet or (self.legacy_packet and self.engines == {'PeriodAER'}):
                from .historical_aer253 import RebuiltGoldAllocation
                self.aer253 = RebuiltGoldAllocation(execution, self.plan, self.workspace)
            elif self.legacy_packet and self.engines == {'PeriodEMN'}:
                from .historical_emn56 import RebuiltEMN56
                self.emn56 = RebuiltEMN56(execution, self.plan, self.workspace)
            elif self.legacy_packet and self.engines == {'PeriodFSTA'}:
                from .historical_fsta08 import RebuiltSectorFormations

                self.fsta08 = RebuiltSectorFormations(execution, self.plan, self.gold, self.role_inputs, self.workspace)
            else:
                require(self.fire_packet or (self.legacy_packet and self.engines == {'PeriodFIRE'}),
                        'Independent FIRE formations require the original FIRE account carrier')
                from .historical_fire53 import ITEM as FIRE53_ITEM

                if 'fire_reserve_exact' in execution:
                    from .historical_fire_reserve import RebuiltFormations
                elif execution['comparison_id'].endswith(':' + FIRE53_ITEM):
                    from .historical_fire53 import RebuiltFormations
                else:
                    from .historical_fire68 import RebuiltFormations
                self.fire = RebuiltFormations(execution, self.plan, self.gold, self.workspace)
        self.formation_proof = self.fire or self.fsta08 or self.emn56 or self.aer253
        if self.plan.get('execution_recovery_ref'):
            from .historical_fsta_recovery import CHILD_COMPARISON, OriginalFSTARecovery

            if execution['comparison_id'] == CHILD_COMPARISON:
                self.fsta_recovery = OriginalFSTARecovery(execution, self.plan, self.workspace, self.gold)

    def original_manifest(self, name):
        original = self.gold[name]
        # Seven reused control books in each of these three original deliveries carried
        # the full engine checks in the account manifest and only the persisted audit in the result.
        if (self.fsta08 is not None and self.fsta08.item == 'FSTA09-03'
                and self.role_inputs[name] in {'control', 'bank', 'financial', 'direct_parent'}):
            folder, manifest = _read_original_manifest(self.source_root, original, self.workspace)
            checks = _checked_account_audit(self.plan['lane'], original['audit'], manifest['audit'], manifest['audit'], name)
            return folder, manifest, {'original_recovery_views': checks} if checks else {}
        if (self.fsta08 is not None and self.execution['cohort'] in {'cash_start_2020','cash_start_2021','cash_start_2026'}
                and self.role_inputs[name] in {'control','financial','bank'}):
            folder, manifest = _read_original_manifest(self.source_root, original, self.workspace)
            checks = _checked_account_audit(self.plan['lane'], original['audit'], manifest['audit'], manifest['audit'], name)
            require('in_flight_fsta_integrity_sha256' in checks, 'FSTA08 archived dual audit views differ', role=name)
            return folder, manifest, {'original_recovery_views':checks}
        if self.fsta_recovery is not None:
            from .historical_fsta_recovery import SAVED_ROLE

            if name in SAVED_ROLE:
                folder, manifest = _read_original_manifest(self.source_root, original, self.workspace)
                return folder, manifest, {'original_recovery_views': self.fsta_recovery.audit_views(name, manifest)}
        if 'fire_reserve_exact' in self.execution:
            from .historical_fire_reserve import original_audit_view

            folder, manifest = _read_original_manifest(self.source_root, original, self.workspace)
            manifest, recovery = original_audit_view(self.execution, name, original, manifest)
            return folder, manifest, recovery
        if self.plan['lane'] == 'financial_sector_tactical_allocation' and original['identity']['engine'] == 'PeriodFSTA':
            folder, manifest = _read_original_manifest(self.source_root, original, self.workspace)
            checks = _checked_account_audit(self.plan['lane'], original['audit'], manifest['audit'], manifest['audit'], name)
            return folder, manifest, {'original_recovery_views': checks} if checks else {}
        folder, manifest = _manifest(self.source_root, original, self.workspace)
        return folder, manifest, {}

    def preflight_original_audits(self):
        """Reject an already inconsistent frozen FSTA book before funding accounts."""
        if self.plan['lane'] != 'financial_sector_tactical_allocation':
            return
        seen = set()
        for name, original in self.gold.items():
            account_id = original['account_id']
            if account_id not in seen:
                self.original_manifest(name)
                seen.add(account_id)

    def trend_market_reuse(self):
        for row in self.prepared.values():
            market = getattr(row['adapter'], 'historical_market', None)
            if market is not None:
                return {'trend_market_reuse': {'daily_hits': market.days.hits, 'daily_misses': market.days.misses}}
        return {}

    def formation_scope(self):
        if self.aer253 is not None:
            return 'reconstructed_formation', 'independent_gold_allocation_five_directions_original_base'
        if self.emn56 is not None:
            return 'reconstructed_formation', 'independent_emn56_four_directions_original_base_targets'
        if self.fsta08 is not None:
            return 'reconstructed_formation', ('independent_fsta08_and_membership_base'
                    if self.fsta08.item == 'FSTA08-04' else 'independent_fsta09_and_membership_base')
        if self.fire is not None:
            return 'reconstructed_formation', self.fire.formation_source
        if self.fire_packet or self.aer_packet:
            return 'frozen_formation', 'original_account_formation_tables'
        if self.legacy_packet and self.engines and self.engines <= {
                'PeriodAER', 'FiniteC889PeriodAER', 'PeriodEMN', 'C5PeriodEMN', 'PeriodFIRE', 'PeriodFSTA'}:
            return 'frozen_formation', 'archived_provider_formations'
        if self.trend_packet or (self.legacy_packet and self.plan['lane'] == 'trend_following'):
            return 'frozen_provider', 'regenerated_signals_and_native_deployed_base'
        if self.engines in ({'SignalFSTA'}, {'SignalEMN'}):
            return 'frozen_provider', 'regenerated_provider_signals'
        return 'frozen_provider', 'original_provider_preparation'

    def by_name(self, name, *, check_target_coverage=True):
        original = self.gold[name]
        reference = self.preparation_refs[name]['identity']
        key = self.role_inputs[name]
        provider = self.plan['delivery_contract']['base_provider'] if self.legacy_packet or key == '__base__' else self.providers[key]
        if self.legacy_packet:
            if self.legacy is None:
                if self.plan['lane'] == 'trend_following':
                    from .historical_trend_legacy import LegacyTrendCampaign

                    self.legacy = LegacyTrendCampaign(self.plan, self.request, provider, self.workspace, self.output)
                elif self.plan['lane'] == 'adaptive_etf_rotation':
                    from .historical_aer import ArchivedAERCampaign

                    self.legacy = ArchivedAERCampaign(self.plan, self.request, provider, self.workspace,
                                                      execution=self.execution)
                elif reference['engine'] == 'C5PeriodEMN':
                    from .historical_emn_c5 import ArchivedC5Campaign

                    self.legacy = ArchivedC5Campaign(self.plan, self.request, provider, self.workspace,
                                                     execution=self.execution)
                else:
                    from .historical_replay_legacy import NativeCampaign

                    self.legacy = NativeCampaign(self.plan, self.request, provider, self.workspace,
                                                 execution=self.execution)
            adapter, targets, details = self.legacy.prepare(key, reference['engine'])
            if self.emn56 is not None:
                targets, details = self.emn56.inputs(key, targets, details)
            if self.fsta08 is not None:
                targets, rebuilt = self.fsta08.for_account(name)
                details = {**details, **rebuilt}
            if self.fire is not None:
                targets, rebuilt = self.fire.for_account(name)
                require(details.get('mode') == rebuilt['mode'], 'FIRE legacy execution policy differs', role=name)
                details = {**details, **rebuilt}
        elif self.fire_packet:
            if self.fire_account is None:
                self.fire_account = _fire_account(self.providers['candidate'], self.request, self.workspace)
            adapter = self.fire_account
            if self.fire is not None:
                targets, details = self.fire.for_account(name)
            else:
                folder, manifest = _manifest(self.source_root, original, self.workspace)
                targets = self.original_frame(folder, manifest, 'frozen_targets', self.workspace)
                receipt = self.original_frame(folder, manifest, 'formation_receipt', self.workspace)
                modes = receipt.economic_policy.unique().tolist()
                require(len(modes) == 1 and modes[0] in ('formation60', 'deployed_daily_carry'),
                        'historical FIRE receipt has an unknown execution policy')
                details = {'mode': modes[0], 'receipt': receipt, 'decisions': pd.DatetimeIndex(receipt.formation_date)}
        elif self.aer_packet:
            folder, manifest = _manifest(self.source_root, original, self.workspace)
            targets = self.original_frame(folder, manifest, 'frozen_targets', self.workspace).set_index('formation_date').rename_axis(None)
            receipt = self.original_frame(folder, manifest, 'formation_receipt', self.workspace)
            details = {'receipt': receipt, 'decisions': pd.DatetimeIndex(reference['decision_dates'])}
            if self.aer_account is None:
                self.aer_account = _aer_account(self.providers['candidate'], self.request, self.workspace, targets, details,
                                                historical_code=self.execution.get('aer_packet_code_refs'))
            adapter = self.aer_account
        else:
            if key not in self.prepared:
                if self.trend_packet:
                    from .historical_replay_trend import FrozenTrend

                    if self.trend is None:
                        original_provider = self.providers['candidate']
                        packet = _document(original_provider['config']['packet_ref'], self.workspace)
                        self.trend = FrozenTrend(packet, original_provider, self.request, self.workspace,
                                                 output=self.output, code_refs=self.execution.get('trend_signal_code_refs'),
                                                 original_engine_ref=self.trend_original_engine_ref)
                    self.prepared[key] = self.trend.prepare(provider)
                elif self.engines == {'SignalEMN'}:
                    from .historical_emn_packet import HistoricalEMNSource

                    if self.emn_source is None:
                        self.emn_source = HistoricalEMNSource(self.execution, self.workspace, self.providers['candidate'])
                    with self.emn_source.preparing(), provider_scope():
                        self.prepared[key] = prepare(provider, self.request, self.workspace, role=key)
                    self.prepared[key]['adapter'].historical_replay_sources = {
                        'archived_emn_source_release': self.emn_source.receipt_sha}
                else:
                    with provider_scope():
                        self.prepared[key] = prepare(provider, self.request, self.workspace, role=key)
            prepared = self.prepared[key]
            adapter, targets, details = (prepared[field] for field in ('adapter', 'targets', 'details'))
            details = dict(details)
            previous_route = prepared.get('previous_source85_route')
            if previous_route is not None and reference['sources'].get('source85_route') == previous_route:
                adapter.sources['source85_route'] = previous_route
        if self.aer253 is not None:
            targets, details = self.aer253.inputs(key, targets, details)
        if 'implementation_check' in reference:
            details['_implementation_check'] = reference['implementation_check']
        if getattr(adapter, 'mode', None) == 'native':
            require(getattr(adapter, 'native_decision', None) is not None or getattr(adapter, 'replay_inputs', None) is not None,
                    'historical native Base exposes only stored books', role=name)
        kwargs = {field: reference[field] for field in ('cost', 'delay', 'withdrawal')}
        matched = runner.account_identity(adapter, targets, details, **kwargs,
                                          computation_files=reference['computation_files'])
        normalized = json_value(matched)
        if normalized != reference:
            fields = sorted(key for key in normalized.keys() | reference.keys()
                            if key not in normalized or key not in reference or normalized[key] != reference[key])
            require(False, 'historical executable inputs differ from the original account', role=name, fields=fields)
        if check_target_coverage:
            adapter.preflight(targets, details)
        dependencies = tuple(adapter.computation_dependencies)
        if dependencies not in self.computation_file_sets:
            self.computation_file_sets[dependencies] = runner.computation_identity(adapter)
        files = dict(self.computation_file_sets[dependencies])
        # The frozen loader can execute a module without installing its name in sys.modules.
        adapter_file = getattr(adapter.replay, '__func__', adapter.replay).__code__.co_filename
        files['account_adapter'] = file_hash(adapter_file)
        audit_file = getattr(adapter.audit, '__func__', adapter.audit).__code__.co_filename
        files['account_auditor'] = file_hash(audit_file)
        files.update(getattr(self.legacy, 'computation_files', {}))
        files.update(getattr(adapter, 'historical_replay_sources', {}))
        if self.fsta08 is not None:
            files['independent_fsta08_signal_source'] = self.fsta08.ref['sha256']
        if self.fire is not None:
            files[self.fire.evidence_key] = self.fire.ref['sha256']
        if not (self.fire_packet or self.aer_packet):
            files['provider'] = canonical_hash(provider)
        identity = {**matched, 'computation_files': files}
        return adapter, targets, details, kwargs, identity


def _participation(tables, audit, original):
    audit = dict(audit)
    if 'implementation_check' in original:
        audit['implementation'] = inspect_participation(tables, original['implementation_check'], original['delay'])
    return json_value(audit)


def _checked_account_audit(lane, readback, replay, original, role):
    """Compare independently rerun N and, for FSTA, its in-flight engine observations."""
    require(replay == original, 'historical replay audit differs from the original manifest', role=role)
    if lane == 'financial_sector_tactical_allocation' and 'engine_integrity' in replay and 'engine_integrity' not in readback:
        # FSTA.replay adds the weight engine's in-flight checks after FSTA.audit.
        # They include unpersisted intermediate residuals. Both funded runs must
        # have independently produced the identical complete report.
        from quant_research.markets.weight_integrity import validate_execution_contract_hash

        engine = replay['engine_integrity']
        require(engine['status'] == 'passed' and not engine['blockers']
                and validate_execution_contract_hash(engine['execution_contract']) == engine['checks']['execution_contract_hash']
                and engine['checks']['execution_contract_hash']['status'] == 'passed',
                'historical FSTA execution integrity proof failed', role=role)
        persisted_audit = {field: value for field, value in replay.items() if field != 'engine_integrity'}
        require(readback == persisted_audit, 'historical FSTA independent persisted account audit differs', role=role)
        return {'in_flight_fsta_integrity_sha256': canonical_hash(engine)}
    require(readback == replay, 'historical independent account audit differs', role=role)
    return {}


def replay_historical(execution, output):
    """Create new funded books under the attempt path using the frozen cohorts."""
    from .historical_replay_catalog import historical_catalog_scope

    with historical_catalog_scope(_catalog_execution(execution)):
        return _replay_historical(execution, output)


def fire_cost_options(workload, cost, policy):
    from .historical_fire53 import FIRE_LIVE_DAILY_COST

    require(workload.plan['lane'] == 'bank_fire_cashflow'
            and workload.engines in ({'PeriodFIRE'}, {'SignalFire'})
            and policy == FIRE_LIVE_DAILY_COST
            and 'verified_reuse' not in workload.execution and cost in (1., 2.),
            'historical FIRE cost comparison leaves the frozen account scope')
    return {'slippage_bps': int(5 * cost), 'statutory_fixed': True}


def _priced_identity(workload, kwargs, identity, execution, live_cost):
    if live_cost is None:
        require('cost_policy' not in execution, 'historical exact replay requires the original cost')
        return {}, identity
    if live_cost == 'fire':
        options = fire_cost_options(workload, kwargs['cost'], execution['cost_policy'])
        return options, {**identity, 'cost_policy': execution['cost_policy'], **options}
    from .trend_round import LIVE_DAILY_COST, execution_identity_fields

    require(live_cost == 'trend' and workload.plan['lane'] == 'trend_following'
            and execution['cost_policy'] == LIVE_DAILY_COST and not kwargs['withdrawal'],
            'historical trend cost comparison leaves the frozen account scope')
    settings = {(1., 1): 'normal', (2., 1): 'cost', (1., 2): 'delay'}
    scenario = settings.get((kwargs['cost'], kwargs['delay']))
    require(scenario is not None, 'historical trend cost comparison has an unknown scenario')
    return {}, {**identity, **execution_identity_fields(execution, scenario)}


def _original_execution(execution, live_cost):
    if live_cost is not None:
        return {key: value for key, value in execution.items() if key not in LIVE_COST_EXECUTION_FIELDS}
    if 'live_cost_catalog_ref' in execution:
        return {key: value for key, value in execution.items() if key != 'live_cost_catalog_ref'}
    return execution


def _catalog_execution(execution):
    if 'live_cost_catalog_ref' in execution:
        return {**execution, 'archive_catalog_ref': execution['live_cost_catalog_ref']}
    return execution


def _priced_market(adapter, identity, live_cost):
    if live_cost == 'trend':
        from .trend_opening_policy import priced_account

        return priced_account(adapter, identity['slippage_bps'])
    return nullcontext()


def _replay_historical(execution, output, *, live_cost=None):
    from .historical_replay_cache import VerifiedBooks

    start, cpu = perf_counter(), process_time()
    output = Path(output).resolve()
    workload = _Accounts(_original_execution(execution, live_cost), output,
                         trend_original_engine_ref=execution.get('trend_original_engine_ref'))
    require(not output.is_relative_to(workload.source_root) and not workload.source_root.is_relative_to(output),
            'historical attempt overlaps the original account root')
    if live_cost is None:
        workload.preflight_original_audits()
    if workload.formation_proof is not None:
        (output / 'independent-signal-proof.json').write_bytes(workload.formation_proof.proof_bytes)
    store = RunStore(output)
    completed, computed, materialized = {}, {}, {}
    cache = VerifiedBooks(execution.get('verified_reuse'), output, workload.source_root)
    new_accounts, reused_accounts = 0, 0
    for name, original in workload.gold.items():
        original_id = original['account_id']
        if original_id not in computed:
            adapter, targets, details, kwargs, identity = workload.by_name(name)
            options, identity = _priced_identity(workload, kwargs, identity, execution, live_cost)
            account_id = canonical_hash(identity)
            if account_id not in materialized:
                reused = cache.copy_verified(account_id, identity, store)
                if reused:
                    reused_accounts += 1
                else:
                    with _priced_market(adapter, identity, live_cost):
                        tables, audit = adapter.replay(targets, details, **kwargs, account_id=account_id, **options)
                    audit = _participation(tables, audit, original['identity'])
                    require(set(workload.plan['delivery_contract']['required_tables']) <= set(tables)
                            and audit['status'] == 'passed', 'historical replay did not create a full audited account', role=name)
                    store.save_account(account_id, tables, identity, audit)
                    new_accounts += 1
                path = output / 'accounts' / account_id / 'manifest.json'
                materialized[account_id] = {'account_id': account_id, 'identity': identity,
                                            'manifest_sha256': file_hash(path),
                                            'origin': 'verified_service_book' if reused else 'fresh_replay'}
            computed[original_id] = materialized[account_id]
        completed[name] = computed[original_id]
    replay_input, formation_source = workload.formation_scope()
    return {'execution_sha256': canonical_hash(execution), 'accounts': completed,
            'new_accounts': new_accounts, 'reused_verified_accounts': reused_accounts,
            'logical_aliases': len(completed) - len(materialized), 'original_unique_accounts': len(computed),
            'replay_input': replay_input, 'formation_source': formation_source,
            **workload.trend_market_reuse(),
            'wall_seconds': perf_counter() - start, 'cpu_seconds': process_time() - cpu}


def verify_historical(execution, output, replay_receipt):
    """Independently audit persisted books and compare every table with the original."""
    from .historical_replay_catalog import historical_catalog_scope

    with historical_catalog_scope(_catalog_execution(execution)):
        return _verify_historical(execution, output, replay_receipt)


def _verify_historical(execution, output, replay_receipt, *, live_cost=None):
    from .historical_readback import OriginalTables
    from .qualification import historical_qualification

    start, cpu = perf_counter(), process_time()
    output = Path(output)
    originals = OriginalTables()
    workload = _Accounts(_original_execution(execution, live_cost), output, original_tables=originals,
                         trend_original_engine_ref=execution.get('trend_original_engine_ref'))
    store = RunStore(output)
    refs = replay_receipt['accounts']
    require(replay_receipt['execution_sha256'] == canonical_hash(execution) and set(refs) == set(workload.gold),
            'historical replay receipt differs from the original account plan')
    verified, daily, prior_daily, evidence = {}, {}, {}, []
    verified_originals = []
    for name, original in workload.gold.items():
        reference = refs[name]
        original_id, account_id = original['account_id'], reference['account_id']
        if original_id not in verified:
            adapter, targets, details, kwargs, identity = workload.by_name(name)
            options, identity = _priced_identity(workload, kwargs, identity, execution, live_cost)
            require(json_value(identity) == reference['identity'] and canonical_hash(identity) == account_id,
                    'historical readback does not match the replay code or inputs', role=name)
            folder, saved_manifest, recovered = workload.original_manifest(name)
            old = originals.account(folder, saved_manifest, workload.workspace)
            relative = Path('accounts') / account_id
            require(file_hash(output / relative / 'manifest.json') == reference['manifest_sha256'],
                    'historical replay output manifest differs from its checkpoint')
            fresh, fresh_manifest = store.load_account(account_id, identity, required=True)
            with _priced_market(adapter, identity, live_cost):
                independent = _participation(fresh, adapter.audit(fresh, targets, kwargs['cost'], **options),
                                             original['identity'])
            sessions = pd.DatetimeIndex(workload.plan['delivery_contract']['sessions'])
            if live_cost is not None:
                if live_cost == 'trend':
                    contract = fresh['execution_contract']
                    require(len(contract) == 1 and contract.slippage_bps.iloc[0] == identity['slippage_bps'],
                            'historical trend account did not persist the approved slippage', role=name)
                formed_tables = [table for table in ('frozen_targets', 'formation_receipt')
                                 if live_cost == 'fire' or table in old]
                for table in formed_tables:
                    pd.testing.assert_frame_equal(fresh[table], old[table], check_exact=True)
                pd.testing.assert_series_equal(fresh['daily_equity'].trade_date, old['daily_equity'].trade_date)
                prior_daily[original_id] = session_returns(old['daily_equity'], sessions)
                require(independent['status'] == 'passed' and independent == fresh_manifest['audit'],
                        'historical cost account independent audit differs', role=name)
                table_checks, replay_only = {'exact_formation_tables': formed_tables}, {}
                if workload.trend_original_engine_ref is not None:
                    original_identity = original['identity']
                    original_control, control_audit = adapter.replay(
                        targets, details, **kwargs, account_id=original_id)
                    require(control_audit['status'] == 'passed', 'historical trend original-cost control audit failed')
                    table_checks['exact_original_cost_control'] = compare_account_tables(
                        original_control, old, account_id=original_id, identity=original_identity,
                        reference_id=original_id, reference_identity=original_identity)
            else:
                comparison = compare_account_tables(fresh, old, account_id=account_id, identity=identity,
                                                    reference_id=original_id, reference_identity=original['identity'])
                table_checks = {'exact_table_comparison': comparison}
                replay_only = _checked_account_audit(workload.plan['lane'], independent, fresh_manifest['audit'],
                                                     saved_manifest['audit'], name)
            if recovered and live_cost is None:
                require(independent == original['audit'],
                        'historical FSTA recovery independently read persisted audit differs', role=name)
            verified_originals.append(original)
            verification_file = f'verification-{original_id}.json'
            write_json(output / relative / verification_file, {'original_account_id': original_id,
                'original_manifest_sha256': original['manifest_sha256'], 'new_account_id': account_id,
                **table_checks, 'independent_audit': independent, **replay_only, **recovered})
            files = [(relative / 'manifest.json').as_posix(), (relative / verification_file).as_posix()]
            files.extend((relative / ref['file']).as_posix() for ref in fresh_manifest['tables'].values())
            returns = session_returns(fresh['daily_equity'], sessions)
            verified[original_id] = reference, returns, files
        first, daily[name], files = verified[original_id]
        require(first == reference, 'historical logical alias has a different replay account')
        role, scenario = logical_account(name, workload.plan)
        evidence.append({'role': role, 'cohort': execution['cohort'], 'scenario': scenario,
                         'computation_id': account_id, 'evidence': files})
    review = _document(execution['economic_review_ref'], workload.workspace)
    require(review['complete'] and review['comparison_id'] == execution['comparison_id'],
            'historical economic comparison identity changed')
    metrics, cohorts = {}, {}
    candidates = {name for name, target, *_ in workload.plan['account_jobs'] if target == 'candidate'}
    for name, values in review['comparisons'].items():
        if name.startswith('base:'):
            candidate = name.removeprefix('base:')
        else:
            conditions = workload.accounts[name]['identity']
            variant = tuple(conditions[key] for key in ('cost', 'delay', 'withdrawal'))
            candidate, = [key for key in candidates if
                          tuple(workload.accounts[key]['identity'][field]
                                for field in ('cost', 'delay', 'withdrawal')) == variant]
        values_index = daily[candidate].index
        require(values_index.equals(daily[name].index), 'historical comparison accounts have different sessions', role=name)
        cohorts[name] = {'start': str(values_index[0].date()), 'end': str(values_index[-1].date()),
                         'sessions': len(values_index), 'initial_cash': workload.plan['initial_cash']}
        require(cohorts[name] == review['cohorts'][name], 'historical recorded comparison cohort differs', role=name)
        metrics[name] = paired_metrics(daily[candidate], daily[name])
        original_metrics = (paired_metrics(prior_daily[workload.gold[candidate]['account_id']],
                                           prior_daily[workload.gold[name]['account_id']])
                            if live_cost is not None else metrics[name])
        require(json_value(original_metrics) == values, 'historical recomputed paired metrics differ', role=name)
    require(metrics and set(metrics) == set(daily) - candidates,
            'historical review does not cover the complete comparison account inventory')
    evaluation = {'original_review_sha256': execution['economic_review_ref']['sha256'],
                  'comparisons': metrics, 'cohorts': cohorts,
                  'qualification': historical_qualification(workload.plan, verified_originals)}
    if workload.formation_proof is not None:
        proof_path = output / 'independent-signal-proof.json'
        require(proof_path.read_bytes() == workload.formation_proof.proof_bytes
                and replay_receipt['new_accounts'] == len(verified)
                and replay_receipt['reused_verified_accounts'] == 0,
                'Historical replay does not bind the independent proof and fresh funded accounts')
        evaluation['independent_signal_source_ref'] = workload.formation_proof.ref
    audit_version = 'historical_exact_native_v1'
    if live_cost is not None:
        baseline_qualification = evaluation.pop('qualification')
        evaluation.update(cost_policy=execution['cost_policy'], original_comparisons=review['comparisons'],
                          original_service_run=execution['baseline_run_id'],
                          original_service_artifact=execution['baseline_artifact_sha256'],
                          baseline_qualification=baseline_qualification, cohort=execution['cohort'],
                          item=execution['comparison_id'].rsplit(':', 1)[1])
        audit_version = ('historical_fire_live_daily_cost_v1' if live_cost == 'fire' else
                         'historical_trend_native_live_daily_cost_v1')
    write_json(output / 'evaluation.json', evaluation)
    return {'audit_version': audit_version, 'accounts': evidence, 'evaluation': evaluation,
            **workload.trend_market_reuse(),
            'wall_seconds': perf_counter() - start, 'cpu_seconds': process_time() - cpu}


def replay_fire_cost(execution, output):
    from .historical_replay_catalog import historical_catalog_scope

    with historical_catalog_scope(_catalog_execution(execution)):
        return _replay_historical(execution, output, live_cost='fire')


def verify_fire_cost(execution, output, replay_receipt):
    from .historical_replay_catalog import historical_catalog_scope

    with historical_catalog_scope(_catalog_execution(execution)):
        return _verify_historical(execution, output, replay_receipt, live_cost='fire')


def replay_trend_cost(execution, output):
    from .historical_replay_catalog import historical_catalog_scope

    with historical_catalog_scope(_catalog_execution(execution)):
        return _replay_historical(execution, output, live_cost='trend')


def verify_trend_cost(execution, output, replay_receipt):
    from .historical_replay_catalog import historical_catalog_scope

    with historical_catalog_scope(_catalog_execution(execution)):
        return _verify_historical(execution, output, replay_receipt, live_cost='trend')
