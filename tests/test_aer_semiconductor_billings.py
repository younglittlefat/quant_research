"""Causal-clock, common-control and risk contract tests using synthetic data only."""
from copy import deepcopy

import numpy as np
import pandas as pd

from aer_semiconductor_billings_provider import BOND, EQUITY, FIELD, generate, signal


def fixture():
    dates = pd.bdate_range('2021-01-01', '2021-11-30')
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(210)
    returns = pd.DataFrame(rng.normal(0., [.02, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    records = [{'period': str(period), 'available_at': (period.end_time.normalize()+pd.Timedelta(days=5, hours=16)).tz_localize('UTC').isoformat(),
        'source_sha256': 'fixture-'+str(period), 'values': {FIELD: str(40+i%2)}}
        for i, period in enumerate(pd.period_range('2020-12', '2021-10', freq='M'))]
    return base, returns, observed, records


def test_two_original_clocks_consecutive_months_and_zero_state():
    _, _, _, records = fixture(); a = deepcopy(records[:3])
    clock = pd.Timestamp(a[-1]['available_at'])
    assert signal(a, clock-pd.Timedelta(nanoseconds=1))['source_period'] == '2021-01'
    assert signal(a, clock)['source_period'] == '2021-02'
    a[1]['available_at'] = (clock+pd.Timedelta(days=2)).isoformat()
    # Latest month cannot skip its missing predecessor or reuse an older pair.
    assert signal(a, clock) is None
    assert signal(a, clock+pd.Timedelta(days=2))['source_period'] == '2021-02'
    a[2]['values'][FIELD] = a[1]['values'][FIELD]
    selected = signal(a, clock+pd.Timedelta(days=2))
    assert selected['reported_level_change_billions'] == 0 and selected['semiconductor_fraction'] == 0
    assert signal([a[0], a[2]], clock+pd.Timedelta(days=2)) is None


def test_information_deletion_and_future_prefix_are_independent():
    base, returns, observed, records = fixture(); outputs, receipt = generate(base, returns, observed, records)
    inverse = deepcopy(records)
    for row in inverse:
        row['values'][FIELD] = str(100-float(row['values'][FIELD]))
        row['ignored_printed_prior_or_growth'] = 1e12
    flipped, _ = generate(base, returns, observed, inverse)
    pd.testing.assert_frame_equal(outputs['fixed_semiconductor'], flipped['fixed_semiconductor'], check_exact=True)
    assert (outputs['information']-flipped['information']).abs().to_numpy().max() > .01
    future = deepcopy(records); cutoff = pd.Timestamp('2021-08-01', tz='UTC')
    for row in future:
        if pd.Timestamp(row['available_at']) >= cutoff:
            row['values'][FIELD] = '1000'
    altered = returns.copy(); altered.loc['2021-08-01':] *= 10
    seen = observed.copy(); seen.loc['2021-08-01':, EQUITY] = False
    changed, _ = generate(base, altered, seen, future)
    for role in outputs:
        pd.testing.assert_frame_equal(outputs[role].loc[:'2021-07-31'], changed[role].loc[:'2021-07-31'], check_exact=True)
    active = receipt.loc[~receipt.warmup_base_fallback]
    assert (active.source_available_at <= active.cutoff).all() and (active.prior_available_at <= active.cutoff).all()
    assert active.source_available_at.dt.tz is not None
    # The release at16:00UTC is midnight in China and cannot enter that China's prior23:59.
    assert receipt.set_index('formation_date').loc['2021-07-05', 'source_period'] == '2021-05'
    assert receipt.set_index('formation_date').loc['2021-07-06', 'source_period'] == '2021-06'


def test_independent_risk_caps_and_missing_components_keep_base():
    base, returns, observed, records = fixture(); outputs, _ = generate(base, returns, observed, records)
    for targets in outputs.values():
        pd.testing.assert_frame_equal(targets.iloc[:62], base.iloc[:62], check_exact=True)
        assert targets.min().min() >= 0 and targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy(); a = targets.loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert a@cov@a <= b@cov@b+1e-12
    absent = observed.copy(); absent.loc[base.index[80], EQUITY] = False
    fallback, _ = generate(base, returns, absent, records)
    for targets in fallback.values():
        pd.testing.assert_frame_equal(targets.iloc[80:143], base.iloc[80:143], check_exact=True)
    invalid = deepcopy(records)
    for row in invalid:
        row['values'][FIELD] = 'NaN'
    fallback, _ = generate(base, returns, observed, invalid)
    for targets in fallback.values():
        pd.testing.assert_frame_equal(targets, base, check_exact=True)
