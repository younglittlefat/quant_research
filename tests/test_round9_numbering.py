"""Task numbering boundaries; synthetic data, never strategy qualification."""
from copy import deepcopy

import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import session
from quant_research.core.experiment import EvidenceError
from quant_research.lanes.adapters import REGISTRY
from test_continuity import setup_case, trial, direction
from test_central_storage import mysql_store


def task_case(tmp_path):
    ledger, mandate, dates = setup_case(tmp_path)
    mandate['efficiency_policy'] = {'require_session': True}
    ledger.revise({'mandate': mandate, 'reason': 'Exercise production session policy in fixture',
                   'authorization_ref': session.reference(tmp_path/'prices.csv')})
    return ledger, dates


@pytest.mark.parametrize('lane', list(REGISTRY))
def test_all_lanes_reserve_once_and_preserve_history(tmp_path, lane):
    from quant_research.continuity.ledger import ResearchLedger
    old, mandate, _ = setup_case(tmp_path/'source')
    mandate['lane'] = lane
    ledger = ResearchLedger(tmp_path/'target.sqlite', workspace=tmp_path)
    ledger.create(mandate)
    before = ledger.status()['state']
    first = ledger.reserve_round('task:first')
    assert first == ledger.reserve_round('task:first')
    second = ledger.reserve_round('task:second')
    assert first['round_number'] == before['last_round']+1
    assert second['round_number'] == before['last_round']+2
    after = ledger.status()['state']
    for field in ('used', 'exposures', 'legacy_decisions', 'confirmations'):
        assert after[field] == before[field]


def test_five_trials_share_task_round_and_wrong_round_rolls_back(tmp_path, monkeypatch):
    ledger, dates = task_case(tmp_path)
    task = session.prepare_session(ledger, run_id='five', round_scope='Five fixture plans, no economic conclusion.')
    body, path, revision = session.load_session(ledger)
    body['validation_ref'] = body['history_ref']
    session._save(ledger, body, path, expected=revision)
    monkeypatch.setattr(session, 'validate_representative', lambda *a, **k: {})
    ledger.direction({**direction('D2'), 'classification': 'new', 'history_refs': [task['history_ref']]})
    ledger.decide({'mode': 'focused', 'direction_id': 'D2', 'reason': 'Numbering fixture', 'next_action': 'Plan'})
    for i in range(5):
        proposal = trial(ledger, dates, key='candidate'+str(i))
        proposal['direction_id'] = 'D2'
        proposal['candidate']['config']['fixture_identity'] = i
        proposal['selection_card'] = {'classification': 'new', 'history_refs': [task['history_ref']]}
        before = ledger.status()
        with pytest.raises(EvidenceError, match='round must inherit'):
            ledger.plan(proposal)  # The old last_round+1 per-candidate convention.
        assert ledger.status() == before
        proposal['experiment']['round_number'] = task['round_number']
        wrong = deepcopy(proposal); wrong['round_key'] = 'candidate-specific'
        with pytest.raises(EvidenceError, match='round key differs'):
            ledger.plan(wrong)
        ledger.plan(proposal)
        ledger.abandon({'trial_id': proposal['trial_id'], 'reason': 'Numbering fixture only', 'next_action': 'Next fixture plan'})
    state = ledger.status()['state']
    assert {t['round_key'] for t in state['trials'].values()} == {task['round_key']}
    assert {t['experiment']['round_number'] for t in state['trials'].values()} == {task['round_number']}
    assert session.prepare_session(ledger, resume=True)['round_number'] == task['round_number']
    assert ledger.handoff()['next_round'] == task['round_number']+1
    body, path, revision = session.load_session(ledger)
    body['status'] = 'completed'  # Fixture lifecycle setup, not closeout qualification.
    session._save(ledger, body, path, expected=revision)
    following = session.prepare_session(ledger, run_id='following')
    assert following['round_number'] == task['round_number']+1


def test_campaign_requires_all_items_to_use_reserved_round(tmp_path):
    ledger, dates = task_case(tmp_path)
    task = session.prepare_session(ledger, run_id='campaign', round_scope='Native numbering fixture')
    spec = trial(ledger, dates)['experiment']
    spec['round_number'] = task['round_number']
    plan = {'lane': task['lane'], 'round_number': task['round_number'], 'experiments': [spec]}
    path = tmp_path/'plan.json'; write_json(path, plan)
    session.register_campaign(ledger, plan_ref=session.reference(path))
    session.register_campaign(ledger, plan_ref=session.reference(path))
    assert len(session.load_session(ledger)[0]['campaigns']) == 1
    plan['experiments'].append({**spec, 'item_id': 'wrong', 'round_number': task['round_number']+1})
    wrong = tmp_path/'wrong.json'; write_json(wrong, plan)
    with pytest.raises(EvidenceError, match='campaign round must match'):
        session.register_campaign(ledger, plan_ref=session.reference(wrong))
    assert ledger.status()['state']['last_round'] == task['round_number']


def test_continue_recovers_allocation_save_failure_without_consuming_again(tmp_path, monkeypatch):
    ledger, _ = task_case(tmp_path)
    before = ledger.status()['state']['last_round']
    save = session._save
    def fail_after_allocation(ledger, body, path, **kwargs):
        if body.get('round_number') is not None:
            raise OSError('simulated session save failure')
        return save(ledger, body, path, **kwargs)
    monkeypatch.setattr(session, '_save', fail_after_allocation)
    with pytest.raises(OSError, match='save failure'):
        session.prepare_session(ledger, run_id='recover')
    assert ledger.status()['state']['last_round'] == before+1
    monkeypatch.setattr(session, '_save', save)
    restored = session.prepare_session(ledger, resume=True)
    assert restored['round_number'] == before+1
    assert ledger.status()['state']['last_round'] == before+1


def test_diagnostic_and_legacy_resume_do_not_allocate(tmp_path):
    ledger, _ = task_case(tmp_path)
    before = ledger.status()['state']['last_round']
    task = session.prepare_session(ledger, run_id='diagnostic', scope='historical_diagnostic')
    assert 'round_key' not in task
    body, path, revision = session.load_session(ledger)
    body['scope'] = 'research'  # Represents a pre-Round9 active task.
    session._save(ledger, body, path, expected=revision)
    resumed = session.prepare_session(ledger, resume=True)
    assert 'round_key' not in resumed and resumed['started_at'] == task['started_at']
    assert ledger.status()['state']['last_round'] == before


def test_pending_trial_cannot_be_hidden_by_new_task(tmp_path):
    ledger, _, dates = setup_case(tmp_path)
    ledger.plan(trial(ledger, dates))
    before = ledger.status()
    with pytest.raises(EvidenceError, match='resolve pending'):
        ledger.reserve_round('task:new')
    assert ledger.status() == before


def test_mysql_round_allocation_shared_between_workspaces(mysql_store, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    fixture, mandate, _ = setup_case(tmp_path/'source')
    a = MySQLResearchLedger('trend_following', workspace=fixture.workspace, store=mysql_store, fixture_id='round9')
    b = MySQLResearchLedger('trend_following', workspace=tmp_path/'elsewhere', store=mysql_store, fixture_id='round9')
    a.create(mandate)
    initial = a.status()['state']['last_round']
    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(lambda ledger: ledger.reserve_round('task:shared'), [a, b]))
    assert values[0] == values[1] == {'round_key': 'task:shared', 'round_number': initial+1}
    assert b.reserve_round('task:next')['round_number'] == initial+2
