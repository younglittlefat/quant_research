"""Source104: two PDF decoders, retained current flows and versioned semantics."""
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import hashlib
import json
import logging
import re

import pdfplumber
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-flow-input-v1'
# Order is physical order, because the new original repeats printed row33.
OLD = [
    ('crude_production', 'Domestic Production'), ('crude_alaska', 'Alaska'), ('crude_lower48', 'Lower 48'),
    ('crude_net_imports', 'Net Imports (Including SPR)'), ('crude_imports', 'Imports'),
    ('crude_commercial_imports', 'Commercial Crude Oil'), ('crude_spr_imports', 'Imports by SPR'),
    ('crude_spr_imports_by_others', 'Imports into SPR by Others'), ('crude_exports', 'Exports'),
    ('crude_stock_change', 'Stock Change (+/build; -/draw)'), ('crude_commercial_stock_change', 'Commercial Stock Change'),
    ('crude_spr_stock_change', 'SPR Stock Change'), ('crude_adjustment', 'Adjustment'),
    ('crude_refinery_inputs', 'Crude Oil Input to Refineries'), ('other_production', 'Production'),
    ('other_ngl_production', 'Natural Gas Plant Liquids'), ('other_renewables', 'Renewable Fuels/Oxygenate Plant'),
    ('other_ethanol', 'Fuel Ethanol'), ('other_renewables_other', 'Other'), ('other_refinery_gain', 'Refinery Processing Gain'),
    ('other_net_imports', 'Net Imports'), ('other_imports', 'Imports'), ('other_exports', 'Exports'),
    ('other_stock_change', 'Stock Change (+/build; -/draw)'), ('other_adjustment', 'Adjustment'),
    ('supplied_total', 'Total'), ('supplied_gasoline', 'Finished Motor Gasoline'), ('supplied_jet', 'Kerosene-Type Jet Fuel'),
    ('supplied_distillate', 'Distillate Fuel Oil'), ('supplied_residual', 'Residual Fuel Oil'),
    ('supplied_propane', 'Propane/Propylene'), ('supplied_other', 'Other Oils'), ('total_net_imports', 'Total')]
EXTRA = [('crude_transfers', 'Transfers to Crude Oil Supply'), ('crude_alaska_ngl_transfers', 'Alaskan NGL production'),
    ('crude_other_transfers', 'Natural Gasoline, Condensate, and Unfinished Oils'),
    ('other_transfers_to_crude', 'Transfers to Crude Oil Supply')]
