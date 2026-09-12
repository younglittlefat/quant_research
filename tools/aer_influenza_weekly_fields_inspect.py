"""Bounded visual follow-up and source-only diagnostics for weekly-field extraction."""
from collections import Counter
from datetime import date
from pathlib import Path
import argparse,csv,json,re,shutil,subprocess
from aer_influenza_weekly_fields import ROOT,OUT,ref
from aer_influenza_large_originals import POPPLER
from quant_research.adapters.storage import read_json,write_json,file_hash


def render():
    inv=read_json(OUT/'field-inventory.json');plan=read_json(OUT/'plan.json')['source_contract'];chosen=[]
    for period in plan['fixed_visual_periods']:
        for page in plan['fixed_pages']:chosen.append((period,page,'fixed_existing_layout_control'))
    # New arithmetic failures from this full-field run, in chronological order.
    # Image-only tables are the preflight's known extraction boundary; no OCR is invented.
    failures=[r for r in inv['records'] if r['status']=='extracted' and r['comparison']['table_values_equal'] and not r['comparison']['table_arithmetic_pass']]
    for row in failures[:plan['max_additional_anomaly_pages']]:
        assert row['table_pages']['pypdf']==row['table_pages']['pdfminer'] and len(row['table_pages']['pypdf'])==1
        chosen.append((row['period'],row['table_pages']['pypdf'][0],'first_six_new_arithmetic_anomalies'))
    assert len(chosen)<=12;dest=OUT/'images';dest.mkdir(exist_ok=False);receipts=[]
    for period,page,reason in chosen:
        r=read_json(OUT/'periods'/f'{period}.json');source=Path(r['original']['source_root'])/r['original']['file'];prefix=dest/f'{period}-p{page:02}'
        args=[str(POPPLER),'-f',str(page),'-l',str(page),'-singlefile','-scale-to','1800','-png',str(source),str(prefix)]
        p=subprocess.run(args,capture_output=True,timeout=60);prefix.with_suffix('.stderr.txt').write_bytes(p.stderr);assert p.returncode==0
        receipts.append({'period':period,'page':page,'reason':reason,'file':prefix.with_suffix('.png').relative_to(OUT).as_posix(),'sha256':file_hash(prefix.with_suffix('.png')),'returncode':p.returncode,'source_sha256':r['original']['sha256'],'command':args})
    write_json(OUT/'render-receipts.json',{'images':receipts,'selection':'Three frozen layout controls plus first six chronological new arithmetic failures; all other gaps remain unreviewed.','poppler_ref':ref(POPPLER),'inspector_ref':ref(__file__)})
    print(json.dumps({'rendered_pages':len(receipts),'new_arithmetic_periods':[r['period'] for r in failures[:6]]}))


def summarize():
    inv=read_json(OUT/'field-inventory.json');anomalies=[];date_errors=[];missing_date=[];table_gaps=[];scope=Counter();rawcounts=[];metadata=[]
    for item in inv['records']:
        if item['status']!='extracted':continue
        row=read_json(OUT/item['file']);period=row['period'];end=date.fromisocalendar(int(period[:4]),int(period[-2:]),7).isoformat();start=date.fromisocalendar(int(period[:4]),int(period[-2:]),1).isoformat()
        if item['comparison']['table_values_equal']:
            failures=[x for x in row['engines']['pdfminer']['tables'][0]['checks'] if not x['pass']]
            if failures:anomalies.append({'period':period,'failures':failures,'visual_status':'recorded separately','table_ref':item['file']})
        else:
            table_gaps.append({'period':period,'engines':{k:[{'page':t['physical_page'],'rows':list(t['rows']),'numeric_text_present':t['numeric_text_present'],'ambiguous_rows':t['ambiguous_rows']} for t in v['tables']] for k,v in row['engines'].items()}})
        for engine,value in row['engines'].items():
            if not value['week_ranges']:missing_date.append({'period':period,'engine':engine})
            for match in value['week_ranges']:
                parts=list(map(int,match['parts']));actual=[date(*parts[:3]).isoformat(),date(*parts[3:]).isoformat()]
                if actual!=[start,end]:date_errors.append({'period':period,'engine':engine,'page':match['physical_page'],'actual':actual,'expected_ISO':[start,end]})
        scope.update(set(x['phrase'] for x in row['engines']['pdfminer']['scope_markers']))
        meta=row['metadata'];metadata.append({'period':period,'raw_creation':meta.get('/CreationDate'),'raw_modification':meta.get('/ModDate'),'notice_dates':row['notice_dates'],
            'first_vintage_qualified':False,'modification_after_report_year':str(meta.get('/ModDate',''))[2:6]>period[:4]})
        comparison=row['comparison'];flat={'period':period,'ILI_south_percent':comparison['ILI_percent']['south'],'ILI_north_percent':comparison['ILI_percent']['north'],
            'numeric_extraction_agrees':comparison['numeric_field_extraction_agrees'],'weekly_fields_qualified':False,'first_vintage_qualified':False,'source_sha256':row['original']['sha256']}
        for label in ['tested','positive','A','H1','H3','A_untyped','B','B_untyped','Victoria','Yamagata']:
            for i,region in enumerate(['south','north','total']):
                value=comparison['table_rows'][label][i] if comparison['table_rows'] else None
                flat[label+'_'+region+'_count']=value['count'] if value else None;flat[label+'_'+region+'_printed_percent']=value['printed_percent'] if value else None
        rawcounts.append(flat)
    with (OUT/'weekly-fields.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rawcounts[0]));writer.writeheader();writer.writerows(rawcounts)
    kinds=Counter(x['kind'] for r in anomalies for x in r['failures']);zero=sum(x.get('denominator')==0 for r in anomalies for x in r['failures'])
    summary={'metrics':inv['metrics'],'arithmetic_failure_periods':len(anomalies),'arithmetic_failure_counts':dict(kinds),'zero_denominator_failures':zero,
        'table_extraction_gaps':table_gaps,'arithmetic_anomalies':anomalies,'week_range_conflicts':date_errors,'week_range_not_extracted':missing_date,'scope_marker_period_counts':dict(scope),
        'metadata':metadata,'boundary':'CSV preserves only mutually matching text values, including values whose arithmetic fails; flags must be consumed. It is not a strategy-ready dataset. ILI visit-count denominators are not inferred.'}
    write_json(OUT/'field-diagnostics.json',summary);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps({k:v for k,v in summary.items() if k in ['arithmetic_failure_periods','arithmetic_failure_counts','zero_denominator_failures','scope_marker_period_counts']},ensure_ascii=False))
    print(json.dumps({'week_range_conflicts':len(date_errors),'week_range_not_extracted':len(missing_date),'table_extraction_gaps':len(table_gaps),'modification_after_report_year':sum(r['modification_after_report_year'] for r in metadata)}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['render','summarize']);{'render':render,'summarize':summarize}[p.parse_args().action]()
