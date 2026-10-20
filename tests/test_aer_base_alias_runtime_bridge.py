"""Runtime metadata may change without substituting an actual Base account."""
from copy import deepcopy
import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def case():
    path = Path(__file__).parents[1]/'tools/research/native-resume-20261020/aer_original_native_pool_Root_only.py'
    sp = importlib.util.spec_from_file_location('aer_alias_bridge_test',path)
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    old, new, provider = {'engine.py':'same','delivery.py':'old'}, {'engine.py':'same','delivery.py':'new','zero.py':'new'}, 'a'*64
    ni = {'engine':'original','initial_cash':50000.,'cost':1.,'delay':1,'targets':'frozen',
          'sources':{'market':'original'},'account_window':{'start':'2024-01-02','end':'2024-12-31'},
          'computation_files':{**old,'provider':provider}}
    expected = {'base:candidate': {'native_role':'reverse','prepared_identity':ni}}
    actual = deepcopy(expected)
    actual['base:candidate']['prepared_identity']['computation_files'] = {**new,'provider':provider}
    return m,actual,expected,dict(old_runtime=old,new_runtime=new,provider_sha=provider)


def test_only_explicit_whole_runtime_bridge_is_accepted(case):
    module,actual,expected,bridge = case
    module.check_base_alias_metadata(actual,expected,**bridge)
    with pytest.raises(AssertionError): module.check_base_alias_metadata(actual,expected)
    module.check_base_alias_metadata(expected,expected)


@pytest.mark.parametrize('change',['native_role','capital','capital_type','cost','targets','source','window','provider','extra_runtime','old_runtime'])
def test_alias_runtime_bridge_rejects_any_other_change(case,change):
    module,actual,expected,bridge=case
    row=actual['base:candidate']; ni=row['prepared_identity']
    if change=='native_role': row['native_role']='control'
    elif change=='capital': ni['initial_cash']=100000.
    elif change=='capital_type': ni['initial_cash']=50000
    elif change=='cost': ni['cost']=2.
    elif change=='targets': ni['targets']='replacement'
    elif change=='source': ni['sources']['market']='changed'
    elif change=='window': ni['account_window']['end']='2026-01-01'
    elif change=='provider': ni['computation_files']['provider']='b'*64
    elif change=='extra_runtime': ni['computation_files']['unexpected.py']='extra'
    else: expected['base:candidate']['prepared_identity']['computation_files']['delivery.py']='wrong-old'
    with pytest.raises(AssertionError): module.check_base_alias_metadata(actual,expected,**bridge)
