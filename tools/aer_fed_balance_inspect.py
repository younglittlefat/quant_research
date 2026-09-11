"""Read source75 original bytes; no requests, strategy or inferred first vintage."""
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from aer_treasury_calendar_source import decode_html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-fed-balance-source-v1'


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables = []; self.stack = []; self.row = None; self.cell = None
        self.ignored = 0; self.sup = 0; self.text = []; self.spans = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in ['script', 'style']: self.ignored += 1
        if tag == 'sup': self.sup += 1
        if tag == 'span':
            is_super = bool(re.search(r'vertical-align\s*:\s*super', dict(attrs).get('style', ''), re.I))
            self.spans.append(is_super)
            if is_super: self.sup += 1
        if tag == 'table':
            self.tables.append({'attrs': dict(attrs), 'rows': []}); self.stack.append(len(self.tables) - 1)
        if tag == 'tr' and self.stack: self.row = []
        if tag in ['th', 'td'] and self.row is not None: self.cell = {'tag': tag, 'attrs': dict(attrs), 'text': ''}

    def handle_data(self, data):
        if not self.ignored:
            self.text.append(data)
            if self.cell is not None and not self.sup: self.cell['text'] += data

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ['script', 'style']: self.ignored = max(0, self.ignored - 1)
        if tag == 'sup': self.sup = max(0, self.sup - 1)
        if tag == 'span' and self.spans:
            if self.spans.pop(): self.sup = max(0, self.sup - 1)
        if tag in ['th', 'td'] and self.cell is not None:
            self.cell['text'] = re.sub(r'\s+', ' ', self.cell['text']).strip()
            self.row.append(self.cell); self.cell = None
        if tag == 'tr' and self.stack and self.row is not None:
            self.tables[self.stack[-1]]['rows'].append(self.row); self.row = None
        if tag == 'table' and self.stack: self.stack.pop()


def parse_report(body):
    page = Tables(); page.feed(body)
    text = re.sub(r'\s+', ' ', ' '.join(page.text))
    date = re.search(r'Release Date:\s*(?:\w+,\s*)?(\w+ \d{1,2}, \d{4})', text)
    assert date, 'Explicit release date missing'
    release = datetime.strptime(date.group(1), '%B %d, %Y').date().isoformat()
    required = {'Reserve Bank credit', 'Total factors supplying reserve funds',
        'Currency in circulation', 'Reverse repurchase agreements',
        'Foreign official and international accounts', 'Others', 'U.S. Treasury, General Account',
        'Total factors, other than reserve balances, absorbing reserve funds',
        'Reserve balances with Federal Reserve Banks'}
    factors = [t for t in page.tables if any(r and r[0]['text'] in ['Reserve Bank credit',
        'Reserve balances with Federal Reserve Banks'] and len(r) == 5 for r in t['rows'])]
    assert len(factors) == 2, f'Unexpected table1 split: {len(factors)}'
    rows = {}; headers = []
    for table in factors:
        for row in table['rows']:
            if not row: continue
            label = row[0]['text']
            if label in required:
                if label == 'Others' and not any(r and r[0]['text'] == 'Reverse repurchase agreements' for r in table['rows']): continue
                assert len(row) == 5 and label not in rows, label
                values = [int(re.sub(r'[\s,]', '', c['text'])) for c in row[1:]]
                rows[label] = {'cells': row, 'values_million_usd': values}
            elif len(row) != 5:
                headers.append([c['text'] for c in row])
    assert set(rows) == required, required - set(rows)
    errors = []
    for i, column in enumerate(['weekly_average', 'weekly_average_change', 'yearly_average_change', 'wednesday_stock']):
        v = lambda name: rows[name]['values_million_usd'][i]
        errors.append({'column': column,
            'supply_minus_absorption_minus_reserves': v('Total factors supplying reserve funds') - v('Total factors, other than reserve balances, absorbing reserve funds') - v('Reserve balances with Federal Reserve Banks'),
            'rrp_minus_foreign_minus_others': v('Reverse repurchase agreements') - v('Foreign official and international accounts') - v('Others')})
    assert all(abs(x[k]) <= 2 for x in errors for k in ['supply_minus_absorption_minus_reserves', 'rrp_minus_foreign_minus_others'])
    return {'explicit_release_date': release, 'headers': headers, 'rows': rows,
        'balance_residuals_million_usd': errors, 'table_count': len(page.tables),
        'immutable_first_vintage_certified': False}, page


def main():
    receipt = read_json(OUT / 'capture-receipt.json')
    assert receipt['complete'] and receipt['calls'] == 8 and not receipt['queue']
    results = []; notices = []; catalog = None
    for item in receipt['sources']:
        assert item['status'] == 'received'
        p = OUT / item['file']; assert file_hash(p) == item['sha256'] and p.stat().st_size == item['bytes']
        body, _ = decode_html(p.read_bytes(), item['content_type'])
        page = Tables(); page.feed(body)
        text = re.sub(r'[ \t]+', ' ', '\n'.join(page.text))
        target = OUT / 'decoded' / (p.stem + '.txt'); target.parent.mkdir(exist_ok=True); target.write_text(text, encoding='utf-8')
        if item['kind'] == 'dated_report':
            result, page = parse_report(body)
            result.update(url=item['url'], source_sha256=item['sha256'], raw_file=item['file'])
            assert result['explicit_release_date'].replace('-', '') in item['url']
            results.append(result)
        elif item['kind'] == 'catalog':
            match = re.search(r'\$\.getJSON\(\s*[\"\']([^\"\']+)[\"\']', body)
            assert match and match.group(1) == 'releaseDates.json'
            catalog = {'observed_inline_reference': match.group(1),
                'resolved_url': 'https://www.federalreserve.gov/releases/h41/releaseDates.json',
                'source_sha256': item['sha256'], 'downloaded': False,
                'reason': 'Source75 extractor selected src/href attributes; inline getJSON literal was not collected. This is extraction scope, not missing official catalog data.'}
        elif item['kind'] == 'announcements':
            parts = re.split(r'(?=\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{2}, \d{4}\b)', text)
            notices = [re.sub(r'\s+', ' ', x).strip() for x in parts if re.search(r'delay|now available|correct|misclassif', x, re.I)]
    check = {'source_receipt_sha256': file_hash(OUT / 'capture-receipt.json'), 'reports': results,
        'catalog': catalog, 'delay_correction_notices': notices, 'inspector_sha256': file_hash(__file__),
        'full_base_ready': False, 'candidate_designed': False, 'candidate_returns': None}
    write_json(OUT / 'inspection.json', check)
    shutil.copyfile(__file__, OUT / Path(__file__).name)
    print(json.dumps({'reports': [{k: x[k] for k in ['explicit_release_date', 'balance_residuals_million_usd']} for x in results],
        'catalog': catalog, 'delay_correction_notices': notices}, ensure_ascii=False))


if __name__ == '__main__': main()
