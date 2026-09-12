"""Source105: preserve PDF character spacing and delayed-report schema."""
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
from aer_petroleum_glyphs import positioned_glyphs
from aer_petroleum_flow_fields import OLD, NEW, FIELDS, NUMBER

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-flow-repair-input-v1'
DISCOVERY = ROOT/'artifacts/aer-petroleum-flow-repair-discovery-v1'


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def parse(path, identity):
    pdf = PdfReader(path); assert len(pdf.pages) == 1
    plain = pdf.pages[0].extract_text()
    glyphs, spacing_runs = positioned_glyphs(pdf, pdf.pages[0])
    assert 'Thousand Barrels per Day' in plain and 'Petroleum Supply' in plain
    block = plain[plain.index('Crude Oil Supply'):plain.index('= Not Applicable')]
    parts = re.split(r'(?m)^\((\d+)\)\s*', block)[1:]
    assert len(parts) in [66, 74], ('row_count', len(parts)//2)
    schema = NEW if len(parts) == 74 else OLD
    expected_numbers = list(range(1, 37))+[33] if schema is NEW else list(range(1, 34))
    assert [int(parts[i]) for i in range(0, len(parts), 2)] == expected_numbers
    late_old = identity['data_week'] == '2023-11-03'
    if late_old: assert identity['release_date'] == '2023-11-15' and schema is OLD
    else: assert (schema is NEW) == (identity['release_date'] >= '2023-11-15')
    by_text = {}; texts = []
    for (field, label), raw in zip(schema, parts[1::2]):
        line = ' '.join(raw.split()); assert line.startswith(label), (field, line)
        suffix = line[len(label):]
        # Preserve the old text-only approximation for diagnostics. It is not
        # the source of numeric features because it can concatenate columns.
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
        geometry = []; by_geometry = {}; by_stream = {}
        for i, (anchor, (field, label)) in enumerate(zip(anchors, schema)):
            bottom = anchors[i+1]['top']-0.2 if i+1 < len(anchors) else anchor['bottom']+0.5
            left, right = (150, 191) if schema is NEW else (160, 201)
            current = [w for w in words if left <= w['x0'] and w['x1'] < right
                and anchor['top']-0.3 <= w['top'] < bottom]
            assert len(current) == 1 and re.fullmatch(NUMBER, current[0]['text']), (field, current)
            cell = current[0]; by_geometry[field] = int(cell['text'].replace(',', ''))
            selected = sorted([g for g in glyphs if left <= g['x0'] and g['x1'] < right
                and anchor['top']-0.3 <= g['baseline_top'] < bottom], key=lambda g: (g['baseline_top'], g['x0']))
            numeric = ''.join(g['text'] for g in selected).strip()
            assert re.fullmatch(NUMBER, numeric), (field, 'glyph_numeric', numeric)
            by_stream[field] = int(numeric.replace(',', ''))
            nonspace = [g for g in selected if g['text'].strip()]
            assert abs(nonspace[0]['x0']-cell['x0']) < .1 and abs(nonspace[-1]['x1']-cell['x1']) < .1, (field, 'glyph_bounds')
            geometry.append({'field': field, 'printed_row': expected_numbers[i], 'cell': cell,
                'independent_cell': {'text': numeric, 'x0': nonspace[0]['x0'], 'x1': nonspace[-1]['x1'],
                    'baseline_top': nonspace[0]['baseline_top'], 'tc_values': sorted(set(g['tc'] for g in selected))}})
        notes_text = page.extract_text(x_tolerance=1, y_tolerance=2)
    assert by_stream == by_geometry, ('independent_decoder_difference', by_stream, by_geometry)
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
    vals = {f: by_stream.get(f) for f in FIELDS}; checks = []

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
        'metadata': metadata, 'text': notes_text, 'independent_cells_equal': len(by_stream),
        'late_old_schema_exception': late_old, 'character_spacing_runs': spacing_runs,
        'old_text_approximation_differences': [{'field': f, 'text_only': by_text[f], 'positioned': by_stream[f]}
            for f in by_stream if by_text[f] != by_stream[f]]}


