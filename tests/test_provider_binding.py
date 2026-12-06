from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest

from quant_research.adapters.performance_gate import PerformanceGate
from quant_research.adapters.storage import write_json, read_json
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.continuity import provider_binding as binding


@pytest.mark.parametrize('repaired', [False, True])
def test_rust_review_authenticates_original_job_and_computation_once(tmp_path, monkeypatch, repaired):
    from quant_research.adapters import central
    from quant_research.continuity.session import _operation_workloads
    from quant_research_backtest_service import protocol, trend_order_contract, trend_round

    def freeze(name, value):
        path = tmp_path / name
        write_json(path, value)
        return binding.reference(path)

    job_reads = []
    run_id = 'a' * 32
    role = {'role': 'rule', 'cohort': 'continuous', 'scenario': 'normal'}
    service_plan = {'runner': 'historical', 'trial_id': 'suite', 'task_id': 'research',
                    'plan_revision': 1, 'accounts': [role],
                    'definition_sha256': 'b' * 64, 'build_sha256': 'c' * 64}
    actual_plan = (dict(service_plan, definition_sha256='d' * 64, build_sha256='e' * 64,
                        plan_revision=2) if repaired else service_plan)
    candidate = 'candidate:normal'
    identity = {'delay': 1}
    account_id = canonical_hash(identity)
    member = 'accounts/' + account_id + '/manifest.json'
    manifest_sha = 'd' * 64
    bundle = freeze('bundle.json', {'schema': 1, 'files': {member: {'sha256': manifest_sha}}})
    artifact = {key: bundle[key] for key in ('bytes', 'sha256')}
    envelope = {'manifest': {**{field: actual_plan[field] for field in
                              ('trial_id', 'task_id', 'plan_revision', 'definition_sha256', 'build_sha256')},
                'environment': 'engineering', 'lane': 'trend_following', 'schema': protocol.RESULT_SCHEMA,
                'audit_version': 'rust', 'attested_at': 'frozen', 'evaluation': {'scope': 'trend'},
                'run_id': run_id, 'plan_sha256': canonical_hash(actual_plan), 'artifact_ref': artifact,
                'accounts': [{**role, 'computation_id': account_id,
                              'evidence': [{'path': member, 'sha256': manifest_sha}]}]}}
    proof = freeze('verified.json', {'trial_id': 'suite', 'run_id': run_id, 'scope': 'engineering',
                                     'verified_accounts': 1, 'artifact': artifact})
    account = {'account_id': account_id, 'identity': identity, 'manifest_sha256': manifest_sha}
    spec = {'campaign_id': 'campaign', 'item_id': 'item', 'comparison_id': 'comparison',
            'accounts': {candidate: {'account_id': account_id, 'identity': identity}}}
    result = {'plan_id': 'campaign', 'item_id': 'item', 'delivery_comparison_id': 'comparison',
              'status': 'completed', 'accounts': {candidate: account}, 'base_accounts': {}, 'base_equivalences': {},
              'signed_service': {'envelope_ref': freeze('original.json', envelope), 'artifact_bundle_ref': bundle,
                                 'verification_ref': proof, 'service_artifact_ref': artifact}}
    transport = {'receipt_schema': protocol.RESULT_SCHEMA, 'environment': 'engineering',
                 'archive_root': str(tmp_path), 'store_prefix': 'qr_fixture_',
                 'build_sha256': service_plan['build_sha256']}
    plan = {'account_jobs': [(candidate, 'candidate', 1., 1, False)]}
    workload = {'base_equivalences': {}, 'base_accounts': {}, 'native_accounts': {candidate: account}}
    original = (transport, {'continuous': service_plan}, None, None)
    monkeypatch.setattr(binding, '_signed_service_scope', lambda *args: original)

    def frozen_comparison(spec, mandate, workspace, plans, runtime, definition):
        assert plans['continuous'] == service_plan
        return 'continuous', service_plan, 'rule', plan, workload

    monkeypatch.setattr(binding, '_signed_service_spec', frozen_comparison)
    if repaired:
        monkeypatch.setattr(binding, '_signed_service_execution_scope', lambda *args, original:
                            (dict(original[0], build_sha256=actual_plan['build_sha256']),
                             {'continuous': actual_plan}, None, None))
    monkeypatch.setattr(central, 'CentralStore', lambda **kwargs: SimpleNamespace(batch_connections=nullcontext))
    monkeypatch.setattr(protocol, 'receipt_authority', lambda *_: lambda rid: (
        job_reads.append(rid) or {'state': 'succeeded', 'attestation': envelope}))
    monkeypatch.setattr(trend_order_contract, 'financial_execution', lambda plan: {})
    monkeypatch.setattr(trend_round, 'check_cost_attestation', lambda *args: None)

    def inspect(result):
        body = {'run_id': 'research', 'lane': 'trend_following'}
        if repaired:
            body['signed_service_repair'] = {'transport_ref': 'successor'}
        return binding._signed_service_result(body, {}, tmp_path, spec, result, receipt_only=True)

    token = _operation_workloads.set({})
    try:
        assert inspect(result) == inspect(result) == {candidate: account}
        assert job_reads == [run_id]
        changed = deepcopy(result)
        changed['accounts'][candidate]['manifest_sha256'] = 'e' * 64
        with pytest.raises(EvidenceError, match='account manifest binding differs'):
            inspect(changed)
        forged = deepcopy(envelope)
        forged['manifest']['evaluation']['scope'] = 'forged'
        changed['signed_service']['envelope_ref'] = freeze('forged.json', forged)
        with pytest.raises(protocol.ServiceError, match='registered_result_differs'):
            inspect(changed)
        if repaired:
            original_build = deepcopy(envelope)
            original_build['manifest'].update({field: service_plan[field] for field in
                                              ('definition_sha256', 'build_sha256', 'plan_revision')},
                                             plan_sha256=canonical_hash(service_plan))
            changed['signed_service']['envelope_ref'] = freeze('old-build.json', original_build)
            with pytest.raises(protocol.ServiceError, match='registered_result_differs|attestation_scope_differs'):
                inspect(changed)
    finally:
        _operation_workloads.reset(token)


