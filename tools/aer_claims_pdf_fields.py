"""Read each original DOL claims release as its own vintage; never backfill revisions."""
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import hashlib
import json
import re
import time
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
FIELDS=['initial_sa','initial_nsa','initial_ma4_sa','insured_sa','insured_nsa','insured_ma4_sa','insured_rate_sa_pct','insured_rate_nsa_pct']
LABELS=['Initial Claims (SA)','Initial Claims (NSA)','4-Wk Moving Average (SA)',
    'Insured Unemployment (SA)','Insured Unemployment (NSA)','4-Wk Moving Average (SA)',
    'Insured Unemployment Rate (SA)','Insured Unemployment Rate (NSA)']


def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def save(path,value): Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def number(token): return Decimal(token.replace(',','').replace('%','').replace('\u2212','-'))


def period(month,day,release):
    options=[]
    for year in [release.year-1,release.year]:
        value=datetime.strptime(f'{month} {day} {year}','%B %d %Y').date()
        if value<=release: options.append(value)
    assert options
    return max(options)


def inspect(path,expected_date):
    pdf=PdfReader(path); pages=[p.extract_text(extraction_mode='layout') for p in pdf.pages]
    full='\n\n'.join(f'--- PAGE {i+1} ---\n{p}' for i,p in enumerate(pages))
    flat=re.sub(r'\s+',' ',' '.join(pages)); first=re.sub(r'\s+',' ',pages[0])
    clocks=re.findall(r'8:30 A\.M\. \(Eastern\) ([A-Za-z]+), ([A-Za-z]+) (\d{1,2}), (20\d{2})',first)
    assert len(clocks)==1,'Exactly one original page1 Eastern embargo date required'
    weekday,month,day,year=clocks[0]
    local=datetime.strptime(f'{month} {day} {year} 08:30','%B %d %Y %H:%M').replace(tzinfo=ZoneInfo('America/New_York'))
    release=local.date(); assert release.isoformat()==expected_date,'Original calendar/PDF date mismatch'
    assert local.strftime('%A')==weekday and weekday in ['Wednesday','Thursday'],'Original weekday/date mismatch'
    assert 'UNEMPLOYMENT INSURANCE WEEKLY CLAIMS' in first
    table=re.search(r'UNEMPLOYMENT INSURANCE DATA FOR REGULAR STATE PROGRAMS(.*?)INITIAL CLAIMS FILED IN FEDERAL PROGRAMS',full,re.S)
    assert table,'National regular-state summary table missing'
    body=table[1]; values={}
    means=re.findall(r'^\s*4-Wk Moving Average \(SA\)\s+(.+)$',body,re.M)
    assert len(means)==2
    for field,label in zip(FIELDS,LABELS):
        if field in ['initial_ma4_sa','insured_ma4_sa']:
            tail=means[0 if field=='initial_ma4_sa' else 1]
        else:
            matches=re.findall(r'^\s*'+re.escape(label)+r'\d*\s+(.+)$',body,re.M)
            assert len(matches)==1,'Missing or ambiguous summary field: '+field
            tail=matches[0]
        tokens=tail.replace('\u2212','-').split()
        assert len(tokens)==5,'Exactly current,prior,change,prior2,prior-year columns required: '+field
        numbers=[number(t) for t in tokens]
        assert numbers[0]-numbers[1]==numbers[2],'Published current-prior/change arithmetic mismatch: '+field
        assert min(numbers[0],numbers[1])>=0
        if field.endswith('_pct'): assert max(numbers[0],numbers[1])<=100
        values[field]={key:str(value) for key,value in zip(['current','prior','change'],numbers[:3])}
    weeks=re.findall(r'WEEK ENDING\s+([A-Za-z]+) (\d+)\s+([A-Za-z]+) (\d+)\s+Change',body)
    assert len(weeks)==2,'Two separate initial/insured weekly period headers required'
    initial_week=period(weeks[0][0],weeks[0][1],release); insured_week=period(weeks[1][0],weeks[1][1],release)
    assert period(weeks[0][2],weeks[0][3],release)==initial_week-timedelta(days=7)
    assert period(weeks[1][2],weeks[1][3],release)==insured_week-timedelta(days=7)
    assert insured_week==initial_week-timedelta(days=7)
    assert initial_week==release-timedelta(days=release.weekday()+2),'Original initial week must be preceding Saturday'
    initial=re.search(r'In the week ending ([A-Za-z]+) (\d+), the advance figure for seasonally adjusted initial claims was ([\d,]+)',first)
    insured=re.search(r'advance number for seasonally adjusted insured unemployment during the week ending ([A-Za-z]+) (\d+) was ([\d,]+)',first)
    assert initial and insured
    assert period(initial[1],initial[2],release)==initial_week and period(insured[1],insured[2],release)==insured_week
    averages=re.findall(r'The 4-week moving average was ([\d,]+)',first); assert len(averages)==2
    patterns={
        'initial_nsa':r'advance number of actual initial claims under state programs, unadjusted, totaled ([\d,]+)',
        'insured_nsa':r'advance unadjusted level of insured unemployment in state programs totaled ([\d,]+)',
        'insured_rate_sa_pct':r'advance seasonally adjusted insured unemployment rate was ([\d.]+) percent',
        'insured_rate_nsa_pct':r'advance unadjusted insured unemployment rate was ([\d.]+) percent'}
    prose={'initial_sa':initial[3],'insured_sa':insured[3],'initial_ma4_sa':averages[0],'insured_ma4_sa':averages[1]}
    for field,pattern in patterns.items():
        matches=re.findall(pattern,flat); assert len(matches)==1,'Missing or ambiguous prose current field: '+field
        prose[field]=matches[0]
    for field in FIELDS: assert number(prose[field])==Decimal(values[field]['current']),'Prose/current summary mismatch: '+field
    metadata={str(k):str(v) for k,v in (pdf.metadata or {}).items()}
    metadata_after=[]
    for field in ['/CreationDate','/ModDate']:
        match=re.match(r'D:(\d{14})([+-])(\d{2})\x27?(\d{2})',metadata.get(field,''))
        if match:
            stamp=datetime.strptime(match[1]+match[2]+match[3]+match[4],'%Y%m%d%H%M%S%z')
            if stamp>local: metadata_after.append({'field':field,'value':metadata[field]})
    result={'release_date':release.isoformat(),'literal_release_weekday':weekday,'literal_eastern_time':local.isoformat(),
        'conditional_available_at_china':local.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
        'initial_week_end':initial_week.isoformat(),'insured_week_end':insured_week.isoformat(),
        'values':values,'page_count':len(pages),'metadata':metadata,'metadata_after_embargo':metadata_after,
        'eight_prose_to_summary_values_equal':True,'eight_current_minus_prior_changes_equal':True,
        'first_vintage_and_actual_delivery_certified':False,'units':'counts and four-week means are claims; two *_pct rates and rate changes are percent/percentage points'}
    return result,full


