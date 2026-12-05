from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ops.backtest_service import supersede
from quant_research.continuity.campaign_delivery import final_result
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import (
    ATTESTATION_SCHEMA, PLAN_SCHEMA, ServiceError, canonical_bytes, plan_filename, sign_manifest,
)
from quant_research_backtest_service.historical_replacement import (
    historical_account_predecessor, historical_audit_version, historical_execution, historical_store_prefix, verify_historical_signal_proof,
)


def test_rust_trend62_namespace_is_bound_to_the_trusted_installation():
    execution = {'schema': 'qr-trend62-rust-historical-v1', 'cohort': 'cash_start_2020',
                 'comparison_id': 'campaign:ec9c412a9e595b4140b15e7d2dc4036b08aa13575d409c5288de6b506e4702b4:TREND62-CONSENSUS-TRANSFER',
                 'plan_ref': {'sha256': 'f2289a7e5b6deb95408cf46b908958317744d2b768b4d33f049c8cfb89b15be5'},
                 'original_run_id': '3c714631c89b4c9db920311dcaa09261',
                 'original_artifact_sha256': '2334c41daa0e8701319e6943c1d522113b35c7023c421f988ddae076164bb055',
                 'original_plan_ref': {'sha256': 'd0a8d7a71c00ab86ca475a1d3e1fd5f4cfef24b13688a4744c45a62bb37437fb'},
                 'packet_ref': {'sha256': '4b5b4c7663631ba122a65e9b61004b909d9b3a501b7b23191ab9428c7aa17eb6'}}
    plan = {'runner': 'historical', 'lane': 'trend_following', 'trial_id': execution['comparison_id'],
            'plan_revision': execution['plan_ref']['sha256'], 'execution': execution}
    assert historical_store_prefix(plan) == 'qr_bt_eng_'
    assert historical_store_prefix(plan, settings={'environment': 'engineering', 'store_prefix': 'qr_bt_eng_'}) == 'qr_bt_eng_'
    assert historical_store_prefix(plan, settings={'environment': 'engineering', 'store_prefix': 'qr_bt_eng_rust_mig_'}) == 'qr_bt_eng_rust_mig_'
    assert historical_store_prefix(plan, settings={'environment': 'engineering', 'store_prefix': 'qr_bt_eng_fire_salvage_'}) == 'qr_bt_eng_fire_salvage_'
    for prefix in ('qr_bt_eng_rust_mig_!', 'qr_wrong_', 'qr_bt_eng_rust_' + 'a' * 40 + '_'):
        assert historical_store_prefix(plan, settings={'environment': 'engineering', 'store_prefix': prefix}) is None
    assert historical_store_prefix(plan, settings={'environment': 'production', 'store_prefix': 'qr_bt_eng_rust_mig_'}) is None
    changed = deepcopy(plan)
    changed['execution']['original_run_id'] = '0' * 32
    changed['execution']['cohort'] = 'continuous'
    changed['execution']['comparison_id'] = changed['trial_id'] = 'campaign:' + 'a' * 64 + ':another-strategy'
    assert historical_store_prefix(changed, settings={'environment': 'engineering', 'store_prefix': 'qr_bt_eng_rust_mig_'}) == 'qr_bt_eng_rust_mig_'
    changed['execution']['original_run_id'] = 'not-a-run-id'
    assert historical_store_prefix(changed, settings={'environment': 'engineering', 'store_prefix': 'qr_bt_eng_rust_mig_'}) is None
    changed = deepcopy(plan)
    changed['execution']['packet_ref'] = 'malformed'
    assert historical_store_prefix(changed, settings={'environment': 'engineering', 'store_prefix': 'qr_bt_eng_rust_mig_'}) is None
    changed = deepcopy(plan)
    del changed['execution']['comparison_id'], changed['trial_id']
    assert historical_store_prefix(changed) is None
    changed = deepcopy(plan)
    del changed['execution']['plan_ref'], changed['plan_revision']
    assert historical_store_prefix(changed) is None
    assert historical_store_prefix({'runner': 'historical', 'execution': {}}) == 'qr_bt_eng_'


class FixtureStore:
    def __init__(self, root):
        self.archive_root = root
        self.archive_root.mkdir()
        self.registered = {}
        self.head = None
        self.writes = 0

    def add(self, data, name):
        raw = data if isinstance(data, bytes) else canonical_bytes(data)
        path = self.archive_root / name
        path.write_bytes(raw)
        ref = {'path': str(path), **supersede.identity(raw)}
        self.registered[ref['sha256']] = path
        return ref

    def resolve(self, digest):
        path = self.registered[digest]
        if supersede.identity(path.read_bytes())['sha256'] != digest:
            raise ValueError('corrupted object')
        return path

    def resolve_many(self, digests, *, expected_sizes=None):
        found = {key: self.resolve(key) for key in digests}
        if expected_sizes is not None and any(path.stat().st_size != expected_sizes[key] for key, path in found.items()):
            raise ValueError('wrong size')
        return found

    def stage_object(self, source, expected):
        raw = source.read_bytes()
        ref = supersede.identity(raw)
        assert ref['sha256'] == expected
        destination = self.archive_root / expected
        destination.write_bytes(raw)
        return {'sha256': expected, 'byte_size': ref['bytes'], 'path': destination}

    def register_objects(self, records):
        self.registered.update({row['sha256']: row['path'] for row in records})

    def put(self, kind, key, body, *, expected):
        assert kind == 'research_session'
        if canonical_hash(self.head) != expected:
            raise ValueError('publication head changed')
        self.head = deepcopy(body)
        self.writes += 1
        return canonical_hash(body)

    def get(self, kind, key, revision):
        assert canonical_hash(self.head) == revision
        return self.head, revision


