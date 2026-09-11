"""Verify server-rendered index article bodies against their public detail pages."""
from pathlib import Path
import hashlib
import json
import re

from lxml import html

OUT = Path(__file__).resolve().parents[1]/'artifacts/aer-commodity-public-state-v1'


def tables(text):
    d = html.fromstring(text)
    return [[[c.text_content().strip() for c in row.xpath('./td|./th')]
             for row in t.xpath('.//tr')] for t in d.xpath('.//table')]


def main():
    requests = json.loads((OUT/'followup-list-requests.json').read_text(encoding='utf-8'))['requests']
    doc_path = OUT/'document-text.json'
    docs = json.loads(doc_path.read_text(encoding='utf-8'))
    lookup = {d['file']:d for d in docs}
    records = []; recovered = []; checks = []
    for req in requests:
        p = OUT/req['parent_file']; assert hashlib.sha256(p.read_bytes()).hexdigest() == req['parent_sha256']
        raw = p.read_text(encoding='utf-8')
        a = json.loads(re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', raw,re.S).group(1))
        article_id = int(req['url'].rsplit('/',1)[1])
        matches = [x for x in a if isinstance(x,dict) and 'detail' in x and 'id' in x and a[x['id']]==article_id]
        assert len(matches) == 1, req['url']
        record = {k:a[v] for k,v in matches[0].items() if isinstance(v,int) and 0<=v<len(a)}
        assert record['pubdate'] == req['listed_date'] and record['title'] == req['title']
        actual_tables = tables(record['detail'])
        records.append({'logical_file':req['file'], 'source_file':req['parent_file'],
                        'source_sha256':req['parent_sha256'], 'article':record})
        if req['file'] in lookup:
            same = actual_tables == lookup[req['file']]['tables']
            checks.append({'file':req['file'],'same_tables':same})
            assert same, req['file']
        else:
            docs.append({'file':req['file'], 'source_file':req['parent_file'],
                'sha256':req['parent_sha256'], 'url':req['parent_url'],
                'logical_detail_url':req['url'], 'embedded_article_id':article_id,
                'recovery':'Exact server-rendered article body already present in the captured listing; no new request.',
                'text':record['title']+'\n'+html.fromstring(record['detail']).text_content().strip(), 'tables':actual_tables})
            recovered.append(req['file'])
    result = {'embedded_articles':len(records), 'detail_table_crosschecks':len(checks),
              'all_checked_tables_equal':all(c['same_tables'] for c in checks), 'recovered_without_request':recovered,
              'network_failure_retained':'The failed detail94request remains unavailable in the HTTP receipt; its body is recovered from independent already-captured page bytes, not relabeled as a successful request.',
              'next_capture_learning':'Inspect server-rendered listing article bodies before downloading redundant detail pages. Verify identities and a bounded detail crosscheck first.'}
    for name,value in [('embedded-records.json',records),('embedded-audit.json',result),('document-text.json',docs)]:
        (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True))


if __name__ == '__main__':
    main()
