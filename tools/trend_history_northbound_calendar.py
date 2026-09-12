"""Capture exchange calendars and qualify missing Northbound observations."""
from datetime import datetime, timezone
import calendar
from pathlib import Path
import argparse
import json
import re
from urllib.request import urlopen

from trend_early_definitions import file_ref

WEATHER = {
    '20201013': 'https://www.hkex.com.hk/News/Market-Communications/2020/2010132news?sc_lang=en',
    '20230717': 'https://www.hkex.com.hk/News/Market-Communications/2023/2307172news?sc_lang=zh-HK',
    '20230901': 'https://www.hkex.com.hk/News/Market-Communications/2023/2309012news?sc_lang=en',
    '20230908': 'https://www.hkex.com.hk/News/Market-Communications/2023/2309083news?sc_lang=en',
    '20240906': 'https://www.hkex.com.hk/News/Market-Communications/2024/2409062news?sc_lang=en',
}


def notices(root):
    sources = [(date, url, 'closure') for date, url in WEATHER.items()]
    # This public path template was read from hidCSMDailyStatJsonPath on the exchange page.
    sources += [(date, f'https://www.hkex.com.hk/eng/csm/DailyStat/data_tab_daily_{date}e.js', 'daily')
                for date in ['20240708', '20240819', '20260908']]
    receipts = []
    for date, url, kind in sources:
        receipt = dict(date=date, url=url, kind=kind, requested_at=datetime.now(timezone.utc).isoformat())
        try:
            with urlopen(url, timeout=25) as response:
                receipt['http_status'] = response.status
                content = response.read()
            path = root / (date + ('.html' if kind == 'closure' else '.js'))
            path.write_bytes(content)
            receipt['raw_ref'] = file_ref(path)
            text = content.decode('utf-8-sig')
            if kind == 'closure':
                text = re.sub(r'<script\b[^>]*>.*?</script>', '', text, flags=re.S | re.I)
                text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text))
                assert ('Northbound trading is available today' in text or
                        'Stock Connect trading is also suspended for the day' in text or
                        'Stock Connect Northbound trading is also suspended for the day' in text or
                        '滬深股通今天亦暫停' in text)
                receipt['status'] = 'closure_notice_captured'
            else:
                receipt['status'] = 'daily_response_captured'
            text_path = root / (date + '.txt')
            text_path.write_text(text + '\n', encoding='utf-8')
            receipt['text_ref'] = file_ref(text_path)
        except Exception as exc:
            receipt.update(status='capture_failed', error_type=type(exc).__name__, error=str(exc)[:500])
        receipts.append(receipt)
        body = dict(schema='trend_northbound_notices_capture.v1', sources=receipts,
                    code_ref=file_ref(__file__), public_source_requests=len(receipts),
                    provider_api_calls=0, candidate_returns_computed=0)
        (root / 'capture.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(date, receipt['status'], flush=True)


def audit(calendar_dir, source_dir, root, notices_dir=None):
    import pandas as pd
    capture = json.loads((calendar_dir / 'capture.json').read_text(encoding='utf-8'))
    rows = []
    for source in capture['sources']:
        assert source['status'] == 'captured'
        year = source['year']
        path = Path(source['parsed_ref']['path'])
        assert file_ref(path)['sha256'] == source['parsed_ref']['sha256']
        pages = json.loads(path.read_text(encoding='utf-8'))
        annual = []
        for page in pages:
            for table in page['tables']:
                header = None
                for row in table:
                    if row[0] in list(calendar.month_abbr)[1:]:
                        header = row
                    if row[0] != 'Northbound Trading':
                        continue
                    assert header is not None
                    month = list(calendar.month_abbr).index(header[0])
                    for col, day in enumerate(header[1:], 1):
                        if not day:
                            continue
                        date = pd.Timestamp(year=year, month=month, day=int(day))
                        # The 2023 footnote explicitly defines H-1 as a trading day.
                        assert row[col] in ['', 'Closed', 'H-1'], (year, date, row[col])
                        annual.append(dict(trade_date=date.strftime('%Y%m%d'),
                                           calendar_text=row[col], planned_open=row[col] != 'Closed',
                                           page=page['page'], source_ref=source['raw_ref']))
        index = pd.DatetimeIndex(pd.to_datetime([r['trade_date'] for r in annual]))
        assert index.is_unique
        assert index.equals(pd.bdate_range(f'{year}-01-01', f'{year}-12-31'))
        rows.extend(annual)
    calendar_by_date = {r['trade_date']: r for r in rows}
    source_path = source_dir / 'original-source.parquet'
    raw = pd.read_parquet(source_path)
    for c in ['north_money', 'hgt', 'sgt']:
        raw[c] = pd.to_numeric(raw[c], errors='coerce')
    numeric = raw[raw.north_money.notna()].set_index('trade_date')
    first, last = raw.trade_date.min(), raw.trade_date.max()
    weather = {}
    if notices_dir:
        notice_capture = json.loads((notices_dir / 'capture.json').read_text(encoding='utf-8'))
        for source in notice_capture['sources']:
            if source['kind'] == 'closure' and source['status'] == 'closure_notice_captured':
                assert file_ref(source['raw_ref']['path'])['sha256'] == source['raw_ref']['sha256']
                weather[source['date']] = source
    planned_missing = [r for r in rows if first <= r['trade_date'] <= last and
               r['planned_open'] and r['trade_date'] not in numeric.index]
    missing = [r for r in planned_missing if r['trade_date'] not in weather]
    records = lambda frame: json.loads(frame.to_json(orient='records', date_format='iso'))
    on_closed = [dict(source_row=r, calendar=calendar_by_date[r['trade_date']])
                 for r in records(numeric.reset_index())
                 if not calendar_by_date[r['trade_date']]['planned_open']]
    nulls = [dict(source_row=r, calendar=calendar_by_date[r['trade_date']])
             for r in records(raw[raw.north_money.isna()])]
    assert all(not r['calendar']['planned_open'] for r in nulls)
    nonadditive = records(raw[(raw.north_money - raw.hgt - raw.sgt).abs().gt(.001)])
    daily_checks = []
    if notices_dir:
        for source in notice_capture['sources']:
            if source['kind'] != 'daily' or source['status'] != 'daily_response_captured':
                continue
            daily_path = Path(source['raw_ref']['path'])
            assert file_ref(daily_path)['sha256'] == source['raw_ref']['sha256']
            text = daily_path.read_text(encoding='utf-8-sig')
            daily = json.loads(text[text.index('['):].strip().removesuffix(';'))
            matched = {}
            observed = raw.set_index('trade_date').loc[source['date']]
            for market in daily:
                key = {'SSE Northbound': 'hgt', 'SZSE Northbound': 'sgt'}.get(market['market'])
                if key is None:
                    continue
                table = market['content'][0]['table']
                fields = dict(zip(table['schema'][0], [v['td'][0][0] for v in table['tr']]))
                assert 'Buy Turnover' not in fields and 'Sell Turnover' not in fields
                turnover = float(fields['Total Turnover'].replace(',', ''))
                matched[key] = dict(exchange_total_turnover=turnover, database_value=float(observed[key]),
                                    difference=float(observed[key]) - turnover)
            assert set(matched) == {'hgt', 'sgt'}
            total = sum(r['exchange_total_turnover'] for r in matched.values())
            daily_checks.append(dict(date=source['date'], source=source, markets=matched,
                                     database_north_money=float(observed.north_money),
                                     exchange_total_turnover_sum=total,
                                     difference=float(observed.north_money) - total,
                                     conclusion='Database hgt/sgt/north_money match exchange TOTAL TURNOVER on this date, not net purchases.'))
    north = json.loads((source_dir / 'preparation.json').read_text(encoding='utf-8'))
    cohorts = []
    for cohort in north['cohorts']:
        start = cohort['source_metadata']['query_start_date']
        end = cohort['source_metadata']['query_end_date']
        cohorts.append(dict(cohort_id=cohort['cohort_id'], actual_native_query_start=start, end=end,
                            unexplained_open_dates=[r['trade_date'] for r in missing if start <= r['trade_date'] <= end],
                            numeric_closed_dates=[r['source_row']['trade_date'] for r in on_closed if start <= r['source_row']['trade_date'] <= end],
                            nonadditive_dates=[r['trade_date'] for r in nonadditive if start <= r['trade_date'] <= end],
                            disclosure_change_in_query=end >= '20240819', source_admitted=False))
    body = dict(schema='trend_northbound_calendar_audit.v1', status='prepared_not_admitted',
                code_ref=file_ref(__file__), calendar_capture_ref=file_ref(calendar_dir / 'capture.json'),
                source_ref=file_ref(source_path), calendar_rows=rows,
                weather_closures=weather, planned_missing=planned_missing,
                dated_exchange_turnover_checks=daily_checks,
                missing_on_planned_open=missing, numeric_on_planned_closed=on_closed,
                null_observations=nulls, nonadditive_observations=nonadditive, cohorts=cohorts,
                provider_api_calls=0, public_source_requests=0, candidate_returns_computed=0,
                boundary='Annual calendars describe planned days. Unscheduled weather closures need dated exchange notices. '
                'No missing observation is replaced by zero. Historic zeros on planned closed dates are preserved as source defects, '
                'and query warmup periods are included in qualification. Calendar availability does not certify historical data vintage or net-flow semantics.')
    (root / 'audit.json').write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps(dict(missing_open_dates=[r['trade_date'] for r in missing],
                          numeric_closed_dates=[r['source_row'] for r in on_closed],
                          null_dates=[r['source_row']['trade_date'] for r in nulls],
                          nonadditive=nonadditive), default=str, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--calendar-dir')
    parser.add_argument('--source-dir')
    parser.add_argument('--notices', action='store_true')
    parser.add_argument('--notices-dir')
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    if args.notices:
        notices(root)
        return
    if args.calendar_dir:
        assert args.source_dir
        audit(Path(args.calendar_dir), Path(args.source_dir), root,
              Path(args.notices_dir) if args.notices_dir else None)
        return
    import pdfplumber
    receipts = []
    base = ('https://www.hkex.com.hk/-/media/HKEX-Market/Mutual-Market/Stock-Connect/'
            'Reference-Materials/Trading-Hour%2C-Trading-and-Settlement-Calendar/')
    for year in range(2019, 2027):
        url = base + f'{year}-Calendar_pdf_e.pdf'
        receipt = dict(year=year, url=url, requested_at=datetime.now(timezone.utc).isoformat())
        try:
            with urlopen(url, timeout=25) as response:
                receipt['http_status'] = response.status
                content = response.read()
            path = root / f'{year}.pdf'
            path.write_bytes(content)
            receipt['raw_ref'] = file_ref(path)
            assert content.startswith(b'%PDF'), 'response is not PDF'
            with pdfplumber.open(path) as pdf:
                pages = [dict(page=i, text=p.extract_text(), tables=p.extract_tables())
                         for i, p in enumerate(pdf.pages, 1)]
            parsed = root / f'{year}.json'
            parsed.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            receipt.update(status='captured', parsed_ref=file_ref(parsed), pages=len(pages))
        except Exception as exc:
            receipt.update(status='capture_failed', error_type=type(exc).__name__, error=str(exc)[:500])
        receipts.append(receipt)
        body = dict(schema='trend_northbound_calendar_capture.v1', sources=receipts,
                    code_ref=file_ref(__file__), public_source_requests=len(receipts),
                    provider_api_calls=0, candidate_returns_computed=0)
        (root / 'capture.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(year, receipt['status'], flush=True)


if __name__ == '__main__':
    main()
