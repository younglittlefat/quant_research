import importlib.util
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from trend_history_recovery import identifier_summary


def test_nullable_derivative_identifiers_are_summarized_without_changing_rows():
    original=pd.Series(['159901.SZ',None,float('nan'),'IF2406.CFX'])
    unchanged=original.copy()
    assert identifier_summary(original)=={'distinct':2,'nulls':2,'min':'159901.SZ','max':'IF2406.CFX'}
    pd.testing.assert_series_equal(original,unchanged)
    assert identifier_summary(pd.Series([None,None]))=={'distinct':0,'nulls':2,'min':None,'max':None}
