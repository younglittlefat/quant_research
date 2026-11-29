"""Reconstructed FIRE reserve formations on the original whole-share account carrier."""

from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import EvidenceError
from quant_research.runner import frame_identity
from quant_research_signals.fire import crop_coherent_frame

from .historical_fire53 import BASE, LANE, run_new_cash_starts
from .historical_fire68 import source_path
from .historical_replay_catalog import historical_catalog_scope
from .protocol import digest, parse_json


SOURCE_SCHEMA = 'fire_reserve_source_reconstruction_v1'
FRESH_SCHEMA = 'fire_reserve_cash_start_v1'
TASK = 'research-fire-reserves-salvage-20261129'
PREFIX = 'qr_bt_eng_fire_reserves_'
HISTORICAL_TASKS = {'research-period-fire-20261009', 'research-selected-history-fire-20261112'}
REQUIRED_SCENARIOS = {(1., 1, False), (2., 1, False), (1., 2, False), (1., 1, True), (2., 1, True)}
EXCHANGE_DESCRIPTORS = {
    'floor': 'b0bc916df0c92b565ccc6ded8654154d42677570a28bc897600cf7be0385ce31',
    'ceil': '1173f99677fd8f7016cd00a5995af093d9fc7a33a68077d7b8803fc0ba7faa01',
}
R8_EXCHANGE_PREDECESSORS = {
    'cash_start_2025': 'campaign:2b80ac2511a004b801ef64b9cfd5073008c8eab1cbfe6cf6afcfcdfe49d2d423:FIRE-R8-01',
    'continuous': 'campaign:341fad0fca85e1a0b856432a7b977697b876b19a27fc63e205aa8cba864cb1db:FIRE-R8-01',
}
FIRE43_FLOOR_COMPARISONS = {
    'cash_start_2025': 'campaign:a0ffe95e33b05b0cf54a551fdc5680d53d046c7194b07338df99511fcc73da92:FIRE43-01',
    'continuous': 'campaign:7e28193a04f92d1d07e73151f7994e64dfaea9dac189514ddaa52436610fb269:FIRE43-01',
}


def is_source_plan(plan):
    execution = plan['execution']
    ref = execution.get('independent_signal_source_ref', {})
    return (plan['runner'] == 'historical' and plan['lane'] == LANE
            and execution.get('fire_reserve_exact') == SOURCE_SCHEMA and digest(ref.get('sha256'))
            and plan['task_id'] == execution.get('run_id') and plan['task_id'] in HISTORICAL_TASKS
            and plan['trial_id'] == execution['comparison_id'] and plan['trial_id'].startswith('campaign:')
            and 'verified_reuse' not in execution)


