"""Read source98 full PDF text; independently compare Table1 with source96."""
from pathlib import Path
import hashlib
import json
import re
import shutil

import pdfplumber
from pypdf import PdfReader
from aer_petroleum_inspect import stock_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-full-report-v1'


def save(name, value):
    path = OUT/name; path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    assert not (OUT/'inspection.json').exists()
    receipt = json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8'))
    source96 = json.loads((ROOT/'artifacts/aer-petroleum-input-v1/failed-source-inspection/diagnosis.json').read_text(encoding='utf-8'))
    assert receipt['complete'] and receipt['calls'] == 3
    results = []
    for i, source in enumerate(receipt['sources']):
        result = {'source': source}
        if source['status'] != 'received':
            result['status'] = 'unavailable'; results.append(result); continue
        path = OUT/source['file']; sha = hashlib.sha256(path.read_bytes()).hexdigest()
        assert sha == source['sha256']
        try:
            pdf = PdfReader(path); assert len(pdf.pages) <= 200
            metadata = pdf.metadata
            result.update(pages=len(pdf.pages), creation=None if metadata.creation_date is None else metadata.creation_date.isoformat(),
                modification=None if metadata.modification_date is None else metadata.modification_date.isoformat())
            texts = []; tables = []; matches = []
            old = source96['records'][i]; assert source['parent_sha256'] == old['page_sha256']
            for n, page in enumerate(pdf.pages):
                text = page.extract_text(extraction_mode='layout'); texts.append(text)
                target = OUT/'text'/f'{i}-{n+1:03}.txt'; target.parent.mkdir(exist_ok=True)
                target.write_text(text, encoding='utf-8')
                paragraphs = [line.strip() for line in text.splitlines() if re.search(
                    r'errata|revis|correct|overstat|December 15, 2023|June (14|24), 2026|December (18|28), 202[34]', line, re.I)]
                if paragraphs: matches.append({'pdf_page_one_based': n+1, 'lines': paragraphs})
                if 'Total Stocks (Excluding SPR)' not in text or 'Million Barrels' not in text: continue
                with pdfplumber.open(path) as other:
                    second = other.pages[n].extract_text(x_tolerance=2, y_tolerance=3)
                first_rows = stock_rows(text); second_rows = stock_rows(second)
                assert [r['values'] for r in first_rows] == [r['values'] for r in second_rows]
                # Use source96's explicit field/column schema, never JSON object order.
                fields = ['crude_including_spr','crude_commercial','spr','gasoline_total','gasoline_reformulated',
                    'gasoline_conventional','gasoline_blending','fuel_ethanol','jet_fuel','distillate_total',
                    'distillate_low_sulfur','distillate_mid_sulfur','distillate_high_sulfur','residual_fuel',
                    'propane_propylene','other_oils','unfinished_oils','stocks_including_spr','stocks_excluding_spr']
                cols = ['current','prior','week_change','week_percent','year_ago','year_change','year_percent']
                expected = [[float(old['original_values'][f][c]) for c in cols] for f in fields]
                differences = [{'field': f, 'column': c, 'table1_pdf': expected[a][b], 'full_report_pdf': first_rows[a]['values'][b]}
                    for a, f in enumerate(fields) for b, c in enumerate(cols) if expected[a][b] != first_rows[a]['values'][b]]
                tables.append({'pdf_page_one_based': n+1, 'two_extractors_equal': True, 'cells': 133,
                    'original_rows': first_rows, 'differences_from_source96': differences,
                    'source96_pdf_sha256': old['pdf_sha256']})
            result.update(status='read', table1_pages=tables, text_matches=matches,
                first_pages_text=texts[:3], source_files_unchanged=hashlib.sha256(path.read_bytes()).hexdigest() == sha)
            assert tables, 'No complete Table1 stock panel found'
        except Exception as exc: result.update(status='inspection_failed', error_type=type(exc).__name__, error=str(exc)[:1200])
        results.append(result)
        save('inspection.json', {'records': results, 'reader_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'complete': len(results) == 3, 'source_ready_for_development': False, 'candidate_designed': False})
        print(json.dumps({k: result.get(k) for k in ['status', 'pages', 'creation', 'modification', 'error_type', 'error']}, ensure_ascii=False), flush=True)
    shutil.copyfile(__file__, OUT/Path(__file__).name)


if __name__ == '__main__': main()