def test_registered_fire_audit_version_and_original_signal_proof(tmp_path):
    store = FixtureStore(tmp_path / 'archive')
    source = store.add({'frozen': 'original signal source'}, 'source.json')
    cid = 'campaign:' + 'a' * 64 + ':FIRE44-01'
    task = 'research-period-fire-20261009'
    execution = {'schema': 'historical_legacy_campaign_replay_v1', 'fire_reserve_exact': 'fire_reserve_source_reconstruction_v1',
                 'comparison_id': cid, 'run_id': task, 'independent_signal_source_ref': source}
    plan = {'runner': 'historical', 'lane': 'bank_fire_cashflow', 'trial_id': cid, 'task_id': task, 'execution': execution}
    assert historical_audit_version(plan, 'fire_historical_registered_v1') == 'fire_historical_registered_v1'
    assert historical_audit_version(plan, 'historical_exact_native_v1') == 'historical_exact_native_v1'
    assert historical_store_prefix(plan) == 'qr_bt_eng_fire_reserves_'
    rust_settings = {'environment': 'engineering', 'store_prefix': 'qr_bt_eng_rust_fixture_', 'rust_engineering_root_identity': {}}
    assert historical_store_prefix(plan, settings=rust_settings) == 'qr_bt_eng_rust_fixture_'
    assert historical_store_prefix(plan, settings={**rust_settings, 'environment': 'production'}) is None
    files = {'independent-signal-proof.json': {'sha256': source['sha256'], 'byte_size': source['bytes']}}
    verify_historical_signal_proof(plan, execution, {'independent_signal_source_ref': source}, files, store.registered)
    changed = deepcopy(plan)
    changed['lane'] = 'trend_following'
    with pytest.raises(ServiceError, match='audit_version_differs'):
        historical_audit_version(changed, 'fire_historical_registered_v1')
    with pytest.raises(ServiceError, match='signal_proof_differs'):
        verify_historical_signal_proof(plan, execution, {'independent_signal_source_ref': {**source, 'sha256': 'f' * 64}},
                                       files, store.registered)


def test_registered_trend_audit_version_stays_bound_to_the_campaign():
    refs = {name: {'sha256': 'a' * 64} for name in
            ('plan_ref', 'workload_ref', 'result_ref', 'request_ref', 'economic_review_ref')}
    execution = {'schema': 'historical_campaign_replay_v1', 'comparison_id': 'campaign:fixture:item',
                 'run_id': 'task', **refs}
    plan = {'runner': 'historical', 'lane': 'trend_following', 'trial_id': execution['comparison_id'],
            'task_id': 'task', 'plan_revision': 'a' * 64, 'execution': execution}
    assert historical_audit_version(plan, 'historical_exact_registered_trend_v1') == 'historical_exact_registered_trend_v1'
    assert historical_store_prefix(plan) == 'qr_bt_eng_'
    settings = {'environment': 'engineering', 'store_prefix': 'qr_bt_eng_rust_fixture_', 'rust_engineering_root_identity': {}}
    assert historical_store_prefix(plan, settings=settings) == 'qr_bt_eng_rust_fixture_'
    changed = deepcopy(plan)
    changed['execution']['request_ref']['sha256'] = 'bad'
    with pytest.raises(ServiceError, match='audit_version_differs'):
        historical_audit_version(changed, 'historical_exact_registered_trend_v1')


