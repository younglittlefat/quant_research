"""Inspect fixed sentinel originals; preserve source conflicts and raw table values."""
from decimal import Decimal
from collections import Counter
from copy import deepcopy
from datetime import date
from pathlib import Path
import json
import re
import shutil

from aer_influenza_period_originals import ROOT,OUT,SENTINELS,SOURCE120,PREP
from quant_research.adapters.storage import read_json,write_json,file_hash

TABLES={
 '2021-W27':{'tested':['4354','2036','6390'],'positive':['163(3.7%)','23(1.1%)','186(2.9%)'],
  'A':['0','0','0'],'H3':['0','0','0'],'H1':['0','0','0'],'A_untyped':['0','0','0'],
  'B':['163(100%)','23(100%)','186(100%)'],'B_untyped':['13(8%)','0(0%)','13(7%)'],
  'Victoria':['150(92%)','23(100%)','173(93%)'],'Yamagata':['0','0','0']},
 '2025-W21':{'tested':['10887','3120','14007'],'positive':['55(0.5%)','76(2.4%)','131(0.9%)'],
  'A':['46(83.6%)','69(90.8%)','115(87.8%)'],'H1':['16(34.8%)','8(11.6%)','24(20.9%)'],
  'H3':['30(65.2%)','61(88.4%)','91(79.1%)'],'A_untyped':['0','0','0'],'B':['9(16.4%)','7(9.2%)','16(12.2%)'],
  'B_untyped':['0','0','0'],'Victoria':['9(100.0%)','7(100.0%)','16(100.0%)'],'Yamagata':['0','0','0']},
 '2024-W01':{'tested':['5863','5707','11570'],'positive':['3079(52.5%)','2058(36.1%)','5137(44.4%)'],
  'A':['1945(63.2%)','871(42.3%)','2816(54.8%)'],'H3':['1936(99.5%)','843(96.8%)','2779(98.7%)'],
  'H1':['9(0.5%)','28(3.2%)','37(1.3%)'],'A_untyped':['0','0','0'],'B':['1134(36.8%)','1187(57.7%)','2321(45.2%)'],
  'B_untyped':['4(0.4%)','0','4(0.2%)'],'Victoria':['1130(99.6%)','1187(100%)','2317(99.8%)'],'Yamagata':['0','0','0']},
 '2024-W37':{'tested':['5214','1846','7060'],'positive':['276(5.3%)','15(0.8%)','291(4.1%)'],
  'A':['272(98.6%)','13(86.7%)','285(97.9%)'],'H1':['263(96.7%)','13(100%)','276(96.8%)'],
  'H3':['9(3.3%)','0','9(3.2%)'],'A_untyped':['0','0','0'],'B':['4(1.4%)','2(13.3%)','6(2.1%)'],
  'B_untyped':['0','0','0'],'Victoria':['4(100.0%)','2(100.0%)','6(100.0%)'],'Yamagata':['0','0','0']}}


def compact(text):return re.sub(r'\s+','',text).replace('（','(').replace('）',')')


