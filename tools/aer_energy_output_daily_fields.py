"""Explicit retained-publication and conservative recorded-version daily diagnostics."""
from datetime import datetime,timedelta,timezone
from email.utils import parsedate_to_datetime
from calendar import monthrange
import re
import numpy as np

CHINA=timezone(timedelta(hours=8))

def display_clock(value):
    return datetime.fromisoformat(re.sub(r'\s+','T',value.replace('/','-'))).replace(tzinfo=CHINA)

def clock_record(period,url,parsed,headers,source_ref,inspection_ref,header_ref,fields):
    errors=[];visible=parsed['visible_datetime_strings'];assert len(visible)<=1
    texts='\n'.join(parsed['visible_text']);documents=sorted(set(re.findall(r'成文日期\s*(20\d{2}年\s*\d{1,2}月\s*\d{1,2}日)',texts)));assert len(documents)<=1
    metadata={x.get('name'):x.get('content') for x in parsed['metadata'] if x.get('name')};pub=metadata.get('PubDate')
    candidates=[]
    if visible:candidates.append(('visible_minute',display_clock(visible[0])))
    if pub:candidates.append(('metadata_PubDate',display_clock(pub)))
    if documents:
        parts=list(map(int,re.findall(r'\d+',documents[0])));candidates.append(('visible_document_day_boundary',datetime(*parts,tzinfo=CHINA)+timedelta(days=1)))
    if not candidates:errors.append('missing_own_publication_clock')
    if visible and pub and display_clock(visible[0])!=display_clock(pub):errors.append('visible_and_metadata_publication_conflict')
    if documents and pub:
        parts=list(map(int,re.findall(r'\d+',documents[0])))
        if datetime(*parts).date()!=display_clock(pub).date():errors.append('document_day_and_metadata_publication_conflict')
    own=max((v for _,v in candidates),default=None)
    year,month=map(int,period.split('-'));period_end=datetime(year,month,monthrange(year,month)[1],23,59,59,tzinfo=CHINA)
    if own and own<=period_end:errors.append('publication_not_after_reporting_interval')
    encoded=re.search(r'/t(\d{8})_',url);url_bound=datetime.strptime(encoded[1],'%Y%m%d').replace(tzinfo=CHINA)+timedelta(days=1) if encoded else None
    if url_bound is None:errors.append('URL_calendar_day_absent')
    lm=re.findall(r'(?im)^last-modified:\s*(.+)$',headers);assert len(lm)<=1;http_clock=parsedate_to_datetime(lm[0]).astimezone(CHINA) if lm else None
    envelope=max([v for v in [own,url_bound,http_clock] if v is not None],default=None)
    assert fields['core_numeric_complete'] and fields['period']==period
    core={r['field']:{k:r['matches'][0][k] for k in ['amount','unit','reported_yoy_percent']} for r in fields['current_products']}
    return {'period':period,'source_url':url,'source_ref':source_ref,'inspection_ref':inspection_ref,'header_ref':header_ref,'core_fields':core,
     'visible_datetime_strings':visible,'document_date_strings':documents,'metadata_PubDate':pub,'own_clock_components':[{'kind':k,'at':v.isoformat()} for k,v in candidates],
     'conditional_publication_at':own.isoformat() if own else None,'URL_date_next_midnight':url_bound.isoformat() if url_bound else None,'HTTP_Last_Modified_strings':lm,'HTTP_Last_Modified_at':http_clock.isoformat() if http_clock else None,
     'conservative_recorded_version_bound':envelope.isoformat() if envelope else None,'clock_errors':errors,'period_end':period_end.isoformat(),'combined_January_February':month==2,
     'interpretation':'Conditional retained-article input uses its own displayed publication clock interpreted asAsia/Shanghai; day-only uses nextmidnight. URL andHTTP envelope is a separate conservative diagnostic, not proof of firstvintage orhistorical nonpublication.',
     'first_vintage_certified':False,'deployment_allowed':False}