def original_audit_view(execution, name, original, manifest):
    """Reconcile the frozen FIRE43 and FIRE44 saved-book metadata associations."""
    observed = manifest['audit']
    if observed == original['audit']:
        return manifest, {}
    association = observed.get('technical_association', {})
    evidence = association.get('old_manifest_ref', {})
    fire43 = (execution['comparison_id'].endswith(':FIRE43-01') and execution['cohort'] in ('cash_start_2025', 'continuous')
              and name.startswith('base:') and set(association) == {'changed_runtime_file', 'old_account_id',
                                                                    'new_economic_account', 'replay'}
              and association['changed_runtime_file'] == 'continuity/campaign_delivery.py'
              and association['new_economic_account'] is False)
    changes = association.get('changed_computation_files', {})
    fire43_floor = (execution['comparison_id'] == FIRE43_FLOOR_COMPARISONS.get(execution['cohort'])
                    and (name.startswith('base:') or (execution['cohort'] == 'cash_start_2025' and name == 'candidate'))
                    and set(association) == {'changed_computation_files', 'implementation_status',
                                             'new_economic_account', 'old_technical_account_id', 'replay', 'task'}
                    and association['task'] == 'C112' and association['new_economic_account'] is False
                    and association['implementation_status'] == ('passed' if name == 'candidate' else 'not_declared_in_original_Base')
                    and set(changes) == {'core/share_exchange_audit.py', 'markets/share_exchange.py'}
                    and all(set(pair) == {'current', 'old'} and pair['current'] != pair['old']
                            and all(digest(value) for value in pair.values()) for pair in changes.values()))
    fire44 = (execution['comparison_id'].endswith(':FIRE44-01') and execution['cohort'] in ('cash_start_2020', 'continuous')
              and set(association) == {'kind', 'old_account_id', 'old_manifest_ref', 'replay', 'all_unchanged_tables_exact',
                                       'same_economic_trajectory', 'source_prefix_metadata_change'}
              and association['same_economic_trajectory'] is True and association['all_unchanged_tables_exact'] is True
              and digest(evidence.get('sha256')) and Path(evidence['path']).parent.name == association['old_account_id']
              and ((association['kind'] == 'Base_native_alias' and name.startswith(('base:', 'parent'))
                    and association['source_prefix_metadata_change'] is False)
                   or (association['kind'] == 'saved_T1' and execution['cohort'] == 'continuous'
                       and name in ('candidate', 'candidate_cost', 'control', 'control_cost', 'reverse')
                       and association['source_prefix_metadata_change'] is True)))
    annual = association.get('original_manifest_ref', {})
    fire44_annual = (execution['comparison_id'].endswith(':FIRE44-01') and execution['cohort'].startswith('cash_start_')
                     and name.startswith(('base:', 'parent'))
                     and set(association) == {'old_account_id', 'only_computation_files_changed',
                                              'original_manifest_ref', 'replay', 'same_economic_trajectory'}
                     and association['only_computation_files_changed'] is True
                     and association['same_economic_trajectory'] is True
                     and digest(annual.get('sha256')) and Path(annual['path']).parent.name == association['old_account_id'])
    old_id = association.get('old_technical_account_id' if fire43_floor else 'old_account_id')
    require((fire43 or fire43_floor or fire44 or fire44_annual) and digest(old_id)
            and old_id != original['account_id'] and association['replay'] is False
            and {key: value for key, value in observed.items() if key != 'technical_association'} == original['audit'],
            'FIRE reserve original economic audit differs from the frozen manifest', role=name)
    return {**manifest, 'audit': original['audit']}, {'original_fire_technical_association': association}


class Formations:
    def __init__(self, ref, workspace, window):
        self.ref = ref
        self.proof_bytes = source_path(ref, workspace).read_bytes()
        self.proof = proof = parse_json(self.proof_bytes)
        jobs = proof['account_jobs']
        roles = {job[1] for job in jobs}
        require(proof['schema'] == SOURCE_SCHEMA and proof['base'] == BASE and proof['initial_cash'] == 1e6
                and proof['funded_accounts'] == 0 and proof['coherent_target_full_exact'] is True
                and proof['last_session'] == '2026-09-30' and proof['item'] == proof['experiment']['item_id']
                and proof['experiment']['lane'] == LANE and candidate_identity(proof['experiment']) == proof['definition_sha256']
                and set(proof['roles']) == roles | {'base'} and {'candidate', 'control', 'reverse'} <= roles
                and {(cost, delay, withdrawal) for _, role, cost, delay, withdrawal in jobs if role == 'candidate'}
                == REQUIRED_SCENARIOS, 'FIRE reserve frozen definition or account scope differs')
        calendar = pd.DatetimeIndex(read_json(source_path(proof['calendar_ref'], workspace)))
        self.sessions = calendar[(calendar >= window['start']) & (calendar <= window['end'])]
        require(len(self.sessions) > 30, 'FIRE reserve window does not contain a funded cohort')
        year = self.sessions[0].year
        expected = calendar[calendar.year == year] if year == self.sessions[-1].year else calendar[calendar.year >= 2020]
        require(self.sessions.equals(expected) and self.sessions.is_monotonic_increasing and self.sessions.is_unique
                and self.sessions[0].strftime('%Y-%m-%d') == window['start']
                and self.sessions[-1].strftime('%Y-%m-%d') == window['end'],
                'FIRE reserve cash-start calendar differs')
        self.streams = {}
        for role, record in proof['roles'].items():
            frames = {name: pd.read_parquet(source_path(record[name + '_ref'], workspace))
                      for name in ('targets', 'receipt')}
            require(len(frames['targets']) == record['rows'], 'FIRE reserve target record differs', role=role)
            targets, receipt = (crop_coherent_frame(frames[name], calendar, **window) for name in ('targets', 'receipt'))
            decisions = pd.DatetimeIndex(receipt.formation_date)
            mode = record['mode']
            require(len(decisions) and decisions.is_unique and decisions.is_monotonic_increasing
                    and pd.DatetimeIndex(targets.formation_date.unique()).equals(decisions)
                    and mode in ('formation60', 'deployed_daily_carry')
                    and (role != 'base' or mode == 'deployed_daily_carry'),
                    'FIRE reserve formation stream differs', role=role)
            self.streams[role] = targets, {'receipt': receipt, 'mode': mode, 'decisions': decisions}


