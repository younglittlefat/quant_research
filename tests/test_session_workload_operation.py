"""Finite faults against the real session load/mutation/save path; no funds."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import shutil

import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.core.experiment import EvidenceError, canonical_hash
from test_research_session import ArchiveFixture
from test_session_account_storage import case


@pytest.fixture
def task(tmp_path, monkeypatch):
    body = case(tmp_path)
    body['deliveries'][0]['item_id'] = 'original-completed-binding'
    store = ArchiveFixture(tmp_path/'archive')
    counts = {'status': 0, 'get': 0, 'cas': [], 'verify': [], 'decode': [], 'events': []}
    state = {'lane': body['lane'], 'lease': None, 'trials': {}}

    def status():
        counts['status'] += 1
        return {'state': deepcopy(state)}

    ledger = SimpleNamespace(workspace=tmp_path, store=store, status=status)
    path = tmp_path/'session.json'
    revision = session._save(ledger, body, path)
    write_json(session._pointer(ledger, body['lane']), {'path': str(path)})
    spec = body['comparisons'][0]
    workload = Path(spec['workload_ref']['path'])
    store.stage_object(workload)
    original_get, original_put = store.get, store.put
    original_verify, original_read = session.verify_ref, session.read_json

    def get(*args):
        counts['get'] += 1
        return original_get(*args)

    def put(kind, key, value, expected=None):
        counts['cas'].append(expected)
        # ArchiveFixture itself is intentionally small; enforce the production
        # expected-revision contract here, without replacing the session path.
        actual = original_get(kind, key)[1]
        if expected != actual:
            raise EvidenceError('fixture', 'central CAS conflict', expected=expected, actual=actual)
        return original_put(kind, key, value, expected=expected)

    def verify(ref, workspace):
        if ref['sha256'] == spec['workload_ref']['sha256']:
            counts['verify'].append(deepcopy(ref))
        return original_verify(ref, workspace)

    def decode(file):
        if Path(file).resolve() in (workload.resolve(), store.resolve(spec['workload_ref']['sha256']).resolve()):
            counts['decode'].append(str(file))
        return original_read(file)

    monkeypatch.setattr(store, 'get', get)
    monkeypatch.setattr(store, 'put', put)
    monkeypatch.setattr(session, 'verify_ref', verify)
    monkeypatch.setattr(session, 'read_json', decode)
    # A blocked fixture has no return availability or economic account review.
    # Capture the ordinary timing events after the real successful CAS only.
    timer = SimpleNamespace(event=lambda kind, **row: counts['events'].append((kind, row)))
    monkeypatch.setattr(session, '_session_timing_scope', lambda *args: nullcontext(timer))
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    result = tmp_path/'blocked.json'
    write_json(result, {'reason': 'finite engineering fixture, no funds'})
    return SimpleNamespace(body=body, ledger=ledger, store=store, path=path,
                           revision=revision, workload=workload, spec=spec,
                           counts=counts, original_get=original_get,
                           original_put=original_put, result_ref=session.reference(result))


def deliver(task, item, function=None):
    return (function or session.record_deliveries)(task.ledger, deliveries=[{
        'item_id': item, 'classification': 'inherited', 'status': 'blocked',
        'result_ref': task.result_ref}])


def authority(task):
    return task.original_get('research_session', 'trend_following/storage-fixture')


def test_actual_public_operation_reuses_workload_but_reads_central_and_cas_each_time(task):
    # Same real body/function before and after enabling the boundary: only the
    # wrapper differs. The unwrapped public mutation still exercises load/save.
    deliver(task, 'without-boundary', session.record_deliveries.__wrapped__)
    assert len(task.counts['verify']) == len(task.counts['decode']) == 2
    previous = authority(task)[1]
    second_expected = previous
    deliver(task, 'operation-one')
    assert len(task.counts['verify']) == len(task.counts['decode']) == 3
    assert task.counts['cas'][-1] == previous
    previous = authority(task)[1]
    deliver(task, 'operation-two')
    assert len(task.counts['verify']) == len(task.counts['decode']) == 4
    assert task.counts['status'] == task.counts['get'] == 3
    assert task.counts['cas'] == [task.revision, second_expected, previous]
    assert session._operation_workloads.get() is None
    restored, _, _ = session.load_session(task.ledger)
    assert restored['comparisons'] == task.body['comparisons']
    assert restored['started_at'] == task.body['started_at']
    assert [kind for kind, _ in task.counts['events']] == ['research_delivery']*3


def test_central_fresh_body_replaces_stale_local_projection(task):
    stored, old_revision = authority(task)
    updated = {**stored, 'central_only_note': 'fresh authoritative state'}
    fresh = task.original_put('research_session', 'trend_following/storage-fixture', updated)
    assert read_json(task.path)['revision'] == old_revision
    deliver(task, 'after-central-change')
    saved, _ = authority(task)
    assert saved['central_only_note'] == updated['central_only_note']
    assert task.counts['cas'] == [fresh]
    assert task.counts['get'] == task.counts['status'] == 1


def test_concurrent_cas_rejection_preserves_local_and_emits_no_events(task, monkeypatch):
    before = task.path.read_bytes()
    checked_put = task.store.put

    def racing_put(kind, key, body, expected=None):
        current, _ = task.original_get(kind, key)
        task.original_put(kind, key, {**current, 'concurrent_note': 'different revision'})
        return checked_put(kind, key, body, expected=expected)

    monkeypatch.setattr(task.store, 'put', racing_put)
    with pytest.raises(EvidenceError, match='CAS conflict'):
        deliver(task, 'conflicting-write')
    assert task.counts['cas'] == [task.revision]
    assert task.path.read_bytes() == before
    assert not task.counts['events']
    assert len(authority(task)[0]['deliveries']) == 1
    assert session._operation_workloads.get() is None


def test_dirty_loaded_body_cannot_poison_frozen_inventory_or_save(task, monkeypatch):
    before = task.path.read_bytes()
    original_save = session._save

    def dirty_save(ledger, body, path, **kwargs):
        body['comparisons'][0]['accounts']['candidate']['identity']['cash'] = 1.
        return original_save(ledger, body, path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(session, '_save', dirty_save)
        with pytest.raises(EvidenceError, match='accounts differ from frozen workload'):
            deliver(task, 'dirty')
    assert task.path.read_bytes() == before
    assert authority(task)[1] == task.revision
    assert not task.counts['cas'] and not task.counts['events']
    assert session._operation_workloads.get() is None
    deliver(task, 'clean-next-operation')
    restored, _, _ = session.load_session(task.ledger)
    assert restored['comparisons'] == task.body['comparisons']


def test_returned_mutable_accounts_are_isolated_within_same_operation(task):
    @session._workload_operation
    def read_twice():
        first = session._workload_accounts(task.spec, task.ledger.workspace)
        first['candidate']['identity']['weights'].append(9.)
        first['cost']['account_id'] = 'dirty'
        second = session._workload_accounts(task.spec, task.ledger.workspace)
        assert second == task.spec['accounts']
        assert first != second

    read_twice()
    assert len(task.counts['verify']) == len(task.counts['decode']) == 1


def test_same_operation_file_change_rejects_before_save_and_next_full_sha_rejects(task, monkeypatch):
    before = task.path.read_bytes()
    original_save = session._save

    def changed_save(*args, **kwargs):
        task.workload.write_text('{}', encoding='utf8')
        return original_save(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(session, '_save', changed_save)
        with pytest.raises(EvidenceError, match='immutable workload changed during session operation'):
            deliver(task, 'changed-file')
    assert task.path.read_bytes() == before and authority(task)[1] == task.revision
    assert not task.counts['cas'] and not task.counts['events']
    with pytest.raises(EvidenceError, match='evidence missing or changed'):
        deliver(task, 'next-operation')
    assert len(task.counts['verify']) == 2
    assert session._operation_workloads.get() is None


@pytest.mark.parametrize('point', ['verification', 'decoding'])
def test_first_verification_or_decode_file_race_rejects(task, monkeypatch, point):
    if point == 'verification':
        original = session.verify_ref

        def changed(ref, workspace):
            path = original(ref, workspace)
            if ref['sha256'] == task.spec['workload_ref']['sha256']:
                task.workload.write_text('{}', encoding='utf8')
            return path

        monkeypatch.setattr(session, 'verify_ref', changed)
    else:
        original = session.read_json

        def changed(path):
            value = original(path)
            if Path(path).resolve() == task.workload.resolve():
                task.workload.write_text('{}', encoding='utf8')
            return value

        monkeypatch.setattr(session, 'read_json', changed)
    with pytest.raises(EvidenceError, match='immutable workload changed during'):
        deliver(task, 'first-read-race')
    assert authority(task)[1] == task.revision
    assert not task.counts['cas'] and not task.counts['events']
    assert session._operation_workloads.get() is None


@pytest.mark.parametrize('change', ['full-ref', 'path', 'campaign', 'item'])
def test_new_ref_path_or_identity_requires_new_full_verification(task, change):
    spec = deepcopy(task.spec)
    if change == 'full-ref':
        spec['workload_ref']['receipt_note'] = 'another complete ref identity'
    elif change == 'path':
        copied = task.ledger.workspace/'second-original.json'
        shutil.copyfile(task.workload, copied)
        spec['workload_ref'] = session.reference(copied)
    elif change == 'campaign':
        spec['campaign_id'] = 'different-plan'
    else:
        spec['item_id'] = 'different-item'

    @session._workload_operation
    def read_two_bindings():
        session._workload_accounts(task.spec, task.ledger.workspace)
        return session._workload_accounts(spec, task.ledger.workspace)

    if change in ('campaign', 'item'):
        with pytest.raises(EvidenceError, match='workload identity differs'):
            read_two_bindings()
    else:
        assert read_two_bindings() == task.spec['accounts']
    assert len(task.counts['verify']) == 2
    assert session._operation_workloads.get() is None


def archived_fallback(task, monkeypatch):
    from quant_research.adapters import central
    task.workload.unlink()  # Only pytest's new temporary original, already staged.
    monkeypatch.delenv('QR_STORAGE_BACKEND')
    original_resolve = task.store.resolve

    def resolve(digest):
        path = original_resolve(digest)
        assert session.reference(path)['sha256'] == digest
        return path

    monkeypatch.setattr(task.store, 'resolve', resolve)
    monkeypatch.setattr(central, 'CentralStore', lambda: task.store)


def test_missing_local_original_falls_back_to_verified_archive_within_operation(task, monkeypatch):
    archived_fallback(task, monkeypatch)
    deliver(task, 'NAS-original')
    assert len(task.counts['verify']) == len(task.counts['decode']) == 1
    restored, _, _ = session.load_session(task.ledger)
    assert restored['comparisons'] == task.body['comparisons']
    assert not task.workload.exists()


def test_missing_local_original_in_offline_fixture_fails_closed(task):
    task.workload.unlink()
    with pytest.raises(EvidenceError, match='offline evidence is missing'):
        deliver(task, 'offline-missing')
    assert authority(task)[1] == task.revision
    assert not task.counts['cas'] and not task.counts['events']
    assert session._operation_workloads.get() is None


@pytest.mark.parametrize('change', ['local-appears', 'archive-changes'])
def test_archive_hit_then_path_change_does_not_reuse_old_certificate(task, monkeypatch, change):
    archived_fallback(task, monkeypatch)
    original_save = session._save

    def changed_save(*args, **kwargs):
        archive = task.store.resolve(task.spec['workload_ref']['sha256'])
        if change == 'local-appears':
            shutil.copyfile(archive, task.workload)
        else:
            archive.write_text('{}', encoding='utf8')
        return original_save(*args, **kwargs)

    monkeypatch.setattr(session, '_save', changed_save)
    with pytest.raises(EvidenceError, match='immutable workload changed during session operation'):
        deliver(task, 'changed-resolution')
    assert authority(task)[1] == task.revision
    assert not task.counts['cas'] and not task.counts['events']
    assert session._operation_workloads.get() is None


def test_nested_public_operation_has_fresh_cache_and_restores_outer_scope(task):
    @session._workload_operation
    def outer():
        first = session._workload_accounts(task.spec, task.ledger.workspace)
        deliver(task, 'nested-public')
        assert session._workload_accounts(task.spec, task.ledger.workspace) == first

    outer()
    # One outer certificate, a separate inner public certificate, no third read.
    assert len(task.counts['verify']) == len(task.counts['decode']) == 2
    assert task.counts['get'] == task.counts['status'] == len(task.counts['cas']) == 1
    assert session._operation_workloads.get() is None
    deliver(task, 'independent-next')
    assert len(task.counts['verify']) == 3


def test_exception_discards_certificate_before_next_independent_operation(task):
    @session._workload_operation
    def interrupted():
        session._workload_accounts(task.spec, task.ledger.workspace)
        raise RuntimeError('after verified read')

    with pytest.raises(RuntimeError, match='after verified read'):
        interrupted()
    assert session._operation_workloads.get() is None
    deliver(task, 'after-exception')
    assert len(task.counts['verify']) == len(task.counts['decode']) == 2
    assert task.counts['get'] == task.counts['status'] == len(task.counts['cas']) == 1


def test_stored_ids_nested_mutation_cannot_poison_operation_inventory(task):
    original = deepcopy(task.body)

    @session._workload_operation
    def check_same_operation():
        first = session.stored_session_body(task.body, task.ledger.workspace)
        second = session.stored_session_body(task.body, task.ledger.workspace)
        assert first == second
        left = first['comparisons'][0]['accounts']
        right = second['comparisons'][0]['accounts']
        assert left is not right
        assert all(left[role] is not right[role] for role in left)
        left['candidate']['account_id'] = 'dirty-returned-id'
        with pytest.raises(EvidenceError, match='stored session account inventory differs'):
            session.materialize_session_body(first, task.ledger.workspace)
        with pytest.raises(EvidenceError, match='stored session account inventory differs'):
            session.stored_session_body(first, task.ledger.workspace)
        clean = session.stored_session_body(task.body, task.ledger.workspace)
        assert clean == second
        assert session._workload_accounts(task.spec, task.ledger.workspace) == original['comparisons'][0]['accounts']
        assert session.materialize_session_body(second, task.ledger.workspace) == original
        assert task.body == original

    check_same_operation()
    assert len(task.counts['verify']) == len(task.counts['decode']) == 1
    assert not task.counts['cas'] and not task.counts['events']
    assert session._operation_workloads.get() is None


@pytest.mark.parametrize('case', [
    'shared', 'active_reader', 'changed_shared', 'same_digest_wrong_path', 'same_path_wrong_digest',
])
def test_signed_delivery_checks_distinct_exposure_bytes_before_finish_and_save(tmp_path, monkeypatch, case):
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity import campaign_delivery, delivery, provider_binding

    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    shared = tmp_path/'shared.parquet'
    shared.write_bytes(b'exact original bytes')
    common = session.reference(shared)
    different = tmp_path/'different.parquet'
    different.write_bytes(b'exact original bytes')
    different_ref = session.reference(different)
    different.write_bytes(b'a changed path with the same claimed digest')
    comparisons, deliveries = [], []
    for item in ('first', 'second'):
        result = tmp_path/f'{item}.json'
        write_json(result, {'delivery_comparison_id': item})
        comparisons.append({'comparison_id': item, 'candidate_id': item, 'kind': 'campaign', 'accounts': {}})
        deliveries.append({'item_id': item, 'classification': 'variant', 'status': 'completed',
                           'result_ref': session.reference(result), 'comparison_id': item,
                           'economic_review_ref': {'tag': item}})
    body = {'status': 'active', 'lane': 'trend_following', 'deliveries': [], 'comparisons': comparisons}
    state = {'trials': {}}
    ledger = SimpleNamespace(workspace=tmp_path, status=lambda: {'state': state},
                             mandate=lambda _: {'efficiency_policy': {'execution_mode': 'signed_service_batch_v1'}})
    seen, finishes, saved, events = [], [], [], []
    real_verify = session.verify_ref

    def verify(r, workspace):
        if r['path'].endswith('.parquet'):
            seen.append(r)
        return real_verify(r, workspace)

    def inspect(spec, staged_body, *_args, **_kwargs):
        attached = any(row['comparison_id'] == spec['comparison_id'] for row in staged_body['deliveries'])
        if attached and case == 'changed_shared' and spec['comparison_id'] == 'second':
            shared.write_bytes(b'changed once the first delivery has been staged')
        refs = [common]
        if spec['comparison_id'] == 'second':
            if case == 'same_digest_wrong_path':
                refs.append(different_ref)
            if case == 'same_path_wrong_digest':
                refs.append({**common, 'sha256': '0' * 64})
        return {'complete': True, 'account_refs': refs}, attached, None

    monkeypatch.setattr(session, 'verify_workspace_runtime', lambda _: None)
    monkeypatch.setattr(session, 'load_session', lambda *_args, **_kwargs: (body, tmp_path/'session.json', 'head'))
    monkeypatch.setattr(session, 'verify_ref', verify)
    monkeypatch.setattr(session, '_operation_timer',
                        lambda *_: SimpleNamespace(stage=lambda *_args, **_kwargs: nullcontext()))
    monkeypatch.setattr(session, '_session_timing_scope', lambda *_: nullcontext(
        SimpleNamespace(event=lambda kind, **row: events.append((kind, row)))))
    monkeypatch.setattr(session, '_save', lambda _ledger, value, path, *, expected: saved.append((value, expected)))
    monkeypatch.setattr(campaign_delivery, 'final_result', lambda *_args, **_kwargs: None)
    monkeypatch.setattr(delivery, 'verify_review', lambda *_: None)
    monkeypatch.setattr(delivery, 'inspect_comparison', inspect)
    monkeypatch.setattr(provider_binding, 'finish_delivery',
                        lambda *args, **kw: finishes.append((args[3]['comparison_id'], kw['evidence_refs'])))

    if case in ('changed_shared', 'same_digest_wrong_path', 'same_path_wrong_digest'):
        with pytest.raises(EvidenceError, match='local evidence missing or changed'):
            session.record_deliveries(ledger, deliveries=deliveries)
        assert not finishes and not saved and not events
    else:
        boundary = read_evidence_operation() if case == 'active_reader' else nullcontext()
        with boundary:
            assert session.record_deliveries(ledger, deliveries=deliveries) == deliveries
        assert seen == [common] * (2 if case == 'active_reader' else 1)
        assert saved[0][0]['deliveries'] == deliveries and saved[0][1] == 'head'
        assert finishes == [(entry['comparison_id'], [entry['result_ref'], common]) for entry in deliveries]
        assert [kind for kind, _ in events] == ['research_delivery', 'evidence_available'] * 2
    assert body['deliveries'] == []
