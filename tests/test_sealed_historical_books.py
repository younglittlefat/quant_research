from hashlib import sha256
import json
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, write_json
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.api import BacktestAPI
from quant_research_backtest_service.historical_replay_cache import (
    LOCATOR_SCHEMA, PROOF_FILENAME, VerifiedBooks, cache_configuration,
)
from quant_research_backtest_service.protocol import PlanRegistry, ServiceError, sign_manifest
from quant_research_backtest_service.worker import RUNNERS, Worker
from test_backtest_service import ACCOUNTS, TEST_BUILD, TOKEN, ArchiveFixture, QueueFixture, crypto, plan, submit, validate


@pytest.fixture
def cache_run(tmp_path, monkeypatch):
    signer = crypto.Ed25519PrivateKey.generate()
    archive = ArchiveFixture(tmp_path / 'archive')
    work = tmp_path / 'work'
    work.mkdir()
    original = tmp_path / 'old-research'
    original.mkdir()
    key_id = 'engineering-1'
    config = cache_configuration(archive.archive_root, work, 'engineering', TEST_BUILD, key_id,
                                 signer.public_key().public_bytes_raw().hex(), store_prefix=archive.prefix)
    root = Path(config['root'])
    root.mkdir(parents=True)
    approved = plan(execution={'verified_reuse': config})
    registry = PlanRegistry([approved])
    queue = QueueFixture()
    worker = Worker(queue, registry, archive, work_root=work, build_sha256=TEST_BUILD, key_id=key_id,
                    signing_key=signer)
    api = BacktestAPI(queue, registry, {'agent': sha256(TOKEN.encode()).hexdigest()})
    identity = {'scope': 'sealed synthetic fixed calendar account', 'cash': 100, 'cost': 1.0, 'delay': 1}
    aid = canonical_hash(identity)
    member = f'accounts/{aid}'
    report = f'verification-{"9" * 64}.json'
    tables = {'daily_equity': pd.DataFrame({'nav': [100.0, 101.0]})}
    origins = []

    def replay(execution, output):
        store = RunStore(output)
        cache = VerifiedBooks(execution['verified_reuse'], output, original)
        reused = cache.copy_verified(aid, identity, store)
        origins.append(reused)
        if not reused:
            store.save_account(aid, tables, identity, {'status': 'passed'})
        (output / 'unrelated.json').write_text('a different signed bundle member', encoding='utf-8')
        return {'account_id': aid}

    def verification(execution, output, receipt):
        assert receipt['account_id'] == aid
        actual, _ = RunStore(output).load_account(aid, identity, required=True)
        pd.testing.assert_frame_equal(actual['daily_equity'], tables['daily_equity'], check_exact=True)
        write_json(output / member / report, {'new_account_id': aid, 'independent_audit': {'status': 'passed'},
                                              'exact_table_comparison': {'status': 'passed'}})
        return {'audit_version': 'historical_exact_native_v1', 'evaluation': {'evidence': True},
                'accounts': [{**ACCOUNTS[0], 'computation_id': aid, 'evidence': [
                    f'{member}/manifest.json', f'{member}/{report}', f'{member}/daily_equity.parquet']}]}

    monkeypatch.setitem(RUNNERS, 'historical', lambda *_: (replay, verification))
    _, job = submit(api)
    run_dir = Path(config['attempts']) / job['run_id']
    return worker, queue, config, run_dir, original, identity, aid, root / f'{aid}.json', origins


def test_successful_sealed_cache_hit_reads_only_prior_account(cache_run, monkeypatch):
    worker, queue, config, prior, _, _, aid, locator, origins = cache_run
    worker.archive.fail_next = True
    assert worker.step()['state'] == 'seal_failed'
    assert (prior / 'verification.json').is_file()
    assert not locator.exists() and not (prior / PROOF_FILENAME).exists()
    queue.update(queue.job, 'queued')
    previous = worker.step()
    assert previous['state'] == 'succeeded'
    assert locator.is_file() and (prior / PROOF_FILENAME).is_file()
    sealed = validate(worker, previous['attestation'])
    accounted = {ref['sha256'] for ref in sealed['accounts'][0]['evidence']}
    attempted_reads = []
    original_read = VerifiedBooks._object

    def track(self, ref):
        attempted_reads.append(ref['sha256'])
        return original_read(self, ref)

    monkeypatch.setattr(VerifiedBooks, '_object', track)
    queue.job = {**previous, 'run_id': '1' * 32, 'state': 'queued', 'attestation': None}
    current = worker.step()
    assert current['state'] == 'succeeded' and origins == [False, True]
    assert set(attempted_reads) == accounted | {sealed['artifact_ref']['sha256']}
    assert len(attempted_reads) == len(accounted) + 1
    assert json.loads(locator.read_bytes())['run_id'] == previous['run_id']
    assert validate(worker, current['attestation'])['accounts'][0]['computation_id'] == aid


def test_cache_eligibility_waits_for_success_commit(cache_run, monkeypatch):
    worker, queue, _, prior, _, _, _, locator, _ = cache_run
    update = queue.update

    def lost_commit(job, state, **fields):
        if state == 'succeeded':
            raise OSError('lost authority before finishing the commit')
        return update(job, state, **fields)

    monkeypatch.setattr(queue, 'update', lost_commit)
    with pytest.raises(OSError, match='before finishing'):
        worker.step()
    assert queue.job['state'] == 'sealing'
    assert not locator.exists() and not (prior / PROOF_FILENAME).exists()