class RebuiltFormations(Formations):
    evidence_key = 'independent_fire_reserve_signal_source'
    formation_source = 'independent_reserve_and_i9a3_sources'

    def __init__(self, execution, plan, gold, workspace):
        from .historical_replay import logical_account

        sessions = plan['delivery_contract']['sessions']
        super().__init__(execution['independent_signal_source_ref'], workspace, {'start': sessions[0], 'end': sessions[-1]})
        require(execution['fire_reserve_exact'] == SOURCE_SCHEMA and 'verified_reuse' not in execution
                and execution['comparison_id'].endswith(':' + self.proof['item'])
                and execution['run_id'] in HISTORICAL_TASKS and plan['lane'] == LANE and plan['initial_cash'] == 1e6
                and plan['delivery_contract']['base_provider']['strategy_id'] == BASE
                and [candidate_identity(e) for e in plan['experiments'] if e['item_id'] == self.proof['item']]
                == [self.proof['definition_sha256']] and plan['account_jobs'] == self.proof['account_jobs']
                and self.sessions.strftime('%Y-%m-%d').tolist() == sessions,
                'FIRE reserve proof does not reconcile to the original comparison')
        self.slots = {name: logical_account(name, plan)[0] for name in gold}
        self.slots = {name: 'base' if role.startswith('base:') else role for name, role in self.slots.items()}
        require(set(self.slots.values()) == self.streams.keys(), 'FIRE reserve original roles differ from reconstructed scope')
        for name, original in gold.items():
            targets, details = self.for_account(name)
            identity = original['identity']
            require(identity['targets'] == frame_identity(targets)
                    and identity['formation_receipt'] == frame_identity(details['receipt'])
                    and identity['decision_dates'] == [str(date) for date in details['decisions']],
                    'FIRE reserve reconstructed formation differs from the original account', role=name)

    def for_account(self, name):
        return self.streams[self.slots[name]]


