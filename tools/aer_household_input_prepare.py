"""Execute Source163 exactly once against frozen original pages and real Base."""
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path
import json, re, shutil, subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash
from aer_household_survey_source import inspect, ref, now, CURL
from aer_household_input_source import ROOT, OUT, PREP, FIELDS, PERIODS, REAL_ROWS, normalized_label

NUMBER=r'[+-]?\d+(?:\.\d+)?'
RATE=re.compile(r'('+NUMBER+r')(?:[（(]('+NUMBER+r')[）)])?')
SCOPE='季度收支数据中未包括居民自产自用部分的收入和消费，年度收支数据包括。'


def restore(s,pf):
    proofs=[]
    for group,selection in pf['selections'].items():
        for name,obj in selection.items():
            source=s.resolve(obj['sha256']);assert source.stat().st_size==obj['byte_size'] and file_hash(source)==obj['sha256']
            relative=name.removeprefix('inputs/market150/') if group=='market150' else name
            dest=OUT/'inputs'/group/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
            assert file_hash(dest)==obj['sha256']
            proofs.append({'source':group,'member':name,'ref':obj,'destination':dest.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json',{'references':proofs,'all_NAS_hashes_equal':True})
    return proofs


def capture_tail(pf):
    d=OUT/'raw/000';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt'
    row={'period':'2026Q2','url':pf['tail_url'],'started_at':now(),'request_performed':True}
    write_json(OUT/'tail-capture.json',{'calls':1,'sources':[row],'complete':False})
    command=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10',
        '--max-time','30','--max-redirs','0','--max-filesize',str(4*1024**2),'--user-agent','Mozilla/5.0',
        '--dump-header',str(header),'--output',str(body),'--write-out','%{json}',pf['tail_url']]
    try:
        process=subprocess.run(command,capture_output=True,timeout=40)
        (d/'curl-stdout.json').write_bytes(process.stdout);(d/'curl-stderr.txt').write_bytes(process.stderr)
        meta=json.loads(process.stdout.decode('utf-8'))
        row.update(returncode=process.returncode,http_status=meta['http_code'],redirects=meta['num_redirects'],content_type=meta['content_type'],normal_TLS_verification=True)
        assert process.returncode==0 and meta['http_code']==200 and meta['num_redirects']==0 and 0<body.stat().st_size<=4*1024**2
        decoded,projection=inspect(body.read_bytes(),meta['content_type']);(d/'decoded.html').write_bytes(decoded.encode('utf-8'));write_json(d/'inspection.json',projection)
        assert '2026年上半年居民收入和消费支出情况' in re.sub(r'\s+','',projection['visible_text']) or any(x.get('content')=='2026年上半年居民收入和消费支出情况' for x in projection['metadata'])
        row['status']='received'
    except Exception as exc:
        if isinstance(exc,subprocess.TimeoutExpired):
            (d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
        row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc));raise
    finally:
        row['finished_at']=now()
        if body.exists():row.update(body_ref=ref(body),bytes=body.stat().st_size)
        if header.exists():row['headers_ref']=ref(header)
        write_json(d/'receipt.json',row);write_json(OUT/'tail-capture.json',{'calls':1,'sources':[row],'complete':row.get('status')=='received'})
    return d


def load_original(d):
    receipt=read_json(d/'receipt.json');assert receipt['status']=='received' and receipt['http_status']==200 and receipt['redirects']==0
    assert file_hash(d/'response.body')==receipt['body_ref']['sha256'] and file_hash(d/'headers.txt')==receipt['headers_ref']['sha256']
    decoded,projection=inspect((d/'response.body').read_bytes(),receipt['content_type'])
    assert decoded==(d/'decoded.html').read_bytes().decode('utf-8') and projection==read_json(d/'inspection.json') and projection['two_table_parsers_equal']
    return receipt,projection


def raw_rows(projection):
    unique=[]
    for table in projection['regex_tables']:
        if table not in unique:unique.append(table)
    rows=[];stat_tables=[]
    for table in unique:
        numeric=[r for r in table if len(r)==3 and re.fullmatch(NUMBER,r[1])]
        if numeric:
            assert all(RATE.fullmatch(r[2]) for r in numeric)
            stat_tables.append(table);rows.extend(numeric)
    assert len(stat_tables)==2 and len(rows)==49
    return rows,unique


