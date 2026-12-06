from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

import pytest

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.api import BacktestAPI
from quant_research_backtest_service.jobs import MySQLJobs, now
from quant_research_backtest_service.protocol import PLAN_SCHEMA, PlanRegistry, ServiceError, plan_filename, verify_attestation
from quant_research_backtest_service.worker import RUNNERS, Worker


crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')
TEST_BUILD = '3' * 64
DEFINITION = '1' * 64
TOKEN = 'test_' + 'a' * 32
REQUEST = {'trial_id': 'trial-1', 'definition_sha256': DEFINITION, 'idempotency_key': 'frozen-key'}
ACCOUNTS = [{'role': 'candidate', 'cohort': 'sample', 'scenario': 'normal'}]


def plan(runner='historical', execution=None, accounts=None):
    return dict(schema=PLAN_SCHEMA, trial_id='trial-1', task_id='task-1', lane='fixture', definition_sha256=DEFINITION,
                plan_revision='2' * 64, build_sha256=TEST_BUILD, principals=['agent'], runner=runner,
                execution=execution or {}, accounts=accounts or ACCOUNTS, disclosure='owner')


class ArchiveFixture(CentralStore):
    def __init__(self, root):
        super().__init__(archive_root=root)
        self.sizes = {}
        self.fail_next = False

    def register_objects(self, objects):
        for item in objects:
            self.sizes[item['sha256']] = item['byte_size']

    def resolve(self, digest):
        path = self.object_path(digest)
        if path.stat().st_size != self.sizes[digest] or file_hash(path) != digest:
            raise EvidenceError('archive', 'object changed')
        return path

    def resolve_many(self, digests, *, expected_sizes=None, io_workers=4):
        if expected_sizes is not None:
            assert all(expected_sizes[key] == self.sizes[key] for key in digests)
        return {digest: self.resolve(digest) for digest in digests}

    def freeze_tree(self, root, **options):
        if self.fail_next:
            self.fail_next = False
            raise OSError('archive unavailable')
        return super().freeze_tree(root, **options)

    def save_input(self, document):
        self.archive_root.mkdir(exist_ok=True)
        source = self.archive_root / f'input-{uuid.uuid4().hex}.json'
        source.write_text(json.dumps(document), encoding='utf-8')
        item = self.stage_object(source)
        self.register_objects([item])
        return {'sha256': item['sha256'], 'bytes': item['byte_size']}


class QueueFixture:
    """Worker state-machine fixture. Live transaction behavior has a separate acceptance case."""

    environment = 'engineering'

    def __init__(self):
        self.job = None

    def find_submission(self, principal, key):
        if self.job and (principal, key) == (self.job['principal'], REQUEST['idempotency_key']):
            return self.job
        return None

    def submit(self, principal, request, plan_sha256, disclosure):
        self.job = {'run_id': '0' * 32, 'principal': principal, **request, 'created_at': now(), 'updated_at': now(),
                    'request_sha256': canonical_hash(request), 'plan_sha256': plan_sha256, 'disclosure': disclosure,
                    'state': 'queued', 'failure': None, 'exposed_at': None}
        return self.job, True

    def get(self, run_id):
        return self.job if self.job and self.job['run_id'] == run_id else None

    @contextmanager
    def worker(self):
        yield self

    def next(self):
        return self.job

    def update(self, job, state, **fields):
        assert self.job == job
        self.job = {**job, 'state': state, **fields}
        return self.job


def make_worker(tmp_path, approved, queue):
    registry = PlanRegistry([approved])
    archive = ArchiveFixture(tmp_path / 'archive')
    signer = crypto.Ed25519PrivateKey.generate()
    worker = Worker(queue, registry, archive, work_root=tmp_path, build_sha256=TEST_BUILD, key_id='engineering-1',
                    signing_key=signer)
    api = BacktestAPI(queue, registry, {'agent': sha256(TOKEN.encode()).hexdigest(),
                                        'other': sha256(('b' * 32).encode()).hexdigest()})
    return worker, api


def test_retired_lane_refused_before_python_queue_insert():
    legacy = plan() | {'lane': 'trend_following'}
    queue = QueueFixture()
    api = BacktestAPI(queue, PlanRegistry([legacy]), {'agent': sha256(TOKEN.encode()).hexdigest()},
                      retired_lanes={'trend_following'})
    with pytest.raises(ServiceError, match='lane_uses_rust_orders'):
        api.dispatch('POST', '/runs', 'Bearer ' + TOKEN, json.dumps(REQUEST).encode())
    assert queue.job is None


