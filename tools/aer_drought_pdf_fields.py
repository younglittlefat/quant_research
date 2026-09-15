"""Read every retained USDM national PDF and compare literal current fields."""
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import time

from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-drought-input-v1'
FIELDS=['None','D0','D1','D2','D3','D4']

def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def save(path,value): Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def month_date(month,day,year):
    return datetime.strptime(f'{month[:3]} {day} {year}','%b %d %Y').date()

def parse_current(text, name):
    flat=re.sub(r'\s+',' ',text)
    # Whitespace introduced by PDF glyph placement is normalized for labels;
    # original text and numeric tokens are always preserved separately.
    compact=re.sub(r'\s+','',text).replace('–','-').replace('−','-')
    released=re.findall(r'\(Released (\w+), ([A-Za-z]+)\.? (\d+), (\d+)\)',flat)
    assert len(released)==1, 'One literal Released label required'
    weekday,month,day,year=released[0]; date=month_date(month,day,year)
    assert date.strftime('%A')==weekday,'Release weekday/date contradiction'
    area='CONUS' if '_conus_' in name else 'Total'
    assert ('ContiguousU.S.(CONUS)' if area=='CONUS' else 'U.S.StatesandPuertoRico') in compact,'Geography label mismatch'
    cumulative=name.endswith('_trd.pdf')
    header='NoneD0-D4D1-D4D2-D4D3-D4D4' if cumulative else 'NoneD0D1D2D3D4'
    assert header in compact,'Original statistic column labels mismatch'
    values=re.findall(r'Current\s+((?:\d+\.\d{2}\s+){5}\d+\.\d{2})',flat)
    assert len(values)==1,'Exactly one six-field Current row required'
    map_date=datetime.strptime(name[:8],'%Y%m%d').date()
    assert 0 <= (date-map_date).days <= 9,'Release interval requires explicit inspection'
    return {'area':area,'statistic_format':'1' if cumulative else '2','map_date':map_date.isoformat(),
        'release_date_literal':date.isoformat(),'release_weekday_literal':weekday,
        'release_lag_days':(date-map_date).days,'current_original_values':dict(zip(FIELDS,values[0].split())),
        'release_label':' '.join(released[0])}

