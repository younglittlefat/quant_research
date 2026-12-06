"""A native campaign can use an approved signed suite without a provider pool."""

from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity import provider_binding as binding
from quant_research.continuity import session
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.protocol import ATTESTATION_SCHEMA, PLAN_SCHEMA, sign_manifest
from quant_research_backtest_service.trend_round import (
    COHORTS, LIVE_DAILY_COST, LIVE_DAILY_SLIPPAGE, SCENARIOS, execution_identity_fields,
)
from quant_research_backtest_service.trend_opening_policy import POLICY


def saved(path, value):
    write_json(path, value)
    return binding.reference(path)


def session_saved(path, value):
    write_json(path, value)
    return session.reference(path)


@pytest.fixture
def case(tmp_path, monkeypatch, request):
    monkeypatch.setattr(binding, 'resolved_nas_unc', lambda path: Path(path))
    candidates = {f'ITEM{i}': 'candidate' if i == 1 else f'candidate_{i:02d}'
                  for i in range(1, 6)}
    controls = {f'ITEM{i}': [f'control_{i}'] for i in range(1, 6)}
    shared = {'t43', 'trend58', 'family_mix', 'passive', 'cash'}
    mode = getattr(request, 'param', None)
    expanded = mode == 'global_eight'
    if expanded:
        shared.add('passive8')
    roles = {name: {} for name in {*shared, *candidates.values(), *(f'control_{i}' for i in range(1, 6))}}
    definition = {'candidate_id': 'suite', 'candidates': candidates, 'controls': controls,
                  'roles': roles, 'experiments': {role: {'item_id': item}
                                                  for item, role in candidates.items()}}
    if expanded:
        from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
        definition['symbols'] = list(EIGHT_SYMBOLS)
        roles['passive8'] = {'mechanism': 'passive_eight', 'parameters': {}}
    dates = ['2020-01-02', '2020-01-03', '2021-01-04', '2021-01-05']
    runtime_ref = saved(tmp_path / 'runtime.json', {'dates': dates})
    definition_ref = saved(tmp_path / 'definition.json', definition)
    entrypoint = tmp_path / 'provider.py'
    entrypoint.write_text('def prepare_provider(): pass\n')
    provider = {'entrypoint': binding.reference(entrypoint), 'function': 'prepare_provider',
                'config': {'role': 'family_mix', 'runtime_ref': runtime_ref,
                           'definition_ref': definition_ref},
                'dependencies': [], 'dependency_mode': 'frozen'}
    body = {'run_id': 'task-1', 'scope': 'research', 'lane': 'trend_following',
            'provider_execution_ref': None}
    mandate = {'purpose': 'research', 'lane': 'trend_following', 'target': 'deployed',
               'benchmarks': {'deployed': provider}, 'execution': {
                   'initial_cash': 100000, 'cost_multiple': 1., 'stress_cost_multiple': 2.,
                   'delay_sessions': 1, 'stress_delay_sessions': 2}}
    plans = {}
    for cohort in COHORTS:
        service = {'schema': PLAN_SCHEMA, 'trial_id': 'T-' + cohort, 'task_id': body['run_id'],
                   'lane': body['lane'], 'definition_sha256': definition_ref['sha256'],
                   'plan_revision': 'c' * 64, 'build_sha256': 'b' * 64,
                   'principals': ['research'], 'runner': 'trend_round',
                   'execution': {'schema': 'trend_round_v1', 'cohort': cohort,
                                 'candidate': 'suite', 'initial_cash': 100000,
                                 'opening_policy': POLICY,
                                 'runtime_ref': {'sha256': runtime_ref['sha256'], 'bytes': runtime_ref['bytes']},
                                 'definition_ref': {'sha256': definition_ref['sha256'],
                                                    'bytes': definition_ref['bytes']}},
                   'accounts': [{'role': role, 'cohort': cohort, 'scenario': scenario}
                                for role in roles for scenario in SCENARIOS], 'disclosure': 'owner'}
        plans[cohort] = service
        if mode == 'live_daily':
            service['execution']['cost_policy'] = LIVE_DAILY_COST
    plan_refs = {cohort: saved(tmp_path / 'plans' / (cohort + '.json'), plan)
                 for cohort, plan in plans.items()}
    signer = Ed25519PrivateKey.generate()
    public = signer.public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw).hex()
    transport = {'schema': 'signed_service_batch_v1', 'task_id': body['run_id'],
                 'lane': body['lane'], 'environment': 'engineering', 'build_sha256': 'b' * 64,
                 'key_id': 'test-key', 'public_key_hex': public, 'plan_refs': plan_refs,
                 'base_provider_sha256': canonical_hash(provider), 'store_prefix': 'qr_test_',
                 'archive_root': '\\\\FNOS\\archive\\test', 'concurrency': 1,
                 'process_tree_rss_bytes': 8 << 30}
    mandate['efficiency_policy'] = {'execution_mode': 'signed_service_batch_v1',
                                    'require_provider_pool': False,
                                    'service_execution_ref': saved(tmp_path / 'transport.json', transport)}

    service = plans['continuous']
    jobs = []
    for scenario, (cost, delay) in SCENARIOS.items():
        jobs.append(('candidate:' + scenario, 'candidate', cost, delay, False))
    for role in sorted(shared | {'control_1'}):
        for scenario, (cost, delay) in SCENARIOS.items():
            jobs.append(('control:' + role + ':' + scenario, role, cost, delay, False))
    native = {}
    for name, target, _cost, _delay, _withdrawal in jobs:
        role = 'candidate' if target == 'candidate' else target
        scenario = name.rsplit(':', 1)[-1]
        identity = {'role': role, 'scenario': scenario, **execution_identity_fields(service['execution'], scenario)}
        native[name] = {'identity': identity, 'account_id': canonical_hash(identity)}
    equivalences = {'base:candidate:' + scenario: {'native_role': 'control:family_mix:' + scenario,
                                                    'prepared_identity': {'base': scenario}}
                    for scenario in SCENARIOS}
    bases = {name: native[alias['native_role']] for name, alias in equivalences.items()}
    plan = {'lane': body['lane'], 'experiments': [{'item_id': 'ITEM1'}],
            'account_jobs': jobs, 'delivery_contract': {'version': 107,
                'mandate_sha256': 'd' * 64, 'base_role': 'deployed',
                'base_provider': provider, 'sessions': dates},
            'signed_suite': {'trial_id': service['trial_id'], 'candidate_role': 'candidate',
                             'definition_sha256': service['definition_sha256'],
                             'plan_sha256': canonical_hash(service),
                             'build_sha256': service['build_sha256']}}
    plan_ref = session_saved(tmp_path / 'campaign-plan.json', plan)
    workload = {'plan_id': canonical_hash(plan), 'native_accounts': native,
                'base_accounts': bases, 'base_equivalences': equivalences}
    workload_ref = session_saved(tmp_path / 'workload.json', workload)
    spec = {'kind': 'campaign', 'comparison_id': 'campaign:' + canonical_hash(plan) + ':ITEM1',
            'campaign_id': canonical_hash(plan), 'item_id': 'ITEM1',
            'plan_ref': plan_ref, 'workload_ref': workload_ref,
            'mandate_sha256': 'd' * 64, 'base_role': 'deployed',
            'sessions': dates, 'window': {'start': dates[0], 'end': dates[-1]},
            'initial_cash': 100000, 'accounts': {**native, **bases},
            'result_path': str(tmp_path / 'result.json'), 'account_root': str(tmp_path / 'books')}
    return locals()


