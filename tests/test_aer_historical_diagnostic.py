from copy import deepcopy
import pytest
from quant_research.continuity.workflow import classify, counts
from quant_research.core.experiment import EvidenceError

def test_fresh_cohort_keeps_signal_warmup_but_resets_receipt_index():
    import importlib.util
    from pathlib import Path
    import pandas as pd
    from types import SimpleNamespace
    spec=importlib.util.spec_from_file_location('historical_repair',Path(__file__).parents[1]/'tools/aer_historical_cohorts_recovery.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    dates=pd.date_range('2023-12-29',periods=5)
    weights=pd.DataFrame({'ETF':[.1,.2,.3,.4,.5]},index=dates)
    adapter=SimpleNamespace(quotes={'close':weights.copy()},dividends=pd.DataFrame(columns=['record_date']),splits=[])
    p={'sessions':dates,'targets':weights,'adapter':adapter,
       'details':{'decisions':dates,'receipt':pd.DataFrame({'formation_date':dates,'state':[1,2,3,4,5]})}}
    q=module.subset(p,'2024-01-01')
    assert q['details']['receipt'].index.equals(pd.RangeIndex(2))
    assert q['details']['receipt'].state.tolist()==[4,5]
    assert p['details']['receipt'].state.tolist()==[1,2,3,4,5]

def test_historical_diagnostic_requires_exact_authorization_and_cannot_promote():
    p={'kind':'diagnostic','stage':'historical_diagnostic','parent_trials':['OLD'],
       'protocol_ref':{'path':'protocol','sha256':'abc'}}
    m={'purpose':'research','historical_diagnostic_policy':{
       'authorization_ref':{'path':'auth','sha256':'def'},
       'protocol_ref':p['protocol_ref'],'parent_trials':['OLD']}}
    assert classify(p,m)['stage']=='historical_diagnostic'
    for bad in [{**p,'kind':'replay'},{**p,'parent_trials':['NEW']},{**p,'protocol_ref':{}}]:
        with pytest.raises(EvidenceError): classify(bad,m)
    with pytest.raises(EvidenceError): classify(p,{'purpose':'research'})
    t={**p,'trial_id':'T','status':'completed','reflection':{
       k:'present' for k in ['observed','explanation','next_action','memory_application']}}
    c=counts({'trials':{'T':t},'used':{'trials':1}})
    assert c['historical_diagnostic_batches']==1 and c['development_parents']==0
    assert c['full_evaluations']==0 and c['plan_classes']['research']==1