def own_clock(projection):
    clocks=[]
    for meta in projection['metadata']:
        if meta.get('name','').lower()=='pubdate':clocks.append(meta['content'])
    for heading in projection['headings']:
        clocks.extend(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?',heading['text']))
    stamps={pd.Timestamp(t).tz_localize('Asia/Shanghai') for t in clocks};assert len(stamps)==1
    return stamps.pop().tz_convert('UTC')


def byte_clocks(d,receipt):
    capture=pd.Timestamp(receipt['finished_at']).tz_convert('UTC');assert pd.Timestamp(receipt['started_at'])<=capture
    modified_text=re.findall(r'(?im)^Last-Modified:\s*([^\r\n]+)',(d/'headers.txt').read_bytes().decode('utf-8'))
    modified=[]
    for value in modified_text:
        timestamp=pd.Timestamp(parsedate_to_datetime(value));assert timestamp.tzinfo is not None;modified.append(timestamp.tz_convert('UTC'))
    return [capture,*modified],{'captured_at':capture.isoformat(),'http_last_modified':modified_text,'parsed_http_last_modified':[v.isoformat() for v in modified]}


def household(pf,tail):
    rows_out=[];proofs=[];equations=[];statistics=[]
    originals=[*pf['originals'],{'period':'2026Q2','primary_url':pf['tail_url'],'period_basis':'YTD_without_self_consumption','tail':True}]
    old_statistics=read_json(OUT/'inputs/review161/original-statistics.json')['rows']
    for item in originals:
        period=item['period'];primary=tail if item.get('tail') else (OUT/'inputs/source161'/item['primary_member']).parent
        clockdir=tail if item.get('tail') else (OUT/'inputs'/item['clock_group']/item['clock_member']).parent
        receipt,projection=load_original(primary);clockreceipt,clockprojection=load_original(clockdir)
        numeric,tables=raw_rows(projection);clocknumeric,_=raw_rows(clockprojection)
        assert numeric==clocknumeric and receipt['url']==item['primary_url']
        assert SCOPE in re.sub(r'\s+','',projection['visible_text'])
        own=own_clock(clockprojection)
        if not item.get('tail'):
            assert own==pd.Timestamp(item['publication_clock']).tz_localize('Asia/Shanghai').tz_convert('UTC')
            assert file_hash(primary/'response.body')==item['primary_original']['sha256'] and file_hash(clockdir/'response.body')==item['clock_source']['sha256']
        else:assert own.tz_convert('Asia/Shanghai').strftime('%Y-%m-%d')=='2026-07-15'
        pc,pp=byte_clocks(primary,receipt);cc,cp=byte_clocks(clockdir,clockreceipt);version=max([own,*pc,*cc])
        values={};original_values=[]
        old=[r for r in old_statistics if r['period']==period]
        for i,(cells,registered) in enumerate(zip(numeric,pf['field_registry']),1):
            label,yuan,growth=cells;match=RATE.fullmatch(growth);rates=[v for v in match.groups() if v is not None]
            assert registered['numeric_row']==i and normalized_label(label)==registered['normalized_label']
            assert len(rates)==(2 if i in REAL_ROWS else 1) and Decimal(yuan)>0
            if old:
                assert label==old[i-1]['label'] and yuan==old[i-1]['yuan'] and growth==old[i-1]['growth_text'] and rates==old[i-1]['numeric_rates']
            values[f'row_{i:02}_yuan']=float(Decimal(yuan));values[f'row_{i:02}_nominal_yoy']=float(Decimal(rates[0]))
            if i in REAL_ROWS:values[f'row_{i:02}_real_yoy']=float(Decimal(rates[1]))
            original_values.append(Decimal(yuan));statistics.append({'period':period,'numeric_row':i,'label':label,'yuan':yuan,'growth_text':growth,'numeric_rates':rates})
        assert list(values)==FIELDS
        for a,b in [(2,22),(3,36),(12,27),(13,41)]:
            assert original_values[a-1]==original_values[b-1] and values[f'row_{a:02}_nominal_yoy']==values[f'row_{b:02}_nominal_yoy']
        for label,total,components in [('全国:可支配收入',1,range(4,8)),('全国:消费支出',11,range(14,22)),('城镇:可支配收入',22,range(23,27)),('城镇:消费支出',27,range(28,36)),('农村:可支配收入',36,range(37,41)),('农村:消费支出',41,range(42,50))]:
            summed=sum(original_values[i-1] for i in components);residual=summed-original_values[total-1];bound=Decimal(len(components)+1)/2;assert abs(residual)<=bound
            equations.append({'period':period,'population_measure':label,'reported_yuan':str(original_values[total-1]),'sum_components_yuan':str(summed),'residual_yuan':str(residual),'rounding_bound_yuan':str(bound),'within_rounding':True})
        basis='annual_with_self_consumption' if period.endswith('Q4') else 'YTD_without_self_consumption'
        rows_out.append({'period':period,'period_basis':basis,'release_at':own,'available_at':own,'captured_at':pc[0],
            'version_available_at':version,'primary_sha256':file_hash(primary/'response.body'),'clock_sha256':file_hash(clockdir/'response.body'),'url':receipt['url'],**values})
        proofs.append({'period':period,'primary_path':primary.relative_to(OUT).as_posix(),'clock_path':clockdir.relative_to(OUT).as_posix(),
            'primary_ref':ref(primary/'response.body'),'clock_ref':ref(clockdir/'response.body'),'numeric_rows':49,'raw_values':104,'unique_tables':len(tables),
            'own_publication':own.isoformat(),'primary_byte_clocks':pp,'clock_byte_clocks':cp,'version_available_at':version.isoformat(),
            'period_basis':basis,'quarter_annual_scope_paragraph':SCOPE,'duplicate_totals_equal':4,'first_vintage_certified':False})
    reports=pd.DataFrame(rows_out);assert reports.period.tolist()==PERIODS and reports.available_at.is_monotonic_increasing and np.isfinite(reports[FIELDS].to_numpy()).all()
    assert len(equations)==132 and len(statistics)==1078
    reports.to_parquet(OUT/'original-report-input.parquet',index=False)
    write_json(OUT/'source-validation.json',{'reports':proofs,'report_count':22,'original_values':2288,'field_registry':pf['field_registry'],'first_vintage_certified':False})
    write_json(OUT/'original-statistics.json',{'rows':statistics});write_json(OUT/'component-equations.json',{'rows':equations,'nonzero_residuals':sum(Decimal(r['residual_yuan'])!=0 for r in equations),'maximum_absolute_residual_yuan':str(max(abs(Decimal(r['residual_yuan'])) for r in equations))})
    return reports


def daily_view(reports,dates,clock_field,name):
    events=reports[[clock_field]].rename(columns={clock_field:'event_clock'}).copy();events['period_index']=np.arange(len(reports))
    events=events.sort_values(['event_clock','period_index']);events['selected_index']=events.period_index.cummax()
    left=pd.DataFrame({'formation_date':dates.strftime('%Y-%m-%d')});left['cutoff']=pd.to_datetime(left.formation_date+'T23:59:00+08:00',utc=True)
    selected=pd.merge_asof(left,events[['event_clock','selected_index']],left_on='cutoff',right_on='event_clock',direction='backward')
    records=[];boundaries=[]
    for _,day in selected.iterrows():
        visible=reports.loc[reports[clock_field].le(day.cutoff)];idx=-1 if visible.empty else int(visible.index.max())
        assert (pd.isna(day.selected_index) and idx==-1) or day.selected_index==idx
        record={'formation_date':day.formation_date,'cutoff':day.cutoff,'period':None,'period_basis':None,'primary_sha256':None,'clock_sha256':None,
            'selected_available_at':pd.NaT,'publication_age_days':None,'usable':False,'unavailable_reason':'no_visible_report',**{f:np.nan for f in FIELDS}}
        if idx>=0:
            r=reports.iloc[idx];age=(day.cutoff.tz_convert('Asia/Shanghai').normalize()-r.release_at.tz_convert('Asia/Shanghai').normalize()).days
            usable=0<=age<=120
            record.update(period=r.period,period_basis=r.period_basis,primary_sha256=r.primary_sha256,clock_sha256=r.clock_sha256,
                selected_available_at=r[clock_field],publication_age_days=age,usable=usable,unavailable_reason=None if usable else 'stale_publication')
            if usable:record.update({f:float(r[f]) for f in FIELDS})
        records.append(record)
    for event in events.event_clock:
        for offset in [-1,0]:
            cutoff=event+pd.Timedelta(offset,unit='ns');visible=reports.index[reports[clock_field].le(cutoff)]
            expected=None if visible.empty else int(visible.max());prior=events.loc[events.event_clock.le(cutoff)]
            actual=None if prior.empty else int(prior.iloc[-1].selected_index);assert actual==expected
            boundaries.append({'cutoff':cutoff.isoformat(),'offset_nanoseconds':offset,'selected_index':actual,'independent_index':expected})
    daily=pd.DataFrame(records);daily.to_parquet(OUT/f'daily-{name}-input.parquet',index=False);events.to_parquet(OUT/f'{name}-source-events.parquet',index=False)
    write_json(OUT/f'{name}-boundary-checks.json',{'checks':boundaries})
    ages=daily.publication_age_days.dropna();dev=daily.loc[daily.formation_date.le('2023-12-29')];transitions=daily.loc[daily.period.ne(daily.period.shift()) & daily.period.notna(),['formation_date','period']].to_dict('records')
    return {'view':name,'clock_field':clock_field,'actual_dates_checked':len(daily),'independent_selector_rows_equal':len(daily),'source_event_checks':44,
        'daily_values_equal':int(daily[FIELDS].notna().sum().sum()),'usable_days':int(daily.usable.sum()),'unavailable_days':int((~daily.usable).sum()),
        'unavailable_reasons':daily.unavailable_reason.dropna().value_counts().to_dict(),'minimum_publication_age_days':None if ages.empty else int(ages.min()),
        'maximum_publication_age_days':None if ages.empty else int(ages.max()),'transitions':transitions,'first_period':daily.iloc[0].period,'last_period':daily.iloc[-1].period,
        'exposed_development_days':len(dev),'exposed_development_distinct_reports':int(dev.period.nunique()),'report_count_is_not_effective_sample_size_or_power':True}


def execute(s,pf,plan):
    proofs=restore(s,pf);print(json.dumps({'restored_members':len(proofs),'market_members':565}),flush=True)
    tail=capture_tail(pf);reports=household(pf,tail)
    import aer_safe_input_prepare as helper
    helper.ROOT=ROOT;helper.OUT=OUT;helper.PREP=PREP
    write_json(OUT/'market-invocation.json',{'helper_ref':ref(ROOT/'tools/aer_safe_input_prepare.py'),'function':'market','overrides':{'ROOT':str(ROOT),'OUT':str(OUT),'PREP':str(PREP)},'actual_prepare_not_cached':True})
    dates=helper.market(pf,proofs);print(json.dumps({'actual_market_dates':len(dates),'original_report_fields':int(reports[FIELDS].size)}),flush=True)
    page=daily_view(reports,dates,'available_at','page-publication');version=daily_view(reports,dates,'version_available_at','captured-version')
    assert page['usable_days']==1222 and page['daily_values_equal']==127088 and page['last_period']=='2026Q2'
    assert version['usable_days']==0 and version['daily_values_equal']==0 and version['unavailable_reasons']=={'no_visible_report':1222}
    write_json(OUT/'daily-input-review.json',{'page_publication':page,'captured_version':version,'first_vintage_certified':False})
    limits=('Only latest104 original per-capita household fields under retained-page publication assumptions. Q1/Q2/Q3 YTD excludes self-consumption,annual includes it. '
        'No single-quarter,lag,difference,extra history,unchanged population/weight or cash-only claim. Capture clocks give0 historically usable days;strict historical PIT,first vintage,production identity,opening depth anddeployment remain unqualified. '
        'Quarterly reports are sparse innovations;1222daily copies are not1222independent economic observations. All old failures,charges,exposed history,risk/power andmax2future confirmations >=252unoccurred tradingdays remain.')
    qualification={'source_ready_for_development':True,'qualification_kind':'conditional_retained_page_version_only','actual_provider_prepare_completed':True,
        'actual_window':pf['actual_window'],'market_members_copied':565,'carriers':44,'actual_formation_dates':1222,'base_target_cells_equal':53768,'component_mask_cells_equal':53768,
        'report_periods':22,'original_fields':104,'original_values':2288,'daily_values':127088,'page_clock_usable_days':1222,'captured_version_usable_days':0,
        'strict_historical_PIT_qualified':False,'first_vintage_certified':False,'deployment_allowed':False,'candidate_designed':False,'new_accounts':0,'limits':limits}
    write_json(OUT/'input-qualification.json',qualification)
    write_json(OUT/'review.json',{'status':'inconclusive','execution_completed':True,**qualification,
        'observed':'Full actual Base endsJuly16,correcting oldJune30 projection. Added2026H1oneGET;22reports2288originalvalues andactual565marketmembers/44carriers/1222days prepared.53768targets andmasks exact;pageview127088values,captureview0. No candidate/account.',
        'explanation':'Complete declared inputs arecomputable underexplicit retained-page publication assumptions. Correctedactualwindowrequires2026H1;old21periodevidence remainsvalid butinsufficient. Actualcaptureversion doesnotcertifyhistoricalPIT orreplacement.',
        'memory_application':plan['memory_application'],'failure_boundary':limits,
        'reopen_condition':'Only evidenced consumed-field/clock/market error ornew historical-vintage proof reopens completedinputscope;anynewdependency mustfirstbecomplete.',
        'next_action':'IndependentlyauditNAS/rawvalues/fullactualBaseandclocks,thenfreshcentralstorage searchandexactoldmechanisms beforeA215economicdesign. Freezeallformula/carriers/controls andadditionalinputs first. No A200/A213/A214retuning orqualifiedreplacement.',
        'candidate_returns':None,'candidate_full_return':None})
    print(json.dumps({'page_usable':page['usable_days'],'version_usable':version['usable_days'],'last_period':page['last_period'],'source_ready_for_conditional_development':True}),flush=True)
