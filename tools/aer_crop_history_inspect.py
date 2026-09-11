"""Inspect source82 retained bytes without granting daily-input qualification."""
from collections import Counter, defaultdict
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import json
import re
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-crop-history-source-v1'


class CatalogRows(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows = []; self.row = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr': self.row = {'links': [], 'times': [], 'text': []}
        if self.row is None: return
        if tag == 'a' and attrs.get('href'): self.row['links'].append(attrs['href'])
        if tag == 'time' and attrs.get('datetime'): self.row['times'].append(attrs['datetime'])

    def handle_data(self, value):
        if self.row is not None and value.strip(): self.row['text'].append(value.strip())

    def handle_endtag(self, tag):
        if tag == 'tr' and self.row is not None:
            if self.row['links']: self.rows.append(self.row)
            self.row = None


def soybean_tables(text):
    headings = list(re.finditer(r'^.* - Selected States[^\n]*$', text, re.M))
    result = []
    for number, heading in enumerate(headings):
        if not heading[0].startswith(('Soybean ', 'Soybeans ')): continue
        end = headings[number+1].start() if number+1 < len(headings) else len(text)
        body = text[heading.start():end].strip(); label = heading[0].strip()
        condition = label.startswith('Soybean Condition'); columns = 5 if condition else 4
        selected = re.search(r'\[These (\d+) States (?:planted|harvested) (\d+)% of the (\d{4}) soybean acreage\]', body)
        assert selected, label
        assert 'percent' in body
        count = int(selected[1]); rows = []
        for line in body.splitlines():
            match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9 ]*?)\s*\.+\s*:\s*(.*?)\s*', line)
            if not match: continue
            tokens = match[2].split()
            assert len(tokens) == columns and all(re.fullmatch(r'\d+|\(NA\)|-', x) for x in tokens), (label, line)
            if '-' in tokens: assert 'Represents zero.' in body
            if '(NA)' in tokens: assert '(NA) Not available.' in body
            values = [None if x == '(NA)' else 0 if x == '-' else int(x) for x in tokens]
            assert all(v is None or 0 <= v <= 100 for v in values)
            if condition and None not in values: assert sum(values) == 100, (label, match[1], values)
            rows.append({'label': match[1].strip(), 'tokens': tokens, 'values': values})
        assert len(rows) == count+(3 if condition else 1), (label, len(rows), count)
        assert rows[count]['label'] == f'{count} States'
        assert len({r['label'] for r in rows}) == len(rows)
        reference = None
        if condition:
            assert rows[count+1]['label'] == 'Previous week' and rows[count+2]['label'] == 'Previous year'
            reference = datetime.strptime(label.split('Week Ending ', 1)[1], '%B %d, %Y').date().isoformat()
        result.append({'heading': label, 'condition': condition, 'columns': columns,
            'selected_states': count, 'coverage_percent': int(selected[2]), 'coverage_acreage_year': int(selected[3]),
            'condition_reference_sunday': reference, 'unit': 'percent', 'rows': rows, 'original_section': body})
    return result