def test_cache_index_publication_failure_keeps_committed_signed_result(cache_run, monkeypatch):
    from quant_research_backtest_service import worker as worker_module

    worker, queue, _, prior, _, _, _, locator, _ = cache_run
    committed = []

    def cannot_publish(config, job, output, audit, envelope, signer):
        assert queue.job == job and job['state'] == 'succeeded'
        committed.append(canonical_hash(envelope))
        raise OSError('index share unavailable')

    monkeypatch.setattr(worker_module, 'publish_verified_books', cannot_publish)
    completed = worker.step()
    assert completed['state'] == 'succeeded'
    assert committed == [canonical_hash(completed['attestation'])]
    evaluation = validate(worker, completed['attestation'])['evaluation']
    assert evaluation['evidence'] is True and evaluation['stress_reference']['approved_accounts'] == 1
    assert not locator.exists() and not (prior / PROOF_FILENAME).exists()


def test_worker_rejects_plan_cache_trust_not_owned_by_this_installation(cache_run):
    worker, queue, config, _, _, _, _, _, origins = cache_run
    untrusted = plan(execution={'verified_reuse': {**config, 'public_key_hex': 'a' * 64}})
    worker.registry = PlanRegistry([untrusted])
    queue.job['plan_sha256'] = canonical_hash(untrusted)
    rejected = worker.step()
    assert rejected['state'] == 'replay_failed' and rejected['failure'] == 'approved_cache_trust_differs'
    assert not origins


def test_cache_storage_affinity_separates_build_environment_queue_and_signer(tmp_path):
    roots = set()
    coordinates = [
        ('engineering', TEST_BUILD, 'key', 'a' * 64, 'qr_a_'),
        ('engineering', TEST_BUILD, 'key', 'a' * 64, 'qr_b_'),
        ('engineering-other', TEST_BUILD, 'key', 'a' * 64, 'qr_a_'),
        ('engineering', '4' * 64, 'key', 'a' * 64, 'qr_a_'),
        ('engineering', TEST_BUILD, 'key', 'b' * 64, 'qr_a_'),
    ]
    for environment, build, key_id, public_key, prefix in coordinates:
        config = cache_configuration(tmp_path, tmp_path / 'work', environment, build, key_id, public_key,
                                     store_prefix=prefix)
        root = Path(config['root'])
        roots.add(root)
        assert root.parent == tmp_path / 'verified-accounts-v2'
        root.mkdir(parents=True)
        assert not list(root.iterdir())
    assert len(roots) == len(coordinates)


@pytest.mark.parametrize(('defect', 'reason'), [
    ('legacy_locator', 'invalid_historical_cache_locator'),
    ('no_completion', 'missing_historical_cache_completion'),
    ('unsigned_completion', 'invalid_historical_cache_completion_signature'),
    ('tampered_signed_result', 'invalid_historical_cache_result_signature'),
    ('wrong_build', 'historical_cache_completion_scope_differs'),
    ('wrong_environment', 'historical_cache_completion_scope_differs'),
    ('wrong_plan', 'historical_cached_checkpoint_differs'),
    ('wrong_account', 'missing_historical_cache_account_manifest'),
    ('changed_check', 'historical_cached_checkpoint_differs'),
    ('missing_bundle', 'missing_historical_cache_archive_object'),
    ('changed_table', 'historical_cache_archive_object_changed'),
])
def test_only_prior_sealed_account_can_be_reused(cache_run, defect, reason):
    worker, _, config, prior, original, identity, aid, locator, _ = cache_run
    job = worker.step()
    assert job['state'] == 'succeeded'
    path = prior / PROOF_FILENAME
    saved = json.loads(path.read_bytes())
    if defect == 'legacy_locator':
        write_json(locator, {'schema': 'historical_verified_account_v1', 'account_id': aid,
                             'manifest_sha256': '4' * 64, 'identity': identity})
    elif defect == 'no_completion':
        path.unlink()
    elif defect == 'unsigned_completion':
        del saved['completion']['signature']
        write_json(path, saved)
    elif defect == 'tampered_signed_result':
        saved['attestation']['manifest']['evaluation']['evidence'] = False
        write_json(path, saved)
    elif defect in ('wrong_build', 'wrong_environment', 'wrong_plan'):
        key, value = {'wrong_build': ('build_sha256', '8' * 64), 'wrong_environment': ('environment', 'engineering-other'),
                      'wrong_plan': ('plan_sha256', '6' * 64)}[defect]
        changed = dict(saved['attestation']['manifest'], **{key: value})
        envelope = sign_manifest(changed, worker.signing_key)
        completion = dict(saved['completion']['manifest'], **{key: value}, envelope_sha256=canonical_hash(envelope))
        write_json(path, {'attestation': envelope, 'completion': sign_manifest(completion, worker.signing_key)})
    elif defect == 'wrong_account':
        identity = {**identity, 'delay': 2}
        aid = canonical_hash(identity)
        write_json(locator.with_name(aid + '.json'), {'schema': LOCATOR_SCHEMA,
                                                     'account_id': aid, 'run_id': job['run_id']})
    elif defect == 'changed_check':
        verification = prior / 'verification.json'
        saved_check = json.loads(verification.read_bytes())
        saved_check['payload']['report']['evaluation']['evidence'] = False
        write_json(verification, saved_check)
    elif defect == 'missing_bundle':
        worker.archive.object_path(job['attestation']['manifest']['artifact_ref']['sha256']).unlink()
    else:
        members = job['attestation']['manifest']['accounts'][0]['evidence']
        ref = next(member for member in members if member['path'].endswith('.parquet'))
        worker.archive.object_path(ref['sha256']).write_bytes(b'tampered archive data')
    destination = Path(config['attempts']) / ('2' * 32) / ('3' * 32)
    destination.mkdir(parents=True)
    cache = VerifiedBooks(config, destination, original)
    with pytest.raises(ServiceError, match=reason):
        cache.copy_verified(aid, identity, RunStore(destination))
    assert not (destination / 'accounts' / aid).exists()
