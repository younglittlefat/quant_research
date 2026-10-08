"""Actual-calendar regression for late-start derived statistics; no funds/central state."""
import pandas as pd
import pytest
from quant_research.continuity.period_coverage import analyze
from quant_research.core.experiment import canonical_hash


def calendar_plan(end='2026-09-30', holidays=()):
    sessions=pd.bdate_range('2020-01-02',end).difference(pd.DatetimeIndex(holidays))
    sessions=sessions[~((sessions.month==1)&(sessions.day==1))]
    plan={'sessions':sessions.strftime('%Y-%m-%d').tolist(), 'as_of':end+'T16:01:00+08:00',
          'regimes':[{'id':'all','start':'2020-01-02','end':end}]}
    return {**plan,'plan_sha256':canonical_hash(plan)}


def derive(plan,start,end=None,omit=()):
    dates=pd.DatetimeIndex(plan['sessions']);dates=dates[(dates>=start)&(dates<=end if end else True)]
    dates=dates.difference(pd.DatetimeIndex(omit))
    daily=pd.DataFrame({'trade_date':dates,'daily_return':0.,'open_nav_cny':100000.,'cash_available_at_open_cny':100000.})
    return analyze({'daily_equity':daily},{'initial_cash':100000.},plan)['periods']


def test_late_continuous_gets_complete_windows_and_partial_edge_years():
    out=derive(calendar_plan(),'2020-11-16')
    twelve=[k for k in out if k.startswith('rolling_12m_')]
    thirtysix=[k for k in out if k.startswith('rolling_36m_')]
    assert len(twelve)==59 and twelve[0]=='rolling_12m_2021-11-30'
    assert len(thirtysix)==35 and thirtysix[0]=='rolling_36m_2023-11-30'
    assert out['year_2020']['partial_calendar_year']
    assert out['year_2026']['partial_calendar_year']
    assert not out['year_2021']['partial_calendar_year']


def test_missing_interior_session_invalidates_only_affected_windows():
    plan=calendar_plan();out=derive(plan,'2020-11-16',omit=['2023-12-20'])
    assert 'rolling_12m_2023-11-30' in out
    assert 'rolling_12m_2023-12-29' not in out
    assert 'rolling_36m_2023-12-29' not in out
    assert 'rolling_12m_2024-12-31' in out
    assert out['year_2023']['partial_calendar_year']
    missing_end=derive(plan,'2020-11-16',omit=['2023-12-29'])
    assert not any(k.startswith(('rolling_12m_2023-12','rolling_36m_2023-12')) for k in missing_end)


@pytest.mark.parametrize('start,end',[('2021-01-04','2021-12-31'),('2021-02-03','2021-12-30')])
def test_short_late_or_annual_account_does_not_invent_twelve_months(start,end):
    out=derive(calendar_plan(),start,end)
    assert not any(k.startswith(('rolling_12m_','rolling_36m_')) for k in out)
    assert out['year_2021']['partial_calendar_year']==(start!='2021-01-04')


def test_spring_festival_boundary_requires_actual_prior_session_anchor():
    holidays=pd.date_range('2020-01-24','2020-02-02').tolist()+pd.date_range('2021-02-11','2021-02-17').tolist()
    plan=calendar_plan(holidays=holidays)
    anchored=derive(plan,'2020-01-23')
    unanchored=derive(plan,'2020-02-03')
    # End2021-01-29 minus12 calendar months is during the2020 holiday.
    assert 'rolling_12m_2021-01-29' in anchored
    assert 'rolling_12m_2021-01-29' not in unanchored
    assert 'rolling_12m_2021-02-26' in unanchored


def test_account_ending_before_plan_year_end_is_partial():
    out=derive(calendar_plan(),'2021-01-04','2022-06-30')
    assert not out['year_2021']['partial_calendar_year']
    assert out['year_2022']['partial_calendar_year']
