"""Check every frozen H.4.1 report without strategy or first-vintage grants."""
from datetime import datetime
from pathlib import Path
import json
import re
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from aer_fed_balance_inspect import parse_report
from aer_treasury_calendar_source import decode_html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-fed-history-source-v1'


def date_text(text):
    text = re.sub(r'\s+', ' ', text).strip()
    for fmt in ['%B %d, %Y', '%b %d, %Y']:
        try: return datetime.strptime(text, fmt).date()
        except ValueError: pass
    raise ValueError('Unrecognized explicitly printed date: ' + text)


def main():
    receipt = read_json(OUT / 'capture-receipt.json')
    assert receipt['complete']
    queue = read_json(OUT / 'frozen-queue.json')['queue']
    dates = [r['date'] for r in queue]
    sources = [r for r in receipt['sources'] if r['kind'] == 'dated_report']
    assert [r['catalog_date'] for r in sources] == dates and len(set(dates)) == len(dates)
    reports = []; errors = []; gaps = []
    for i, source in enumerate(sources):
        record = {'catalog_date': source['catalog_date'], 'source_sha256': source.get('sha256'), 'url': source['url'], 'raw_file': source.get('file')}
        try:
            assert source['status'] == 'received', source.get('error', 'Source unavailable')
            path = OUT / source['file']; assert file_hash(path) == source['sha256'] and path.stat().st_size == source['bytes']
            body, _ = decode_html(path.read_bytes(), source['content_type'])
            result, _ = parse_report(body)
            assert result['explicit_release_date'].replace('-', '') == source['catalog_date']
            printed = [cell[len('Wednesday'):] for row in result['headers'] for cell in row if cell.startswith('Wednesday')]
            asof = {date_text(x) for x in printed}; assert len(printed) == 2 and len(asof) == 1
            asof = asof.pop(); published = datetime.strptime(result['explicit_release_date'], '%Y-%m-%d').date()
            assert asof.weekday() == 2 and published > asof
            result.update(record, report_date=asof.isoformat(), publication_date_lag_days=(published-asof).days,
                request_performed=source['request_performed'], captured_at=source['captured_at'])
            reports.append(result)
        except Exception as exc:
            errors.append({**record, 'error_type': type(exc).__name__, 'error': str(exc)[:1000]})
        if i:
            previous = datetime.strptime(dates[i-1], '%Y%m%d').date(); current = datetime.strptime(dates[i], '%Y%m%d').date()
            if (current-previous).days != 7:
                gaps.append({'previous_release': previous.isoformat(), 'release': current.isoformat(), 'gap_days': (current-previous).days})
    summary = {'catalog_dates': len(dates), 'reports_parsed': len(reports), 'errors': errors,
        'source_window': [dates[0], dates[-1]], 'Base_window': ['2021-07-01', '2026-07-16'],
        'release_spacing_exceptions': gaps, 'release_date_weekdays': sorted({datetime.strptime(d, '%Y%m%d').weekday() for d in dates}),
        'report_week_gaps': [{'previous': reports[i-1]['report_date'], 'current': r['report_date']}
            for i,r in enumerate(reports) if i and (datetime.fromisoformat(r['report_date'])-datetime.fromisoformat(reports[i-1]['report_date'])).days != 7],
        'required_numeric_cells_per_report': 36, 'identity_checks_per_report': 8,
        'max_abs_rounding_residual_million_usd': max((abs(r[k]) for d in reports for r in d['balance_residuals_million_usd']
            for k in ['supply_minus_absorption_minus_reserves','rrp_minus_foreign_minus_others']), default=None),
        'complete_retained_table_parse': not errors and len(reports) == len(dates),
        'full_Base_publication_clock_validated': False, 'immutable_first_vintage_certified': False,
        'candidate_designed': False, 'candidate_returns': None,
        'parser_ref': {'path': str(ROOT/'tools/aer_fed_balance_inspect.py'), 'sha256': file_hash(ROOT/'tools/aer_fed_balance_inspect.py')},
        'inspector_sha256': file_hash(__file__), 'capture_receipt_sha256': file_hash(OUT/'capture-receipt.json')}
    write_json(OUT / 'parsed-reports.json', {'reports': reports})
    write_json(OUT / 'inspection.json', summary)
    for path in [Path(__file__), ROOT/'tools/aer_fed_balance_inspect.py']: shutil.copyfile(path, OUT/path.name)
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