def sentinels():
    path=OUT/('pdf-read.json' if (OUT/'pdf-read.json').exists() else 'pdf-read-progress.json');rows=read_json(path)['PDFs'];images=read_json(OUT/'rendered-pages.json')['pages']
    chosen={r['period']:r for r in rows if r['period'] in SENTINELS};assert len(chosen)==4 and len(images)==20
    for image in images:assert image['returncode']==0 and file_hash(OUT/image['file'])==image['sha256']
    tables=[];page_text={}
    for period,raw_rows in TABLES.items():
        r=chosen[period];assert r['result']['status']=='read';texts={}
        for engine in ['pypdf','pdfminer']:
            p=(OUT/r['result_file']).parent/(engine+'.txt');pages=re.split(r'\r?\n\f\r?\n',p.read_text(encoding='utf-8'))
            assert len(pages)==r['result']['pages'];texts[engine]=pages;table=compact(pages[3])
            if period=='2021-W27':assert '4354' not in table and '检测数435420366390' not in table
            else:
                for values in raw_rows.values():assert ''.join(values) in table
        page_text[period]=texts
        counts={k:[int(re.match(r'\d+',x)[0]) for x in values] for k,values in raw_rows.items()};types=[];percent=[]
        for values in counts.values():assert values[0]+values[1]==values[2]
        for parent,children in [('positive',['A','B']),('A',['H1','H3','A_untyped']),('B',['B_untyped','Victoria','Yamagata'])]:
            for region in range(3):
                assert counts[parent][region]==sum(counts[k][region] for k in children);types.append({'parent':parent,'children':children,'region':region})
        for name,values in raw_rows.items():
            for region,raw in enumerate(values):
                match=re.search(r'\((\d+(?:\.\d+)?)%\)',raw)
                if not match:continue
                denominator='tested' if name=='positive' else 'positive' if name in ['A','B'] else 'A' if name in ['H1','H3','A_untyped'] else 'B'
                printed=match[1];decimals=len(printed.split('.')[1]) if '.' in printed else 0;tolerance=Decimal('0.5')*(Decimal(10)**(-decimals))
                assert counts[denominator][region]>0;calculated=Decimal(counts[name][region])*100/Decimal(counts[denominator][region])
                assert abs(calculated-Decimal(printed))<=tolerance
                percent.append({'row':name,'region':region,'numerator':counts[name][region],'denominator_row':denominator,'denominator':counts[denominator][region],
                    'printed':printed,'calculated':str(calculated),'tolerance':str(tolerance)})
        img=next(x for x in images if x['period']==period and x['page']==4)
        tables.append({'period':period,'PDF_sha256':r['source']['sha256'],'render_sha256':img['sha256'],'raw_rows':raw_rows,'counts':counts,
            'numeric_cells':30,'regional_checks':10,'type_checks':types,'percent_checks':percent,
            'table_text_coverage':'image-only table, manually read from original page' if period=='2021-W27' else 'all30numeric cells and printed percentages match both text engines and original page'})
    # Separate clinical assay paragraph, not the main regional detection table.
    for pages in page_text['2025-W21'].values():
        p4=compact(pages[3]);assert '92株A(H1N1)pdm09' in p4 and '7株(7.6%)' in p4 and '85株(93.4%)' in p4
    drug={'period':'2025-W21','physical_page':4,'total_assays':92,'reduced_sensitivity_count':7,'sensitive_count':85,
        'printed_reduced_percent':'7.6','printed_sensitive_percent':'93.4','counts_sum':7+85,
        'sensitive_percent_from_printed_counts':str(Decimal(85)*100/Decimal(92)),
        'printed_sensitive_percent_consistent':False,'resolution':'Keep counts and printed percentage separately; no correction or clinical/strategy inference.'}
    assert drug['counts_sum']==92 and abs(Decimal(drug['sensitive_percent_from_printed_counts'])-Decimal('93.4'))>Decimal('0.05')
    result={'tables':tables,'numeric_cells':120,'regional_checks':40,'type_checks':36,'percent_checks':sum(len(x['percent_checks']) for x in tables),
        'all_rendered_pages_visually_checked':20,'visual_page_refs':images,'new_source_conflicts':[
            {'period':'2021-W27','issue':656,'cover_date_range':['2021-07-12','2021-07-18'],'overview_cutoff':'2021-07-18',
             'interior_week_range':['2021-07-05','2021-07-11'],'imprint_date':'2021-07-15','HTML_date':'2021-07-16',
             'finding':'Cover and overview conflict with interior week, and end after imprint/creation/HTML date; source original kept unchanged.'},
            {'period':'2025-W21','issue':858,'HTML_overview_cutoff':'2025-05-29','PDF_cover_and_overview_cutoff':'2025-05-25',
             'imprint_date':'2025-05-28','finding':'Retained PDF consistently covers May19-25; current HTML differs. This does not establish historical PDF version.'},drug],
        'imprint_dates':{'2021-W27':'2021-07-15','2025-W21':'2025-05-28','2024-W01':'2024-01-11','2024-W37':'2024-09-18'},
        'metadata_boundaries':['2024W01 raw creation timezone is +16:43; retain raw value, do not replace it with an assumed standard zone.',
            '2024W01 and2024W37 ModDate fields record2026-01-22, and current HTTP modification is2026-01-23. No earlier bytes prove unchanged content.',
            '2025W21 PDF metadata retains2025-05-28 creation/modification while current HTTP file isdated2026-01-23. Neither alone establishes first-public availability.'],
        'source117_W46_conflict_retained':True,'source_ready_for_development':False,'candidate_designed':False,
        'limits':['Fixed-sample count checks do not cover the entire265report inventory or qualify daily fields.',
            '2021H1 source label is甲型(H1N1), while later pages useA(H1N1)pdm09; raw labels are retained byPDF/tableimage and not silently standardized into a qualified field.',
            'ILI percentages, regional lab counts, outbreak groups and drug/antigen assays have distinct populations and denominators.']}
    assert result['percent_checks']==67
    write_json(OUT/'sentinel-review.json',result);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps({'numeric_cells':120,'checks':40+36+result['percent_checks'],'images_viewed':20,'drug_percentage_conflict':drug},ensure_ascii=False))


