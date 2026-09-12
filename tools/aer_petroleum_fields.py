"""Source96 original stock tables and retained-vintage checks, no strategy logic."""
from datetime import datetime,time,timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import hashlib
import json
import logging
import re

import pdfplumber
from pypdf import PdfReader
from aer_petroleum_inspect import stock_rows

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-input-v1'
FIELDS=['crude_including_spr','crude_commercial','spr','gasoline_total','gasoline_reformulated',
    'gasoline_conventional','gasoline_blending','fuel_ethanol','jet_fuel','distillate_total',
    'distillate_low_sulfur','distillate_mid_sulfur','distillate_high_sulfur','residual_fuel',
    'propane_propylene','other_oils','unfinished_oils','stocks_including_spr','stocks_excluding_spr']
LABELS=['Crude Oil','Commercial (Excluding SPR)','Strategic Petroleum Reserve (SPR)','Total Motor Gasoline',
    'Reformulated','Conventional','Blending Components','Fuel Ethanol','Kerosene-Type Jet Fuel',
    'Distillate Fuel Oil','15 ppm sulfur and Under','> 15 ppm to 500 ppm sulfur','> 500 ppm sulfur',
    'Residual Fuel Oil','Propane/Propylene','Other Oils','Unfinished Oils','Total Stocks (Including SPR)','Total Stocks (Excluding SPR)']
COLS=['current','prior','week_change','week_percent','year_ago','year_change','year_percent']


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def parse(pdf_path,page_html,identity):
    with pdfplumber.open(pdf_path) as pdf:
        assert len(pdf.pages)==1
        text=pdf.pages[0].extract_text(x_tolerance=2,y_tolerance=3)
    pdf=PdfReader(pdf_path); layout=pdf.pages[0].extract_text(extraction_mode='layout')
    rows=stock_rows(text); other=stock_rows(layout)
    assert [r['values'] for r in rows]==[r['values'] for r in other]
    for r,expected in zip(rows,LABELS):
        assert re.sub(r'[\d,]+$','',r['label']).strip()==expected,(r['label'],expected)
    header=layout.split('Crude Oil')[0]
    assert 'Million Barrels' in header and all(s in header for s in ['Current','Week Ago','Year Ago','Percent'])
    stamps=re.findall(r'\d{1,2}/\d{1,2}/\d{2,4}',header)
    assert len(stamps)==4,stamps
    parsed=[datetime.strptime(s,'%m/%d/%Y' if len(s.split('/')[-1])==4 else '%m/%d/%y').date() for s in stamps]
    week,current,prior,year=parsed
    assert week==current and week.isoformat()==identity['data_week']
    assert week-prior==timedelta(days=7) and (week-year).days in [364,371]
    plain=' '.join(re.sub(r'<[^>]+>',' ',page_html).replace('&nbsp;',' ').split())
    matches=re.findall(r'Release Date:\s*(\w+ \d+, \d{4})',plain)
    assert matches and len(set(matches))==1
    released=datetime.strptime(matches[0],'%B %d, %Y').date()
    assert released.isoformat()==identity['release_date'] and released>=week
    bound=datetime.combine(released+timedelta(days=1),time.min,ZoneInfo('America/New_York'))
    metadata=pdf.metadata; meta=[]; metadata_failure=[]
    for label,value in [('creation',metadata.creation_date),('modification',metadata.modification_date)]:
        meta.append({'kind':label,'timestamp':None if value is None else value.isoformat()})
        if value is None or value.tzinfo is None or value>bound:
            metadata_failure.append({'kind':label,'timestamp':None if value is None else value.isoformat(),'bound':bound.isoformat()})
    values={f:dict(zip(COLS,[str(x) for x in r['values']])) for f,r in zip(FIELDS,rows)}
    checks=[]
    for field,vals in values.items():
        v={k:Decimal(n) for k,n in vals.items()}
        assert all(v[k]>=0 for k in ['current','prior','year_ago'])
        for relative,delta in [('prior','week_change'),('year_ago','year_change')]:
            gap=abs(v['current']-v[relative]-v[delta]); assert gap<=Decimal('.1'),(field,relative,str(gap))
            checks.append({'field':field,'comparison':delta,'rounding_gap':str(gap)})
    for col in ['current','prior','year_ago']:
        val={f:Decimal(values[f][col]) for f in FIELDS}
        assert abs(val['crude_commercial']+val['spr']-val['crude_including_spr'])<=Decimal('.1')
        assert abs(val['stocks_excluding_spr']+val['spr']-val['stocks_including_spr'])<=Decimal('.1')
        product=['crude_including_spr','gasoline_total','fuel_ethanol','jet_fuel','distillate_total','residual_fuel','propane_propylene','other_oils']
        assert abs(sum(val[f] for f in product)-val['stocks_including_spr'])<=Decimal('.4')
    return {'release_date':released.isoformat(),'data_week':week.isoformat(),'prior_week':prior.isoformat(),
        'year_ago_week':year.isoformat(),'values':values,'original_labels':[r['label'] for r in rows],
        'metadata':meta,'metadata_after_or_missing_bound':metadata_failure,
        'conditional_available_at_china':bound.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
        'first_vintage_certified':False,'rounding_checks':checks,'text':text}