def test_trend_round_reuses_only_signed_reference_cells_and_recovers_verification(tmp_path, monkeypatch):
    import pandas as pd

    from quant_research.continuity.implementation import prepare_check
    from quant_research_backtest_service import trend_round
    from quant_research_backtest_service.trend_reference_books import MECHANISMS
    from quant_research_signal_runtime.trend_spiral import TrendRoundAccount
    from quant_research_signals.trend_spiral import SYMBOLS

    cohort = 'cash_start_2025'
    roles = {*trend_round.COMMON_ROLES, 'candidate', 'candidate_02', 'candidate_03', 'candidate_04', 'candidate_05'}
    cold_id = 'a' * 32
    sessions = pd.bdate_range('2025-01-02', periods=4)
    quotes = pd.MultiIndex.from_product([sessions, SYMBOLS], names=['trade_date', 'ts_code']).to_frame(index=False)
    quotes = quotes.assign(open=10., observed_open=10., pre_close=10., close=10., up_limit=11., down_limit=9.,
                           opening_halt=False, full_session_halt=False, valuation_only=False, volume_shares=200000.)
    sources = {key: {'sha256': str(i) * 64, 'bytes': i}
               for i, key in enumerate(('quotes', 'events', 'calendar', 'event_proofs'), 1)}
    calls = {'replay': [], 'audit': []}

    class Account(TrendRoundAccount):
        def replay(self, targets, details, **kwargs):
            calls['replay'].append(details['receipt'].role.iloc[0])
            return super().replay(targets, details, **kwargs)

        def audit(self, tables, targets, cost):
            calls['audit'].append(cost)
            return super().audit(tables, targets, cost)

    account = Account(quotes, [], sessions, SYMBOLS, sources, opening_policy=trend_round.opening_policy)
    candidates = {f'item-{role}': role for role in roles if role.startswith('candidate')}
    controls = {item: [] for item in candidates}

    def definition(suite):
        return {'candidate_id': suite, 'candidates': candidates, 'controls': controls,
                'experiments': {role: {'item_id': item} for item, role in candidates.items()},
                'roles': {role: {'mechanism': MECHANISMS.get(role, role), 'parameters': {}} for role in sorted(roles)},
                'clock': {'formation': 'close', 'execution': 'next open'},
                'constraints': {'assets': [*SYMBOLS, 'UNRELATED.SH'] if suite != 'cold' else list(SYMBOLS),
                                'universe_policy': suite, 'holding_sessions': [20, 20], 'max_gross': 1.}}

    def prepare(execution, archive):
        suite = execution['candidate']
        contract = definition(suite)
        runtime = {'sources': sources, 'candidate_only_attachment': suite}
        formed = {}
        for role in roles:
            targets = pd.DataFrame(0., index=sessions, columns=SYMBOLS)
            targets.iloc[:, 0] = .2 if suite == 'changed' and role == 'trend58' else .1
            details = {'receipt': pd.DataFrame({'role': [role] * len(sessions)}), 'decisions': sessions[:-1:20],
                       'decision_mode': 'declared_target_policy', 'implementation': {'version': 2,
                            'signal_start': str(sessions[0].date()), 'required_instruments': [], 'participation': {}}}
            details['_implementation_check'] = prepare_check(account, targets, details, sessions, contract['constraints'])
            formed[role] = (account, targets, details)
        return runtime, contract, formed

    monkeypatch.setattr(trend_round, '_prepare', prepare)
    monkeypatch.setattr(trend_round, 'computation_files', lambda: {'account': TEST_BUILD})
    frozen_dependencies = trend_round.dependency_digests()
    monkeypatch.setattr(trend_round, 'dependency_digests', lambda: frozen_dependencies)
    monkeypatch.setattr(trend_round, 'observe_trend', lambda *args: None)
    monkeypatch.setattr('quant_research_backtest_service.stress_reference.collect_reference',
                        lambda _: nullcontext())

    def approval(name, reference=None, *, build=TEST_BUILD, prior_plan=None):
        execution = {'candidate': name, 'cohort': cohort, 'opening_policy': trend_round.POLICY}
        if reference is not None:
            execution['reference_run'] = reference
        if prior_plan is not None:
            execution['reference_plan_ref'] = prior_plan
        accounts = trend_round.matrix(execution, definition(name))
        return {**plan('trend_round', execution, accounts), 'trial_id': name, 'task_id': f'task-{name}',
                'lane': 'trend_following', 'plan_revision': canonical_hash(execution), 'build_sha256': build}

    approved = [approval('cold')]
    queue = QueueFixture()
    previous = {}
    queue.get = lambda run_id: previous.get(run_id)
    worker, _ = make_worker(tmp_path, approved[0], queue)

    def enqueue(index):
        registered = approved[index]
        request = {**REQUEST, 'trial_id': registered['trial_id'], 'idempotency_key': registered['trial_id']}
        queue.submit('agent', request, canonical_hash(registered), 'owner')
        queue.job['run_id'] = 'abcd'[index] * 32
        for log in calls.values():
            log.clear()

    def check(result, index):
        assert result['state'] == 'succeeded', result['failure']
        registered = approved[index]
        manifest = verify_attestation(
            result['attestation'], {worker.key_id: worker.public_key.public_bytes_raw().hex()},
            environment=queue.environment, trial_id=registered['trial_id'], task_id=registered['task_id'],
            lane=registered['lane'], definition_sha256=registered['definition_sha256'],
            plan_revision=registered['plan_revision'], expected_accounts=registered['accounts'],
            build_sha256=registered['build_sha256'], resolve_many=worker.archive.resolve_many)
        run_dir = tmp_path / queue.environment / result['run_id']
        replay = worker._checkpoint(run_dir / 'replay.json', result)['receipt']['diagnostic_timing']
        verify = worker._checkpoint(run_dir / 'verification.json', result)['report']['diagnostic_timing']
        for role, work in replay['account_work_by_role'].items():
            reused = sum('reference_source' in row for row in manifest['accounts'] if row['role'] == role)
            assert work['accounts'] == work['replayed_accounts'] + work['reused_reference_accounts'] + work['aliased_accounts']
            assert work['accounts'] == verify['account_work_by_role'][role]['accounts'] == 3
            assert work['reused_reference_accounts'] == verify['account_work_by_role'][role]['reused_reference_accounts'] == reused
            if work['replayed_accounts'] == 0:
                assert work['replay_wall_seconds'] == work['save_wall_seconds'] == 0
        replay_measured = sum(work[k] for work in replay['account_work_by_role'].values()
                              for k in ('replay_wall_seconds', 'reference_lookup_copy_wall_seconds', 'save_wall_seconds'))
        verify_measured = sum(work[k] for work in verify['account_work_by_role'].values()
                              for k in ('load_decode_wall_seconds', 'independent_audit_wall_seconds'))
        assert replay['account_loop_residual_wall_seconds'] >= 0
        assert verify['account_read_audit_residual_wall_seconds'] >= 0
        assert replay_measured + replay['account_loop_residual_wall_seconds'] == pytest.approx(replay['account_loop_wall_seconds'])
        assert verify_measured + verify['account_read_audit_residual_wall_seconds'] == pytest.approx(verify['account_read_audit_wall_seconds'])
        return {(row['role'], row['scenario']): row for row in manifest['accounts']}

    enqueue(0)
    cold = worker.step()
    cold_cells = check(cold, 0)
    previous[cold_id] = cold
    assert len(calls['replay']) == len(cold_cells)
    assert {role for (role, _), row in cold_cells.items() if 'reference_input_sha256' in row} == set(MECHANISMS)
    assert all('reference_source' not in row for row in cold_cells.values())

    prior_plan = worker.archive.save_input(approved[0])
    new_build = '4' * 64
    approved.extend(approval(name, cold_id, build=new_build, prior_plan=prior_plan)
                    for name in ('hot', 'changed', 'invalid'))
    monkeypatch.setattr(trend_round, 'computation_files', lambda: {'account': new_build})
    worker = Worker(queue, PlanRegistry(approved[1:]), worker.archive, work_root=tmp_path,
                    build_sha256=new_build, key_id=worker.key_id, signing_key=worker.signing_key)
    enqueue(1)
    original_audit = Account.audit

    def interrupt(*args):
        raise OSError('interrupted independent verifier')

    monkeypatch.setattr(Account, 'audit', interrupt)
    assert worker.step()['state'] == 'verification_failed'
    assert len(calls['replay']) == len(cold_cells) - 9
    assert not (set(calls['replay']) & set(MECHANISMS))
    calls['replay'].clear()
    monkeypatch.setattr(Account, 'audit', original_audit)
    queue.update(queue.job, 'queued')
    hot_cells = check(worker.step(), 1)
    assert not calls['replay'] and len(calls['audit']) == len(cold_cells)
    for cell, row in hot_cells.items():
        if cell[0] in MECHANISMS:
            before = cold_cells[cell]
            assert row['reference_source']['run_id'] == cold_id
            assert row['reference_source']['task_id'] == 'task-cold'
            assert row['reference_source']['build_sha256'] == TEST_BUILD
            assert row['reference_source']['account_id'] == before['computation_id'] != row['computation_id']
            assert row['reference_input_sha256'] == before['reference_input_sha256']
            ledger = lambda refs: {Path(ref['path']).name: ref['sha256'] for ref in refs
                                   if ref['path'].startswith('accounts/') and ref['path'].endswith('.parquet')}
            assert ledger(row['evidence']) == ledger(before['evidence'])
        else:
            assert 'reference_source' not in row

    enqueue(2)
    changed_cells = check(worker.step(), 2)
    assert len(calls['replay']) == len(cold_cells) - 6
    assert {role for (role, _), row in changed_cells.items() if 'reference_source' in row} == {'t43', 'passive'}

    enqueue(3)
    previous[cold_id] = {**cold, 'attestation': {**cold['attestation'], 'signature': '0' * 128}}
    invalid_cells = check(worker.step(), 3)
    assert len(calls['replay']) == len(cold_cells)
    assert all('reference_source' not in row for row in invalid_cells.values())