def context(tmp_path, monkeypatch):
    version = 'a' * 64
    group = dict(lane='equity_market_neutral', model_key='stock_original',
                 comparable_key='stock-243-sessions-original-10-roles', entry_version=version,
                 max_inflight=1, baseline_ref=None, output_root=str(tmp_path/'delivery'))
    accepted = tmp_path/'accepted.json'
    write_json(accepted, dict(schema='performance_gate_acceptance_v1', lane=group['lane'],
        comparable_key=group['comparable_key'], entry_version=version, stage='research_delivery',
        max_inflight=1, status='passed', correctness_passed=True))
    group['acceptance_ref'] = binding.reference(accepted)
    gate = PerformanceGate(tmp_path/'gate', require_nas=False)
    original_gate = binding.PerformanceGate
    monkeypatch.setattr(binding, 'PerformanceGate', lambda root: original_gate(root, require_nas=False))
    value = {'pilot': True, 'closure_group': group}
    compute_group = {'lane': group['lane'], 'comparable_key': group['comparable_key'] + '-compute',
                     'stage': 'compute', 'baseline_ref': None}
    compute_accepted = tmp_path/'compute-accepted.json'
    write_json(compute_accepted, dict(schema='performance_gate_acceptance_v1', lane=group['lane'],
        comparable_key=compute_group['comparable_key'], entry_version=version, stage='compute',
        max_inflight=1, status='passed', correctness_passed=True))
    compute_group['acceptance_ref'] = binding.reference(compute_accepted)
    pool = SimpleNamespace(envelope={'groups': {'stock_original': compute_group},
                           'gate_root': str(tmp_path/'gate')}, core={'max_workers': 1},
                           entry_version=version, gate=gate)
    job_path = tmp_path/'finite-job-ref-fixture.json'
    write_json(job_path, {'scope': 'mock delivery context only; no account dispatch'})
    inventory = {'schema': 'native_provider_execution_jobs_v1',
                 'comparisons': {'trial1': {'model_key': 'stock_original',
                     'jobs': {'candidate': binding.reference(job_path)}}}}
    monkeypatch.setattr(binding, 'load_binding', lambda *a, **kw: (value, pool, inventory))
    body = {'lane': group['lane'], 'provider_execution_ref': {'path': 'pinned binding'}}
    spec = {'trial_id': 'trial1', 'comparison_id': 'comparison1', 'candidate_id': 'cid1'}
    return body, {}, spec, gate, group