def test_rust_fire_reads_registered_contract_and_binds_new_formation_proof(tmp_path):
    store = FixtureStore(tmp_path / 'archive')
    release_root = tmp_path / 'releases'
    prior = release_root / 'python'
    plans = prior / 'plans'
    plans.mkdir(parents=True)
    setup = {'environment': 'engineering', 'build_sha256': 'a' * 64}
    installation = prior / 'installation.json'
    raw = canonical_bytes(setup)
    installation.write_bytes(raw)
    original = {'schema': PLAN_SCHEMA, 'runner': 'historical', 'lane': 'bank_fire_cashflow',
                'trial_id': 'campaign:fixture:variant', 'task_id': 'task', 'definition_sha256': 'b' * 64,
                'plan_revision': 'c' * 64, 'build_sha256': setup['build_sha256'], 'disclosure': 'owner',
                'principals': ['research'],
                'accounts': [{'role': 'candidate', 'cohort': 'continuous', 'scenario': 'normal'}],
                'execution': {'schema': 'historical_legacy_campaign_replay_v1', 'cohort': 'continuous',
                              'comparison_id': 'campaign:fixture:variant', 'run_id': 'task',
                              'plan_ref': {'sha256': 'c' * 64},
                              'independent_signal_source_ref': {'sha256': 'd' * 64, 'path': 'old', 'bytes': 1}}}
    registry = plans / plan_filename(original['trial_id'], original['definition_sha256'])
    registry.write_bytes(canonical_bytes(original))
    plan = {**original, 'build_sha256': 'e' * 64, 'execution': {
        'schema': 'qr-fire-rust-historical-v1', 'cohort': 'continuous', 'original_run_id': '1' * 32,
        'original_artifact_sha256': 'f' * 64, 'original_plan_ref': store.add(original, 'original.json'),
        'original_installation_ref': {'path': str(installation), **supersede.identity(raw)},
        'market_manifest_ref': {'sha256': '3' * 64, 'path': 'market', 'bytes': 1}}}
    execution = historical_execution(plan, release_root=release_root)
    assert execution == original['execution']
    assert historical_store_prefix(plan, settings={**setup, 'store_prefix': 'qr_bt_eng_rust_fire_'}) == 'qr_bt_eng_rust_fire_'

    proof_name = 'independent-signal-proof.json'
    proof = {'schema': 'qr-rust-fire-historical-source-v1', 'plan_sha256': canonical_hash(plan),
             'market_manifest_ref': plan['execution']['market_manifest_ref'],
             'original_signed_source_ref': execution['independent_signal_source_ref'],
             'old_target_and_receipt_comparison': 'all_formed_rows_exact'}

    def check_proof(payload, name):
        ref = store.add(payload, name)
        proof_ref = {**ref, 'path': proof_name}
        files = {proof_name: {'sha256': ref['sha256'], 'byte_size': ref['bytes']}}
        verify_historical_signal_proof(plan, execution, {'independent_signal_source_ref': proof_ref}, files, store.registered)

    check_proof(proof, 'new-proof.json')
    for field, wrong in [('plan_sha256', '6' * 64), ('original_signed_source_ref', proof['market_manifest_ref'])]:
        with pytest.raises(ServiceError, match='signal_proof_differs'):
            check_proof({**proof, field: wrong}, field + '.json')

    registry.write_bytes(canonical_bytes({**original, 'execution': {**execution, 'cohort': 'wrong'}}))
    with pytest.raises(ServiceError, match='original_rust_plan_differs'):
        historical_execution(plan, release_root=release_root)


def test_rust_fire_account_proof_requires_both_computation_id_links(tmp_path):
    store = FixtureStore(tmp_path / 'archive')
    frozen = {'account_id': 'a' * 64, 'manifest_sha256': 'b' * 64}
    identity = {'engine': 'prior'}
    aid = canonical_hash(identity)
    passed = {'status': 'passed'}
    manifest = store.add({'identity': identity, 'audit': passed, 'tables': {'daily_equity': {}}}, 'manifest.json')
    proof = {'new_account_id': aid, 'original_account_id': frozen['account_id'],
             'original_manifest_sha256': frozen['manifest_sha256'], 'independent_audit': passed,
             'exact_table_comparison': {**passed, 'tables': 1}}
    verified = store.add(proof, 'verified.json')
    stem = f'accounts/{aid}/'
    proof_path = stem + f'verification-{frozen["account_id"]}.json'
    signed = {'computation_id': aid, 'evidence': [{**manifest, 'path': stem + 'manifest.json'},
                                                 {**verified, 'path': proof_path}]}
    assert historical_account_predecessor(frozen, (signed, store.registered)) == (aid, manifest['sha256'])
    invalid = store.add({**proof, 'original_manifest_sha256': 'f' * 64}, 'wrong-proof.json')
    signed['evidence'][1] = {**invalid, 'path': proof_path}
    with pytest.raises(ServiceError, match='original_rust_account_differs'):
        historical_account_predecessor(frozen, (signed, store.registered))


