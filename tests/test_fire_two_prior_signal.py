"""The real pre-year-end T+2 trade lands on the first funded session."""
from types import SimpleNamespace
import pandas as pd
import pytest
from quant_research.continuity.implementation import prepare_check,inspect_participation
from quant_research.continuity.account_summary import summarize_account
from quant_research.core.experiment import EvidenceError

def case():
    market=pd.bdate_range('2024-03-20',periods=10);days=market[3:];signal=market[1]
    targets=pd.DataFrame({'formation_date':[signal,days[2]],'ts_code':'A','target_weight':[.5,0.]})
    details={'decisions':pd.DatetimeIndex(targets.formation_date),'receipt':targets[['formation_date']].copy(),
             'pre_calendar_execution_delay':2,
             'implementation':{'version':2,'signal_start':str(signal.date()),'required_instruments':['A'],'participation':{'A':'new_trade'}}}
    adapter=SimpleNamespace(lane='bank_fire_cashflow',market=SimpleNamespace(calendar=market),
                            account_jobs=[('candidate','candidate',1.,1,False),('candidate_delay','candidate',1.,2,False)])
    scope={'assets':['A'],'max_gross':1.,'holding_sessions':[4,4]}
    admission={'schema':'archived_definition_supplement_v1','status':'descriptive_supplement_only','deployment_allowed':False,
               'definitions':{'old':'original'},'period_plan_ref':{'path':'plan','sha256':'a'*64},
               'historical_inventory_ref':{'path':'inventory','sha256':'b'*64}}
    tables={'daily_equity':pd.DataFrame({'trade_date':days,'nav_cny':100.,'cash_cny':50.}),
            'positions':pd.DataFrame({'trade_date':days,'ts_code':'A','position_after':1.,'market_value':50.,'pnl_contribution_cny':0.}),
            'orders':pd.DataFrame({'trade_date':[days[0]],'formation':[signal],'ts_code':['A'],'fill_quantity':[1.]})}
    return adapter,targets,details,days,scope,admission,tables

def test_t2_first_funded_day_is_not_shifted_again_and_zero_exit_stays_effective():
    a,t,d,days,c,h,books=case();check=prepare_check(a,t,d,days,c,historical_admission=h)
    actual=inspect_participation(books,check,2)
    assert actual['first_execution']==str(days[0].date()) and actual['status']=='passed'
    assert actual['required_instruments']['A']['new_signal_buys']==1
    assert actual['required_instruments']['A']['holding_days']==4
    s=summarize_account(books,{'initial_cash':100.,'delay':2,'implementation_check':check})
    assert s['periods']['new_rule']['start']==str(days[0].date())
    assert s['periods']['new_rule']['sessions']==len(days)
    books['orders'].loc[0,'trade_date']=days[4]
    assert inspect_participation(books,check,2)['status']=='failed'

@pytest.mark.parametrize('bad',['ordinary','no_flag','no_t2','too_old','missing_target','missing_calendar','missing_decision','false_cadence'])
def test_two_prior_exception_keeps_source_history_and_timing_guards(bad):
    a,t,d,days,c,h,books=case()
    if bad=='ordinary':h=None
    elif bad=='no_flag':d.pop('pre_calendar_execution_delay')
    elif bad=='no_t2':a.account_jobs=a.account_jobs[:1]
    elif bad=='too_old':d['implementation']['signal_start']=str(a.market.calendar[0].date())
    elif bad=='missing_target':t=t.iloc[1:]
    elif bad=='missing_calendar':days=days.delete(1)
    elif bad=='missing_decision':d['decisions']=d['decisions'][1:]
    elif bad=='false_cadence':c['holding_sessions']=[3,3]
    with pytest.raises(EvidenceError):prepare_check(a,t,d,days,c,historical_admission=h)
