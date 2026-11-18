from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, write_json, read_json, file_hash
from quant_research.adapters.market_inputs import stock_actions
from quant_research.core.admission import DecisionClock, allocation_feasibility, memory_admission
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research.lanes.definitions import experiments
from quant_research.lanes.etf import align_available
from quant_research.runner import run_campaign


@pytest.mark.parametrize('damage', ['manifest', 'table', 'corruption', 'role', 'manifest_schema'])
def test_completed_checkpoint_never_succeeds_with_missing_evidence(tmp_path, damage):
    design=replace(experiments('adaptive_etf_rotation')[0],lane='fixture',item_id='fixture-1',formula_key='fixture',formula='fixture')
    adapter=SimpleNamespace(lane='fixture',specs=[design],keys=['x'],sources={'fixture':'source'},is_fire=False,initial_cash=50000.)
    run_campaign(adapter,tmp_path,limit=0,engineering_fixture=True)
    plan=read_json(tmp_path/'fixture/plan.json')
    cache=RunStore(tmp_path/'_accounts');identity={'fixture':1};aid=canonical_hash(identity)
    cache.save_account(aid,{'daily_equity':pd.DataFrame({'nav':[50000.]})},identity,{'status':'passed'})
    folder=tmp_path/'_accounts/accounts'/aid
    ref={'account_id':aid,'identity':identity,'manifest_sha256':file_hash(folder/'manifest.json')}
    refs={role:dict(ref) for role in plan['roles']}
    if damage=='manifest':(folder/'manifest.json').unlink()
    elif damage=='table':(folder/'daily_equity.parquet').unlink()
    elif damage=='corruption':(folder/'daily_equity.parquet').write_bytes(b'corrupt')
    elif damage=='role':refs.pop('control')
    else:
        manifest=read_json(folder/'manifest.json');manifest['tables']['daily_equity']['rows']=2
        write_json(folder/'manifest.json',manifest)
    write_json(tmp_path/'fixture/items/fixture-1/result.json',{'plan_id':canonical_hash(plan),'accounts':refs,'status':'completed'})
    with pytest.raises(EvidenceError):run_campaign(adapter,tmp_path,engineering_fixture=True)
    delivery = read_json(tmp_path/'fixture/delivery-summary.json')
    assert delivery['planned'] == 1 and delivery['completed'] == 0


def test_new_campaign_direct_call_cannot_bypass_memory(tmp_path):
    adapter=SimpleNamespace(lane='adaptive_etf_rotation',specs=experiments('adaptive_etf_rotation'),keys=[],sources={},is_fire=False,initial_cash=50000.)
    with pytest.raises(EvidenceError,match='requires new evidence'):run_campaign(adapter,tmp_path,limit=0,engineering_fixture=True)
    assert not (tmp_path/'adaptive_etf_rotation/plan.json').exists()


def test_renamed_formula_and_false_reopening_are_blocked():
    design=experiments('adaptive_etf_rotation')[0]
    decision={'lane':design.lane,'item_id':design.item_id,'formula_key':design.formula_key,'formula':design.formula,'source_identities':{'etf':'same'}}
    renamed=replace(design,item_id='RENAMED',formula_key='NEWKEY')
    with pytest.raises(EvidenceError):memory_admission([renamed],[decision],sources={'etf':'same'})
    proposal={'change_type':'prospective_data','explanation':'claim','mechanism_review':'review','evidence_refs':[{'path':'x'}]}
    with pytest.raises(EvidenceError,match='relabeling'):memory_admission([renamed],[decision],sources={'etf':'same'},reopening={'RENAMED':proposal})


def test_declared_clock_changes_visibility_without_using_future_publication():
    calendar=pd.bdate_range('2024-01-02',periods=3)
    f=pd.DataFrame({'available_at':['2024-01-02 12:00:00+00:00'],'value':[7.]})
    assert pd.isna(align_available(f,calendar,'value',clock=DecisionClock('15:00')).iloc[0])
    assert align_available(f,calendar,'value',clock=DecisionClock('23:59')).iloc[0]==7
    with pytest.raises(EvidenceError):DecisionClock().check_execution(calendar[0],calendar[0])
    DecisionClock().check_execution(calendar[0],calendar[1])
    with pytest.raises(EvidenceError,match='arbitrary intraday'):
        DecisionClock(execution_time='10:00').require_native_open()


def test_execution_clock_keeps_timezone_and_clock_specific_cutoffs():
    instant = pd.Timestamp('2024-03-11 00:15', tz='Asia/Shanghai')
    same_instant = instant.tz_convert('America/New_York')
    for clock in (DecisionClock(), DecisionClock('09:20', '09:30'),
                  DecisionClock('16:00', '09:30', 'America/New_York')):
        for formation in (instant, same_instant, instant.tz_localize(None)):
            for fill in (instant, instant + pd.Timedelta(days=1)):
                precedes = clock.at([formation])[0] < clock.at([fill], execution=True)[0]
                if precedes:
                    clock.check_execution(formation, fill)
                else:
                    with pytest.raises(EvidenceError, match='decision does not precede'):
                        clock.check_execution(formation, fill)


def test_fire_required_allocation_is_rejected_before_return_calculation():
    t=pd.Series({'511010.SH':.175,'511260.SH':.075})
    prices={'511010.SH':126.418,'511260.SH':116.355}
    with pytest.raises(EvidenceError,match='required sleeve'):
        allocation_feasibility(t,prices,initial_cash=50000,required_instruments=t.index,reserve_fraction=.08)
    assert allocation_feasibility(t,prices,initial_cash=200000,required_instruments=t.index,reserve_fraction=.08)['status']=='passed'


def test_duplicate_fiscal_dividend_requires_source_adjudication():
    rows=[]
    for fiscal in ['20231231','20241231']:
        rows.append(dict(ts_code='600094.SH',div_proc='实施',end_date=fiscal,record_date='2024-09-10',ex_date='2024-09-11',pay_date='2024-09-11',div_listdate=None,ann_date='2024-09-03',imp_ann_date='2024-09-03',cash_div_tax=.03,stk_div=0.,stk_bo_rate=0.,stk_co_rate=0.))
    with pytest.raises(EvidenceError,match='across fiscal'):
        stock_actions(pd.DataFrame(rows),pd.bdate_range('2024-09-01','2024-09-30'),{'600094.SH'})


def test_computation_identity_binds_action_normalization_but_not_reporting(monkeypatch):
    from quant_research.lanes.adapters import StockResearch, ETFResearch
    import quant_research.runner as runner
    for adapter,source in [(StockResearch,'adapters/market_inputs.py'),(ETFResearch,'lanes/etf.py')]:
        files={name:'original' for name in adapter.computation_dependencies}
        monkeypatch.setattr(runner,'code_identity',lambda:files.copy())
        before=runner.computation_identity(adapter)
        files['cli.py']='reporting-change'
        assert runner.computation_identity(adapter)==before
        files[source]='changed-action-normalization'
        assert runner.computation_identity(adapter)!=before


@pytest.mark.parametrize('capital',[float('nan'),float('inf')])
def test_nonfinite_capital_fails_before_loading_sources(tmp_path,capital):
    from quant_research.lanes.adapters import Context
    with pytest.raises(ValueError,match='finite'):
        Context(tmp_path,initial_cash=capital)