def test_delivery_wait_is_in_clock_and_next_cell_is_not_same_cell(tmp_path, monkeypatch):
    body, mandate, spec, gate, group = context(tmp_path, monkeypatch)
    clock = iter([100., 137.])
    monkeypatch.setattr(binding.time, 'perf_counter', lambda: next(clock))
    binding.start_delivery(body, mandate, tmp_path, spec)
    evidence = tmp_path/'proof.json'
    write_json(evidence, {'actual': 'complete accounts and original audit'})
    binding.finish_delivery(body, mandate, tmp_path, spec, correct=True,
                            evidence_refs=[binding.reference(evidence)])
    observation = next((tmp_path/'delivery').glob('*/observation.json'))
    assert read_json(observation)['wall_seconds'] == 37.
    assert gate.check(group['lane'], group['comparable_key'])['successful_cells'] == 1
    with pytest.raises(EvidenceError, match='already reserved'):
        binding.start_delivery(body, mandate, tmp_path, spec)


def test_missing_clock_blocks_new_delivery_but_preserves_account_evidence(tmp_path, monkeypatch):
    body, mandate, spec, gate, group = context(tmp_path, monkeypatch)
    binding.start_delivery(body, mandate, tmp_path, spec)
    monkeypatch.setattr(binding.platform, 'node', lambda: 'different-host-after-start')
    evidence = tmp_path/'saved-account.json'
    write_json(evidence, {'original': 'preserved'})
    original = evidence.read_bytes()
    binding.finish_delivery(body, mandate, tmp_path, spec, correct=True,
                            evidence_refs=[binding.reference(evidence)])
    assert evidence.read_bytes() == original
    assert not gate.check(group['lane'], group['comparable_key'])['allowed']
    with pytest.raises(EvidenceError, match='dispatch is blocked'):
        binding.start_delivery(body, mandate, tmp_path, {**spec, 'comparison_id': 'next'})


@pytest.mark.parametrize('mandate', [
    {'efficiency_policy': {'require_provider_pool': True}},
    {'purpose': 'research', 'period_coverage_policy': {'frozen_native_scope': True}},
])
def test_required_transport_cannot_silently_fall_back_to_serial(tmp_path, mandate):
    with pytest.raises(EvidenceError, match='required before dispatch'):
        binding.require_binding({'lane': 'adaptive_etf_rotation'}, mandate, tmp_path, dispatch=True)


def test_process_configuration_drift_changes_bound_environment(monkeypatch):
    from quant_research.continuity.contracts import environment_identity
    old = environment_identity()
    monkeypatch.setenv('OMP_NUM_THREADS', 'different-from-accepted-profile')
    assert environment_identity() != old


def test_binding_requires_exact_evidence_before_opening_provider(tmp_path):
    path = tmp_path/'binding.json'
    write_json(path, {'schema': 'wrong'})
    ref = binding.reference(path)
    path.write_text('{"changed":true}', encoding='utf8')
    with pytest.raises(EvidenceError):
        binding.load_binding(ref, tmp_path, lane='equity_market_neutral')


def test_public_campaign_without_task_cannot_silently_enter_serial(tmp_path):
    from quant_research.runner import run_campaign
    with pytest.raises(EvidenceError, match='requires its task ledger'):
        run_campaign(SimpleNamespace(lane='adaptive_etf_rotation'), tmp_path/'no-write')
    assert not (tmp_path/'no-write').exists()


def test_failed_registration_reservation_is_not_automatically_cleared(tmp_path, monkeypatch):
    body, mandate, spec, gate, group = context(tmp_path, monkeypatch)
    binding.start_delivery(body, mandate, tmp_path, spec)
    # Simulate a failed Central CAS after the NAS reservation was saved.
    assert gate.check(group['lane'], group['comparable_key'])['pending_count'] == 1
    with pytest.raises(EvidenceError, match='already reserved'):
        binding.start_delivery(body, mandate, tmp_path, spec)
    assert gate.check(group['lane'], group['comparable_key'])['successful_cells'] == 0


