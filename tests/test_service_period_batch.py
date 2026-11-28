import json

import pytest

from engineering import service_period_batch as batch
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import PLAN_SCHEMA, PlanRegistry, ServiceError


ID = '1' * 32
SHA = '2' * 64
BUILD = '3' * 64


def approved(trial='trial-1', runner='historical'):
    return {'schema': PLAN_SCHEMA, 'trial_id': trial, 'task_id': 'case', 'lane': 'fixture',
            'definition_sha256': SHA, 'plan_revision': SHA, 'build_sha256': BUILD, 'principals': ['research'],
            'runner': runner, 'execution': {}, 'accounts': [{'role': 'candidate', 'cohort': 'C', 'scenario': 'normal'}],
            'disclosure': 'owner'}


class Service:
    def __init__(self):
        self.calls = []
        self.state = 'replay_failed'
        self.lost_reply = False

    def __call__(self, action, **arguments):
        self.calls.append((action, arguments))
        if action == 'submit' and self.lost_reply:
            self.lost_reply = False
            raise ServiceError('service_unavailable', 503)
        if action == 'result':
            return {'signed': 'fixture'}
        return {'run_id': ID, 'trial_id': 'trial-1', 'definition_sha256': SHA, 'state': self.state,
                'created_at': 'registered', 'updated_at': 'observed', 'failure': 'frozen_fixture_failure'}


def manifest(plan, fingerprint, run_id, envelope):
    assert fingerprint == canonical_hash(plan) and envelope == {'signed': 'fixture'} and run_id == ID
    return {'accounts': [{'computation_id': SHA}], 'evaluation': {'verified': True}, 'artifact_ref': {'sha256': SHA}}


def test_priority_and_resume_keep_the_frozen_registered_order(tmp_path):
    p1, p2, native = approved('a'), approved('b'), approved('x', 'listed_cash')
    registry = PlanRegistry([p1, p2, native])
    plans = tmp_path / 'plans'
    plans.mkdir()
    for name, plan in zip(('a', 'b', 'native'), (p1, p2, native)):
        (plans / (name+'.json')).write_text(json.dumps(plan), encoding='utf8')
    selected = batch.select_plans(registry, [], [plans], [plans/'b.json'], principal='research', build=BUILD)
    assert [plan['trial_id'] for _, plan in selected] == ['b', 'a']
    evidence = tmp_path / 'evidence'
    batch.freeze_selection(evidence, selected, {'environment': 'engineering', 'build_sha256': BUILD, 'key_id': 'key'})
    assert batch.resume_selection(evidence/'batch-selection.json', registry, principal='research', build=BUILD) == selected
    with pytest.raises(ValueError, match='changed since batch start'):
        replacement = PlanRegistry([{**p1, 'execution': {'changed': True}}, p2, native])
        batch.resume_selection(evidence/'batch-selection.json', replacement, principal='research', build=BUILD)


def test_lane_and_task_filter_only_admitted_plans(tmp_path):
    first = approved('first')
    second = {**approved('second'), 'lane': 'other'}
    third = {**approved('third'), 'task_id': 'other-case'}
    registry = PlanRegistry([first, second, third])
    for plan in (first, second, third):
        (tmp_path / (plan['trial_id'] + '.json')).write_text(json.dumps(plan), encoding='utf8')
    filters = dict(principal='research', build=BUILD, lanes=['fixture'], tasks=['case'])
    selected = batch.select_plans(registry, [], [tmp_path], [], **filters)
    assert [row for _, row in selected] == [first]
    with pytest.raises(ValueError, match='outside the selected lane or task'):
        batch.select_plans(registry, [], [tmp_path], [tmp_path / 'second.json'], **filters)


def test_lost_submit_reply_and_service_retry_preserve_original_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(batch.time, 'sleep', lambda _: None)
    service = Service()
    service.lost_reply = True
    plan = approved()
    fingerprint = canonical_hash(plan)
    failed, may_continue = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest)
    assert may_continue and failed['event'] == 'service_failed'
    assert service.calls[0] == service.calls[1] == ('submit', {'trial_id': 'trial-1', 'definition_sha256': SHA,
                                                            'idempotency_key': 'replay-' + fingerprint})
    service.state = 'succeeded'  # The operator retried the same existing run.
    result, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest)
    assert result['event'] == 'verified' and result['run_id'] == ID and result['new_accounts'] is None
    assert [action for action, _ in service.calls] == ['submit', 'submit', 'status', 'result']
    history = batch.Observations(tmp_path, fingerprint, plan).events
    assert [event['event'] for event in history] == ['request_failed', 'submitted', 'service_failed', 'verified']
    collected, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest)
    assert collected['reused_verified_observation']
    assert len(service.calls) == 4


