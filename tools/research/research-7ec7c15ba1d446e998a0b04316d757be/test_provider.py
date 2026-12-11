import numpy as np
import pandas as pd
import pytest
from provider import generate

@pytest.mark.parametrize('kind',['anchor','loss_concentration','variance_ratio','impact_asymmetry','after_loss_volatility'])
def test_prefix_and_risk_boundary(kind):
    dates=pd.bdate_range('2020-01-01',periods=120);columns=['159915.SZ','159919.SZ','511260.SH','518880.SH','510300.SH']
    rng=np.random.default_rng(218)
    returns=pd.DataFrame(rng.normal(.0002,.01,(len(dates),len(columns))),index=dates,columns=columns)
    base=returns*0+.2;seen=returns*0+True
    prices=(1+returns).cumprod()*10
    quotes={'raw_open':prices*(1+returns*.1),'raw_close':prices,'raw_pre_close':prices/(1+returns),'raw_amount':prices*1e6}
    original,receipt=generate(base,returns,seen,quotes,kind)
    changed=returns.copy();changed.iloc[90:]*=-3
    changed_quotes={k:v.copy() for k,v in quotes.items()}
    for frame in changed_quotes.values():frame.iloc[90:]*=1.25
    altered,alt_receipt=generate(base,changed,seen,changed_quotes,kind)
    for role,target in original.items():
        pd.testing.assert_frame_equal(target.iloc[:90],altered[role].iloc[:90],check_exact=True)
        assert (target.sum(axis=1)<=1+1e-12).all() and target.ge(0).all().all()
        valid=receipt.dropna(subset=[role+'_variance'])
        assert (valid[role+'_variance']<=valid.base_variance+1e-12).all()
    pd.testing.assert_frame_equal(receipt.iloc[:90],alt_receipt.iloc[:90],check_exact=True)
