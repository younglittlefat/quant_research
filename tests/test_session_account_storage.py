"""Factored historical task state must recover the same immutable accounts."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.core.experiment import canonical_hash, EvidenceError
from test_research_session import ArchiveFixture


def test_clock_metadata_read_keeps_revision_and_default_still_verifies_workloads(tmp_path, monkeypatch):
    body = case(tmp_path)
    body['timing_path'] = str(tmp_path/'original-timing.jsonl')
    state = {'lane': body['lane']}
    ledger = SimpleNamespace(workspace=tmp_path, store=ArchiveFixture(tmp_path/'archive'),
                             status=lambda: {'state': state})
    path = tmp_path/'session.json'
    revision = session._save(ledger, body, path)
    write_json(session._pointer(ledger, body['lane']), {'path': str(path)})
    original = session._workload_inventory
    calls = []

    def counted(spec, workspace):
        calls.append(spec['comparison_id'])
        return original(spec, workspace)

    monkeypatch.setattr(session, '_workload_inventory', counted)
    metadata, _, got_revision = session.load_session(ledger, materialize_accounts=False)
    assert got_revision == revision and not calls
    assert all(metadata[k] == body[k] for k in ('run_id', 'lane', 'started_at', 'timing_path'))
    with session.session_scope(ledger) as timer:
        assert timer.context['root_run_id'] == body['run_id']
    assert not calls
    expanded, _, got_revision = session.load_session(ledger)
    assert expanded == body and got_revision == revision and len(calls) == 1
    # A cheap clock read is not account validation: execution's default read
    # must still reject a changed immutable workload, on the same revision.
    (tmp_path/'workload.json').write_text('{}', encoding='utf-8')
    with pytest.raises(EvidenceError):
        session.load_session(ledger)
    assert session.load_session(ledger, materialize_accounts=False)[2] == revision


def case(root):
    native = {'candidate': {'identity': {'source': '原件', 'cash': 100000., 'weights': [0., .25, .75]}},
              'cost': {'identity': {'source': '原件', 'cash': 100000., 'cost': .002}}}
    base = {'base:candidate': {'identity': {'source': '每日Base', 'cash': 100000.}}}
    for row in [*native.values(), *base.values()]:
        row['account_id'] = canonical_hash(row['identity'])
    workload = root/'workload.json'
    write_json(workload, {'plan_id': 'frozen-plan', 'item_id': 'strategy-1',
                          'native_accounts': native, 'base_accounts': base})
    spec = {'kind': 'campaign', 'comparison_id': 'campaign:frozen-plan:strategy-1',
            'campaign_id': 'frozen-plan', 'item_id': 'strategy-1', 'candidate_id': 'same-definition',
            'accounts': {**native, **base}, 'workload_ref': session.reference(workload),
            'pairs': {'base:candidate': ['candidate', 'base:candidate']},
            'sessions': ['2020-01-02', '2020-01-03']}
    return {'lane': 'trend_following', 'run_id': 'storage-fixture', 'scope': 'historical_supplement',
            'status': 'active', 'started_at': '2026-10-07T05:00:00+00:00',
            'account_inventory_storage': session.ACCOUNT_STORAGE,
            'comparisons': [spec], 'history_ref': None,
            'deliveries': [{'comparison_id': spec['comparison_id'], 'status': 'completed'}]}


def test_storage_roundtrip_and_cas_revision_keep_exact_accounts_and_task(tmp_path):
    body = case(tmp_path)
    original = deepcopy(body)
    ledger = SimpleNamespace(workspace=tmp_path, store=ArchiveFixture(tmp_path/'archive'))
    path = tmp_path/'session.json'
    revision = session._save(ledger, body, path)
    stored, stored_revision = ledger.store.get('research_session', 'trend_following/storage-fixture')
    assert revision == stored_revision == canonical_hash(stored)
    assert body == original
    assert all(set(row) == {'account_id'} for row in stored['comparisons'][0]['accounts'].values())
    assert stored['comparisons'][0]['accounts_digest'] == canonical_hash(body['comparisons'][0]['accounts'])
    assert read_json(path) == {'record': stored, 'revision': revision}
    expanded, _, loaded_revision = session.load_session(ledger, path, state={'lane': 'trend_following'})
    assert expanded == original and loaded_revision == revision
    assert session._save(ledger, expanded, path, expected=revision) == revision
    assert session.stored_session_body(stored, tmp_path) == stored


@pytest.mark.parametrize('field,value', [('account_id', '0'*64), ('accounts_digest', '0'*64),
                                        ('item_id', 'another-item'), ('campaign_id', 'another-plan')])
def test_record_and_workload_binding_fail_closed(tmp_path, field, value):
    body = case(tmp_path)
    stored = session.stored_session_body(body, tmp_path)
    spec = stored['comparisons'][0]
    if field == 'account_id':
        spec['accounts']['candidate'][field] = value
    else:
        spec[field] = value
    with pytest.raises(EvidenceError, match='differs'):
        session.materialize_session_body(stored, tmp_path)


def test_changed_original_fails_before_overwriting_any_session(tmp_path):
    body = case(tmp_path)
    ledger = SimpleNamespace(workspace=tmp_path, store=ArchiveFixture(tmp_path/'archive'))
    path = tmp_path/'session.json'
    revision = session._save(ledger, body, path)
    before = path.read_bytes()
    workload = Path(body['comparisons'][0]['workload_ref']['path'])
    workload.write_text('{}', encoding='utf8')
    with pytest.raises(EvidenceError, match='evidence missing or changed'):
        session.load_session(ledger, path, state={'lane': 'trend_following'})
    with pytest.raises(EvidenceError, match='evidence missing or changed'):
        session._save(ledger, body, path, expected=revision)
    assert path.read_bytes() == before
    assert ledger.store.get('research_session', 'trend_following/storage-fixture')[1] == revision


def test_missing_original_recovers_exact_archive_and_offline_fails(tmp_path, monkeypatch):
    body = case(tmp_path)
    stored = session.stored_session_body(body, tmp_path)
    workload = Path(body['comparisons'][0]['workload_ref']['path'])
    store = ArchiveFixture(tmp_path/'archive')
    store.stage_object(workload)
    workload.unlink()
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    with pytest.raises(EvidenceError, match='offline evidence is missing'):
        session.materialize_session_body(stored, tmp_path)
    monkeypatch.delenv('QR_STORAGE_BACKEND')
    from quant_research.adapters import central
    monkeypatch.setattr(central, 'CentralStore', lambda: store)
    assert session.materialize_session_body(stored, tmp_path) == body


def test_no_implicit_migration_or_unsupported_policy(tmp_path):
    body = case(tmp_path)
    old = {k: v for k, v in body.items() if k != 'account_inventory_storage'}
    assert session.stored_session_body(old, tmp_path) is old
    assert session.materialize_session_body(old, tmp_path) is old
    for changed in ({**body, 'scope': 'research'}, {**body, 'account_inventory_storage': 'unknown'}):
        with pytest.raises(EvidenceError):
            session.stored_session_body(changed, tmp_path)
    factored = session.stored_session_body(body, tmp_path)
    del factored['account_inventory_storage']
    with pytest.raises(EvidenceError, match='lack a session storage policy'):
        session.materialize_session_body(factored, tmp_path)


def test_stale_account_identity_or_extra_role_cannot_be_silently_discarded(tmp_path):
    body = case(tmp_path)
    body['comparisons'][0]['accounts']['candidate']['identity']['cash'] = 50000.
    with pytest.raises(EvidenceError, match='accounts differ from frozen workload'):
        session.stored_session_body(body, tmp_path)
    body = case(tmp_path)
    body['comparisons'][0]['accounts']['unregistered'] = body['comparisons'][0]['accounts']['candidate']
    with pytest.raises(EvidenceError, match='accounts differ from frozen workload'):
        session.stored_session_body(body, tmp_path)


def test_explicit_migration_archives_and_keeps_original_task_clock(tmp_path):
    body = case(tmp_path)
    del body['account_inventory_storage']
    state = {'lane': body['lane'], 'lease': None, 'trials': {}}
    ledger = SimpleNamespace(workspace=tmp_path, store=ArchiveFixture(tmp_path/'archive'),
                             status=lambda: {'state': state})
    path = tmp_path/'session.json'
    original_revision = session._save(ledger, body, path)
    write_json(session._pointer(ledger, body['lane']), {'path': str(path)})
    evidence = tmp_path/'migration.json'
    write_json(evidence, {'scope': 'storage only; all original accounts and task clock preserved'})
    result = session.factor_account_inventories(ledger, evidence_ref=session.reference(evidence))
    assert result['before_revision'] == original_revision
    assert result['started_at'] == body['started_at'] and result['comparisons'] == 1
    restored, _, revision = session.load_session(ledger)
    assert restored == {**body, 'account_inventory_storage': session.ACCOUNT_STORAGE}
    assert result['after_revision'] == revision
    assert result['archive']['unique_objects'] == 2
    assert ledger.store.resolve(body['comparisons'][0]['workload_ref']['sha256']).is_file()
    again = session.factor_account_inventories(ledger, evidence_ref=session.reference(evidence))
    assert again['after_revision'] == again['before_revision'] == revision
    state['lease'] = {'owner': 'other'}
    with pytest.raises(EvidenceError, match='during lane execution'):
        session.factor_account_inventories(ledger, evidence_ref=session.reference(evidence))


@pytest.mark.parametrize('change', ['nested-id', 'digest'])
def test_factored_account_mutation_rejected_on_storage_cache_hit(tmp_path, change):
    body = case(tmp_path)
    original = deepcopy(body)

    @session._workload_operation
    def check_same_operation():
        stored = session.stored_session_body(body, tmp_path)
        broken = deepcopy(stored)
        spec = broken['comparisons'][0]
        if change == 'nested-id':
            spec['accounts']['candidate']['account_id'] = '0'*64
        else:
            spec['accounts_digest'] = '0'*64
        with pytest.raises(EvidenceError, match='stored session account inventory differs'):
            session.stored_session_body(broken, tmp_path)
        assert session.stored_session_body(stored, tmp_path) == stored
        assert session.materialize_session_body(stored, tmp_path) == original
        assert body == original

    check_same_operation()
    assert session._operation_workloads.get() is None