@pytest.fixture
def historical(tmp_path, monkeypatch):
    store = FixtureStore(tmp_path / 'central')
    service = FixtureStore(tmp_path / 'service')
    dates = ['2020-01-02', '2020-01-03']
    name = 'item'
    lane = 'equity_market_neutral'
    task = 'original-task'
    cohort = 'cash_start_2020'
    run = 'a' * 32
    definition = 'd' * 64
    build = 'b' * 64
    original_plan = {'lane': lane, 'initial_cash': 1000, 'experiments': [{'item_id': name}],
                     'account_jobs': [['candidate', 'candidate', 1, 0, False]],
                     'delivery_contract': {'sessions': dates, 'required_tables': ['daily_equity']}}
    campaign = canonical_hash(original_plan)
    cid = 'campaign:' + campaign + ':' + name
    refs = {'plan_ref': store.add(original_plan, 'old-plan.json')}
    accounts, source_accounts, evidence, tree = {}, {}, [], {}

    def seal_member(data, path, disk_name):
        ref = service.add(data, disk_name)
        tree[path] = {'sha256': ref['sha256'], 'byte_size': ref['bytes']}
        return {'path': path, 'sha256': ref['sha256'], 'bytes': ref['bytes']}

    for role in ('candidate', 'base:candidate'):
        identity = {'engine': role, 'initial_cash': 1000, 'cost': 1, 'delay': 0, 'withdrawal': False}
        old_id = canonical_hash(identity)
        source_accounts[role] = {'identity': identity, 'account_id': old_id}
        new_identity = {**identity, 'build': build}
        computation = canonical_hash(new_identity)
        folder = f'accounts/{computation}/'
        table = seal_member(b'daily equity ' + role.encode(), folder + 'daily.parquet', computation + '-table')
        old_manifest = store.add({'identity': identity, 'audit': {'status': 'passed'},
                                  'tables': {'daily_equity': {'file': 'daily.parquet', 'sha256': table['sha256']}}},
                                 old_id + '-manifest')
        manifest = seal_member({'identity': new_identity, 'audit': {'status': 'passed'},
                                'tables': {'daily_equity': {'file': 'daily.parquet', 'sha256': table['sha256']}}},
                               folder + 'manifest.json', computation + '-manifest')
        verification = seal_member({'new_account_id': computation, 'original_account_id': old_id,
                                     'original_manifest_sha256': old_manifest['sha256'],
                                     'exact_table_comparison': {'status': 'passed', 'tables': 1},
                                     'independent_audit': {'status': 'passed'}},
                                    folder + 'verification-' + old_id + '.json', computation + '-verification')
        evidence.append({'role': role, 'scenario': 'normal', 'cohort': cohort,
                         'computation_id': computation, 'evidence': [table, manifest, verification]})
        accounts[role] = {**source_accounts[role], 'audit': {'status': 'passed'},
                          'manifest_sha256': old_manifest['sha256']}

    refs['workload_ref'] = store.add({'plan_id': campaign, 'item_id': name,
                                     'native_accounts': {'candidate': source_accounts['candidate']},
                                     'base_accounts': {'base:candidate': source_accounts['base:candidate']}},
                                    'workload.json')
    metric = {'annual_return_gap': .25}
    original = {'status': 'completed', 'plan_id': campaign, 'item_id': name, 'delivery_comparison_id': cid,
                'accounts': {'candidate': accounts['candidate']}, 'base_accounts': {'base:candidate': accounts['base:candidate']},
                'comparison': metric, 'household': {'legacy': 1}, 'deployment_allowed': True,
                'deployment_qualified': True, 'qualification': {'completed': True}}
    refs['result_ref'] = store.add(original, 'old-result.json')
    spec = {'kind': 'campaign', 'comparison_id': cid, 'candidate_id': 'legacy:' + definition,
            'campaign_id': campaign, 'item_id': name, 'candidate_role': 'candidate',
            'accounts': source_accounts, 'window': {'start': dates[0], 'end': dates[-1]},
            'initial_cash': 1000, 'sessions': dates, 'result_path': refs['result_ref']['path'],
            **{key: ref for key, ref in refs.items() if key in ('plan_ref', 'workload_ref')}}
    review = {'complete': True, 'comparison_id': cid, 'comparison_sha256': canonical_hash(spec),
              'comparisons': {'base:candidate': metric}, 'cohorts': {'base:candidate': {
                  **spec['window'], 'sessions': 2, 'initial_cash': 1000}}}
    refs['economic_review_ref'] = store.add(review, 'review.json')
    body = {'lane': lane, 'run_id': task, 'status': 'completed', 'comparisons': [spec], 'deliveries': [
        {'item_id': cid, 'comparison_id': cid, 'status': 'completed', 'result_ref': refs['result_ref']},
        {'item_id': cid + ':analysis', 'comparison_id': cid, 'status': 'completed', 'result_ref': refs['result_ref'],
         'economic_review_ref': refs['economic_review_ref']},
        {'item_id': cid + ':failed', 'comparison_id': cid, 'status': 'blocked', 'result_ref': {'sha256': '4' * 64}},
    ]}
    store.head = deepcopy(body)
    plan = {'trial_id': cid, 'task_id': task, 'lane': lane, 'definition_sha256': definition,
            'plan_revision': refs['plan_ref']['sha256'], 'build_sha256': build, 'runner': 'historical', 'principals': ['research'],
            'accounts': [{k: a[k] for k in ('role', 'cohort', 'scenario')} for a in evidence],
            'execution': {'run_id': task, 'comparison_id': cid, 'cohort': cohort, 'workspace': str(tmp_path), **refs}}
    bundle = service.add({'schema': 1, 'files': tree}, 'artifact_bundle.json')
    manifest = {'schema': ATTESTATION_SCHEMA, 'run_id': run, 'key_id': 'test-key', 'environment': 'engineering',
                'plan_sha256': canonical_hash(plan), 'audit_version': 'historical_exact_native_v1',
                'attested_at': '2026-11-28T00:00:00+00:00', 'accounts': evidence,
                'artifact_ref': {key: bundle[key] for key in ('sha256', 'bytes')}, 'evaluation': {
                    'original_review_sha256': refs['economic_review_ref']['sha256'],
                    'comparisons': review['comparisons'], 'cohorts': review['cohorts']},
                **{key: plan[key] for key in ('trial_id', 'task_id', 'lane', 'definition_sha256', 'plan_revision', 'build_sha256')}}
    signer = Ed25519PrivateKey.generate()
    envelope = sign_manifest(manifest, signer)
    receipt = {'envelope': envelope, 'event': 'verified', 'state': 'succeeded', 'artifact': manifest['artifact_ref'],
               **{key: manifest[key] for key in ('trial_id', 'run_id', 'definition_sha256', 'plan_sha256')}}
    job = {'principal': 'research', 'exposed_at': 'issued', 'attestation': deepcopy(envelope),
           **{key: receipt[key] for key in ('state', 'run_id', 'trial_id', 'definition_sha256', 'plan_sha256')}}
    settings = {'build_sha256': build, 'environment': 'engineering', 'store_prefix': 'qr_bt_eng_',
                'archive_root': str(service.archive_root), 'key_id': manifest['key_id'],
                'public_key_hex': signer.public_key().public_bytes_raw().hex()}
    monkeypatch.setattr(supersede, 'CentralStore', lambda **kwargs: service)
    monkeypatch.setattr(supersede, 'MySQLJobs', lambda archive, environment: SimpleNamespace(get=lambda run_id: job))
    monkeypatch.setattr(supersede, 'approved_release', lambda *args, **kwargs: (settings, plan))
    return SimpleNamespace(store=store, service=service, body=body, spec=spec, cid=cid, signer=signer,
                           settings=settings, plan=plan,
                           receipt=receipt, job=job, original=original, refs=refs, signed=manifest)


