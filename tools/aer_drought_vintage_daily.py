"""Validate source87 original report fields on every real Base date."""
from copy import deepcopy
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import shutil

from aer_drought_vintage import literal_rows

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import canonical_hash
from quant_research.lanes import aer_actual
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-drought-vintage-v1'
FIELDS=['None','D0','D1','D2','D3','D4']
CATALOGUE=[{'field':area.lower()+'_'+form+'_'+field.lower(),'area':area,
    'statistic_format':'1' if form=='cumulative' else '2','original_field':field,'unit':'percent_area'}
    for area in ['CONUS','Total'] for form in ['cumulative','category'] for field in FIELDS]

def main():
    inspection=read_json(OUT/'vintage-inspection.json')
    assert inspection['separate_vintage_source_gate_passed'],'Separate-vintage source gate required before daily or market work'
    source=OUT/'source86'
    clock=read_json(OUT/'clock-review.json')
    assert not clock['additional_unhandled_publication_anomalies']
    assert clock['conditional_date_bound_only'] and not clock['first_vintage_certified']
    assert not (OUT/'daily-validation.json').exists() and not (OUT/'market-reuse-mapping.json').exists()
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state']; trial=state['trials']['AER-DROUGHT-VINTAGE-87']
    assert trial['status']=='running' and state['lease']['token']==read_json(OUT/'execution.json')['token']
    mandate=deepcopy(ledger.mandate(state)); actual_preflight=ledger.preflight()
    mapping=[]
    def copy_object(obj,destination,origin):
        actual=store.resolve(obj['sha256']); assert file_hash(actual)==obj['sha256']
        destination.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(actual,destination)
        assert file_hash(destination)==obj['sha256']
        mapping.append({'origin':origin,'sha256':obj['sha256'],'destination':destination.relative_to(OUT).as_posix(),'bytes':destination.stat().st_size})
    for name,destination in [('aer-ready-base-v3','ready'),('aer-day-night-data-v1','observed')]:
        bundle_ref=ref(ROOT/'artifacts'/name/'artifact_bundle.json'); manifest=read_json(store.resolve(bundle_ref['sha256']))
        for rel,obj in manifest['files'].items(): copy_object(obj,OUT/'market'/destination/rel,{'bundle_sha256':bundle_ref['sha256'],'member':rel})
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
    assert observed['159985.SZ'].astype(bool).all()
    permissions=read_json(ready/'permission-receipts.json')
    assert len(permissions)==6
    for permission in permissions:
        assert permission['status']=='verified' and permission['points']<=8000
        assert file_hash(ready/'provider'/Path(permission['evidence_ref']['path']).name)==permission['evidence_ref']['sha256']
    # Reconstruct the provider's actual source and targets from verified NAS
    # bytes. No account engine or new candidate target is executed here.
    provider=deepcopy(mandate['benchmarks']['deployed']); config=provider['config']; original_config=deepcopy(config)
    snapshot=Path(config['snapshot_root']); snapshot=snapshot if snapshot.is_absolute() else ROOT/snapshot
    raw_manifest=(snapshot/'manifest.json').read_bytes(); snapshot_manifest=json.loads(raw_manifest)
    target_snapshot=OUT/'market/snapshot'; target_snapshot.mkdir()
    (target_snapshot/'manifest.json').write_bytes(raw_manifest)
    for key,entry in snapshot_manifest['entries'].items():
        copy_object(entry,target_snapshot/entry['file'],{'snapshot_identity':config['snapshot_identity'],'entry':key})
    config['snapshot_root']=str(target_snapshot)
    for key in ['batch_result_ref','calendar_ref','decisions_ref','execution_access_ref']:
        if not config.get(key): continue
        obj=config[key]; path=OUT/'market/provider_sources'/(key+Path(obj['path']).suffix)
        copy_object(obj,path,{'provider_key':key}); config[key]={'path':str(path),'sha256':obj['sha256']}
    for index,permission in enumerate(config.get('permission_receipts',[])):
        obj=permission['evidence_ref']; path=OUT/'market/provider_sources'/('permission_'+str(index)+Path(obj['path']).suffix)
        copy_object(obj,path,{'provider_permission':index}); permission['evidence_ref']={'path':str(path),'sha256':obj['sha256']}
    request={'config':config,'workspace':str(ROOT),'execution':mandate['execution'],'constraints':mandate['constraints'],
        'window':{'start':'2021-07-01','end':'2026-07-16'}}
    prepared=aer_actual.prepare(request)
    assert prepared['sessions'].equals(dates) and prepared['source_preflight']['execution_inputs_ready']
    assert set(prepared['targets'].columns)==set(returns)-{'trade_date'}
    accounts=read_json(ready/'accounts.json'); original_targets=pd.read_parquet(ready/'run/accounts'/accounts['2021-07-01_2026-07-16:normal']['account_id']/'frozen_targets.parquet').set_index('formation_date')
    pd.testing.assert_frame_equal(prepared['targets'].sort_index(axis=1),original_targets.sort_index(axis=1),check_names=False)
    quote_checks=[]
    for field,frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame.columns)==set(prepared['targets'].columns)
        carrier=frame['159985.SZ'].to_numpy(float)
        assert np.isfinite(carrier).all() and (carrier>0).all()
        quote_checks.append({'field':field,'shape':list(frame.shape),'soymeal_finite_positive_cells':len(carrier)})
    write_json(OUT/'market-reuse-mapping.json',mapping)
    write_json(OUT/'market-input-check.json',{'actual_provider_preflight':actual_preflight,'source_preflight':prepared['source_preflight'],
        'calendar_sessions':1222,'carriers':43,'tushare_points_ceiling':8000,'permission_receipts':permissions,
        'soymeal_observed_sessions':int(observed['159985.SZ'].sum()),'raw_quote_checks':quote_checks,
        'base_target_cells_equal':int(prepared['targets'].size),'all_nonzero_base_targets_preserved':True,
        'original_provider_config':original_config,'actual_reused_provider_config':config,
        'snapshot_identity':prepared['adapter'].snapshot.identity,'old_valuation_only_and_initial_return_semantics_preserved':True,
        'account_engine_or_candidate_executed':False,'first_vintage_and_opening_depth_certified':False})
    pdfs=read_json(source/'pdf-original-field-records.json'); weeks=read_json(OUT/'vintage-weeks.json')
    by_pdf={(row['map_date'],row['area'],row['statistic_format']):row for row in pdfs}
    original_text={}
    for row in pdfs:
        path=source/row['text_file']; assert file_hash(path)==row['text_sha256']
        values,_=literal_rows(path.read_text(encoding='utf-8'))
        key=(row['map_date'],row['area'],row['statistic_format'])
        assert key not in original_text
        original_text[key]=values['current']
    assert len(original_text)==1156
    release_rows=[]; independent=[]
    for week in weeks:
        assert week['all_four_dates_and_geographies_agree'] and len(week['release_dates'])==1
        date=week['release_dates'][0]
        available=(pd.Timestamp(date)+pd.Timedelta(days=1)).tz_localize('America/New_York').tz_convert('Asia/Shanghai').tz_localize(None)
        row={'map_date':pd.Timestamp(week['map_date']),'release_date':date,'available_at':available,
            'source_sha256':canonical_hash(dict(zip(week['pdfs'],week['source_sha256s'])))}
        for field in CATALOGUE:
            record=by_pdf[(week['map_date'],field['area'],field['statistic_format'])]
            row[field['field']]=float(record['current_original_values'][field['original_field']])
        release_rows.append(row)
        local=datetime.combine(datetime.strptime(date,'%Y-%m-%d').date()+timedelta(days=1),time.min,ZoneInfo('America/New_York'))
        china=local.astimezone(ZoneInfo('Asia/Shanghai')).replace(tzinfo=None)
        assert pd.Timestamp(china)==available
        independent.append({'week':week['map_date'],'available':china,'source_sha256':row['source_sha256']})
    releases=pd.DataFrame(release_rows).sort_values('available_at').reset_index(drop=True)
    assert len(releases)==289 and releases.available_at.is_unique and releases.map_date.is_monotonic_increasing
    field_names=[row['field'] for row in CATALOGUE]
    cutoffs=dates+pd.Timedelta(hours=23,minutes=59)
    vector=pd.merge_asof(pd.DataFrame({'trade_date':dates,'cutoff':cutoffs}),releases,left_on='cutoff',right_on='available_at',direction='backward',allow_exact_matches=True)
    vector['age_days']=(vector.cutoff-vector.available_at).dt.total_seconds()/86400
    vector['source_available']=vector.available_at.notna() & vector.age_days.le(21)
    vector.loc[~vector.source_available,field_names]=np.nan
    loop=[]
    for date,cutoff in zip(dates,cutoffs):
        visible=[r for r in independent if r['available']<=cutoff.to_pydatetime()]
        latest=max(visible,key=lambda r:r['available']) if visible else None
        age=None if latest is None else (cutoff.to_pydatetime()-latest['available']).total_seconds()/86400
        values=[]
        for field in CATALOGUE:
            value=np.nan if latest is None or age>21 else float(original_text[(latest['week'],field['area'],field['statistic_format'])][field['original_field']])
            values.append(value)
        index=len(loop); actual=vector.iloc[index]
        assert np.array_equal(np.array(values),actual[field_names].to_numpy(float),equal_nan=True)
        assert latest is not None and actual.source_sha256==latest['source_sha256'] and age==actual.age_days
        assert actual.available_at<=cutoff
        loop.append({'trade_date':date,'selected_map_date':latest['week'],'source_sha256':latest['source_sha256'],'age_days':age})
    boundaries=[]
    for index,row in releases.iterrows():
        expected_before=None if index==0 else releases.iloc[index-1].source_sha256
        points=[row.available_at-pd.Timedelta(microseconds=1),row.available_at,row.available_at+pd.Timedelta(microseconds=1)]
        actual=pd.merge_asof(pd.DataFrame({'cutoff':points}),releases[['available_at','source_sha256']],left_on='cutoff',right_on='available_at',direction='backward')
        expected=[expected_before,row.source_sha256,row.source_sha256]
        for pos,(point,source) in enumerate(zip(points,expected)):
            visible=[r for r in independent if r['available']<=point.to_pydatetime()]
            chosen=max(visible,key=lambda r:r['available'])['source_sha256'] if visible else None
            assert chosen==source
            assert (pd.isna(actual.iloc[pos].source_sha256) if source is None else actual.iloc[pos].source_sha256==source)
        boundaries.append({'map_date':row.map_date.date().isoformat(),'available_at':row.available_at.isoformat(),
            'immediately_before_source':expected_before,'at_and_after_source':row.source_sha256,'all_three_loop_and_asof_checks_equal':True})
    assert vector.source_available.all() and np.isfinite(vector[field_names].to_numpy(float)).all()
    releases.to_parquet(OUT/'release-original-fields.parquet',index=False)
    vector.to_parquet(OUT/'daily-original-fields.parquet',index=False)
    pd.DataFrame(loop).to_parquet(OUT/'independent-daily-selection.parquet',index=False)
    write_json(OUT/'field-catalogue.json',CATALOGUE); write_json(OUT/'publication-boundaries.json',boundaries)
    validation={'full_daily_and_market_validation_passed':True,'daily_rows':len(vector),'original_fields':len(field_names),
        'daily_field_cells':len(vector)*len(field_names),'weekly_original_rows':len(releases),'source_boundaries':len(boundaries),
        'boundary_clock_checks':3*len(boundaries),'all_daily_cells_loop_literal_text_equals_asof_original_pdf':True,
        'full_provider_targets_and_quotes_checked':True,'all_nonzero_base_targets_preserved':True,
        'available_days':int(vector.source_available.sum()),'unavailable_days':int((~vector.source_available).sum()),
        'min_source_age_days':float(vector.age_days.min()),'max_source_age_days':float(vector.age_days.max()),
        'conditional_date_bound_only':True,'first_vintage_certified':False,'deployment_qualified':False,
        'new_economic_candidates_or_accounts':0,'market_files_reused':len(mapping),'actual_validator_ref':ref(__file__)}
    write_json(OUT/'daily-validation.json',validation)
    print(json.dumps(validation,ensure_ascii=False),flush=True)

if __name__=='__main__': main()