@pytest.mark.parametrize('case', ['original', 'global_eight', 'live_daily'], indirect=True)
def test_signed_scope_and_native_subset_reject_missing_roles_build_task_and_base_alias(case):
    body, mandate, tmp_path = case['body'], case['mandate'], case['tmp_path']
    binding.start_delivery(body, mandate, tmp_path, case['spec'])
    chosen = case['plans']['continuous']
    assert binding.require_binding(body, mandate, tmp_path, dispatch=True,
                                   order_plan=(chosen['trial_id'], chosen['definition_sha256'])) is None
    with pytest.raises(EvidenceError, match='differs from the frozen signed batch'):
        binding.require_binding(body, mandate, tmp_path, dispatch=True, order_plan=('other', '0'*64))

    for change, pattern in (('accounts', 'complete role matrix'), ('build_sha256', 'approved plan'),
                            ('task_id', 'approved plan')):
        altered = deepcopy(case['plans']['continuous'])
        if change == 'accounts':
            altered['accounts'].pop()
        elif change == 'build_sha256':
            altered[change] = '0' * 64
        else:
            altered[change] = 'another-task'
        manifest = deepcopy(case['transport'])
        manifest['plan_refs']['continuous'] = saved(tmp_path / (change + '-plan.json'), altered)
        changed_mandate = deepcopy(mandate)
        changed_mandate['efficiency_policy']['service_execution_ref'] = saved(
            tmp_path / (change + '-transport.json'), manifest)
        with pytest.raises(Exception, match=pattern):
            binding.start_delivery(body, changed_mandate, tmp_path, case['spec'])

    bad_spec = deepcopy(case['spec'])
    bad_spec['accounts']['base:candidate:normal'] = case['native']['candidate:normal']
    with pytest.raises(Exception, match='Base alias'):
        binding.start_delivery(body, mandate, tmp_path, bad_spec)

    annual_plan = deepcopy(case['plan'])
    approved = case['plans']['cash_start_2021']
    annual_plan['signed_suite'] = {**annual_plan['signed_suite'],
                                   'trial_id': approved['trial_id'],
                                   'plan_sha256': canonical_hash(approved)}
    annual_plan['delivery_contract']['sessions'] = case['dates'][2:]
    annual_ref = session_saved(tmp_path / 'annual-plan.json', annual_plan)
    annual_workload = deepcopy(case['workload'])
    annual_workload['plan_id'] = canonical_hash(annual_plan)
    annual_workload_ref = session_saved(tmp_path / 'annual-workload.json', annual_workload)
    annual_spec = {**case['spec'], 'plan_ref': annual_ref, 'workload_ref': annual_workload_ref,
                   'campaign_id': canonical_hash(annual_plan), 'sessions': case['dates'][2:],
                   'window': {'start': case['dates'][2], 'end': case['dates'][-1]}}
    binding.start_delivery(body, mandate, tmp_path, annual_spec)
    annual_spec['sessions'] = case['dates']
    annual_spec['window']['start'] = case['dates'][0]
    with pytest.raises(Exception, match='native campaign scope|cohort calendar'):
        binding.start_delivery(body, mandate, tmp_path, annual_spec)