def test_archive_failure_is_preserved_and_operator_counts_are_bound(tmp_path):
    plan, service = approved(), Service()
    fingerprint = canonical_hash(plan)
    service.state = 'succeeded'
    audit = tmp_path / 'operator'
    (audit / ID).mkdir(parents=True)

    def corrupt(*args):
        raise ServiceError('bundle_member_readback_failed')

    failed, may_continue = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=corrupt)
    assert may_continue and failed['phase'] == 'independent_readback'
    replay = {'receipt': {'accounts': {'one': {'account_id': SHA}}, 'new_accounts': 0, 'reused_verified_accounts': 1,
                          'logical_aliases': 0, 'replay_input': 'frozen_formation'}}
    checkpoint = {'run_id': ID, 'plan_sha256': fingerprint, 'payload': replay, 'sha256': canonical_hash(replay)}
    (audit / ID / 'replay.json').write_text(json.dumps({**checkpoint, 'sha256': '0'*64}), encoding='utf8')
    failed, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest, operator_audit=audit,
                                  allow_legacy_checkpoint=True)
    assert failed['phase'] == 'operator_audit'
    (audit / ID / 'replay.json').write_text(json.dumps(checkpoint), encoding='utf8')
    rejected, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest, operator_audit=audit)
    assert rejected['phase'] == 'operator_audit'
    verified, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest, operator_audit=audit,
                                    allow_legacy_checkpoint=True)
    assert verified['event'] == 'verified' and verified['new_accounts'] == 0 and verified['reused_verified_accounts'] == 1
    assert verified['account_work_source']['guarantee'] == 'legacy_digest_bound_unsigned'
    invalidated, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=corrupt)
    assert invalidated['event'] == 'collection_failed'
    restored, _ = batch.collect_one(tmp_path, fingerprint, plan, client=service, verify=manifest)
    history = batch.Observations(tmp_path, fingerprint, plan).events
    assert history[-1] == restored and restored['event'] == 'verified' and restored['reused_verified_accounts'] == 1
    assert [action for action, _ in service.calls].count('submit') == 1


def test_unknown_active_job_does_not_allow_next_submission(tmp_path, monkeypatch):
    monkeypatch.setattr(batch.time, 'sleep', lambda _: None)
    plan = approved()

    def client(action, **kwargs):
        if action == 'submit':
            return {'trial_id': 'trial-1', 'definition_sha256': SHA, 'run_id': ID, 'state': 'queued',
                    'created_at': 'registered', 'updated_at': 'observed'}
        assert action == 'status'
        raise ServiceError('service_unavailable', 503)

    result, may_continue = batch.collect_one(tmp_path, canonical_hash(plan), plan, client=client, verify=manifest, network_tries=2)
    assert result['event'] == 'collection_failed' and not may_continue
    assert result['run_id'] == ID and result['phase'] == 'status'


def test_signed_stage_checkpoint_checks_public_key_and_whole_scope(tmp_path):
    pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from quant_research_backtest_service.protocol import canonical_bytes

    plan = approved()
    journal = batch.Observations(tmp_path, canonical_hash(plan), plan)
    journal.run_id = ID
    key = Ed25519PrivateKey.generate()
    trust = {'environment': 'engineering', 'key_id': 'trusted', 'build_sha256': BUILD,
             'public_key_hex': key.public_key().public_bytes_raw().hex()}
    payload = {'proof': 1}
    claims = {name: value for name, value in trust.items() if name != 'public_key_hex'}
    claims.update(stage='replay', schema='qr-backtest-stage-checkpoint-v1', run_id=ID,
                  plan_sha256=journal.binding['plan_sha256'], sha256=canonical_hash(payload))
    observed = {**claims, 'payload': payload, 'signature': key.sign(canonical_bytes(claims)).hex()}
    assert batch._checkpoint_payload(observed, journal, trust, False) == (payload, 'ed25519_signed_replay_checkpoint')
    for field, mismatch in (('stage', 'verification'), ('environment', 'production'), ('run_id', '2'*32),
                            ('build_sha256', '4'*64), ('plan_sha256', '5'*64)):
        with pytest.raises(ValueError, match='scope differs'):
            batch._checkpoint_payload({**observed, field: mismatch}, journal, trust, False)
    with pytest.raises(InvalidSignature):
        batch._checkpoint_payload({**observed, 'signature': '00'*64}, journal, trust, True)