def prepare(h):
    plan, manifest, members, paths = supersede.read_signed_result(Path('.'), h.receipt)
    wrapper = supersede.result_wrapper(h.store, h.body, h.spec, supersede.source_rows(h.body, h.cid),
                                       plan, manifest, members, paths, h.receipt['envelope'])
    path = supersede.target_for(h.store, h.body['run_id'], h.cid, manifest['run_id'])
    ref = {'path': str(path), **supersede.identity(canonical_bytes(wrapper))}
    pending = (path, ref, wrapper, plan, members, paths)
    revision = canonical_hash(h.body)
    proposal = supersede.project_head(h.body, revision, [(h.cid, wrapper, ref)])
    return pending, revision, proposal


def test_signed_result_replaces_both_completion_rows_with_retry_and_rollback(historical):
    h = historical
    pending, revision, proposal = prepare(h)
    path, ref, wrapper, _, members, _ = pending
    assert not path.exists() and h.store.writes == 0
    assert proposal['comparisons'] == h.body['comparisons']
    assert proposal['deliveries'][2] == h.body['deliveries'][2]
    assert all(row['result_ref'] == ref for row in proposal['deliveries'][:2])
    proof = wrapper['service_supersession']
    for role, account in {**wrapper['accounts'], **wrapper['base_accounts']}.items():
        signed = proof['account_refs'][role]
        assert account['account_id'] == signed['computation_id']
        assert account['manifest_sha256'] == signed['manifest_ref']['sha256']
        assert canonical_hash(account['identity']) == account['account_id']
    assert wrapper['accounts'] != h.original['accounts']
    assert wrapper['comparisons'] == h.signed['evaluation']['comparisons']
    assert proof['comparisons'] == h.signed['evaluation']['comparisons']
    assert proof['original_qualification'] == h.original['qualification']
    assert wrapper['qualification'] == proof['qualification']
    assert proof['qualification_source'] == 'verified_original_manifests'
    assert not wrapper['deployment_allowed'] and not wrapper['deployment_qualified']
    assert 'household' not in wrapper
    assert proof['metric_aliases'] == {'comparison': ['base:candidate']}
    key = h.body['lane'] + '/' + h.body['run_id']
    new = supersede.stage_and_commit(h.store, key, h.body, revision, proposal, [pending])
    assert path.read_bytes() == canonical_bytes(wrapper)
    assert all(h.store.resolve(entry['sha256']).exists() for entry in members.values())
    assert h.store.resolve(proof['signed_wire_ref']['sha256']).exists()
    unchanged = supersede.project_head(proposal, new, [(h.cid, wrapper, ref)])
    assert unchanged == proposal and supersede.stage_and_commit(h.store, key, proposal, new, unchanged, []) == new
    assert h.store.writes == 1
    restored = supersede.rollback_proposal(proposal, h.body)
    assert supersede.stage_and_commit(h.store, key, proposal, new, restored, []) == revision
    assert h.store.head == h.body and path.is_file()


