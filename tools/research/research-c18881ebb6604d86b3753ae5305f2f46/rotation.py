"""Descriptive changes to positive-held symbol sets; normalize native date storage."""
import pandas as pd

def count_changes(positions,calendar):
    held=positions.loc[positions.position_after.gt(0)].copy()
    held['trade_date']=pd.to_datetime(held.trade_date)
    sets=held.groupby('trade_date').ts_code.apply(lambda x:tuple(sorted(set(x))))
    aligned=sets.reindex(pd.DatetimeIndex(pd.to_datetime(calendar)),fill_value=())
    return int((aligned!=aligned.shift()).iloc[1:].sum())