def submit(api, body=REQUEST, auth=TOKEN):
    return api.dispatch('POST', '/runs', 'Bearer ' + auth, json.dumps(body).encode())


def validate(worker, envelope, trial='trial-1', accounts=ACCOUNTS, definition=DEFINITION):
    signer = worker.signing_key.public_key().public_bytes_raw().hex()
    return verify_attestation(envelope, {'engineering-1': signer}, environment='engineering', trial_id=trial,
                              task_id='task-1', lane='fixture', definition_sha256=definition, plan_revision='2' * 64,
                              expected_accounts=accounts, resolve_many=worker.archive.resolve_many, build_sha256=TEST_BUILD)


def test_narrow_authenticated_submission_and_plan_scope(tmp_path):
    approved = plan()
    _, api = make_worker(tmp_path, approved, QueueFixture())
    approved['execution']['command'] = 'should-not-change-registered-object'
    assert api.registry.get('trial-1', DEFINITION, 'agent')['execution'] == {}
    with pytest.raises(ServiceError, match='authentication_required'):
        submit(api, auth='wrong')
    with pytest.raises(ServiceError, match='invalid_submission_fields'):
        submit(api, {**REQUEST, 'prices': [42]})
    with pytest.raises(ServiceError, match='invalid_submission_fields'):
        submit(api, {**REQUEST, 'executable': 'quick_replay.py'})
    with pytest.raises(ServiceError, match='plan_not_available'):
        submit(api, auth='b' * 32)
    status, job = submit(api)
    assert status == 202
    assert submit(api) == (200, job)
    with pytest.raises(ServiceError, match='idempotency_conflict'):
        submit(api, {**REQUEST, 'definition_sha256': 'd' * 64})
    route = '/runs/' + job['run_id']
    with pytest.raises(ServiceError, match='run_not_available'):
        api.dispatch('GET', route, 'Bearer ' + 'b' * 32)
    assert api.dispatch('GET', route, 'Bearer ' + TOKEN) == (200, job)