def test_frozen_audit_uses_original_only_from_the_verified_active_successor(historical, monkeypatch):
    from quant_research_backtest_service import historical_replacement

    h = historical
    pending, revision, proposal = prepare(h)
    _, ref, wrapper, *_ = pending
    pointer = proposal[supersede.FIELD][h.cid]
    supersede.stage_and_commit(h.store, 'lane/task', h.body, revision, proposal, [pending])
    real_read_active = historical_replacement.read_active_replacement
    monkeypatch.setattr(historical_replacement, '_approved', lambda *args: (h.settings, h.plan))

    def verified_original(active, **scope):
        assert active == pointer
        assert scope['result_ref'] == ref and scope['comparison_id'] == h.cid
        assert scope['lane'] == h.body['lane'] and scope['task_id'] == h.body['run_id']
        assert scope['original_plan_ref'] == h.refs['plan_ref']
        assert scope['original_review_ref'] == h.refs['economic_review_ref'] and scope['store'] is h.store
        return real_read_active(active, **scope)

    monkeypatch.setattr(historical_replacement, 'read_active_replacement', verified_original)
    with pytest.raises(ValueError, match='active historical replacement'):
        final_result(h.spec, '.', result=wrapper)
    assert final_result(h.spec, '.', result=wrapper, result_ref=ref, session=proposal, store=h.store) == {
        **h.original['accounts'], **h.original['base_accounts']}
    assert wrapper['accounts'] != h.original['accounts']
    stale = deepcopy(wrapper)
    stale['accounts'] = h.original['accounts']
    with pytest.raises(ValueError, match='active result differs'):
        final_result(h.spec, '.', result=stale, result_ref=ref, session=proposal, store=h.store)


def test_rotation_keeps_original_contract_and_outgoing_signed_revision(historical, monkeypatch):
    from quant_research_backtest_service import historical_replacement

    h = historical
    pending, original_revision, first = prepare(h)
    old_run = h.signed['run_id']
    key = h.body['lane'] + '/' + h.body['run_id']
    first_revision = supersede.stage_and_commit(h.store, key, h.body, original_revision, first, [pending])
    old_get = h.store.get
    monkeypatch.setattr(h.store, 'get', lambda kind, key, revision:
                        (h.body, revision) if revision == original_revision else old_get(kind, key, revision))
    monkeypatch.setattr(historical_replacement, '_approved', lambda *args: (h.settings, h.plan))
    release = Path('releases/fixture')
    supersede.verify_current_successor(h.store, release, key, first, h.spec, h.plan)

    engine_run = 'e' * 32
    h.signed['run_id'] = engine_run
    h.receipt['run_id'] = engine_run
    h.receipt['envelope'] = sign_manifest(h.signed, h.signer)
    h.job.update(run_id=engine_run, attestation=h.receipt['envelope'])
    next_pending, _, _ = prepare(h)
    _, ref, wrapper, *_ = next_pending
    update = (h.cid, wrapper, ref)
    with pytest.raises(ValueError, match='different result is already active'):
        supersede.project_head(first, first_revision, [update])
    rotated = supersede.project_head(first, first_revision, [update], rotate={h.cid})
    slot = rotated[supersede.FIELD][h.cid]
    assert slot['service_run_id'] == engine_run and first[supersede.FIELD][h.cid]['service_run_id'] == old_run
    assert slot['source_revision'] == original_revision
    assert slot['previous_supersession_revision'] == first_revision
    assert supersede.source_rows(rotated, h.cid) == supersede.source_rows(first, h.cid) == h.body['deliveries'][:2]
    assert rotated['comparisons'] == h.body['comparisons']
    assert supersede.project_head(rotated, canonical_hash(rotated), [update], rotate={h.cid}) == rotated
    assert supersede.rollback_proposal(rotated, first, first_revision) == first
    prior_path, prior_ref, *_ = pending
    prior_bytes = prior_path.read_bytes()
    prior_path.unlink()
    supersede.restore_rollback_projections(h.store, rotated, first, apply=False)
    assert not prior_path.exists()
    supersede.restore_rollback_projections(h.store, rotated, first, apply=True)
    assert prior_path.read_bytes() == prior_bytes == h.store.resolve(prior_ref['sha256']).read_bytes()
    with pytest.raises(ValueError, match='would change another successor'):
        supersede.rollback_proposal(rotated, first, 'different revision')
    missing_ref = deepcopy(first)
    missing_ref[supersede.FIELD][h.cid]['original_result_ref']['sha256'] = 'c' * 64
    with pytest.raises(ValueError, match='original result changed'):
        supersede.project_head(missing_ref, first_revision, [update], rotate={h.cid})


def test_exact_historical_adoption_only_accepts_original_t43_mode(historical):
    h = historical
    classic = {**h.plan, 'runner': 't43_reconstruction', 'lane': 'trend_following',
               'trial_id': 'campaign:' + 'b' * 64 + ':T43-CROSSASSET',
               'execution': {**h.plan['execution'], 't43_opening_policy': 'original'}}
    assert supersede.is_exact_historical_plan(h.plan)
    assert supersede.is_exact_historical_plan(classic)
    assert not supersede.is_exact_historical_plan({**classic, 'lane': 'bank_fire_cashflow'})
    corrected = {**classic['execution'], 't43_opening_policy': 'trend_observed_open_v1'}
    assert not supersede.is_exact_historical_plan({**classic, 'execution': corrected})


