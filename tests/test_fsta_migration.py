import numpy as np
import pandas as pd
import pytest
from quant_research.markets.weight_account import simulate_weight_target_portfolio
from quant_research.markets.weight_integrity import ExecutionIntegrityError
from quant_research.lanes.fsta import annual_features
from quant_research.lanes.adapters import designs_for


def prices():
    return pd.DataFrame({'trade_date':pd.date_range('2024-01-01',periods=5),'ts_code':'A',
                         'open':[10.,10.,11.,12.,12.],'close':[10.,11.,12.,12.,12.],
                         'is_suspended':False,'up_limit':100.,'down_limit':1.,'adv20':1e9,'is_delisted':False})


def target():
    return pd.DataFrame({'formation_date':[pd.Timestamp('2024-01-01')],'ts_code':['A'],'target_weight':[1.]})


def test_fsta_registration_preserves_existing_rounds():
    rounds = {"adaptive_etf_rotation": 196, "trend_following": 42, "bank_fire_cashflow": 40,
              "equity_market_neutral": 53, "financial_sector_tactical_allocation": 2}
    for lane, original_round in rounds.items():
        designs = designs_for(lane)
        assert len(designs) == 15 and designs[0].round_number == original_round


def test_delayed_order_records_actual_session_without_early_fill():
    p=prices()
    a=simulate_weight_target_portfolio(p,target(),cost_bps=20,declared_aum=1000,execution_lag=1)
    b=simulate_weight_target_portfolio(p,target(),cost_bps=20,declared_aum=1000,execution_lag=2)
    assert a[2].trade_date.min()==pd.Timestamp('2024-01-02')
    assert b[2].trade_date.min()==pd.Timestamp('2024-01-03')
    assert b[2].formation_date.min()==pd.Timestamp('2024-01-01')
    assert b[0].nav.iloc[1]==1.


def test_documented_suspension_keeps_value_and_defers_fixed_order():
    p=prices();p.loc[1,['open','close']]=10.;p.loc[1,'is_suspended']=True
    daily,holdings,orders=simulate_weight_target_portfolio(p,target(),cost_bps=20,declared_aum=1000)
    blocked=orders[orders.trade_date.eq(pd.Timestamp('2024-01-02'))]
    assert blocked.fill_quantity.eq(0).all()
    assert orders.requested_quantity.nunique()==1
    assert orders[orders.fill_quantity.gt(0)].trade_date.min()==pd.Timestamp('2024-01-03')
    assert daily.cash_weight.min()>=0


def test_delisting_is_zero_recovery_without_fake_sale_or_cash():
    p=prices();p.loc[3:,['open','close']]=0.;p.loc[3:,'is_suspended']=True;p.loc[3:,'is_delisted']=True
    t=pd.concat([target(),pd.DataFrame({'formation_date':[pd.Timestamp('2024-01-03')],'ts_code':['A'],'target_weight':[0.]})],ignore_index=True)
    daily,holdings,orders=simulate_weight_target_portfolio(p,t,cost_bps=20,declared_aum=1000)
    assert holdings[holdings.trade_date.ge('2024-01-04')].market_value.eq(0).all()
    assert not orders[orders.trade_date.ge('2024-01-04')].fill_quantity.lt(0).any()
    assert daily.nav.iloc[3]<daily.nav.iloc[2]
    p['is_delisted']=False
    with pytest.raises(ExecutionIntegrityError,match='HOLDING_SYMBOL_MISSING_VALUATION_PANEL'):
        simulate_weight_target_portfolio(p,t,cost_bps=20,declared_aum=1000)


def test_missing_position_quote_cannot_disappear_from_nav():
    p=prices().drop(index=2)
    extra=prices().copy();extra.ts_code='B'
    p=pd.concat([p,extra],ignore_index=True)
    with pytest.raises(ExecutionIntegrityError,match='HOLDING_SYMBOL_MISSING_VALUATION_PANEL'):
        simulate_weight_target_portfolio(p,target(),cost_bps=20,declared_aum=1000)


def test_filing_requires_next_session_and_current_report():
    f=pd.DataFrame({'ts_code':['A']*4,'ann_date':['20200430','20210430','20220429','20230428'],
                    'end_date':['20191231','20201231','20211231','20221231'],'roe':[10.,12.,11.,13.],'assets_to_eqt':[3.,4.,5.,6.]})
    calendar=pd.bdate_range('2019-01-01','2025-01-01')
    dates=pd.to_datetime(['2023-04-28','2023-05-01','2024-12-31'])
    result=annual_features(f,dates,['A'],calendar)
    before=result[result.formation_date.eq(dates[0])].iloc[0]
    after=result[result.formation_date.eq(dates[1])].iloc[0]
    assert np.isnan(before.roe_stability)
    assert before.capital_cushion==-5.
    assert np.isfinite(after.roe_stability) and after.capital_cushion==-6.
    assert not result.formation_date.eq(dates[2]).any()