@pytest.mark.parametrize('case', ['live_daily'], indirect=True)
def test_signed_cost_policy_rejects_a_stale_cohort_or_candidate_address(case):
    tmp_path = case['tmp_path']
    altered = deepcopy(case['plans']['continuous'])
    altered['execution'].pop('cost_policy')
    transport = deepcopy(case['transport'])
    transport['plan_refs']['continuous'] = saved(tmp_path / 'stale-cohort.json', altered)
    mandate = deepcopy(case['mandate'])
    mandate['efficiency_policy']['service_execution_ref'] = saved(tmp_path / 'mixed-cost-suite.json', transport)
    with pytest.raises(Exception, match='cost policy differs across cohorts'):
        binding.start_delivery(case['body'], mandate, tmp_path, case['spec'])

    workload = deepcopy(case['workload'])
    account = workload['native_accounts']['candidate:normal']
    account['identity']['slippage_bps'] = 5
    account['account_id'] = canonical_hash(account['identity'])
    spec = deepcopy(case['spec'])
    spec['accounts']['candidate:normal'] = account
    spec['workload_ref'] = session_saved(tmp_path / 'stale-cost-workload.json', workload)
    with pytest.raises(Exception, match='cost policy differs from the approved account job'):
        binding.start_delivery(case['body'], case['mandate'], tmp_path, spec)