def sample_check():
    source=ROOT/'artifacts/aer-petroleum-source-v1'; out=ROOT/'artifacts/aer-petroleum-parser-check-v1'
    assert not out.exists(); out.mkdir()
    receipt=json.loads((source/'capture-receipt.json').read_text(encoding='utf-8'))['sources']
    expected=json.loads((source/'inspection/sample-validation.json').read_text(encoding='utf-8'))['samples']
    results=[]
    for e in expected:
        pdf=next(r for r in receipt if r['kind']=='table1_pdf' and r['sample_kind']==e['sample'])
        page=next(r for r in receipt if r['kind']==e['sample'])
        r=parse(source/pdf['file'],(source/page['file']).read_text(encoding='utf-8'),e)
        assert [[float(r['values'][f][c]) for c in COLS] for f in FIELDS]==[x['values'] for x in e['rows']]
        assert not r['metadata_after_or_missing_bound']; r.pop('text'); results.append(r)
    save(out/'validation.json',{'sample_count':len(results),'cells_checked':len(results)*133,'records':results,
        'compared_with_frozen_source95':True,'new_requests':0,'full_source_qualified':False,
        'parser_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    (out/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    print(json.dumps({'samples_checked':len(results),'original_cells':len(results)*133,'full_source_qualified':False}))


def inspect():
    receipt=json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8')); sources=receipt['sources']
    identities=json.loads((OUT/'selected-releases.json').read_text(encoding='utf-8'))
    assert len(identities)==289 and receipt['complete']
    records=[]; errors=[]; metadata_errors=[]
    for identity in identities:
        row={**identity}
        try:
            page=next(r for r in sources if r['kind']=='release_page' and r['url']==identity['url'])
            pdf=next(r for r in sources if r['kind']=='table1_pdf' and r['parent']['url']==identity['url'])
            assert page['status'] in ['received','nas_reused'] and pdf['status'] in ['received','nas_reused']
            assert hashlib.sha256((OUT/pdf['file']).read_bytes()).hexdigest()==pdf['sha256']
            r=parse(OUT/pdf['file'],(OUT/page['file']).read_text(encoding='utf-8'),identity)
            text=r.pop('text'); text_path=OUT/'text'/(identity['data_week']+'.txt'); text_path.parent.mkdir(exist_ok=True)
            text_path.write_text(text,encoding='utf-8')
            row.update(r,parse_status='parsed',source_sha256=pdf['sha256'],page_sha256=page['sha256'],
                text_file=text_path.relative_to(OUT).as_posix(),source=pdf)
            metadata_errors.extend({'data_week':row['data_week'],**m} for m in r['metadata_after_or_missing_bound'])
        except Exception as exc:
            row.update(parse_status='failed',error_type=type(exc).__name__,error=str(exc)[:800]); errors.append(row.copy())
        records.append(row)
        if len(records)%25==0 or row['parse_status']=='failed':
            print(json.dumps({'parsed':len(records)-len(errors),'processed':len(records),'failures':len(errors),'metadata_failures':len(metadata_errors)}),flush=True)
    byweek={r['data_week']:r for r in records if r['parse_status']=='parsed'}; vintage=[]; comparisons=0
    for r in byweek.values():
        for date_key,col in [('prior_week','prior'),('year_ago_week','year_ago')]:
            old=byweek.get(r[date_key])
            if old:
                for field in FIELDS:
                    comparisons+=1
                    if Decimal(old['values'][field]['current'])!=Decimal(r['values'][field][col]):
                        vintage.append({'observation_week':r[date_key],'field':field,'later_column':col,
                            'earlier_release':old['release_date'],'earlier_pdf':old['source_sha256'],'earlier_value':old['values'][field]['current'],
                            'later_release':r['release_date'],'later_pdf':r['source_sha256'],'later_value':r['values'][field][col]})
    save(OUT/'original-vintages.json',{'releases':records,'fields':FIELDS,'columns':COLS})
    save(OUT/'cross-vintage-differences.json',{'comparisons':comparisons,'differences':vintage,'policy':'Keep every report own values; never overwrite earlier releases.'})
    summary={'all_original_fields_valid':len(records)==289 and not errors and not metadata_errors,
        'parsed_releases':len(records)-len(errors),'stock_cells_checked':(len(records)-len(errors))*133,
        'parse_errors':errors,'metadata_after_conditional_bound':metadata_errors,
        'cross_vintage_comparisons':comparisons,'cross_vintage_differences':len(vintage),
        'source_ready_for_development':False,'first_vintage_certified':False,'candidate_designed':False,
        'parser_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save(OUT/'field-review.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ['parse_errors','metadata_after_conditional_bound']}),flush=True)


if __name__=='__main__':
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    parser=argparse.ArgumentParser(); parser.add_argument('--sample-check',action='store_true'); args=parser.parse_args()
    (sample_check if args.sample_check else inspect)()
