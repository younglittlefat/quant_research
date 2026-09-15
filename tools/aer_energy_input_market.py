"""Append sourced159930quotes and reconcile actualBase6accounts before admission."""
from copy import deepcopy
from pathlib import Path
from decimal import Decimal
import json
import shutil
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,variants,account_request
from quant_research.continuity.contracts import runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.runner import execute_account
from aer_energy_input import ROOT,OUT,PREP,TRIAL
from aer_treasury_calendar_source import ref


def main(*, root=ROOT, out=OUT, prep=PREP, trial=TRIAL):
    ROOT,OUT,PREP,TRIAL=root,out,prep,trial
    assert not (OUT/'market-validation.json').exists()
    rights=read_json(OUT/'rights-review.json');assert rights['retained_window_rights_and_index_identity_ready']
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);state=ledger.status()['state']
    assert state['trials'][TRIAL]['status']=='running';mandate=deepcopy(ledger.mandate(state))
    selected=read_json(PREP/'reuse-selection.json')['market']
    for name,obj in selected.items():
        target=OUT/name;assert target.resolve().is_relative_to(OUT) and not target.exists()
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(obj['sha256']),target)
        assert file_hash(target)==obj['sha256']
    assert len(selected)==616;write_json(OUT/'market-reuse.json',{'members':selected,'actual_NAS_reads':616,'new_requests':0})
    original_snapshot=Snapshot(OUT/'market/snapshot');q=original_snapshot.table('etf_quotes')
    assert '159930.SZ' not in set(q.ts_code)
    daily=pd.read_parquet(OUT/'source107/provider/00-fund_daily.parquet').sort_values('trade_date').reset_index(drop=True)
    adj=pd.read_parquet(OUT/'source107/provider/01-fund_adj.parquet').sort_values('trade_date').reset_index(drop=True)
    assert len(daily)==len(adj)==1222 and daily.trade_date.equals(adj.trade_date) and adj.adj_factor.eq(1).all()
    dates=pd.DatetimeIndex(pd.to_datetime(daily.trade_date));assert dates.is_unique and dates.is_monotonic_increasing
    seam=[{'date':daily.trade_date.iloc[i],'previous_close':float(daily.close.iloc[i-1]),'pre_close':float(daily.pre_close.iloc[i])}
        for i in range(1,len(daily)) if Decimal(str(daily.close.iloc[i-1]))!=Decimal(str(daily.pre_close.iloc[i]))]
    assert not seam and pd.read_parquet(OUT/'source107/provider/02-fund_div.parquet').empty
    normal=pd.DataFrame(index=range(len(daily)),columns=q.columns)
    normal['trade_date']=dates;normal['ts_code']='159930.SZ'
    for field,source in [('open','open'),('high','high'),('low','low'),('close','close'),('pre_close','pre_close'),('volume','vol'),('amount','amount')]:
        normal[field]=daily[source].to_numpy(float);normal['raw_'+field]=daily[source].to_numpy(float)
    normal['observed_quote']=True;normal['split_ratio']=1.;normal['cash_per_old_share']=0.
    normal['total_return_index']=daily.close.to_numpy(float)/float(daily.close.iloc[0]);normal['consecutive_missing']=0.
    normal['observed_sessions']=np.arange(1,len(daily)+1,dtype=float)
    normal['adv20_cny']=(daily.amount.astype(float)*1000).rolling(20,min_periods=20).mean()
    normal['eligible']=normal.adv20_cny.notna() & normal.adv20_cny.gt(1e6);normal['family']='energy_equity'
    assert not normal.drop(columns=['adv20_cny']).isna().any().any()
    root=OUT/'snapshot44';shutil.copytree(original_snapshot.root,root)
    combined=pd.concat([q,normal],ignore_index=True).sort_values(['ts_code','trade_date']).reset_index(drop=True)
    combined.to_parquet(root/'etf_quotes.parquet',index=False)
    pd.testing.assert_frame_equal(combined[combined.ts_code.ne('159930.SZ')].sort_values(['ts_code','trade_date']).reset_index(drop=True),q.sort_values(['ts_code','trade_date']).reset_index(drop=True),check_exact=True)
    manifest=deepcopy(original_snapshot.manifest);entry=manifest['entries']['etf_quotes']
    entry.update(sha256=file_hash(root/'etf_quotes.parquet'),rows=len(combined),columns=combined.columns.tolist())
    proof={'symbol':'159930.SZ','scope':['2021-07-01','2026-07-16'],'cash_events':[],'share_actions':[],
        'rights_review_ref':ref(OUT/'rights-review.json'),'provider_receipt_ref':ref(OUT/'source107/provider/receipt.json'),
        'previous_close_seams_checked':1221,'adjustment_constant':1.,'original_source107_ref':read_json(OUT/'source107/review.json'),
        'classification':'retained-source window only; no historicalfirstpublication or openingdepth certificate'}
    write_json(root/'energy159930-source-proof.json',proof)
    manifest['entries']['energy159930_source_proof']={'file':'energy159930-source-proof.json','sha256':file_hash(root/'energy159930-source-proof.json')}
    write_json(root/'manifest.json',manifest);snapshot=Snapshot(root)
    before=read_json(OUT/'prior-market-input-check.json')['actual_reused_provider_config'];config=deepcopy(before)
    previous_root=Path(before['snapshot_root']).parents[1]
    for key in ['batch_result_ref','calendar_ref','decisions_ref','execution_access_ref']:
        if config.get(key):
            obj=config[key];obj['path']=str(OUT/Path(obj['path']).relative_to(previous_root));assert file_hash(obj['path'])==obj['sha256']
    for permission in config.get('permission_receipts',[]):
        obj=permission['evidence_ref'];obj['path']=str(OUT/Path(obj['path']).relative_to(previous_root));assert file_hash(obj['path'])==obj['sha256']
    config.update(snapshot_root=str(root),snapshot_identity=snapshot.identity,execution_codes=sorted(mandate['constraints']['assets']+['159930.SZ']))
    receipts=read_json(OUT/'market/ready/permission-receipts.json')
    config['permission_receipts']=[]
    for row in receipts:
        path=OUT/'market/ready/provider'/Path(row['evidence_ref']['path']).name;assert file_hash(path)==row['evidence_ref']['sha256']
        config['permission_receipts'].append({**row,'evidence_ref':ref(path)})
    for row in read_json(OUT/'source107/provider/receipt.json')['requests']:
        assert row['status'] in ['received','empty_response'] and row['minimum_points']<=8000
        config['permission_receipts'].append({'endpoint':row['endpoint'],'points':row['minimum_points'],'status':'verified',
            'source_response_status':row['status'],'evidence_ref':ref(OUT/'source107/provider'/row['file'])})
    provider=deepcopy(mandate['benchmarks']['deployed']);provider['config']=config
    provider['entrypoint']=ref(ROOT/'src/quant_research/lanes/aer_actual.py')
    constraints=deepcopy(mandate['constraints']);constraints['assets']=config['execution_codes']
    write_json(OUT/'base-provider.json',provider);write_json(OUT/'account-input-frozen.json',{'provider':provider,'constraints':constraints,
        'execution':mandate['execution'],'code_ref':ref(__file__),'snapshot_identity':snapshot.identity,'candidate':False})
    obj=store.stage_object(OUT/'account-input-frozen.json');store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==read_json(OUT/'account-input-frozen.json')
    run=RunStore(OUT/'run');prior=RunStore(OUT/'market/ready/run');old_accounts=read_json(OUT/'market/ready/accounts.json')
    accounts={};checks=[];full=None
    for end in ['2023-12-29','2026-07-16']:
        request={'lane':mandate['lane'],'window':{'start':'2021-07-01','end':end},'execution':mandate['execution'],
            'constraints':constraints,'data_refs':[ref(OUT/'account-input-frozen.json')],'experiment':{},'runtime':runtime_identity()}
        p=prepare(provider,request,ROOT);assert p['source_preflight']['execution_inputs_ready'] and p['targets']['159930.SZ'].eq(0).all()
        if end=='2026-07-16':full=p
        for variant,(cost,delay) in variants(mandate['execution']).items():
            key='2021-07-01_'+end+':'+variant;identity=account_request(request,provider,p,cost,delay);aid=canonical_hash(identity)
            _,accounts[key]=execute_account(p['adapter'],run,run,aid,identity,p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
            actual,_=run.load_account(aid,identity,required=True);old,_=prior.load_account(old_accounts[key]['account_id'],old_accounts[key]['identity'],required=True)
            assert set(actual)==set(old)
            for name in old:
                a=actual[name].drop(columns=['item_id','account_id'],errors='ignore');b=old[name].drop(columns=['item_id','account_id'],errors='ignore')
                if name=='frozen_targets':
                    assert a['159930.SZ'].eq(0).all();a=a.drop(columns='159930.SZ')
                    a=a.set_index('formation_date').sort_index(axis=1);b=b.set_index('formation_date').sort_index(axis=1)
                pd.testing.assert_frame_equal(a,b,check_exact=True)
            checks.append({'cohort':key,'native_tables_equal':len(old),'new_asset_zero_target':True,'max_financial_difference':0})
            print(json.dumps({'account_verified':key,'tables':len(old)}),flush=True)
    assert full is not None and len(full['sessions'])==1222
    library=pd.read_parquet(OUT/'market/ready/legacy-return-library.parquet');observed=pd.read_parquet(OUT/'market/observed/observed_components.parquet')
    assert pd.DatetimeIndex(pd.to_datetime(library.trade_date)).equals(dates) and pd.DatetimeIndex(pd.to_datetime(observed.trade_date)).equals(dates)
    returns=normal.total_return_index.pct_change(fill_method=None);library['159930.SZ']=returns.to_numpy();observed['159930.SZ']=returns.notna().to_numpy()
    assert np.isfinite(library.drop(columns='trade_date').iloc[1:].to_numpy()).all() and returns.iloc[1:].notna().all() and pd.isna(returns.iloc[0])
    old_columns=mandate['constraints']['assets'];pd.testing.assert_frame_equal(library[['trade_date']+old_columns],pd.read_parquet(OUT/'market/ready/legacy-return-library.parquet')[['trade_date']+old_columns],check_exact=True)
    for field,frame in full['adapter'].quotes.items():
        assert frame.shape==(1222,44) and np.isfinite(frame.to_numpy()).all()
        source={'open':'open','close':'close','pre_close':'pre_close','volume':'vol'}[field]
        np.testing.assert_array_equal(frame['159930.SZ'].to_numpy(),daily[source].to_numpy(float))
    volume=full['adapter'].quotes['volume'];expected_mask=volume.gt(0)&library.set_index('trade_date').notna()
    pd.testing.assert_frame_equal(expected_mask.sort_index(axis=1),observed.set_index('trade_date').sort_index(axis=1),check_names=False)
    library.to_parquet(OUT/'return-library44.parquet',index=False);observed.to_parquet(OUT/'observed-components44.parquet',index=False)
    write_json(OUT/'accounts.json',accounts)
    result={'source_ready_for_development':True,'carriers':44,'sessions':1222,'base_accounts':len(checks),'native_tables_equal':sum(r['native_tables_equal'] for r in checks),
        'base_parity':checks,'old43returns_and_observation_masks_preserved':True,'new_asset_first_return_missing':True,'old_quote_rows_unchanged':len(q),
        'new_quote_rows':1222,'new_asset_action_events':0,'previous_close_seams_checked':1221,'permission_receipts':config['permission_receipts'],
        'raw_quote_cells_verified':1222*4,'snapshot_identity':snapshot.identity,'source_preflight':full['source_preflight'],
        'candidate_designed':False,'candidate_returns':None,'first_vintage_and_opening_depth_certified':False}
    assert result['base_accounts']==6 and result['native_tables_equal']==42
    write_json(OUT/'market-validation.json',result);print(json.dumps({'base_accounts':6,'tables_equal':42,'carriers':44}),flush=True)


if __name__=='__main__':main()
