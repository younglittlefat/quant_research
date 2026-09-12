"""Freeze public exchange announcement matches and a missing-document manifest."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil

from trend_history_public_capture import ref


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    base = Path(__file__).resolve().parents[1] / 'artifacts/trend-history-capital-v1/input-preparation'
    inventory = base / 'etf-suspension-inventory-v1/inventory.json'
    symbols = {s.split('.')[0] for s in json.loads(inventory.read_text(encoding='utf-8'))['symbols']}
    refs, rows, coverage = [], [], []
    for term in range(3):
        path = base / 'etf-extra-halts-v11' / f'sse-all-halts-{term}.json'
        value = json.loads(path.read_text(encoding='utf-8'))
        assert value['pageHelp']['total'] == len(value['result']) < 1000
        assert value['result'] == value['pageHelp']['data']
        refs.append(ref(path))
        coverage.append(dict(exchange='SSE', term_index=term, announced_total=value['pageHelp']['total'], returned=len(value['result'])))
        rows += [dict(exchange='SSE', codes=[r['SECURITY_CODE']], title=r['TITLE'], date=r['SSEDATE'],
                      url='https://www.sse.com.cn' + r['URL'], original=r)
                 for r in value['result'] if r['SECURITY_CODE'] in symbols]
    for term in range(3):
        paths = [base / 'etf-extra-halts-v17' / f'szse-all-halts-{term}.json']
        if term == 0:
            paths += [base / 'etf-extra-halts-v18' / f'szse-all-halts-0-page{page}.json' for page in [2, 3]]
        pages = [json.loads(p.read_text(encoding='utf-8')) for p in paths]
        refs.extend(ref(p) for p in paths)
        records = [r for p in pages for r in p['data']]
        total = pages[0]['announceCount']
        assert all(p['announceCount'] == total for p in pages)
        assert len(records) == len({r['id'] for r in records}) == total
        assert all(set(r['secCode']) <= symbols for r in records)
        coverage.append(dict(exchange='SZSE', term_index=term, announced_total=total, returned=len(records), pages=len(pages)))
        rows += [dict(exchange='SZSE', codes=r['secCode'], title=r['title'], date=r['publishTime'],
                      url='https://disc.static.szse.cn' + r['attachPath'], original=r) for r in records]
    unique = {r['url']: r for r in rows}
    excluded = [r for r in unique.values() if '估值' in r['title']]
    matches = [r for r in unique.values() if '估值' not in r['title']]
    captured = {}
    for path in sorted(base.glob('etf-extra-halts-*/capture.json')):
        for record in json.loads(path.read_text(encoding='utf-8'))['records']:
            if record['status'] == 'captured' and record.get('pages'):
                assert ref(record['raw_ref']['path']) == record['raw_ref']
                captured[record['url']] = dict(capture_ref=ref(path), record=record)
    requests = []
    for row in matches:
        if row['url'] in captured:
            row['captured'] = captured[row['url']]
        else:
            requests.append(dict(id=Path(row['url']).name, url=row['url'], exchange=row['exchange'],
                                 source_record=row['original']))
    assert len({r['id'] for r in requests}) == len(requests)
    body = dict(schema='trend_exchange_halt_index.v1', source_refs=refs, inventory_ref=ref(inventory),
                coverage=coverage, matches=matches, excluded_holding_valuation_not_fund_halt=excluded,
                source_admitted=False, candidate_returns_computed=0, code_ref=ref(__file__),
                boundary='All pages of three explicit title searches, within the frozen 95-symbol scope. '
                'A title match is not an executed halt: inspect exact effective date and interval in the document. '
                'Absence from these title searches cannot certify absence of halts disclosed only inside other announcements.')
    (root / 'index.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (root / 'missing-documents.json').write_text(json.dumps(requests, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    shutil.copyfile(__file__, root / Path(__file__).name)
    print(json.dumps(dict(coverage=coverage, matches=len(matches), excluded=len(excluded), missing_documents=len(requests),
                         by_code=Counter(s for r in matches for s in r['codes'])), ensure_ascii=False))


if __name__ == '__main__':
    main()
