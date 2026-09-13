"""Synthetic joint release clocks, funding-state deletion and risk invariants."""
from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from quant_research.core.experiment import EvidenceError
from aer_external_buffer_provider import EQUITY, BOND, signal, generate


def fixture():
    dates = pd.bdate_range('2021-01-01', '2021-11-30')
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(214)
    returns = pd.DataFrame(rng.normal(0., [.02, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns); rows = []
    for i, quarter in enumerate(pd.period_range('2020Q3', '2021Q3', freq='Q')):
        bop = (quarter.end_time.normalize()+pd.Timedelta(days=70, hours=20)).tz_localize('Asia/Shanghai')
        iip = bop+pd.Timedelta(days=1)
        rows.append({'quarter': str(quarter), 'bop_available_at': bop, 'iip_available_at': iip, 'available_at': iip,
            'bop_release_at': bop-pd.Timedelta(hours=3), 'iip_release_at': iip-pd.Timedelta(hours=3),
            'bop_original_sha256': 'fixture-bop-'+str(quarter), 'iip_original_sha256': 'fixture-iip-'+str(quarter),
            'iip_r18': 100.+i*10., 'iip_r45': 300.})
    return base, returns, observed, rows


def test_joint_release_order_age_and_scale():
    _, _, _, rows = fixture(); record = deepcopy(rows[1]); clock = record['available_at']
    assert signal(rows, record['bop_available_at'])['source_period'] == rows[0]['quarter']
    assert signal(rows, clock-pd.Timedelta(nanoseconds=1))['source_period'] == rows[0]['quarter']
    assert signal(rows[::-1], clock)['source_period'] == record['quarter']
    assert signal([record], clock+pd.Timedelta(days=121)) is None
    p = signal([record], clock)['information_fraction']; record['iip_r18'] *= 10000; record['iip_r45'] *= 10000
    assert signal([record], clock)['information_fraction'] == p
    for value in [-1., float('nan'), float('inf')]:
        bad = deepcopy(record); bad['iip_r18'] = value
        with pytest.raises(EvidenceError): signal([bad], clock)
    record['iip_r18'] = record['iip_r45'] = 0.; assert signal([record], clock)['information_fraction'] == .5


def test_information_deletion_and_future_noninterference():
    base, returns, observed, rows = fixture(); targets, _ = generate(base, returns, observed, rows)
    changed = deepcopy(rows)
    for row in changed: row['iip_r18'], row['iip_r45'] = row['iip_r45'], row['iip_r18']
    altered, _ = generate(base, returns, observed, changed)
    pd.testing.assert_frame_equal(targets['fixed_bank'], altered['fixed_bank'], check_exact=True)
    assert abs((targets['information']-altered['information']).to_numpy()).max() > .01
    cutoff = pd.Timestamp('2021-08-01', tz='Asia/Shanghai'); future = deepcopy(rows)
    for row in future:
        if row['available_at'] >= cutoff: row['iip_r18'] *= 1000.
    later = returns.copy(); later.loc['2021-08-01':] *= 10
    changed, _ = generate(base, later, observed, future)
    for role in targets: pd.testing.assert_frame_equal(targets[role].loc[:'2021-07-31'], changed[role].loc[:'2021-07-31'], check_exact=True)


def test_independent_risk_limits_and_missing_market_fallback():
    base, returns, observed, rows = fixture(); targets, _ = generate(base, returns, observed, rows)
    for weights in targets.values():
        pd.testing.assert_frame_equal(weights.iloc[:62], base.iloc[:62], check_exact=True)
        assert weights.min().min() >= 0 and weights.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            covariance = np.cov(returns.loc[:date].tail(63).to_numpy(), rowvar=False, ddof=1)
            a = weights.loc[date].to_numpy(); b = base.loc[date].to_numpy(); assert a@covariance@a <= b@covariance@b+1e-12
    absent = observed.copy(); absent.loc[base.index[80], EQUITY] = False
    fallback, _ = generate(base, returns, absent, rows)
    for weights in fallback.values(): pd.testing.assert_frame_equal(weights.iloc[80:143], base.iloc[80:143], check_exact=True)
    inconsistent = deepcopy(rows); inconsistent[0]['available_at'] -= pd.Timedelta(days=1)
    with pytest.raises(EvidenceError): generate(base, returns, observed, inconsistent)
