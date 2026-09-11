"""Read source72 raw publication text; retain errors and conditional clock limits."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import re
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from aer_gold_monthly_source import ROOT, OUT

LOCAL = timezone(timedelta(hours=8))
VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}


class Node:
    def __init__(self, tag='', attrs=()):
        self.tag = tag; self.attrs = dict(attrs); self.children = []

    def text(self):
        if self.tag in ['script', 'style', 'noscript']: return ''
        return re.sub(r'\s+', ' ', ' '.join(c if isinstance(c, str) else c.text() for c in self.children)).strip()


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True); self.root = Node(); self.stack = [self.root]; self.nodes = []; self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs); self.stack[-1].children.append(node); self.nodes.append(node)
        if tag not in VOID: self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                self.stack = self.stack[:i]; break

    def handle_data(self, data): self.stack[-1].children.append(data)

    def one(self, *, tag=None, cls=None, id=None):
        hits = [n for n in self.nodes if (tag is None or n.tag == tag) and
                (cls is None or cls in n.attrs.get('class', '').split()) and (id is None or id == n.attrs.get('id'))]
        assert hits, (tag, cls, id)
        return hits[0]

    def metas(self):
        return {(n.attrs.get('name') or n.attrs.get('property') or '').lower(): n.attrs.get('content', '')
                for n in self.nodes if n.tag == 'meta'}


def clock(text):
    value = str(text).strip()
    if re.fullmatch(r'\d{10}|\d{13}', value):
        return datetime.fromtimestamp(int(value)/(1000 if len(value)==13 else 1), timezone.utc).astimezone(LOCAL), 'epoch'
    match = re.search(r'(\d{4})[-年/](\d{1,2})[-月/](\d{1,2})(?:日)?(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?', value)
    assert match, value
    y, m, d = map(int, match.group(1, 2, 3)); h, minute, second = match.group(4, 5, 6)
    return datetime(y, m, d, int(h) if h else 23, int(minute) if minute else 59,
                    int(second) if second else (0 if h else 59), tzinfo=LOCAL), ('second' if second else 'minute' if h else 'date_only_end_of_day')


def article(source, raw):
    doc = Document(raw); meta = doc.metas(); host = urlsplit(source['url']).hostname
    title = next((n.text() for n in doc.nodes if n.tag == 'h1'), meta.get('og:title', meta.get('articletitle', '')))
    times = {}; publisher = ''; body = ''
    if host in ['www.cnfin.com', 'm.cnfin.com']:
        body = doc.one(cls='xhcj_detail_main' if host == 'www.cnfin.com' else 'detail_main').text()
        publisher = meta.get('source', '')
        if host == 'www.cnfin.com':
            visible = doc.one(cls='xhcj_detail_time').text(); times['visible'] = visible; publisher = visible.split('|')[0].strip()
        for key in ['publishtime', 'publishdate', 'og:release_date']:
            if meta.get(key): times[key] = meta[key]
        if not title: title = doc.one(tag='title').text()
    elif host == 'www.cs.com.cn':
        body = next(n.text() for n in doc.nodes if n.tag == 'section' and '黄金储备' in n.text())
        publisher = doc.one(cls='artc_info').text(); times['visible'] = doc.one(tag='time').text()
    elif host == 'fund.eastmoney.com':
        body = doc.one(id='ContentBody').text(); times['visible'] = doc.one(cls='time').text(); publisher = doc.one(cls='source').text()
    elif host == 'www.jiemian.com':
        body = doc.one(cls='article-content').text(); publisher = doc.one(cls='article-info').text()
        times['article_publish_epoch'] = next(n.attrs['data-article-publish-time'] for n in doc.nodes if 'data-article-publish-time' in n.attrs)
    elif host == 'm.mysteel.com':
        body = doc.one(id='article-content').text(); times['visible'] = doc.one(cls='source').text()
        publisher = next(n.text() for n in doc.nodes if n.tag == 'span' and '来源：' in n.text())
    elif host == 'finance.sina.com.cn':
        body = doc.one(id='artibody').text(); publisher = doc.one(cls='date-source').text(); times['visible'] = publisher
        for key in ['weibo: article:create_at', 'weibo: article:update_at', 'article:published_time']:
            if meta.get(key): times[key] = meta[key]
    elif host == 'www.cnr.cn':
        body = doc.one(cls='article-content').text(); publisher = doc.one(cls='source').text(); times['visible'] = publisher
        times['publishdate'] = meta['publishdate']
    else:
        raise ValueError('Uninspected source template: '+str(host))
    assert title and body and times and publisher, {'title':title,'body_length':len(body),'times':times,'publisher':publisher}
    parsed = {key: {'raw': value, 'at': clock(value)[0].isoformat(), 'precision': clock(value)[1]} for key,value in times.items()}
    dates = {v['at'][:10] for v in parsed.values()}
    precise = [v for v in parsed.values() if v['precision'] != 'date_only_end_of_day']
    conflicts = []
    if len(dates) != 1: conflicts.append('publication_dates_disagree')
    if precise:
        ats = [datetime.fromisoformat(v['at']) for v in precise]
        # A displayed minute is compatible with a timestamp during that minute.
        if max(ats)-min(ats) >= timedelta(minutes=1): conflicts.append('publication_or_revision_times_disagree')
        available = max(ats)
    else:
        available = max(datetime.fromisoformat(v['at']) for v in parsed.values())
    report = re.sub(r'\s+', '', title+'。'+body)
    # Do not cross a second month token: a news dateline is not the stock month.
    pattern = r'(?:(\d{4})年)?(?<!\d)(\d{1,2})月(?:末)?[^。；;！？月]{0,30}?黄金储备[^。；;！？月]{0,22}?(\d{3,5}(?:\.\d+)?)\s*(万盎司|万吨)'
    matches = []
    for m in re.finditer(pattern, report):
        month = int(m[2]); year = int(m[1]) if m[1] else available.year-(month > available.month)
        matches.append({'month':f'{year:04}-{month:02}', 'quantity':m[3], 'unit':m[4], 'text':m[0],
                        'year_basis':'explicit' if m[1] else 'report_month_relative_to_article_year'})
    # A stock total after "增加 ... 至" differs from the change itself. If the
    # period is in the preceding sentence, require it in the same HTML paragraph.
    for node in doc.nodes:
        if node.tag != 'p': continue
        block = re.sub(r'\s+', '', node.text())
        total = re.search(r'黄金储备规模环比增加\d+(?:\.\d+)?万盎司至(\d{3,5}(?:\.\d+)?)(万盎司|万吨)', block)
        if not total: continue
        period = re.search(r'截至(?:(\d{4})年)?(\d{1,2})月末', block[:total.start()])
        assert period, block
        month = int(period[2]); year = int(period[1]) if period[1] else available.year-(month > available.month)
        matches.append({'month':f'{year:04}-{month:02}', 'quantity':total[1], 'unit':total[2], 'text':block,
                        'year_basis':'explicit_same_paragraph' if period[1] else 'report_month_same_paragraph_relative_to_article_year'})
    gold_sentences = [s for s in re.split(r'[。！？]', report) if '黄金储备' in s and re.search(r'\d',s)]
    return {'title':title, 'publisher_as_printed':publisher, 'body':body, 'metadata':meta,
        'publication_fields':parsed, 'conditional_available_at':available.isoformat(), 'clock_conflicts':conflicts,
        'quantity_matches':matches, 'gold_sentences':gold_sentences}


def main():
    assert not (OUT / 'review.json').exists()
    store = CentralStore(); old = ROOT / 'artifacts/aer-gold-reserve-source-v1'
    manifest = read_json(store.resolve(file_hash(old / 'artifact_bundle.json')))
    entry = manifest['files']['monthly-stocks.json']; original = store.resolve(entry['sha256'])
    assert original.read_bytes() == (old / 'monthly-stocks.json').read_bytes()
    shutil.copyfile(original, OUT / 'official-monthly-stocks.json')
    official = {r['month']:r for r in read_json(original)}
    receipt = read_json(OUT / 'capture-receipt.json'); rows = []
    assert receipt['calls'] == len(receipt['sources']) == 67
    for source in receipt['sources']:
        row = {'source':source, 'status':'unavailable'}
        if source['status'] == 'received':
            path = OUT / source['file']; assert file_hash(path) == source['sha256']
            try:
                parsed = article(source, path.read_text(encoding=source['encoding'])); row['article'] = parsed
                textpath = OUT / 'decoded' / (path.stem+'.txt'); textpath.parent.mkdir(exist_ok=True)
                textpath.write_text(parsed['title']+'\n'+parsed['publisher_as_printed']+'\n'+parsed['body'],encoding='utf-8')
                values = [m for m in parsed['quantity_matches'] if m['month'] == source['expected_month']]
                row['expected_month_matches'] = values
                expected = official[source['expected_month']]['quantity_10000_oz']; row['official_quantity_10000_oz'] = expected
                row['value_and_unit_consistent'] = bool(values) and all(v['unit']=='万盎司' and Decimal(v['quantity'])==Decimal(expected) for v in values)
                row['status'] = ('conditional_record_verified' if row['value_and_unit_consistent'] and not parsed['clock_conflicts'] else 'blocked_qualification')
            except Exception as exc:
                row.update(status='inspection_error', error_type=type(exc).__name__, error=str(exc)[:800])
        rows.append(row)
    write_json(OUT / 'article-inspection.json', rows)
    summary = {'sources':len(rows),'received':sum(r['source']['status']=='received' for r in rows),
        'conditional_primary_months':sum(r['status']=='conditional_record_verified' and r['source']['role']=='monthly_primary' for r in rows),
        'nonverified':[{k:r.get(k) for k in ['source','status','error','expected_month_matches']} for r in rows if r['status']!='conditional_record_verified']}
    write_json(OUT / 'inspection-summary.json', summary)
    print(json.dumps({'sources':summary['sources'],'received':summary['received'],'conditional_primary_months':summary['conditional_primary_months'],
        'nonverified':[(r['source']['expected_month'],r['source']['role'],r['status'],r.get('error'),r.get('expected_month_matches')) for r in rows if r['status']!='conditional_record_verified']},ensure_ascii=False))


def finalize():
    assert not (OUT / 'review.json').exists() and not (OUT / 'artifact_bundle.json').exists()
    rows = read_json(OUT / 'article-inspection.json'); independent = read_json(OUT / 'independent-dom-readback.json')
    assert independent['raw_pages'] == 64
    primary = [r for r in rows if r['source']['role']=='monthly_primary']
    missing = [r['source']['expected_month'] for r in primary if r['status']!='conditional_record_verified']
    assert missing == ['2025-01','2025-08'] and len(primary)==62
    records = []
    for row in primary:
        if row['status']!='conditional_record_verified': continue
        records.append({'month':row['source']['expected_month'], 'quantity_10000_oz':row['expected_month_matches'][0]['quantity'],
            'available_at':row['article']['conditional_available_at'], 'source_url':row['source']['url'],
            'source_sha256':row['source']['sha256'], 'source_file':row['source']['file'],
            'publisher_as_printed':row['article']['publisher_as_printed'], 'record_status':'conditional_retained_publication',
            'first_vintage_certified':False})
    write_json(OUT / 'monthly-records.json', records)
    assert len(records)==60
    failure = 'Two primary months have transport failures. The June2024 diagnostic prints 万吨 and is rejected; the Sina alternate has differing creation/update times and is rejected. No full daily replay or first-vintage/deployment certification.'
    review = {'status':'blocked_qualification', 'source_ready_for_development':False, 'candidate_designed':False,
        'candidate_returns':None, 'requests':67, 'received_pages':64, 'conditional_primary_months':60,
        'required_months':62, 'missing_primary_months':missing, 'complete_daily_prefix_replayed':False,
        'first_vintage_certified':False, 'deployment_allowed':False,
        'observed':'60 primary monthly retained reports match the original official gold quantities and have internally consistent publication clocks. Two primary pages and one optional alternate failed transport. The gold unit error is present in raw news HTML.',
        'explanation':'Distinct monthly reports provide concrete timing evidence that annual wrappers lacked, but the complete required input is not available. Missing January/August2025 cannot be filled as unchanged stocks.',
        'memory_application':'Preserve sources68-71, original historical gaps and all budgets. Current capture supports conditional retained-news records only, not official immutable first publication. No A205 economics or candidate returns were inspected.',
        'failure_boundary':failure,
        'inspection_revision':'The preliminary parser matched dateline months across later stock months in 12 pages and missed a stock total in a same-paragraph second sentence. Its complete output/code are retained. The final parser prevents crossing a second month token and reads an explicitly dated paragraph total; 13 additional primary records verified before finish. Independent lxml readback checked64 raw pages,67 field spans and234 publication fields.',
        'next_action':'After bounded same-ledger registration, capture only concrete routes for January/August2025; reuse all verified bytes, then test complete Base-prefix selection before designing A205.',
        'reopen_condition':'Specific original or independently dated replacement pages for the two transport gaps, with the same unit/time rules and full Base coverage.'}
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    write_json(OUT / 'review.json', review)
    print(json.dumps(review,ensure_ascii=False))


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--finalize',action='store_true');args=parser.parse_args()
    (finalize if args.finalize else main)()
