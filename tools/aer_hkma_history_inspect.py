"""Read-only source66 reconciliation; never produces portfolio targets."""
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-hkma-history-v1'
OLD = ROOT / 'artifacts/aer-hkma-source-v1'
START, END = '2021-07-01', '2026-07-16'


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []; self.text = []; self.table = None
        self.row = None; self.cell = None; self.depth = 0; self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ['script', 'style']: self.skip += 1
        if tag == 'table':
            self.depth += 1
            if self.depth == 1: self.table = []
        if self.depth == 1 and tag == 'tr': self.row = []
        if self.depth == 1 and tag in ['td', 'th']: self.cell = []

    def handle_data(self, value):
        if not self.skip: self.text.append(value)
        if self.cell is not None: self.cell.append(value)

    def handle_endtag(self, tag):
        if tag in ['script', 'style']: self.skip -= 1
        if self.depth == 1 and tag in ['td', 'th'] and self.cell is not None:
            self.row.append(re.sub(r'\s+', ' ', ''.join(self.cell)).strip())
            self.cell = None
        if self.depth == 1 and tag == 'tr' and self.row is not None:
            if self.row: self.table.append(self.row)
            self.row = None
        if tag == 'table':
            if self.depth == 1: self.tables.append(self.table); self.table = None
            self.depth -= 1


def number(value):
    assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?', str(value)), value
    return Decimal(str(value))


def printed_number(text):
    match = re.fullmatch(r'([+-]?[\d,]+(?:\.\d+)?)\s*mn百萬', text)
    assert match, text
    return number(match[1].replace(',', ''))