def extension_context(monkeypatch):
    from copy import deepcopy
    old_binding = {'pilot': True, 'closure_group': {'baseline': 'original fixed five',
                   'lane': 'adaptive_etf_rotation', 'comparable_key': 'original-delivery-group'}}
    new_binding = deepcopy(old_binding)
    core = {'max_workers': 3, 'approved_models': {'actual': {'execution_contract': 'original rules'}}}
    envelope = {'gate_root': 'same', 'output_root': 'same', 'parent_writer_authority_ref': None,
                'groups': {'actual': {'baseline_ref': 'same'}}, 'authorizations': {
                    'actual': {'provider_sha256': ['p1'], 'financial_contract_sha256': ['f1']}}}
    old_pool = SimpleNamespace(entry_version='fixed', core=core, envelope=envelope,
                              gate=SimpleNamespace(check=lambda *args: {'pending_count': 0}))
    new_pool = deepcopy(old_pool)
    new_pool.envelope['authorizations']['actual']['provider_sha256'].append('p2')
    new_pool.envelope['authorizations']['actual']['financial_contract_sha256'].append('f2')
    old_jobs = {'comparisons': {'trial1': {'jobs': {'candidate': 'original complete NI'}}}}
    new_jobs = deepcopy(old_jobs)
    new_jobs['comparisons']['trial2'] = {'jobs': {'candidate': 'new complete NI'}}
    items = {'old': (old_binding, old_pool, old_jobs), 'new': (new_binding, new_pool, new_jobs)}
    monkeypatch.setattr(binding, 'load_binding', lambda ref, *args, **kw: items[ref])
    body = {'comparisons': [{'comparison_id': 'c1'}], 'deliveries': [{'comparison_id': 'c1'}]}
    state = {'lane': 'adaptive_etf_rotation', 'lease': None, 'trials': {
        'trial1': {'status': 'completed'}, 'trial2': {'status': 'planned'}}}
    return items, body, state


def test_new_cell_authorization_preserves_original_baseline_and_previous_jobs(tmp_path, monkeypatch):
    items, body, state = extension_context(monkeypatch)
    binding.extend_binding('old', 'new', body, state, tmp_path)
    assert items['new'][1].entry_version == items['old'][1].entry_version
    items['new'][2]['comparisons']['trial1']['jobs']['candidate'] = 'changed prior NI'
    with pytest.raises(EvidenceError, match='previously frozen'):
        binding.extend_binding('old', 'new', body, state, tmp_path)


@pytest.mark.parametrize('change', ['baseline', 'version', 'authority', 'pilot', 'authorization'])
def test_appending_cells_cannot_reset_gate_or_change_execution_rules(tmp_path, monkeypatch, change):
    items, body, state = extension_context(monkeypatch)
    old, new = items['old'], items['new']
    if change == 'baseline':
        new[0]['closure_group']['baseline'] = 'reset'
    elif change == 'version':
        new[1].entry_version = 'new engine'
    elif change == 'authority':
        new[1].envelope['parent_writer_authority_ref'] = 'different'
    elif change == 'pilot':
        old[0]['pilot'], new[0]['pilot'] = False, True
    else:
        new[1].envelope['authorizations']['actual']['provider_sha256'] = ['p2']
    with pytest.raises(EvidenceError):
        binding.extend_binding('old', 'new', body, state, tmp_path)


def test_appending_authorization_requires_existing_delivery_closed(tmp_path, monkeypatch):
    _, body, state = extension_context(monkeypatch)
    body['deliveries'] = []
    with pytest.raises(EvidenceError, match='existing comparison'):
        binding.extend_binding('old', 'new', body, state, tmp_path)


