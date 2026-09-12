"""Read the same original DOL fields with layout-tolerant, strict numeric checks."""
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import hashlib
import json
import re
import time
import pdfplumber
from pypdf import PdfReader
from aer_claims_pdf_fields import FIELDS,LABELS,number,period

ROOT=Path(__file__).resolve().parents[1]
NUM=r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?'
FIVE=r'('+NUM+r')\s+('+NUM+r')\s+('+NUM+r')\s+('+NUM+r')\s+('+NUM+r')'


def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def save(path,value): Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inspect(path,expected_date):
    # pdfplumber uses glyph positions instead of pypdf's layout spacing. Stop
    # after the national summary: later state tables are not required inputs.
    pages=[]
    with pdfplumber.open(path) as pdf:
        page_count=len(pdf.pages)
        for page in pdf.pages:
            pages.append(page.extract_text(x_tolerance=3,y_tolerance=3) or '')
            if 'INITIAL CLAIMS FILED IN FEDERAL PROGRAMS' in re.sub(r'\s+',' ',pages[-1]): break
    full='\n\n'.join(f'--- PAGE {i+1} ---\n{p}' for i,p in enumerate(pages))
    flat=re.sub(r'\s+',' ',' '.join(pages)).replace('\u2212','-')
    first=re.sub(r'\s+',' ',pages[0])
    clocks=re.findall(r'8:30 A\.M\. \(Eastern\) ([A-Za-z]+),\s*([A-Za-z]+) (\d{1,2})\s*,\s*(20\d{2})',first)
    assert len(clocks)==1,'Exactly one original page1 Eastern embargo date required'
    weekday,month,day,year=clocks[0]
    local=datetime.strptime(f'{month} {day} {year} 08:30','%B %d %Y %H:%M').replace(tzinfo=ZoneInfo('America/New_York'))
    release=local.date(); assert release.isoformat()==expected_date,'Original calendar/PDF date mismatch'
    assert local.strftime('%A')==weekday and weekday in ['Wednesday','Thursday']
    title='UNEMPLOYMENT INSURANCE WEEKLY CLAIMS'
    assert flat.count(title)==1,'One national weekly release title required'
    prose_flat=flat.split(title,1)[1]
    table=re.search(r'UNEMPLOYMENT INSURANCE DATA FOR REGULAR STATE PROGRAMS(.*?)INITIAL CLAIMS FILED IN FEDERAL PROGRAMS',flat)
    assert table,'National regular-state summary table missing'
    body=table[1]
    # Some NSA labels occupy two lines, with their values before '(NSA)2'.
    # Move only that label token; numeric tokens and their order never change.
    wrapper=r'Insured Unemployment Rate\s+'+FIVE+r'\s+\(NSA\)\d+'
    body,wrapped=re.subn(wrapper,lambda m:'Insured Unemployment Rate (NSA)2 '+' '.join(m.groups()),body)
    assert wrapped in [0,1]
    means=re.findall(re.escape('4-Wk Moving Average (SA)')+r'\s+'+FIVE,body)
    assert len(means)==2,'Exactly two separately ordered four-week averages required'
    values={}
    for field,label in zip(FIELDS,LABELS):
        if field in ['initial_ma4_sa','insured_ma4_sa']:
            tokens=means[0 if field=='initial_ma4_sa' else 1]
        else:
            matches=re.findall(re.escape(label)+r'\d*\s+'+FIVE,body)
            assert len(matches)==1,'Missing or ambiguous national summary field: '+field
            tokens=matches[0]
        assert len(tokens)==5
        numbers=[number(token) for token in tokens]
        assert numbers[0]-numbers[1]==numbers[2],'Published current-prior/change mismatch: '+field
        assert min(numbers[0],numbers[1])>=0
        if field.endswith('_pct'): assert max(numbers[0],numbers[1])<=100
        values[field]={key:str(value) for key,value in zip(['current','prior','change'],numbers[:3])}
    weeks=re.findall(r'WEEK ENDING\s+([A-Za-z]+) (\d+)\s+([A-Za-z]+) (\d+)\s+Change',body)
    assert len(weeks)==2,'Separate initial/insured current and prior statistical periods required'
    initial_week=period(weeks[0][0],weeks[0][1],release); insured_week=period(weeks[1][0],weeks[1][1],release)
    assert period(weeks[0][2],weeks[0][3],release)==initial_week-timedelta(days=7)
    assert period(weeks[1][2],weeks[1][3],release)==insured_week-timedelta(days=7)
    assert insured_week==initial_week-timedelta(days=7)
    assert initial_week==release-timedelta(days=release.weekday()+2)
    sa=prose_flat.split('UNADJUSTED DATA',1)[0]
    initial=re.search(r'In the week ending ([A-Za-z]+) (\d+), the advance figure for seasonally adjusted initial claims was ([\d,]+)',sa)
    insured=re.search(r'advance number for seasonally adjusted insured unemployment during the week ending ([A-Za-z]+) (\d+) was ([\d,]+)',sa)
    assert initial and insured,'Required SA current prose not uniquely readable'
    assert period(initial[1],initial[2],release)==initial_week and period(insured[1],insured[2],release)==insured_week
    averages=re.findall(r'The 4\s*-\s*week moving average was ([\d,]+)',sa)
    assert len(averages)==2
    prose={'initial_sa':initial[3],'insured_sa':insured[3],'initial_ma4_sa':averages[0],'insured_ma4_sa':averages[1]}
    patterns={
        'initial_nsa':r'advance number of actual initial claims under state programs, unadjusted, totaled ([\d,]+)',
        'insured_nsa':r'advance unadjusted level of insured unemployment in state programs totaled ([\d,]+)',
        'insured_rate_sa_pct':r'advance seasonally adjusted insured unemployment rate was ([\d.]+) percent',
        'insured_rate_nsa_pct':r'advance unadjusted insured unemployment rate was ([\d.]+) percent'}
    for field,pattern in patterns.items():
        matches=re.findall(pattern,prose_flat); assert len(matches)==1,'Ambiguous prose field: '+field
        prose[field]=matches[0]
    for field in FIELDS: assert number(prose[field])==Decimal(values[field]['current']),'Prose/current summary mismatch: '+field
    metadata={str(k):str(v) for k,v in (PdfReader(path).metadata or {}).items()}
    parsed_metadata=[]
    for field in ['/CreationDate','/ModDate']:
        match=re.fullmatch(r'D:(\d{14})([+-])(\d{2})\x27?(\d{2})\x27?',metadata.get(field,''))
        if match:
            stamp=datetime.strptime(match[1]+match[2]+match[3]+match[4],'%Y%m%d%H%M%S%z')
            parsed_metadata.append({'field':field,'value':metadata[field],'at':stamp.isoformat(),'after_embargo':stamp>local})
    next_midnight=datetime.combine(release+timedelta(days=1),datetime.min.time(),ZoneInfo('America/New_York'))
    result={'release_date':release.isoformat(),'literal_release_weekday':weekday,'literal_eastern_time':local.isoformat(),
        'conditional_available_at_china':next_midnight.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
        'initial_week_end':initial_week.isoformat(),'insured_week_end':insured_week.isoformat(),
        'values':values,'page_count':page_count,'required_pages_extracted':len(pages),'wrapped_nsa_label':bool(wrapped),
        'metadata':metadata,'metadata_clocks':parsed_metadata,
        'metadata_after_embargo':[r for r in parsed_metadata if r['after_embargo']],
        'metadata_after_conditional_date_bound':[r for r in parsed_metadata if datetime.fromisoformat(r['at'])>next_midnight],
        'unparsed_pdf_clock_metadata':[field for field in ['/CreationDate','/ModDate'] if field in metadata and field not in [r['field'] for r in parsed_metadata]],
        'eight_prose_to_summary_values_equal':True,'eight_current_minus_prior_changes_equal':True,
        'first_vintage_and_actual_delivery_certified':False,
        'units':'counts and four-week means are claims; two *_pct rates and rate changes are percent/percentage points'}
    return result,full


