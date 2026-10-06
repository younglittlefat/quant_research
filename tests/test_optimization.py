from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, Snapshot, file_hash, write_json
from quant_research.adapters.learning import LearningJournal
from quant_research.adapters.source_change import verify_source_changes
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.core.knowledge import annotate, search_memory
from quant_research.core.admission import memory_admission
from quant_research.lanes.definitions import experiments
from quant_research.markets.weight_account import PreparedWeightMarket, simulate_weight_target_portfolio
from quant_research.runner import execute_account, account_identity


def market():
    return pd.DataFrame({'trade_date':pd.date_range('2024-01-01',periods=5),'ts_code':['A']*5,
        'open':[10.,10.,11.,12.,13.],'close':[10.,11.,12.,13.,14.], 'is_suspended':[False]*5})


def test_prepared_market_repeated_accounts_and_stale_input():
    prices=market();target=pd.DataFrame({'formation_date':[prices.trade_date[0]],'ts_code':['A'],'target_weight':[1.]})
    prepared=PreparedWeightMarket(prices)
    first=simulate_weight_target_portfolio(prices,target,cost_bps=20,prepared=prepared)
    second=simulate_weight_target_portfolio(prices,target,cost_bps=20,prepared=prepared)
    for a,b in zip(first,second):pd.testing.assert_frame_equal(a,b,check_exact=True)
    assert first[0].iloc[-1]['nav']>1
    prices.loc[2,'open']=99.
    with pytest.raises(ValueError,match='differs'):simulate_weight_target_portfolio(prices,target,cost_bps=20,prepared=prepared)


class Account:
    sources={'source':'immutable'};is_fire=False;initial_cash=100.
    def __init__(self):self.replays=0;self.audits=0
    def replay(self,targets,details,**kwargs):
        self.replays+=1
        return {'daily_equity':pd.DataFrame({'trade_date':pd.to_datetime(['2024-01-01']),'nav':[100.]}),
                'positions':pd.DataFrame({'quantity':[7.]}),'formation_receipt':details['receipt'],
                'branch_counts':{'fills':1}}, {'status':'passed'}
    def audit(self,tables,targets,cost):
        assert tables['positions'].quantity.tolist()==[7.]
        self.audits+=1
        return {'status':'passed'}


def run_account(tmp_path,adapter,run='first',*,identity=None):
    targets=pd.DataFrame({'x':[1.]});details={'receipt':pd.DataFrame({'x':[1]}),'decisions':pd.to_datetime(['2024-01-01'])}
    identity=identity or account_identity(adapter,targets,details,cost=1.,delay=1,withdrawal=False,computation_files={'engine':'v1'})
    aid=canonical_hash(identity)
    daily,ref=execute_account(adapter,RunStore(tmp_path/run),RunStore(tmp_path/(run+'-events')),aid,identity,targets,details,
        cost=1.,delay=1,withdrawal=False,shared_cache=tmp_path/'shared')
    return daily,ref


def test_shared_cache_is_audited_and_new_run_is_self_contained(tmp_path):
    adapter=Account()
    daily,first=run_account(tmp_path,adapter)
    assert set(daily)=={'daily_equity'}
    _,second=run_account(tmp_path,adapter,'second')
    assert adapter.replays==1 and adapter.audits==1 and second['cache_origin']=='shared'
    (tmp_path/'shared').rename(tmp_path/'cache-offline')
    loaded=RunStore(tmp_path/'second').load_account(second['account_id'],second['identity'],required=True)
    assert loaded[0]['positions'].quantity.tolist()==[7.]
    assert second['manifest_sha256']==first['manifest_sha256']


def test_schema_less_cash_control_table_survives_exact_readback(tmp_path):
    class CashControl(Account):
        def replay(self,targets,details,**kwargs):
            tables,audit=super().replay(targets,details,**kwargs)
            tables['empty_orders']=pd.DataFrame()
            tables['empty_named_orders']=pd.DataFrame({'quantity':pd.Series(dtype='float64')})
            return tables,audit
    adapter=CashControl()
    _,first=run_account(tmp_path,adapter)
    _,second=run_account(tmp_path,adapter,'second')
    tables,_=RunStore(tmp_path/'second').load_account(second['account_id'],second['identity'],required=True)
    assert tables['empty_orders'].shape==(0,0)
    pd.testing.assert_frame_equal(tables['empty_named_orders'],pd.DataFrame({'quantity':pd.Series(dtype='float64')}),check_exact=True)
    assert adapter.replays==1 and adapter.audits==1
    assert second['cache_origin']=='shared' and first['manifest_sha256']==second['manifest_sha256']


