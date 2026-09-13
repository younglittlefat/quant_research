from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from trend_history_targets import equal_gross_targets


def test_equal_gross_control_cannot_fund_a_future_listing():
    dates=pd.to_datetime(['2020-08-14','2020-08-21','2020-08-28'])
    weights=pd.DataFrame({'A':[.6,.2,0.],'B':[0.,.4,0.]},index=dates)
    available=pd.DataFrame({'A':[True,True,True],'B':[False,True,True]},index=dates)
    actual=equal_gross_targets(weights,available)
    expected=pd.DataFrame({'A':[.6,.3,0.],'B':[0.,.3,0.]},index=dates)
    pd.testing.assert_frame_equal(actual,expected)
    altered=available.copy();altered.loc[dates[-1],'B']=False
    pd.testing.assert_series_equal(equal_gross_targets(weights,altered).iloc[0],actual.iloc[0])
