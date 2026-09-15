import numpy as np
import pandas as pd

from aer_claims_provider import BOND, EQUITY, generate, signal


def fixture():
    dates = pd.bdate_range('2021-01-04', periods=180)
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(208)
    returns = pd.DataFrame(rng.normal(0., [.012, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    clocks = pd.date_range('2021-01-01 13:00', periods=30, freq='7D')
    current = 200000.+np.arange(30)*1000.
    change = np.where(np.arange(30)%2, 500., -500.)
    releases = pd.DataFrame({'available_at': clocks,
        'release_date': (clocks-pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
        'initial_week_end': (clocks-pd.Timedelta(days=5)).strftime('%Y-%m-%d'),
        'source_sha256': [f'fixture-{i}' for i in range(30)],
        'initial_ma4_sa_current': current, 'initial_ma4_sa_prior': current-change,
        'initial_ma4_sa_change': change})
    return base, returns, observed, releases


def test_own_report_change_and_control_information_deletion():
    base, returns, observed, releases = fixture()
    assert signal(releases.iloc[:3])['us_fraction'] == 1.  # Own change declines despite increasing cross-vintage levels.
    zero = releases.iloc[:1].copy(); zero.initial_ma4_sa_change = 0.
    assert signal(zero)['us_fraction'] == 0.
    original, _ = generate(base, returns, observed, releases)
    changed = releases.copy(); changed.initial_ma4_sa_change *= -1
    changed.initial_ma4_sa_prior = changed.initial_ma4_sa_current-changed.initial_ma4_sa_change
    alternative, _ = generate(base, returns, observed, changed)
    pd.testing.assert_frame_equal(original['fixed_us'], alternative['fixed_us'], check_exact=True)
    assert (original['information']-alternative['information']).abs().to_numpy().max() > .01


def test_future_prefix_and_stale_or_missing_inputs_keep_base():
    base, returns, observed, releases = fixture(); original, receipt = generate(base, returns, observed, releases)
    cutoff = pd.Timestamp('2021-06-18')
    changed = releases.copy(); changed.loc[changed.available_at >= cutoff, 'initial_ma4_sa_change'] *= -1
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
    broken = releases.copy(); broken.initial_ma4_sa_change = np.nan
    fallback, _ = generate(base, returns, observed, broken)
    for targets in fallback.values(): pd.testing.assert_frame_equal(targets, base, check_exact=True)


def test_individual_risk_gross_and_required_component_observation():
    base, returns, observed, releases = fixture(); outputs, _ = generate(base, returns, observed, releases)
    for targets in outputs.values():
        assert targets.min().min() >= 0 and targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy(); a = targets.loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert a@cov@a <= b@cov@b+1e-12
    absent = observed.copy(); absent.loc[base.index[80], EQUITY] = False
    fallback, _ = generate(base, returns, absent, releases)
    for targets in fallback.values():
        pd.testing.assert_frame_equal(targets.iloc[80:143], base.iloc[80:143], check_exact=True)
