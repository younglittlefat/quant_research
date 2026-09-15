"""Read the source119 catalog inventory; no network, formula or daily projection."""
from collections import Counter
from datetime import date, timedelta
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import json
import re
import shutil

from aer_influenza_catalog import ROOT, OUT, SOURCE116, PREP
from aer_influenza_source import select_links
from aer_treasury_calendar_source import ref
from quant_research.adapters.storage import read_json, write_json, file_hash

SOURCE117=ROOT/'artifacts/aer-influenza-transport-v1'
SOURCE118=ROOT/'artifacts/aer-influenza-originals-v1'


class Visible(HTMLParser):
    def __init__(self):super().__init__();self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ['script','style']:self.hidden+=1
        if tag in ['p','br','h3','h5','li']:self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ['script','style']:self.hidden-=1
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)


def visible(text):
    p=Visible();p.feed(text)
    return '\n'.join(x.strip() for x in ''.join(p.parts).splitlines() if x.strip())


def path_date(url):
    m=re.search(r'/t(\d{4})(\d{2})(\d{2})_',url)
    return date.fromisoformat('-'.join(m.groups())).isoformat() if m else None


def inventory():
    source=read_json(OUT/'catalogs.json');boundaries=read_json(OUT/'boundaries.json')['boundaries'];page_checks=[]
    entries=sorted(source['entries'],key=lambda x:x['week_end']);assert len(entries)==300
    for c in sorted(source['catalogs'],key=lambda c:c['parsed']['currentPage']):
        r=c['source'];p=(SOURCE116 if c['reused'] else OUT)/r['file'];raw=p.read_bytes();assert file_hash(p)==r['sha256']
        # Independent literal-list extraction checks all raw anchors/date attachments.
        text=raw.decode('utf-8-sig');items=re.findall(r'<li\b[^>]*>(.*?)</li\s*>',text,re.S|re.I);independent=[]
        for item in items:
            for href,label in re.findall(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>',item,re.S|re.I):
                label=unescape(re.sub(r'<[^>]+>','',label)).strip()
                if not re.search(r'20\d{2}',label) or '周' not in label:continue
                dates=re.findall(r'\((\d{4}-\d{2}-\d{2})\)',item);assert len(dates)==1
                independent.append((urljoin(r['url'],href),label,dates[0]))
        actual=[(x['url'],x['text'].strip(),x['catalog_date']) for x in c['parsed']['entries']]
        assert independent==actual and len(actual)==20 and not c['parsed']['unparsed']
        assert c['parsed']['countPage']==30
        weeks=[date.fromisoformat(x['week_end']) for x in c['parsed']['entries']]
        assert all(a-b==timedelta(days=7) for a,b in zip(weeks,weeks[1:]))
        page_checks.append({'page':c['parsed']['currentPage'],'source_sha256':r['sha256'],'captured_at':r['captured_at'],
            'reused':c['reused'],'rows':20,'first':c['parsed']['entries'][0]['period'],'last':c['parsed']['entries'][-1]['period'],
            'independent_raw_list_equal':True,'descending_weekly_labels':True})
    assert [r['page'] for r in page_checks]==list(range(15))
    duplicate_weeks={k:v for k,v in Counter(x['period'] for x in entries).items() if v>1}
    duplicate_urls={k:v for k,v in Counter(x['url'] for x in entries).items() if v>1}
    assert not duplicate_weeks and not duplicate_urls
    gaps=[{'before':a['period'],'after':b['period']} for a,b in zip(entries,entries[1:]) if date.fromisoformat(b['week_end'])-date.fromisoformat(a['week_end'])!=timedelta(days=7)]
    assert not gaps
    reversals=[{'earlier_week':a,'later_week':b} for a,b in zip(entries,entries[1:]) if b['catalog_date']<a['catalog_date']]
    mismatches=[]
    for e in entries:
        pd=path_date(e['url']);assert pd is not None
        if pd!=e['catalog_date']:mismatches.append({'period':e['period'],'url':e['url'],'catalog_date':e['catalog_date'],
            'path_date':pd,'delta_days':(date.fromisoformat(pd)-date.fromisoformat(e['catalog_date'])).days})
    # Exact old report URLs and actual complete original bytes, not period-name guesses.
    html={r['url']:{'source_root':str(SOURCE116),'source':r} for r in read_json(SOURCE116/'capture.json')['sources'] if r['status']=='received' and r['kind']=='report'}
    for r in read_json(OUT/'capture.json')['sources']:
        if r['kind']=='boundary_report' and r['status']=='received':html[r['url']]={'source_root':str(OUT),'source':r}
    complete={}
    for r in read_json(SOURCE118/'capture.json')['sources']:
        if r['status']!='received':continue
        p=SOURCE118/r['file'];raw=p.read_bytes();assert file_hash(p)==r['sha256'] and raw.startswith(b'%PDF-') and b'%%EOF' in raw[-2048:]
        complete[r['url']]={'source_root':str(SOURCE118),'file':r['file'],'sha256':r['sha256'],'bytes':len(raw),'qualification':'complete_bytes_only'}
    old=read_json(SOURCE116/'capture.json')['sources'][9];p=SOURCE117/'raw/001/response.body';raw=p.read_bytes()
    assert file_hash(p)=='b663d224425a498c3905828faa27a061ec47e1d84014d3afbdec6a5f16f0f284' and len(raw)==2072477 and b'%%EOF' in raw[-2048:]
    complete[old['url']]={'source_root':str(SOURCE117),'file':'raw/001/response.body','sha256':file_hash(p),'bytes':len(raw),
        'qualification':'supplementally_complete_bytes; frozen117gate_failed; internal_A_B_conflict_retained'}
    assert len(complete)==4
    for item in html.values():
        r=item['source'];p=Path(item['source_root'])/r['file'];assert file_hash(p)==r['sha256']
        _,links=select_links(r['url'],p.read_bytes(),'report');item['pdf_links']=links
    reports=[]
    for b in boundaries:
        assert b['status']=='unique';e=b['candidates'][0];item=html[e['url']];r=item['source'];text=(Path(item['source_root'])/r['file']).read_text(encoding='utf-8-sig')
        header=re.search(r'<div class="zw_text">(.*?)</h5>',text,re.S)[1];header_text=visible(header)
        pub=re.search(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})',header_text)[1]
        title=visible(re.search(r'<h3>(.*?)</h3>',header,re.S)[1]);period=re.search(r'(20\d{2})\s*第\s*(\d+)周',title)
        assert f'{int(period[1])}-W{int(period[2]):02}'==e['period'] and pub==e['catalog_date']
        filename=f"boundary-{b['cutoff']}.txt";(OUT/filename).write_text(visible(text),encoding='utf-8')
        following=min((x for x in entries if x['catalog_date']>b['cutoff']),key=lambda x:(x['catalog_date'],x['year'],x['week']))
        reports.append({'cutoff':b['cutoff'],'period':e['period'],'url':e['url'],'sha256':r['sha256'],'reused':b['reused'],
            'catalog_date':e['catalog_date'],'HTML_publication_date':pub,'URL_date':path_date(e['url']),
            'current_HTTP_last_modified':r.get('headers',{}).get('fields',{}).get('last-modified'),
            'header_text':header_text,'visible_text_file':filename,'pdf_links':item['pdf_links'],
            'next_catalog_item':following,'first_vintage_qualified':False})
    first,last=[b['candidates'][0]['period'] for b in boundaries]
    study=[]
    for e in entries:
        if not first<=e['period']<=last:continue
        item=html.get(e['url']);pdfs=item['pdf_links'] if item else []
        study.append({**e,'parent_HTML':item,'complete_originals':[complete[x['url']] for x in pdfs if x['url'] in complete],
            'parent_missing':item is None,'PDF_missing':not any(x['url'] in complete for x in pdfs),
            'public_clock_qualified':False,'daily_input_qualified':False})
    assert len(study)==265 and sum(not x['parent_missing'] for x in study)==5 and sum(not x['PDF_missing'] for x in study)==4
    write_json(OUT/'report-inventory.json',{'scope':'Catalog-boundary inventory, not selected daily inputs or a frozen economic lag specification.',
        'first':first,'last':last,'reports':study,'missing_parent_HTML':260,'missing_complete_PDF':261})
    inside=[x for x in mismatches if first<=x['period']<=last]
    lags=[(date.fromisoformat(x['catalog_date'])-date.fromisoformat(x['week_end'])).days for x in entries]
    result={'catalog_pages':page_checks,'entries':len(entries),'first_period':entries[0]['period'],'last_period':entries[-1]['period'],
        'duplicate_weeks':duplicate_weeks,'duplicate_urls':duplicate_urls,'missing_week_labels':gaps,'catalog_date_reversals':reversals,
        'catalog_date_to_week_end_lag_days':dict(Counter(lags)),'catalog_vs_path_differences':mismatches,
        'path_difference_count':len(mismatches),'study_path_difference_count':len(inside),
        'path_difference_days':dict(Counter(x['delta_days'] for x in mismatches)),
        'boundary_reports':reports,'study_report_count':len(study),'existing_parent_HTML':5,'missing_parent_HTML':260,
        'existing_complete_PDF':4,'missing_complete_PDF':261,'new_requests':read_json(OUT/'capture.json')['calls'],
        'new_body_bytes':read_json(OUT/'capture.json')['received_bytes'],'new_PDFs':0,
        'limits':['Contiguous weekly labels are not complete originals, publication history, daily fields or independent out-of-sample evidence.',
            'Directory/HTML date, path date, current server modification and PDF creation/imprint remain distinct.',
            'Mixed current captures and reused pages do not prove historical versions or first-public availability.',
            '2021W46 original conflict and every116/117/118 failed request and debit retained; no clinical-to-revenue inference.'],
        'source_ready_for_development':False,'candidate_designed':False,'new_market_calls':0,'new_accounts':0}
    write_json(OUT/'inventory-check.json',result);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps({k:result[k] for k in ['entries','path_difference_count','study_path_difference_count','study_report_count','existing_parent_HTML','missing_parent_HTML','existing_complete_PDF','missing_complete_PDF','new_body_bytes','catalog_date_reversals']},ensure_ascii=False))


if __name__=='__main__':inventory()
