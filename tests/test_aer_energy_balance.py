import numpy as np
import pandas as pd

from aer_energy_balance_provider import BOND, EQUITY, FIELD, generate, signal


def fixture():
    dates = pd.bdate_range('2021-01-04', periods=180)
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(209)
    returns = pd.DataFrame(rng.normal(0., [.014, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    clocks = pd.date_range('2021-01-01 13:00', periods=30, freq='7D')
    releases = pd.DataFrame({'available_at': clocks,
        'release_date': (clocks-pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
        'data_week': (clocks-pd.Timedelta(days=6)).strftime('%Y-%m-%d'),
        'source_sha256': [f'fixture-{i}' for i in range(30)], 'schema': 'pre_transfers',
        FIELD: np.where(np.arange(30)%2, 500., -500.), 'supplied_total': np.nan})
    return base, returns, observed, releases


def test_published_flow_zero_tied_releases_and_control_information_deletion():
    base, returns, observed, releases = fixture()
    tie = releases.iloc[:2].copy(); tie.available_at = tie.available_at.max()
    assert signal(tie.iloc[::-1])['energy_fraction'] == 0.  # Latest data week wins independent of input order.
    assert signal(tie.iloc[::-1])['source_data_week'] == tie.data_week.max()
    zero = releases.iloc[:1].copy(); zero[FIELD] = 0.
    assert signal(zero)['energy_fraction'] == 0.
    releases.loc[18, 'available_at'] = releases.loc[19, 'available_at']
    original, receipt = generate(base, returns, observed, releases)
    changed = releases.copy(); changed[FIELD] *= -1; changed.supplied_total = 1.e12
    alternative, _ = generate(base, returns, observed, changed)
    pd.testing.assert_frame_equal(original['fixed_energy'], alternative['fixed_energy'], check_exact=True)
    assert (original['information']-alternative['information']).abs().to_numpy().max() > .01
    tied = receipt.loc[receipt.source_available_at.eq(releases.loc[19, 'available_at'])]
    assert len(tied) > 0 and tied.source_data_week.eq(releases.loc[19, 'data_week']).all()


def test_future_prefix_and_expired_missing_or_unpublished_inputs_keep_base():
    base, returns, observed, releases = fixture(); original, receipt = generate(base, returns, observed, releases)
    cutoff = pd.Timestamp('2021-06-18')
    changed = releases.copy(); changed.loc[changed.available_at >= cutoff, FIELD] *= -1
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
    for broken in [releases.assign(**{FIELD: np.nan}), releases.assign(available_at=releases.available_at+pd.Timedelta(days=1000))]:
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
