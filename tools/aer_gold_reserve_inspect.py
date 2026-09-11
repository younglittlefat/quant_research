"""Inspect frozen SAFE source68 HTML without portfolio calculations."""
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import json
import re
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash
from aer_treasury_calendar_source import decode_html
from aer_hkma_history_inspect import Tables

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-reserve-source-v1'


class Anchors(HTMLParser):
    """Keep visible anchor text separate from title metadata."""
    def __init__(self):
        super().__init__(); self.rows = []; self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.current = {'attrs': dict(attrs), 'text': ''}

    def handle_data(self, value):
        if self.current is not None: self.current['text'] += value

    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            self.rows.append(self.current); self.current = None


def inspect():
    assert not (OUT / 'artifact_bundle.json').exists()
    receipt = read_json(OUT / 'capture-receipt.json'); tables = []; monthly = []; links = []; clocks = []; checks = []
    for source in receipt['sources']:
        assert source['status'] == 'received' and file_hash(OUT / source['file']) == source['sha256']
        html = decode_html((OUT / source['file']).read_bytes(), source['content_type'])[0]
        p = Tables(); p.feed(html)
        if source['kind'] == 'annual_table':
            assert len(p.tables) == 1
            rows = p.tables[0]; year = source['year']
            assert rows[2][1:] == [f'{year}.{m:02d}' for m in range(1, 13)]
            assert len(rows[3]) == 24 and all('100million USD' in rows[3][2*i] and '100million SDR' in rows[3][2*i+1] for i in range(12))
            assert 'Gold' in rows[8][0] and all(len(rows[i]) == 25 for i in [5, 6, 7, 8, 9, 10, 11])
            tables.append({'year': year, 'source': source, 'rows': rows})
            for i, month in enumerate(rows[2][1:]):
                quantity = rows[9][2*i+1:2*i+3]; gold = rows[8][2*i+1:2*i+3]
                assert quantity[0] == quantity[1]
                if not quantity[0]:
                    assert all(rows[r][2*i+j] == '' for r in [5,6,7,8,9,10,11] for j in [1,2])
                    monthly.append({'month': month.replace('.', '-'), 'quantity_10000_oz': None, 'status': 'blank_future_month', 'source': source['file']})
                    continue
                q = re.fullmatch(r'(\d+(?:\.\d+)?)万盎司', quantity[0]); assert q, quantity
                m = {'month': month.replace('.', '-'), 'quantity_10000_oz': str(Decimal(q.group(1))),
                    'gold_100million_usd': str(Decimal(gold[0])), 'gold_100million_sdr': str(Decimal(gold[1])),
                    'source': source['file'], 'source_sha256': source['sha256'], 'status': 'reported_current_vintage',
                    'monthly_available_at': None, 'first_vintage_certified': False}
                monthly.append(m)
                for j, currency in [(1, 'USD'), (2, 'SDR')]:
                    parts = [Decimal(rows[r][2*i+j]) for r in [5,6,7,8,10]]
                    residual = Decimal(rows[11][2*i+j])-sum(parts)
                    checks.append({'month': m['month'], 'currency': currency, 'total_minus_five_components': str(residual),
                        'within_six_printed_values_rounding_bound_0_03': abs(residual) <= Decimal('.03')})
        if source['kind'] == 'wrapper':
            a = Anchors(); a.feed(html)
            for anchor in a.rows:
                child = urljoin(source['url'], anchor['attrs'].get('href', ''))
                if urlsplit(child).path.lower().endswith(('.xls', '.xlsx')):
                    combined = anchor['attrs'].get('title', '')+anchor['text']
                    links.append({'year': source['year'], 'url': child, 'parent': source['url'], 'parent_file': source['file'],
                        'parent_sha256': source['sha256'], 'visible_text': anchor['text'].strip(), 'title': anchor['attrs'].get('title'),
                        'old_combined_text': combined, 'old_rule_admitted': bool(re.fullmatch(r'(?:html|xlsx|xls){1,2}', re.sub(r'\s+', '', combined), re.I)),
                        'visible_attachment': anchor['text'].strip().lower() in ['xls', 'xlsx']})
            text = re.sub(r'\s+', ' ', ''.join(p.text))
            pub = re.search(r'发布日期[：:]\s*(\d{4}-\d{2}-\d{2})', text)
            assert pub
            clocks.append({'year': source['year'], 'wrapper_publication_date': pub.group(1),
                'url': source['url'], 'http_last_modified': source['http_last_modified'],
                'monthly_first_publication_proven': False, 'interpretation': 'Annual retained wrapper date, not the release date of every monthly observation.'})
    monthly.sort(key=lambda x:x['month'])
    assert len(monthly) == 72 and len({r['month'] for r in monthly}) == 72
    reported = [r for r in monthly if r['quantity_10000_oz'] is not None]
    visible = [r for r in links if r['visible_attachment']]
    assert len(visible) == 6 and {r['year'] for r in visible} == set(range(2021, 2027))
    assert not any(r['old_rule_admitted'] for r in links)
    write_json(OUT / 'html-readback.json', tables)
    write_json(OUT / 'monthly-stocks.json', monthly)
    write_json(OUT / 'total-reconciliation.json', checks)
    write_json(OUT / 'publication-review.json', clocks)
    write_json(OUT / 'attachment-discovery.json', {'anchors': links, 'unique_urls': sorted({r['url'] for r in links}),
        'visible_links': visible, 'capture_complete_means_only_generated_queue_exhausted': True,
        'parser_failure': 'Links prepends title to visible text; dotted title xlsx.xls/xlsx.xlsx makes the narrow text regex reject actual workbook anchors. Zero workbook requests does not prove unavailable workbooks.',
        'empty_anchor_boundary': 'Empty anchors retain older attachment URLs; their content and historical publication time are unverified.'})
    review = {'status': 'blocked_qualification', 'candidate_designed': False, 'candidate_returns': None,
        'observed': {'calls': receipt['calls'], 'received_bytes': receipt['received_bytes'], 'annual_tables': len(tables),
            'reported_months': len(reported), 'first_month': reported[0]['month'], 'last_month': reported[-1]['month'],
            'blank_months': [r['month'] for r in monthly if r['quantity_10000_oz'] is None],
            'quantity_units': '10000 ounces', 'duplicate_quantity_columns_equal': True,
            'total_checks': len(checks), 'total_residual_failures': [r for r in checks if not r['within_six_printed_values_rounding_bound_0_03']],
            'workbooks_requested': 0, 'visible_workbook_links': len(visible), 'all_workbook_anchor_count': len(links),
            'unique_workbook_urls': len({r['url'] for r in links}), 'monthly_publication_proven': 0},
        'explanation': 'Six retained annual HTML tables provide quantities and valuations, but workbook links were omitted by the capture parser and monthly availability/vintage is unproven.',
        'memory_application': 'I194-R09 real yields and I140 unlock contracts remain old definitions; gold quantity source inspection does not certify a new economic mechanism. Ten external historical document gaps remain.',
        'failure_boundary': 'Source68 generated queue completion is not attachment completeness. Ounce stock delta is not identified net buying; annual wrapper or URL path dates do not establish monthly public availability. No economic test or negative return result.',
        'reopen_condition': 'Freeze a bounded follow-up to the exact retained workbook URLs, reading visible anchors separately from titles and preserving empty-anchor vintage uncertainty.',
        'next_action': 'Repair the observed attachment selection in a new registered source plan; reconcile workbook months and seek actual monthly publication evidence before A205 design.'}
    write_json(OUT / 'review.json', review)
    for name in [Path(__file__).name, 'aer_hkma_history_inspect.py']: shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    print(json.dumps(review, ensure_ascii=False))


if __name__ == '__main__': inspect()
