from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
spec=importlib.util.spec_from_file_location('aer245_test_provider',Path(__file__).with_name('provider.py'));p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

def test_prior_estimate_does_not_annihilate_future_signal():
 x=np.linspace(-.02,.02,83);y=.001+1.2*x;y[63:]+=.003
 data=pd.DataFrame({'x':x,'y':y})
 alpha,beta=p.ols(data.iloc[:63],'x','y')
 assert abs((data.iloc[:63].y-alpha-beta*data.iloc[:63].x).sum())<1e-14
 assert abs((data.iloc[63:].y-alpha-beta*data.iloc[63:].x).sum()-.06)<1e-14
 changed=data.copy();changed.loc[63:,'y']-=.1
 assert p.ols(changed.iloc[:63],'x','y')==(alpha,beta)

def test_zero_regressor_variance_has_no_arbitrary_beta():
 assert p.ols(pd.DataFrame({'x':np.ones(63),'y':np.arange(63)}),'x','y') is None

def test_both_infinite_distribution_scores_are_a_tie():
 dates=pd.bdate_range('2020-01-01',periods=252);cols=[p.RED,p.CN];returns=pd.DataFrame(0.,index=dates,columns=cols);base=returns.copy();base[p.CN]=1.;seen=pd.DataFrame(True,index=dates,columns=cols)
 panels={k:pd.DataFrame(v,index=dates,columns=cols) for k,v in [('cash',1.),('split',1.),('close',2.)]}
 _,receipt=p.generate(base,returns,seen,'realized_distribution_risk','information',panels)
 last=receipt.iloc[-1];assert last.selected=='fixed' and last.red_share==.5
 assert np.isinf(last.red_score) and np.isinf(last.cn_score)