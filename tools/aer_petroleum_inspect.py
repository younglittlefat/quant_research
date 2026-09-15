"""Inspect source95 captured originals; no HTTP, candidate or account execution."""
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import calendar
import hashlib
import json
import re
import shutil

import pdfplumber
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-source-v1'


def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


class Rows(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr': self.row=[]
        elif tag in ['td','th'] and self.row is not None: self.cell={'text':'','links':[]}
        elif tag=='a' and self.cell is not None:
            href=dict(attrs).get('href')
            if href: self.cell['links'].append(href)
    def handle_data(self,data):
        if self.cell is not None: self.cell['text']+=data
    def handle_endtag(self,tag):
        if tag in ['td','th'] and self.cell is not None:
            self.cell['text']=' '.join(self.cell['text'].split()); self.row.append(self.cell); self.cell=None
        elif tag=='tr' and self.row is not None:
            self.rows.append(self.row); self.row=None


def catalogue(raw):
    parser=Rows(); parser.feed(raw); records=[]; month=None
    for row in parser.rows:
        if row and row[0]['text'] and row[0]['text'] in list(calendar.month_name):
            month=list(calendar.month_name).index(row[0]['text'])
        for i,cell in enumerate(row):
            for href in cell['links']:
                match=re.search(r'/archive/(20\d{2})/(20\d{2}_[^/]+)/wpsr_[^/]+\.php$',href)
                if not match or not cell['text'].isdigit(): continue
                assert month and i+1<len(row)
                year=int(match.group(1)); release=date(year,month,int(cell['text']))
                data_label=row[i+1]['text']; parts=data_label.split('/')
                assert 1<=len(parts)<=2 and all(p.isdigit() for p in parts)
                data_month=int(parts[0]) if len(parts)==2 else month
                data_year=year-(data_month>month)
                ending=date(data_year,data_month,int(parts[-1]))
                records.append({'url':urljoin('https://www.eia.gov',href),'release_date':release.isoformat(),
                    'data_week':ending.isoformat(),'archive_release_cell':cell['text'],'archive_data_cell':data_label})
    assert len({r['url'] for r in records})==len(records)
    return records


def stock_rows(text):
    records=[]; started=False
    for original in text.splitlines():
        line=' '.join(original.split())
        if line.startswith('Crude Oil '): started=True
        if not started: continue
        match=re.match(r'(.+?)\.{2,}\s*(.+)$',line)
        if not match: continue
        label=match.group(1).strip(); tokens=match.group(2).split()
        assert len(tokens)==7,(label,tokens)
        assert all(re.fullmatch(r'-?[\d,]+\.\d',s) for s in tokens),(label,tokens)
        records.append({'label':label,'values':[float(s.replace(',','')) for s in tokens]})
        if label.startswith('Total Stocks (Excluding SPR)'): break
    assert len(records)==19,len(records)
    return records


def main():
    receipt=json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8'))
    assert receipt['complete'] and receipt['calls']==21
    failures=[r for r in receipt['sources'] if r['status']!='received']
    assert len(failures)==6 and all(r['kind']=='table1_csv' and r['error']=='HTTP Error 406: Not Acceptable' for r in failures)
    source=next(r for r in receipt['sources'] if r['kind']=='archive')
    records=catalogue((OUT/source['file']).read_text(encoding='utf-8'))
    save('inspection/archive-rows.json',{'source_sha256':source['sha256'],'records':records})
    by_url={r['url']:r for r in records}; results=[]; cells=0
    for row in receipt['sources']:
        if row['kind']!='table1_pdf': continue
        assert row['status']=='received'
        sample=row['sample_kind']; path=OUT/row['file']; archived=by_url[row['parent']['url']]
        with pdfplumber.open(path) as pdf:
            assert len(pdf.pages)==1
            text=pdf.pages[0].extract_text(x_tolerance=2,y_tolerance=3)
        reader=PdfReader(path); layout=reader.pages[0].extract_text(extraction_mode='layout')
        a=stock_rows(text); b=stock_rows(layout)
        assert [r['values'] for r in a]==[r['values'] for r in b]
        pdf_week=datetime.strptime(re.search(r'Week Ending (\d+/\d+/\d{4})',text).group(1),'%m/%d/%Y').date().isoformat()
        assert pdf_week==archived['data_week']
        page=next(r for r in receipt['sources'] if r['kind']==sample)
        page_text=(OUT/page['file']).read_text(encoding='utf-8')
        plain=re.sub(r'<[^>]+>',' ',page_text).replace('&nbsp;',' ')
        plain=' '.join(plain.split())
        published=datetime.strptime(re.search(r'Release Date:\s*(\w+ \d+, \d{4})',plain).group(1),'%B %d, %Y').date().isoformat()
        assert published==archived['release_date']
        cells+=19*7
        # Rounded PDF stocks and published changes are retained as distinct original fields.
        differences=[{'row':r['label'],'shown_subtraction':round(r['values'][0]-r['values'][1],1),
            'own_reported_change':r['values'][2]} for r in a if abs(r['values'][0]-r['values'][1]-r['values'][2])>.00001]
        assert all(abs(x['shown_subtraction']-x['own_reported_change'])<=.10000001 for x in differences)
        results.append({'sample':sample,'pdf_sha256':row['sha256'],'page_sha256':page['sha256'],**archived,
            'rows':a,'two_pdf_extractors_equal':True,'cells_checked':133,'rounding_differences_preserved':differences,
            'visual_page_checked':True,'stock_unit':'million_barrels','change_percent_columns':[3,6]})
    assert cells==798
    bounded=[r for r in records if '2021-01-01'<=r['release_date']<='2026-07-16']
    duplicate={d:[r['data_week'] for r in bounded if r['release_date']==d]
        for d in sorted({r['release_date'] for r in bounded}) if sum(r['release_date']==d for r in bounded)>1}
    assert duplicate=={'2022-06-29':['2022-06-17','2022-06-24'],'2023-11-15':['2023-11-03','2023-11-10']}
    contract=(OUT/'inspection/carrier_contract-compact.txt').read_text(encoding='utf-8')
    assert all(v in contract for v in ['能源化工','甲醇','PTA','动力煤','玻璃','2019','20.6%','33.10%','38.9%','7.4%'])
    save('inspection/sample-validation.json',{'samples':results,'original_pdf_stock_cells_checked':cells,
        'csv_pdf_crosscheck_performed':False,'csv_failures':failures,'complete_archive_records':len(records),
        'bounded_20210101_20260716_records':len(bounded),'duplicate_release_dates':duplicate,
        'carrier_page_zero_based':10,'carrier_page_visually_checked':True,
        'carrier_historical_weights_or_oil_beta_validated':False,
        'supply_panel_boundary':'2023-11-15 adds transfers rows and changes adjustment definitions; numeric stock parser excludes lower supply panel.',
        'decoder_boundary':'pypdf contract text is garbled; retained original extraction, used pdfplumber and rendered page for identity.',
        'source_ready_for_development':False,'first_vintage_certified':False,'candidate_designed':False})
    shutil.copyfile(__file__,OUT/'inspection'/Path(__file__).name)
    save('inspection/inspector-identity.json',{'path':str(Path(__file__).resolve()),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    print(json.dumps({'pdf_stock_cells_checked':cells,'samples':len(results),'archive_records':len(records),
        'bounded_records':len(bounded),'duplicate_dates':duplicate,'source_ready_for_development':False}))


if __name__=='__main__': main()
