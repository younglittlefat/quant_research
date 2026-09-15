import numpy as np
import pandas as pd

from aer_gold_quantity_provider import BOND, GOLD, generate, signal


def fixture():
    dates=pd.bdate_range('2021-01-04',periods=220)
    base=pd.DataFrame({GOLD:0.,BOND:.7,'510300.SH':.3},index=dates)
    rng=np.random.default_rng(205)
    returns=pd.DataFrame(rng.normal(0.,[.012,.002,.013],(len(dates),3)),index=dates,columns=base.columns)
    observed=pd.DataFrame(True,index=dates,columns=base.columns)
    quantities=pd.DataFrame({'month':['2021-01','2021-02','2021-03','2021-04','2021-05'],
        'available_at':pd.to_datetime(['2021-02-08 20:00','2021-03-08 20:00','2021-04-08 20:00','2021-05-10 20:00','2021-06-08 20:00']),
        'quantity_10000_oz':[100.,102.,102.,101.,103.],
        'previous_quantity_10000_oz':[100.,100.,102.,102.,101.],
        'quantity_change_10000_oz':[0.,2.,0.,-1.,2.]})
    return base,returns,observed,quantities


def test_fixed_control_does_not_consume_stock_change_signal():
    base,returns,observed,quantities=fixture()
    assert [signal(quantities.iloc[:i])['gold_fraction'] for i in range(1,6)]==[0.,1.,0.,0.,1.]
    original,_=generate(base,returns,observed,quantities)
    changed=quantities.copy();changed.quantity_change_10000_oz=3.
    changed.quantity_10000_oz=changed.previous_quantity_10000_oz+3.
    alternate,_=generate(base,returns,observed,changed)
    pd.testing.assert_frame_equal(original['fixed_gold'],alternate['fixed_gold'],check_exact=True)
    assert (original['information']-alternate['information']).abs().to_numpy().max()>.01


def test_future_publications_prices_and_missing_observations_do_not_change_past():
    base,returns,observed,quantities=fixture();outputs,receipt=generate(base,returns,observed,quantities)
    changed=quantities.copy();changed.loc[4,'quantity_change_10000_oz']=-5.
    changed.loc[4,'quantity_10000_oz']=changed.loc[4,'previous_quantity_10000_oz']-5.
    future_returns=returns.copy();future_returns.loc['2021-06-08':]*=10
    future_observed=observed.copy();future_observed.loc['2021-06-08':,GOLD]=False
    future,_=generate(base,future_returns,future_observed,changed)
    for role,targets in outputs.items():
        pd.testing.assert_frame_equal(targets.loc[:'2021-06-07'],future[role].loc[:'2021-06-07'],check_exact=True)
        pd.testing.assert_frame_equal(targets.iloc[:62],base.iloc[:62],check_exact=True)
        pd.testing.assert_frame_equal(targets.loc['2021-08-10':],base.loc['2021-08-10':],check_exact=True)
    active=receipt.loc[~receipt.warmup_base_fallback]
    assert (active.latest_available_at<=active.formation_date+pd.Timedelta(hours=23,minutes=59)).all()
    delayed=quantities.copy();delayed.loc[2:,'available_at']=pd.Timestamp('2022-01-01')
    late,_=generate(base,returns,observed,delayed)
    for role in late:pd.testing.assert_frame_equal(late[role].loc['2021-05-10':],base.loc['2021-05-10':],check_exact=True)


def test_each_role_respects_base_gross_and_observable_covariance_cap():
    base,returns,observed,quantities=fixture();outputs,_=generate(base,returns,observed,quantities)
    for targets in outputs.values():
        assert targets.min().min()>=0 and targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov=returns.loc[:date].tail(63).cov().to_numpy();a=targets.loc[date].to_numpy();b=base.loc[date].to_numpy()
            assert a@cov@a<=b@cov@b+1e-12