def test_plan_registry_reads_append_only_protected_entries(tmp_path):
    registry = PlanRegistry([], plan_dir=tmp_path.resolve())
    with pytest.raises(ServiceError, match='plan_not_available'):
        registry.get('trial-1', DEFINITION, 'agent')
    path = tmp_path / plan_filename('trial-1', DEFINITION)
    path.write_text(json.dumps(plan()), encoding='utf-8')
    assert registry.get('trial-1', DEFINITION, 'agent') == plan()
    with pytest.raises(ServiceError, match='shadowed_plan'):
        PlanRegistry([plan()], plan_dir=tmp_path.resolve()).get('trial-1', DEFINITION, 'agent')
    path.write_text(json.dumps({**plan(), 'trial_id': 'different-trial'}), encoding='utf-8')
    with pytest.raises(ServiceError, match='registry_filename_identity_differs'):
        registry.get('trial-1', DEFINITION, 'agent')


def test_historical_child_keeps_frozen_machine_and_process_identity():
    from quant_research_backtest_service.child import PROCESS_KEYS, _environment

    root = Path(__file__).resolve().parents[1] / 'src'
    config = dict.fromkeys(PROCESS_KEYS, '1')
    reference_env = {**os.environ, **config, 'PYTHONPATH': str(root)}
    child_env = _environment(config, True, root)
    probe = ('import json; from quant_research.continuity.contracts import environment_identity; '
             'print(json.dumps(environment_identity(), sort_keys=True))')
    args = [sys.executable, '-s', '-B', '-c', probe]
    reference = subprocess.check_output(args, env=reference_env)
    actual = subprocess.check_output(args, env=child_env)
    assert json.loads(actual) == json.loads(reference)


