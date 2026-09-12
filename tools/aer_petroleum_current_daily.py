"""Source99 reported-current daily input with unchanged actual market semantics."""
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
OUT=ROOT/'artifacts/aer-petroleum-current-input-v1'


def main():
    gate=read_json(OUT/'field-review.json')
    assert gate['all_current_fields_valid'] and not gate['metadata_after_conditional_bound'] and not gate['parse_errors']
    assert not (OUT/'daily-validation.json').exists()
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); state=ledger.status()['state']
    assert state['trials']['AER-PETROLEUM-CURRENT-INPUT-99']['status']=='running'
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
    document=read_json(OUT/'original-vintages.json'); records=document['releases']
    assert document['admitted_columns']==['current']
    fields=document['fields']; columns=document['columns']; names=[f'{f}_current' for f in fields]
    assert len(records)==289 and len(fields)==19 and len(columns)==7 and len(names)==19
    independent=[]; release_rows=[]
    for record in records:
        assert record['parse_status']=='parsed' and not record['metadata_after_or_missing_bound']
        # This reader uses the numeric block from the saved original text, without
        # the production parser's row labels and dot separators.
        text=(OUT/record['text_file']).read_text(encoding='utf-8')
        lines=text.splitlines(); start=next(i for i,line in enumerate(lines) if line.startswith('Crude Oil '))
        end=next(i for i,line in enumerate(lines) if line.startswith('Total Stocks (Excluding SPR)'))
        numeric=[]
        for line in lines[start:end+1]:
            values=re.findall(r'(?<!\S)-?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d(?!\S)',line)
            assert len(values)==7,(record['data_week'],line)
            numeric.append([Decimal(v.replace(',','')) for v in values])
        assert len(numeric)==19
        values={f'{f}_{c}':numeric[i][j] for i,f in enumerate(fields) for j,c in enumerate(columns)}
        for f in fields:
            for c in columns: assert values[f'{f}_{c}']==Decimal(record['values'][f][c])
        released=datetime.strptime(record['release_date'],'%Y-%m-%d').date()
        when=datetime.combine(released+timedelta(days=1),time.min,ZoneInfo('America/New_York')).astimezone(ZoneInfo('Asia/Shanghai')).replace(tzinfo=None)
        stamp=pd.Timestamp(record['conditional_available_at_china']).tz_localize(None)
        assert stamp.to_pydatetime()==when
        independent.append({'available':when,'data_week':record['data_week'],'release_date':record['release_date'],
            'source_sha256':record['source_sha256'],'values':values})
        release_rows.append({'available_at':stamp,'release_date':record['release_date'],'data_week':record['data_week'],
            'prior_week':record['prior_week'],'year_ago_week':record['year_ago_week'],'source_sha256':record['source_sha256'],
            **{k:float(values[k]) for k in names}})
    releases=pd.DataFrame(release_rows).sort_values(['available_at','data_week']).reset_index(drop=True)
    assert releases.data_week.is_unique and releases.data_week.is_monotonic_increasing
    duplicates=releases[releases.available_at.duplicated(keep=False)]
    assert duplicates.release_date.tolist()==['2022-06-29','2022-06-29','2023-11-15','2023-11-15']
    cutoffs=dates+pd.Timedelta(hours=23,minutes=59)
    vector=pd.merge_asof(pd.DataFrame({'trade_date':dates,'cutoff':cutoffs}),releases,
        left_on='cutoff',right_on='available_at',direction='backward')
    vector['age_days']=(vector.cutoff-vector.available_at).dt.total_seconds()/86400
    vector['source_available']=vector.available_at.notna()&vector.age_days.le(21)
    vector.loc[~vector.source_available,names]=np.nan
    loop=[]
    for day,cutoff in zip(dates,cutoffs):
        visible=[r for r in independent if r['available']<=cutoff.to_pydatetime()]
        assert visible
        latest=max(visible,key=lambda r:(r['available'],r['data_week']))
        age=(cutoff.to_pydatetime()-latest['available']).total_seconds()/86400
        expected=np.array([float(latest['values'][f]) if age<=21 else np.nan for f in names])
        actual=vector.iloc[len(loop)]
        assert np.array_equal(expected,actual[names].to_numpy(float),equal_nan=True)
        assert actual.source_sha256==latest['source_sha256'] and actual.data_week==latest['data_week']
        assert actual.available_at<=cutoff and actual.age_days==age and bool(actual.source_available)==(age<=21)
        loop.append({'trade_date':day,'release_date':latest['release_date'],'data_week':latest['data_week'],
            'source_sha256':latest['source_sha256'],'age_days':age,'source_available':age<=21})
    boundaries=[]
    for stamp,group in releases.groupby('available_at',sort=True):
        points=[stamp-pd.Timedelta(microseconds=1),stamp,stamp+pd.Timedelta(microseconds=1)]
        actual=pd.merge_asof(pd.DataFrame({'cutoff':points}),releases[['available_at','data_week','source_sha256']],
            left_on='cutoff',right_on='available_at',direction='backward')
        for i,point in enumerate(points):
            visible=[r for r in independent if r['available']<=point.to_pydatetime()]
            chosen=max(visible,key=lambda r:(r['available'],r['data_week'])) if visible else None
            assert pd.isna(actual.iloc[i].source_sha256) if chosen is None else actual.iloc[i].source_sha256==chosen['source_sha256']
            if i>0: assert actual.iloc[i].data_week==group.data_week.max()
        boundaries.append({'available_at':stamp.isoformat(),'same_time_data_weeks':group.data_week.tolist(),
            'selected_after':group.data_week.max(),'three_checks_passed':True})
    assert len(boundaries)==287
    assert vector.source_available.all(),'Unknown macroabsence or overage prevents complete admission'
    assert np.isfinite(vector[names].to_numpy(float)).all()
    releases.to_parquet(OUT/'release-current-stocks.parquet',index=False)
    vector.to_parquet(OUT/'daily-current-stocks.parquet',index=False)
    pd.DataFrame(loop).to_parquet(OUT/'independent-daily-selection.parquet',index=False)
    write_json(OUT/'publication-boundaries.json',boundaries)
    validation={'full_daily_and_market_validation_passed':True,'daily_rows':1222,'fields':19,
        'daily_field_cells_checked':1222*19,'weekly_original_rows':289,'independent_original_cells_checked':289*133,
        'boundary_clock_checks':len(boundaries)*3,'duplicate_release_groups':2,
        'latest_data_week_wins_at_duplicate_release':True,'all_daily_cells_and_source_choices_equal':True,
        'all_nonzero_base_targets_preserved':True,'full_provider_targets_and_quotes_checked':True,
        'available_days':int(vector.source_available.sum()),'unavailable_days':int((~vector.source_available).sum()),
        'max_age_days':float(vector.age_days.max()),'missing_source_policy':'All19 current fields absent after21days; unchangedBase required on unavailable or unobserved inputs.',
        'conditional_date_bound_only':True,'reference_and_change_features_excluded':True,'reported_estimates_not_true_physical_stocks':True,'first_vintage_certified':False,'deployment_qualified':False,
        'new_economic_candidates_or_accounts':0,'actual_validator_ref':ref(__file__)}
    write_json(OUT/'daily-validation.json',validation)
    print(json.dumps(validation),flush=True)


if __name__=='__main__': main()