def main():
    receipt = read_json(OUT/'capture-receipt.json')
    assert receipt['complete'] and not receipt['queue'], 'Capture queue has not completed'
    sources = receipt['sources']; by_url = {s['url']: s for s in sources}
    assert len(sources) == len(by_url)
    assert receipt['calls'] == sum(s['request_performed'] for s in sources)
    errors = []; texts = {}
    for source in sources:
        if source['status'] != 'received':
            errors.append({'type': 'source_unavailable', 'source': source}); continue
        path = OUT/source['file']
        assert file_hash(path) == source['sha256'] and path.stat().st_size == source['bytes']
        texts[source['url']] = path.read_bytes().decode(source['encoding'])
    catalog = []; rejected_links = []; eligible_rows = []
    for source in sources:
        if source['kind'] != 'month_catalog' or source['status'] != 'received': continue
        parser = CatalogRows(); parser.feed(texts[source['url']]); rows = []
        for raw_row in parser.rows:
            links = [urljoin(source['final_url'], href) for href in raw_row['links']]
            releases = sorted({u for u in links if '/publication/crop-progress/' in u})
            if not releases: continue
            row = {**raw_row, 'release_urls': releases,
                'text_urls': sorted({u for u in links if '/sites/default/release-files/' in u and u.lower().endswith('.txt')})}
            dates = sorted({t[:10] for t in raw_row['times']})
            assert len(dates) == 1 and dates[0][:7] == source['month']
            row['declared_date'] = dates[0]
            row['within_capture_dates'] = '2021-01-01' <= dates[0] <= '2026-07-16'
            rows.append(row)
            if row['within_capture_dates']:
                eligible_rows.append(row)
                for url in releases:
                    if url not in by_url: rejected_links.append({'date': dates[0], 'url': url, 'catalog': source['url']})
        assert rows, source['url']
        catalog.append({'url': source['url'], 'month': source['month'], 'raw_sha256': source['sha256'], 'rows': rows})
    if rejected_links: errors.append({'type': 'uncaptured_catalog_release_links', 'links': rejected_links})
    assert len({c['month'] for c in catalog}) == 43
    report_pages = []; reports = []; comparisons = []
    for source in sources:
        if source['kind'] != 'release_page' or source['status'] != 'received': continue
        text = texts[source['url']]
        times = re.findall(r'<time\b[^>]*datetime="([^"]+)"', text)
        unique_dates = sorted({t[:10] for t in times})
        assert unique_dates == [source['declared_path_date']], (source['url'], times)
        links = sorted({r['url'] for r in source['eligible_follow_references'] if r['kind'] == 'report_text'})
        expected = sorted({u for row in eligible_rows if source['url'] in row['release_urls'] for u in row['text_urls']})
        if links != expected: errors.append({'type': 'catalog_vs_page_txt_links', 'url': source['url'], 'catalog': expected, 'page': links})
        if not links: errors.append({'type': 'release_without_txt', 'url': source['url']})
        report_pages.append({'url': source['url'], 'date': source['declared_path_date'], 'raw_sha256': source['sha256'],
            'time_metadata': times, 'text_urls': links, 'catalog_text_urls': expected})
    for source in sources:
        if source['kind'] != 'report_text' or source['status'] != 'received': continue
        text = texts[source['url']]
        try:
            match = re.search(r'^Released ([A-Za-z]+ \d+, \d{4}),', text, re.M)
            declared = datetime.strptime(match[1], '%B %d, %Y').date().isoformat()
            assert declared == source['declared_path_date'], (declared, source['declared_path_date'])
            tables = soybean_tables(text)
            for table in tables:
                if table['condition_reference_sunday']:
                    reference = datetime.fromisoformat(table['condition_reference_sunday']).date()
                    assert reference.weekday() == 6 and reference < datetime.fromisoformat(declared).date()
            revisions = re.findall(r'.{0,70}(?:Revised|Correction|Corrected|revision).{0,200}', text, re.I)
            reports.append({'url': source['url'], 'raw_sha256': source['sha256'], 'declared_release_date': declared,
                'soybean_tables': tables, 'soybean_table_absent': not tables,
                'revision_mentions': revisions, 'next_week_revision_policy_present': 'subject to revision the following week' in text,
                'explicit_unavailable_cells': sum(v is None for t in tables for row in t['rows'] for v in row['values'])})
        except Exception as exc:
            errors.append({'type': 'report_parse', 'url': source['url'], 'raw_sha256': source['sha256'],
                'error_type': type(exc).__name__, 'error': str(exc)[:500]})
    reports.sort(key=lambda r: (r['declared_release_date'], r['url']))
    by_date = defaultdict(list)
    for report in reports: by_date[report['declared_release_date']].append(report)
    # Published previous-week aggregate is a separate vintage. Differences are retained, never overwritten.
    conditions = []
    for day, versions in sorted(by_date.items()):
        if len(versions) != 1: continue
        tables = [t for t in versions[0]['soybean_tables'] if t['condition']]
        if len(tables) == 1: conditions.append((versions[0], tables[0]))
    for (old_report, old), (new_report, new) in zip(conditions, conditions[1:]):
        previous = datetime.fromisoformat(old['condition_reference_sunday']).date()
        current = datetime.fromisoformat(new['condition_reference_sunday']).date()
        if (current-previous).days != 7: continue
        old_values = old['rows'][old['selected_states']]['values']
        new_previous = new['rows'][new['selected_states']+1]['values']
        comparisons.append({'earlier_release': old_report['declared_release_date'], 'later_release': new_report['declared_release_date'],
            'earlier_raw_sha256': old_report['raw_sha256'], 'later_raw_sha256': new_report['raw_sha256'],
            'earlier_published_aggregate': old_values, 'later_previous_week_aggregate': new_previous,
            'equal': old_values == new_previous})
    dates = sorted({r['date'] for r in report_pages})
    gaps = [{'previous_release': a, 'next_release': b, 'days': (datetime.fromisoformat(b)-datetime.fromisoformat(a)).days}
        for a, b in zip(dates, dates[1:]) if (datetime.fromisoformat(b)-datetime.fromisoformat(a)).days > 8]
    cancellation_dates = read_json(ROOT/'artifacts/aer-crop-source-inspection-v1/inspection.json')['cancelled_release_dates']
    assert not set(cancellation_dates) & set(dates)
    summary = {'source_counts': dict(Counter(s['kind'] for s in sources)), 'new_requests': receipt['calls'],
        'reused_source81_objects': sum(not s['request_performed'] for s in sources), 'received_new_bytes': receipt['received_bytes'],
        'catalog_months': len({c['month'] for c in catalog}), 'catalog_release_rows_in_capture_dates': len(eligible_rows),
        'distinct_report_dates': len(dates), 'date_first': dates[0], 'date_last': dates[-1],
        'reports_parsed': len(reports), 'multiple_txt_version_dates': {d: len(v) for d, v in by_date.items() if len(v) > 1},
        'all_soybean_cells_read': sum(t['columns']*len(t['rows']) for r in reports for t in r['soybean_tables']),
        'condition_reports': len(conditions), 'condition_cells_read': sum(t['columns']*len(t['rows']) for _, t in conditions),
        'explicit_unavailable_soybean_cells': sum(r['explicit_unavailable_cells'] for r in reports),
        'soybean_table_absent_reports': [r['declared_release_date'] for r in reports if r['soybean_table_absent']],
        'table_counts': dict(Counter(t['heading'].split(': Week Ending')[0] for r in reports for t in r['soybean_tables'])),
        'page_clock_counts': dict(Counter(t[10:] for p in report_pages for t in p['time_metadata'])),
        'adjacent_condition_vintage_comparisons': len(comparisons), 'adjacent_condition_vintage_differences': sum(not c['equal'] for c in comparisons),
        'gaps_longer_than_eight_days': gaps, 'explicit_cancelled_dates_absent': cancellation_dates,
        'errors': errors, 'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None}
    write_json(OUT/'catalog-inspection.json', {'catalog': catalog, 'release_pages': report_pages, 'summary': summary})
    write_json(OUT/'parsed-reports.json', {'reports': reports})
    write_json(OUT/'adjacent-condition-vintages.json', {'comparisons': comparisons})
    shutil.copyfile(__file__, OUT/Path(__file__).name)
    review = {'status': 'blocked_qualification' if errors else 'inconclusive',
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'observed': summary,
        'explanation': 'Observed monthly catalogs and retained TXT reports have been inspected, with every raw value, unavailable cell and version boundary preserved. Directory presence and noon-UTC metadata do not certify original release clocks or the complete daily known-input contract.',
        'memory_application': read_json(OUT/'plan.json')['memory_application'],
        'failure_boundary': 'Full source qualification remains unproven until every catalog/file conflict, actual timing and revision boundary, seasonal omission/cancellation, and real-Base daily input is explicitly validated. A207 has not been designed; no candidate accounts or returns exist.',
        'reopen_condition': 'Use the actual captured catalog/TXT/API bytes to resolve reported gaps and date/version limits under a new bounded source plan, then validate all necessary real daily inputs before economic design.',
        'next_action': 'Preserve source81/82, first inspect all reported coverage/parse/version differences, and only then preregister full daily-source validation on the same ledger. Do not fill missing crop fields with zero, assign noon UTC as actual release, or waive older research failures.'}
    write_json(OUT/'review.json', review)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
