"""Complete claims daily inputs while retaining original no-trade and missing-component semantics."""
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
OUT=ROOT/'artifacts/aer-claims-input-v1'
FIELDS=['initial_sa','initial_nsa','initial_ma4_sa','insured_sa','insured_nsa','insured_ma4_sa','insured_rate_sa_pct','insured_rate_nsa_pct']
COLS=['current','prior','change']
NUM=r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?'


def main():
    gate=read_json(OUT/'field-review.json')
    assert gate['all_original_fields_valid'] and not gate['metadata_after_conditional_bound'] and not gate['unparsed_metadata']
    assert not (OUT/'daily-validation.json').exists()
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); state=ledger.status()['state']
    assert state['trials']['AER-CLAIMS-INPUT-93']['status']=='running'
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
    oldroot=ROOT/'artifacts/aer-drought-vintage-v1'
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
        for symbol in ['513100.SH','513500.SH','511260.SH']:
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
    records=read_json(OUT/'original-vintages.json')['releases']; independent=[]; release_rows=[]; raw_tables=[]
    assert len(records)==282
    field_names=[f'{field}_{col}' for field in FIELDS for col in COLS]
    for record in records:
        # Independent table reader: rows are found by their five numeric
        # columns, without the provider parser's label-to-field expressions.
        text=(OUT/record['text_file']).read_text(encoding='utf-8')
        body=re.split(r'UNEMPLOYMENT\s+INSURANCE\s+DATA\s+FOR\s+REGULAR\s+STATE\s+PROGRAMS',text)[1]
        body=re.split(r'INITIAL\s+CLAIMS\s+FILED\s+IN\s+FEDERAL\s+PROGRAMS',body)[0]
        numeric=[]
        for line in body.splitlines():
            tokens=re.findall(r'(?<!\S)'+NUM+r'(?!\S)',line)
            if len(tokens)==5: numeric.append([Decimal(t.replace(',','').replace('%','')) for t in tokens])
        assert len(numeric)==8,'Independent five-column row reader failed: '+record['release_date']
        plain={f'{f}_{c}':str(numeric[i][j]) for i,f in enumerate(FIELDS) for j,c in enumerate(COLS)}
        for i,field in enumerate(FIELDS):
            for j,col in enumerate(COLS): assert numeric[i][j]==Decimal(record['values'][field][col])
        day=datetime.strptime(record['release_date'],'%Y-%m-%d').date()
        when=datetime.combine(day+timedelta(days=1),time.min,ZoneInfo('America/New_York')).astimezone(ZoneInfo('Asia/Shanghai')).replace(tzinfo=None)
        stamp=pd.Timestamp(record['conditional_available_at_china']).tz_localize(None)
        assert stamp.to_pydatetime()==when
        independent.append({'release_date':record['release_date'],'available':when,'source_sha256':record['source_sha256'],'values':plain})
        row={'release_date':record['release_date'],'available_at':stamp,'source_sha256':record['source_sha256'],
            'initial_week_end':record['initial_week_end'],'insured_week_end':record['insured_week_end']}
        row.update({f'{f}_{c}':float(record['values'][f][c]) for f in FIELDS for c in COLS}); release_rows.append(row)
        raw_tables.append({'release_date':record['release_date'],'source_sha256':record['source_sha256'],'values':plain})
    releases=pd.DataFrame(release_rows).sort_values('available_at').reset_index(drop=True)
    assert releases.available_at.is_unique and releases.release_date.is_monotonic_increasing
    cutoffs=dates+pd.Timedelta(hours=23,minutes=59)
    vector=pd.merge_asof(pd.DataFrame({'trade_date':dates,'cutoff':cutoffs}),releases,left_on='cutoff',right_on='available_at',direction='backward')
    vector['age_days']=(vector.cutoff-vector.available_at).dt.total_seconds()/86400
    vector['source_available']=vector.available_at.notna() & vector.age_days.le(21)
    vector.loc[~vector.source_available,field_names]=np.nan
    loop=[]
    for date,cutoff in zip(dates,cutoffs):
        visible=[r for r in independent if r['available']<=cutoff.to_pydatetime()]
        assert visible
        latest=max(visible,key=lambda r:r['available']); age=(cutoff.to_pydatetime()-latest['available']).total_seconds()/86400
        expected=np.array([float(latest['values'][f]) if age<=21 else np.nan for f in field_names]); actual=vector.iloc[len(loop)]
        assert np.array_equal(expected,actual[field_names].to_numpy(float),equal_nan=True)
        assert actual.source_sha256==latest['source_sha256'] and age==actual.age_days
        assert actual.available_at<=cutoff and bool(actual.source_available)==(age<=21)
        if age>21:
            assert latest['release_date']=='2025-09-25' and pd.Timestamp('2025-10-16')<date<pd.Timestamp('2025-11-21')
        loop.append({'trade_date':date,'release_date':latest['release_date'],'source_sha256':latest['source_sha256'],'age_days':age,'source_available':age<=21})
    boundaries=[]
    for i,row in releases.iterrows():
        previous=None if i==0 else releases.iloc[i-1].source_sha256
        points=[row.available_at-pd.Timedelta(microseconds=1),row.available_at,row.available_at+pd.Timedelta(microseconds=1)]
        actual=pd.merge_asof(pd.DataFrame({'cutoff':points}),releases[['available_at','source_sha256']],left_on='cutoff',right_on='available_at',direction='backward')
        for j,expected in enumerate([previous,row.source_sha256,row.source_sha256]):
            visible=[r for r in independent if r['available']<=points[j].to_pydatetime()]
            chosen=max(visible,key=lambda r:r['available'])['source_sha256'] if visible else None
            assert chosen==expected and (pd.isna(actual.iloc[j].source_sha256) if expected is None else actual.iloc[j].source_sha256==expected)
        boundaries.append({'release_date':row.release_date,'available_at':row.available_at.isoformat(),'previous_source':previous,'current_source':row.source_sha256,'three_checks_passed':True})
    assert vector.source_available.any() and (~vector.source_available).any()
    assert np.isfinite(vector.loc[vector.source_available,field_names].to_numpy(float)).all()
    assert vector.loc[~vector.source_available,field_names].isna().to_numpy().all()
    releases.to_parquet(OUT/'release-original-fields.parquet',index=False); vector.to_parquet(OUT/'daily-original-fields.parquet',index=False)
    pd.DataFrame(loop).to_parquet(OUT/'independent-daily-selection.parquet',index=False)
    write_json(OUT/'independent-table-values.json',raw_tables); write_json(OUT/'publication-boundaries.json',boundaries)
    validation={'full_daily_and_market_validation_passed':True,'daily_rows':len(vector),'fields':len(field_names),
        'daily_field_cells_checked':len(vector)*len(field_names),'weekly_original_rows':len(releases),'independent_original_cells_checked':len(releases)*24,
        'boundary_clock_checks':len(boundaries)*3,'all_daily_cells_and_source_choices_equal':True,'full_provider_targets_and_quotes_checked':True,
        'all_nonzero_base_targets_preserved':True,'available_days':int(vector.source_available.sum()),'unavailable_days':int((~vector.source_available).sum()),
        'unavailable_trade_dates':[d.date().isoformat() for d in vector.loc[~vector.source_available,'trade_date']],
        'max_age_days':float(vector.age_days.max()),'missing_source_policy':'All24fields missing after21days;future candidate must use unchangedBase. Only documented shutdown explains these dates.',
        'conditional_date_bound_only':True,'first_vintage_certified':False,'deployment_qualified':False,'new_economic_candidates_or_accounts':0,
        'actual_validator_ref':ref(__file__)}
    write_json(OUT/'daily-validation.json',validation); print(json.dumps(validation,ensure_ascii=False),flush=True)


if __name__=='__main__': main()
