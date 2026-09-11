import numpy as np
import pandas as pd

from aer_fx_quantity_provider import CHINA, US, generate, signal


def fixture():
    dates=pd.bdate_range('2021-01-04',periods=240)
    base=pd.DataFrame({CHINA:.2,US:0.,'511260.SH':.8},index=dates)
    rng=np.random.default_rng(203)
    returns=pd.DataFrame(rng.normal(0.,[.01,.013,.002],(len(dates),3)),index=dates,columns=base.columns)
    observed=pd.DataFrame(True,index=dates,columns=base.columns)
    quantities=pd.DataFrame({'month':[f'2021-{m:02d}' for m in range(1,7)],
        'available_at':pd.to_datetime([f'2021-{m:02d}-15 20:00' for m in range(2,8)]),
        'loan_change':[3.,2.,-5.,-2.,1.,2.], 'deposit_change':[1.,2.,1.,1.,3.,2.]})
    return base,returns,observed,quantities


def test_quantity_sign_and_neutral_information_deleted_control():
    base,returns,observed,quantities=fixture()
    assert signal(quantities.iloc[:3])['us_fraction']==1.
    quantities.loan_change=quantities.deposit_change
    assert signal(quantities)['us_fraction']==.5
    outputs,_=generate(base,returns,observed,quantities)
    pd.testing.assert_frame_equal(outputs['information'],outputs['fixed_geography'])
    quantities.loan_change=quantities.deposit_change+1
    assert signal(quantities)['us_fraction']==0.


def test_future_publications_markets_and_missing_inputs_preserve_causality():
    base,returns,observed,quantities=fixture()
    outputs,receipt=generate(base,returns,observed,quantities)
    changed=quantities.copy();changed.loc[5,'loan_change']=-100.
    later_returns=returns.copy();later_returns.loc['2021-07-15':]*=7
    later_observed=observed.copy();later_observed.loc['2021-07-15':,US]=False
    later,_=generate(base,later_returns,later_observed,changed)
    for role,targets in outputs.items():
        pd.testing.assert_frame_equal(targets.loc[:'2021-07-14'],later[role].loc[:'2021-07-14'])
        pd.testing.assert_frame_equal(targets.loc[:'2021-04-14'],base.loc[:'2021-04-14'])
        pd.testing.assert_frame_equal(targets.loc['2021-09-16':],base.loc['2021-09-16':])
        assert targets.min().min()>=0
        assert targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            covariance=returns.loc[:date].tail(63).cov().to_numpy()
            a=targets.loc[date].to_numpy();b=base.loc[date].to_numpy()
            assert a@covariance@a<=b@covariance@b+1e-12
    active=receipt.loc[~receipt.warmup_base_fallback]
    assert (active.latest_available_at<=active.formation_date+pd.Timedelta(hours=23,minutes=59)).all()
    gap,_=generate(base,returns,observed,quantities.loc[quantities.month.ne('2021-04')])
    # Until May's publication arrives on June15, Jan-Mar are still a fresh,
    # contiguous visible triple. A missing future release cannot be known early.
    pd.testing.assert_frame_equal(gap['information'].loc['2021-06-15':],base.loc['2021-06-15':])
