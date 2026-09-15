"""Independent source120 announcement identity/clock checks and attachment inventory."""
from collections import Counter
from datetime import date
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import json
import re
import shutil

from aer_influenza_announcements import ROOT, OUT, SOURCE119
from aer_treasury_calendar_source import ref
from quant_research.adapters.storage import read_json,write_json,file_hash


def clean(text):return unescape(re.sub(r'<[^>]*>','',text)).strip()


def inspect():
    records=read_json(OUT/'announcements.json')['records'];old=read_json(SOURCE119/'report-inventory.json')['reports'];capture=read_json(OUT/'capture.json')
    assert len(records)==265 and [r['period'] for r in records]==[e['period'] for e in old]
    known={}
    for e in old:
        if not e['complete_originals']:continue
        assert len(e['complete_originals'])==len(e['parent_HTML']['pdf_links'])==1
        original=e['complete_originals'][0];p=Path(original['source_root'])/original['file'];assert file_hash(p)==original['sha256']
        known[e['parent_HTML']['pdf_links'][0]['url']]=original
    assert len(known)==4
    checks=[];cutoff_issues=[];identity_issues=[];attachments=[];failed=[];clock_rows=[]
    for i,r in enumerate(records):
        if r['parse_status']!='parsed':
            failed.append({k:r['source'].get(k) for k in ['period','url','ordinal','status','returncode','http_status','curl_error','bytes','seconds']})
            attachments.append({'period':r['period'],'notice_url':r['source']['url'],'notice_status':r['parse_status'],'PDF_URL':None,'complete_original':None});continue
        p=Path(r['source_root'])/r['source']['file'];raw=p.read_text(encoding='utf-8-sig');assert file_hash(p)==r['source']['sha256'];parsed=r['parsed']
        titles=[clean(x) for x in re.findall(r'<h3\b[^>]*>(.*?)</h3>',raw,re.S|re.I)]
        headers=[clean(x) for x in re.findall(r'<h5\b[^>]*>(.*?)</h5>',raw,re.S|re.I)]
        assert titles==[x['text'] for x in parsed['title_records']] and headers==parsed['publication_header']
        pub=re.findall(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})','\n'.join(headers));assert pub==parsed['publication_dates']==[r['catalog_date']]
        extracted=[]
        for href,label in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>',raw,re.S|re.I):
            target=urljoin(r['source']['url'],href)
            if urlsplit(target).path.lower().endswith('.pdf'):extracted.append((target,clean(label)))
        assert extracted==[(x['url'],x['text'].strip()) for x in parsed['PDF_links']+parsed['rejected_PDF_links']]
        assert len(extracted)==1 and parsed['title_matches_catalog'] and parsed['unique_publication_date'] and parsed['unique_PDF_URL'] and not parsed['rejected_PDF_links']
        pdf=parsed['PDF_links'][0];expected_issue=653+i
        if pdf['anchor_periods']!=[r['period']] or pdf['issue_numbers']!=[expected_issue]:identity_issues.append({'period':r['period'],'PDF':pdf,'expected_issue':expected_issue})
        # Reconstruct visible heading without the frozen HTMLParser; preserve original spelling.
        plain=clean(re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>','',raw,flags=re.S|re.I))
        overview=[date(int(y),int(m),int(d)).isoformat() for y,m,d in re.findall(r'截至\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日',plain)]
        weekend=date.fromisocalendar(int(r['period'][:4]),int(r['period'][-2:]),7).isoformat()
        if not overview or overview[0]!=weekend:
            cutoff_issues.append({'period':r['period'],'notice_url':r['source']['url'],'notice_sha256':r['source']['sha256'],
                'catalog_HTML_date':pub[0],'expected_ISO_week_end_label':weekend,'overview_cutoff_dates':overview,
                'visible_text_excerpt':(OUT/r['visible_text_file']).read_text(encoding='utf-8')[:1500],'original_PDF_link':pdf,
                'resolution':'unresolved original source discrepancy; do not correct source or infer daily availability'})
        m=re.search(r'/P0(\d{4})(\d{2})(\d{2})',pdf['url']);encoded='-'.join(m.groups()) if m else None
        clock_rows.append({'period':r['period'],'notice_url':r['source']['url'],'catalog_date':r['catalog_date'],'HTML_date':pub[0],
            'notice_URL_date':parsed['URL_date'],'PDF_URL_date_token':encoded,'PDF_url':pdf['url'],
            'PDF_token_minus_HTML_days':(date.fromisoformat(encoded)-date.fromisoformat(pub[0])).days if encoded else None,
            'current_HTTP_last_modified':r['source'].get('headers',{}).get('fields',{}).get('last-modified'),
            'history_first_available':None,'source_clock_qualified':False})
        attachments.append({'period':r['period'],'notice_url':r['source']['url'],'notice_status':'received','notice_sha256':r['source']['sha256'],
            'notice_source_root':r['source_root'],'notice_file':r['source']['file'],'PDF_URL':pdf['url'],'PDF_anchor':pdf['text'],
            'expected_issue':expected_issue,'complete_original':known.get(pdf['url']),'public_clock_qualified':False})
        checks.append({'period':r['period'],'notice_sha256':r['source']['sha256'],'h3_h5_PDF_anchor_independently_equal':True,
            'expected_issue':expected_issue,'actual_issue':pdf['issue_numbers'],'publication_equals_catalog':True,
            'overview_cutoff_dates':overview,'expected_ISO_week_end_label':weekend,'HTML_table_count':parsed['HTML_table_count']})
    assert len(checks)==263 and len(failed)==2 and not identity_issues and len(cutoff_issues)==2
    assert {x['period'] for x in cutoff_issues}=={'2021-W27','2025-W21'}
    assert len({x['PDF_URL'] for x in attachments if x['PDF_URL']})==263
    assert sum(x['complete_original'] is not None for x in attachments)==4
    missing=[x for x in attachments if x['complete_original'] is None];assert len(missing)==261
    observed_missing=[x for x in missing if x['PDF_URL']];assert len(observed_missing)==259
    write_json(OUT/'attachment-inventory.json',{'records':attachments,'complete_originals':4,'missing_complete_originals':261,
        'observed_missing_PDF_links':259,'missing_notice_and_attachment_URLs':2,'no_PDF_request_in_source120':True})
    for r in failed:
        d=OUT/'raw'/f"{r['ordinal']:03}";metrics=read_json(d/'curl-stdout.json')
        assert r['returncode']==56 and r['http_status']==0 and metrics['size_download']==0 and not (d/'response.body').exists()
        assert (d/'headers.txt').read_bytes()==b'' and 'missing close_notify' in (d/'curl-stderr.txt').read_text(encoding='utf-8')
    special={'2022-W38','2022-W39','2022-W40','2022-W41','2022-W42','2022-W52','2023-W01','2024-W37','2024-W38','2026-W28'}
    result={'independent_header_attachment_checks':checks,'read_HTML':263,'new_successful_HTML':258,'reused_HTML':5,
        'failed_requests':failed,'new_calls':capture['calls'],'new_body_bytes':capture['received_bytes'],
        'identity_or_issue_mismatches':identity_issues,'overview_cutoff_discrepancies':cutoff_issues,
        'clock_rows':clock_rows,'special_prior_date_cases':[x for x in clock_rows if x['period'] in special],
        'catalog_HTML_date_mismatches':0,'notice_path_date_differences':sum(x['notice_URL_date']!=x['HTML_date'] for x in clock_rows),
        'PDF_date_token_differences':sum(x['PDF_URL_date_token']!=x['HTML_date'] for x in clock_rows),
        'PDF_date_token_counts':dict(Counter(x['PDF_URL_date_token'] for x in clock_rows)),
        'PDF_token_more_than_30_days_later':sum(x['PDF_token_minus_HTML_days'] is not None and x['PDF_token_minus_HTML_days']>30 for x in clock_rows),
        'HTML_table_counts':dict(Counter(x['HTML_table_count'] for x in checks)),
        'actual_PDF_links':263,'complete_originals':4,'missing_complete_originals':261,'observed_missing_PDF_links':259,
        'first_vintage_qualified':False,'source_ready_for_development':False,'candidate_designed':False,'new_PDFs':0,'new_accounts':0,
        'limits':['HTML title/issue/overview checks do not establish PDF content or full scientific field qualification.',
            'Body text extracted and retained; this check is not a manual validation of every clinical claim or rate.',
            'Date tokens and current HTTP timestamps are not historical first-public timestamps; oldW46 conflict unchanged.',
            'Two current notice transport failures are not proof of missing reports. Both attempts and raw errors retained.']}
    write_json(OUT/'content-review.json',result);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps({k:result[k] for k in ['read_HTML','new_successful_HTML','catalog_HTML_date_mismatches','notice_path_date_differences','PDF_date_token_differences','actual_PDF_links','observed_missing_PDF_links']},ensure_ascii=False))
    print(json.dumps(result['special_prior_date_cases'],ensure_ascii=False))


if __name__=='__main__':inspect()
