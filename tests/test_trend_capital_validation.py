from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.storage import file_hash
from quant_research.continuity.workflow import validate_historical_validation,classify
from quant_research.core.experiment import EvidenceError


def case(monkeypatch):
    from quant_research.continuity import workflow
    path=Path(__file__)
    reference={'path':str(path),'sha256':file_hash(path)}
    other=path.with_name('test_historical_validation.py')
    gate_ref={'path':str(other),'sha256':file_hash(other)}
    provider={'entrypoint':reference,'function':'prepare','config':{'symbols':['A'],'arm':'trend','admission_ref':reference},'dependencies':[]}
    old={'criteria':{'effect':.01},'statistics':{'alpha':.05},
        'execution':{'initial_cash':10000.,'delay_sessions':1,'initial_positions':{}},
        'constraints':{'assets':['A'],'max_gross':1.,'capital_excluded_assets':['B'],'universe_policy':'old'},
        'benchmarks':{'deployed':deepcopy(provider)},'qualification':{'entrypoint':reference,'function':'qualify','config':{}},
        'data_admission_ref':reference}
    parent={'trial_id':'P','status':'completed','kind':'replay','version':0,'plan_hash':'parent-hash','evaluation_ref':reference,
        'window':{'start':'2020-01-02','end':'2025-12-31'},'candidate':deepcopy(provider),
        'controls':{'no_trend':deepcopy(provider)},'experiment':{'frozen':'formula'},'data_refs':[reference]}
    state={'trials':{'P':parent},'versions':[{'mandate':deepcopy(old)}]}
    new=deepcopy(old);new['execution']['initial_cash']=100000.
    new['constraints'].update(capital_excluded_assets=[],universe_policy='capital changed; unchanged comparison assets')
    new['data_admission_ref']=gate_ref
    p={k:deepcopy(parent[k]) for k in ['candidate','controls','experiment','data_refs']}
    p.update(kind='diagnostic',stage='capital_validation',validation_of='P',parent_plan_hash='parent-hash',
        validation_windows=[{'start':'2021-01-01','end':'2021-12-31'}],validation_contract_ref=reference,
        diagnostic_code_ref=reference,diagnostic_question='capital sensitivity',capital_change_ref=reference)
    change={'parent_trial':'P','previous_initial_cash':10000.,'initial_cash':100000.,'authorization_ref':reference,'account_admission_ref':gate_ref}
    admission={'status':'passed','initial_cash':100000.,'capital_only_change':True,'parent_execution_admission_ref':reference}
    monkeypatch.setattr(workflow,'read_json',lambda path: change if Path(path).name==Path(__file__).name else admission)
    return p,state,new,change,admission


def test_capital_validation_changes_cash_but_keeps_formula_and_stage(monkeypatch):
    p,s,m,_,_=case(monkeypatch)
    assert validate_historical_validation(p,s,m,'.')==s['trials']['P']
    assert classify(p,{'purpose':'research'})['stage']=='capital_validation'


@pytest.mark.parametrize('change',[
    'formula','signal','controls','assets','risk','fees','criteria','statistics','unadmitted','source','capital'])
def test_capital_scenario_rejects_unrelated_or_unadmitted_changes(monkeypatch,change):
    p,s,m,c,a=case(monkeypatch)
    if change=='formula':p['experiment']={'different':'formula'}
    elif change=='signal':p['candidate']['entrypoint']={'path':'different','sha256':'new'}
    elif change=='controls':p['controls']['no_trend']['config']['arm']='reverse'
    elif change=='assets':m['constraints']['assets'].append('B')
    elif change=='risk':m['constraints']['max_gross']=2.
    elif change=='fees':m['execution']['delay_sessions']=0
    elif change=='criteria':m['criteria']['effect']=0.
    elif change=='statistics':m['statistics']['alpha']=.2
    elif change=='unadmitted':a['status']='pending'
    elif change=='source':a['parent_execution_admission_ref']={}
    elif change=='capital':m['execution']['initial_cash']=200000.
    with pytest.raises(EvidenceError):validate_historical_validation(p,s,m,'.')


def test_only_same_capital_scenario_is_a_duplicate(monkeypatch):
    p,s,m,_,_=case(monkeypatch)
    s['trials']['OLD']={**deepcopy(p),'version':0,'stage':'historical_validation','outcome':{'status':'diagnostic'}}
    assert validate_historical_validation(p,s,m,'.')==s['trials']['P']
    s['versions'].append({'mandate':deepcopy(m)})
    s['trials']['NEW']={**deepcopy(p),'version':1,'outcome':{'status':'diagnostic'}}
    with pytest.raises(EvidenceError,match='already registered'):
        validate_historical_validation(p,s,m,'.')
