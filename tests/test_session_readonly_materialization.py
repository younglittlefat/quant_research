"""Fresh authority, immutable-workload faults and API boundaries for read reuse."""
from copy import deepcopy
from contextlib import nullcontext

import pytest

from quant_research.continuity import session
from quant_research.core.experiment import EvidenceError
from test_session_workload_operation import task, deliver
from test_continuity import setup_case


def count_expansions(monkeypatch):
    calls = []
    original = session._materialize_session_body_uncached

    def expand(body, workspace):
        calls.append(deepcopy(body))
        return original(body, workspace)

    monkeypatch.setattr(session, '_materialize_session_body_uncached', expand)
    return calls


def test_read_scope_reuses_expansion_but_reads_authority_and_copies_returns(task, monkeypatch):
    calls = count_expansions(monkeypatch)
    with session.readonly_session_reads():
        first, _, _ = session.load_session(task.ledger)
        second, _, _ = session.load_session(task.ledger)
        assert first == second and first is not second
        first['comparisons'][0]['accounts']['candidate']['identity']['weights'][0] = 99
        third, _, _ = session.load_session(task.ledger)
        assert third == second
        assert len(calls) == 1 and task.counts['get'] == 3
    assert session._operation_materializations.get() is None
    session.load_session(task.ledger)
    assert len(calls) == 2


def test_changed_immutable_workload_stops_even_on_materialization_hit(task):
    with session.readonly_session_reads():
        session.load_session(task.ledger)
        task.workload.write_text('{}', encoding='utf-8')
        with pytest.raises(EvidenceError, match='immutable workload changed'):
            session.load_session(task.ledger)
    assert session._operation_materializations.get() is None
    assert session._operation_workloads.get() is None
    assert not task.counts['cas']


def test_api_reads_fresh_and_invalidates_inherited_read_scope(task, monkeypatch):
    calls = count_expansions(monkeypatch)
    with session.readonly_session_reads():
        before, _, _ = session.load_session(task.ledger)
        parent = session._operation_materializations.get()
        deliver(task, 'fresh-api')
        after, _, _ = session.load_session(task.ledger)
        assert parent['closed'] and not parent['values']
        assert len(after['deliveries']) == len(before['deliveries']) + 1
        assert len(calls) >= 3
    assert len(task.counts['cas']) == 1
    assert session._operation_materializations.get() is None


def test_concurrent_central_revision_is_not_replaced_by_cached_body(task, monkeypatch):
    calls = count_expansions(monkeypatch)
    with session.readonly_session_reads():
        first, _, old_revision = session.load_session(task.ledger)
        compact, current = task.original_get('research_session', 'trend_following/storage-fixture')
        compact = deepcopy(compact)
        compact['deliveries'].append({'item_id': 'concurrent-change', 'status': 'blocked'})
        task.original_put('research_session', 'trend_following/storage-fixture', compact, expected=current)
        second, _, new_revision = session.load_session(task.ledger)
        assert new_revision != old_revision
        assert len(second['deliveries']) == len(first['deliveries']) + 1
        assert len(calls) == 2


def test_nested_scope_and_exception_do_not_extend_certificate_lifetime(task, monkeypatch):
    calls = count_expansions(monkeypatch)
    with pytest.raises(RuntimeError, match='read interrupted'):
        with session.readonly_session_reads():
            session.load_session(task.ledger)
            with session.readonly_session_reads():
                session.load_session(task.ledger)
            assert len(calls) == 1
            raise RuntimeError('read interrupted')
    assert session._operation_materializations.get() is None
    assert session._operation_workloads.get() is None
    with session.readonly_session_reads():
        session.load_session(task.ledger)
    assert len(calls) == 2


@pytest.mark.parametrize('materialize', [True, False])
def test_compact_gate_checks_keep_hour_and_representative_stops(tmp_path, materialize):
    ledger, _, _ = setup_case(tmp_path)
    prepared = session.prepare_session(ledger, run_id='metadata-gates',
        round_scope='Verify the unchanged hour and representative predicates.')
    state = ledger.status()['state']
    state['versions'][state['active_version']]['mandate']['efficiency_policy'] = {'require_session': True}
    ids = ['one', 'two', 'three']
    state['trials'] = {name: {'trial_id': name, 'stage': 'source_check', 'status': 'completed',
                            'planned_at': prepared['started_at']} for name in ids}
    with session.readonly_session_reads() if not materialize else nullcontext():
        with pytest.raises(EvidenceError, match='recorded review'):
            session.require_session(ledger, state, materialize_accounts=materialize)
        with pytest.raises(EvidenceError, match='representative'):
            session.require_session(ledger, state, batch=True, publication=True,
                                    materialize_accounts=materialize)


def test_compact_mode_cannot_be_selected_for_execution_or_outside_read_scope(tmp_path):
    ledger, _, _ = setup_case(tmp_path)
    session.prepare_session(ledger, run_id='bounded-metadata', round_scope='Readonly metadata checks only.')
    state = ledger.status()['state']
    state['versions'][state['active_version']]['mandate']['efficiency_policy'] = {'require_session': True}
    with pytest.raises(EvidenceError, match='readonly publication boundary'):
        session.require_session(ledger, state, materialize_accounts=False)
    with session.readonly_session_reads():
        with pytest.raises(EvidenceError, match='readonly publication boundary'):
            session.require_session(ledger, state, batch=True, materialize_accounts=False)
        with pytest.raises(EvidenceError, match='readonly publication boundary'):
            session.require_session(ledger, state, payload={}, materialize_accounts=False)
