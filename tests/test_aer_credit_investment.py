"""A201 must preserve publication timing and the original Base risk ceiling."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


def provider():
    path = Path(__file__).resolve().parents[1] / 'tools/aer_credit_investment_provider.py'
    spec = importlib.util.spec_from_file_location('a201_fixture', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_zero_composition_is_exact_information_deleted_control():
    m = provider()
    loans = pd.DataFrame({'month': ['2021-01', '2021-02', '2021-03'],
                          'available_at': pd.to_datetime(['2021-02-15', '2021-03-15', '2021-04-15']),
                          'corporate_long': [0., 0., 0.], 'corporate_short': [0., 0., 0.],
                          'corporate_bills': [0., 0., 0.]})
    result = m.signal(loans)
    assert result['loan_composition'] == 0 and result['equity_fraction'] == .5


def test_future_loan_release_and_market_change_cannot_rewrite_targets():
    m = provider(); dates = pd.bdate_range('2021-01-04', periods=165)
    base = pd.DataFrame(0., index=dates, columns=[m.EQUITY, m.BOND, '518880.SH'])
    base[m.BOND] = .8; base['518880.SH'] = .2
    rng = np.random.default_rng(201)
    returns = pd.DataFrame(rng.normal(0., [.01, .002, .008], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    loans = pd.DataFrame({'month': [f'2021-{i:02d}' for i in range(1, 7)],
        'available_at': pd.to_datetime([f'2021-{i:02d}-15 20:00' for i in range(2, 8)]),
        'corporate_long': [3., 2., 3., 4., 1., 2.], 'corporate_short': [1.] * 6,
        'corporate_bills': [1., 2., 1., 1., 3., 2.]})
    outputs, receipt = m.generate(base, returns, observed, loans)
    changed = loans.copy(); changed.loc[5, 'corporate_long'] = -100.
    future_returns = returns.copy(); future_returns.loc[future_returns.index > '2021-07-14'] *= 5.
    later, _ = m.generate(base, future_returns, observed, changed)
    for role, targets in outputs.items():
        pd.testing.assert_frame_equal(targets.loc[:'2021-07-14'], later[role].loc[:'2021-07-14'])
        pd.testing.assert_frame_equal(targets.loc[:'2021-04-14'], base.loc[:'2021-04-14'])
        assert targets.min().min() >= 0
        assert targets.sum(axis=1).le(base.sum(axis=1) + 1e-10).all()
        for date in dates[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy()
            a = targets.loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert a @ cov @ a <= b @ cov @ b + 1e-12
    active = receipt[~receipt.warmup_base_fallback]
    assert (active.latest_available_at <= active.formation_date + pd.Timedelta(hours=23, minutes=59)).all()
    assert not outputs['information'].equals(outputs['fixed_mix'])
