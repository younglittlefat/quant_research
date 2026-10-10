"""A no-trigger historical period is observable, while its old gate remains unmet."""
from copy import deepcopy
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import session
from quant_research.continuity.implementation import prepare_check, inspect_participation
from quant_research.continuity.delivery import candidate_identity, SUPPLEMENT_COMPLETION_CONTRACT, validate_implementation_inventory
from quant_research.continuity.period_coverage import POLICY, supplement_admission
from quant_research.core.experiment import EvidenceError
import quant_research.runner as runner
from test_campaign_delivery import campaign_case, review_all
from test_period_coverage import fixture_plan


def case(version=2):
    days=pd.bdate_range('2024-01-02',periods=8)
    targets=pd.DataFrame({'A':.5,'B':0.},index=days)
    declaration={'signal_start':str(days[0].date()),'required_instruments':['A','B']}
    if version==2:declaration.update(version=2,participation={'A':'new_trade','B':'holding'})
    details={'decisions':days,'receipt':pd.DataFrame({'formation_date':days}),'implementation':declaration}
    admission={'schema':'archived_definition_supplement_v1','status':'descriptive_supplement_only',
        'deployment_allowed':False,'definitions':{'OLD':'original'},
        'period_plan_ref':{'path':'plan','sha256':'a'*64},'historical_inventory_ref':{'path':'inventory','sha256':'b'*64}}
    args=(SimpleNamespace(lane='adaptive_etf_rotation'),targets,details,days,
          {'assets':['A','B'],'max_gross':1.,'holding_sessions':[1,20]})
    tables={'daily_equity':pd.DataFrame({'trade_date':days}),
        'holdings':pd.DataFrame({'trade_date':days[1:],'ts_code':'A','shares':100}),
        'trade_ledger':pd.DataFrame({'trade_date':[days[1]],'formation_date':[days[0]],'ts_code':['A'],'fill_quantity':[100]})}
    return args,admission,tables


@pytest.mark.parametrize('version',[1,2])
def test_absence_keeps_original_declaration_and_gate_but_records_valid_zero_target(version):
    args,admission,tables=case(version);before=deepcopy(args[2])
    with pytest.raises(EvidenceError,match='no positive'):prepare_check(*args)
    check=prepare_check(*args,historical_admission=admission)
    assert check['declaration']==before['implementation']==args[2]['implementation']
    assert check['historical_absence']['required_instruments']==['B']
    result=inspect_participation(tables,check,1)
    assert result['status']=='passed'
    assert result['required_instruments']['B']['original_requirement_passed'] is False
    assert result['required_instruments']['B']['observation']=='no_positive_target_in_this_period'
    # A is still a mandatory real execution, even though B has no signal.
    empty=deepcopy(tables);empty['trade_ledger']=empty['trade_ledger'].iloc[:0]
    assert inspect_participation(empty,check,1)['status']=='failed'
    # Unexpected buys in an absent leg cannot hide behind target-aligned filtering.
    bad=deepcopy(tables);bad['trade_ledger']=pd.concat([bad['trade_ledger'],
        pd.DataFrame({'trade_date':[args[3][2]],'formation_date':[args[3][1]],'ts_code':['B'],'fill_quantity':[100]})])
    assert inspect_participation(bad,check,1)['status']=='failed'


@pytest.mark.parametrize('change',['admission','deployment','negative','asset','cadence','empty','missing_column'])
def test_no_trigger_observation_cannot_bypass_other_contract_checks(change):
    args,admission,_=case();a,t,d,days,c=args
    if change=='admission':admission['status']='ordinary_research'
    elif change=='deployment':admission['deployment_allowed']=True
    elif change=='negative':t.loc[days[0],'A']=-.1
    elif change=='asset':t['OUTSIDE']=.1
    elif change=='cadence':c['holding_sessions']=[5,5]
    elif change=='empty':t=t.iloc[:0];d['decisions']=days[:0]
    elif change=='missing_column':t=t.drop(columns='B')
    with pytest.raises(EvidenceError):prepare_check(a,t,d,days,c,historical_admission=admission)


def test_positive_declared_target_does_not_gain_an_absence_exception():
    args,admission,tables=case();args[1]['B']=.2
    ordinary=prepare_check(*args);historical=prepare_check(*args,historical_admission=admission)
    assert ordinary==historical and 'historical_absence' not in historical
    assert inspect_participation(tables,historical,1)['status']=='failed'


def test_native_historical_campaign_reviews_no_trigger_without_promoting_or_hiding_missing_years(tmp_path,monkeypatch):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,count=1)
    mandate=deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['constraints']['assets'].append('A0')
    ledger.revise({'mandate':mandate,'reason':'Declare the actual synthetic fixture carrier.',
                   'authorization_ref':session.reference(tmp_path/'prices.csv')})
    session.prepare_session(ledger,resume=True)
    design=adapter.specs[0].to_dict();cid=candidate_identity(design)
    plan,_,_=fixture_plan(tmp_path,pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    write_json(tmp_path/'inventory.json',{'schema':'historical_strategy_inventory_v1','lane':adapter.lane,
        'strategies':[{'candidate_id':cid,'experiment':design}]})
    plan.update(lane=adapter.lane,strategy_ids=[cid],historical_inventory_ref=session.reference(tmp_path/'inventory.json'))
    write_json(tmp_path/'period-plan.json',plan)
    body,path,rev=session.load_session(ledger)
    body.update(scope='historical_supplement',period_coverage_policy=POLICY,
        completion_contract=SUPPLEMENT_COMPLETION_CONTRACT,period_plan_ref=session.reference(tmp_path/'period-plan.json'))
    session._save(ledger,body,path,expected=rev)
    import quant_research.continuity.campaign_delivery as binding
    original_binding=binding.contract_binding
    monkeypatch.setattr(binding,'contract_binding',lambda *a,**k:{**original_binding(*a,**k),'implementation_checks':True})
    original_targets=adapter.targets
    def targets(*a):
        t,d=original_targets(*a)
        d['implementation']={'version':2,'signal_start':str(t.index[0].date()),
            'required_instruments':['RISK'],'participation':{'RISK':'new_trade'}}
        return t,d
    adapter.targets=targets
    admission=supplement_admission([design],body,tmp_path)
    result=runner.run_campaign(adapter,root,_ledger=ledger,comparison_protocol='descriptive_comparison_v1',
        _historical_admission=admission)[0]
    assert result['qualification']['original_required_participation_passed'] is False
    assert result['qualification']['historical_absent_required_instruments']==['RISK']
    assert not result['deployment_allowed']
    progress=review_all(ledger)
    assert (progress['N'],progress['M'],progress['R'])==(1,1,1)
    assert not progress['ready'] and not progress['period_coverage_ready']
    body=session.load_session(ledger)[0];spec=body['comparisons'][0]
    # Engineering fixtures normally skip the research inventory gate. Exercise
    # that gate explicitly with the same synthetic state, without a DB revision.
    state=deepcopy(ledger.status()['state'])
    for version in state['versions']:version['mandate']['purpose']='research'
    validate_implementation_inventory(spec,body,state,tmp_path)
    with pytest.raises(EvidenceError,match='historical evidence only'):
        validate_implementation_inventory(spec,{**body,'scope':'research'},state,tmp_path)
    erased=deepcopy(result);erased['qualification']['original_required_participation_passed']=True
    with pytest.raises(EvidenceError,match='cannot erase'):
        binding.final_result(spec,tmp_path,result=erased)