def inspect():
    assert not (OUT / 'artifact_bundle.json').exists(), 'Completed source must not be rewritten'
    receipt = read_json(OUT / 'capture-receipt.json')
    for source in receipt['sources']:
        assert source['status'] == 'received'
        assert file_hash(OUT / source['file']) == source['sha256']
    datasets = {k: read_json(OUT / f'combined-{k}.json') for k in ['interbank', 'monetary_base']}
    bydate = {k: {r['end_of_date']: r for r in rows} for k, rows in datasets.items()}
    assert set(bydate['interbank']) == set(bydate['monetary_base'])
    schemas = {}
    for key, rows in datasets.items():
        assert len(rows) == len(bydate[key]) == 1288
        assert [r['end_of_date'] for r in rows] == sorted(bydate[key], reverse=True)
        schema = set(rows[0]); assert all(set(r) == schema for r in rows)
        for row in rows:
            datetime.strptime(row['end_of_date'], '%Y-%m-%d')
            for field, value in row.items():
                if field != 'end_of_date' and value is not None: number(value)
        schemas[key] = {'fields': sorted(schema), 'field_count': len(schema),
            'null_counts': dict(Counter(k for r in rows for k, v in r.items() if v is None))}
    daily = []; forecast = []; same_day = []
    for row in datasets['interbank']:
        day = row['end_of_date']; other = bydate['monetary_base'][day]
        assert row['closing_balance'] == other['aggr_balance_af_disc_win']
        delta = sum(number(row[f]) for f in ['market_activities', 'interest_payment', 'discount_window_reversal', 'discount_window_activities'])
        diff = number(row['closing_balance']) - number(row['opening_balance']) - delta
        daily.append({'date': day, 'rounding_difference_hkd_million': float(diff)})
        same_day.append({'date': day, 'before_after_window_difference':
            float(number(other['aggr_balance_af_disc_win']) - number(other['aggr_balance_bf_disc_win']))})
        current = number(row['closing_balance'])
        for suffix in ['t1', 't2', 't3', 't4', 'u']:
            fields = [f'{f}_{suffix}' for f in ['forex_trans', 'other_market_activities', 'reversal_of_discount_window', 'interest_payment_issuance_efbn']]
            value = row['forecast_aggregate_bal_' + suffix]
            if value is None:
                assert all(row[f] is None for f in fields)
                continue
            diff = number(value) - current - sum(number(row[f]) for f in fields)
            forecast.append({'date': day, 'bucket': suffix, 'rounding_difference_hkd_million': float(diff)})
            current = number(value)
    write_json(OUT / 'numeric-reconciliation.json', {'daily': daily, 'forecast': forecast, 'window_balances': same_day})
    pages = [(OUT, s) for s in receipt['sources'] if s['kind'] == 'historical_page']
    prior = read_json(OLD / 'capture-receipt.json')
    pages += [(OLD, s) for s in prior['sources'] if s['file'] in ['raw/002.html', 'raw/003.html']]
    page_results = []; page_tables = []; calendars = []
    for directory, source in pages:
        path = directory / source['file']; assert file_hash(path) == source['sha256']
        html = path.read_text(encoding='utf-8'); parser = Tables(); parser.feed(html)
        text = re.sub(r'\s+', ' ', ' '.join(parser.text))
        day = re.search(r'/ms-(\d{8})/', source['url']).group(1)
        day = datetime.strptime(day, '%Y%m%d').strftime('%Y-%m-%d')
        row = bydate['interbank'][day]; money = bydate['monetary_base'][day]
        clocks = [datetime.strptime(d + ' ' + t, '%d/%m/%Y %H:%M').isoformat()
            for t, d in re.findall(r'Date and Time\s*\([^)]*\)\s*:\s*(\d{2}:\d{2}),\s*(\d{2}/\d{2}/\d{4})', text)]
        assert len(clocks) == 2
        table = next(t for t in parser.tables if t[0][0].startswith('Opening Aggregate Balance'))
        checks = []
        for label, field in [('Opening Aggregate Balance', 'opening_balance'), ('Closing Aggregate Balance', 'closing_balance'),
            ('Market Activities', 'market_activities'), ('Interest Payment/Issuance', 'interest_payment'),
            ('Discount Window Reversal', 'discount_window_reversal'), ('Discount Window Today', 'discount_window_activities')]:
            found = [r for r in table if r[0].startswith(label)]; assert len(found) == 1
            assert printed_number(found[0][1]) == number(row[field]); checks.append(field)
        intraday = next(t for t in parser.tables if 'Intraday movements of Aggregate Balance' in ' '.join(t[0]))
        for r in intraday[1:]:
            field = 'intraday_movements_of_aggregate_balance_at_' + r[0].replace(':', '')
            assert printed_number(r[1]) == number(row[field]); checks.append(field)
        table = next(t for t in parser.tables if 'Forecast Aggregate Balance' in ' '.join(t[0]))
        target_dates = []; suffixes = []
        for r in table[1:]:
            if r[0].startswith('After '): suffix = 'u'; target = r[0]
            else:
                target = datetime.strptime(r[0], '%d/%m/%Y').strftime('%Y-%m-%d')
                suffix = 't' + str(len(target_dates) + 1); target_dates.append(target)
            suffixes.append(suffix)
            for i, prefix in enumerate(['forex_trans', 'other_market_activities', 'reversal_of_discount_window',
                'interest_payment_issuance_efbn', 'forecast_aggregate_bal'], 1):
                field = prefix + '_' + suffix
                assert printed_number(r[i]) == number(row[field]); checks.append(field)
        table = next(t for t in parser.tables if len(t[0]) == 3 and t[0][1].startswith('After Discount Window'))
        for label, fields in [('Certificates of Indebtedness', ['cert_of_indebt']),
            ('Government Notes/Coins', ['gov_notes_coins_circulation']),
            ('Closing Aggregate Balance', ['aggr_balance_af_disc_win', 'aggr_balance_bf_disc_win']),
            ('Outstanding Exchange Fund Bills', ['outstanding_efbn']),
            ('of which: held by Licensed Banks', ['ow_lb_af_disc_win', 'ow_lb_bf_disc_win'])]:
            found = [r for r in table if r[0].startswith(label)]; assert len(found) == 1
            for i, field in enumerate(fields, 1):
                assert printed_number(found[0][i]) == number(money[field]); checks.append(field)
        total = [r for r in table if r[0].startswith('Total ')]; assert len(total) == 1
        assert printed_number(total[0][2]) == number(money['mb_bf_disc_win_total'])
        checks.append('mb_bf_disc_win_total')
        match = re.search(r'var day_list = ("(?:\\.|[^"\\])*");', html)
        assert match, 'Historical page calendar not found'
        calendar = json.loads(json.loads(match[1]))
        available = sorted(f'{int(y):04}-{int(m):02}-{int(d):02}'
            for y, months in calendar.items() for m, days in months.items() for d, flag in days.items() if flag == 1)
        in_scope = [d for d in available if START <= d <= END]
        assert in_scope == sorted(d for d in bydate['interbank'] if START <= d <= END)
        calendars.append(in_scope)
        revision = re.findall(r'(?:Last revision date|最後修訂日期|最后修订日期)\s*:\s*(.{0,70})', text)
        page_results.append({'date': day, 'url': source['url'], 'source_sha256': source['sha256'],
            'forecast_clock_local': clocks[0], 'monetary_base_clock_local': clocks[1], 'timezone': 'Asia/Hong_Kong',
            'revision_text': revision, 'forecast_explicit_dates': target_dates, 'present_buckets': suffixes,
            'fields_matching_api': checks, 'in_scope_page_calendar_matches_api': True,
            'clock_is_current_retained_page_not_immutable_first_vintage': True})
        page_tables.append({'date': day, 'source_sha256': source['sha256'], 'tables': parser.tables,
            'text_without_scripts': text})
    write_json(OUT / 'historical-page-readback.json', page_tables)
    write_json(OUT / 'page-calendar.json', calendars[0])
    workbook = read_json(OUT / 'workbook-readback.json')
    assert file_hash(OUT / 'raw/001.xlsx') == workbook['source_sha256']
    transactions = []; workbook_checks = []
    for sheet in workbook['sheets']:
        cells = {c['cell']: c for r in sheet['rows'] for c in r}
        assert cells['D3']['value'] == '(HK$ million)'
        dated = []
        for r in sheet['rows']:
            dates = [c for c in r if c['type'] == 'd']
            if not dates: continue
            assert len(dates) == 2 and dates[0]['cell'].startswith('B') and dates[1]['cell'].startswith('D')
            row_number = dates[0]['cell'][1:]
            trade, settlement = [datetime.fromisoformat(c['value']) for c in dates]
            assert trade.strftime('%H:%M:%S') == settlement.strftime('%H:%M:%S') == '00:00:00'
            amount = cells['C' + row_number]
            assert amount['type'] == 'n'
            dated.append({'sheet': sheet['sheet'], 'row': int(row_number), 'trade_date': str(trade.date()),
                'settlement_date': str(settlement.date()), 'hkd_million': float(number(amount['value'])),
                'date_only_not_time_of_day': True})
        totals = []
        for c in cells.values():
            if c['type'] != 'f': continue
            match = re.fullmatch(r'=SUM\(C(\d+):C(\d+)\)', c['value']); assert match
            value = sum(number(cells['C' + str(n)]['value']) for n in range(int(match[1]), int(match[2]) + 1)
                if cells['C' + str(n)]['value'] is not None)
            difference = value - number(c['cached_value'])
            assert abs(difference) < Decimal('.00000001')
            totals.append({'cell': c['cell'], 'formula': c['value'], 'independent_sum': float(value),
                'cached_value': c['cached_value'], 'floating_point_difference': float(difference)})
        assert len(totals) == 1
        transactions.extend(dated)
        workbook_checks.append({'sheet': sheet['sheet'], 'dated_transactions': len(dated), 'totals': totals,
            'empty_sheet_is_not_complete_zero_event_proof': not dated})
    grouped = defaultdict(Decimal)
    for r in transactions:
        if START <= r['settlement_date'] <= END: grouped[r['settlement_date']] += number(r['hkd_million'])
    comparisons = []
    for day, amount in sorted(grouped.items()):
        row = bydate['interbank'].get(day)
        comparisons.append({'settlement_date': day, 'workbook_fx_hkd_million': float(amount),
            'api_market_activities_hkd_million': float(number(row['market_activities'])) if row else None,
            'difference_hkd_million': float(number(row['market_activities']) - amount) if row else None,
            'market_activities_includes_other_operations': True})
    write_json(OUT / 'workbook-transactions.json', transactions)
    write_json(OUT / 'workbook-reconciliation.json', {'sheets': workbook_checks, 'settlement_comparisons': comparisons})
    exceptions = {k: [r for r in rows if abs(r['rounding_difference_hkd_million']) > 3]
        for k, rows in [('daily', daily), ('forecast', forecast)]}
    write_json(OUT / 'identity-exceptions.json', {'exceptions': exceptions,
        'threshold_hkd_million': 3, 'threshold_reason': 'Conservative rounding bound for the printed opening/closing and four component amounts; not an economic selection rule.',
        'residual_field_is_not_an_attribution_to_rounding': True,
        'values_retained_without_correction': True, 'source_version_cause_unresolved': True})
    summary = {'new_requests': receipt['calls'], 'received_bytes': receipt['received_bytes'],
        'api_rows_per_dataset': 1288, 'in_scope_rows_per_dataset': len(calendars[0]), 'schemas': schemas,
        'cross_dataset_date_sets_equal': True, 'closing_balance_identity_rows': len(daily),
        'daily_max_rounding_difference_hkd_million': max(abs(r['rounding_difference_hkd_million']) for r in daily),
        'forecast_max_rounding_difference_hkd_million': max(abs(r['rounding_difference_hkd_million']) for r in forecast),
        'non_rounding_identity_exceptions': exceptions,
        'residual_name_does_not_establish_rounding_cause': True,
        'historical_pages': page_results, 'source_calendar_covered': True,
        'calendar_scope': 'Eight currently retained official page inventories; not an independent Hong Kong holiday calendar or first-vintage inventory.',
        'workbook_sheets': workbook_checks, 'workbook_has_2026_sheet': False,
        'workbook_latest_trade_date': max(r['trade_date'] for r in transactions),
        'workbook_settlement_days_in_scope': len(comparisons),
        'workbook_max_market_difference_hkd_million': max(abs(r['difference_hkd_million']) for r in comparisons if r['difference_hkd_million'] is not None),
        'source_ready_for_development': False, 'original_h17_qualified': False, 'ois_qualified': False,
        'immutable_historical_vintage_qualified': False, 'candidate_designed': False, 'candidate_returns': None}
    shutil.copyfile(__file__, OUT / Path(__file__).name)
    write_json(OUT / 'source-inspection.json', summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ['schemas', 'historical_pages', 'workbook_sheets']}, ensure_ascii=False))


if __name__ == '__main__': inspect()