def test_compute_uses_bound_pool_and_retains_original_evaluator_layout(tmp_path, monkeypatch):
    """Actual spawn + original fixture factory + original execute/readback/audit."""
    import os
    import subprocess
    import sys
    if os.environ.get('PYTHONHASHSEED', 'random') in ('', 'random'):
        # Spawned providers must have the parent's actual interpreter hash seed.
        subprocess.run([sys.executable, '-m', 'pytest', '-q',
                        __file__ + '::test_compute_uses_bound_pool_and_retains_original_evaluator_layout'],
                       env=dict(os.environ, PYTHONHASHSEED='0'), check=True)
        return
    from test_continuity import setup_case, trial
    from quant_research.continuity import execution
    from quant_research.continuity import provider_pool
    from quant_research.core.experiment import canonical_hash
    from quant_research.adapters.storage import RunStore, json_value
    # Exercise the real spawned engineering pool in this test's disposable store.
    # The NAS admission and parent-writer checks have separate path-boundary tests.
    from functools import partial
    monkeypatch.setattr(provider_pool, 'ProviderPool', partial(provider_pool.ProviderPool, require_nas=False))
    monkeypatch.setattr(binding, 'PerformanceGate', partial(binding.PerformanceGate, require_nas=False))
    monkeypatch.setattr(binding, 'resolved_nas_unc', lambda path:
                        Path(path).resolve() if Path(path).resolve().is_relative_to(tmp_path) else None)

    ledger, _, dates = setup_case(tmp_path/'lane', periods=40)
    t = trial(ledger, dates)
    t['data_refs'][0]['path'] = str((ledger.workspace/'prices.csv').resolve())
    ledger.plan(t)
    request = execution.request_for(ledger.status()['state'], t['trial_id'], ledger.workspace)
    request['mandate']['efficiency_policy'] = {'require_provider_pool': True}
    request['mandate_sha256'] = canonical_hash(request['mandate'])
    jobs, contracts, roles = {}, [], {}
    for role, provider in execution.definitions(request).items():
        prepared = execution.prepare(provider, request, ledger.workspace)
        roles[role] = prepared
        scenarios = [{'name': name, 'cost': cost, 'delay': delay, 'withdrawal': False,
            'expected_identity': json_value(execution.account_request(request, provider, prepared, cost, delay))}
            for name, (cost, delay) in execution.variants(request['execution']).items()]
        job = dict(schema='provider_pool_job_v1', job_id='test-'+role, cell_id='fixture:T1:'+role,
            model_key='fixture_original', lane=request['lane'], provider=provider,
            provider_sha256=canonical_hash(provider), request=request, selection=None,
            scenarios=scenarios, computation_mode='continuity', input_refs=[])
        job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
        job['input_refs'] = [binding.reference(path) for path, _ in
                             set(provider_pool._nested_refs(provider_pool._contract(job)))]
        contracts.append(job['financial_contract_sha256'])
        path = tmp_path/(role+'.job.json')
        write_json(path, job)
        jobs[role] = binding.reference(path)
    providers = list(execution.definitions(request).values())
    core_path = tmp_path/'execution.json'
    first_role = next(iter(jobs))
    first_job = read_json(jobs[first_role]['path'])
    model_contract = provider_pool.derive_execution_contract(roles[first_role], first_job, ['execution_rules'])
    write_json(core_path, dict(schema='provider_pool_execution_v2', purpose='engineering_fixture',
        runtime=request['runtime'], environment=request['environment'], max_workers=1,
        approved_models={'fixture_original': {'lane': request['lane'],
            'execution_contract': model_contract}}))
    version = binding.reference(core_path)['sha256']
    accepted = tmp_path/'compute.accepted.json'
    write_json(accepted, dict(schema='performance_gate_acceptance_v1', lane=request['lane'],
        comparable_key='fixture-compute', entry_version=version, stage='compute',
        max_inflight=1, status='passed', correctness_passed=True))
    profile = tmp_path/'profile.json'
    write_json(profile, dict(schema='provider_pool_profile_v2', execution_ref=binding.reference(core_path),
        output_root=str(tmp_path/'computed'), parent_writer_authority_ref=None,
        authorizations={'fixture_original': {'provider_sha256': list({canonical_hash(p) for p in providers}),
                                            'financial_contract_sha256': contracts}},
        gate_root=str(tmp_path/'gates'), groups={'fixture_original': dict(lane=request['lane'],
            comparable_key='fixture-compute', stage='compute', acceptance_ref=binding.reference(accepted), baseline_ref=None)}))
    inventory = tmp_path/'jobs.json'
    write_json(inventory, dict(schema='native_provider_execution_jobs_v1', comparisons={
        'T1': {'model_key': 'fixture_original', 'jobs': jobs}}))
    bound = tmp_path/'binding.json'
    delivery_accepted = tmp_path/'delivery.accepted.json'
    write_json(delivery_accepted, dict(schema='performance_gate_acceptance_v1', lane=request['lane'],
        comparable_key='fixture-delivery', entry_version=version, stage='research_delivery',
        max_inflight=1, status='passed', correctness_passed=True))
    write_json(bound, dict(schema='native_provider_execution_binding_v1', profile_ref=binding.reference(profile),
        jobs_ref=binding.reference(inventory), pilot=True, closure_group=dict(lane=request['lane'],
        model_key='fixture_original', comparable_key='fixture-delivery', entry_version=version,
        acceptance_ref=binding.reference(delivery_accepted), baseline_ref=None, max_inflight=1,
        output_root=str(tmp_path/'delivery'))))
    request = {**request, 'provider_execution_ref': binding.reference(bound)}
    root = tmp_path/'original-output'
    execution.compute(request, root, ledger.workspace)
    result = read_json(root/'accounts.json')
    assert set(result['accounts']) == {r+':'+s for r in roles for s in ('normal','cost','delay')}
    assert read_json(root/'provider-pool-run.json')['submitted'] == len(roles)
    for saved in result['accounts'].values():
        assert saved['audit']['status'] == 'passed'
        assert RunStore(root).load_account(saved['account_id'], saved['identity'], required=True)
    execution.evaluate(request, root, ledger.workspace)

    # The real native campaign boundary preserves original native NIs, true
    # Base inventory and alias counters, using the same spawned transport.
    from quant_research.runner import account_identity, computation_identity
    native_jobs, work, native_contracts = {}, {}, []
    for role, job_ref in jobs.items():
        job = read_json(job_ref['path'])
        p = roles[role]
        for scenario in job['scenarios']:
            scenario['expected_identity'] = json_value(account_identity(p['adapter'], p['targets'], p['details'],
                cost=scenario['cost'], delay=scenario['delay'], withdrawal=False,
                computation_files=computation_identity(p['adapter'])))
            work[role+':'+scenario['name']] = {**p, 'identity': scenario['expected_identity']}
        job.update(job_id='native-'+role, cell_id='native-fixture-'+role, computation_mode='native')
        job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
        job['input_refs'] = [binding.reference(path) for path, _ in
                             set(provider_pool._nested_refs(provider_pool._contract(job)))]
        native_contracts.append(job['financial_contract_sha256'])
        path = tmp_path/('native-'+role+'.json')
        write_json(path, job)
        native_jobs[role] = binding.reference(path)
    # An exact duplicate original role is an alias, not another computation.
    work['reverse_alias'] = work['candidate:normal']
    profile_value = read_json(profile)
    profile_value['output_root'] = str(tmp_path/'native-computed')
    profile_value['authorizations']['fixture_original']['financial_contract_sha256'] += native_contracts
    profile2 = tmp_path/'native-profile.json'
    write_json(profile2, profile_value)
    inventory2 = tmp_path/'native-jobs.json'
    write_json(inventory2, dict(schema='native_provider_execution_jobs_v1', comparisons={
        'campaign:fixture:C1': {'model_key': 'fixture_original', 'jobs': native_jobs}}))
    bound_value = read_json(bound)
    bound_value.update(profile_ref=binding.reference(profile2), jobs_ref=binding.reference(inventory2))
    bound2 = tmp_path/'native-binding.json'
    write_json(bound2, bound_value)
    native_root = tmp_path/'native-campaign-output'
    cache = RunStore(native_root/'_accounts')
    _, native_refs = binding.campaign_accounts({'lane': request['lane'],
        'provider_execution_ref': binding.reference(bound2)}, request['mandate'], ledger.workspace,
        'campaign:fixture:C1', work, cache, native_root, account_cache=None)
    assert set(native_refs) == set(work)
    first, alias = native_refs['candidate:normal'], native_refs['reverse_alias']
    assert first['account_id'] == alias['account_id']
    assert first['reused'] is False and alias['reused'] is True and alias['cache_origin'] == 'run'
    assert all(ref['identity'] == work[role]['identity'] for role, ref in native_refs.items())
    # Missing true Base is rejected before a second account dispatch.
    from copy import deepcopy
    incomplete = deepcopy(work)
    incomplete.pop('research_champion:normal')
    with pytest.raises(EvidenceError, match='omits|controls and true Base'):
        binding.campaign_accounts({'lane': request['lane'], 'provider_execution_ref': binding.reference(bound2)},
            request['mandate'], ledger.workspace, 'campaign:fixture:C1', incomplete, cache,
            tmp_path/'must-not-replay', account_cache=None)