def inspect():
    receipt=read(OUT/'capture-receipt.json')
    assert 'successful_pdf_tables' in receipt, 'Capture must be terminal before extracting'
    destination=OUT/'extracted'; assert not destination.exists(); destination.mkdir()
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    raw_api=read(OUT/'reuse/api-original-rows.json'); lookup={}
    for row in raw_api:
        item=row['original']; key=(item['MapDate'],item['AreaOfInterest'],item['StatisticFormatID'])
        if key in lookup: assert lookup[key]['original']==item
        lookup[key]=row
    pdfs=[row for row in receipt['sources'] if row['kind']=='national_pdf' and row['status'] in ['received','nas_reused']]
    rows=[]; failures=[]; mismatches=[]; extraction_seconds=[]
    for i,source in enumerate(sorted(pdfs,key=lambda row:row['pdf_name'])):
        name=source['pdf_name']; path=OUT/source['file']; assert sha(path)==source['sha256']
        started=time.perf_counter(); record={'pdf':name,'source_sha256':source['sha256'],'source':source}
        try:
            reader=PdfReader(path); record['pages']=len(reader.pages)
            texts=[page.extract_text(extraction_mode='layout') or '' for page in reader.pages]
            text='\n\f\n'.join(texts); text_path=destination/(name+'.txt'); text_path.write_text(text,encoding='utf-8')
            record.update(text_file=text_path.relative_to(OUT).as_posix(),text_sha256=sha(text_path),
                metadata={str(k):str(v) for k,v in (reader.metadata or {}).items()})
            assert len(reader.pages)==1,'Unexpected page count'
            parsed=parse_current(text,name); record.update(parsed)
            key=(name[:8],parsed['area'],parsed['statistic_format']); api=lookup[key]
            record['api_source_sha256']=api['source_sha256']; record['api_row']=api['row']
            record['api_original_values']={field:api['original'][field] for field in FIELDS}
            diffs=[{'field':f,'pdf':parsed['current_original_values'][f],'api':api['original'][f]}
                for f in FIELDS if parsed['current_original_values'][f]!=api['original'][f]]
            record['all_current_fields_equal']=not diffs
            if diffs: mismatches.append({'pdf':name,'source_sha256':source['sha256'],'differences':diffs})
            record['parse_status']='parsed'
        except Exception as exc:
            record.update(parse_status='failed',error_type=type(exc).__name__,error=str(exc)[:600]); failures.append(record.copy())
        record['extraction_seconds']=time.perf_counter()-started; extraction_seconds.append(record['extraction_seconds']); rows.append(record)
        if (i+1)%40==0:
            save(OUT/'pdf-inspection-progress.json',{'files':i+1,'parse_failures':len(failures),'value_mismatches':len(mismatches),'seconds':sum(extraction_seconds)})
            print(json.dumps({'pdfs_read':i+1,'parse_failures':len(failures),'value_mismatches':len(mismatches)}),flush=True)
    expected={ (datetime(2021,1,5)+timedelta(days=7*i)).strftime('%Y%m%d')+'_'+area+'_'+form+'.pdf'
        for i in range(289) for area in ['conus','total'] for form in ['cat','trd'] }
    actual={row['pdf'] for row in rows}; weeks=[]; date_conflicts=[]
    for i in range(289):
        date=(datetime(2021,1,5)+timedelta(days=7*i)).strftime('%Y%m%d')
        week=[r for r in rows if r['pdf'].startswith(date)]
        releases=sorted({r['release_date_literal'] for r in week if r['parse_status']=='parsed'})
        valid=len(week)==4 and all(r['parse_status']=='parsed' and r['all_current_fields_equal'] for r in week) and len(releases)==1
        record={'map_date':date,'pdfs':[r['pdf'] for r in week],'all_four_original_tables_agree':valid,'release_dates':releases,
            'source_sha256s':[r['source_sha256'] for r in week]}
        if len(releases)>1: date_conflicts.append(record)
        weeks.append(record)
    later=[]
    for row in rows:
        if row['parse_status']!='parsed': continue
        dates=[]
        for key in ['/CreationDate','/ModDate']:
            raw=row['metadata'].get(key,''); match=re.match(r'D:(\d{8})',raw)
            if match:
                date=datetime.strptime(match[1],'%Y%m%d').date().isoformat()
                if date>row['release_date_literal']: dates.append({'key':key,'original':raw,'date':date})
        if dates: later.append({'pdf':row['pdf'],'release_date':row['release_date_literal'],'later_metadata':dates})
    passed=actual==expected and len(rows)==1156 and not failures and not mismatches and not date_conflicts and all(r['all_four_original_tables_agree'] for r in weeks)
    summary={'full_original_pdf_validation_passed':passed,'expected_pdf_tables':1156,'read_pdf_tables':len(rows),
        'parsed_pdf_tables':len(rows)-len(failures),'expected_current_cells':6936,
        'checked_current_cells':6*sum(r['parse_status']=='parsed' for r in rows),
        'value_mismatch_tables':len(mismatches),'value_mismatch_cells':sum(len(r['differences']) for r in mismatches),
        'parse_failures':len(failures),'release_date_conflicts':len(date_conflicts),'missing_pdfs':sorted(expected-actual),
        'unexpected_pdfs':sorted(actual-expected),'weeks_all_four_original_tables_agree':sum(r['all_four_original_tables_agree'] for r in weeks),
        'release_weekdays':dict(Counter(r['release_weekday_literal'] for r in rows if r['parse_status']=='parsed')),
        'release_lags_days':dict(Counter(str(r['release_lag_days']) for r in rows if r['parse_status']=='parsed')),
        'pdfs_with_later_creation_or_modification_date':len(later),'first_vintage_certified':False,
        'extractor':'pypdf6.10.0/layout','actual_inspector_sha256':sha(__file__),'seconds':sum(extraction_seconds),
        'daily_or_market_validation_run':False,'source_ready_for_development':False}
    for name,value in [('pdf-original-field-records.json',rows),('pdf-parse-failures.json',failures),
        ('pdf-value-mismatches.json',mismatches),('pdf-week-releases.json',weeks),
        ('pdf-release-date-conflicts.json',date_conflicts),('pdf-later-metadata.json',later),('pdf-inspection.json',summary)]:
        save(OUT/name,value)
    print(json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=='__main__': inspect()