def self_check():
    out=ROOT/'artifacts/aer-claims-history-parser-check-v1'; assert not out.exists(); out.mkdir()
    old=read(ROOT/'artifacts/aer-claims-source-v1/capture-receipt.json')
    dates={'shutdown_notice':'2025-11-20','revision_notice':'2026-03-12','revision_release':'2026-03-19',
        'sample_20250515':'2025-05-15','sample_20250925':'2025-09-25','sample_20260115':'2026-01-15'}
    cases=[(ROOT/'artifacts/aer-claims-source-v1'/r['file'],dates[r['kind']],r['sha256']) for r in old['sources'] if r['kind'] in dates]
    archive=read(ROOT/'artifacts/aer-claims-archive-v1/capture-receipt.json')
    for r in archive['sources']:
        if r['kind']=='news_location_target':
            day='2021-12-09' if r['url'].endswith('20212130.pdf') else '2021-12-02'
            cases.append((ROOT/'artifacts/aer-claims-archive-v1'/r['file'],day,r['sha256']))
    results=[]
    for path,day,digest in cases:
        assert sha(path)==digest
        row,_=inspect(path,day); results.append({'sha256':digest,**row})
    save(out/'result.json',{'parser_sha256':sha(__file__),'cases':results,'case_count':len(results),
        'current_prose_to_table_comparisons':8*len(results),'arithmetic_checks':8*len(results),'new_http_or_candidate_accounts':0})
    print(json.dumps({'actual_original_cases':len(results),'current_prose_to_table_comparisons':8*len(results),'arithmetic_checks':8*len(results)}))


def full_check():
    out=ROOT/'artifacts/aer-claims-history-v1'; receipt=read(out/'capture-receipt.json')
    assert receipt['complete'] and not (out/'field-review.json').exists()
    (out/'text').mkdir(); results=[]; errors=[]; start=time.perf_counter()
    for i,row in enumerate(receipt['sources']):
        if row['status']!='received':
            errors.append({'url':row['url'],'reason':'Source capture unavailable','original_capture':row}); continue
        path=out/row['file']; assert sha(path)==row['sha256']
        try:
            record,full=inspect(path,row['release_date_from_original_calendar'])
            target=out/'text'/f'{record["release_date"]}.txt'; target.write_text(full,encoding='utf-8')
            results.append({'url':row['url'],'source_sha256':row['sha256'],'text_file':target.relative_to(out).as_posix(),**record})
        except Exception as exc:
            errors.append({'url':row['url'],'source_sha256':row['sha256'],'error_type':type(exc).__name__,'error':str(exc)})
        if (i+1)%20==0: print(json.dumps({'processed':i+1,'successful':len(results),'parse_errors':len(errors)}),flush=True)
    save(out/'original-vintages.json',{'releases':results,'parser_sha256':sha(__file__),'errors':errors})
    save(out/'field-review.json',{'status':'blocked_qualification','original_pdf_fields_complete':len(results)==282 and not errors,
        'parsed_originals':len(results),'parse_errors':errors,'numeric_cells':len(results)*24,
        'same_document_current_comparisons':len(results)*8,'same_document_arithmetic_checks':len(results)*8,
        'metadata_after_embargo':[{'url':r['url'],'release_date':r['release_date'],'anomalies':r['metadata_after_embargo']} for r in results if r['metadata_after_embargo']],
        'first_vintage_certified':False,'source_ready_for_development':False,'candidate_designed':False,'seconds':time.perf_counter()-start})
    print(json.dumps({'parsed_originals':len(results),'parse_errors':len(errors),'numeric_cells':len(results)*24,
        'original_pdf_fields_complete':len(results)==282 and not errors}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['self-check','full-check']); args=parser.parse_args()
    (self_check if args.action=='self-check' else full_check)()
