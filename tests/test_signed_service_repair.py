from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import provider_binding, session, signed_service_repair as repair
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.protocol import RESULT_SCHEMA, canonical_bytes, plan_filename


def _fixture(tmp_path):
    store = repair.CentralStore(prefix='qr_fixture_', archive_root=tmp_path / 'archive')
    task = 'research-fixture'
    cohort = 'continuous'
    trial = 'fixture-continuous'

    def cas(value):
        raw = canonical_bytes(value)
        ref = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
        path = store.object_path(ref['sha256'])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return ref

    source = {'schema': 'trend_round_v1', 'cohort': cohort, 'candidate': 'fixture',
              'definition_ref': cas({'strategy': 'one'}), 'runtime_ref': cas({'market': 'one'})}
    matrix = [{'role': role, 'cohort': cohort, 'scenario': 'normal'} for role in ('candidate', 'control')]
    identity = {'targets': 'same', 'formation_receipt': 'same'}
    accounts = [dict(row, account_rule='trend_observed_open_v1', input_ref=cas({'input': 'same'}),
                     orders_ref=cas([{'order': 'same'}]),
                     account_identity={'account_id': canonical_hash(identity), 'identity': identity})
                for row in matrix]

    def install(name, change=None):
        release = tmp_path / name
        (release / 'plans').mkdir(parents=True)
        (release / 'order-admissions').mkdir()
        build = sha256(name.encode()).hexdigest()
        (release / 'qr-backtest.exe').write_bytes(name.encode())
        proof = {'order_formation_build': build, 'accounts': {'frozen': 'trace'}}
        admitted = {'schema': 'qr-research-order-admission-v2', 'formation_contract': 'trend_round',
                    'trial_id': trial, 'task_id': task, 'lane': 'trend_following', 'build_sha256': build,
                    'principal': 'research', 'accounts': deepcopy(accounts), 'source_execution': source,
                    'strategy_ref': source['definition_ref'], 'market_ref': source['runtime_ref'],
                    'clock': {'formation': 'close'}}
        if change:
            change(admitted, proof)
        admitted['formation_ref'] = cas(proof)
        raw = canonical_bytes(admitted)
        admission_ref = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
        (release / 'order-admissions' / (admission_ref['sha256'] + '.json')).write_bytes(raw)
        execution = {'schema': 'qr-cash-orders-v1', 'formation_contract': 'trend_round',
                     'admission_ref': admission_ref, 'source_execution': source, 'accounts': admitted['accounts']}
        plan = {'schema': 'qr-backtest-plan-v1', 'trial_id': trial, 'task_id': task, 'lane': 'trend_following',
                'definition_sha256': canonical_hash({**execution, 'schema': 'qr-cash-orders-definition-v1',
                                                    'lane': 'trend_following'}),
                'plan_revision': canonical_hash(execution), 'build_sha256': build, 'principals': ['research'],
                'runner': 'historical', 'execution': execution, 'accounts': matrix, 'disclosure': 'owner'}
        path = release / 'plans' / plan_filename(trial, plan['definition_sha256'])
        write_json(path, plan)
        transport = {'schema': 'signed_service_batch_v1', 'task_id': task, 'lane': 'trend_following',
                     'environment': 'engineering', 'build_sha256': build, 'receipt_schema': RESULT_SCHEMA,
                     'plan_refs': {cohort: provider_binding.reference(path)}, 'base_provider_sha256': 'a' * 64,
                     'store_prefix': store.prefix, 'archive_root': str(store.archive_root),
                     'concurrency': 1, 'process_tree_rss_bytes': 1 << 30}
        write_json(release / 'installation.json', transport)
        return transport, plan

    old_transport, old_plan = install('old')
    original = old_transport, {cohort: old_plan}, {'runtime': 'one'}, {'candidates': {'item': 'candidate'}}
    run = 'a' * 32
    key = task + '-continuous'
    request = {'trial_id': trial, 'definition_sha256': old_plan['definition_sha256'], 'idempotency_key': key}
    job = {**request, 'principal': 'research', 'run_id': run, 'request_sha256': canonical_hash(request),
           'plan_sha256': canonical_hash(old_plan), 'state': 'replay_failed',
           'failure': 'invalid_cash_orders_contract', 'attestation': None, 'exposed_at': None}
    runs_path = tmp_path / 'original-runs.json'
    write_json(runs_path, {cohort: run})
    body = {'run_id': task, 'comparisons': [{'kind': 'campaign'}], 'deliveries': []}

    def proposal(change=None):
        new_transport, new_plan = install('new', change)
        path = tmp_path / 'new-transport.json'
        write_json(path, new_transport)
        return {'transport_ref': provider_binding.reference(path), 'original_runs_ref': provider_binding.reference(runs_path),
                'reason': 'Keep the same inputs and orders while repairing shared computation IDs.'}, new_transport, new_plan

    return SimpleNamespace(original=original, proposal=proposal, jobs={key: job}, body=body)


