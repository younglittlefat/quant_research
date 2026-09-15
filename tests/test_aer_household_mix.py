"""Synthetic financing signs, source clocks and strict control independence."""
from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from quant_research.core.experiment import EvidenceError
from aer_household_mix_provider import EQUITY, BOND, signal, generate


def fixture():
    dates = pd.bdate_range('2021-01-01', '2021-11-30')
    base = pd.DataFrame({EQUITY: 0., BOND: .7, '510300.SH': .3}, index=dates)
    rng = np.random.default_rng(213)
    returns = pd.DataFrame(rng.normal(0., [.02, .002, .013], (len(dates), 3)), index=dates, columns=base.columns)
    observed = pd.DataFrame(True, index=dates, columns=base.columns)
    rows = [{'month': str(p), 'available_at': (p.end_time.normalize()+pd.Timedelta(days=15, hours=20)).tz_localize('Asia/Shanghai').isoformat(),
        'original_sha256': 'fixture-'+str(p), 'household_total': (-1)**i*100., 'corporate_total': 300., 'basis': 'printed_monthly'}
        for i, p in enumerate(pd.period_range('2020-11', '2021-10', freq='M'))]
    return base, returns, observed, rows


def test_signed_flows_units_and_publication_edge():
    _, _, _, rows = fixture(); row = deepcopy(rows[1]); clock = pd.Timestamp(row['available_at'])
    assert signal(rows, clock-pd.Timedelta(nanoseconds=1))['source_period'] == rows[0]['month']
    assert signal(rows, clock)['source_period'] == row['month']
    assert signal(rows, pd.Timestamp(rows[0]['available_at'])-pd.Timedelta(days=1)) is None
    for h, c, p in [(100, 300, .25), (-100, 300, 0), (100, -300, 1), (-100, -300, .75), (0, 0, .5)]:
        row.update(household_total=h, corporate_total=c); result = signal([row], clock)
        assert result['information_fraction'] == p and result['fixed_bank_fraction'] == .5
        row.update(household_total=h*10000, corporate_total=c*10000)
        assert signal([row], clock)['information_fraction'] == p
    row['household_total'] = float('nan')
    with pytest.raises(EvidenceError): signal([row], clock)


def test_borrower_deletion_and_future_independence():
    base, returns, observed, rows = fixture(); targets, _ = generate(base, returns, observed, rows)
    altered = deepcopy(rows)
    for r in altered: r['household_total'], r['corporate_total'] = r['corporate_total'], r['household_total']
    switched, _ = generate(base, returns, observed, altered)
    pd.testing.assert_frame_equal(targets['fixed_bank'], switched['fixed_bank'], check_exact=True)
    assert abs((targets['information']-switched['information']).to_numpy()).max() > .01
    cutoff = pd.Timestamp('2021-08-01', tz='Asia/Shanghai'); future = deepcopy(rows)
    for r in future:
        if pd.Timestamp(r['available_at']) >= cutoff: r.update(household_total=-100000., corporate_total=0.)
    later = returns.copy(); later.loc['2021-08-01':] *= 10
    changed, _ = generate(base, later, observed, future)
    for role in targets: pd.testing.assert_frame_equal(targets[role].loc[:'2021-07-31'], changed[role].loc[:'2021-07-31'], check_exact=True)


def test_independent_risk_caps_and_missing_observations():
    base, returns, observed, rows = fixture(); targets, _ = generate(base, returns, observed, rows)
    for weights in targets.values():
        pd.testing.assert_frame_equal(weights.iloc[:62], base.iloc[:62], check_exact=True)
        assert weights.min().min() >= 0 and weights.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            cov = np.cov(returns.loc[:date].tail(63).to_numpy(), rowvar=False, ddof=1)
            a = weights.loc[date].to_numpy(); b = base.loc[date].to_numpy(); assert a@cov@a <= b@cov@b+1e-12
    absent = observed.copy(); absent.loc[base.index[80], EQUITY] = False
    fallback, _ = generate(base, returns, absent, rows)
    for weights in fallback.values(): pd.testing.assert_frame_equal(weights.iloc[80:143], base.iloc[80:143], check_exact=True)
