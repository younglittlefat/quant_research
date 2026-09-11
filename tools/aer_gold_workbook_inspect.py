"""Reconcile source69 actual workbook periods and quantities with source68 HTML."""
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import json
import re
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-reserve-workbooks-v1'
OLD = ROOT / 'artifacts/aer-gold-reserve-source-v1'


def text(v): return re.sub(r'\s+', '', str(v))


def number(v):
    s = text(v)
    if s.startswith("'"): s = s[1:]
    assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?', s), repr(v)
    return Decimal(s)


def inspect():
    assert not (OUT / 'artifact_bundle.json').exists()
    decoded = read_json(OUT / 'workbook-readback.json'); receipt = read_json(OUT / 'capture-receipt.json')
    html = {r['month']: r for r in read_json(OLD / 'monthly-stocks.json') if r['quantity_10000_oz'] is not None}
    stocks = []; comparisons = []; summaries = []; totals = []; formula_notes = []; period_conflicts = []
    for book in decoded['books']:
        source = book['source']; assert file_hash(OUT / source['file']) == source['sha256']
        assert all(not s['cells'] for s in book['sheets'][1:]), 'Unexpected extra populated sheet'
        sheet = book['sheets'][0]; cells = {(c['row'], c['column']): c for c in sheet['cells']}
        values = {k: c['value'] for k,c in cells.items()}
        headers = [r for (r,c),v in values.items() if c == 1 and '项目' in str(v) and 'Item' in str(v)]
        quantity_rows = {r for (r,c),v in values.items() if '万盎司' in str(v)}
        assert len(headers) == len(quantity_rows) == 1
        header = headers[0]; qrow = quantity_rows.pop()
        labels = ['外汇储备', '基金组织储备头寸', '特别提款权', '黄金', '其他储备资产', '合计']
        metric_rows = []
        for index, label in enumerate(labels):
            pattern = r'^合计' if label == '合计' else rf'^{index+1}\.{label}'
            rows = [r for (r,c),v in values.items() if c == 1 and re.match(pattern, text(v))]
            assert len(rows) == 1, (source['file'], label, rows)
            metric_rows.append(rows[0])
        goldrow = metric_rows[3]
        months = []; this_stocks = []
        for i in range(12):
            c = 2+2*i; v = values[(header,c)]
            month = format(number(v), '.2f').replace('.', '-')
            assert month.endswith(f'-{i+1:02d}'), (source['file'], v, month)
            months.append(month)
            units_usd = ''.join(text(values.get((r,c), '')) for r in range(header+1, metric_rows[0]))
            units_sdr = ''.join(text(values.get((r,c+1), '')) for r in range(header+1, metric_rows[0]))
            assert '100millionUSD' in units_usd and '100millionSDR' in units_sdr
            quantity = [text(values.get((qrow,c+j), '')) for j in [0,1]]
            assert quantity[0] == quantity[1], (source['file'], month, quantity)
            if quantity[0] == '':
                assert all(text(values.get((r,c+j), '')) == '' for r in metric_rows for j in [0,1])
                continue
            match = re.fullmatch(r'(\d+(?:\.\d+)?)万盎司', quantity[0]); assert match
            record = {'source_file': source['file'], 'source_sha256': source['sha256'], 'sheet': sheet['name'], 'month': month,
                'quantity_10000_oz': str(number(match.group(1))),
                'gold_100million_usd': str(number(values[(goldrow,c)])), 'gold_100million_sdr': str(number(values[(goldrow,c+1)])),
                'quantity_cell': {'row': qrow, 'column': c, 'type': cells[(qrow,c)]['type'], 'raw_value': values[(qrow,c)]},
                'monthly_available_at': None, 'first_vintage_certified': False}
            assert cells[(qrow,c)]['type'] in ['s', 1], 'Quantity must be an explicit source string, not a cached formula result'
            this_stocks.append(record); stocks.append(record)
            if month in html:
                for field in ['quantity_10000_oz', 'gold_100million_usd', 'gold_100million_sdr']:
                    residual = number(record[field])-number(html[month][field])
                    comparisons.append({'file': source['file'], 'month': month, 'field': field,
                        'workbook_value': record[field], 'html_value': html[month][field], 'residual': str(residual),
                        'equal_at_decimal_tolerance_1e_8': abs(residual) <= Decimal('1e-8')})
            for j,currency in [(0,'USD'),(1,'SDR')]:
                residual = number(values[(metric_rows[-1],c+j)])-sum(number(values[(r,c+j)]) for r in metric_rows[:-1])
                totals.append({'file': source['file'], 'month': month, 'currency': currency, 'total_minus_components': str(residual),
                    'within_six_printed_values_rounding_bound_0_03': abs(residual) <= Decimal('.03000001')})
        year = int(months[0][:4]); assert len({m[:4] for m in months}) == 1
        for anchor in source['anchors']:
            if anchor['year'] != year:
                period_conflicts.append({'file': source['file'], 'actual_table_year': year, 'parent_wrapper_year': anchor['year'],
                    'parent': anchor['parent'], 'visible_attachment': anchor['visible_attachment'], 'action': 'Keep actual table year; do not relabel old empty-anchor attachment.'})
        summary = {'file': source['file'], 'url': source['url'], 'format': book['format'], 'actual_year': year,
            'reported_months': len(this_stocks), 'last_reported_month': this_stocks[-1]['month'],
            'visible_attachment': any(a['visible_attachment'] for a in source['anchors']),
            'wrapper_years': sorted({a['year'] for a in source['anchors']}), 'metadata': book['metadata'],
            'http_last_modified': source['http_last_modified'], 'public_availability_proven': False,
            'empty_sheets': [s['name'] for s in book['sheets'][1:]], 'sheet_hidden_rows': sheet['hidden_rows'], 'sheet_hidden_columns': sheet['hidden_columns']}
        summaries.append(summary); formula_notes.append({'file': source['file'], 'formula_projection': sheet['formula_projection'],
            'explicit_string_quantity_cells': 2*len(this_stocks), 'raw_workbook_preserved': True})
    versions = defaultdict(list)
    for r in stocks: versions[r['month']].append(r)
    version_checks = []
    for month, rows in sorted(versions.items()):
        for field in ['quantity_10000_oz','gold_100million_usd','gold_100million_sdr']:
            values = [number(r[field]) for r in rows]
            version_checks.append({'month': month, 'field': field, 'versions': len(rows), 'min': str(min(values)), 'max': str(max(values)),
                'all_equal_at_decimal_tolerance_1e_8': max(values)-min(values) <= Decimal('1e-8')})
    visible_files = {s['file'] for s in summaries if s['visible_attachment']}
    visible_rows = [r for r in stocks if r['source_file'] in visible_files]
    assert len(visible_files) == 6 and {r['month'] for r in visible_rows} == set(html)
    summary = {'books': len(summaries), 'formats': {fmt: sum(s['format']==fmt for s in summaries) for fmt in ['BIFF','OOXML']},
        'stock_observations_including_repeated_versions': len(stocks), 'distinct_stock_months': len(versions),
        'visible_workbooks': 6, 'visible_months': len(visible_rows), 'visible_months_match_html': True,
        'html_field_comparisons': len(comparisons), 'html_field_mismatches': [r for r in comparisons if not r['equal_at_decimal_tolerance_1e_8']],
        'version_field_checks': len(version_checks), 'version_field_mismatches': [r for r in version_checks if not r['all_equal_at_decimal_tolerance_1e_8']],
        'total_checks': len(totals), 'total_failures': [r for r in totals if not r['within_six_printed_values_rounding_bound_0_03']],
        'wrapper_period_conflicts': period_conflicts, 'monthly_publication_proven': 0,
        'literal_apostrophe_numeric_normalization': read_json(OUT / 'numeric-text-diagnostic.json')['cells'],
        'normalization_boundary': 'Two source2025 other-reserve numeric strings have one literal leading apostrophe. Raw strings preserved; interpreted decimal only for reconciliation. Gold quantity inputs are unchanged.'}
    for name, data in [('workbook-stocks.json', stocks), ('workbook-periods.json', summaries), ('workbook-html-comparison.json', comparisons),
        ('version-comparison.json', version_checks), ('workbook-total-reconciliation.json', totals), ('formula-boundary.json', formula_notes), ('source-inspection.json', summary)]:
        write_json(OUT / name, data)
    review = {'status': 'blocked_qualification', 'candidate_designed': False, 'candidate_returns': None,
        'observed': {'calls': receipt['calls'], 'received_bytes': receipt['received_bytes'], **summary},
        'explanation': 'All24exactattachments were read. Actual workbook periods, not wrapper years or filename dates, determine the observations. Six visible annual files cover all68HTMLmonths; full historical public availability and first-vintage status remain unproven.',
        'memory_application': 'Repair source68 actual title/text omission without changing its original result or spending. Stock quantities, price valuations and old macro/real-yield definitions remain distinct; no new economic claim.',
        'failure_boundary': 'Current downloadable old attachments and coincident values do not prove historical public visibility. Empty anchors include wrong-year leftovers. BIFF formulas are not independently recalculated; explicit ounce strings and raw originals are preserved. Source failure is not negative economic evidence.',
        'reopen_condition': 'Concrete dated primary publications or archived release records must establish monthly availability and identity over the needed Base span; original source68/69 values and failures remain frozen.',
        'next_action': 'Seek bounded primary-source evidence of monthly public availability; do not use URL or workbook metadata as the information clock, and do not design A205 yet.'}
    write_json(OUT / 'review.json', review)
    shutil.copyfile(__file__, OUT / Path(__file__).name)
    print(json.dumps({'inspection': summary, 'workbook_periods': [{k:s[k] for k in ['file','actual_year','reported_months','last_reported_month','visible_attachment']} for s in summaries]}, ensure_ascii=False))


if __name__ == '__main__': inspect()
