"""Causal and risk boundaries of the frozen transaction-cost hypothesis."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path

import numpy as np
import pandas as pd


def module():
    path = Path(__file__).resolve().parents[1]/'tools/aer_tracking_cost_provider.py'
    spec = spec_from_file_location('tracking_cost_test', path)
    result = module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def inputs():
    days = pd.bdate_range('2024-01-02', periods=120)
    rng = np.random.default_rng(812)
    market = rng.normal(0., .008, len(days))
    returns = pd.DataFrame({'A': market, 'B': market+rng.normal(0., .0001, len(days)),
                            'C': rng.normal(0., .002, len(days))}, index=days)
    base = pd.DataFrame(0., index=days, columns=returns.columns)
    for i, day in enumerate(days):
        base.loc[day, 'A' if i%10 < 5 else 'B'] = 1.
    base.iloc[95:100] = [0., 0., 1.]
    return base, returns


def test_future_observations_cannot_change_earlier_allocations():
    m = module(); base, returns = inputs()
    outputs, receipt = m.generate(base, returns, capital=50000.)
    changed = returns.copy(); changed.iloc[100:] *= 100
    later, _ = m.generate(base, changed, capital=50000.)
    for role in outputs:
        pd.testing.assert_frame_equal(outputs[role].iloc[:100], later[role].iloc[:100])
        assert (outputs[role].sum(axis=1) <= 1+1e-10).all()
        assert outputs[role].min().min() >= 0
        assert (receipt[role+'_exante_vol'].dropna() <= receipt.base_exante_vol.dropna()+1e-10).all()
    assert receipt.information_retained.dropna().any()
    assert receipt.warmup_base_fallback.iloc[:62].all()


def test_zero_cost_has_no_reason_to_depart_from_base(monkeypatch):
    m = module(); base, returns = inputs()
    monkeypatch.setattr(m, 'estimated_cost', lambda *args: 0.)
    outputs, _ = m.generate(base, returns, capital=50000.)
    for targets in outputs.values():
        pd.testing.assert_frame_equal(targets, base, check_exact=False, atol=1e-13, rtol=0.)
