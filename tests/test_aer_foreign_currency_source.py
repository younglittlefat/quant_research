import pandas as pd
import pytest

from aer_foreign_currency_source import extract_fx, monthly_flows


def test_foreign_units_and_explicit_monthly_flow_beside_ytd():
    raw = '''<p>本外币贷款余额186.44万亿元。外币贷款余额9167亿美元。
    一季度外币贷款增加495亿美元。3月份，外币贷款增加18亿美元。
    三、存款 本外币存款余额227.21万亿元。外币存款余额1.02万亿美元。
    一季度外币存款增加675亿美元。3月份，外币存款减少49亿美元。四、市场</p>'''
    row, _ = extract_fx(raw, '2021-03')
    assert row['loan_balance']==9167 and row['deposit_balance']==10200
    assert (row['loan_monthly'],row['loan_ytd'])==(18,495)
    assert (row['deposit_monthly'],row['deposit_ytd'])==(-49,675)
    later = '''<p>四、存款。外币存款余额1.16万亿美元。前五个月外币存款增加1032亿美元。
    五、贷款。外币贷款余额5532亿美元。前五个月外币贷款增加82亿美元。六、市场</p>'''
    row, _ = extract_fx(later, '2026-05')
    assert row['loan_ytd']==82 and row['deposit_ytd']==1032 and row['loan_monthly'] is None
    with pytest.raises(AssertionError,match='period'): extract_fx(later,'2026-06')
    with pytest.raises(AssertionError,match='balance'): extract_fx(later.replace('5532亿美元','5532亿元'),'2026-05')


def frame():
    rows=[]
    for month,monthly,ytd in [('2021-03',18,495),('2021-04',66,None),('2021-05',40,None),('2021-06',None,620),('2021-07',None,700)]:
        at=pd.Period(month,'M').end_time.normalize()+pd.Timedelta(days=12,hours=20)
        row={'month':month,'release_at':at,'available_at':at,'original_sha256':month,
             'loan_balance':9000.,'deposit_balance':10000.}
        for field in ['loan','deposit']:row.update({field+'_monthly':monthly,field+'_ytd':ytd})
        rows.append(row)
    return pd.DataFrame(rows)


def test_ytd_seeds_after_coprinted_monthly_and_future_changes_cannot_backfill():
    data=frame();result,lineage=monthly_flows(data)
    empty,empty_lineage=monthly_flows(data.iloc[:0])
    assert empty.empty and 'loan_change' in empty and empty_lineage==[]
    assert result.loan_change.tolist()==[18,66,40,19,80]
    assert next(r for r in lineage if r['month']=='2021-06' and r['field']=='loan_change')['source_sha256']==['2021-03','2021-04','2021-05','2021-06']
    changed=data.copy();changed.loc[changed.month.ge('2021-06'),['loan_ytd','deposit_ytd']]=1000.
    future,_=monthly_flows(changed)
    pd.testing.assert_frame_equal(result.iloc[:3],future.iloc[:3])
    gap,_=monthly_flows(data.loc[data.month.ne('2021-05')])
    assert pd.isna(gap.loc[gap.month.eq('2021-06'),'loan_change']).all()
    assert gap.loc[gap.month.eq('2021-07'),'loan_change'].iloc[0]==80
    # Original printed monthly values are not replaced by YTD-derived values.
    changed=data.copy();changed.loc[0,'loan_ytd']=500
    revised,_=monthly_flows(changed)
    assert revised.loan_change.tolist()==[18,66,40,14,80]


def test_institution_qualifier_does_not_hide_real_2022_november_fields():
    raw='''<p>11月末，金融机构外币贷款余额7690亿美元。同比下降19%。
    当月金融机构外币贷款减少205亿美元。三、存款。11月末，金融机构外币存款余额8621亿美元。
    当月金融机构外币存款减少20亿美元。四、市场</p>'''
    row,_=extract_fx(raw,'2022-11')
    assert row['loan_monthly']==-205 and row['deposit_monthly']==-20
    assert row['loan_balance']==7690 and row['deposit_balance']==8621
