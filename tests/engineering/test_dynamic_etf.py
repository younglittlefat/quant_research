"""Counterexamples for the new source, formation, cohort and execution projection."""
import numpy as np
import pandas as pd
import pytest
from quant_research.core.asof import asof

from quant_research_signals.dynamic_etf import (affordable_lots, channel_seats, cohort_sessions,
    eligibility, formation_days, passive_weights, passive_decisions, passive_signal, ranked_seats)
from quant_research_signal_runtime.dynamic_etf_market import execution_assets, passive_market, project_execution
from quant_research_signals.trend_spiral import _inputs
from quant_research_signal_runtime.trend_spiral import TrendRoundAccount


def test_lifecycle_future_perturbation_truncation_and_past_sensitivity():
    dates = pd.bdate_range('2017-01-02', periods=115)
    days = dates.strftime('%Y%m%d')
    vol = pd.Series(1.,index=days)
    amount = vol*10000
    r = pd.Series([.01,-.01]*57+[.01],index=days)
    def form(dates, volume, ret, listing=days[0], delisting=days[100]):
        return eligibility(dates,listing,delisting,volume,amount.loc[dates],ret)[0]
    original = form(days,vol,r)
    assert original.sum()==38 and original.iloc[62:100].all()
    assert not form(days,vol,r,listing=days[90]).any()
    assert not form(days,vol,r,listing=None).any()
    changed = r.copy()
    changed.iloc[82:] = 0.
    for end in range(1,83):
        prefix=days[:end]
        assert original.loc[prefix].equals(form(prefix,vol.loc[prefix],changed.loc[prefix]))
    assert not form(days,vol*0,r).any()
    assert not form(days,vol,r*0).any()
    r.iloc[75] = np.nan
    assert not form(days,vol,r).iloc[75:].any()


def test_renaming_correlation_ties_and_state_exit():
    a=np.arange(20)**2
    data=pd.DataFrame({'a':a,'b':a+1,'c':np.sin(a),'d':-a})
    scores=dict(a=3,b=2,c=1)
    assert ranked_seats(scores,data,2)=={'a','c'}
    assert ranked_seats({'a':3,'b':3,'c':1},data,2)=={'c'}
    assert ranked_seats({'a':3,'b':3},data,1)==set()
    names={'a':'z','b':'y','c':'x','d':'w'}
    renamed={names[k]:v for k,v in reversed(list(scores.items()))}
    assert ranked_seats(renamed,data.rename(columns=names),2)=={'z','x'}
    prices=pd.DataFrame(10.,index=range(11),columns=data.columns)
    assert channel_seats(prices,data,{},['a'],2)=={'a'}
    prices.loc[10,'a']=9
    assert channel_seats(prices,data,{'c':1},['a'],2)=={'c'}
    prices.loc[10,'a']=np.nan
    assert channel_seats(prices,data,{},['a'],2)=={'a'}


def test_allocation_and_costs_are_anonymous_on_unaffordable_round_lot():
    desired={'b':1000,'a':1000}
    out=affordable_lots(desired,{'a':10,'b':10},19010)
    assert out=={'a':900,'b':900}
    assert affordable_lots(dict(reversed(list(desired.items()))),{'b':10,'a':10},19010)==out
    assert affordable_lots({'a':100,'b':100},{'a':10,'b':10},1005)=={}
    assert passive_weights(pd.Series({'a':3,'b':2,'c':2}),top=2)=={'a':.5,'b':.25,'c':.25}
    assert set(passive_weights(pd.Series([1,3,7]),top=None).values())=={1/3}


