"""Source104 versioned current-flow daily input with unchanged actual market semantics."""
from copy import deepcopy
from datetime import datetime,time,timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import re
import shutil
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-flow-input-v1'


def main(*, output=OUT, trial_id='AER-PETROLEUM-FLOW-INPUT-104'):
    OUT = Path(output)
    gate=read_json(OUT/'field-review.json')
    assert gate['all_current_fields_valid'] and not gate['parse_errors']
    assert not (OUT/'daily-validation.json').exists()
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); state=ledger.status()['state']
    assert state['trials'][trial_id]['status']=='running'
    assert state['lease']['token']==read_json(OUT/'execution.json')['token']
    actual_preflight=ledger.preflight(); mandate=deepcopy(ledger.mandate(state))
    ready=OUT/'market/ready'; observed_root=OUT/'market/observed'
    returns=pd.read_parquet(ready/'legacy-return-library.parquet'); dates=pd.DatetimeIndex(pd.to_datetime(returns.trade_date))
    observed=pd.read_parquet(observed_root/'observed_components.parquet')
    assert observed.drop(columns='trade_date').notna().to_numpy().all()
    cal=pd.read_parquet(ready/'provider/04-trade_cal.parquet')
    assert len(dates)==1222 and dates.is_unique and dates.is_monotonic_increasing
    assert dates[0]==pd.Timestamp('2021-07-01') and dates[-1]==pd.Timestamp('2026-07-16')
    assert dates.equals(pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.astype(int)==1,'cal_date'])).sort_values())
    assert pd.DatetimeIndex(pd.to_datetime(observed.trade_date)).equals(dates) and set(returns)==set(observed)
    assert len(returns.columns)-1==43 and np.isfinite(returns.drop(columns='trade_date').iloc[1:].to_numpy()).all()
    assert read_json(ready/'result.json')['candidate_design_allowed'] and read_json(observed_root/'result.json')['candidate_design_allowed']
    permissions=read_json(ready/'permission-receipts.json'); assert len(permissions)==6
    for permission in permissions:
        assert permission['status']=='verified' and permission['points']<=8000
        assert file_hash(ready/'provider'/Path(permission['evidence_ref']['path']).name)==permission['evidence_ref']['sha256']
    prior_market=read_json(OUT/'prior-market-input-check.json')
    original_config=deepcopy(prior_market['actual_reused_provider_config']); config=deepcopy(original_config)
    config['snapshot_root']=str(OUT/'market/snapshot')
    oldroot=ROOT/'artifacts/aer-claims-input-v1'
    for key in ['batch_result_ref','calendar_ref','decisions_ref','execution_access_ref']:
        if config.get(key):
            item=config[key]; item['path']=str(OUT/Path(item['path']).relative_to(oldroot))
            assert file_hash(item['path'])==item['sha256']
    for permission in config.get('permission_receipts',[]):
        item=permission['evidence_ref']; item['path']=str(OUT/Path(item['path']).relative_to(oldroot))
        assert file_hash(item['path'])==item['sha256']
    prepared=aer_actual.prepare({'config':config,'workspace':str(ROOT),'execution':mandate['execution'],
        'constraints':mandate['constraints'],'window':{'start':'2021-07-01','end':'2026-07-16'}})
    assert prepared['sessions'].equals(dates) and prepared['source_preflight']['execution_inputs_ready']
    assert set(prepared['targets'].columns)==set(returns)-{'trade_date'}
    accounts=read_json(ready/'accounts.json'); aid=accounts['2021-07-01_2026-07-16:normal']['account_id']
    expected=pd.read_parquet(ready/'run/accounts'/aid/'frozen_targets.parquet').set_index('formation_date')
    pd.testing.assert_frame_equal(prepared['targets'].sort_index(axis=1),expected.sort_index(axis=1),check_names=False)
    # A missing component is not a missing market record. Preserve the
    # original first-return and zero-volume masks for all 43 carriers.
    component=observed.set_index('trade_date'); component.index=pd.to_datetime(component.index)
    economic=returns.set_index('trade_date'); economic.index=pd.to_datetime(economic.index)
    cols=list(prepared['targets'].columns)
    economic=economic.reindex(index=dates,columns=cols)
    reconstructed=prepared['adapter'].quotes['volume'].gt(0)&economic.notna()
    pd.testing.assert_frame_equal(reconstructed,component.reindex(index=dates,columns=cols),check_names=False)
    old_missing=read_json(observed_root/'result.json')['unavailable_cells']
    by_missing={(r['date'],r['code']):r for r in old_missing}
    missing=[]
    for i,j in zip(*np.where(~reconstructed.to_numpy())):
        day=dates[i]; symbol=cols[j]; prior=by_missing[(day.date().isoformat(),symbol)]
        volume=float(prepared['adapter'].quotes['volume'].at[day,symbol])
        if prior['reason']=='initial_economic_return': assert i==0 and pd.isna(economic.at[day,symbol])
        else: assert prior['reason']=='source_backed_zero_volume_no_trade' and volume==0
        missing.append({**prior,'actual_volume':volume,'unchanged_missing_or_no_trade_semantics':True})
    assert len(missing)==len(old_missing)
    reconstructed.rename_axis('trade_date').reset_index().to_parquet(OUT/'verified-component-observed.parquet',index=False)
    write_json(OUT/'verified-component-exceptions.json',missing)
    quote_checks=[]
    for field,frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame.columns)==set(prepared['targets'].columns)
        checks={}
        for symbol in ['159981.SZ','511260.SH']:
            values=frame[symbol].to_numpy(float)
            assert np.isfinite(values).all()
            assert (values>=0).all() if field=='volume' else (values>0).all()
            checks[symbol]={'finite_cells':len(values),'positive_cells':int((values>0).sum()),
                'zero_cells':int((values==0).sum()),'component_observed_cells':int(observed[symbol].sum())}
        quote_checks.append({'field':field,'shape':list(frame.shape),'carriers':checks})
    write_json(OUT/'market-input-check.json',{'actual_provider_preflight':actual_preflight,'source_preflight':prepared['source_preflight'],
        'calendar_sessions':1222,'carriers':43,'tushare_points_ceiling':8000,'permission_receipts':permissions,
        'raw_quote_checks':quote_checks,'base_target_cells_equal':int(prepared['targets'].size),'all_nonzero_base_targets_preserved':True,
        'original_provider_config':original_config,'actual_reused_provider_config':config,'snapshot_identity':prepared['adapter'].snapshot.identity,
        'account_engine_or_candidate_executed':False,'first_vintage_and_opening_depth_certified':False,
        'component_mask_cells_equal':int(reconstructed.size),'source_backed_component_exceptions':missing,
        'zero_volume_means_no_execution':True,'no_price_or_return_filling_introduced':True})
    document=read_json(OUT/'original-flow-vintages.json'); records=document['releases']
    fields=document['fields']; common=document['common_label_fields']; optional=[f for f in fields if f not in common]
    assert len(records)==289 and len(fields)==37 and len(common)==33 and len(optional)==4
    assert document['admitted_columns']==['current']
    prior_records={r['data_week']:r for r in read_json(OUT/'source99/original-vintages.json')['releases']}
    independent=[]; release_rows=[]; identities=[]
    for record in records:
        assert record['parse_status']=='parsed' and all(v['passed'] for v in record['identity_checks'])
        previous=prior_records[record['data_week']]
        for key in ['source_sha256','page_sha256','release_date','conditional_available_at_china']:
            assert record[key]==previous[key]
        page=OUT/'source99/source96/raw'/(record['data_week']+'-release_page.bin')
        assert file_hash(page)==record['page_sha256']
        if record['original_date_exception']:
            assert record['data_week']=='2026-06-19'
            full=next(p for p in (OUT/'source99/source98').glob('full-report-*.pdf') if file_hash(p)==record['original_date_exception']['full_pdf_sha256'])
            assert full.is_file()
        # This temporal loop uses geometric cells rather than the production
        # values dictionary; text/geometry equality was checked for every PDF.
        geometry={r['field']:int(r['cell']['text'].replace(',','')) for r in record['geometry']}
        values={f:geometry.get(f) for f in fields}; assert values==record['values']
        released=datetime.strptime(record['release_date'],'%Y-%m-%d').date()
        when=datetime.combine(released+timedelta(days=1),time.min,ZoneInfo('America/New_York')).astimezone(ZoneInfo('Asia/Shanghai')).replace(tzinfo=None)
        stamp=pd.Timestamp(record['conditional_available_at_china']).tz_localize(None); assert stamp.to_pydatetime()==when
        assert record['absent_fields']==([f for f in fields if f in optional] if record['schema']=='pre_transfers' else [])
        assert all(values[f] is not None for f in common)
        independent.append({'available':when,'data_week':record['data_week'],'release_date':record['release_date'],
            'source_sha256':record['source_sha256'],'values':values,'schema':record['schema'],'crude_rounding_kbd':record['crude_rounding_kbd']})
        release_rows.append({'available_at':stamp,'release_date':record['release_date'],'data_week':record['data_week'],
            'source_sha256':record['source_sha256'],'schema':record['schema'],'crude_rounding_kbd':record['crude_rounding_kbd'],
            **{f:float(values[f]) if values[f] is not None else np.nan for f in fields}})
        identities.append({'data_week':record['data_week'],'page_sha256':record['page_sha256'],
            'pdf_sha256':record['source_sha256'],'same_original99_identity':True,'date_exception':record['original_date_exception']})
    releases=pd.DataFrame(release_rows).sort_values(['available_at','data_week']).reset_index(drop=True)
    assert releases.data_week.is_unique and releases.data_week.is_monotonic_increasing
    cutoffs=dates+pd.Timedelta(hours=23,minutes=59)
    vector=pd.merge_asof(pd.DataFrame({'trade_date':dates,'cutoff':cutoffs}),releases,left_on='cutoff',right_on='available_at',direction='backward')
    vector['age_days']=(vector.cutoff-vector.available_at).dt.total_seconds()/86400
    vector['source_available']=vector.available_at.notna()&vector.age_days.le(21)
    vector.loc[~vector.source_available,fields]=np.nan
    loop=[]
    for day,cutoff in zip(dates,cutoffs):
        visible=[r for r in independent if r['available']<=cutoff.to_pydatetime()]; assert visible
        latest=max(visible,key=lambda r:(r['available'],r['data_week']))
        age=(cutoff.to_pydatetime()-latest['available']).total_seconds()/86400
        expected=np.array([float(latest['values'][f]) if age<=21 and latest['values'][f] is not None else np.nan for f in fields])
        actual=vector.iloc[len(loop)]
        assert np.array_equal(expected,actual[fields].to_numpy(float),equal_nan=True)
        assert actual.source_sha256==latest['source_sha256'] and actual.data_week==latest['data_week']
        assert actual.schema==latest['schema'] and actual.crude_rounding_kbd==latest['crude_rounding_kbd']
        assert actual.available_at<=cutoff and actual.age_days==age and bool(actual.source_available)==(age<=21)
        loop.append({'trade_date':day,'data_week':latest['data_week'],'source_sha256':latest['source_sha256'],
            'schema':latest['schema'],'crude_rounding_kbd':latest['crude_rounding_kbd'],'source_available':age<=21})
    prior=pd.read_parquet(OUT/'source99/daily-current-stocks.parquet')
    commoncols=['trade_date','cutoff','available_at','data_week','release_date','source_sha256','age_days','source_available']
    pd.testing.assert_frame_equal(vector[commoncols],prior[commoncols])
    boundaries=[]
    for stamp,group in releases.groupby('available_at',sort=True):
        points=[stamp-pd.Timedelta(microseconds=1),stamp,stamp+pd.Timedelta(microseconds=1)]
        actual=pd.merge_asof(pd.DataFrame({'cutoff':points}),releases[['available_at','data_week','source_sha256']],left_on='cutoff',right_on='available_at',direction='backward')
        for i,point in enumerate(points):
            visible=[r for r in independent if r['available']<=point.to_pydatetime()]
            chosen=max(visible,key=lambda r:(r['available'],r['data_week'])) if visible else None
            assert pd.isna(actual.iloc[i].source_sha256) if chosen is None else actual.iloc[i].source_sha256==chosen['source_sha256']
            if i>0: assert actual.iloc[i].data_week==group.data_week.max()
        boundaries.append({'available_at':stamp.isoformat(),'data_weeks':group.data_week.tolist(),'selected_after':group.data_week.max(),'three_checks_passed':True})
    assert len(boundaries)==287 and vector.source_available.all()
    assert np.isfinite(vector[common].to_numpy(float)).all()
    oldmask=vector.schema.eq('pre_transfers')
    assert vector.loc[oldmask,optional].isna().to_numpy().all()
    assert np.isfinite(vector.loc[~oldmask,optional].to_numpy(float)).all()
    releases.to_parquet(OUT/'release-current-flows.parquet',index=False)
    vector.to_parquet(OUT/'daily-current-flows.parquet',index=False)
    pd.DataFrame(loop).to_parquet(OUT/'independent-daily-selection.parquet',index=False)
    write_json(OUT/'publication-boundaries.json',boundaries); write_json(OUT/'original-source-identities.json',identities)
    validation={'full_daily_and_market_validation_passed':True,'daily_rows':1222,'fields':37,'common_label_fields':33,'version_optional_fields':4,
        'daily_field_cells_checked':1222*37,'weekly_original_rows':289,'independent_original_cells_checked':gate['independent_original_cells_checked'],
        'boundary_clock_checks':len(boundaries)*3,'same_original99_source_selection_all_days':True,'all_daily_cells_and_source_choices_equal':True,
        'all_nonzero_base_targets_preserved':True,'full_provider_targets_and_quotes_checked':True,'available_days':1222,'unavailable_days':0,
        'explicit_preintroduction_missing_days':int(oldmask.sum()),'explicit_preintroduction_missing_cells':int(vector[optional].isna().sum().sum()),
        'max_age_days':float(vector.age_days.max()),'conditional_date_bound_only':True,'retained_estimates_only':True,
        'historical_scope_and_rounding_flags_preserved':True,'cross_regime_change_feature_qualified':False,
        'first_vintage_certified':False,'deployment_qualified':False,'new_economic_candidates_or_accounts':0,'actual_validator_ref':ref(__file__)}
    write_json(OUT/'daily-validation.json',validation); print(json.dumps(validation),flush=True)


if __name__=='__main__': main()