def periods():
    capture=read_json(OUT/'capture.json');reader=read_json(OUT/'pdf-read.json');assert capture['complete'] and reader['complete']
    sources=capture['sources'];assert len(sources)==capture['calls']==263 and [r['ordinal'] for r in sources]==list(range(263))
    good=[r for r in sources if r['kind']=='pdf' and r['status']=='received'];failed=[r for r in sources if r['status']!='received']
    assert {r['period'] for r in good}=={r['period'] for r in reader['PDFs']}
    inventory=deepcopy(read_json(SOURCE120/'attachment-inventory.json')['records']);known={r['period']:r for r in inventory}
    for notice in read_json(OUT/'notice-read.json')['records']:
        assert notice['attachment'] and notice['source']['status']=='received'
        entry=known[notice['source']['period']];assert entry['PDF_URL'] is None
        entry.update(PDF_URL=notice['attachment']['url'],PDF_anchor=notice['attachment']['text'],notice_source_root=str(OUT),notice_file=notice['source']['file'],notice_sha256=notice['source']['sha256'])
    summaries=[]
    for row in reader['PDFs']:
        result=row['result'];source=row['source'];assert result['source_sha256']==source['sha256'] and file_hash(OUT/source['file'])==source['sha256']
        assert result==read_json(OUT/row['result_file']);text_pages={};cover={};imprint={};overview={}
        for engine,key in [('pypdf','pypdf_page_characters'),('pdfminer','pdfminer_page_characters')]:
            path=(OUT/row['result_file']).parent/(engine+'.txt')
            if not path.exists():continue
            pages=re.split(r'\r?\n\f\r?\n',path.read_text(encoding='utf-8'));assert len(pages)==result['pages'] and list(map(len,pages))==result[key]
            text_pages[engine]=pages;front=compact(pages[0]);back=compact(pages[-1]);body=compact(pages[2]) if len(pages)>2 else ''
            matches=re.findall(r'(20\d{2})年第(\d+)周',front);issues=[int(x) for x in re.findall(r'总第(\d+)期',front)]
            periods_found=[f'{y}-W{int(w):02}' for y,w in matches]
            cover[engine]={'characters':len(pages[0]),'periods':periods_found,'issues':issues,'identity_matches':periods_found==[row['period']] and issues==[known[row['period']]['expected_issue']]}
            imprint[engine]=re.findall(r'编发日期[:：](20\d{2})年(\d{1,2})月(\d{1,2})日',back)
            overview[engine]=re.findall(r'截至(20\d{2})年(\d{1,2})月(\d{1,2})日',body)
        metadata=result.get('metadata',{});expected=date.fromisocalendar(int(row['period'][:4]),int(row['period'][-2:]),7).isoformat()
        normalized_overview={k:[date(*map(int,x)).isoformat() for x in values] for k,values in overview.items()}
        summaries.append({'period':row['period'],'source_sha256':source['sha256'],'result_file':row['result_file'],'pages':result.get('pages'),
            'read_status':result['status'],'page_errors':result.get('page_errors',[]),'cover_text':cover,'imprint_date_parts':imprint,
            'overview_dates':normalized_overview,'expected_ISO_week_end':expected,
            'metadata':metadata,'creation_date':result.get('creation_date'),'modification_date':result.get('modification_date'),
            'creation_date_error':result.get('creation_date_error'),'modification_date_error':result.get('modification_date_error'),
            'current_HTTP_last_modified':source.get('headers',{}).get('fields',{}).get('last-modified',[]),
            'date_token_group':source['date_token_group'],
            'both_engines_blank_pages':sum(not a.strip() and not b.strip() for a,b in zip(text_pages.get('pypdf',[]),text_pages.get('pdfminer',[]))),
            'manual_full_document_review':False,'weekly_fields_qualified':False,'first_vintage_qualified':False})
        entry=known[row['period']];assert entry['complete_original'] is None and entry['PDF_URL']==source['url']
        entry['complete_original']={'source_root':str(OUT),'file':source['file'],'sha256':source['sha256'],'bytes':source['bytes'],'read_status':result['status'],'pages':result.get('pages')}
    failures=[]
    for row in failed:
        entry=known[row['period']];assert entry['complete_original'] is None and entry['PDF_URL']==row['url']
        length=row.get('headers',{}).get('fields',{}).get('content-length',[])
        item={k:row.get(k) for k in ['period','url','ordinal','returncode','http_status','curl_error','error_type','seconds','bytes','sha256']}
        item['declared_content_lengths']=length;failures.append(item);entry['source121_failure']=item
    assert len(inventory)==265 and len({r['PDF_URL'] for r in inventory})==265
    assert sum(r['complete_original'] is not None for r in inventory)==len(good)+4
    extra_images=read_json(OUT/'additional-identity-render.json')['records']
    for img in extra_images:assert img['returncode']==0 and file_hash(OUT/img['file'])==img['sha256']
    extra_review={'pages_visually_checked':3,'page_refs':extra_images,'findings':[
        {'period':'2022-W02','visible_cover':'Large year2022 and January10-16,2022 range; smaller title says2021年第2周，总第683期.','source_internal_year_conflict':True},
        {'period':'2022-W04','visible_cover':'Large year2022 and January24-30,2022 range; smaller title says2021年第4周，总第685期.','source_internal_year_conflict':True},
        {'period':'2026-W11','visible_cover':'2026年第11周，总第900期，March9-15,2026.','extracted_extra_identity':'2026W06,issue895,February2-8 appears in extracted text but is not visible in inspected render.','boundary':'Preserve text/render disagreement; do not treat hidden or covered text as a second visible report.'}]}
    grouped=[{'returncode':k[0],'http_status':k[1],'error':k[2],'count':v} for k,v in Counter((r.get('returncode'),r.get('http_status'),r.get('curl_error')) for r in failed).items()]
    metrics={'network_calls':capture['calls'],'successful_notices':2,'successful_new_PDFs':len(good),'reused_complete_PDFs':4,
        'complete_PDFs_in_inventory':len(good)+4,'missing_PDFs':len(failed),'new_PDF_pages':sum(r['pages'] or 0 for r in summaries),
        'read_status_counts':dict(Counter(r['read_status'] for r in summaries)),'failure_groups':grouped,
        'received_bytes_including_HTML_and_error_bodies':capture['received_bytes'],
        'jan23_filename_links':sum('P020260123' in r['PDF_URL'] for r in inventory),
        'jan23_filename_PDFs_received':sum(r['date_token_group'] for r in summaries),
        'jan23_filename_with_actual_2026_moddate':sum(r['date_token_group'] and str(r['modification_date']).startswith('2026-') for r in summaries),
        'creation_offsets':dict(Counter((r['creation_date'] or 'None')[-6:] for r in summaries)),
        'both_engines_blank_cover_PDFs':sum(all(v['characters']==0 for v in r['cover_text'].values()) for r in summaries),
        'both_engines_unique_matching_cover_PDFs':sum(all(v['identity_matches'] for v in r['cover_text'].values()) for r in summaries),
        'main_sample_numeric_cells':120,'main_sample_passed_checks':143,'visually_checked_pages':23}
    result={'metrics':metrics,'metadata_and_text_records':summaries,'missing_originals':failures,'additional_identity_review':extra_review,
        'sentinel_review_file':'sentinel-review.json','scope':'Every received PDF metadata and both page-text outputs checked mechanically; fixed20pages and three targeted identity pages actually viewed. No claim of all-page visual or full-field validation.',
        'source_ready_for_development':False,'candidate_designed':False}
    write_json(OUT/'period-content-review.json',result);write_json(OUT/'attachment-inventory.json',{'records':inventory,'source_ready_for_development':False})
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps(metrics,ensure_ascii=False))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('action',nargs='?',default='sentinels',choices=['sentinels','periods'])
    {'sentinels':sentinels,'periods':periods}[parser.parse_args().action]()