def test_append_after_central_delivery_crash_must_close_original_reservation_first(tmp_path, monkeypatch):
    """A delivery row alone cannot replace the binding of an unobserved attempt."""
    from copy import deepcopy
    body, mandate, spec, gate, group = context(tmp_path, monkeypatch)
    binding.start_delivery(body, mandate, tmp_path, spec)
    old_ref = deepcopy(body['provider_execution_ref'])
    new_ref = {'path': 'next pinned binding'}
    started_path = next((tmp_path/'delivery').glob('*/started.json'))
    original_started = started_path.read_bytes()
    # Simulate the real crash gap: Central has its delivery row, but no
    # observation has been written or accepted by the closure performance gate.
    body['comparisons'] = [spec]
    body['deliveries'] = [{'comparison_id': spec['comparison_id'], 'status': 'completed'}]
    items, _, task_state = extension_context(monkeypatch)
    task_state['lane'] = body['lane']
    for value, pool, inventory in items.values():
        value['closure_group'] = deepcopy(group)
        pool.entry_version = group['entry_version']
        pool.gate = gate
        pool.envelope['groups'] = {}
        pool.envelope['gate_root'] = str(tmp_path/'gate')
    monkeypatch.setattr(binding, 'load_binding', lambda reference, *args, **kwargs:
                        items['old'] if reference == old_ref else items['new'])
    state_path = gate._folder(group['lane'], group['comparable_key'])/'state.json'
    pending_snapshot = state_path.read_bytes()
    with pytest.raises(EvidenceError, match='close original provider delivery reservations'):
        binding.extend_binding(old_ref, new_ref, body, task_state, tmp_path)
    assert body['provider_execution_ref'] == old_ref
    assert state_path.read_bytes() == pending_snapshot
    assert gate.check(group['lane'], group['comparable_key'])['pending_count'] == 1
    assert not (started_path.parent/'observation.json').exists()
    evidence_path = tmp_path/'original-closed-evidence.json'
    write_json(evidence_path, {'status': 'passed', 'scope': 'saved original fixture evidence'})
    binding.finish_delivery(body, mandate, tmp_path, spec, correct=True,
                            evidence_refs=[binding.reference(evidence_path)])
    closed = gate.check(group['lane'], group['comparable_key'])
    assert closed['pending_count'] == 0 and closed['successful_cells'] == 1
    closed_snapshot = state_path.read_bytes()
    binding.extend_binding(old_ref, new_ref, body, task_state, tmp_path)
    body['provider_execution_ref'] = new_ref  # The original caller updates only after the guard returns.
    assert state_path.read_bytes() == closed_snapshot  # No clearing or baseline reset on append.
    assert started_path.read_bytes() == original_started

