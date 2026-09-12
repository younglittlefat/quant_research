"""Resolve captured exchange notices into explicitly evidenced halt intervals."""
from collections import Counter
from pathlib import Path
import argparse
import json
import re
import shutil

import pandas as pd

from trend_history_public_capture import ref
from trend_early_definitions import read_reference


def normalized(path):
    return re.sub(r'\s+', '', Path(path).read_text(encoding='utf-8'))


def day(value):
    parts = re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日', value).groups()
    return '-'.join([parts[0], parts[1].zfill(2), parts[2].zfill(2)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    shutil.copyfile(__file__, root / Path(__file__).name)
    base = Path(__file__).resolve().parents[1] / 'artifacts/trend-history-capital-v1/input-preparation'
    index_path = base / 'exchange-halt-index-v1/index.json'
    index = json.loads(index_path.read_text(encoding='utf-8'))
    captured = {}
    for pattern in ['etf-extra-halts-*/capture.json', 'exchange-halt-documents-*/capture.json',
                    'etf-meeting-capture-*/capture.json']:
        for path in sorted(base.glob(pattern)):
            for record in json.loads(path.read_text(encoding='utf-8'))['records']:
                if record['status'] == 'captured' and record.get('text_ref'):
                    for key in ['raw_ref', 'text_ref']:
                        assert ref(record[key]['path']) == record[key]
                    captured[record['url']] = dict(capture_ref=ref(path), **record)
    documents, events, decisions = {}, {}, []

    def document(record):
        digest = record['raw_ref']['sha256']
        if digest not in documents:
            target = root / 'proofs' / (digest + '.pdf')
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(record['raw_ref']['path'], target)
            documents[digest] = dict(receipt=record, preserved_ref=ref(target))
        return digest

    def proof_named(name):
        matches = [r for r in captured.values() if Path(r['url']).name == name]
        assert matches, name
        assert len({r['raw_ref']['sha256'] for r in matches}) == 1
        return matches[0]

    def add(code, date, kind, records, basis):
        symbol = code if '.' in code else code + ('.SH' if code.startswith('5') else '.SZ')
        key = (symbol, date, kind)
        if key not in events:
            events[key] = dict(symbol=symbol, date=date, kind=kind,
                               start='13:00' if kind == 'afternoon_to_close' else '09:30',
                               end='10:30' if kind == 'opening_hour' else '15:00',
                               evidence=[], basis=[])
        events[key]['evidence'] = sorted(set(events[key]['evidence']) | {document(r) for r in records})
        if basis not in events[key]['basis']:
            events[key]['basis'].append(basis)

    # These notices start or resolve intervals whose end is in another document.
    linked = {'159561': ['2025-01-10', '2025-01-13'], '159612': ['2025-01-10', '2025-01-13'],
              '159876': ['2022-02-14'], '159901': ['2021-03-10'], '159915': ['2021-02-08'],
              '159948': ['2023-05-31', '2023-10-12'], '510190': ['2023-02-23', '2023-03-03']}
    date_pattern = r'(\d{4}年\d{1,2}月\d{1,2}日)'
    for row in index['matches']:
        record = captured[row['url']]
        text = normalized(record['text_ref']['path'])
        assert len(row['codes']) == 1
        code = row['codes'][0]
        decision = dict(code=code, announcement_date=row['date'][:10], url=row['url'],
                        evidence=document(record))
        match = re.search(r'(?:将于|将自)' + date_pattern +
                          r'(?:上午)?开市起(?:至当日10[:：]30停牌|停牌[,，]自\1(?:上午)?10[:：]30起复牌)', text)
        full = re.search(r'本基金(?:将)?于' + date_pattern + r'开市起停牌至收市', text)
        afternoon = re.search(r'本基金于' + date_pattern + r'13时00分至收市实施临时停牌', text)
        if match:
            date = day(match[1])
            add(code, date, 'opening_hour', [record], match[0])
            decision.update(kind='opening_hour', effective_date=date, matched_clause=match[0])
        elif full:
            date = day(full[1])
            add(code, date, 'full_session', [record], full[0])
            decision.update(kind='full_session', effective_date=date, matched_clause=full[0])
        elif afternoon:
            date = day(afternoon[1])
            add(code, date, 'afternoon_to_close', [record], afternoon[0])
            decision.update(kind='afternoon_to_close', effective_date=date, matched_clause=afternoon[0])
        else:
            assert row['date'][:10] in linked.get(code, []), (code, row['date'], row['url'])
            decision['kind'] = 'linked_interval_document'
        decisions.append(decision)

    for code in ['159561', '159612']:
        records = [captured[r['url']] for r in index['matches']
                   if r['codes'] == [code] and r['date'][:10] in ['2025-01-10', '2025-01-13']]
        assert len(records) == 2
        assert any('2025年1月13日开市起复牌' in normalized(r['text_ref']['path']) for r in records)
        add(code, '2025-01-10', 'full_session', records, 'Halt at January 10 open; resume January 13 open; intervening dates are weekend.')

    receipts = read_reference(json.loads((base.parent.parent / 'trend-continuous-v1/source-probe-latest.json').read_text(encoding='utf-8'))['receipts_ref'])
    calendar_record = next(r for r in receipts if r['id'] == 'calendar')
    cal = pd.read_parquet(calendar_record['data_ref']['path'])
    sessions = set(pd.to_datetime(cal.loc[cal.is_open.eq(1), 'cal_date']).dt.strftime('%Y-%m-%d'))
    records = [captured[r['url']] for r in index['matches'] if r['codes'] == ['510190']]
    assert len(records) == 2
    assert any('（2023年2月23日）进入调仓期，调仓期内基金停牌' in normalized(r['text_ref']['path']) for r in records)
    assert any('2023年3月3日在上海证券交易所恢复交易' in normalized(r['text_ref']['path']) for r in records)
    for date in sorted(s for s in sessions if '2023-02-23' <= s < '2023-03-03'):
        add('510190', date, 'full_session', records, 'Contract conversion halt from February 23, resumed March 3.')

    # The first meeting notice and the result supply dates absent from halt-title searches.
    meetings = [
        ('159876', '2022-01-14', 'opening_hour', '8198ef77-cab8-49c5-8034-88cf7949c9a1.PDF', '（2022年1月14日）开市起停牌至当日10:30'),
        ('159876', '2022-02-14', 'full_session', '06bc03ec-acbd-4ad5-a136-e3c27e12405c.PDF', '自2022年2月14日开市起停牌，将于本公告发布日10:30起复牌'),
        ('159876', '2022-02-15', 'opening_hour', '06bc03ec-acbd-4ad5-a136-e3c27e12405c.PDF', '自2022年2月14日开市起停牌，将于本公告发布日10:30起复牌'),
        ('159901', '2021-01-19', 'opening_hour', 'f9d9941a-9e17-4a85-bfed-9e4ef85acfa7.PDF', '（2021年1月19日）开市起至当日10点30分停牌'),
        ('159901', '2021-03-10', 'full_session', '69dfb6c5-0b1c-47aa-a93b-8362f2c46997.PDF', '（2021年3月11日）上午10：30复牌'),
        ('159901', '2021-03-11', 'opening_hour', '69dfb6c5-0b1c-47aa-a93b-8362f2c46997.PDF', '（2021年3月11日）上午10：30复牌'),
        ('159915', '2020-12-16', 'opening_hour', '95be85f1-e6ae-48bd-b629-4a12cc972b00.PDF', '（2020年12月16日）开市起至当日10点30分停牌'),
    ]
    for code, date, kind, name, clause in meetings:
        record = proof_named(name)
        assert clause in normalized(record['text_ref']['path']), (code, date, clause)
        add(code, date, kind, [record], clause)

    preparation_path = base / 'etf-source-repair-v2/preparation.json'
    preparation = json.loads(preparation_path.read_text(encoding='utf-8'))
    # Existing reviewed meeting and split events retain their exact original evidence.
    prior_projection = pd.read_parquet(preparation['quotes_ref']['path'])
    for _, row in prior_projection.loc[prior_projection.full_session_halt | prior_projection.opening_halt].iterrows():
        date = str(pd.Timestamp(row['trade_date']).date())
        kind = 'full_session' if row['full_session_halt'] else 'opening_hour'
        key = (row['ts_code'], date, kind)
        assert key not in events
        events[key] = dict(symbol=row['ts_code'], date=date, kind=kind, start='09:30',
                           end='15:00' if kind == 'full_session' else '10:30',
                           prior_preparation_ref=ref(preparation_path), evidence=[],
                           basis=['Previously reviewed source projection, including issuer share ratios where applicable.'])
    result = sorted(events.values(), key=lambda r: (r['symbol'], r['date'], r['start']))
    assert all(r['date'] in sessions for r in result)
    assert len({(r['symbol'], r['date']) for r in result}) == len(result)
    body = dict(schema='trend_evidenced_halt_intervals.v1', source_admitted=False,
                code_ref=ref(__file__), index_ref=ref(index_path), calendar_ref=calendar_record['data_ref'],
                prior_preparation_ref=ref(preparation_path), documents=documents,
                title_match_decisions=decisions, events=result, candidate_returns_computed=0,
                boundary='Exact known intervals, not a certificate of exhaustive halt coverage or first-publication vintages. '
                'Conditional future halts are not treated as actual. Afternoon halts allow opening execution; '
                'opening halts preserve actual closing observations. 510190 on 2022-03-02 remains unexplained.')
    (root / 'events.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(documents=len(documents), decisions=len(decisions), events=len(result),
                         by_kind=Counter(r['kind'] for r in result), by_symbol=Counter(r['symbol'] for r in result)), ensure_ascii=False))


if __name__ == '__main__':
    main()