@pytest.mark.parametrize('changed',['sources','targets','formation_receipt','cost','delay','initial_cash'])
def test_identity_must_match_actual_call_before_shared_lookup(tmp_path,changed):
    adapter=Account();_,ref=run_account(tmp_path,adapter)
    identity=dict(ref['identity']);identity[changed]='different'
    with pytest.raises(EvidenceError,match='actual inputs'):run_account(tmp_path,adapter,'second',identity=identity)
    assert adapter.replays==1


def test_different_computation_and_sources_never_hit_shared_cache(tmp_path):
    adapter=Account();_,ref=run_account(tmp_path,adapter)
    identity=dict(ref['identity'],computation_files={'engine':'v2'})
    _,new=run_account(tmp_path,adapter,'second',identity=identity)
    assert adapter.replays==2 and not new['reused']
    adapter.sources={'source':'new'}
    _,third=run_account(tmp_path,adapter,'third')
    assert adapter.replays==3 and not third['reused']


def test_corrupt_shared_cache_never_silently_recalculates(tmp_path):
    adapter=Account();_,ref=run_account(tmp_path,adapter)
    folder=tmp_path/'shared/accounts'/ref['account_id']
    (folder/'positions.parquet').write_bytes(b'bad')
    with pytest.raises(EvidenceError,match='corrupted'):run_account(tmp_path,adapter,'second')
    assert adapter.replays==1
    assert not (tmp_path/'second/accounts'/ref['account_id']).exists()


def test_memory_retrieves_cross_lane_and_keeps_exact_block():
    design=experiments('bank_fire_cashflow')[0]
    d={'item_id':design.item_id,'lane':design.lane,'formula_key':design.formula_key,'formula':design.formula,
       'source_identities':{'stocks':'old'},'failure_reasons':['capacity_2pct'],'decision':'close_exact_design','evidence':'original.md'}
    other={**d,'item_id':'E53-01','lane':'equity_market_neutral','formula_key':d['formula_key'].replace('bank_fire_cashflow','equity_market_neutral')}
    memory={'decisions':[d,other],'knowledge':{x['item_id']:annotate(x) for x in [d,other]}}
    rows=search_memory(memory,mechanism='financial_quality',failure_layer='execution')
    assert len({r['lane'] for r in rows})==2
    assert all(r['match']=='related_evidence_only' for r in rows)
    with pytest.raises(EvidenceError,match='requires new evidence'):memory_admission([design],[d],sources={'stocks':'old'})
    memory['knowledge'][d['item_id']]['decision_sha256']='wrong'
    with pytest.raises(ValueError,match='different decision'):search_memory(memory)


class ProjectionAdapter:
    def __init__(self,lane,context):
        self.context=context;self.lane=lane;self.initial_cash=context.initial_cash
        self.snapshot=context.snapshot('fixture');self.sources={'fixture':self.snapshot.identity}
        self.specs=[replace(experiments('adaptive_etf_rotation')[0],lane=lane,item_id='FIX-1')];self.keys=['factor']
    def source_projection(self,key):
        data=self.snapshot.table('quotes')
        data=data[pd.to_datetime(data.date).between('2024-01-01','2024-02-01')]
        return {'quotes':data[['date','price']].reset_index(drop=True)},pd.to_datetime(data.date)


def snapshot(root,data):
    root.mkdir(parents=True)
    data.to_parquet(root/'quotes.parquet',index=False)
    write_json(root/'manifest.json',{'entries':{'quotes':{'file':'quotes.parquet','sha256':file_hash(root/'quotes.parquet')}}})


