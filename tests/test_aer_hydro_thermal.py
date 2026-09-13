"""Synthetic clock, hydro deletion and independent risk tests, no research evidence."""
from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from quant_research.core.experiment import EvidenceError
from aer_hydro_thermal_provider import EQUITY, BOND, signal, generate


def fixture():
    dates = pd.bdate_range('2021-01-01', '2021-11-30')
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(212)
    returns = pd.DataFrame(rng.normal(0., [.02, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    rows = [{'period': str(p), 'available_at': (p.end_time.normalize()+pd.Timedelta(days=17, hours=10)).tz_localize('Asia/Shanghai').isoformat(),
        'source_ref': {'sha256': 'fixture-'+str(p)}, 'growth_percent': {'火电': '5', '水电': str((-1)**i*10)}}
        for i, p in enumerate(pd.period_range('2020-11', '2021-10', freq='M'))]
    return base, returns, observed, rows


def test_release_boundary_and_zero_are_not_backdated():
    _, _, _, rows = fixture(); clock = pd.Timestamp(rows[1]['available_at'])
    assert signal(rows, clock-pd.Timedelta(nanoseconds=1))['source_period'] == rows[0]['period']
    assert signal(rows, clock)['source_period'] == rows[1]['period']
    assert signal(rows, pd.Timestamp(rows[0]['available_at'])-pd.Timedelta(days=1)) is None
    row = deepcopy(rows[1]); row['growth_percent']['水电'] = '0'
    assert signal([row], clock)['information_fraction'] == 0 and signal([row], clock)['thermal_only_fraction'] == 1
    row['growth_percent'].update({'水电': '-1', '火电': '0'})
    assert signal([row], clock)['information_fraction'] == signal([row], clock)['thermal_only_fraction'] == 0
    row['growth_percent']['火电'] = 'NaN'
    with pytest.raises(EvidenceError): signal([row], clock)


def test_hydro_deletion_and_future_changes_cannot_leak():
    base, returns, observed, rows = fixture(); targets, _ = generate(base, returns, observed, rows)
    changed = deepcopy(rows)
    for r in changed: r['growth_percent']['水电'] = str(-float(r['growth_percent']['水电']))
    flipped, _ = generate(base, returns, observed, changed)
    pd.testing.assert_frame_equal(targets['thermal_only'], flipped['thermal_only'], check_exact=True)
    assert np.abs((targets['information']-flipped['information']).to_numpy()).max() > .01
    cutoff = pd.Timestamp('2021-08-01', tz='Asia/Shanghai')
    future = deepcopy(rows)
    for r in future:
        if pd.Timestamp(r['available_at']) >= cutoff: r['growth_percent'] = {'水电': '1000', '火电': '-1000'}
    altered = returns.copy(); altered.loc['2021-08-01':] *= 10
    future_targets, _ = generate(base, altered, observed, future)
    for role in targets: pd.testing.assert_frame_equal(targets[role].loc[:'2021-07-31'], future_targets[role].loc[:'2021-07-31'], check_exact=True)


def test_each_role_caps_risk_and_missing_observation_keeps_base():
    base, returns, observed, rows = fixture(); targets, _ = generate(base, returns, observed, rows)
    for w in targets.values():
        pd.testing.assert_frame_equal(w.iloc[:62], base.iloc[:62], check_exact=True)
        assert w.min().min() >= 0 and w.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov = np.cov(returns.loc[:date].tail(63).to_numpy(), rowvar=False, ddof=1)
            a = w.loc[date].to_numpy(); b = base.loc[date].to_numpy(); assert a@cov@a <= b@cov@b+1e-12
    absent = observed.copy(); absent.loc[base.index[80], EQUITY] = False
    fallback, _ = generate(base, returns, absent, rows)
    for w in fallback.values(): pd.testing.assert_frame_equal(w.iloc[80:143], base.iloc[80:143], check_exact=True)