def test_same_pilot_delivery_binding_crosses_five_without_reauthorization(tmp_path, monkeypatch):
    from copy import deepcopy
    body, mandate, spec, gate, group = context(tmp_path, monkeypatch)
    accepted_binding, _, inventory = binding.load_binding(body['provider_execution_ref'], tmp_path, lane=body['lane'])
    original_binding_ref = deepcopy(body['provider_execution_ref'])
    clock = iter(float(i) for i in range(100, 220, 10))
    monkeypatch.setattr(binding.time, 'perf_counter', lambda: next(clock))
    evidence_path = tmp_path/'saved-complete-original-evidence.json'
    write_json(evidence_path, {'status': 'passed', 'scope': 'engineering fixture only'})
    baseline = None
    for i in range(6):
        trial_id = 'trial' + str(i + 1)
        inventory['comparisons'][trial_id] = deepcopy(inventory['comparisons']['trial1'])
        current_spec = {**spec, 'trial_id': trial_id, 'comparison_id': 'comparison' + str(i + 1),
                        'candidate_id': 'cid' + str(i + 1)}
        binding.start_delivery(body, mandate, tmp_path, current_spec)
        binding.finish_delivery(body, mandate, tmp_path, current_spec, correct=True,
                                evidence_refs=[binding.reference(evidence_path)])
        current = read_json(gate._folder(group['lane'], group['comparable_key'])/'state.json')['state']
        if i == 4:
            baseline = deepcopy(current['baseline'])
    decision = gate.check(group['lane'], group['comparable_key'])
    assert decision['successful_cells'] == 6 and decision['pending_count'] == 0
    assert not decision['pilot_only'] and decision['baseline_median_seconds'] == 10.
    assert accepted_binding['pilot'] is True and body['provider_execution_ref'] == original_binding_ref
    assert current['baseline'] == baseline and len(current['window_pending']) == 1
    assert current['max_inflight'] == group['max_inflight']


def test_delivery_without_explicit_pilot_cannot_start_an_unfinished_baseline(tmp_path, monkeypatch):
    from quant_research.adapters.performance_gate import DispatchBlocked
    body, mandate, spec, gate, group = context(tmp_path, monkeypatch)
    accepted_binding, _, _ = binding.load_binding(body['provider_execution_ref'], tmp_path, lane=body['lane'])
    accepted_binding['pilot'] = False
    with pytest.raises(DispatchBlocked, match='no baseline'):
        binding.start_delivery(body, mandate, tmp_path, spec)
    decision = gate.check(group['lane'], group['comparable_key'])
    assert decision['successful_cells'] == decision['pending_count'] == 0 and decision['pilot_only']


