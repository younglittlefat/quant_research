import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from trend_capital_admission import assert_economic_parity
from quant_research.core.experiment import EvidenceError


def tables():
    return {'targets':pd.DataFrame({'formation_date':['2020-01-02']*2,
        'ts_code':['B','A'],'target_weight':[.2,.3]}),
        'fills':pd.DataFrame({'cash':[10000.,9975.]})}


def test_persisted_json_target_key_order_is_not_economic_change():
    old=tables();new={k:v.copy() for k,v in old.items()}
    new['targets']=new['targets'].iloc[::-1].reset_index(drop=True)
    assert_economic_parity(new,old)


@pytest.mark.parametrize('change',['weight','duplicate','fill'])
def test_key_alignment_rejects_numeric_or_ledger_changes(change):
    old=tables();new={k:v.copy() for k,v in old.items()}
    if change=='weight':new['targets'].loc[0,'target_weight']+=1e-12
    elif change=='duplicate':new['targets'].loc[0,'ts_code']='A'
    else:new['fills']=new['fills'].iloc[::-1].reset_index(drop=True)
    with pytest.raises((AssertionError,EvidenceError)):
        assert_economic_parity(new,old)