def load_new(execution):
    from .historical_replay import _load
    from .historical_replay_legacy import NativeCampaign

    origin = execution['account_carrier']
    workspace, market_plan, request, _, _, gold, _, _, _ = _load(origin)
    window = execution['window']
    formations = Formations(execution['source_proof_ref'], workspace, window)
    proof = formations.proof
    provider = market_plan['delivery_contract']['base_provider']
    cohort = execution['cohort']
    expected_cohort = (f'cash_start_{formations.sessions[0].year}' if formations.sessions[0].year == formations.sessions[-1].year
                       else 'continuous')
    require(execution['schema'] == FRESH_SCHEMA and cohort == expected_cohort
            and proof['item'] == execution['item'] and proof['definition_sha256'] == execution['definition_sha256']
            and provider['strategy_id'] == BASE and market_plan['lane'] == LANE and market_plan['initial_cash'] == 1e6
            and {row['identity']['engine'] for row in gold.values()} == {'PeriodFIRE'}
            and Path(provider['entrypoint']['path']).name == 'source_carrier_native197_proposed_v3.py',
            'FIRE reserve new cash-start does not use the pinned historical market contract')
    amendment = execution.get('share_exchange_amendment')
    if amendment and amendment.get('event_id') == '002013_20230316':
        from quant_research.markets.share_exchange import ShareExchange002013

        ref = amendment['descriptor_ref']
        event = ShareExchange002013(endpoint=amendment['endpoint'])
        event.validate()
        require(proof['item'] == 'FIRE73-05' and cohort in ('cash_start_2023', 'continuous')
                and ref['sha256'] == event.protocol_sha and amendment['comparison_id'] is None
                and provider['config']['share_exchange_ref']['sha256'] == EXCHANGE_DESCRIPTORS['floor']
                and all(not targets.loc[targets.ts_code.eq('601989.SH'), 'target_weight'].gt(0).any()
                        for targets, _ in formations.streams.values()),
                'FIRE73 exchange is outside its frozen source and cohort')
        protocol = read_json(source_path(ref, workspace))
        require(protocol['schema'] == 'fire73_aviation_integer_exchange_v1'
                and protocol['source_ref']['sha256'] == event.source_sha
                and protocol['release_ref']['sha256'] == 'bf814210966eface055120ca0ae96601299837278396c53b0f412ae2c0afd578',
                'FIRE73 exchange issuer evidence differs')
        for key in ('source_ref', 'release_ref', 'market_witness_ref'):
            source_path(protocol[key], workspace)
    elif amendment:
        ref = amendment['descriptor_ref']
        endpoint = amendment['endpoint']
        require(proof['item'] == 'FIRE-R8-01' and cohort in R8_EXCHANGE_PREDECESSORS
                and amendment['comparison_id'] == R8_EXCHANGE_PREDECESSORS[cohort]
                and ref['sha256'] == EXCHANGE_DESCRIPTORS.get(endpoint)
                and provider['config']['share_exchange_ref']['sha256'] == EXCHANGE_DESCRIPTORS['floor']
                and read_json(source_path(ref, workspace))['event']['endpoint'] == endpoint,
                'FIRE reserve amendment differs from the admitted share exchange endpoints')
        floor = read_json(source_path(provider['config']['share_exchange_ref'], workspace))
        amended = read_json(source_path(ref, workspace))
        require({**floor, 'event': {**floor['event'], 'endpoint': endpoint}} == amended,
                'FIRE reserve exchange amendment changes another market input')
    supplement = {**market_plan['historical_supplement'], 'definitions': {proof['item']: proof['definition_sha256']}}
    freeze = read_json(source_path(proof['freeze_ref'], workspace))
    directions = freeze.get('roles_directions', freeze.get('roles'))
    require(set(directions) == set(formations.streams) - {'base'}, 'FIRE reserve frozen direction inventory differs')
    plan = {**market_plan, 'experiments': [proof['experiment']], 'historical_supplement': supplement,
            'account_jobs': proof['account_jobs'], 'target_directions': directions}
    carrier_execution = {**origin, 'share_exchange_amendment': amendment} if amendment else origin
    carrier = NativeCampaign(plan, {**request, 'experiment': proof['experiment'], 'window': window},
                             provider, workspace, execution=carrier_execution)
    return plan, formations, carrier, request['constraints']


