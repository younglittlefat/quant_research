"""Prepare Source158 real markets and independent original-quarter clock views."""
from decimal import Decimal
from email import message_from_string
from email.utils import parsedate_to_datetime
from pathlib import Path
import json, re, shutil
import numpy as np
import pandas as pd
import aer_safe_input_prepare as market_helper
from aer_external_input_source import ROOT, OUT, PREP, TRIAL, CODE, QUARTERS, FIELDS, QUALIFIED, AMBIGUOUS, ledger, ref
from aer_external_quarter_inspect import strip, norm, number
from aer_treasury_calendar_source import decode_html
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

def restore(s,pf):
    proofs=[]
    for label,selection in [('source157',pf['source157_selection']),('market150',pf['market_selection'])]:
        for name,obj in selection.items():
            relative=name.removeprefix('inputs/market148/') if label=='market150' else name
            dest=OUT/'inputs'/label/relative; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(s.resolve(obj['sha256']),dest)
            assert file_hash(dest)==obj['sha256'] and dest.stat().st_size==obj['byte_size']
            proofs.append({'source':label,'member':name,'ref':obj,'destination':dest.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json',{'references':proofs,'all_NAS_hashes_equal':True}); return proofs

def source(pf):
    folder=OUT/'inputs/source157'; articles=read_json(folder/'original-articles.json'); tables=read_json(folder/'original-tables.json')
    rows={}; validation=[]; fields={v['field']:v for v in pf['field_registry']}
    for original in pf['originals']:
        c=original['call']; a=next(a for a in articles if a['index']==original['index']); kind=a['kind']; q=a['quarter']
        rawfile=folder/f"raw/{a['index']:03}/response.body"; headerfile=folder/f"raw/{a['index']:03}/headers.txt"
        assert file_hash(rawfile)==a['source_ref']['sha256']==c['body_ref']['sha256'] and file_hash(headerfile)==c['headers_ref']['sha256']
        text,encoding=decode_html(rawfile.read_bytes(),c['content_type']); assert text==(folder/f"raw/{a['index']:03}/decoded.html").read_text(encoding='utf-8')
        release=re.search(r'var\s+RELEASETIME\s*=\s*"([^"]+)"',text)[1]; pub=re.search(r'<meta name="PubDate" content="([^"]+)"',text)[1]
        assert release==a['release_time'] and release[:10]==pub==a['PubDate']==a['url_date']
        own=pd.Timestamp(release).tz_localize('Asia/Shanghai'); available=max(own,own.normalize()+pd.Timedelta(hours=20)).tz_convert('UTC')
        captured=pd.Timestamp(c['finished_at']).tz_convert('UTC'); assert pd.Timestamp(c['started_at'])<=captured and c['finished_at']==a['captured_at']
        headers=message_from_string(headerfile.read_text(encoding='utf-8')); modified_text=headers.get('Last-Modified'); assert modified_text==a['http_last_modified']==c['http_last_modified']
        modified=pd.Timestamp(parsedate_to_datetime(modified_text)).tz_convert('UTC') if modified_text else pd.NaT
        version=max([available,captured]+([] if pd.isna(modified) else [modified]))
        choices=[t for t in tables if t['article_index']==a['index'] and not t['cumulative']]; assert len(choices)==1; table=choices[0]
        assert table['quarter']==q and not a['first_vintage_certified'] and a['historical_available_at'] is None
        rawtables=re.findall(r'<table\b[^>]*>.*?</table>',text,re.I|re.S); rawtable=rawtables[table['source_table_index']]
        rawrows=re.findall(r'<tr\b[^>]*>(.*?)</tr>',rawtable,re.I|re.S)
        cells=[[strip(x) for x in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',row,re.I|re.S)] for row in rawrows]
        column=3 if kind=='bop' else 2; assert '亿美元' in norm(cells[0][column]) and len(cells)==len(table['rows'])+1
        record=rows.setdefault(q,{'quarter':q}); count=0
        for row,raw in zip(table['rows'],cells[1:]):
            field=f"{kind}_r{row['row_number']:02}"; assert field in FIELDS and int(norm(raw[1]))==row['row_number']
            assert norm(raw[0])==norm(row['label'])==norm(fields[field]['labels_by_quarter'][q])
            value=number(raw[column]); assert value==Decimal(row['values']['USD']['value'])
            record[field]=float(value); count+=1
        for name,value in {'release_at':own.tz_convert('UTC'),'available_at':available,'captured_at':captured,'http_last_modified':modified,
            'version_available_at':version,'original_sha256':file_hash(rawfile),'url':a['url']}.items(): record[f'{kind}_{name}']=value
        validation.append({'kind':kind,'quarter':q,'original_ref':ref(rawfile),'header_ref':ref(headerfile),'table_id':table['id'],'printed_USD_values_equal':count,
            'release_at':own.isoformat(),'available_at':available.isoformat(),'captured_at':captured.isoformat(),
            'http_last_modified':None if pd.isna(modified) else modified.isoformat(),'version_available_at':version.isoformat(),'raw_encoding':encoding})
    assert sorted(rows)==QUARTERS
    quarter=pd.DataFrame([rows[q] for q in QUARTERS]); assert np.isfinite(quarter[FIELDS].to_numpy()).all() and quarter[FIELDS].size==1890
    quarter['available_at']=quarter.apply(lambda r:max(r.bop_available_at,r.iip_available_at),axis=1)
    quarter['version_available_at']=quarter.apply(lambda r:max(r.bop_version_available_at,r.iip_version_available_at),axis=1)
    quarter.to_parquet(OUT/'original-quarter-input.parquet',index=False)
    write_json(OUT/'source-validation.json',{'originals':42,'original_USD_values_equal':1890,'records':validation,'field_registry':pf['field_registry'],
        'raw_fields':FIELDS,'qualified_semantic_fields':QUALIFIED,'renamed_raw_only_fields':AMBIGUOUS,'no_alias_merge':True,'first_vintage_certified':False})
    return quarter

def daily(quarter,dates,clock,name):
    events=quarter[[clock]].rename(columns={clock:'event_clock'}).copy(); events['quarter_index']=np.arange(len(quarter)); events=events.sort_values(['event_clock','quarter_index'])
    events['selected_index']=events.quarter_index.cummax()
    left=pd.DataFrame({'formation_date':dates.strftime('%Y-%m-%d')}); left['cutoff']=pd.to_datetime(left.formation_date+'T23:59:00+08:00',utc=True)
    matched=pd.merge_asof(left,events[['event_clock','selected_index']],left_on='cutoff',right_on='event_clock',direction='backward')
    maxage=read_json(OUT/'plan.json')['source_contract']['max_publication_age_calendar_days']; records=[]; count=0
    for _,day in matched.iterrows():
        visible=quarter.loc[quarter['bop_'+clock].le(day.cutoff)&quarter['iip_'+clock].le(day.cutoff)]
        expected=-1 if visible.empty else int(visible.index.max()); assert (expected==-1 and pd.isna(day.selected_index)) or day.selected_index==expected
        record={'formation_date':day.formation_date,'cutoff':day.cutoff,'view':name,'quarter':None,'bop_original_sha256':None,'iip_original_sha256':None,
            'bop_publication_age_days':None,'iip_publication_age_days':None,'selected_available_at':pd.NaT,'usable':False,'unavailable_reason':'no_common_visible_quarter',**{f:np.nan for f in FIELDS}}
        if expected>=0:
            row=quarter.iloc[expected]; ages={k:(day.cutoff.tz_convert('Asia/Shanghai').date()-row[k+'_release_at'].tz_convert('Asia/Shanghai').date()).days for k in ['bop','iip']}
            usable=all(0<=v<=maxage for v in ages.values()); assert row[clock]<=day.cutoff
            record.update(quarter=row.quarter,bop_original_sha256=row.bop_original_sha256,iip_original_sha256=row.iip_original_sha256,
                bop_publication_age_days=ages['bop'],iip_publication_age_days=ages['iip'],selected_available_at=row[clock],usable=usable,unavailable_reason=None if usable else 'stale_publication')
            if usable:
                for f in FIELDS: record[f]=float(row[f]); assert record[f]==float(visible.iloc[-1][f]); count+=1
        records.append(record)
    frame=pd.DataFrame(records); frame.to_parquet(OUT/f'daily-{name}-input.parquet',index=False); events.to_parquet(OUT/f'{name}-source-events.parquet',index=False)
    probes=[]
    for _,row in quarter.iterrows():
        for kind in ['bop','iip']:
            for offset in [-1,0]:
                point=row[kind+'_'+clock]+pd.Timedelta(offset,unit='ns'); permitted=quarter.loc[quarter['bop_'+clock].le(point)&quarter['iip_'+clock].le(point)]
                expected=-1 if permitted.empty else int(permitted.index.max()); past=events.loc[events.event_clock.le(point)]
                got=-1 if past.empty else int(past.iloc[-1].selected_index); assert got==expected
                probes.append({'source_kind':kind,'source_quarter':row.quarter,'offset_ns':offset,'clock':point.isoformat(),'selected_quarter':None if got<0 else quarter.iloc[got].quarter})
    write_json(OUT/f'{name}-boundary-checks.json',probes)
    ages=frame[['bop_publication_age_days','iip_publication_age_days']].stack().dropna()
    return {'view':name,'clock_field':clock,'actual_dates_checked':len(frame),'independent_selector_rows_equal':len(frame),'source_boundary_checks':len(probes),
        'usable_days':int(frame.usable.sum()),'unavailable_days':int((~frame.usable).sum()),'unavailable_reasons':frame.unavailable_reason.dropna().value_counts().to_dict(),
        'raw_daily_values_equal':count,'qualified_daily_values_equal':int(frame.usable.sum())*len(QUALIFIED),'renamed_daily_raw_values':int(frame.usable.sum())*len(AMBIGUOUS),
        'max_publication_age_days':None if ages.empty else int(ages.max()),'first_quarter':frame.iloc[0].quarter,'last_quarter':frame.iloc[-1].quarter,
        'transitions':frame.loc[frame.quarter.ne(frame.quarter.shift())&frame.quarter.notna(),['formation_date','quarter']].to_dict('records'),
        'all_dependencies_before_cutoff':True}

def run():
    l=ledger(); s=CentralStore(); assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'inputs').exists()
    pf=read_json(PREP/'preflight.json'); plan=read_json(OUT/'plan.json')
    for n in CODE: assert file_hash(ROOT/n)==pf['code_refs'][n]['sha256']
    shutil.copyfile(__file__,OUT/Path(__file__).name); proofs=restore(s,pf); print(json.dumps({'restored_members':len(proofs),'market_members':565}),flush=True)
    l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=1800)
    quarter=source(pf); market_helper.OUT=OUT; market_helper.PREP=PREP
    write_json(OUT/'market-invocation.json',{'helper_ref':ref(ROOT/'tools/aer_safe_input_prepare.py'),'function':'market','overrides':{'OUT':str(OUT),'PREP':str(PREP)},'actual_prepare_not_cached':True})
    dates=market_helper.market(pf,proofs); print(json.dumps({'actual_market_prepare':True,'carriers':44,'dates':len(dates),'raw_quarter_values':1890}),flush=True)
    page=daily(quarter,dates,'available_at','page-publication'); captured=daily(quarter,dates,'version_available_at','captured-version')
    ready=page['usable_days']==1222 and page['raw_daily_values_equal']==109980 and page['qualified_daily_values_equal']==102648
    assert captured['usable_days']==0 and captured['unavailable_reasons']=={'no_common_visible_quarter':1222}
    write_json(OUT/'daily-input-review.json',{'page_publication':page,'captured_version':captured,'first_vintage_certified':False})
    limits=('Only latest common quarter in the 21-quarter original USD scope. All 90 raw values retained; six renamed IIP debt rows have no cross-period semantic qualification, leaving 84 stable-label fields conditionally eligible. '
        'Primary income is not investment income; IIP changes are not measured capital transactions or returns. No pre2021Q1, lag/difference or longer-lookback qualification. '
        'No YTD or current-series backfill; retain 436 original cumulative and 681 current-version differences. Page-clock computability assumes the retained page version at its own publication time; strict first-vintage, opening depth, production equivalence, economic efficacy and deployment remain uncertified.')
    qualification={'source_ready_for_development':ready,'qualification_kind':'conditional_retained_page_version_only_with_semantic_field_scope',
        'actual_provider_prepare_completed':True,'carriers':44,'market_members_copied':565,'actual_formation_dates':1222,'base_target_cells_equal':53768,'component_mask_cells_equal':53768,
        'originals':42,'quarters':21,'original_USD_values':1890,'raw_fields':FIELDS,'qualified_semantic_fields':QUALIFIED,'renamed_raw_only_fields':AMBIGUOUS,
        'page_clock_usable_days':page['usable_days'],'captured_version_usable_days':captured['usable_days'],'raw_daily_values':page['raw_daily_values_equal'],'qualified_daily_values':page['qualified_daily_values_equal'],
        'strict_historical_PIT_qualified':False,'first_vintage_certified':False,'deployment_allowed':False,'candidate_designed':False,'new_accounts':0,'limits':limits}
    write_json(OUT/'input-qualification.json',qualification)
    write_json(OUT/'review.json',{'status':'inconclusive','execution_completed':True,**qualification,
        'observed':f"All 565 real market members restored; actual 44-carrier / 1222-date preparation reproduces 53768 Base target and mask cells. 42 originals / 1890 USD values independently checked. Page view covers {page['usable_days']} days / {page['raw_daily_values_equal']} raw values, with {page['qualified_daily_values_equal']} values in the 84-field semantic scope; captured-version view covers zero historical days.",
        'explanation':'Full declared raw inputs are computationally available under the explicit retained-page assumption. Six renamed debt fields remain separately unqualified for cross-period meaning; 84 stable-label fields may support conditional development only after exact mechanism/history review. Captured versions cannot prove historical first vintage or replacement.',
        'memory_application':plan['memory_application'],'failure_boundary':limits+' All old failures, including R08/A203 and 157 JSON normalization, exposure and scientific/future-confirmation gates remain.',
        'reopen_condition':'Only a specific field/clock/market defect or independent vintage/renamed-debt-definition evidence reopens the completed scope. Additional lookback or semantic fields must be complete before design.',
        'next_action':'After NAS and fresh-process acceptance, perform fresh central searches and reopen exact legacy definitions for a distinct mechanism supported by the latest 84 qualified original fields. Freeze no A214 formula until any additional dependencies are actually complete. Do not relabel primary income as investment income, stocks as flows, or retune R08/A203; retain at most two confirmations of at least252 unoccurred trading days.',
        'candidate_returns':None,'candidate_full_return':None})
    print(json.dumps({'page':{k:v for k,v in page.items() if k!='transitions'},'captured':{k:v for k,v in captured.items() if k!='transitions'},'source_ready_for_conditional_development':ready}),flush=True)

if __name__=='__main__': run()