def self_check():
    out=ROOT/'artifacts/aer-claims-vintage-parser-check-v1'; assert not out.exists(); out.mkdir()
    started=time.perf_counter(); check=read(ROOT/'artifacts/aer-claims-history-parser-check-v1/result.json')
    old_cases={r['release_date']:r for r in check['cases']}
    receipt=read(ROOT/'artifacts/aer-claims-history-v1/capture-receipt.json')
    failures=read(ROOT/'artifacts/aer-claims-history-v1/failure-diagnosis.json')['failed_originals']
    dates=set(old_cases)|{r['source']['release_date_from_original_calendar'] for r in failures}
    assert len(dates)==27
    results=[]; errors=[]
    for source in receipt['sources']:
        day=source['release_date_from_original_calendar']
        if day not in dates: continue
        path=ROOT/'artifacts/aer-claims-history-v1'/source['file']; assert sha(path)==source['sha256']
        try:
            row,text=inspect(path,day)
            if day in old_cases: assert row['values']==old_cases[day]['values']
            results.append({'sha256':source['sha256'],**row})
        except Exception as exc: errors.append({'date':day,'type':type(exc).__name__,'error':str(exc)})
    result={'parser_sha256':sha(__file__),'prior_parser_sha256':sha(ROOT/'tools/aer_claims_pdf_fields.py'),
        'actual_original_cases':len(results),'cases':results,'errors':errors,'current_prose_to_table_comparisons':8*len(results),
        'current_minus_prior_arithmetic_checks':8*len(results),'old_eight_originals_equal':not errors,
        'old19failed_numeric_revalidation_complete':len(results)==27 and not errors,'seconds':time.perf_counter()-started}
    save(out/'result.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='cases'}),flush=True)


def full_check():
    out=ROOT/'artifacts/aer-claims-vintage-v1'; assert not (out/'original-vintages.json').exists()
    receipt=read(out/'source-reuse.json'); old=read(ROOT/'artifacts/aer-claims-history-v1/original-vintages.json')
    prior={r['release_date']:r for r in old['releases']}; (out/'text').mkdir()
    results=[]; errors=[]; old_differences=[]; start=time.perf_counter()
    for i,source in enumerate(receipt['originals']):
        day=source['release_date_from_original_calendar']; path=out/source['destination']
        assert sha(path)==source['sha256']
        try:
            row,full=inspect(path,day); target=out/'text'/f'{day}.txt'; target.write_text(full,encoding='utf-8')
            row.update(source_sha256=source['sha256'],url=source['url'],text_file=target.relative_to(out).as_posix())
            if day in prior:
                for key in ['release_date','literal_release_weekday','literal_eastern_time','initial_week_end','insured_week_end','values','page_count','metadata']:
                    if row[key]!=prior[day][key]: old_differences.append({'date':day,'field':key,'old':prior[day][key],'new':row[key]})
            results.append(row)
        except Exception as exc: errors.append({'date':day,'type':type(exc).__name__,'error':str(exc),'source_sha256':source['sha256']})
        if (i+1)%20==0: print(json.dumps({'processed':i+1,'parsed':len(results),'errors':len(errors)}),flush=True)
    passed=len(results)==282 and not errors and not old_differences
    save(out/'original-vintages.json',{'releases':results,'errors':errors,'parser_sha256':sha(__file__)})
    review={'all_original_fields_valid':passed,'originals':len(results),'numeric_cells':len(results)*24,
        'same_document_prose_checks':len(results)*8,'same_document_arithmetic_checks':len(results)*8,
        'old263_originals_preserved':not old_differences and len(results)==282,'old_differences':old_differences,'parse_errors':errors,
        'metadata_after_conditional_bound':[{'date':r['release_date'],'metadata':r['metadata_after_conditional_date_bound']} for r in results if r['metadata_after_conditional_date_bound']],
        'unparsed_metadata':[{'date':r['release_date'],'fields':r['unparsed_pdf_clock_metadata']} for r in results if r['unparsed_pdf_clock_metadata']],
        'source_ready_for_development':False,'candidate_designed':False,'seconds':time.perf_counter()-start}
    save(out/'field-review.json',review)
    print(json.dumps(review),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['self-check','full-check']); args=parser.parse_args()
    (self_check if args.action=='self-check' else full_check)()