def test_retry_resumes_verification_and_sealing_reads_exact_files(tmp_path, monkeypatch):
    queue = QueueFixture()
    worker, api = make_worker(tmp_path, plan(), queue)
    worker.compute_placement = {'status': 'homogeneous'}
    calls = []

    def replay(execution, output):
        calls.append('replay')
        (output / 'nav.json').write_bytes(b'financial ledger')
        return {'complete': True}

    def verify(execution, output, receipt):
        calls.append('verify')
        assert receipt == {'complete': True}
        if calls.count('verify') == 1:
            raise OSError('verification failed once')
        (output / 'audit.json').write_bytes(b'independent evidence')
        return {'audit_version': 'fixture-v1', 'accounts': [{**ACCOUNTS[0], 'computation_id': '4' * 64,
                                                           'evidence': ['nav.json', 'audit.json']}],
                'evaluation': {'passing': 1}}

    monkeypatch.setitem(RUNNERS, 'historical', lambda archive, build: (replay, verify))
    submit(api)
    assert worker.step()['state'] == 'verification_failed'
    queue.update(queue.job, 'queued')
    worker.archive.fail_next = True
    assert worker.step()['state'] == 'seal_failed'
    queue.update(queue.job, 'queued')
    finished = worker.step()
    assert calls == ['replay', 'verify', 'verify']
    assert finished['state'] == 'succeeded'
    run_dir = tmp_path / 'engineering' / finished['run_id']
    replay_record = worker._checkpoint(run_dir / 'replay.json', finished)
    audit_record = worker._checkpoint(run_dir / 'verification.json', finished)
    assert replay_record['compute_placement'] == {'status': 'homogeneous'}
    assert replay_record['replay_process_cpu_seconds'] >= 0 and audit_record['verification_process_cpu_seconds'] >= 0
    result = validate(worker, finished['attestation'])
    with pytest.raises(ServiceError, match='attestation_scope_differs'):
        validate(worker, finished['attestation'], trial='trial-other')
    with pytest.raises(ServiceError, match='attestation_account_matrix_differs'):
        validate(worker, finished['attestation'], accounts=[{**ACCOUNTS[0], 'role': 'base'}])
    file = result['accounts'][0]['evidence'][0]
    worker.archive.object_path(file['sha256']).write_bytes(b'forged ledger!!!')
    with pytest.raises(EvidenceError, match='changed'):
        validate(worker, finished['attestation'])


def test_losing_archive_during_seal_never_signs_changed_audited_artifact(tmp_path, monkeypatch):
    queue = QueueFixture()
    worker, api = make_worker(tmp_path, plan(), queue)

    def replay(execution, output):
        (output / 'nav').write_bytes(b'unmodified')
        return {'complete': True}

    def verify(execution, output, receipt):
        return {'audit_version': 'fixture-v1', 'accounts': [{**ACCOUNTS[0], 'computation_id': '4' * 64,
                                                           'evidence': ['nav']}], 'evaluation': {'passing': 1}}

    monkeypatch.setitem(RUNNERS, 'historical', lambda archive, build: (replay, verify))
    submit(api)
    worker.archive.fail_next = True
    assert worker.step()['state'] == 'seal_failed'
    next((tmp_path / 'engineering').rglob('nav')).write_bytes(b'0123456789')
    queue.update(queue.job, 'queued')
    failed = worker.step()
    assert failed['state'] == 'seal_failed' and failed['failure'] == 'verified_evidence_changed'