@pytest.mark.parametrize('case', ['original', 'live_daily'], indirect=True)
def test_signed_finish_verifies_real_signature_full_bundle_and_native_identities(case, monkeypatch):
    from quant_research.adapters import central

    tmp_path, spec, service = case['tmp_path'], case['spec'], case['plans']['continuous']
    root = Path(spec['account_root'])
    service_accounts, members, objects = [], {}, {}
    for row in service['accounts']:
        identity = {'role': row['role'], 'scenario': row['scenario'],
                    **execution_identity_fields(service['execution'], row['scenario'])}
        aid = canonical_hash(identity)
        member = 'accounts/' + aid + '/manifest.json'
        ref = saved(tmp_path / 'signed' / member,
                    {'identity': identity, 'audit': {'status': 'passed'}, 'tables': {}})
        members[member] = {'sha256': ref['sha256'], 'byte_size': ref['bytes']}
        objects[ref['sha256']] = Path(ref['path'])
        service_accounts.append({**row, 'computation_id': aid,
                                 'evidence': [{'path': member, 'sha256': ref['sha256'],
                                               'bytes': ref['bytes']}]})
        if any(job['account_id'] == aid for job in case['native'].values()):
            local = root / member
            local.parent.mkdir(parents=True, exist_ok=True)
            local.write_bytes(Path(ref['path']).read_bytes())
    bundle_ref = session_saved(tmp_path / 'bundle.json', {'schema': 1, 'files': members})
    objects[bundle_ref['sha256']] = Path(bundle_ref['path'])
    artifact = {'sha256': bundle_ref['sha256'], 'bytes': Path(bundle_ref['path']).stat().st_size}
    manifest = {'schema': ATTESTATION_SCHEMA, 'environment': 'engineering',
                'key_id': 'test-key', 'run_id': 'a' * 32, 'trial_id': service['trial_id'],
                'task_id': case['body']['run_id'], 'lane': case['body']['lane'],
                'definition_sha256': service['definition_sha256'],
                'plan_revision': service['plan_revision'], 'plan_sha256': canonical_hash(service),
                'build_sha256': service['build_sha256'], 'audit_version': 'v1',
                'attested_at': '2026-12-02T00:00:00Z', 'accounts': service_accounts,
                'evaluation': {'status': 'passed'}, 'artifact_ref': artifact}
    if 'cost_policy' in service['execution']:
        manifest['audit_version'] = 'trend_round_live_daily_cost_v1'
        manifest['evaluation'].update(cost_policy=LIVE_DAILY_COST, scenario_slippage_bps=LIVE_DAILY_SLIPPAGE)
    envelope_ref = session_saved(tmp_path / 'envelope.json', sign_manifest(manifest, case['signer']))
    proof_ref = session_saved(tmp_path / 'verification.json',
                      {'run_id': manifest['run_id'], 'trial_id': service['trial_id'],
                       'scope': 'engineering', 'verified_accounts': len(service_accounts),
                       'artifact': artifact})
    accounts = {name: {**row, 'manifest_sha256': members[
        'accounts/' + row['account_id'] + '/manifest.json']['sha256'], 'audit': {'status': 'passed'}}
                for name, row in case['native'].items()}
    result = {'status': 'completed', 'plan_id': spec['campaign_id'], 'item_id': spec['item_id'],
              'delivery_comparison_id': spec['comparison_id'], 'accounts': accounts,
              'base_accounts': {name: accounts[alias['native_role']]
                                for name, alias in case['equivalences'].items()},
              'base_equivalences': case['equivalences'],
              'signed_service': {'verification_ref': proof_ref, 'envelope_ref': envelope_ref,
                                 'artifact_bundle_ref': bundle_ref, 'service_artifact_ref': artifact}}
    result_ref = session_saved(Path(spec['result_path']), result)

    opened = []

    class Archive:
        def __init__(self):
            opened.append(self)
        def batch_connections(self):
            return nullcontext()
        def resolve_many(self, digests, *, expected_sizes=None):
            values = digests if expected_sizes is None else expected_sizes
            for digest in values:
                path = objects[digest]
                assert file_hash(path) == digest
                if expected_sizes is not None:
                    assert path.stat().st_size == expected_sizes[digest]
            return {digest: objects[digest] for digest in values}

    loaded = []
    class Source:
        def __init__(self, root):
            self.root = Path(root)
        def load_account(self, aid, identity, *, required):
            local = read_json(self.root / 'accounts' / aid / 'manifest.json')
            assert required and local['identity'] == identity
            loaded.append(aid)
            return {}, local

    monkeypatch.setattr(central, 'CentralStore', lambda **_kwargs: Archive())
    monkeypatch.setattr(binding, 'RunStore', Source)
    token = session._operation_workloads.set({})
    try:
        for _ in range(2):
            binding.finish_delivery(case['body'], case['mandate'], tmp_path, spec,
                                    correct=True, evidence_refs=[result_ref])
        assert len(loaded) == len(set(loaded)) == len(case['native'])
        path = root / 'accounts' / loaded[0] / 'manifest.json'
        raw = path.read_bytes()
        path.write_bytes(raw + b' ')
        with pytest.raises(Exception, match='account changed during registration'):
            binding.finish_delivery(case['body'], case['mandate'], tmp_path, spec,
                                    correct=True, evidence_refs=[result_ref])
        path.write_bytes(raw)
    finally:
        session._operation_workloads.reset(token)
    assert len(opened) == 1
    binding.finish_delivery(case['body'], case['mandate'], tmp_path, spec,
                            correct=True, evidence_refs=[result_ref])
    assert len(opened) == 2
    assert len(loaded) == 2 * len(case['native'])

    valid = read_json(envelope_ref['path'])
    wrong = deepcopy(valid['manifest'])
    wrong_row = next(row for row in wrong['accounts']
                     if row['role'] == 'candidate' and row['scenario'] == 'normal')
    wrong_row['computation_id'] = 'f' * 64
    wrong_ref = session_saved(Path(envelope_ref['path']), sign_manifest(wrong, case['signer']))
    result['signed_service']['envelope_ref'] = wrong_ref
    wrong_result_ref = session_saved(Path(spec['result_path']), result)
    with pytest.raises(Exception, match='computation identity differs'):
        binding.finish_delivery(case['body'], case['mandate'], tmp_path, spec,
                                correct=True, evidence_refs=[wrong_result_ref])

    envelope = deepcopy(valid)
    envelope['signature'] = '0' * 128
    tampered_ref = session_saved(Path(envelope_ref['path']), envelope)
    result['signed_service']['envelope_ref'] = tampered_ref
    tampered_result_ref = session_saved(Path(spec['result_path']), result)
    with pytest.raises(Exception, match='invalid_attestation_signature'):
        binding.finish_delivery(case['body'], case['mandate'], tmp_path, spec,
                                correct=True, evidence_refs=[tampered_result_ref])

    result.pop('signed_service')
    unsigned_ref = session_saved(Path(spec['result_path']), result)
    with pytest.raises(Exception, match='campaign result differs'):
        binding.finish_delivery(case['body'], case['mandate'], tmp_path, spec,
                                correct=True, evidence_refs=[unsigned_ref])
