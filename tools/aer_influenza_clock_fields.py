"""Explicit clock envelopes and full-day diagnostics; no trading-rule construction."""
from datetime import datetime,timedelta,timezone,date
from email.utils import parsedate_to_datetime
from html import unescape
import re
import pandas as pd
from aer_semiconductor_daily_fields import pdf_clock,effective_events,choose

CHINA=timezone(timedelta(hours=8));UTC=timezone.utc


def date_boundary(text):
    day=date.fromisoformat(text);return datetime.combine(day+timedelta(days=1),datetime.min.time(),CHINA).astimezone(UTC)


def headers(text):
    if text is None:return {'status':'not_recorded','fields':{},'last_modified':None,'error':'No original header artifact recorded.'}
    lines=text.replace('\r\n','\n').splitlines();blocks=[]
    for line in lines:
        m=re.match(r'^HTTP/(?:\d+(?:\.\d+)?)\s+(\d{3})\b',line)
        if m:blocks.append({'status_code':int(m[1]),'fields':{}})
        elif blocks and ':' in line:
            name,value=line.split(':',1);blocks[-1]['fields'].setdefault(name.strip().lower(),[]).append(value.strip())
    if not blocks or blocks[-1]['status_code']!=200:return {'status':'invalid_response','blocks':blocks,'last_modified':None,'error':'No final200 response.'}
    fields=blocks[-1]['fields'];values=fields.get('last-modified',[])
    if len(values)!=1:return {'status':'missing_or_ambiguous','fields':fields,'last_modified':None,'error':'Expected exactly one Last-Modified.'}
    try:
        value=parsedate_to_datetime(values[0]);assert value.tzinfo is not None and value.utcoffset() is not None
        return {'status':'parsed','fields':fields,'last_modified':value.astimezone(UTC).isoformat()}
    except Exception as e:return {'status':'invalid_date','fields':fields,'last_modified':None,'error':type(e).__name__+': '+str(e)}


def clock_record(item):
    record={'period':item['period'],'notice_ref':item['notice_ref'],'original':item['original'],'metadata':item.get('metadata'),'source_ready_for_development':False,'first_vintage_qualified':False,'candidate_designed':False}
    clean=lambda s:unescape(re.sub(r'<[^>]*>','',s)).strip()
    title=[clean(x) for x in re.findall(r'<h3\b[^>]*>(.*?)</h3>',item['notice_body'],re.I|re.S)]
    pub_headers=[clean(x) for x in re.findall(r'<h5\b[^>]*>(.*?)</h5>',item['notice_body'],re.I|re.S)]
    dates=re.findall(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})','\n'.join(pub_headers));record.update(notice_titles=title,publication_headers=pub_headers,publication_dates=dates,catalog_date=item['catalog_date'])
    errors=[];stamps={};announced=None
    if len(dates)==1:
        try:announced=date_boundary(dates[0]);stamps['announcement_next_midnight']=announced
        except Exception as e:errors.append({'field':'announcement_date','error':str(e)})
    else:errors.append({'field':'announcement_date','error':'Not exactly one publication date.'})
    record['announcement_at']=announced.isoformat() if announced else None;record['publication_equals_catalog']=dates==[item['catalog_date']]
    if not record['publication_equals_catalog']:errors.append({'field':'catalog_date','error':'Publication does not equal frozen catalog.'})
    notice_http=headers(item.get('notice_headers'));record['notice_HTTP']=notice_http
    if item['original'] is None:
        record.update(status='missing_original',clock_errors=errors,pdf_clock_bound=None,notice_version_clock_bound=None,core_counts_pass=False,fields=None);return record
    metadata=item['metadata']
    for field in ['/CreationDate','/ModDate']+(['/SourceModified'] if metadata.get('/SourceModified') else []):
        try:stamps[field]=pdf_clock(metadata.get(field))
        except Exception as e:errors.append({'field':field,'raw':metadata.get(field),'error':type(e).__name__+': '+str(e)})
    for field,url,pattern in [('PDF_URL_date',item['PDF_URL'],r'/P0(\d{4})(\d{2})(\d{2})'),('notice_URL_date',item['notice_url'],r'/t(\d{4})(\d{2})(\d{2})_')]:
        m=re.search(pattern,url)
        if m:
            try:stamps[field+'_next_midnight']=date_boundary('-'.join(m.groups()))
            except Exception as e:errors.append({'field':field,'error':str(e)})
        else:errors.append({'field':field,'error':'No supported explicit date token.'})
    pdf_http=headers(item.get('PDF_headers'));record['PDF_HTTP']=pdf_http
    if pdf_http['last_modified'] is not None:stamps['PDF_HTTP_Last_Modified']=datetime.fromisoformat(pdf_http['last_modified'])
    else:errors.append({'field':'PDF_HTTP_Last_Modified','error':pdf_http['status']})
    bound=max(stamps.values()) if not errors else None
    notice_bound=max(bound,datetime.fromisoformat(notice_http['last_modified'])) if bound and notice_http['last_modified'] else None
    fields=item['core'];core_pass=fields['core_count_extraction_complete'] and bool(fields['core_count_checks']) and all(c['pass'] for c in fields['core_count_checks'])
    record.update(status='clock_read' if bound else 'clock_unresolved',clock_errors=errors,stamps={k:v.isoformat() for k,v in stamps.items()},pdf_clock_bound=bound.isoformat() if bound else None,
      notice_version_clock_bound=notice_bound.isoformat() if notice_bound else None,core_counts_pass=core_pass,fields={'counts':fields['core_counts'],'ILI':fields['ILI_percent']},
      prior_core_count_checks=fields['core_count_checks'],prior_printed_percent_checks=fields['printed_positive_percent_checks'])
    return record