def main(sample=False, *, output=OUT, discovery=DISCOVERY, previous105=False):
    OUT = Path(output); DISCOVERY = Path(discovery)
    root = DISCOVERY/'source99' if sample else OUT/'source99'
    dest = DISCOVERY/'preview' if sample else OUT
    assert not (dest/'field-review.json').exists()
    records = read(root/'original-vintages.json')['releases']
    if sample: records = [r for r in records if r['data_week'] in read(DISCOVERY/'discovery.json')['preview_original_days']]
    previous = {} if sample else {r['data_week']: r for r in read(OUT/'source104/original-flow-vintages.json')['releases'] if r['parse_status'] == 'parsed'}
    prior105 = {r['data_week']: r for r in read(OUT/'source105/original-flow-vintages.json')['releases'] if r['parse_status'] == 'parsed'} if previous105 and not sample else {}
    preserved = []; preserved105 = []
    dest.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(dest/'pdf-warnings.log', encoding='utf-8'); logging.getLogger('pypdf').addHandler(handler)
    results = []; errors = []; failures = []
    for old in records:
        row = {k: old[k] for k in ['data_week', 'release_date', 'source_sha256', 'page_sha256']}
        try:
            path = DISCOVERY/'originals'/(old['data_week']+'.pdf') if sample else root/'source96/raw'/(old['data_week']+'-table1_pdf.bin')
            assert hashlib.sha256(path.read_bytes()).hexdigest() == old['source_sha256']
            parsed = parse(path, old); text = parsed.pop('text')
            if old['data_week'] in previous:
                assert parsed['values'] == previous[old['data_week']]['values']
                assert parsed['identity_checks'] == previous[old['data_week']]['identity_checks']
                preserved.append(old['data_week'])
            if old['data_week'] in prior105:
                assert parsed['values'] == prior105[old['data_week']]['values']
                assert parsed['identity_checks'] == prior105[old['data_week']]['identity_checks']
                preserved105.append(old['data_week'])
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
    preservation_ok = sample or len(preserved) == len(previous) == 287
    save(dest/'previous104-preservation.json', {'successful104_reports': len(previous), 'preserved_reports': preserved, 'all_old_successful_values_and_checks_equal': preservation_ok, 'old_failures_not_overwritten': True})
    if previous105 and not sample:
        preservation105_ok = len(preserved105) == len(prior105) == 264
        save(dest/'previous105-preservation.json', {'successful105_reports': len(prior105), 'preserved_reports': preserved105, 'all_old_successful_values_and_checks_equal': preservation105_ok, 'old_failures_not_overwritten': True})
        preservation_ok = preservation_ok and preservation105_ok
    summary = {'all_current_fields_valid': len(parsed) == len(records) and not failures and preservation_ok, 'parsed_releases': len(parsed),
        'independent_original_cells_checked': sum(r['independent_cells_equal'] for r in parsed),
        'identity_checks': sum(len(r['identity_checks']) for r in parsed), 'parse_errors': errors, 'identity_failures': failures,
        'schemas': {s: sum(r['schema'] == s for r in parsed) for s in ['pre_transfers', 'transfers_from_20231115']},
        'rounding_regimes': {str(p): [r['data_week'] for r in parsed if r['crude_rounding_kbd'] == p] for p in [100, 1]},
        'conditional_retained_estimates_only': True, 'first_vintage_certified': False, 'candidate_designed': False,
        'daily_and_market_admitted': False, 'sample_only': sample,
        'late_old_schema_exceptions': [r['data_week'] for r in parsed if r['late_old_schema_exception']],
        'text_approximation_differences': [{'data_week': r['data_week'], **v} for r in parsed for v in r['old_text_approximation_differences']],
        'previous104_successful_values_preserved': preservation_ok,
        'glyph_reader_sha256': hashlib.sha256((ROOT/'tools/aer_petroleum_glyphs.py').read_bytes()).hexdigest(),
        'parser_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save(dest/'field-review.json', summary); handler.close(); logging.getLogger('pypdf').removeHandler(handler)
    print(json.dumps({k: v for k, v in summary.items() if k not in ['rounding_regimes', 'parse_errors']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sample', action='store_true'); main(ap.parse_args().sample)