def test_trend58_replacement_requires_exact_original_plan_and_isolated_namespace(historical):
    cid = 'campaign:' + 'b' * 64 + ':TREND58-VOLUME-MAGNITUDE'
    task = 'research-period-trend-20261006'
    execution = {'run_id': task, 'comparison_id': cid, 'item': 'TREND58-VOLUME-MAGNITUDE',
                 't43_opening_policy': 'original'}
    plan = {**historical.plan, 'runner': 't43_reconstruction', 'lane': 'trend_following',
            'trial_id': cid, 'task_id': task, 'execution': execution,
            'definition_sha256': '1795fd9656c264faa44ba09341bf00661cbbb3c4c377364e3d8a9e253a740d98'}
    assert supersede.historical_store_prefix(plan) == 'qr_bt_eng_salvage_'
    assert supersede.is_exact_historical_plan(plan)
    for replacement in ({'task_id': 'different'}, {'definition_sha256': 'f' * 64},
                        {'trial_id': 'trend58:opening:continuous'},
                        {'execution': {**execution, 'item': 'OTHER'}},
                        {'execution': {**execution, 'comparison_id': 'other'}},
                        {'execution': {**execution, 't43_opening_policy': 'trend_observed_open_v1'}}):
        assert not supersede.is_exact_historical_plan({**plan, **replacement})


def test_fire68_signed_result_binds_source_proof_and_dedicated_queue(historical):
    from quant_research_backtest_service.historical_fire68 import COHORT_TASKS, DEFINITION, ITEM, LANE

    h = historical
    cid = 'campaign:' + 'b' * 64 + ':' + ITEM
    task = COHORT_TASKS['cash_start_2020']
    proof = h.service.add({'reconstructed_formations': True}, 'independent-signal-proof.json')
    h.plan.update(trial_id=cid, task_id=task, lane=LANE, definition_sha256=DEFINITION)
    h.plan['execution'].update(comparison_id=cid, run_id=task, independent_signal_source_ref=proof)
    h.settings['store_prefix'] = 'qr_bt_eng_fire_salvage_'
    bundle = supersede.read_ref(h.service, h.signed['artifact_ref'])
    bundle['files']['independent-signal-proof.json'] = {'sha256': proof['sha256'], 'byte_size': proof['bytes']}
    bundle_ref = h.service.add(bundle, 'fire-bundle.json')
    h.signed.update(trial_id=cid, task_id=task, lane=LANE, definition_sha256=DEFINITION,
                    plan_sha256=canonical_hash(h.plan),
                    artifact_ref={key: bundle_ref[key] for key in ('sha256', 'bytes')})
    h.signed['evaluation']['independent_signal_source_ref'] = proof
    identity = {key: h.signed[key] for key in ('trial_id', 'definition_sha256', 'plan_sha256')}
    wire = sign_manifest(h.signed, h.signer)
    h.receipt.update(**identity, envelope=wire, artifact=h.signed['artifact_ref'])
    h.job.update(**identity, attestation=wire)
    _, manifest, _, _ = supersede.read_signed_result(Path('.'), h.receipt)
    assert manifest['evaluation']['independent_signal_source_ref'] == proof
    h.settings['store_prefix'] = 'qr_bt_eng_'
    with pytest.raises(ValueError, match='outside the trusted historical service'):
        supersede.read_signed_result(Path('.'), h.receipt)
    h.settings['store_prefix'] = 'qr_bt_eng_fire_salvage_'
    h.signed['evaluation']['independent_signal_source_ref'] = {**proof, 'sha256': 'c' * 64}
    wrong = sign_manifest(h.signed, h.signer)
    h.receipt['envelope'] = h.job['attestation'] = wrong
    with pytest.raises(ValueError, match='does not bind the approved independent formation source'):
        supersede.read_signed_result(Path('.'), h.receipt)


def test_losing_publication_keeps_concurrent_head_and_rollback_rejects_other_edits(historical):
    h = historical
    pending, revision, proposal = prepare(h)
    h.store.head['clock_annotation'] = 'concurrent'
    with pytest.raises(ValueError, match='publication head changed'):
        supersede.stage_and_commit(h.store, 'lane/task', h.body, revision, proposal, [pending])
    assert h.store.head['clock_annotation'] == 'concurrent' and h.store.writes == 0
    proposal['clock_annotation'] = 'later'
    with pytest.raises(ValueError, match='lifecycle changes'):
        supersede.rollback_proposal(proposal, h.body)