def test_mixed_cohort_registers_only_its_two_compute_gates_and_one_delivery_gate(tmp_path, monkeypatch):
    """A third approved but unused model must not receive a dispatch registration."""
    from quant_research.continuity import provider_pool

    class GateSpy:
        def __init__(self):
            self.calls = []
        def register(self, lane, comparable_key, entry_version, acceptance_ref, **kwargs):
            self.calls.append((lane, comparable_key, kwargs['stage']))
            return {'allowed': True}

    models = ('candidate_model', 'historical_base_model', 'unused_model')
    refs = {}
    for model in models:
        path = tmp_path/f'{model}.json'; write_json(path, {'model': model})
        refs[model] = binding.reference(path)
    lane = 'adaptive_etf_rotation'
    groups = {name: {'lane': lane, 'comparable_key': name+'-compute',
                     'acceptance_ref': refs[name], 'baseline_ref': None}
              for name in models}
    compute_gate, delivery_gate = GateSpy(), GateSpy()
    pool = SimpleNamespace(gate=compute_gate, entry_version='a'*64,
        core={'approved_models': {name: {'lane': lane} for name in models}, 'max_workers': 2},
        envelope={'groups': groups, 'gate_root': str(tmp_path/'gates')})
    closure = {'lane': lane, 'model_key': 'candidate_model',
               'comparable_key': 'one-original-delivery', 'entry_version': 'a'*64,
               'acceptance_ref': refs['candidate_model'], 'baseline_ref': None,
               'max_inflight': 2, 'output_root': str(tmp_path/'unused-output')}
    inventory = {'schema': 'native_provider_execution_jobs_v2', 'comparisons': {
        'original': {'model_key': 'candidate_model',
                     'jobs': {'candidate': refs['candidate_model'],
                              'base:candidate': refs['historical_base_model']},
                     'job_models': {'candidate': 'candidate_model',
                                    'base:candidate': 'historical_base_model'}}}}
    monkeypatch.setattr(binding, 'load_binding',
                        lambda *_args, **_kwargs: ({'closure_group': closure}, pool, inventory))
    monkeypatch.setattr(binding, 'PerformanceGate', lambda _root: delivery_gate)
    body = {'lane': lane, 'provider_execution_ref': refs['candidate_model']}
    binding.require_binding(body, {'purpose': 'research'}, tmp_path, dispatch=True)
    assert compute_gate.calls == [(lane, 'candidate_model-compute', 'compute'),
                                  (lane, 'historical_base_model-compute', 'compute')]
    assert delivery_gate.calls == [(lane, 'one-original-delivery', 'research_delivery')]


def test_research_native_parent_rejects_local_account_roots_before_pool_or_account_write(tmp_path, monkeypatch):
    import os
    import uuid

    if os.name != 'nt' or not Path('D:/').exists():
        pytest.skip('requires the Windows D drive')
    class NeverRun:
        def run(self, *_args, **_kwargs):
            raise AssertionError('local account root reached Pool.run')

    inventory = {'comparisons': {'original': {'jobs': {'candidate': {}}}}}
    monkeypatch.setattr(binding, 'require_binding',
                        lambda *_args, **_kwargs: ({'pilot': False}, NeverRun(), inventory))
    local = Path('D:/')/('native-pool-no-write-'+uuid.uuid4().hex)
    output = local/'output'
    cache = SimpleNamespace(root=local/'cache')
    with pytest.raises(EvidenceError, match='resolve to NAS'):
        binding.campaign_accounts({}, {'purpose': 'research'}, tmp_path,
                                  'original', {}, cache, output, account_cache=None)
    assert not output.exists() and not (cache.root/'accounts').exists()
    assert not local.exists()


def test_native_parent_allows_real_nas_and_local_link_resolving_to_nas(tmp_path):
    """Opt-in host check: set QR_TEST_NAS_ROOT to a writable actual UNC directory."""
    import os
    import uuid

    if os.name != 'nt' or not os.environ.get('QR_TEST_NAS_ROOT') or not os.environ.get('QR_TEST_D_LINK_ROOT'):
        pytest.skip('requires explicit writable NAS and D link test roots')
    parent = Path(os.environ['QR_TEST_NAS_ROOT']).resolve()
    assert str(parent).startswith('\\\\')
    nas = parent/('native-pool-guard-'+uuid.uuid4().hex)
    nas.mkdir()
    link_parent = Path(os.environ['QR_TEST_D_LINK_ROOT']).resolve()
    assert link_parent.drive.upper() == 'D:'
    link = link_parent/('nas-link-'+uuid.uuid4().hex)
    try:
        binding.require_native_pool_account_storage(nas, nas/'accounts', nas/'shared')
        try:
            link.symlink_to(nas, target_is_directory=True)
        except OSError as exc:
            pytest.skip('this Windows host cannot create a directory symlink: '+str(exc))
        binding.require_native_pool_account_storage(link, link/'accounts', link/'shared')
        assert str(link.resolve()).startswith('\\\\')
        assert not (nas/'accounts').exists()
    finally:
        if link.is_symlink(): link.unlink()
        nas.rmdir()
