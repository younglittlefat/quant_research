import pandas as pd
from rotation import count_changes

def test_native_string_dates_count_cash_entry_rotation_and_exit():
 p=pd.DataFrame({'trade_date':['2020-01-02','2020-01-03'],'ts_code':['A','B'],'position_after':[100,100]})
 assert count_changes(p,pd.date_range('2020-01-01',periods=4))==3

def test_cash_and_unchanged_sets_are_not_rotations():
 p=pd.DataFrame({'trade_date':['2020-01-01','2020-01-02'],'ts_code':['A','A'],'position_after':[100,200]})
 assert count_changes(p,pd.date_range('2020-01-01',periods=2))==0
 assert count_changes(p.assign(position_after=0),pd.date_range('2020-01-01',periods=2))==0
