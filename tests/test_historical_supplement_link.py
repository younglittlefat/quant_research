"""A distinct authorized supplement must not erase an unfinished research round."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from quant_research.adapters.storage import read_json
from quant_research.continuity import session
from quant_research.core.experiment import EvidenceError
from test_continuity import setup_case
from test_period_coverage import revise_with_period_policy
from test_research_session import ArchiveFixture


def linked_case(tmp_path):
    ledger, mandate, _ = setup_case(tmp_path)
    old = session.prepare_session(ledger, run_id='unfinished-research', round_scope='Five original candidates')
    revise_with_period_policy(ledger, mandate, tmp_path)
    authorization = tmp_path/'historical-authorization.md'
    authorization.write_text('New, distinct goal: extend all historical periods; keep the original round and clock.', encoding='utf-8')
    kwargs = dict(run_id='all-history', scope='historical_supplement',
        goal='All historical strategies and periods', round_scope='Complete historical coverage and all real reviews',
        linked_active_run_id=old['run_id'], authorization_ref=session.reference(authorization))
    return ledger, old, kwargs


def test_explicit_link_preserves_old_contract_clock_and_local_record(tmp_path):
    ledger, old, kwargs = linked_case(tmp_path)
    original_path = session._pointer(ledger, old['lane'])
    old_session = read_json(original_path)['path']
    original_bytes = open(old_session, 'rb').read()
    original_rounds = deepcopy(ledger.status()['state']['rounds'])
    with pytest.raises(EvidenceError, match='unfinished task'):
        session.prepare_session(ledger, run_id='implicit-supplement', scope='historical_supplement')
    assert not (tmp_path/'artifacts/research-sessions/implicit-supplement').exists()
    child = session.prepare_session(ledger, **kwargs)
    assert child['completion_contract']['minimum_candidates'] == 0 and 'round_key' not in child
    assert ledger.status()['state']['rounds'] == original_rounds
    assert open(old_session, 'rb').read() == original_bytes
    frozen = read_json(child['linked_active_research']['session_ref']['path'])
    assert frozen['record']['run_id'] == old['run_id'] and frozen['record']['status'] == 'active'
    assert frozen['record']['started_at'] == old['started_at']
    assert frozen['record']['completion_contract']['minimum_candidates'] == 5
    assert frozen['record']['round_scope'] == old['round_scope']
    assert session.load_session(ledger)[0]['run_id'] == child['run_id']
    assert session.load_session(ledger, old_session)[0]['run_id'] == old['run_id']


@pytest.mark.parametrize('change', [
    {'scope': 'research'}, {'resume': True}, {'authorization_ref': None},
    {'linked_active_run_id': 'different-task'}, {'goal': None}, {'round_scope': None},
    {'run_id': 'unfinished-research'},
])
def test_link_rejects_wrong_scope_identity_or_missing_authorization_before_new_clock(tmp_path, change):
    ledger, old, kwargs = linked_case(tmp_path)
    before = session.load_session(ledger)[0]
    with pytest.raises(EvidenceError):
        session.prepare_session(ledger, **{**kwargs, **change})
    assert session.load_session(ledger)[0] == before
    assert not (tmp_path/'artifacts/research-sessions/all-history').exists()


@pytest.mark.parametrize('status', ['planned', 'retryable', 'running'])
def test_pending_trial_cannot_be_bypassed_by_a_link(tmp_path, status):
    ledger, _, kwargs = linked_case(tmp_path)
    state = ledger.status()['state']
    state['trials']['pending'] = {'status': status}
    ledger.status = lambda: {'state': state}
    with pytest.raises(EvidenceError, match='pending trials'):
        session.prepare_session(ledger, **kwargs)
    assert not (tmp_path/'artifacts/research-sessions/all-history').exists()


def test_link_from_another_workspace_archives_exact_central_predecessor(tmp_path):
    ledger, mandate, _ = setup_case(tmp_path/'original')
    ledger.store = ArchiveFixture(tmp_path/'archive')
    old = session.prepare_session(ledger, run_id='old-owner', round_scope='Five original candidates')
    central_before = deepcopy(ledger.store.get('research_session', old['lane']+'/'+old['run_id']))
    revise_with_period_policy(ledger, mandate, tmp_path)
    auth = tmp_path/'authorization.md'
    auth.write_text('Historical period goal, old task and clock preserved.', encoding='utf-8')
    moved = tmp_path/'existing-workspace'
    moved.mkdir()
    new_ledger = SimpleNamespace(workspace=moved, store=ledger.store,
        status=ledger.status, mandate=ledger.mandate)
    child = session.prepare_session(new_ledger, run_id='history', scope='historical_supplement',
        goal='All old periods', round_scope='All historical definitions',
        linked_active_run_id=old['run_id'], authorization_ref=session.reference(auth))
    assert ledger.store.get('research_session', old['lane']+'/'+old['run_id']) == central_before
    link = child['linked_active_research']
    assert ledger.store.resolve(link['authorization_ref']['sha256']).read_bytes() == auth.read_bytes()
    snapshot = read_json(ledger.store.resolve(link['session_ref']['sha256']))
    assert snapshot == {'record':central_before[0], 'revision':central_before[1]}
    resumed = session.prepare_session(new_ledger, run_id='history', resume=True)
    assert resumed['started_at'] == child['started_at'] and resumed['linked_active_research'] == link