@pytest.mark.parametrize(('invalid_checkpoint', 'error'), [
    ('unsigned', 'invalid_stage_checkpoint'),
    ('report_and_hash_changed', 'invalid_stage_checkpoint_signature'),
    ('wrong_stage', 'stage_checkpoint_identity_differs'),
])
def test_worker_refuses_invalid_checkpoint_on_resume(tmp_path, monkeypatch, invalid_checkpoint, error):
    queue = QueueFixture()
    worker, api = make_worker(tmp_path, plan(), queue)

    def replay(execution, output):
        (output / 'nav').write_bytes(b'original')
        return {'complete': True}

    def verify(execution, output, receipt):
        return {'audit_version': 'fixture-v1', 'accounts': [{**ACCOUNTS[0], 'computation_id': '4' * 64,
                                                           'evidence': ['nav']}], 'evaluation': {'passing': 1}}

    monkeypatch.setitem(RUNNERS, 'historical', lambda archive, build: (replay, verify))
    submit(api)
    worker.archive.fail_next = True
    assert worker.step()['state'] == 'seal_failed'
    run_dir = tmp_path / queue.environment / queue.job['run_id']
    path = run_dir / 'verification.json'
    checkpoint = json.loads(path.read_bytes())
    if invalid_checkpoint == 'unsigned':
        checkpoint = {key: checkpoint[key] for key in ('run_id', 'plan_sha256', 'payload', 'sha256')}
    elif invalid_checkpoint == 'report_and_hash_changed':
        checkpoint['payload']['report']['evaluation']['passing'] = 10
        checkpoint['sha256'] = canonical_hash(checkpoint['payload'])
    else:
        checkpoint = json.loads((run_dir / 'replay.json').read_bytes())
    path.write_text(json.dumps(checkpoint), encoding='utf-8')

    def unexpected(*args, **kwargs):
        pytest.fail('Checkpoint rejected too late')

    monkeypatch.setitem(RUNNERS, 'historical', lambda archive, build: (unexpected, unexpected))
    monkeypatch.setattr(worker.archive, 'freeze_tree', unexpected)
    queue.update(queue.job, 'queued')
    failed = worker.step()
    assert failed['state'] == 'replay_failed' and failed['failure'] == error and 'attestation' not in failed


def test_seal_reads_back_the_registered_manifest_object_even_with_fresh_local_bytes(tmp_path, monkeypatch):
    queue = QueueFixture()
    worker, api = make_worker(tmp_path, plan(), queue)
    real_freeze = worker.archive.freeze_tree

    def replay(execution, output):
        (output / 'nav').write_bytes(b'original')
        return {'complete': True}

    def verify(execution, output, receipt):
        return {'audit_version': 'fixture-v1', 'accounts': [{**ACCOUNTS[0], 'computation_id': '4' * 64,
                                                           'evidence': ['nav']}], 'evaluation': {'passing': 1}}

    def corrupt_registered_bundle(root, **kwargs):
        written = real_freeze(root, **kwargs)
        target = worker.archive.object_path(written['sha256'])
        payload = target.read_bytes()
        target.write_bytes(b'!' + payload[1:])
        return written

    monkeypatch.setitem(RUNNERS, 'historical', lambda archive, build: (replay, verify))
    monkeypatch.setattr(worker.archive, 'freeze_tree', corrupt_registered_bundle)
    submit(api)
    finished = worker.step()
    assert finished['state'] == 'seal_failed' and 'attestation' not in finished


def test_native_runner_requires_engineering_environment_until_host_isolated(tmp_path, monkeypatch):
    queue = QueueFixture()
    queue.environment = 'production'
    worker, api = make_worker(tmp_path, plan('listed_cash_native'), queue)
    monkeypatch.setitem(RUNNERS, 'listed_cash_native', lambda *_: pytest.fail('unsupported environment reached runner'))
    submit(api)
    finished = worker.step()
    assert finished['state'] == 'replay_failed' and finished['failure'] == 'runner_engineering_only'