def test_legacy_alias_requires_exact_registered_supplement_and_review(tmp_path, monkeypatch):
    from quant_research.continuity import period_coverage
    from quant_research.continuity.delivery import candidate_identity

    archive = FixtureStore(tmp_path / 'source')
    lane = 'equity_market_neutral'
    definition = '7' * 64
    inventory_id = 'legacy:' + definition
    experiment = {'item_id': 'EMN42-B1', 'lane': lane, 'formula': 'causal frozen candidate'}
    candidate = candidate_identity(experiment)
    evidence = archive.add({'archived_definition': True}, 'archive-source.json')
    legacy = {'kind': 'legacy_provenance_instance', 'candidate_id': inventory_id,
              'original_id': experiment['item_id'], 'run_id': 'legacy-source',
              'definition_refs': [{'source_ref': evidence}]}
    inventory_ref = archive.add({'strategies': [legacy]}, 'inventory.json')
    period = {'historical_inventory_ref': inventory_ref}
    period_ref = archive.add(period, 'period.json')
    binding = {'inventory_candidate_id': inventory_id, 'inventory_entry_sha256': canonical_hash(legacy),
               'original_item_id': experiment['item_id'], 'original_run_id': legacy['run_id'],
               'experiment': experiment, 'reason': 'registered reconstruction', 'recovery_evidence_refs': [evidence]}
    binding_ref = archive.add({'schema': 'historical_definition_bindings_v1', 'lane': lane,
                               'period_plan_ref': period_ref, 'bindings': [binding]}, 'binding.json')
    body = {'scope': 'historical_supplement', 'lane': lane, 'started_at': '2026-11-15T08:00:00+08:00',
            'period_plan_ref': period_ref, 'historical_definition_bindings': [{'binding_ref': binding_ref}]}

    def load_period(ref, workspace, *, lane, started_at):
        assert ref == period_ref and lane == body['lane'] and started_at == body['started_at']
        return supersede.read_ref(archive, ref), [ref]

    monkeypatch.setattr(period_coverage, 'load_plan', load_period)
    original_plan = {'experiments': [experiment]}
    original_plan['historical_supplement'] = period_coverage.supplement_admission(
        [experiment], body, tmp_path, execution=False)
    spec = {'item_id': experiment['item_id'], 'candidate_id': candidate}
    plan = {'definition_sha256': definition, 'execution': {'workspace': str(tmp_path)}}
    review = {'candidate_id': candidate}
    assert supersede.approved_candidate(spec, body, plan, original_plan, review) == (
        inventory_id, {'economic_candidate_id': candidate, 'inventory_candidate_id': inventory_id,
                       'binding_ref': binding_ref})
    with pytest.raises(ValueError, match='different original comparison'):
        supersede.approved_candidate(spec, body, plan, original_plan, {'candidate_id': inventory_id})
    with pytest.raises(ValueError, match='absent from complete frozen inventory'):
        supersede.approved_candidate(spec, {**body, 'historical_definition_bindings': []}, plan, original_plan, review)
    spoofed = {**original_plan, 'experiments': [{**experiment, 'formula': 'different same-named definition'}]}
    with pytest.raises(ValueError, match='absent from complete frozen inventory'):
        supersede.approved_candidate(spec, body, plan, spoofed, review)


@pytest.mark.parametrize('mutation, error', [
    ('signature', 'invalid_attestation_signature'),
    ('precommit', 'committed, issued'),
    ('archive', 'corrupted object'),
    ('scope', 'original comparison'),
    ('metrics', 'economic review'),
    ('scope_qualification', 'qualification differs'),
])
def test_signed_replacement_fails_closed(historical, mutation, error):
    h = historical
    if mutation == 'signature':
        h.receipt['envelope']['signature'] = '0' * 128
        h.job['attestation'] = deepcopy(h.receipt['envelope'])
    elif mutation == 'precommit':
        h.job['exposed_at'] = None
    elif mutation == 'archive':
        a = h.signed['accounts'][0]['evidence'][0]
        h.service.resolve(a['sha256']).write_bytes(b'bad archive')
    elif mutation == 'scope':
        h.spec['candidate_id'] = 'f' * 64
    elif mutation == 'metrics':
        h.signed['evaluation']['comparisons']['base:candidate']['annual_return_gap'] = .3
    elif mutation == 'scope_qualification':
        h.signed['evaluation']['qualification'] = {'production_adoption_certified': True}
    if mutation in ('metrics', 'scope_qualification'):
        h.receipt['envelope'] = sign_manifest(h.signed, h.signer)
        h.job['attestation'] = deepcopy(h.receipt['envelope'])
    with pytest.raises((ValueError, RuntimeError), match=error):
        prepare(h)
    assert h.store.writes == 0


def test_artifact_transfer_readback_precedes_atomic_head(historical):
    h = historical
    pending, revision, proposal = prepare(h)
    original_readback = h.store.resolve_many
    h.store.resolve_many = lambda *args, **kwargs: {} if kwargs else original_readback(*args)
    with pytest.raises(ValueError, match='readback incomplete'):
        supersede.stage_and_commit(h.store, 'lane/task', h.body, revision, proposal, [pending])
    assert not pending[0].exists() and h.store.head == h.body and h.store.writes == 0
