"""Read source69 workbooks with bundled Python; never rewrite input workbooks."""
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
import hashlib
import json
import sys

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-reserve-workbooks-v1'
WHEEL = OUT / 'decoder-dependency/xlrd-2.0.2-py2.py3-none-any.whl'
sys.path.insert(0, str(WHEEL))
import xlrd


def value(v):
    return v.isoformat() if isinstance(v, (datetime, date)) else v


def decode():
    assert not (OUT / 'artifact_bundle.json').exists() and not (OUT / 'workbook-readback.json').exists()
    receipt = json.loads((OUT / 'capture-receipt.json').read_text(encoding='utf-8'))
    books = []
    for source in receipt['sources']:
        assert source['status'] == 'received'
        path = OUT / source['file']; raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == source['sha256']
        entry = {'source': source, 'sheets': [], 'source_unchanged': True}
        if raw.startswith(b'PK'):
            entry['format'] = 'OOXML'
            book = openpyxl.load_workbook(BytesIO(raw), data_only=False, read_only=False)
            cached = openpyxl.load_workbook(BytesIO(raw), data_only=True, read_only=False)
            entry['metadata'] = {'created': value(book.properties.created), 'modified': value(book.properties.modified), 'is_publication_proof': False}
            for sheet in book:
                cells = []
                for row in sheet:
                    for cell in row:
                        if cell.value is not None:
                            cells.append({'row': cell.row, 'column': cell.column, 'coordinate': cell.coordinate, 'value': value(cell.value),
                                'type': cell.data_type, 'format': cell.number_format, 'cached_value': value(cached[sheet.title][cell.coordinate].value),
                                'comment': cell.comment.text if cell.comment else None})
                entry['sheets'].append({'name': sheet.title, 'rows': sheet.max_row, 'columns': sheet.max_column, 'cells': cells,
                    'merged_cells': [str(r) for r in sheet.merged_cells.ranges], 'state': sheet.sheet_state,
                    'hidden_rows': [i for i,r in sheet.row_dimensions.items() if r.hidden],
                    'hidden_columns': [i for i,c in sheet.column_dimensions.items() if c.hidden], 'formula_projection': 'Formula text and readable cached values retained.'})
            book.close(); cached.close()
        elif raw.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
            entry['format'] = 'BIFF'; book = xlrd.open_workbook(file_contents=raw, formatting_info=True)
            entry['metadata'] = {'biff_version': book.biff_version, 'date_mode': book.datemode,
                'publication_proven': False, 'document_create_modify_properties': 'Not projected by this BIFF decoder; raw document retained.'}
            for sheet in book.sheets():
                cells = []
                for r in range(sheet.nrows):
                    for c in range(sheet.ncols):
                        cell = sheet.cell(r, c)
                        if cell.ctype in [xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK]: continue
                        fmt = book.format_map[book.xf_list[cell.xf_index].format_key].format_str
                        v = xlrd.xldate_as_datetime(cell.value, book.datemode).isoformat() if cell.ctype == xlrd.XL_CELL_DATE else cell.value
                        note = sheet.cell_note_map.get((r,c))
                        cells.append({'row': r+1, 'column': c+1, 'value': v, 'type': cell.ctype, 'format': fmt,
                            'raw_value': cell.value, 'comment': note.text if note else None})
                entry['sheets'].append({'name': sheet.name, 'rows': sheet.nrows, 'columns': sheet.ncols, 'cells': cells,
                    'merged_cells_zero_based_exclusive': sheet.merged_cells, 'visibility': sheet.visibility,
                    'hidden_rows': [r+1 for r,v in sheet.rowinfo_map.items() if v.hidden],
                    'hidden_columns': [c+1 for c,v in sheet.colinfo_map.items() if v.hidden],
                    'formula_projection': 'xlrd returns cached formula results, not expression text; original BIFF bytes preserved. Do not claim independent formula recalculation.'})
            book.release_resources()
        else:
            raise ValueError(f'Unrecognized workbook signature: {source["file"]}')
        books.append(entry)
    result = {'python': sys.executable, 'openpyxl': openpyxl.__version__, 'xlrd': xlrd.__version__,
        'xlrd_wheel_sha256': hashlib.sha256(WHEEL.read_bytes()).hexdigest(), 'books': books,
        'read_only': True, 'no_workbook_export_or_modification': True}
    (OUT / 'workbook-readback.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    (OUT / Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    print(json.dumps({'books': len(books), 'formats': {fmt: sum(b['format']==fmt for b in books) for fmt in ['BIFF','OOXML']},
        'sheets': [{'file': b['source']['file'], 'sheets': [{'name': s['name'], 'rows': s['rows'], 'columns': s['columns']} for s in b['sheets']]} for b in books]}, ensure_ascii=False))


if __name__ == '__main__': decode()
