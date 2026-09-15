"""Source99 exact raw-table audit and separate reported-current-field gate."""
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import hashlib
import json
import logging
import re

import pdfplumber
from pypdf import PdfReader
from aer_petroleum_fields import FIELDS, COLS, LABELS
from aer_petroleum_inspect import stock_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-current-input-v1'


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def save(name, value):
    path = OUT/name; path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    assert not (OUT/'field-review.json').exists() and read(OUT/'source-reuse.json')['complete']
    receipt = read(OUT/'source96/capture-receipt.json')['sources']
    selection = read(OUT/'source96/selected-releases.json')
    old = read(OUT/'source96/original-vintages.json')['releases']
    diagnosis = read(OUT/'source96/failed-source-inspection/diagnosis.json')['records']
    full = read(OUT/'source98/recovered-inspection.json')['records']
    errata = read(OUT/'source97/reconciliation.json')['original_six_us_stock_reports']
    assert len(selection) == 289 and len(old) == 289 and len(errata) == 6
    expected_issues = {(r['archive_release'], x['field'], x['base_column'], Decimal(x['gap_million_barrels']))
        for r in diagnosis for x in r['unexplained_arithmetic_differences']}
    assert len(expected_issues) == 13
    logger = logging.getLogger('pypdf'); logger.setLevel(logging.WARNING)
    handler = logging.FileHandler(OUT/'pdf-warnings.log', encoding='utf-8'); logger.addHandler(handler)
    records = []; errors = []; arithmetic = []; current_checks = []; date_exceptions = []
    for identity in selection:
        row = {**identity}
        try:
            page = next(r for r in receipt if r['kind'] == 'release_page' and r['url'] == identity['url'])
            source = next(r for r in receipt if r['kind'] == 'table1_pdf' and r['parent']['url'] == identity['url'])
            pdf_path = OUT/'source96'/source['file']; page_path = OUT/'source96'/page['file']
            assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == source['sha256']
            assert hashlib.sha256(page_path.read_bytes()).hexdigest() == page['sha256']
            pdf = PdfReader(pdf_path); assert len(pdf.pages) == 1
            layout = pdf.pages[0].extract_text(extraction_mode='layout')
            with pdfplumber.open(pdf_path) as second:
                text = second.pages[0].extract_text(x_tolerance=2, y_tolerance=3)
            rows = stock_rows(layout); other = stock_rows(text)
            assert [r['values'] for r in rows] == [r['values'] for r in other]
            for r, label in zip(rows, LABELS): assert re.sub(r'[\d,]+$', '', r['label']).strip() == label
            header = layout.split('Crude Oil')[0]
            assert 'Million Barrels' in header and all(s in header for s in ['Current', 'Week Ago', 'Year Ago'])
            stamps = re.findall(r'\d{1,2}/\d{1,2}/\d{2,4}', header); assert len(stamps) == 4
            week, current, prior, year = [datetime.strptime(s, '%m/%d/%Y' if len(s.split('/')[-1]) == 4 else '%m/%d/%y').date() for s in stamps]
            assert week == current and week.isoformat() == identity['data_week']
            assert week-prior == timedelta(days=7) and (week-year).days in [364, 371]
            plain = ' '.join(re.sub(r'<[^>]+>', ' ', page_path.read_text(encoding='utf-8')).replace('&nbsp;', ' ').split())
            dates = re.findall(r'Release Date:\s*(\w+ \d+, \d{4})', plain); assert len(set(dates)) == 1
            literal = datetime.strptime(dates[0], '%B %d, %Y').date()
            released = datetime.strptime(identity['release_date'], '%Y-%m-%d').date()
            if week.isoformat() == '2026-06-19':
                assert literal.isoformat() == '2026-06-14' and released.isoformat() == '2026-06-24'
                full_row = next(r for r in full if r['source']['parent_sha256'] == page['sha256'])
                full_path = OUT/'source98'/full_row['source']['file']
                assert hashlib.sha256(full_path.read_bytes()).hexdigest() == full_row['source']['sha256']
                full_pdf = PdfReader(full_path)
                full_text = ' '.join(full_pdf.pages[1].extract_text().split())
                assert 'Release Date: June 24, 2026' in full_text
                exception = {'data_week': week.isoformat(), 'original_html_date': literal.isoformat(),
                    'selected_report_date': released.isoformat(), 'full_pdf_sha256': full_row['source']['sha256'],
                    'full_pdf_page_one_based': 2, 'original96_identity_failure_retained': True}
                date_exceptions.append(exception); row['date_source_exception'] = exception
            else: assert literal == released
            assert released >= week
            bound = datetime.combine(released+timedelta(days=1), time.min, ZoneInfo('America/New_York'))
            metadata = []
            for kind, stamp in [('creation', pdf.metadata.creation_date), ('modification', pdf.metadata.modification_date)]:
                assert stamp is not None and stamp.tzinfo is not None and stamp <= bound
                metadata.append({'kind': kind, 'timestamp': stamp.isoformat()})
            values = {f: dict(zip(COLS, [str(x) for x in r['values']])) for f, r in zip(FIELDS, rows)}
            previous = next(r for r in old if r['data_week'] == week.isoformat())
            expected = previous['values'] if previous['parse_status'] == 'parsed' else next(r for r in diagnosis if r['week'] == week.isoformat())['original_values']
            assert all(Decimal(values[f][c]) == Decimal(expected[f][c]) for f in FIELDS for c in COLS)
            val = {f: Decimal(values[f]['current']) for f in FIELDS}
            assert all(v.is_finite() and v >= 0 for v in val.values())
            checks = [
                ('crude', val['crude_commercial']+val['spr']-val['crude_including_spr'], Decimal('.1')),
                ('spr_total', val['stocks_excluding_spr']+val['spr']-val['stocks_including_spr'], Decimal('.1')),
                ('gasoline', sum(val[f] for f in ['gasoline_reformulated', 'gasoline_conventional', 'gasoline_blending'])-val['gasoline_total'], Decimal('.2')),
                ('distillate', sum(val[f] for f in ['distillate_low_sulfur', 'distillate_mid_sulfur', 'distillate_high_sulfur'])-val['distillate_total'], Decimal('.2')),
                ('product_total', sum(val[f] for f in ['crude_including_spr', 'gasoline_total', 'fuel_ethanol', 'jet_fuel', 'distillate_total', 'residual_fuel', 'propane_propylene', 'other_oils'])-val['stocks_including_spr'], Decimal('.4'))]
            for name, gap, tolerance in checks:
                assert abs(gap) <= tolerance, (name, str(gap))
                current_checks.append({'data_week': week.isoformat(), 'identity': name, 'gap': str(gap), 'tolerance': str(tolerance)})
            for f in FIELDS:
                for relative, change in [('prior', 'week_change'), ('year_ago', 'year_change')]:
                    gap = Decimal(values[f]['current'])-Decimal(values[f][relative])-Decimal(values[f][change])
                    if abs(gap) > Decimal('.1'):
                        arithmetic.append({'release_date': released.isoformat(), 'data_week': week.isoformat(), 'field': f,
                            'base_column': relative, 'gap_million_barrels': str(gap), 'original_comparison_unqualified': True})
            known = next((r for r in errata if r['observation_week'] == week.isoformat()), None)
            if known: assert Decimal(known['original_pdf_current']) == val['propane_propylene']
            text_file = 'text/'+week.isoformat()+'.txt'; (OUT/'text').mkdir(exist_ok=True)
            (OUT/text_file).write_text(text, encoding='utf-8')
            row.update(parse_status='parsed', release_date=released.isoformat(), prior_week=prior.isoformat(), year_ago_week=year.isoformat(),
                values=values, source_sha256=source['sha256'], page_sha256=page['sha256'], text_file=text_file,
                metadata=metadata, metadata_after_or_missing_bound=[], conditional_available_at_china=bound.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
                later_errata_on_reported_current=known, current_fields_semantics='retained_reported_estimates_not_true_physical_stock',
                reference_and_change_features_admitted=False, first_vintage_certified=False)
        except Exception as exc:
            row.update(parse_status='failed', error_type=type(exc).__name__, error=str(exc)[:1000]); errors.append(row.copy())
        records.append(row)
        if len(records) % 50 == 0 or row['parse_status'] == 'failed':
            print(json.dumps({'processed': len(records), 'failures': len(errors), 'old_arithmetic_issues_observed': len(arithmetic)}), flush=True)
    actual_issues = {(r['release_date'], r['field'], r['base_column'], Decimal(r['gap_million_barrels'])) for r in arithmetic}
    policy_errors = []
    if actual_issues != expected_issues: policy_errors.append('Observed comparison issues differ from the13retained original failures')
    if len(date_exceptions) != 1: policy_errors.append('Expected exactly one explicit PDF date identity exception')
    known_count = sum(bool(r.get('later_errata_on_reported_current')) for r in records)
    if known_count != 6: policy_errors.append('Six original published errors must remain linked to later errata')
    by_week = {r['data_week']: r for r in records if r['parse_status'] == 'parsed'}
    comparisons = 0; differences = []
    for r in by_week.values():
        for date_key, col in [('prior_week', 'prior'), ('year_ago_week', 'year_ago')]:
            earlier = by_week.get(r[date_key])
            if earlier:
                for f in FIELDS:
                    comparisons += 1
                    if Decimal(earlier['values'][f]['current']) != Decimal(r['values'][f][col]):
                        differences.append({'observation_week': r[date_key], 'field': f, 'earlier_release': earlier['release_date'],
                            'later_release': r['release_date'], 'earlier_current': earlier['values'][f]['current'], 'later_reference': r['values'][f][col]})
    save('original-vintages.json', {'releases': records, 'fields': FIELDS, 'columns': COLS, 'admitted_columns': ['current']})
    save('current-stock-identities.json', current_checks)
    save('retained-comparison-failures.json', arithmetic)
    save('cross-vintage-differences.json', {'comparisons': comparisons, 'differences': differences, 'earlier_values_never_overwritten': True})
    summary = {'all_current_fields_valid': not errors and not policy_errors, 'parsed_releases': len(by_week),
        'raw_audit_cells': len(by_week)*133, 'current_stock_cells': len(by_week)*19, 'current_identity_checks': len(current_checks),
        'retained_original_arithmetic_failures': len(arithmetic), 'old13_failures_exactly_preserved': actual_issues == expected_issues,
        'known_later_errata_weeks': known_count, 'date_exceptions': date_exceptions, 'parse_errors': errors, 'policy_errors': policy_errors,
        'metadata_after_conditional_bound': [], 'cross_vintage_comparisons': comparisons, 'cross_vintage_differences': len(differences),
        'source_ready_for_development': False, 'first_vintage_certified': False, 'candidate_designed': False,
        'parser_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save('field-review.json', summary); handler.close(); logger.removeHandler(handler)
    print(json.dumps(summary), flush=True)


if __name__ == '__main__': main()