NEW = OLD[:3]+EXTRA[:3]+OLD[3:25]+EXTRA[3:]+OLD[25:]
FIELDS = [f for f, _ in OLD]+[f for f, _ in EXTRA]
NUMBER = r'-?(?:\d{1,3}(?:,\d{3})+|\d+)'


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def parse(path, identity):
    pdf = PdfReader(path); assert len(pdf.pages) == 1
    plain = pdf.pages[0].extract_text()
    assert 'Thousand Barrels per Day' in plain and 'Petroleum Supply' in plain
    block = plain[plain.index('Crude Oil Supply'):plain.index('= Not Applicable')]
    parts = re.split(r'(?m)^\((\d+)\)\s*', block)[1:]
    assert len(parts) in [66, 74], ('row_count', len(parts)//2)
    schema = NEW if len(parts) == 74 else OLD
    expected_numbers = list(range(1, 37))+[33] if schema is NEW else list(range(1, 34))
    assert [int(parts[i]) for i in range(0, len(parts), 2)] == expected_numbers
    assert (schema is NEW) == (identity['release_date'] >= '2023-11-15')
    by_text = {}; texts = []
    for (field, label), raw in zip(schema, parts[1::2]):
        line = ' '.join(raw.split()); assert line.startswith(label), (field, line)
        suffix = line[len(label):]
        # Footnote digits attach to the label; the first column starts after
        # whitespace/dot leaders. All-zero concatenation in pypdf is still zero;
        # every selected value must also equal a separate geometric PDF decode.
        suffix = re.sub(r'^\d{1,2}(?:,\d{1,2})?', '', suffix)
        suffix = re.sub(r'^[\s.]+', '', suffix)
        match = re.match(NUMBER+r'(?=\s|$)', suffix); assert match, (field, suffix)
        by_text[field] = int(match[0].replace(',', '')); texts.append({'field': field, 'text': line})
    with pdfplumber.open(path) as doc:
        page = doc.pages[0]; assert page.width == 612 and page.height == 792
        words = page.extract_words(x_tolerance=1, y_tolerance=2)
        anchors = sorted([w for w in words if w['x0'] < 40 and re.fullmatch(r'\(\d+\)', w['text'])], key=lambda w: w['top'])
        assert len(anchors) == len(schema)
        assert [int(w['text'][1:-1]) for w in anchors] == expected_numbers
        geometry = []; by_geometry = {}
        for i, (anchor, (field, label)) in enumerate(zip(anchors, schema)):
            bottom = anchors[i+1]['top']-0.2 if i+1 < len(anchors) else anchor['bottom']+0.5
            left, right = (150, 191) if schema is NEW else (160, 201)
            current = [w for w in words if left <= w['x0'] and w['x1'] < right
                and anchor['top']-0.3 <= w['top'] < bottom]
            assert len(current) == 1 and re.fullmatch(NUMBER, current[0]['text']), (field, current)
            cell = current[0]; by_geometry[field] = int(cell['text'].replace(',', ''))
            geometry.append({'field': field, 'printed_row': expected_numbers[i], 'cell': cell})
        notes_text = page.extract_text(x_tolerance=1, y_tolerance=2)
    assert by_text == by_geometry, ('independent_decoder_difference', by_text, by_geometry)
    flat = ' '.join(notes_text.split())
    assert 'Data may not add to total due to independent rounding' in flat
    assert 'this is a balancing item' in flat and 'Some data estimated' in flat
    assert 'Total Product Supplied = Crude Oil Input to Refineries' in flat
    assert 'Includes an estimate of minor product stock change based on monthly data' in flat
    if schema is NEW:
        assert 'Starting with the November 15, 2023 publication' in flat
        assert 'Calculation of propane product supplied does not include propane produced in Alaska' in flat
    precision = 1 if 'nearest 1,000 barrels per day' in flat else 100
    if precision == 100: assert 'rounded to the nearest 100,000 b/d' in flat
    bound = datetime.combine(datetime.strptime(identity['release_date'], '%Y-%m-%d').date()+timedelta(days=1),
        time.min, ZoneInfo('America/New_York'))
    metadata = []
    for kind, stamp in [('creation', pdf.metadata.creation_date), ('modification', pdf.metadata.modification_date)]:
        assert stamp is not None and stamp.tzinfo is not None and stamp <= bound
        metadata.append({'kind': kind, 'timestamp': stamp.isoformat()})
    assert datetime.fromisoformat(identity['conditional_available_at_china']) == bound
    vals = {f: by_text.get(f) for f in FIELDS}; checks = []

    def check(name, terms, rounding=None):
        # Each independently rounded integer contributes at most 0.5 kb/d;
        # modeled crude US/lower48 production uses its stated rounding unit.
        gap = sum(vals[f]*sign for f, sign in terms)
        tolerance = sum((rounding or {}).get(f, 1)*0.5 for f, _ in terms)
        checks.append({'identity': name, 'gap_kbd': gap, 'tolerance_kbd': tolerance, 'passed': abs(gap) <= tolerance})

    check('crude_regions', [('crude_alaska', 1), ('crude_lower48', 1), ('crude_production', -1)],
        {'crude_lower48': precision, 'crude_production': precision})
    check('crude_imports', [('crude_commercial_imports', 1), ('crude_spr_imports', 1), ('crude_spr_imports_by_others', 1), ('crude_imports', -1)])
    check('crude_net_imports', [('crude_imports', 1), ('crude_exports', -1), ('crude_net_imports', -1)])
    check('crude_stock_change', [('crude_commercial_stock_change', 1), ('crude_spr_stock_change', 1), ('crude_stock_change', -1)])
    balance = [('crude_production', 1), ('crude_net_imports', 1), ('crude_stock_change', -1), ('crude_adjustment', 1), ('crude_refinery_inputs', -1)]
    if schema is NEW: balance += [('crude_transfers', 1)]
    check('crude_balance', balance, {'crude_production': precision})
    check('other_production', [('other_ngl_production', 1), ('other_renewables', 1), ('other_refinery_gain', 1), ('other_production', -1)])
    check('renewables', [('other_ethanol', 1), ('other_renewables_other', 1), ('other_renewables', -1)])
    check('other_net_imports', [('other_imports', 1), ('other_exports', -1), ('other_net_imports', -1)])
    balance = [('crude_refinery_inputs', 1), ('other_production', 1), ('other_net_imports', 1), ('other_stock_change', -1), ('other_adjustment', 1), ('supplied_total', -1)]
    if schema is NEW: balance += [('other_transfers_to_crude', 1)]
    check('total_products_supplied', balance)
    check('supplied_components', [(f, 1) for f in ['supplied_gasoline', 'supplied_jet', 'supplied_distillate', 'supplied_residual', 'supplied_propane', 'supplied_other']]+[('supplied_total', -1)])
    check('total_net_imports', [('crude_net_imports', 1), ('other_net_imports', 1), ('total_net_imports', -1)])
    if schema is NEW:
        check('crude_transfer_components', [('crude_alaska_ngl_transfers', 1), ('crude_other_transfers', 1), ('crude_transfers', -1)])
        check('opposite_transfers', [('crude_transfers', 1), ('other_transfers_to_crude', 1)])
    return {'values': vals, 'geometry': geometry, 'text_rows': texts, 'identity_checks': checks,
        'schema': 'transfers_from_20231115' if schema is NEW else 'pre_transfers', 'printed_rows': expected_numbers,
        'crude_rounding_kbd': precision, 'absent_fields': [f for f, v in vals.items() if v is None],
        'conditional_available_at_china': bound.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
        'metadata': metadata, 'text': notes_text, 'independent_cells_equal': len(by_text)}


def main(sample=False):
    root = ROOT/'artifacts/aer-history-v40/reused/aer-petroleum-current-input-v1' if sample else OUT/'source99'
    dest = ROOT/'artifacts/aer-history-v40/flow-preview' if sample else OUT
    assert not (dest/'field-review.json').exists()
    records = read(root/'original-vintages.json')['releases']
    if sample: records = [r for r in records if r['data_week'] in ['2021-01-01', '2023-12-22', '2026-06-19']]
    dest.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(dest/'pdf-warnings.log', encoding='utf-8'); logging.getLogger('pypdf').addHandler(handler)
    results = []; errors = []; failures = []
    for old in records:
        row = {k: old[k] for k in ['data_week', 'release_date', 'source_sha256', 'page_sha256']}
        try:
            path = root/'source96/raw'/(old['data_week']+'-table1_pdf.bin')
            assert hashlib.sha256(path.read_bytes()).hexdigest() == old['source_sha256']
            parsed = parse(path, old); text = parsed.pop('text')
            (dest/'text').mkdir(exist_ok=True); (dest/'text'/(old['data_week']+'.txt')).write_text(text, encoding='utf-8')
            row.update(parsed, parse_status='parsed', original_date_exception=old.get('date_source_exception'),
                old_later_stock_errata=old.get('later_errata_on_reported_current'))
            failures.extend({'data_week': old['data_week'], **v} for v in parsed['identity_checks'] if not v['passed'])
        except Exception as exc:
            row.update(parse_status='failed', error_type=type(exc).__name__, error=str(exc)[:2000]); errors.append(row.copy())
        results.append(row)
        if len(results)%50 == 0 or row['parse_status'] == 'failed':
            print(json.dumps({'processed': len(results), 'parse_errors': len(errors), 'identity_failures': len(failures)}), flush=True)
    parsed = [r for r in results if r['parse_status'] == 'parsed']
    save(dest/'original-flow-vintages.json', {'releases': results, 'fields': FIELDS, 'common_label_fields': [f for f, _ in OLD],
        'admitted_columns': ['current'], 'no_historical_comparability_certification': True})
    summary = {'all_current_fields_valid': len(parsed) == len(records) and not failures, 'parsed_releases': len(parsed),
        'independent_original_cells_checked': sum(r['independent_cells_equal'] for r in parsed),
        'identity_checks': sum(len(r['identity_checks']) for r in parsed), 'parse_errors': errors, 'identity_failures': failures,
        'schemas': {s: sum(r['schema'] == s for r in parsed) for s in ['pre_transfers', 'transfers_from_20231115']},
        'rounding_regimes': {str(p): [r['data_week'] for r in parsed if r['crude_rounding_kbd'] == p] for p in [100, 1]},
        'conditional_retained_estimates_only': True, 'first_vintage_certified': False, 'candidate_designed': False,
        'daily_and_market_admitted': False, 'sample_only': sample,
        'parser_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save(dest/'field-review.json', summary); handler.close(); logging.getLogger('pypdf').removeHandler(handler)
    print(json.dumps({k: v for k, v in summary.items() if k not in ['rounding_regimes', 'parse_errors']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sample', action='store_true'); main(ap.parse_args().sample)
