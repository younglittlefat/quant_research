"""Causality, missing-trade and risk boundaries of the frozen A198 hypothesis."""
from pathlib import Path
import importlib.util

import numpy as np
import pandas as pd


def provider():
    path = Path(__file__).resolve().parents[1]/'tools/aer_day_night_provider.py'
    spec = importlib.util.spec_from_file_location('a198_fixture_provider', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def fixture():
    dates = pd.bdate_range('2020-01-01', periods=160)
    wave = np.arange(len(dates))*2*np.pi/7
    day = pd.DataFrame({'A': .002+.001*np.sin(wave), 'B': .0003+.001*np.cos(wave)}, index=dates)
    night = pd.DataFrame({'A': -.001+.001*np.cos(wave), 'B': .0003+.001*np.sin(wave)}, index=dates)
    returns = np.expm1(day+night)
    base = pd.DataFrame({'A': .4, 'B': .4}, index=dates)
    return base, returns, day, night


def test_a198_future_mutation_and_common_risk():
    base, returns, day, night = fixture()
    module = provider()
    original, receipt = module.generate(base, returns, day, night)
    assert (original['information']-original['total_trend']).abs().sum().sum() > 0
    changed = [f.copy() for f in [returns, day, night]]
    for frame in changed:
        frame.iloc[110:] = frame.iloc[110:]*-2
    altered, _ = module.generate(base, *changed)
    for role in original:
        pd.testing.assert_frame_equal(original[role].iloc[:110], altered[role].iloc[:110])
        rows = receipt.dropna(subset=[role+'_exante_vol'])
        assert (rows[role+'_exante_vol'] <= rows.base_exante_vol+1e-12).all()
        assert ((rows[role+'_exante_vol']-rows.common_exante_vol).abs() < 1e-12).all()
        pd.testing.assert_frame_equal(original[role].iloc[:62], base.iloc[:62])


def test_a198_no_trade_component_cannot_supply_selection():
    base, returns, day, night = fixture()
    day.iloc[85, 0] = np.nan; night.iloc[85, 0] = np.nan
    out, receipt = provider().generate(base, returns, day, night)
    # A had the stronger total trend. A zero-volume source hole removes it
    # immediately; the frozen selection remains cash until the next checkpoint.
    assert out['total_trend'].iloc[85:100].abs().sum().sum() == 0
    assert out['information'].iloc[85:100].abs().sum().sum() == 0
    assert receipt.iloc[85:100].total_trend_selected.isna().all()
    assert out['total_trend'].iloc[100].B > 0