def bind_share_exchange_amendment(adapter, amendment):
    from dataclasses import replace

    endpoint, sha = amendment['endpoint'], amendment['descriptor_ref']['sha256']
    if amendment.get('event_id') == '002013_20230316':
        from quant_research.markets.share_exchange import ShareExchange002013

        event = ShareExchange002013(endpoint=endpoint)
        if adapter.share_exchange == event:
            require(adapter.sources['share_exchange'] == sha, 'FIRE73 exchange protocol differs')
            return
        require(adapter.share_exchange.event_id == '601989_20250904'
                and adapter.sources['share_exchange'] == EXCHANGE_DESCRIPTORS['floor']
                and event.new_code in adapter.market.stocks,
                'FIRE73 original execution carrier or successor differs')
        window = adapter.market.calendar
        window = window[(window >= event.effective_date) & (window <= event.release_date)]
        require(len(window) == 23 and window[0] == event.effective_date and window[-1] == event.release_date
                and all(float(adapter.market.quote(day, event.new_code)['close']) > 0 for day in window),
                'FIRE73 actual successor market is incomplete')
        descriptor = {'event_id': event.event_id, 'old_code': event.old_code, 'new_code': event.new_code,
                      'record_date': str(event.record_date.date()), 'effective_date': str(event.effective_date.date()),
                      'release_date': str(event.release_date.date()), 'ratio_numerator': event.ratio_numerator,
                      'ratio_denominator': event.ratio_denominator, 'endpoint': endpoint,
                      'protocol_sha': sha, 'source_sha': event.source_sha,
                      'locked_rights_valuation': 'same_day_successor_raw_close',
                      'quantity_status': 'research_integer_endpoint_not_broker_allocation'}
        adapter.share_exchange = event
        adapter.exchange_descriptor = descriptor
        adapter.session['share_exchange'] = descriptor
        adapter.sources['share_exchange'] = sha
        return
    current = adapter.share_exchange.endpoint
    require(adapter.sources['share_exchange'] == EXCHANGE_DESCRIPTORS[current]
            and adapter.session['share_exchange'] == adapter.exchange_descriptor
            and adapter.exchange_descriptor['endpoint'] == current,
            'FIRE reserve exchange carrier differs from its authenticated descriptor')
    if current != endpoint:
        adapter.share_exchange = replace(adapter.share_exchange, endpoint=endpoint)
        adapter.share_exchange.validate()
        descriptor = {**adapter.exchange_descriptor, 'endpoint': endpoint}
        adapter.exchange_descriptor = descriptor
        adapter.sources['share_exchange'] = sha
        adapter.session['share_exchange'] = descriptor


def prepare_new_roles(plan, formations, carrier, constraints):
    roles = {}
    for role, (targets, rebuilt) in formations.streams.items():
        slot = '__base__' if role == 'base' else role
        try:
            adapter, expected, native = carrier.prepare(slot, 'PeriodFIRE')
        except EvidenceError as exc:
            # Some original policies intentionally spend a whole early cohort
            # in their documented warmup. Preserve and label those actual books.
            if role == 'base' or exc.reason != 'original economic mechanism has no active formation in this cohort':
                raise
            adapter = carrier.native
            recorded = adapter.row['directions'][str(plan['target_directions'][role])]
            require(recorded['implementation']['signal_start'] > str(formations.sessions[-1].date()),
                    'FIRE reserve cannot classify an unresolved mechanism as all-period warmup', role=role)
            expected = adapter._crop(adapter._read(recorded['targets_ref']))
            receipt = adapter._crop(adapter._read(recorded['receipt_ref']))
            native = {'mode': 'formation60', 'receipt': receipt, 'warmup_only': True,
                      'original_implementation': recorded['implementation']}
        require(adapter.initial_cash == 1e6 and adapter.evaluation_sessions.equals(formations.sessions)
                and rebuilt['mode'] == native['mode'], 'FIRE reserve cash-start account window differs', role=role)
        if amendment := carrier.execution.get('share_exchange_amendment'):
            bind_share_exchange_amendment(adapter, amendment)
        pd.testing.assert_frame_equal(targets, expected, check_exact=True)
        pd.testing.assert_frame_equal(rebuilt['receipt'], native['receipt'], check_exact=True)
        details = {**native, **rebuilt}
        adapter.preflight(targets, details)
        if role != 'base' and not native.get('warmup_only'):
            details['_implementation_check'] = prepare_check(
                adapter, targets, details, formations.sessions, constraints, historical_admission=plan['historical_supplement'])
        roles[role] = adapter, targets, details
    return roles


def _run(execution, output, receipt=None):
    with historical_catalog_scope(execution['account_carrier']):
        plan, formations, carrier, constraints = load_new(execution)
        roles = prepare_new_roles(plan, formations, carrier, constraints)
        return run_new_cash_starts(execution, output, receipt, plan, formations, carrier, roles,
                                   proof_key='independent_fire_reserve_signal_source', audit_version=FRESH_SCHEMA)


def replay(execution, output):
    return _run(execution, output)


def verify(execution, output, receipt):
    return _run(execution, output, receipt)
