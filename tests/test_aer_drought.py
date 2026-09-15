import numpy as np
import pandas as pd
import pytest

from aer_drought_provider import SOYMEAL,BOND,FIELD,generate,signal
from quant_research.core.experiment import EvidenceError

def fixture():
    dates=pd.bdate_range('2021-01-04',periods=180)
    base=pd.DataFrame({SOYMEAL:0.,BOND:.7,'510300.SH':.3},index=dates)
    rng=np.random.default_rng(207)
    returns=pd.DataFrame(rng.normal(0.,[.013,.002,.013],(len(dates),3)),index=dates,columns=base.columns)
    observed=pd.DataFrame(True,index=dates,columns=base.columns)
    clocks=pd.date_range('2021-01-01 13:00',periods=30,freq='7D')
    releases=pd.DataFrame({'available_at':clocks,'release_date':(clocks-pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
        'map_date':(clocks-pd.Timedelta(days=3)).normalize(),'source_sha256':[f'fixture-{i}' for i in range(30)],
        FIELD:np.where(np.arange(30)%2,35.,30.),'total_cumulative_d1':45.,'later_api_d1':10.})
    return base,returns,observed,releases

def test_original_adjacent_values_and_independent_control():
    base,returns,observed,releases=fixture()
    assert signal(releases.iloc[:2])['drought_change_pp']==5.
    assert signal(releases.iloc[:2])['soymeal_fraction']==1.
    assert signal(releases.iloc[:3])['soymeal_fraction']==0.
    equal=releases.iloc[:2].copy(); equal[FIELD]=30.; assert signal(equal)['soymeal_fraction']==0.
    original,_=generate(base,returns,observed,releases)
    changed=releases.copy(); changed[FIELD]=100.-changed[FIELD]
    alternative,_=generate(base,returns,observed,changed)
    pd.testing.assert_frame_equal(original['fixed_soymeal'],alternative['fixed_soymeal'],check_exact=True)
    assert (original['information']-alternative['information']).abs().to_numpy().max()>.01
    unrelated=releases.copy(); unrelated['total_cumulative_d1']=1.; unrelated['later_api_d1']=99.
    untouched,_=generate(base,returns,observed,unrelated)
    for role in original: pd.testing.assert_frame_equal(original[role],untouched[role],check_exact=True)
    with pytest.raises(EvidenceError,match='two already visible'): signal(releases.iloc[:1])
    with pytest.raises(EvidenceError,match='not adjacent'): signal(releases.iloc[[0,2]])

def test_future_prefix_expiry_and_missing_prior_return_base():
    base,returns,observed,releases=fixture(); original,receipt=generate(base,returns,observed,releases)
    cutoff=pd.Timestamp('2021-06-18'); changed=releases.copy()
    changed.loc[changed.available_at>=cutoff,FIELD]=100.-changed.loc[changed.available_at>=cutoff,FIELD]
    future_returns=returns.copy(); future_returns.loc[cutoff:]*=10
    future_observed=observed.copy(); future_observed.loc[cutoff:,SOYMEAL]=False
    future,_=generate(base,future_returns,future_observed,changed)
    for role in original:
        pd.testing.assert_frame_equal(original[role].loc[:'2021-06-17'],future[role].loc[:'2021-06-17'],check_exact=True)
        pd.testing.assert_frame_equal(original[role].iloc[:62],base.iloc[:62],check_exact=True)
        expired=base.index[base.index+pd.Timedelta(hours=23,minutes=59)>releases.available_at.max()+pd.Timedelta(days=21)]
        assert len(expired)>0
        pd.testing.assert_frame_equal(original[role].loc[expired],base.loc[expired],check_exact=True)
    active=receipt.loc[~receipt.warmup_base_fallback]
    assert active.source_age_days.le(21).all()
    assert (active.prior_available_at<=active.source_available_at).all()
    assert (active.source_available_at<=active.formation_date+pd.Timedelta(hours=23,minutes=59)).all()
    missing=releases.iloc[::2].copy(); fallback,_=generate(base,returns,observed,missing)
    for targets in fallback.values(): pd.testing.assert_frame_equal(targets,base,check_exact=True)

def test_risk_gross_and_nonfinite_are_separate_from_zero_change():
    base,returns,observed,releases=fixture(); outputs,_=generate(base,returns,observed,releases)
    for targets in outputs.values():
        assert targets.min().min()>=0 and targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov=returns.loc[:date].tail(63).cov().to_numpy(); a=targets.loc[date].to_numpy(); b=base.loc[date].to_numpy()
            assert a@cov@a<=b@cov@b+1e-12
    missing=releases.copy(); missing[FIELD]=np.nan
    fallback,_=generate(base,returns,observed,missing)
    for targets in fallback.values(): pd.testing.assert_frame_equal(targets,base,check_exact=True)
