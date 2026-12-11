import numpy as np
import pandas as pd
from provider_minvar import minimum_variance,generate,CARRIERS

def test_diagonal_gmv_equals_inverse_variance():
    variance=np.array([.01,.02,.03,.04]);expected=1/variance;expected/=expected.sum()
    np.testing.assert_allclose(minimum_variance(np.diag(variance)),expected,rtol=1e-12)

def test_singular_covariance_has_deterministic_single_corner():
    np.testing.assert_array_equal(minimum_variance(np.ones((4,4))*.01),[1,0,0,0])

def test_actual_rule_is_prefix_causal_and_respects_risk():
    rng=np.random.default_rng(22006);dates=pd.bdate_range('2020-01-01',periods=120)
    r=pd.DataFrame(rng.normal(0,.01,(120,4)),index=dates,columns=CARRIERS);base=r*0+.25;seen=r*0+True
    original,rec=generate(base,r,seen);future=r.copy();future.iloc[90:]*=-5;modified,_=generate(base,future,seen)
    for role,target in original.items():
        pd.testing.assert_frame_equal(target.iloc[:90],modified[role].iloc[:90],check_exact=True)
        assert target.ge(0).all().all() and target.sum(axis=1).le(1+1e-12).all()
        valid=rec.dropna(subset=[role+'_variance']);assert valid[role+'_variance'].le(valid.base_variance+1e-12).all()
