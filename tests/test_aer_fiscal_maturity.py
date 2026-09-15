"""Causal-time and risk boundaries for A202."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


def provider():
    path = Path(__file__).resolve().parents[1] / 'tools/aer_fiscal_maturity_provider.py'
    spec = importlib.util.spec_from_file_location('a202_fixture', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_fiscal_sign_and_no_bond_inventory():
    m = provider(); dates = pd.bdate_range('2021-01-04', periods=90)
    deposits = pd.DataFrame({'month': ['2020-12'], 'available_at': [pd.Timestamp('2021-01-15 20:00')], 'fiscal_deposit': [0.]})
    assert m.signal(deposits)['short_fraction'] == .5
    base = pd.DataFrame(0., index=dates, columns=[m.SHORT, m.LONG, '510300.SH']); base['510300.SH'] = .7
    returns = pd.DataFrame(np.random.default_rng(202).normal(0., .005, (90, 3)), index=dates, columns=base.columns)
    targets, _ = m.generate(base, returns, returns.notna(), deposits)
    for frame in targets.values(): pd.testing.assert_frame_equal(frame, base)


def test_future_fiscal_release_and_prices_cannot_change_prior_targets():
    m = provider(); dates = pd.bdate_range('2021-01-04', periods=165)
    base = pd.DataFrame(0., index=dates, columns=[m.SHORT, m.LONG, '510300.SH']); base[m.LONG] = .8; base['510300.SH'] = .2
    rng = np.random.default_rng(202)
    returns = pd.DataFrame(rng.normal(0., [.002, .004, .01], (len(dates), 3)), index=dates, columns=base.columns)
    observed = returns.notna()
    deposits = pd.DataFrame({'month': [f'2021-{i:02d}' for i in range(1, 7)],
        'available_at': pd.to_datetime([f'2021-{i:02d}-15 20:00' for i in range(2, 8)]),
        'fiscal_deposit': [-1., 1., -1., 1., -1., 1.]})
    outputs, receipt = m.generate(base, returns, observed, deposits)
    changed = deposits.copy(); changed.loc[5, 'fiscal_deposit'] = -10.
    future = returns.copy(); future.loc[future.index > '2021-07-14'] *= 5.
    later, _ = m.generate(base, future, observed, changed)
    for role, targets in outputs.items():
        pd.testing.assert_frame_equal(targets.loc[:'2021-07-14'], later[role].loc[:'2021-07-14'])
        pd.testing.assert_frame_equal(targets.iloc[:62], base.iloc[:62])
        assert targets.min().min() >= 0 and targets.sum(axis=1).le(base.sum(axis=1) + 1e-10).all()
        for date in dates[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy(); a = targets.loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert a @ cov @ a <= b @ cov @ b + 1e-12
    active = receipt[~receipt.warmup_base_fallback]
    assert (active.latest_available_at <= active.formation_date + pd.Timedelta(hours=23, minutes=59)).all()
    assert (active.latest_available_at >= active.formation_date + pd.Timedelta(hours=23, minutes=59) - pd.Timedelta(days=62)).all()
    assert not outputs['information'].equals(outputs['fixed_duration'])


def test_expired_release_requires_exact_base_fallback():
    m = provider(); dates = pd.bdate_range('2021-01-04', periods=165)
    base = pd.DataFrame(0., index=dates, columns=[m.SHORT, m.LONG, '510300.SH']); base[m.LONG] = .8; base['510300.SH'] = .2
    returns = pd.DataFrame(np.random.default_rng(202).normal(0., [.002, .004, .01], (len(dates), 3)), index=dates, columns=base.columns)
    deposits = pd.DataFrame({'month': ['2021-03'], 'available_at': [pd.Timestamp('2021-04-15 20:00')], 'fiscal_deposit': [1.]})
    outputs, receipt = m.generate(base, returns, returns.notna(), deposits)
    for frame in outputs.values(): pd.testing.assert_frame_equal(frame.loc['2021-06-16':], base.loc['2021-06-16':])
    assert receipt.loc[receipt.formation_date >= '2021-06-16', 'warmup_base_fallback'].all()
