"""Regression for FSTA's frozen month-end calendar, not a fixed 21-session gap."""
from types import SimpleNamespace
import pandas as pd
import pytest
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import EvidenceError


def case():
    calendar=pd.bdate_range('2024-01-02','2024-06-11')
    calendar=calendar.difference(pd.bdate_range('2024-02-09','2024-02-16'))
    monthly=pd.DatetimeIndex(calendar.to_series().groupby(calendar.to_period('M')).last())
    dates=monthly[monthly < calendar[-2]]
    source=pd.DataFrame({'formation_date':list(monthly),'ts_code':'A','target_weight':1.})
    adapter=SimpleNamespace(lane='financial_sector_tactical_allocation',sources={'fsta':'a'*64},
        snapshot=SimpleNamespace(identity='a'*64,table=lambda name:source.copy()))
    targets=pd.DataFrame({'formation_date':dates,'ts_code':'A','target_weight':1.})
    details={'decisions':dates,'receipt':targets[['formation_date']].copy(),
        'implementation':{'version':2,'signal_start':str(dates[0].date()),
                          'required_instruments':['A'],'participation':{'A':'holding'}}}
    return adapter,targets,details,calendar,{'assets':['A'],'max_gross':1.,'holding_sessions':[21,21]},source


def test_native_fsta_exact_month_ends_keep_holiday_lengths_and_drop_partial_month():
    adapter,targets,details,calendar,constraints,_=case()
    result=prepare_check(adapter,targets,details,calendar,constraints)
    assert result['decision_dates']==[str(d.date()) for d in details['decisions']]
    assert result['native_monthly_schedule']['source_identity']=='a'*64
    assert result['native_monthly_schedule']['formations']==5
    assert result['declaration']==details['implementation']


@pytest.mark.parametrize('change',['off_month_end','skipped_month','extra_partial_month',
    'changed_source_dates','missing_source','source_identity','unlisted_asset','legacy'])
def test_native_monthly_exception_rejects_changed_or_unproven_schedule(change):
    adapter,targets,details,calendar,constraints,source=case()
    dates=details['decisions']
    if change=='off_month_end': dates=pd.DatetimeIndex([dates[0],dates[1]-pd.Timedelta(days=1),*dates[2:]])
    elif change=='skipped_month': dates=dates.delete(1)
    elif change=='extra_partial_month': dates=dates.append(pd.DatetimeIndex([calendar[-1]]))
    elif change=='changed_source_dates': source.loc[1,'formation_date']=pd.Timestamp(source.loc[1,'formation_date'])-pd.Timedelta(days=1)
    elif change=='missing_source': del adapter.snapshot
    elif change=='source_identity': adapter.sources['fsta']='b'*64
    elif change=='unlisted_asset': targets['ts_code']='BANK'
    elif change=='legacy':
        details['implementation'].pop('version');details['implementation'].pop('participation')
    if change in ('off_month_end','skipped_month','extra_partial_month'):
        details['decisions']=dates
        targets=pd.DataFrame({'formation_date':dates,'ts_code':'A','target_weight':1.})
    with pytest.raises(EvidenceError): prepare_check(adapter,targets,details,calendar,constraints)


def test_monthly_metadata_cannot_mask_missing_real_target():
    adapter,targets,details,calendar,constraints,_=case()
    with pytest.raises(EvidenceError,match='target'):
        prepare_check(adapter,targets.drop(index=1),details,calendar,constraints)


def test_other_lanes_do_not_inherit_fsta_calendar_semantics():
    adapter,targets,details,calendar,constraints,_=case()
    adapter.lane='adaptive_etf_rotation'
    with pytest.raises(EvidenceError,match='cadence'):
        prepare_check(adapter,targets,details,calendar,constraints)


def test_independent_cohort_uses_only_its_native_month_ends_from_full_history():
    adapter,targets,details,calendar,constraints,source=case()
    full=pd.concat([pd.DataFrame({'formation_date':pd.to_datetime(['2023-11-30','2023-12-29']),
                                 'ts_code':'A','target_weight':1.}),source],ignore_index=True)
    adapter.snapshot.table=lambda name:full.copy()
    result=prepare_check(adapter,targets,details,calendar,constraints)
    assert result['native_monthly_schedule']['formations']==5
    full.loc[full.formation_date.eq(pd.Timestamp('2024-02-29')),'formation_date']=pd.Timestamp('2024-02-28')
    with pytest.raises(EvidenceError,match='native FSTA source'):
        prepare_check(adapter,targets,details,calendar,constraints)