def test_old_grid_exact_and_independent_cohort_anchors():
    dates=pd.bdate_range('2014-01-01','2026-12-07')
    periods=cohort_sessions(dates)
    assert len(periods)==9
    for name, sessions in periods.items():
        shifted=sessions+pd.Timedelta(days=37)
        values=pd.DataFrame(2.,index=sessions,columns=['X'])
        old=dict(prices=values,amount=values,observed=values.gt(0),sessions=sessions,decision_dates=sessions[:-1:20])
        reference=_inputs(old,symbols=['X'])
        for step in (1,3,5,20):
            days=formation_days(sessions,step)
            assert days[0]==sessions[0] and (formation_days(shifted,step)-pd.Timedelta(days=37)).equals(days)
            current=_inputs({**old,'formation_step':step,'decision_dates':days},symbols=['X'])
            if step==20:
                pd.testing.assert_index_equal(current['decision_dates'],reference['decision_dates'])
                for field in ('prices','returns','sigma','amount','momentum252'):
                    pd.testing.assert_frame_equal(current[field],reference[field],check_exact=True)
        if name.startswith('cash_start_'):
            assert sessions[0].year==sessions[-1].year==int(name[-4:])
    sample=periods['cash_start_2026']
    liq=pd.DataFrame({'x':1.,'y':2.},index=sample)
    assert len(passive_decisions(liq,sample,5))==len(sample[:-1:5])
    for role in ('Passive-Top20-Liq','Passive-Full-Equal'):
        result=passive_signal(dict(sessions=sample,eligible_liquidity=liq),role=role,step=5)
        assert result.targets[role].eq(.5).all().all()


def test_only_execution_rows_clipped_and_input_substitution_fails(tmp_path):
    original=dict(corporate_actions=[{'symbol':'B'}],quotes={'first':{'A':1,'B':2,'C':3},
                                                              'late':{'A':4,'B':5}})
    inactive=pd.DataFrame({'A':[0.,0.],'C':[0.,0.]})
    other=pd.DataFrame({'A':[1.,0.],'C':[0.,0.]})
    involved=execution_assets({'one':inactive,'two':other},starting_positions={'B'})
    assert involved=={'A','B'}
    scoped=project_execution(original,involved)
    assert scoped['quotes']=={'first':{'A':1,'B':2},'late':{'A':4,'B':5}}
    assert 'C' in original['quotes']['first']
    path=tmp_path/'input'
    path.write_bytes(b'substituted subset')
    with pytest.raises(ValueError,match='whole-market source differs'):
        passive_market(path,{'sha256':'0'*64,'bytes':path.stat().st_size})


def test_account_formation_uses_only_settled_cash_and_frozen_ceilings():
    dates=pd.bdate_range('2016-01-04',periods=24)
    codes=['A','B']
    quotes=pd.DataFrame([(day,c,10.) for day in dates for c in codes],
                        columns=['trade_date','ts_code','close'])
    day=dates[0].date().isoformat()
    args=(quotes,[],dates,codes,{})
    policy=lambda *args:None
    account=TrendRoundAccount(*args,opening_policy=policy,formation_step=1,
                              pre_open_buy_ceilings={day:{'A':11.,'B':11.}})
    targets=pd.DataFrame(.5,index=dates,columns=codes)
    portfolio={'cash':100000.,'holdings':{},'total_value':100000.}
    orders=account._decision(targets)(day,portfolio)['orders']
    assert {o['symbol']:o['shares'] for o in orders}=={'A':4500,'B':4500}
    legacy=TrendRoundAccount(*args,opening_policy=policy)
    explicit=TrendRoundAccount(*args,opening_policy=policy,formation_step=20)
    for date in dates.strftime('%Y-%m-%d'):
        a=legacy._decision(targets)(date,portfolio)
        assert a==explicit._decision(targets)(date,portfolio)
        assert bool(a['orders'])==(date in dates[:-1:20].strftime('%Y-%m-%d'))


def test_retroactive_directory_vintage_cannot_enter_strict_historical_asof():
    record=pd.DataFrame([dict(ts_code='A',valid_from='20140101',valid_to=None,
        known_at='2026-12-08T15:48:30+08:00',vintage_id='snapshot',source_ref='master')])
    assert asof(record,'2026-12-07 20:00')[0].empty
    assert asof(record,'2026-12-08 20:00')[0].ts_code.tolist()==['A']


def test_future_liquid_symbol_cannot_change_earlier_passive_cross_section():
    dates=pd.bdate_range('2017-01-02',periods=12)
    panel=pd.DataFrame({'A':2.,'B':1.},index=dates)
    baseline=passive_decisions(panel,dates,1,top=1)
    panel['new']=np.nan
    panel.loc[dates[6]:,'new']=1e12
    poisoned=passive_decisions(panel,dates,1,top=1)
    for date in dates[:6]:
        assert poisoned[date]==baseline[date]
    assert poisoned[dates[6]]=={'new':1.}