def eligible_events(records,field,require_core=False):
    return [{**r,'available_at':datetime.fromisoformat(r[field])} for r in records if r.get(field) is not None and (not require_core or r['core_counts_pass'])]


def vector_periods(records,cutoffs):
    events=effective_events(records)
    if not events:return [None]*len(cutoffs)
    frame=pd.DataFrame([{'available_at':pd.Timestamp(r['available_at']),'period':r['period']} for r in events]).sort_values('available_at')
    result=pd.merge_asof(pd.DataFrame({'cutoff':cutoffs}),frame,left_on='cutoff',right_on='available_at',direction='backward')
    return [None if pd.isna(x) else x for x in result['period']]


def daily_diagnostics(records,dates):
    cutoffs=(pd.DatetimeIndex(dates)+pd.Timedelta(hours=23,minutes=59)).tz_localize('Asia/Shanghai').tz_convert('UTC')
    announcements=eligible_events(records,'announcement_at');pdfs=eligible_events(records,'pdf_clock_bound',True);notices=eligible_events(records,'notice_version_clock_bound',True)
    loops=[]
    for day,cutoff in zip(dates,cutoffs):
        latest=choose(announcements,cutoff.to_pydatetime());nearest=choose(pdfs,cutoff.to_pydatetime());strict=choose(notices,cutoff.to_pydatetime())
        if latest is None:status='no_announced_report'
        elif latest['original'] is None:status='latest_original_missing'
        elif not latest['core_counts_pass']:status='latest_core_count_failure'
        elif latest['pdf_clock_bound'] is None:status='latest_clock_unresolved'
        elif datetime.fromisoformat(latest['pdf_clock_bound'])>cutoff:status='latest_retained_version_after_cutoff'
        else:status='current_report_readable_under_clock_envelope'
        current=status=='current_report_readable_under_clock_envelope'
        reasons=[]
        if latest is None:reasons.append('no_announced_report')
        else:
            if latest['original'] is None:reasons.append('original_missing')
            if latest['original'] is not None and not latest['core_counts_pass']:reasons.append('core_count_failure')
            if latest['original'] is not None and latest['pdf_clock_bound'] is None:reasons.append('clock_unresolved')
            if latest.get('pdf_clock_bound') and datetime.fromisoformat(latest['pdf_clock_bound'])>cutoff:reasons.append('retained_version_after_cutoff')
        row={'formation_date':pd.Timestamp(day).date().isoformat(),'cutoff':cutoff.isoformat(),'latest_announced_period':latest['period'] if latest else None,'current_status':status,
          'current_failure_reasons':reasons,
          'current_report_readable_under_clock_envelope':current,'current_fields':latest['fields'] if current else None,'current_source_sha256':latest['original']['sha256'] if current else None,
          'latest_pdf_clock_bound':latest.get('pdf_clock_bound') if latest else None,'nearest_retained_period':nearest['period'] if nearest else None,'nearest_retained_sha256':nearest['original']['sha256'] if nearest else None,
          'nearest_retained_age_days':(pd.Timestamp(day).date()-date.fromisocalendar(int(nearest['period'][:4]),int(nearest['period'][-2:]),7)).days if nearest else None,
          'nearest_is_latest_announced':bool(nearest and latest and nearest['period']==latest['period']),'nearest_with_notice_version_period':strict['period'] if strict else None,
          'current_notice_version_within_cutoff':bool(current and latest['notice_version_clock_bound'] and datetime.fromisoformat(latest['notice_version_clock_bound'])<=cutoff),
          'source_ready_for_development':False,'first_vintage_qualified':False,'candidate_designed':False}
        loops.append(row)
    vector={name:vector_periods(values,cutoffs) for name,values in [('latest_announced_period',announcements),('nearest_retained_period',pdfs),('nearest_with_notice_version_period',notices)]}
    for key,values in vector.items():assert values==[r[key] for r in loops]
    boundaries=[]
    for name,values in [('announcement',announcements),('PDF',pdfs),('notice_version',notices)]:
        points=sorted(set(r['available_at'] for r in values));queries=[x for p in points for x in [p-timedelta(microseconds=1),p]]
        if not queries:continue
        expected=[(choose(values,x) or {}).get('period') for x in queries];actual=vector_periods(values,pd.DatetimeIndex(queries));assert expected==actual
        for cutoff,period in zip(queries,actual):boundaries.append({'clock':name,'cutoff':cutoff.isoformat(),'selected_period':period})
    return loops,vector,boundaries
