from copy import deepcopy
import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import write_json, file_hash
from quant_research.continuity.contracts import BudgetExhausted
from quant_research.continuity.workflow import classify, counts, persistent_value, validate_selection
from quant_research.core.experiment import EvidenceError
from test_continuity import setup_case, trial, reflection


def test_unlimited_revision_preserves_usage_and_records_new_consumption(tmp_path):
    from test_continuity import direction
    from quant_research.continuity.contracts import validate_mandate
    ledger, mandate, dates = setup_case(tmp_path)
    # Represent a lane that has already exhausted all five resource limits.
    ledger._change('fixture_usage', {}, lambda s: s['used'].update(mandate['budget']))
    before = ledger.status()['state']
    mandate['budget'] = dict.fromkeys(mandate['budget'])
    authorization = tmp_path/'authorization.json'; write_json(authorization, {'fixture': 'remove resource caps'})
    ledger.revise({'mandate': mandate, 'reason': 'explicit resource cap removal',
                   'authorization_ref': {'path': str(authorization), 'sha256': file_hash(authorization)}})
    assert ledger.status()['state']['used'] == before['used']
    assert ledger.mandate(ledger.status()['state'])['statistics'] == ledger.mandate(before)['statistics']
    ledger.direction(direction('D2'))
    ledger.decide({'mode': 'focused', 'direction_id': 'D2', 'reason': 'fixture', 'next_action': 'plan'})
    p = trial(ledger, dates, kind='diagnostic'); p.update(direction_id='D2', diagnostic_question='usage accounting')
    ledger.plan(p); token = ledger.claim('T1', owner='test')['token']
    ledger.finish(token, outcome={'finding': {}, 'evidence_refs': p['data_refs']},
                  usage={'seconds': 1001, 'data_calls': 11, 'storage_bytes': 100000001}, reflection=reflection())
    after = ledger.status()['state']
    assert all(after['used'][k] > before['used'][k] for k in before['used'])
    assert after['mode'] == 'focused'
    assert ledger.handoff(compact=True)['budget_remaining'] == mandate['budget']
    invalid = deepcopy(mandate); del invalid['budget']['seconds']
    with pytest.raises(EvidenceError, match='missing budget'): validate_mandate(invalid, tmp_path)


def test_allocations_and_retries_preserve_total_and_legacy(tmp_path):
    ledger, mandate, dates = setup_case(tmp_path)
    mandate['plan_allocation'] = {'engineering': 1, 'research': 19}
    authorization = tmp_path/'authorization.json'; write_json(authorization, {'fixture': 'allocate existing total'})
    ledger.revise({'mandate': mandate, 'reason': 'fixture allocation',
                   'authorization_ref': {'path': str(authorization), 'sha256': file_hash(authorization)}})
    from test_continuity import direction
    ledger.direction(direction('D2'))
    ledger.decide({'mode': 'focused', 'direction_id': 'D2', 'reason': 'fixture', 'next_action': 'plan'})
    p = trial(ledger, dates, kind='diagnostic'); p.update(direction_id='D2', diagnostic_question='source check')
    ledger.plan(p); first = ledger.claim('T1', owner='test')
    ledger.fail(first['token'], kind='transient', reason='timeout')
    ledger.claim('T1', owner='test')
    assert ledger.status()['state']['used']['trials'] == 1
    assert ledger.status()['state']['used']['attempts'] == 2
    token = ledger.status()['state']['lease']['token']
    ledger.finish(token, outcome={'finding': {}, 'evidence_refs': p['data_refs']},
                  usage={'seconds': 1, 'data_calls': 0, 'storage_bytes': 0}, reflection=reflection())
    with pytest.raises(BudgetExhausted, match='engineering plans'): ledger.plan({**p, 'trial_id': 'T2'})
    state = ledger.status()['state']; old = deepcopy(state); old['trials']['T1'].pop('stage')
    assert counts(old)['plan_classes']['legacy_unclassified'] == 1
    assert old['used'] == state['used']


