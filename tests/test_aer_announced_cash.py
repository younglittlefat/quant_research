"""Synthetic checks for announcement clocks, entitlement boundaries and information deletion."""
from copy import deepcopy
import json
import numpy as np
import pandas as pd
from aer_announced_cash_provider import generate, eligible, required_codes


def fixture():
    dates = pd.bdate_range('2021-01-01', periods=110); codes = ['A', 'B', 'BASE']
    base = pd.DataFrame([ [.1, .1, .8] ]*110, index=dates, columns=codes)
    returns = pd.DataFrame(np.random.default_rng(211).normal(0,.01,(110,3)),index=dates,columns=codes)
    observed = returns.notna()
    schedules = {c:{'conditional_available_at': (dates[65]+pd.Timedelta(hours=16)).tz_localize('Asia/Shanghai').isoformat(),
        'record_date': str(dates[95].date()), 'ex_date': str(dates[96].date())} for c in codes[:2]}
    rows = [{'formation_date': d,'code': c,'schedule_id': c,'share_unit_and_clock_ready': True,'observed_quote': True,
        'cash_to_raw_close': y,'basis_clocks': '[]'} for d in dates[64:99] for c,y in [('A',.02),('B',.06)]]
    return base, returns, observed, pd.DataFrame(rows), schedules, dates


def test_clock_entry_and_same_day_ex_record_boundaries():
    base, _, _, active, schedules, dates = fixture()
    assert eligible(active,schedules,dates,dates[64]).empty
    assert len(eligible(active,schedules,dates,dates[65])) == 2
    assert len(eligible(active,schedules,dates,dates[94])) == 2
    assert eligible(active,schedules,dates,dates[95]).empty
    same = deepcopy(schedules); same['A']['ex_date'] = same['A']['record_date']
    assert eligible(active,same,dates,dates[94]).code.tolist() == ['B']
    assert required_codes(active,schedules,dates,base.index) == ['A','B']


def test_amount_deleted_control_and_future_prefix_causality():
    base, returns, observed, active, schedules, dates = fixture()
    outputs, _ = generate(base,returns,observed,active,schedules,dates)
    flipped = active.copy(); flipped['cash_to_raw_close'] = .08-flipped.cash_to_raw_close
    changed, _ = generate(base,returns,observed,flipped,schedules,dates)
    pd.testing.assert_frame_equal(outputs['equal_announced'],changed['equal_announced'],check_exact=True)
    assert (outputs['information']-changed['information']).abs().to_numpy().max() > .01
    future = active.copy(); future.loc[future.formation_date >= dates[80], 'cash_to_raw_close'] *= 7
    altered = returns.copy(); altered.loc[dates[80]:] *= 10
    next_outputs, _ = generate(base,altered,observed,future,schedules,dates)
    for role in outputs: pd.testing.assert_frame_equal(outputs[role].loc[:dates[79]],next_outputs[role].loc[:dates[79]],check_exact=True)
    single = active.loc[active.code.eq('A')].copy()
    one, _ = generate(base,returns,observed,single,schedules,dates)
    pd.testing.assert_frame_equal(one['information'],one['equal_announced'],check_exact=True)


def test_risk_caps_and_common_observation_fallback():
    base, returns, observed, active, schedules, dates = fixture()
    outputs, _ = generate(base,returns,observed,active,schedules,dates)
    for targets in outputs.values():
        assert targets.min().min() >= 0 and targets.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in dates[62:]:
            cov = returns.loc[:date].tail(63).cov().to_numpy(); a = targets.loc[date].to_numpy(); b = base.loc[date].to_numpy()
            assert a@cov@a <= b@cov@b+1e-12
    missing = observed.copy(); missing.loc[dates[70],'B'] = False
    fallback, _ = generate(base,returns,missing,active,schedules,dates)
    for targets in fallback.values(): pd.testing.assert_frame_equal(targets.loc[dates[70]:dates[94]],base.loc[dates[70]:dates[94]],check_exact=True)
