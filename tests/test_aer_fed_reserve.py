import numpy as np
import pandas as pd
import pytest

from aer_fed_reserve_provider import BOND, EQUITY, generate, signal
from quant_research.core.experiment import EvidenceError


def fixture():
    dates = pd.bdate_range('2021-01-04', periods=180)
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(206)
    returns = pd.DataFrame(rng.normal(0., [.012, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    clocks = pd.date_range('2021-01-01 13:00', periods=30, freq='7D')
    releases = pd.DataFrame({'available_at': clocks, 'explicit_release_date': (clocks-pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
        'report_date': (clocks-pd.Timedelta(days=2)).strftime('%Y-%m-%d'), 'source_sha256': [f'fixture-{i}' for i in range(30)],
        'reserve_balances_weekly_average': np.arange(30)*-100.+6000.,
        'reserve_balances_published_week_change': np.where(np.arange(30)%2, -50., 50.),
        'reserve_balances_published_year_change': 100., 'reserve_balances_wednesday_stock': 5000.})
    return base, returns, observed, releases


def test_own_published_change_and_fixed_control_information_deletion():
    base, returns, observed, releases = fixture()
    assert signal(releases.iloc[:3])['us_fraction'] == 1.  # Positive own change despite declining retained average.
    original, _ = generate(base, returns, observed, releases)
    changed = releases.copy(); changed.reserve_balances_published_week_change *= -1
    alternative, _ = generate(base, returns, observed, changed)
    pd.testing.assert_frame_equal(original['fixed_us'], alternative['fixed_us'], check_exact=True)
    assert (original['information']-alternative['information']).abs().to_numpy().max() > .01


def test_future_sources_and_risk_do_not_change_past_and_expiry_returns_base():
    base, returns, observed, releases = fixture(); original, receipt = generate(base, returns, observed, releases)
    cutoff = pd.Timestamp('2021-06-18')
    changed = releases.copy(); changed.loc[changed.available_at >= cutoff, 'reserve_balances_published_week_change'] *= -1
    future_returns = returns.copy(); future_returns.loc[cutoff:] *= 10
    future_observed = observed.copy(); future_observed.loc[cutoff:, EQUITY] = False
    future, _ = generate(base, future_returns, future_observed, changed)
    for role in original:
        pd.testing.assert_frame_equal(original[role].loc[:'2021-06-17'], future[role].loc[:'2021-06-17'], check_exact=True)
        pd.testing.assert_frame_equal(original[role].iloc[:62], base.iloc[:62], check_exact=True)
        expired = base.index[base.index+pd.Timedelta(hours=23, minutes=59) > releases.available_at.max()+pd.Timedelta(days=21)]
        assert len(expired) > 0
        pd.testing.assert_frame_equal(original[role].loc[expired], base.loc[expired], check_exact=True)
    active = receipt.loc[~receipt.warmup_base_fallback]
    assert active.source_age_days.le(21).all()
    assert (active.source_available_at <= active.formation_date+pd.Timedelta(hours=23, minutes=59)).all()
    injected = releases.copy(); injected.loc[0, 'explicit_release_date'] = '2025-01-02'
    with pytest.raises(EvidenceError, match='quarantined'):
        generate(base, returns, observed, injected)


def test_individual_risk_and_gross_caps_and_missing_source_is_not_zero_signal():
    base, returns, observed, releases = fixture(); outputs, _ = generate(base, returns, observed, releases)
    for targets in outputs.values():
        assert targets.min().min() >= 0 and targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy(); a = targets.loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert a@cov@a <= b@cov@b+1e-12
    broken = releases.copy(); broken.reserve_balances_published_week_change = np.nan
    fallback, _ = generate(base, returns, observed, broken)
    for targets in fallback.values(): pd.testing.assert_frame_equal(targets, base, check_exact=True)