def test_mislabeled_research_and_missing_selection_are_rejected(tmp_path):
    ledger, mandate, dates = setup_case(tmp_path)
    p = trial(ledger, dates); p.update(kind='diagnostic', stage='source_check')
    with pytest.raises(EvidenceError, match='engineering allocation'): ledger.plan(p)
    with pytest.raises(EvidenceError, match='missing field'): validate_selection({}, tmp_path)
    mandate['purpose'] = 'research'
    with pytest.raises(EvidenceError, match='missing field'): classify({'kind': 'diagnostic'}, mandate)


def test_missing_reflection_and_identity_fail_before_new_plan(tmp_path, monkeypatch):
    ledger, _, dates = setup_case(tmp_path)
    p = trial(ledger, dates); ledger.plan(p); token = ledger.claim('T1', owner='test')['token']
    ledger.fail(token, kind='implementation', reason='serialization')
    ledger.decide({'mode': 'focused', 'direction_id': 'D1', 'reason': 'repair', 'next_action': 'plan'})
    with pytest.raises(EvidenceError, match='reflection'): ledger.plan(trial(ledger, dates, key='T2'))
    ledger.reflect(reflection())
    head = ledger.status()['sha256']
    monkeypatch.setattr('quant_research.continuity.ledger.runtime_identity', lambda: {'changed': 'x'})
    with pytest.raises(EvidenceError, match='runtime changed'): ledger.plan(trial(ledger, dates, key='T2'))
    assert ledger.status()['sha256'] == head


def test_timestamp_persistence_and_compact_handoff_are_read_only(tmp_path):
    ledger, _, dates = setup_case(tmp_path)
    p = trial(ledger, dates, kind='diagnostic'); p['diagnostic_question'] = 'timestamp receipt'
    ledger.plan(p); token = ledger.claim('T1', owner='test')['token']
    ledger.finish(token, outcome={'finding': {'at': pd.Timestamp('2026-01-01')}, 'evidence_refs': p['data_refs']},
                  usage={'seconds': 1, 'data_calls': 0, 'storage_bytes': 0}, reflection=reflection())
    before = ledger.status()['sha256']; compact = ledger.handoff(compact=True)
    assert compact['ledger_sha256'] == before == ledger.status()['sha256']
    assert compact['work_counts']['execution_completed'] == 1
    assert compact['work_counts']['development_parents'] == 0
    assert 'directions' not in compact
    for bad in [float('nan'), np.float32('nan'), np.array([np.inf]), {'bad': {1, 2}}]:
        with pytest.raises(EvidenceError): persistent_value(bad)


def test_legacy_annotation_preserves_plans_budget_and_no_false_upgrade(tmp_path):
    ledger,_,dates=setup_case(tmp_path)
    p=trial(ledger,dates,kind='diagnostic');p['diagnostic_question']='legacy fixture'
    ledger.plan(p);token=ledger.claim('T1',owner='test')['token']
    ledger.finish(token,outcome={'finding':{},'evidence_refs':p['data_refs']},usage={'seconds':1,'data_calls':0,'storage_bytes':1},reflection=reflection())
    ledger._change('simulate_legacy_schema',{},lambda s:s['trials']['T1'].pop('stage'))
    old=ledger.status()['state']
    row={'trial_id':'T1','plan_hash':old['trials']['T1']['plan_hash'],'stage':'development','parent_mechanism':'fixture-parent'}
    payload={'reason':'verified legacy classification','evidence_refs':p['data_refs'],'trials':[row]}
    with pytest.raises(EvidenceError,match='full evaluation'):
        ledger.annotate_work({**payload,'trials':[{**row,'stage':'candidate_evaluation'}]})
    ledger.annotate_work(payload);new=ledger.status()['state']
    assert old['trials']==new['trials'] and old['used']==new['used'] and old['exposures']==new['exposures']
    assert ledger.handoff(compact=True)['work_counts']['development_parents']==1
