from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.storage import file_hash
from quant_research.continuity.workflow import validate_historical_validation, classify
from quant_research.core.experiment import EvidenceError


def case():
    path = Path(__file__)
    reference = {'path': str(path), 'sha256': file_hash(path)}
    mandate = {k: {'frozen': k} for k in ['benchmarks','criteria','statistics','constraints','execution','qualification']}
    parent = {'trial_id': 'P', 'status': 'completed', 'kind': 'replay', 'version': 0,
        'evaluation_ref': reference, 'plan_hash': 'parent-hash',
        'window': {'start': '2020-01-02', 'end': '2025-12-31'},
        'candidate': {'frozen': 'candidate'}, 'controls': {'same': 'controls'},
        'experiment': {'frozen': 'formula'}, 'data_refs': [reference]}
    state = {'trials': {'P': parent}, 'versions': [{'mandate': deepcopy(mandate)}]}
    payload = {k: deepcopy(parent[k]) for k in ['candidate','controls','experiment','data_refs']}
    payload.update(kind='diagnostic', stage='historical_validation', validation_of='P',
        parent_plan_hash='parent-hash', validation_contract_ref=reference,
        diagnostic_code_ref=reference, diagnostic_question='independent initial balances?',
        validation_windows=[{'start': '2021-01-01','end': '2021-12-31'}])
    return payload, state, mandate


def test_historical_validation_keeps_parent_rules_and_is_diagnostic():
    p,s,m = case()
    assert validate_historical_validation(p,s,m,'.') == s['trials']['P']
    assert classify(p,{'purpose':'research'})['stage'] == 'historical_validation'
    assert validate_historical_validation({'stage':'development'},s,m,'.') is None


@pytest.mark.parametrize('field',['candidate','controls','experiment'])
def test_validation_cannot_retune_parent(field):
    p,s,m=case();p[field]={'changed':True}
    with pytest.raises(EvidenceError,match='changed parent'):
        validate_historical_validation(p,s,m,'.')


@pytest.mark.parametrize('field',['benchmarks','criteria','statistics','execution','constraints','qualification'])
def test_validation_cannot_change_comparison(field):
    p,s,m=case();m[field]={'changed':True}
    with pytest.raises(EvidenceError,match='changed comparison'):
        validate_historical_validation(p,s,m,'.')


@pytest.mark.parametrize('value',[
    {'start':'2019-01-01','end':'2021-01-01'},
    {'start':'2025-01-01','end':'2026-01-01'},
    {'start':'2020-01-02','end':'2025-12-31'},
    {'start':'2021-01-01','end':'2021-01-01'}])
def test_validation_cannot_reuse_whole_parent_or_extend_sample(value):
    p,s,m=case();p['validation_windows']=[value]
    with pytest.raises(EvidenceError,match='proper historical subwindow'):
        validate_historical_validation(p,s,m,'.')


def test_duplicate_validation_and_unfinished_parent_fail():
    p,s,m=case();s['trials']['V']={**p,'trial_id':'V','outcome':{'status':'diagnostic'}}
    with pytest.raises(EvidenceError,match='already registered'):
        validate_historical_validation(p,s,m,'.')
    s['trials'].pop('V');s['trials']['P']['status']='blocked'
    with pytest.raises(EvidenceError,match='completed fixed parent'):
        validate_historical_validation(p,s,m,'.')


def test_ledger_validation_keeps_round_and_cannot_recount_or_promote(tmp_path):
    from test_continuity import setup_case, trial, replay_local, reflection
    from quant_research.continuity.workflow import counts
    ledger, _, dates = setup_case(tmp_path)
    original = trial(ledger, dates)
    replay_local(ledger, original)
    before = ledger.status()['state']
    p = deepcopy(original)
    p.update(trial_id='V', kind='diagnostic', stage='historical_validation', validation_of='T1',
        parent_plan_hash=before['trials']['T1']['plan_hash'],
        validation_contract_ref=original['data_refs'][0], diagnostic_code_ref=original['data_refs'][0],
        diagnostic_question='fixed historical subwindows',
        validation_windows=[{'start':'2024-02-01','end':'2024-03-01'}])
    ledger.plan(p)
    state = ledger.status()['state']
    assert state['last_round'] == before['last_round']
    assert state['used']['trials'] == before['used']['trials']+1
    assert state['confirmations'] == before['confirmations']
    token=ledger.claim('V',owner='fixture')['token']
    ledger.finish(token,outcome={'finding':{'status':'inconclusive'},'evidence_refs':p['data_refs']},
        usage={'seconds':1,'data_calls':0,'storage_bytes':1},reflection=reflection('V'))
    assert counts(ledger.status()['state'])['full_evaluations'] == 1
    assert ledger.handoff()['mode'] == 'focused'
    with pytest.raises(EvidenceError,match='already registered'):
        ledger.plan({**p,'trial_id':'V2'})
