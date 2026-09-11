"""Read original source70 pages/PDFs/XLS; qualify content and clock separately."""
from datetime import datetime
from decimal import Decimal
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
import hashlib
import json
import re
import sys

from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-gold-publication-source-v1'
PRIOR=ROOT/'artifacts/aer-gold-reserve-workbooks-v1'
WHEEL=PRIOR/'decoder-dependency/xlrd-2.0.2-py2.py3-none-any.whl'
sys.path.insert(0,str(WHEEL))
import xlrd


def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))


def write(p,value):
    p=Path(p);temp=p.with_suffix(p.suffix+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');temp.replace(p)


def clean(v):return re.sub(r'\s+','',str(v))


def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def inspect():
    assert not (OUT/'artifact_bundle.json').exists()
    assert digest(WHEEL)==read(PRIOR/'decoder-dependency/verification.json')['wheel_sha256']
    receipt=read(OUT/'capture-receipt.json');sources=receipt['sources']
    html_stocks={r['month']:r for r in read(ROOT/'artifacts/aer-gold-reserve-source-v1/monthly-stocks.json') if r['quantity_10000_oz'] is not None}
    pages={};pdfs=[];books=[];observations=[];comparisons=[]
    for source in sources:
        path=OUT/source['file'];assert source['status']=='received' and digest(path)==source['sha256']
        if source['kind']=='regional_page':
            html=path.read_text(encoding=source['encoding'])
            text=re.sub(r'\s+',' ',unescape(re.sub(r'<[^>]+>',' ',html)))
            date=re.search(r'发布日期[：:]\s*(\d{4}-\d{2}-\d{2})',text);assert date
            unfollowed=[]
            for a in source['anchors']:
                v=clean(a['text']);href=a['attrs'].get('href','')
                if v.lower() in ['html','xlsx','xls','pdf'] and urlsplit(href).hostname!='www.safe.gov.cn':
                    unfollowed.append({'visible_text':v,'attrs':a['attrs'],'request_performed':False,
                        'reason':'Literal href host is outside the preregistered www.safe.gov.cn source allowlist; no route rewritten in source70.'})
            pages[source['url']]={'source':source,'publication_date':date[1],'unfollowed_visible_links':unfollowed,
                'attachments':[s['file'] for s in sources if s.get('parent')==source['url']]}
        elif path.suffix=='.pdf':
            reader=PdfReader(path);assert len(reader.pages)==1
            text=reader.pages[0].extract_text()
            section=re.search(r'4\.\s*黄金(.*?)Gold(.*?)5\.\s*其他',text,re.S);assert section,source['file']
            vals=re.findall(r'[+-]?\d+\.\d{2}',section[1])
            qty=re.findall(r'(\d+)万盎司',clean(section[2]));assert len(vals)==len(qty) and len(vals)%2==0
            months=re.findall(r'2021\.\d\d',text[:text.index('亿美元')]);assert months==[f'2021.{m:02d}' for m in range(1,13)]
            records=[]
            for i in range(len(qty)//2):
                assert qty[2*i]==qty[2*i+1]
                records.append({'month':f'2021-{i+1:02d}','quantity_10000_oz':qty[2*i],
                    'gold_100million_usd':vals[2*i],'gold_100million_sdr':vals[2*i+1],
                    'source_file':source['file'],'source_sha256':source['sha256'],'parent':source['parent']})
            pdfs.append({'source':source,'pages':1,'text':text,'metadata':{str(k):str(v) for k,v in (reader.metadata or {}).items()},
                'observations':records,'independent_original_value_months':len(records)})
            observations+=records
        elif path.suffix=='.xls':
            book=xlrd.open_workbook(path,formatting_info=True);sheet=book.sheet_by_index(0)
            cells=[{'row':r+1,'column':c+1,'value':sheet.cell_value(r,c),'type':sheet.cell_type(r,c),
                'format':book.format_map[book.xf_list[sheet.cell_xf_index(r,c)].format_key].format_str}
                for r in range(sheet.nrows) for c in range(sheet.ncols) if sheet.cell_type(r,c) not in [0,6]]
            values={(c['row'],c['column']):c['value'] for c in cells}
            header=next(r for (r,c),v in values.items() if c==1 and '项目' in str(v))
            goldrow=next(r for (r,c),v in values.items() if c==1 and clean(v).startswith('4.黄金'))
            qrows={r for (r,c),v in values.items() if '万盎司' in str(v)};assert len(qrows)==1;qrow=qrows.pop()
            records=[]
            for i in range(12):
                c=2+2*i;month=format(Decimal(clean(values[(header,c)])),'.2f').replace('.','-');assert month==f'2021-{i+1:02d}'
                q=[clean(values.get((qrow,c+j),'')) for j in [0,1]];assert q[0]==q[1]
                if not q[0]:
                    assert clean(values.get((goldrow,c),''))==clean(values.get((goldrow,c+1),''))=='';continue
                match=re.fullmatch(r'(\d+)万盎司',q[0]);assert match
                records.append({'month':month,'quantity_10000_oz':match[1],'gold_100million_usd':clean(values[(goldrow,c)]),
                    'gold_100million_sdr':clean(values[(goldrow,c+1)]),'source_file':source['file'],'source_sha256':source['sha256'],'parent':source['parent']})
            books.append({'source':source,'sheet':sheet.name,'cells':cells,'merged_cells':sheet.merged_cells,
                'hidden_rows':[r+1 for r,v in sheet.rowinfo_map.items() if v.hidden],
                'hidden_columns':[c+1 for c,v in sheet.colinfo_map.items() if v.hidden],
                'other_sheets':[{'name':s.name,'nonempty_cells':sum(s.cell_type(r,c) not in [0,6] for r in range(s.nrows) for c in range(s.ncols))} for s in book.sheets()[1:]],
                'observations':records,'formula_boundary':'BIFF cached values only; all original bytes and explicit quantity strings retained.'})
            observations+=records;book.release_resources()
    for record in observations:
        for field in ['quantity_10000_oz','gold_100million_usd','gold_100million_sdr']:
            residual=Decimal(record[field])-Decimal(html_stocks[record['month']][field])
            comparisons.append({'file':record['source_file'],'month':record['month'],'field':field,'residual':str(residual),'equal':abs(residual)<=Decimal('1e-8')})
    clock_checks=[]
    for url,page in pages.items():
        rows=[r for r in observations if r['parent']==url];months=sorted({r['month'] for r in rows})
        future=[m for m in months if m>=page['publication_date'][:7]]
        # A month-end stock for the same month cannot be treated as realized
        # before that month's end; every observed wrapper here is mid-month.
        clock_checks.append({'page':url,'publication_date':page['publication_date'],'observed_months':months,
            'not_yet_realized_month_ends_at_page_date':future,'page_clock_invalid_for_current_attachment':bool(future),
            'limited_retained_publication_condition':bool(rows) and not future,
            'immutable_first_vintage_certified':False,'full_Base_span_ready':False,
            'unfollowed_visible_links':page['unfollowed_visible_links']})
    duplicates=[]
    byhash={}
    for source in sources:
        if source['kind']=='attachment':byhash.setdefault(source['sha256'],[]).append(source['file'])
    for sha,files in byhash.items():
        if len(files)>1:duplicates.append({'sha256':sha,'files':files})
    write(OUT/'regional-pages.json',list(pages.values()));write(OUT/'pdf-decoded.json',pdfs);write(OUT/'xls-decoded.json',books)
    write(OUT/'gold-observations.json',observations);write(OUT/'comparison.json',comparisons);write(OUT/'publication-clock-checks.json',clock_checks)
    write(OUT/'visual-review.json',{'reviewed_complete_pages':[{'source':'raw/004.pdf','png':'rendered/004.png','finding':'Twelve2021months havegoldquantityandUSD/SDRvalues;lateyearcolumns populated despiteAugustwrapper.'},
        {'source':'raw/005.pdf','identical_copy':'raw/008.pdf','png':'rendered/005.png','finding':'OnlyJan-May2021columns havegoldquantityandvaluations;June-Deccolumns blank,notzero.'}],
        'source_not_modified':True,'pdf_duplicate_bytes_verified':True})
    summary={'calls':receipt['calls'],'received_bytes':receipt['received_bytes'],'pages':len(pages),'attachments':len(sources)-len(pages),
        'unique_attachment_hashes':len(byhash),'duplicate_attachment_pairs':duplicates,
        'gold_field_comparisons':len(comparisons),'field_mismatches':[r for r in comparisons if not r['equal']],
        'clock_checks':clock_checks,'limited_unique_stock_months':['2021-01','2021-02','2021-03','2021-04','2021-05'],
        'earliest_nonconflicting_retained_page_date':'2021-07-26','Base_starts_before_that_date':True}
    write(OUT/'source-inspection.json',summary)
    review={'status':'blocked_qualification','candidate_designed':False,'candidate_returns':None,'observed':summary,
        'explanation':'Shanghai August2021page links a fullyear2021PDF and cannot date its current content. Two Shaanxi dates link identical Jan-Mayfiles, so do not add two separate monthlyupdates. Jiangxi visiblelinks have literal nonallowlisted IP host and were not requested. Full historical availability remains missing.',
        'memory_application':'Preserve source68/69 agreement and parser failures; dated branch wrappers do not resolve all missing monthly clocks. No independent economic mechanism orA205isclaimed.',
        'failure_boundary':'Limited historical-page/content consistency is not immutable firstvintage or fullBasecoverage. MissingJune-DecinShaanxifiles areblank,notzeros. Jiangxi skippedhost isnotproofits underlying officialfileisabsent; no hostmappingperformedin70.',
        'reopen_condition':'A separately frozen and provenance-preserving official-host route check can test the two exact Jiangxi20210608attachmentpaths; broader monthly publication coverage must still be established.',
        'next_action':'Inspect the two observed Jiangxi attachment paths under a new bounded official-host route hypothesis if justified; preserve70clockcounterexample and do not designA205.'}
    write(OUT/'review.json',review);(OUT/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':inspect()