@pytest.mark.parametrize('change',['unused_column','outside_sample','relevant','prospective'])
def test_source_reopening_checks_consumed_values_and_sample(tmp_path,change):
    from quant_research.lanes.adapters import Context
    before=pd.DataFrame({'date':['2024-01-01','2023-01-01'],'price':[10.,10.],'unused':[1,1]})
    after=before.copy()
    if change=='unused_column':after.loc[0,'unused']=2
    if change=='outside_sample':after.loc[1,'price']=20.
    if change=='relevant':after.loc[0,'price']=20.
    if change=='prospective':after.loc[2]=['2024-01-02',11.,1]
    snapshot(tmp_path/'old/fixture',before);snapshot(tmp_path/'new/fixture',after)
    old=ProjectionAdapter('fixture',Context(tmp_path/'old'));new=ProjectionAdapter('fixture',Context(tmp_path/'new'))
    design=new.specs[0]
    decision={'item_id':design.item_id,'lane':'fixture','formula_key':design.formula_key,'formula':design.formula,'source_identities':old.sources}
    proposal={'change_type':'prospective_data' if change=='prospective' else 'verified_source_correction',
        'explanation':'source correction','mechanism_review':'reviewed','previous_snapshot_roots':{design.item_id:str(tmp_path/'old')},
        'evidence_refs':[{'path':str(tmp_path/name/'fixture/manifest.json'),'sha256':file_hash(tmp_path/name/'fixture/manifest.json')} for name in ['old','new']]}
    if change in ['unused_column','outside_sample']:
        with pytest.raises(EvidenceError,match='consumed'):verify_source_changes(new,[decision],{design.item_id:proposal})
    else:
        receipts=verify_source_changes(new,[decision],{design.item_id:proposal})
        assert memory_admission([design],[decision],sources=new.sources,reopening={design.item_id:proposal},verified_changes=receipts)['status']=='passed'
        if change=='relevant':
            proposal['change_type']='prospective_data'
            with pytest.raises(EvidenceError,match='actual decision'):verify_source_changes(new,[decision],{design.item_id:proposal})


def claim(ref,claim_id='P1'):
    return {'claim_id':claim_id,'prediction':'gain','falsifier':'no gain','scope':'fixture','dependencies':['source'],
        'criteria':[{'metric':'gain','operator':'>=','threshold':.1}],'evidence_refs':[ref]}


def test_learning_preserves_failed_prediction_and_revision(tmp_path):
    evidence=tmp_path/'baseline.json';write_json(evidence,{'input':'frozen'})
    ref={'path':str(evidence),'sha256':file_hash(evidence)}
    journal=LearningJournal(tmp_path/'journal');first=journal.append('register',claim(ref))
    result=tmp_path/'observation.json';write_json(result,{'observed_at':datetime.now(timezone.utc).isoformat(),'gain':.02})
    evaluation={'claim_id':'P1','evidence_refs':[{'path':str(result),'sha256':file_hash(result)}],
        'bindings':{'gain':{'evidence':0,'path':'gain'}}}
    assert journal.append('evaluate',evaluation)['payload']['status']=='refuted'
    revised={**claim(ref,'P2'),'supersedes':'P1','revision_reason':'measured bottleneck differs'}
    journal.append('register',revised)
    assert [r['status'] for r in journal.status()]==['refuted','pending']
    assert journal.events()[0]==first
    with pytest.raises(EvidenceError,match='already registered'):journal.append('register',claim(ref))
    result.write_bytes(b'changed')
    with pytest.raises(EvidenceError,match='missing or changed'):journal.status()


def test_learning_rejects_backdated_observation_and_chain_mutation(tmp_path):
    result=tmp_path/'evidence.json';write_json(result,{'observed_at':(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(),'gain':1})
    ref={'path':str(result),'sha256':file_hash(result)}
    journal=LearningJournal(tmp_path/'journal');journal.append('register',claim(ref))
    with pytest.raises(EvidenceError,match='follow registration'):
        journal.append('evaluate',{'claim_id':'P1','evidence_refs':[ref],'bindings':{'gain':{'evidence':0,'path':'gain'}}})
    path=tmp_path/'journal/events.jsonl';path.write_text(path.read_text(encoding='utf-8').replace('"gain"','"other"'),encoding='utf-8')
    with pytest.raises(EvidenceError,match='chain changed'):journal.status()
