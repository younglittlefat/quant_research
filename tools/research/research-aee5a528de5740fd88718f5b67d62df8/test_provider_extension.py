"""Target causality and risk-bound regressions for the frozen AER224 mechanisms."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
import pytest
spec=importlib.util.spec_from_file_location('aer224_provider',Path(__file__).with_name('provider_extension.py'))
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

def inputs():
 rng=np.random.default_rng(224)
 index=pd.bdate_range('2020-01-01',periods=110)
 returns=pd.DataFrame(rng.normal(0,.01,(110,4)),index=index,columns=list(p.CODES))
 base=returns*0;base[p.EQ_A]=.7;base[p.GOLD]=.3
 return base,returns,pd.DataFrame(True,index=index,columns=returns.columns)

@pytest.mark.parametrize('kind',list(p.REQUIRED))
def test_suffix_cannot_change_prefix_and_risk_bound(kind):
 base,returns,seen=inputs();actual,receipt=p.generate(base,returns,seen,kind)
 short,_=p.generate(base.iloc[:89],returns.iloc[:89],seen.iloc[:89],kind)
 # Change future observations dramatically, not merely shorten output rows.
 changed=returns.copy();changed.iloc[89:]*=-17
 altered,_=p.generate(base,changed,seen,kind)
 for role,targets in actual.items():
  pd.testing.assert_frame_equal(targets.iloc[:89],short[role])
  pd.testing.assert_frame_equal(targets.iloc[:89],altered[role].iloc[:89])
  assert (targets.sum(axis=1)<=base.sum(axis=1)+1e-12).all()
  ready=receipt[receipt.risk_ready]
  assert (ready[role+'_variance']<=ready.base_variance+1e-12).all()

@pytest.mark.parametrize('kind',list(p.REQUIRED))
def test_missing_required_observation_uses_real_base(kind):
 base,returns,seen=inputs();seen.loc[seen.index[80],p.GOLD]=False
 actual,receipt=p.generate(base,returns,seen,kind)
 assert receipt.iloc[80:].base_fallback.all()
 for role in actual:pd.testing.assert_frame_equal(actual[role].iloc[80:],base.iloc[80:])