def test_repair_keeps_frozen_comparisons_and_accepts_unchanged_formation(tmp_path, monkeypatch):
    f = _fixture(tmp_path)
    proposed, new_transport, new_plan = f.proposal()
    monkeypatch.setattr(repair, 'MySQLJobs', lambda *_: SimpleNamespace(find_submissions=lambda *_: f.jobs))
    failures, admissions = repair.validate_registration(f.body, tmp_path, proposed, f.original)
    assert failures['continuous']['state'] == 'replay_failed'
    assert len(admissions) == 2 and all(Path(ref['path']).is_file() for ref in admissions)
    assert 'signed_service_repair' not in f.body
    body = {**f.body, 'signed_service_repair': proposed}
    assert provider_binding._signed_service_execution_scope(body, {}, tmp_path, original=f.original) == (
        new_transport, {'continuous': new_plan}, *f.original[2:])
    assert f.original[1]['continuous']['build_sha256'] != new_plan['build_sha256']


@pytest.mark.parametrize('changed, message', [
    ('orders', 'changed the frozen ordered plan'),
    ('formation', 'changed frozen formation evidence'),
    ('authority', 'changed transport authority'),
    ('job', 'original unexposed alias replay failure'),
])
def test_repair_rejects_changed_contract_or_exposed_attempt(tmp_path, monkeypatch, changed, message):
    f = _fixture(tmp_path)

    def change(admitted, proof):
        if changed == 'orders':
            admitted['accounts'][0]['orders_ref']['sha256'] = '9' * 64
        if changed == 'formation':
            proof['accounts']['frozen'] = 'different'

    proposed, transport, _ = f.proposal(change)
    if changed == 'authority':
        transport['store_prefix'] = 'qr_different_'
        path = Path(proposed['transport_ref']['path'])
        write_json(path, transport)
        proposed['transport_ref'] = provider_binding.reference(path)
    if changed == 'job':
        next(iter(f.jobs.values()))['exposed_at'] = '2026-12-07'
    monkeypatch.setattr(repair, 'MySQLJobs', lambda *_: SimpleNamespace(find_submissions=lambda *_: f.jobs))
    with pytest.raises(EvidenceError, match=message):
        repair.validate_registration(f.body, tmp_path, proposed, f.original)


def test_registration_preserves_the_original_session_and_is_idempotent(tmp_path, monkeypatch):
    f = _fixture(tmp_path)
    proposed, _, _ = f.proposal()
    body = {**f.body, 'status': 'active', 'scope': 'research', 'lane': 'trend_following',
            'mandate_sha256': 'original-mandate'}
    before = deepcopy(body)
    state = {'versions': {1: {'sha256': 'original-mandate'}}, 'active_version': 1}
    archived, persisted = [], []
    ledger = SimpleNamespace(workspace=tmp_path, status=lambda: {'state': state, 'sha256': 'head'},
                             mandate=lambda _: {}, store=SimpleNamespace(archive_evidence=lambda refs, _: archived.extend(refs)))
    monkeypatch.setattr(session, 'load_session', lambda *args, **kwargs: (body, tmp_path / 'session.json', 'prior-cas'))
    monkeypatch.setattr(session, '_save', lambda *args, **kwargs: persisted.append(kwargs['expected']))
    monkeypatch.setattr(provider_binding, '_signed_service_scope', lambda *_: f.original)
    monkeypatch.setattr(repair, 'MySQLJobs', lambda *_: SimpleNamespace(find_submissions=lambda *_: f.jobs))

    recorded = session.register_signed_service_repair(ledger, **proposed)
    assert {k: v for k, v in body.items() if k != 'signed_service_repair'} == before
    assert recorded == body['signed_service_repair'] == session.register_signed_service_repair(ledger, **proposed)
    assert persisted == ['prior-cas']
    assert len(archived) == 5
    with pytest.raises(EvidenceError, match='already bound'):
        session.register_signed_service_repair(ledger, **{**proposed, 'reason': 'other'})
