import numpy as np
import pandas as pd
import pytest
from quant_research.lanes.etf import align_available
from quant_research.core.experiment import EvidenceError
from quant_research.core.source_audit import cash_sources,etf_sources
from quant_research.markets.cash_account import replay
from quant_research.markets.book import TargetPolicy
from test_accounting import market


def test_publication_after_close_is_not_visible_and_stale_value_expires():
    days=pd.bdate_range('2024-01-02',periods=15)
    f=pd.DataFrame({'available_at':[days[0]+pd.Timedelta(hours=23,minutes=59,seconds=59)],'value':[7.]})
    actual=align_available(f,days,'value')
    assert np.isnan(actual.iloc[0])
    assert actual.iloc[1]==7
    assert np.isnan(actual.iloc[-1])


def test_second_session_execution_stress_preserves_information_lag():
    m=market()
    t=pd.DataFrame({'formation_date':[m.calendar[0]],'ts_code':['000001.SZ'],'target_weight':[.4]})
    r=replay(m,TargetPolicy(t),start=m.calendar[0],end=m.calendar[-1],delay=2)
    first=r['orders'].query('fill_quantity > 0').iloc[0]
    assert first.trade_date==m.calendar[2]
    assert first.formation==m.calendar[0]


def test_source_dividend_and_source_price_mismatch_are_located():
    m=market()
    t=pd.DataFrame({'formation_date':[m.calendar[0]],'ts_code':['000001.SZ'],'target_weight':[.4]})
    r=replay(m,TargetPolicy(t),start=m.calendar[0],end=m.calendar[-1])
    assert cash_sources(r,m)['status']=='passed'
    m.actions[0]['cash_per_share']+=.1
    with pytest.raises(EvidenceError) as caught:cash_sources(r,m)
    assert caught.value.layer=='corporate_action'
    assert 'event' in caught.value.context
