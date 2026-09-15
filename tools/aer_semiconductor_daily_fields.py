"""Exact retained PDF fields, metadata bounds and complete actual daily inputs."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import json
import re

import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-semiconductor-daily-input-v1'
PREP=ROOT/'artifacts/aer-semiconductor-daily-preparation-v1'
REGIONS=['Americas','Europe','Japan','China','Asia Pacific/All Other','Total']
FIELDS=['americas','europe','japan','china','asia_pacific_all_other','worldwide']


def pdf_clock(value):
    """Require the full timestamp and an explicit timezone actually printed in metadata."""
    match=re.fullmatch(r"D:(\d{14})(Z(?:00'00')?|[+-]\d{2}'\d{2}')",value or '')
    if not match: raise ValueError('PDF metadata lacks a full explicit-zone timestamp')
    stamp=datetime.strptime(match[1],'%Y%m%d%H%M%S'); zone=match[2]
    if zone.startswith('Z'): offset=timedelta(0)
    else:
        hours=int(zone[1:3]); minutes=int(zone[4:6])
        if hours>23 or minutes>59: raise ValueError('Invalid PDF timezone offset')
        offset=timedelta(hours=hours,minutes=minutes)*(1 if zone[0]=='+' else -1)
    return stamp.replace(tzinfo=timezone(offset)).astimezone(timezone.utc)


def html_clock(value):
    stamp=datetime.fromisoformat(value)
    if stamp.tzinfo is None or stamp.utcoffset() is None: raise ValueError('HTML clock has no explicit timezone')
    return stamp.astimezone(timezone.utc)


def choose(records, cutoff):
    eligible=[r for r in records if r['available_at']<=cutoff]
    return max(eligible,key=lambda r:r['period']) if eligible else None


def effective_events(records):
    """An arriving historical revision must not regress the latest report month."""
    chosen=None; events=[]
    for row in sorted(records,key=lambda r:(r['available_at'],r['period'])):
        if chosen is None or row['period']>chosen['period']:
            chosen=row
            if events and events[-1]['available_at']==row['available_at']: events[-1]=row
            else: events.append(row)
    return events


def original_fields():
    source=OUT/'source113'; original=read_json(source/'history-read-coordinates.json')
    assert len(original['original_PDFs'])==65 and len(original['required_months'])==62
    assert not original['missing_table_months'] and not original['duplicate_table_months']
    releases={r['source']['url']:r for r in original['release_pages']}
    records=[]; all_raw=[]; sums=[]; methods=[]
    for pdf in original['original_PDFs']:
        assert pdf['status']=='two_extractors_equal'
        assert file_hash(source/pdf['source']['file'])==pdf['source']['sha256']
        parent=releases[pdf['source']['parent']['url']]
        assert parent['source']['sha256']==pdf['source']['parent']['sha256']
        assert file_hash(source/parent['source']['file'])==parent['source']['sha256']
        assert len(parent['datePublished'])==1 and len(parent['dateModified'])<=1
        stamps={'published':html_clock(parent['datePublished'][0]),
                'PDF_created':pdf_clock(pdf['metadata']['/CreationDate']),
                'PDF_modified':pdf_clock(pdf['metadata']['/ModDate'])}
        if parent['dateModified']: stamps['modified']=html_clock(parent['dateModified'][0])
        available=max(stamps.values()); table=pdf['table']; rows=table['rows']
        divisor=Decimal(1000000) if table['printed_unit']=="000's omitted" else Decimal(1)
        assert table['printed_unit'] in ['Billions',"000's omitted"] and len(rows)==18
        values={}; radii={}
        for panel in range(3):
            assert [r['region'] for r in rows[panel*6:panel*6+6]]==REGIONS
            for region,row in zip(FIELDS,rows[panel*6:panel*6+6]):
                raw=row['original_cells']; assert len(raw)==3
                numbers=[Decimal(s.replace(',','')) for s in raw]
                assert all(v.is_finite() for v in numbers)
                assert numbers[0]>0 and numbers[1]>0
                current=numbers[1]/divisor
                assert abs(float(current)-row['current_billions'])<1e-12
                if panel==0:
                    values[region]=current; radii[region]=Decimal(10)**numbers[1].as_tuple().exponent/divisor/2
                else: assert values[region]==current
                all_raw.append({'period':table['period'],'panel':panel,'region':row['region'],
                                'original_cells':raw,'printed_unit':table['printed_unit'],'source_sha256':pdf['source']['sha256']})
        difference=sum(values[r] for r in FIELDS[:-1])-values['worldwide']
        tolerance=sum(radii.values())
        sums.append({'period':table['period'],'difference_billions':str(difference),'combined_half_units':str(tolerance),
                     'rounding_intervals_overlap':abs(difference)<=tolerance})
        key=f"{parent['source']['group']}-{parent['source']['index']:03}-html.json"
        text=' '.join(read_json(source/'read-fixed'/key)['lines'])
        method='threemonthmovingaverage' in re.sub('[^a-z]','',text.lower())
        methods.append({'period':table['period'],'explicit_3MMA_statement_in_parent':method,'parent_sha256':parent['source']['sha256']})
        records.append({'period':table['period'],'available_at':available,'published_at':stamps['published'],
            'source_sha256':pdf['source']['sha256'],'parent_sha256':parent['source']['sha256'],
            'values':values,'stamps':{k:v.isoformat() for k,v in stamps.items()},
            'delay_from_publication_days':(available-stamps['published']).total_seconds()/86400,
            'qualified_semantics':'retained_PDF_reported_nominal_current_3MMA_USD_billions',
            'first_vintage_certified':False})
    assert len({r['period'] for r in records})==65 and len(all_raw)*3==3510
    assert all(r['rounding_intervals_overlap'] for r in sums)
    assert any(r['explicit_3MMA_statement_in_parent'] for r in methods)
    write_json(OUT/'all-original-cells.json',{'rows':all_raw,'numeric_cells':3510,'third_panel_uniform_period_qualified':False})
    write_json(OUT/'reported-vintages.json',{'records':[{**r,'available_at':r['available_at'].isoformat(),
        'published_at':r['published_at'].isoformat(),'values':{k:str(v) for k,v in r['values'].items()}} for r in records],
        'current_regional_sum_checks':sums,'parent_3MMA_statements':methods,'eligible_fields':FIELDS,
        'source113_failure_and_original_cell_archive':'source113','first_vintage_certified':False})
    return records


def actual_market(mandate, preflight):
    root=OUT/'market110'; prior=read_json(root/'market-validation.json')
    assert prior['carriers']==44 and prior['native_tables_equal']==42
    original=read_json(root/'base-provider.json'); assert original==mandate['benchmarks']['deployed']
    config=deepcopy(original['config']); oldroot=ROOT/'artifacts/aer-energy-annual-input-v1'
    config['snapshot_root']=str(root/'snapshot44')
    references=[config[k] for k in ['batch_result_ref','calendar_ref','decisions_ref','execution_access_ref'] if config.get(k)]
    references += [r['evidence_ref'] for r in config['permission_receipts']]
    for item in references:
        item['path']=str(root/Path(item['path']).relative_to(oldroot))
        assert file_hash(item['path'])==item['sha256']
    assert len(config['permission_receipts'])==9
    for permission in config['permission_receipts']:
        assert permission['status']=='verified' and permission['points']<=8000
    prepared=aer_actual.prepare({'config':config,'workspace':str(ROOT),'execution':mandate['execution'],
        'constraints':mandate['constraints'],'window':{'start':'2021-07-01','end':'2026-07-16'}})
    dates=prepared['sessions']; targets=prepared['targets']; codes=list(targets.columns)
    assert prepared['source_preflight']['execution_inputs_ready'] and len(codes)==44
    assert len(dates)==1222 and dates.is_unique and dates.is_monotonic_increasing
    assert dates[0]==pd.Timestamp('2021-07-01') and dates[-1]==pd.Timestamp('2026-07-16')
    library=pd.read_parquet(root/'return-library44.parquet').set_index('trade_date')
    observed=pd.read_parquet(root/'observed-components44.parquet').set_index('trade_date')
    library.index=pd.to_datetime(library.index); observed.index=pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates)
    assert set(library)==set(observed)==set(codes) and np.isfinite(library.iloc[1:].to_numpy()).all()
    selection=read_json(PREP/'selection.json')
    expected=pd.read_parquet(root/selection['target_file']).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1),expected.sort_index(axis=1),check_names=False,check_exact=True)
    quote_checks=[]
    for field,frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame)==set(codes)
        assert np.isfinite(frame.to_numpy()).all()
        assert (frame.to_numpy()>=0).all() if field=='volume' else (frame.to_numpy()>0).all()
        quote_checks.append({'field':field,'shape':list(frame.shape),'finite_cells':int(frame.size),
            'zero_cells':int((frame==0).to_numpy().sum())})
    reconstructed=prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0)&library.reindex(columns=codes).notna()
    pd.testing.assert_frame_equal(reconstructed,observed.reindex(columns=codes),check_names=False,check_exact=True)
    exceptions=[]
    for i,j in zip(*np.where(~reconstructed.to_numpy())):
        code=codes[j]; day=dates[i]; volume=float(prepared['adapter'].quotes['volume'].at[day,code])
        if pd.isna(library.at[day,code]): assert i==0; reason='initial_economic_return'
        else: assert volume==0; reason='source_backed_zero_volume_no_trade'
        exceptions.append({'date':day.date().isoformat(),'code':code,'reason':reason,'volume':volume})
    write_json(OUT/'market-input-check.json',{'actual_provider_preflight':preflight,'source_preflight':prepared['source_preflight'],
        'calendar_sessions':1222,'carriers':44,'permission_receipts':config['permission_receipts'],'tushare_points_ceiling':8000,
        'original_provider':original,'actual_relocated_config':config,'snapshot_identity':prepared['adapter'].snapshot.identity,
        'raw_quote_checks':quote_checks,'base_target_cells_equal':int(targets.size),'all_nonzero_base_targets_preserved':True,
        'component_mask_cells_equal':int(reconstructed.size),'source_backed_component_exceptions':exceptions,
        'zero_volume_means_no_execution':True,'first_vintage_and_opening_depth_certified':False,'accounts_executed':0})
    reconstructed.rename_axis('trade_date').reset_index().to_parquet(OUT/'verified-component-observed.parquet',index=False)
    return dates


def vector_choices(records, cutoffs):
    event_rows=[{'available_at':pd.Timestamp(r['available_at']),'period':r['period'],'source_sha256':r['source_sha256'],
                 **{k:float(v) for k,v in r['values'].items()}} for r in effective_events(records)]
    events=pd.DataFrame(event_rows).sort_values('available_at')
    return pd.merge_asof(pd.DataFrame({'cutoff':cutoffs}),events,left_on='cutoff',right_on='available_at',direction='backward')


def validate():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); state=ledger.status()['state']
    assert state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['status']=='running'
    assert state['lease']['token']==read_json(OUT/'execution.json')['token']
    assert read_json(OUT/'source-reuse.json')['complete'] and not (OUT/'daily-validation.json').exists()
    mandate=deepcopy(ledger.mandate(state)); preflight=ledger.preflight()
    records=original_fields(); dates=actual_market(mandate,preflight)
    cutoffs=(dates+pd.Timedelta(hours=23,minutes=59)).tz_localize('Asia/Shanghai').tz_convert('UTC')
    vector=vector_choices(records,cutoffs); vector.insert(0,'trade_date',dates)
    loop=[]
    for i,cutoff in enumerate(cutoffs):
        selected=choose(records,cutoff.to_pydatetime()); assert selected is not None
        row=vector.iloc[i]; assert selected['period']==row.period and selected['source_sha256']==row.source_sha256
        assert selected['available_at']==row.available_at.to_pydatetime() and selected['available_at']<=cutoff.to_pydatetime()
        expected=np.array([float(selected['values'][k]) for k in FIELDS]); actual=row[FIELDS].to_numpy(float)
        np.testing.assert_array_equal(actual,expected)
        loop.append({'trade_date':dates[i],'period':selected['period'],'source_sha256':selected['source_sha256'],
            'conditional_age_days':(cutoff.to_pydatetime()-selected['available_at']).total_seconds()/86400})
    assert vector.period.is_monotonic_increasing and np.isfinite(vector[FIELDS].to_numpy()).all()
    vector['conditional_age_days']=[r['conditional_age_days'] for r in loop]
    vector['source_available']=True
    vector.to_parquet(OUT/'daily-reported-sales.parquet',index=False)
    pd.DataFrame(loop).to_parquet(OUT/'independent-daily-selection.parquet',index=False)
    boundaries=[]
    for stamp in sorted({r['available_at'] for r in records}):
        points=pd.DatetimeIndex([stamp-timedelta(microseconds=1),stamp,stamp+timedelta(microseconds=1)])
        actual=vector_choices(records,points)
        choices=[]
        for i,point in enumerate(points):
            selected=choose(records,point.to_pydatetime())
            if selected is None: assert pd.isna(actual.iloc[i].period)
            else:
                assert actual.iloc[i].period==selected['period'] and actual.iloc[i].source_sha256==selected['source_sha256']
            choices.append(selected['period'] if selected else None)
        boundaries.append({'available_at':stamp.isoformat(),'minus_exact_plus_microsecond_periods':choices,'checks_passed':3})
    openings=(dates+pd.Timedelta(hours=9,minutes=30)).tz_localize('Asia/Shanghai').tz_convert('UTC')
    open_view=vector_choices(records,openings); open_view.insert(0,'trade_date',dates)
    open_rows=[]
    for i,day in enumerate(dates):
        selected=choose(records,openings[i].to_pydatetime()); assert selected is not None
        assert open_view.iloc[i].period==selected['period'] and open_view.iloc[i].source_sha256==selected['source_sha256']
        next_open=openings[i+1] if i+1<len(dates) else None
        if next_open is not None: assert cutoffs[i]<next_open
        open_rows.append({'formation_date':day.date().isoformat(),'formation_cutoff_UTC':cutoffs[i].isoformat(),
            'formation_period':vector.iloc[i].period,'same_day_0930_period':selected['period'],
            'next_session_0930_UTC':next_open.isoformat() if next_open is not None else None,
            'last_date_has_no_in_window_next_execution':next_open is None})
    open_view.to_parquet(OUT/'opening-clock-audit.parquet',index=False)
    write_json(OUT/'formation-execution-clock.json',open_rows); write_json(OUT/'publication-boundaries.json',boundaries)
    picked=set(vector.period); required=read_json(OUT/'source113/history-read-coordinates.json')['required_months']
    validation={'full_daily_and_market_validation_passed':True,'daily_rows':1222,'eligible_fields':FIELDS,
        'daily_field_cells_checked':1222*6,'original_raw_table_cells_preserved':3510,'original_current_field_cells':65*6,
        'boundary_clock_checks':len(boundaries)*3,'all_daily_cells_and_source_choices_equal':True,
        'all_nonzero_base_targets_preserved':True,'full_actual_44carrier_provider_checked':True,'carriers':44,
        'available_days':1222,'unavailable_days':0,'initial_selected_period':vector.iloc[0].period,
        'final_selected_period':vector.iloc[-1].period,'selected_monthly_periods':len(picked),
        'required_periods_not_selected':sorted(set(required)-picked),
        'max_conditional_age_days':float(vector.conditional_age_days.max()),
        'metadata_delayed_reports':sum(r['available_at']>r['published_at'] for r in records),
        'metadata_delay_max_days':max(r['delay_from_publication_days'] for r in records),
        'formation_vs_same_day_open_period_differences':sum(a!=b for a,b in zip(vector.period,open_view.period)),
        'monthly_period_never_regresses':True,'conditional_retained_version_only':True,
        'eligible_semantics':'Six retainedPDF current nominal3MMA sales levels, not shipment units; other original48cells are audit evidence.',
        'first_vintage_certified':False,'third_panel_uniform_economic_semantics_qualified':False,
        'deployment_qualified':False,'new_network_source_calls':0,'new_economic_candidates_or_accounts':0,'validator_ref':ref(__file__)}
    write_json(OUT/'daily-validation.json',validation)
    print(json.dumps(validation,ensure_ascii=False),flush=True)


if __name__=='__main__': validate()
