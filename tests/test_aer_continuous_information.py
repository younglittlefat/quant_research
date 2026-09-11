"""Causal and exposure checks on A199; synthetic data are not research evidence."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


def test_future_mutation_does_not_change_past_targets_or_risk():
    path = Path(__file__).resolve().parents[1]/'tools/aer_continuous_information_provider.py'
    spec = importlib.util.spec_from_file_location('a199_test_provider', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    rng = np.random.default_rng(199)
    dates = pd.bdate_range('2020-01-01', periods=180)
    returns = pd.DataFrame(rng.normal(.001, .012, (180, 3)), index=dates, columns=['A', 'B', 'C'])
    observed = returns.notna()
    base = returns*0.; base['A'] = .4; base['B'] = .3
    actual, receipt = module.generate(base, returns, observed)
    changed = returns.copy(); changed.iloc[120:] = rng.normal(-.02, .1, (60, 3))
    altered, _ = module.generate(base, changed, observed)
    for role in actual:
        pd.testing.assert_frame_equal(actual[role].iloc[:120], altered[role].iloc[:120])
        assert (actual[role].sum(axis=1) <= base.sum(axis=1)+1e-12).all()
        assert actual[role].min().min() >= 0
        for date in dates[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy()
            x = actual[role].loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert x@cov@x <= b@cov@b+1e-12
    assert receipt['rebalance'].sum() > 1
    observed.iloc[110, 0] = False
    _, eligible = module.scores(returns.iloc[70:133], observed.iloc[70:133])
    assert not eligible['A']