def daily(records,dates):
    assert len(records)==68 and all(not r['clock_errors'] for r in records)
    own=[datetime.fromisoformat(r['conditional_publication_at']) for r in records];version=[datetime.fromisoformat(r['conservative_recorded_version_bound']) for r in records]
    assert all(a<b for a,b in zip(own,own[1:]));byperiod={r['period']:i for i,r in enumerate(records)};ids=np.arange(len(records));rows=[]
    cutoffs=[datetime.strptime(str(d)[:10],'%Y-%m-%d').replace(hour=23,minute=59,tzinfo=CHINA) for d in dates]
    ownseconds=np.array([d.timestamp() for d in own]);verseconds=np.array([d.timestamp() for d in version]);seconds=np.array([d.timestamp() for d in cutoffs])
    vector_latest=np.where(ownseconds[None,:]<=seconds[:,None],ids[None,:],-1).max(axis=1)
    vector_nearest=np.where(verseconds[None,:]<=seconds[:,None],ids[None,:],-1).max(axis=1)
    for ordinal,cutoff in enumerate(cutoffs):
        eligible=[i for i,t in enumerate(own) if t<=cutoff];latest=max(eligible,default=-1);retained=max((i for i,t in enumerate(version) if t<=cutoff),default=-1)
        assert latest==int(vector_latest[ordinal]) and retained==int(vector_nearest[ordinal]);row={'formation_date':cutoff.date().isoformat(),'formation_cutoff':cutoff.isoformat(),'conditional_latest_period':None,'conditional_core_fields':None,
         'conditional_input_complete':False,'twelve_report_prefix_complete':False,'prior_calendar_year_period_complete':False,'conservative_latest_report_available':False,'conservative_latest_core_fields':None,
         'nearest_recorded_version_period':records[retained]['period'] if retained>=0 else None,'nearest_recorded_version_publication_age_days':(cutoff.date()-own[retained].date()).days if retained>=0 else None,
         'first_vintage_certified':False,'deployment_allowed':False}
        if latest>=0:
            r=records[latest];prefix=list(range(latest-11,latest+1)) if latest>=11 else [];year,month=map(int,r['period'].split('-'));prior=byperiod.get(f'{year-1}-{month:02}');bounded=version[latest]<=cutoff
            row.update(conditional_latest_period=r['period'],conditional_available_at=r['conditional_publication_at'],conditional_source_ref=r['source_ref'],conditional_core_fields=r['core_fields'],conditional_input_complete=True,
             publication_age_days=(cutoff.date()-own[latest].date()).days,reporting_period_age_days=(cutoff.date()-datetime.fromisoformat(r['period_end']).date()).days,
             twelve_report_prefix_complete=len(prefix)==12 and all(own[i]<=cutoff for i in prefix),twelve_report_prefix=[{'period':records[i]['period'],'source_ref':records[i]['source_ref'],'available_at':records[i]['conditional_publication_at']} for i in prefix],
             prior_calendar_year_period=records[prior]['period'] if prior is not None else None,prior_calendar_year_period_complete=prior is not None and own[prior]<=cutoff,
             conservative_latest_report_available=bounded,conservative_latest_core_fields=r['core_fields'] if bounded else None,conservative_current_version_bound=r['conservative_recorded_version_bound'],
             conservative_twelve_report_prefix_complete=len(prefix)==12 and all(version[i]<=cutoff for i in prefix))
        rows.append(row)
    boundaries=[]
    for stamp in sorted(set(own+version)):
        for offset in [-1,0,1]:
            cutoff=stamp+timedelta(microseconds=offset);a=max((i for i,t in enumerate(own) if t<=cutoff),default=-1);b=max((i for i,t in enumerate(version) if t<=cutoff),default=-1)
            av=int(np.where(ownseconds<=cutoff.timestamp(),ids,-1).max());bv=int(np.where(verseconds<=cutoff.timestamp(),ids,-1).max());assert a==av and b==bv
            boundaries.append({'cutoff':cutoff.isoformat(),'offset_microseconds':offset,'conditional_period':records[a]['period'] if a>=0 else None,'conservative_nearest_period':records[b]['period'] if b>=0 else None,'loop_vector_equal':True})
    return rows,{'conditional_indices':vector_latest.tolist(),'conservative_nearest_indices':vector_nearest.tolist(),'all_actual_dates_equal':True},boundaries
