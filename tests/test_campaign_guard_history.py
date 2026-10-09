"""A shared task check must not skip later items or survive a new guard call."""
from types import SimpleNamespace
import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import session, central_ledger
from quant_research.adapters import admission
from quant_research.core.experiment import EvidenceError
from test_continuity import setup_case


def guard_case(tmp_path, monkeypatch):
    ledger, _, _ = setup_case(tmp_path)
    session.prepare_session(ledger, run_id='guard-fixture', round_scope='Two fixture items.')
    state = ledger.status()['state']
    state['versions'][state['active_version']]['mandate']['efficiency_policy'] = {'require_session': True}
    body, path, revision = session.load_session(ledger, state=state)
    body['validation_ref'] = body['history_ref']
    session._save(ledger, body, path, expected=revision)
    monkeypatch.setattr(ledger, 'status', lambda: {'state': state})
    monkeypatch.setattr(ledger, '_preflight', lambda value: None)
    monkeypatch.setattr(central_ledger, 'MySQLResearchLedger', lambda *a, **kw: ledger)
    # Representative account mechanics have their own fixtures; retain both
    # common and adapter-specific calls while exercising this guard's real task
    # reads, history hashes, classification, reopening and per-item readiness.
    validated = []
    monkeypatch.setattr(session, 'validate_representative', lambda *a, **kw: validated.append(kw.get('adapter')))
    assessed = []
    def assess(card, **kwargs):
        assessed.append(card)
        return {'decision': 'proceed_historical' if card.get('ready', True) else 'blocked'}
    monkeypatch.setattr(admission, 'assess_feasibility', assess)
    monkeypatch.setattr(session, 'timing_context', lambda: {'root_run_id': body['run_id']})
    history = tmp_path/'item-history.json';write_json(history, {'prior': 'original fixture'})
    cards = {name: {'classification': 'new', 'history_refs': [session.reference(history)]} for name in ['one', 'two']}
    adapter = SimpleNamespace(lane=state['lane'], specs=[SimpleNamespace(item_id=name) for name in cards])
    original = session.load_session;loads = []
    def load(*args, **kwargs):
        loads.append(kwargs)
        return original(*args, **kwargs)
    monkeypatch.setattr(session, 'load_session', load)
    return ledger, state, body, path, history, cards, adapter, loads, validated, assessed


def test_all_items_keep_history_and_readiness_with_one_full_task_read(tmp_path, monkeypatch):
    ledger, state, body, path, history, cards, adapter, loads, validated, assessed = guard_case(tmp_path, monkeypatch)
    assert session.guard_campaign(adapter, cards) == body
    assert len(loads) == 1 and all(c.get('materialize_accounts', True) for c in loads)
    assert assessed == list(cards.values()) and validated == [None, adapter]


@pytest.mark.parametrize('damage,match', [
    ('classification', 'classification'), ('missing_history', 'history evidence'),
    ('changed_history', 'evidence missing or changed'), ('reopening', 'existing parent'),
    ('readiness', 'inputs not ready'),
])
def test_later_item_cannot_bypass_its_own_evidence(tmp_path, monkeypatch, damage, match):
    _, _, _, _, _, cards, adapter, loads, _, _ = guard_case(tmp_path, monkeypatch)
    late = cards['two']
    if damage == 'classification': late['classification'] = 'unregistered'
    elif damage == 'missing_history': late.pop('history_refs')
    elif damage == 'changed_history': late['history_refs'] = [{**late['history_refs'][0], 'sha256': '0'*64}]
    elif damage == 'reopening': late['classification'] = 'reopening'
    else: late['ready'] = False
    with pytest.raises(EvidenceError, match=match): session.guard_campaign(adapter, cards)
    assert len(loads) == 1


@pytest.mark.parametrize('damage,match', [('status', 'active research task'), ('history', 'evidence missing or changed'), ('representative', 'representative delivery validation')])
def test_next_guard_reloads_and_checks_current_task(tmp_path, monkeypatch, damage, match):
    ledger, state, body, path, _, cards, adapter, loads, _, _ = guard_case(tmp_path, monkeypatch)
    session.guard_campaign(adapter, cards)
    if damage == 'history':
        from pathlib import Path
        Path(body['history_ref']['path']).write_text('{}', encoding='utf8')
    else:
        current, _, revision = session.load_session(ledger, state=state)
        if damage == 'status': current['status'] = 'completed'
        else: current['validation_ref'] = None
        session._save(ledger, current, path, expected=revision)
    loads.clear()
    with pytest.raises(EvidenceError, match=match): session.guard_campaign(adapter, cards)
    assert len(loads) == 1