@pytest.mark.parametrize('country', ('CN', 'US'))
def test_listed_cash_from_approved_targets_through_signed_tables(tmp_path, country):
    from quant_research_backtest_service.markets.listed_cash_rules import A_SHARE, CN_PERSONAL, US_NRA, US_STOCK

    queue = QueueFixture()
    archive = ArchiveFixture(tmp_path / 'archive')
    signal = archive.save_input({'schema': 'qr-listed-cash-targets-v1', 'definition_sha256': DEFINITION,
        'source_ref': 'engineering case approved before the opening session', 'targets': [{'target_id': 'buy-1',
            'instrument_id': 'ONE', 'day': '2026-01-06', 'formed_on': '2026-01-05', 'weight': '0.5'}]})
    cn = country == 'CN'
    days = ['2026-01-05', '2026-01-06', '2026-01-07']
    broker = dict(broker_id='fixture-broker', source_ref='explicit engineering terms', valid_from='2024-01-01',
                  valid_through='2026-11-28', commission_rate='0', commission_per_share='0', commission_minimum='5' if cn else '0',
                  commission_maximum_rate=None, includes_cn_handling=True if cn else None, passes_sec31=None if cn else True,
                  passes_taf=None if cn else True, sec_charge_basis=None if cn else 'settlement_date', venue_fees=[])
    snapped = archive.save_input(dict(schema='qr-listed-cash-input-v1', signal_ref=signal,
        profile=dict(profile_id=A_SHARE if cn else US_STOCK, currency='CNY' if cn else 'USD', broker=broker,
                     tax_status=CN_PERSONAL if cn else US_NRA), initial_cash='10000', sessions=days, settlement_sessions=days,
        instruments=[dict(instrument_id='ONE', venue='XSHE' if cn else 'XNYS', issuer_country=country)],
        quotes=[dict(day=day, instrument_id='ONE', open_price='10', close_price='10', lagged_shares=10000,
                     source_ref='fixture opening and lagged turnover', lower_limit='1' if cn else None,
                     upper_limit='100' if cn else None) for day in days],
        slippage=dict(half_spread_bps='0', impact_bps='0', participation='1', source_ref='fixture slippage'),
        dividends=[], splits=[], max_stale_sessions=0, account_id='real-account-fixture'))
    approved = plan('listed_cash', {'schema': 'qr-listed-cash-group-v1', 'accounts': [
        {**ACCOUNTS[0], 'input_ref': snapped, 'signal_definition_sha256': DEFINITION}]})
    worker, api = make_worker(tmp_path, approved, queue)
    worker.archive = archive
    submit(api)
    finished = worker.step()
    assert finished['state'] == 'succeeded'
    manifest = validate(worker, finished['attestation'])
    reference = manifest["evaluation"]["stress_reference"]["roles"]["candidate"]
    assert reference["execution"]["status"] == reference["concentration"]["status"] == "available"
    samples = {s["case"]: s for s in reference["execution"]["samples"]}
    assert set(samples) == {"miss_buys", "miss_rebalances", "omit_instrument"}
    for case in samples.values():
        assert case["metrics"]["total_return"] == case["metrics"]["max_drawdown"] == 0
        assert case["baseline_fills_with_suppressed_intent"] == 1
    assert reference["concentration"]["years"]["2026"]["net_pnl"] == pytest.approx(-5.05 if cn else 0.)
    assert manifest['evaluation']['accounts'][0]['fills'] == 1
    assert manifest['evaluation']['accounts'][0]['ending_nav'] == ('9994.95' if cn else '10000.00')
    qualification = manifest['evaluation']['qualification']
    assert qualification['source_evidence'] == {'signal_basis': 'operator_frozen_targets', 'accounts': [{
        **ACCOUNTS[0], 'market_input_sha256': snapped['sha256'], 'signal_input_sha256': signal['sha256'],
        'profile_id': A_SHARE if cn else US_STOCK, 'tax_status': CN_PERSONAL if cn else US_NRA,
    }]}
    assert qualification['live_opening_tradability_certified'] is False
    assert any(ref['path'].endswith('/targets.json') for ref in manifest['accounts'][0]['evidence'])


