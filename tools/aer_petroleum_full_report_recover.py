"""Recover source98 text inspection using the observed exact Table1 heading."""
from pathlib import Path
import hashlib
import json
import logging
import re
import shutil

import pdfplumber
from pypdf import PdfReader
from aer_petroleum_inspect import stock_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-full-report-v1'


def save(name, data):
    (OUT/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    assert not (OUT/'recovered-inspection.json').exists()
    initial = json.loads((OUT/'inspection.json').read_text(encoding='utf-8'))
    assert all(r['status'] == 'inspection_failed' and r['error'] == '26' for r in initial['records'])
    assert hashlib.sha256((OUT/'aer_petroleum_full_report_read.py').read_bytes()).hexdigest() == initial['reader_sha256']
    diagnosis = json.loads((ROOT/'artifacts/aer-petroleum-input-v1/failed-source-inspection/diagnosis.json').read_text(encoding='utf-8'))
    receipt = json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8'))
    logger = logging.getLogger('pypdf'); logger.setLevel(logging.WARNING)
    handler = logging.FileHandler(OUT/'recovery-pdf-warnings.log', encoding='utf-8'); logger.addHandler(handler)
    folder = OUT/'complete-text'; folder.mkdir()
    results = []
    fields = ['crude_including_spr','crude_commercial','spr','gasoline_total','gasoline_reformulated',
        'gasoline_conventional','gasoline_blending','fuel_ethanol','jet_fuel','distillate_total',
        'distillate_low_sulfur','distillate_mid_sulfur','distillate_high_sulfur','residual_fuel',
        'propane_propylene','other_oils','unfinished_oils','stocks_including_spr','stocks_excluding_spr']
    cols = ['current','prior','week_change','week_percent','year_ago','year_change','year_percent']
    for i, source in enumerate(receipt['sources']):
        path = OUT/source['file']; assert hashlib.sha256(path.read_bytes()).hexdigest() == source['sha256']
        old = next(r for r in diagnosis['records'] if r['page_sha256'] == source['parent_sha256'])
        pdf = PdfReader(path); assert len(pdf.pages) <= 200
        tables = []; matches = []; dates = []; headers = []; nonempty = 0
        for n, page in enumerate(pdf.pages):
            text = page.extract_text(extraction_mode='layout'); plain = page.extract_text()
            (folder/f'{i}-{n+1:03}-layout.txt').write_text(text, encoding='utf-8')
            (folder/f'{i}-{n+1:03}.txt').write_text(plain, encoding='utf-8')
            lines = [' '.join(line.split()) for line in text.splitlines() if line.strip()]
            assert lines, ('No text on source page', i, n+1)
            nonempty += 1; headers.append({'page': n+1, 'first_line': lines[0]})
            for line in lines:
                if 'Release Date:' in line: dates.append({'page': n+1, 'line': line})
            relevant = [line for line in lines if re.search(
                r'errata|revis|correct|overstat|benchmark|December 15|June (14|24), 2026', line, re.I)]
            if relevant: matches.append({'pdf_page_one_based': n+1, 'lines': relevant})
            if not re.match(r'^Table 1\.\s+U\.S\. Petroleum Balance Sheet,', lines[0]): continue
            with pdfplumber.open(path) as other:
                second = other.pages[n].extract_text(x_tolerance=2, y_tolerance=3)
            first_rows = stock_rows(text); second_rows = stock_rows(second)
            assert [r['values'] for r in first_rows] == [r['values'] for r in second_rows]
            expected = [[float(old['original_values'][f][c]) for c in cols] for f in fields]
            differences = [{'field': f, 'column': c, 'source96_table1': expected[a][b], 'full_report': first_rows[a]['values'][b]}
                for a, f in enumerate(fields) for b, c in enumerate(cols) if expected[a][b] != first_rows[a]['values'][b]]
            tables.append({'pdf_page_one_based': n+1, 'heading': lines[0], 'cells': 133,
                'original_rows': first_rows, 'two_extractors_equal': True, 'differences_from_source96': differences})
        assert len(tables) == 1 and dates
        results.append({'source': source, 'status': 'read', 'page_count': len(pdf.pages),
            'nonempty_pages_read': nonempty, 'table1': tables[0], 'text_matches': matches,
            'release_date_lines': dates, 'page_headers': headers,
            'creation': pdf.metadata.creation_date.isoformat(), 'modification': pdf.metadata.modification_date.isoformat(),
            'original_files_unchanged': hashlib.sha256(path.read_bytes()).hexdigest() == source['sha256']})
        print(json.dumps({'document': i, 'pages': len(pdf.pages), 'table1_cells': 133,
            'differences': len(tables[0]['differences_from_source96']), 'release_date_lines': dates}), flush=True)
    handler.close(); logger.removeHandler(handler)
    save('recovered-inspection.json', {'records': results, 'total_pages_read': sum(r['page_count'] for r in results),
        'total_table1_cells': 399, 'initial_failure_retained': True,
        'initial_failure_cause': 'A generic stock-text selector also selected Table4, which has26rows. Exact Table1 heading on page6 fixes selection without changing values or tolerances.',
        'reader_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'new_network_requests': 0, 'source_ready_for_development': False, 'candidate_designed': False})
    shutil.copyfile(__file__, OUT/Path(__file__).name)


if __name__ == '__main__': main()