@pytest.mark.parametrize(('country', 'treaty'), [('CN', False), ('US', False), ('US', True)])
def test_listed_cash_native_isolated_signal_runs_and_reconciles(tmp_path, country, treaty):
    from engineering.listed_cash_fixture import fixture_documents

    archive = ArchiveFixture(tmp_path / 'archive')
    definition, history, market = fixture_documents(country, treaty=treaty)
    approved_definition = canonical_hash(definition)
    definition_ref, history_ref = archive.save_input(definition), archive.save_input(history)
    source = archive.save_input({'schema': 'qr-listed-cash-native-source-v1',
                                 'definition_ref': definition_ref, 'history_ref': history_ref})
    market_ref = archive.save_input({**market, 'signal_ref': source})
    execution = {'schema': 'qr-listed-cash-group-v1', 'accounts': [
        {**ACCOUNTS[0], 'input_ref': market_ref, 'signal_definition_sha256': approved_definition}]}
    worker, api = make_worker(tmp_path, {**plan('listed_cash_native', execution), 'definition_sha256': approved_definition},
                              QueueFixture())
    worker.archive = archive
    submit(api, {**REQUEST, 'definition_sha256': approved_definition})
    finished = worker.step()
    assert finished['state'] == 'succeeded'
    manifest = validate(worker, finished['attestation'], definition=approved_definition)
    summary = manifest['evaluation']['accounts'][0]
    assert summary['fills'] >= 2
    reference = manifest["evaluation"]["stress_reference"]["roles"]["candidate"]
    assert reference["concentration"]["status"] == "available"
    cases = {s["case"]: s for s in reference["execution"]["samples"]}
    assert cases["omit_instrument"]["status"] == "available"
    # The skipped exit can retain a delisted instrument. The native engine must preserve
    # the gap, and the independently verified ordinary account still has its qualification.
    if cases["miss_rebalances"]["status"] == "unavailable":
        assert "last trade" in cases["miss_rebalances"]["reason"]
        assert reference["execution"]["status"] == "partial"
    qualification = manifest['evaluation']['qualification']
    assert qualification['basis'] == 'listed_cash_engineering'
    assert qualification['source_evidence'] == {
        'signal_basis': 'reformed_from_operator_frozen_definition_and_history',
        'accounts': [{**ACCOUNTS[0], 'profile_id': market['profile']['profile_id'],
                      'tax_status': market['profile']['tax_status'], 'market_input_sha256': market_ref['sha256'],
                      'signal_input_sha256': source['sha256'], 'signal_definition_input_sha256': definition_ref['sha256'],
                      'signal_history_sha256': history_ref['sha256']}],
    }
    assert qualification['market_evidence'] == {'scope': 'operator_frozen_engineering_inputs',
                                                 'exchange_or_broker_records_verified': False}
    assert qualification['live_opening_tradability_certified'] is False
    assert qualification['production_adoption_certified'] is False
    account = manifest['accounts'][0]
    evidence = next(ref for ref in account['evidence'] if ref['path'].endswith('/approved_targets.json'))
    saved = json.loads(archive.resolve(evidence['sha256']).read_bytes())
    assert saved['signal_evidence']['schema'] == 'qr-listed-cash-signal-evidence-v1'


@pytest.mark.skipif(os.environ.get('QR_MYSQL_TESTS') != '1', reason='explicit live MySQL acceptance only')
def test_mysql_concurrent_submit_persists_single_job_and_worker_fence(tmp_path):
    archive = CentralStore(archive_root=tmp_path, prefix='qr_test_' + uuid.uuid4().hex[:12] + '_')
    jobs = MySQLJobs(archive, 'engineering')
    jobs.initialize()
    registry = PlanRegistry([plan()])
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: submit(BacktestAPI(MySQLJobs(archive, 'engineering'), registry,
                                                                  {'agent': sha256(TOKEN.encode()).hexdigest()})), range(8)))
        ids = {job['run_id'] for _, job in results}
        assert len(ids) == 1 and [status for status, _ in results].count(202) == 1
        key = REQUEST['idempotency_key']
        assert jobs.find_submissions('agent', [key, 'missing']) == {key: jobs.find_submission('agent', key)}
        assert jobs.states('agent', ids) == {next(iter(ids)): 'queued'}
        assert jobs.find_submissions('other', [key]) == jobs.states('other', ids) == {}
        with jobs.worker() as first, jobs.worker() as other:
            assert other is None
            job = first.next()
            assert job['run_id'] == ids.pop()
            first.update(job, 'replaying')
        with jobs.worker() as recovered:
            assert recovered.next()['state'] == 'replaying'
    finally:
        with archive.connection() as con, con.cursor() as cursor:
            cursor.execute(f'DROP TABLE {jobs.event_table}')
            cursor.execute(f'DROP TABLE {jobs.job_table}')
