"""Bounded original-issuer action proof acquisition for the selected early pool."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode
import json
import os
import subprocess
import sys
import time
import urllib.request

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
TRIAL = 'TREND-HISTORY-ACTIONS-36'
NATIVE = 'D:/miniconda3/envs/backtesting/python.exe'
PUBLIC = ROOT / 'tools/trend_history_public_capture.py'


def sse_query(name, title, code=''):
    params = {'isPagination': 'true', 'pageHelp.pageSize': 1000, 'pageHelp.pageNo': 1,
              'pageHelp.beginPage': 1, 'pageHelp.cacheSize': 1, 'pageHelp.endPage': 1,
              'type': 'inParams', 'sqlId': 'COMMON_PL_JJXX_JJGG_NEW_L', 'TITLE': title,
              'SECURITY_CODE': code, 'BULLETIN_TYPE': '', 'START_DATE': '2020-08-13',
              'END_DATE': '2026-09-08', 'DATE_DESC': 1}
    return dict(id=name, url='https://query.sse.com.cn/commonQuery.do?' + urlencode(params),
                headers={'Referer': 'https://www.sse.com.cn/disclosure/fund/announcement/'})


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    assert state['lease'] is None and TRIAL not in state['trials']
    previous = read_json(OUT / 'source-extension35-latest.json')
    original = read_json(verify_ref(previous['receipts_ref'], ROOT))
    symbols = read_json(OUT / 'source-extension35-request-plan.json')['symbols']
    symbol_codes = {s.split('.')[0] for s in symbols}
    retries = [{k: r[k] for k in ['id', 'endpoint', 'points', 'cap', 'params']}
               for r in original if r['status'] == 'failed']
    assert len(retries) == 4
    queries = []
    for index, term in enumerate(['拆分', '折算']):
        queries.append(sse_query('sse-share-' + str(index) + '.json', term))
        queries.append(dict(id='szse-share-' + str(index) + '.json',
            url='https://www.szse.cn/api/disc/announcement/annList', method='POST',
            headers={'Referer': 'https://www.szse.cn/disclosure/fund/notice/index.html'},
            json={'seDate': ['2020-08-13', '2026-09-08'], 'searchKey': [term],
                  'stock': [s.split('.')[0] for s in symbols if s.endswith('.SZ')],
                  'channelCode': ['fundinfoNotice_disc'], 'pageSize': 50, 'pageNum': 1}))
    for code in ['512040', '512930', '515100']:
        for index, term in enumerate(['收益分配', '分红']):
            queries.append(sse_query('sse-cash-' + code + '-' + str(index) + '.json', term, code))
    plan = dict(previous_receipts_ref=previous['receipts_ref'], selected_symbols=symbols,
                retries=retries, initial_public_queries=queries, maximum_total_requests=200,
                public_child_rule='Complete SZSE pages when needed, then deduplicate exact returned attachment URLs for the frozen33 codes. Download only share-action or dividend title matches from these official exchange responses. Freeze each child manifest before requests. Stop before the200-request cap; do not claim exhaustive source coverage.',
                dependencies=[ref(PUBLIC)], candidate_returns_computed=0)
    plan_path = OUT / 'action-source36-request-plan.json'
    if plan_path.exists():
        assert read_json(plan_path) == plan
    else:
        write_json(plan_path, plan)
    ledger.plan(dict(trial_id=TRIAL, direction_id='trend-selected-historical-source-correction',
        kind='diagnostic', stage='source_check', source_acquisition_parent='TREND-HISTORY-SOURCE-35',
        source_continuation_reason='Retry only4 individually failed transport requests within a completed acquisition and obtain primary action evidence for returned early-pool factors/dividends.',
        source_continuation_refs=[previous['bundle'], previous['receipts_ref'], ref(OUT / 'source36-registration-v1/failure.json')],
        window={'start': '2020-08-13', 'end': '2026-09-08'}, diagnostic_code_ref=ref(__file__),
        data_refs=[ref(plan_path), ref(PUBLIC)], network_requests_ref=ref(plan_path),
        resources={'seconds': 3600., 'data_calls': 200, 'storage_bytes': 1073741824},
        diagnostic_question='Which issuer share multipliers, ex-dates, cash entitlements and halt intervals explain the selected early-pool raw source changes?',
        expected='Failed transports recover or remain failed explicitly; exact primary announcements distinguish issuer share ratios from provider factor adjustments.',
        falsifier='No issuer evidence, unresolved cap/page count, transport failure or contradictory dates prevents that event from source admission.',
        memory_application='Retain the4 T35 failures, prior wrong factor/share equivalence, no-fake-open boundary and all historical selection/control restrictions. No new candidate NAV.'))
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    root = OUT / TRIAL / lease['token']
    root.mkdir(parents=True)
    write_json(root / 'request-plan.json', plan)
    started = time.perf_counter()
    calls = 0
    receipts = []
    token = os.environ.get('TUSHARE_TOKEN', '').strip()
    if not token:
        token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
    for item in retries:
        calls += 1
        record = dict(**item, requested_at=datetime.now(timezone.utc).isoformat())
        try:
            payload = json.dumps(dict(api_name=item['endpoint'], token=token, params=item['params'], fields='')).encode('utf-8')
            request = urllib.request.Request('https://api.tushare.pro', data=payload,
                                             headers={'Content-Type': 'application/json'}, method='POST')
            with urllib.request.urlopen(request, timeout=25) as response:
                value = json.loads(response.read().decode('utf-8'))
            record['provider_code'] = value.get('code')
            assert value.get('code') == 0
            frame = pd.DataFrame(value['data']['items'], columns=value['data']['fields'])
            path = root / (item['id'] + '.parquet')
            frame.to_parquet(path, index=False)
            record.update(status='cap_hit' if len(frame) >= item['cap'] else 'returned', rows=len(frame), data_ref=ref(path))
        except Exception as exc:
            record.update(status='failed', error_type=type(exc).__name__)
        receipts.append(record)
        write_json(root / 'provider-retry-receipts.json', receipts)
        print(json.dumps({k: record[k] for k in ['id', 'status']}), flush=True)
        ledger.heartbeat(lease['token'], lease_seconds=3600)

    captures = []

    def capture(items, name):
        nonlocal calls
        assert calls + len(items) <= plan['maximum_total_requests']
        manifest = root / (name + '-manifest.json')
        write_json(manifest, items)
        output = root / name
        subprocess.run([NATIVE, str(PUBLIC), '--manifest', str(manifest), '--out', str(output)],
                       cwd=ROOT, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        result = read_json(output / 'capture.json')
        assert len(result['records']) == len(items)
        calls += len(items)
        captures.append(ref(output / 'capture.json'))
        ledger.heartbeat(lease['token'], lease_seconds=3600)
        return result['records']

    first = capture(queries, 'initial-queries')
    missing_queries = [r for r in first if r['status'] != 'captured']
    rows = []
    coverage = []
    for item in first:
        if item['status'] != 'captured':
            continue
        value = read_json(item['raw_ref']['path'])
        if item['id'].startswith('sse-'):
            assert value['pageHelp']['total'] == len(value['result']) < 1000
            coverage.append(dict(id=item['id'], total=len(value['result']), complete=True))
            rows.extend(dict(code=r['SECURITY_CODE'], title=r['TITLE'], date=r['SSEDATE'],
                             url='https://www.sse.com.cn' + r['URL'], original=r)
                        for r in value['result'] if r['SECURITY_CODE'] in symbol_codes)
        else:
            records = value['data']
            page_count = (value['announceCount'] + 49) // 50
            extra = []
            for page in range(2, page_count + 1):
                entry = {k: v for k, v in item.items() if k in ['id', 'url', 'method', 'headers', 'json']}
                entry['id'] = item['id'].removesuffix('.json') + '-page' + str(page) + '.json'
                entry['json'] = dict(entry['json'], pageNum=page)
                extra.append(entry)
            if extra:
                more = capture(extra, item['id'].removesuffix('.json') + '-pages')
                assert all(r['status'] == 'captured' for r in more)
                for record in more:
                    page = read_json(record['raw_ref']['path'])
                    assert page['announceCount'] == value['announceCount']
                    records += page['data']
            assert len(records) == len({r['id'] for r in records}) == value['announceCount']
            coverage.append(dict(id=item['id'], total=len(records), complete=True, pages=max(1, page_count)))
            for row in records:
                assert len(row['secCode']) == 1 and row['secCode'][0] in symbol_codes
                rows.append(dict(code=row['secCode'][0], title=row['title'], date=row['publishTime'],
                                 url='https://disc.static.szse.cn' + row['attachPath'], original=row))
    unique = list({r['url']: r for r in rows}.values())
    documents = [dict(id=sha256(r['url'].encode()).hexdigest() + '.pdf', url=r['url'], source_record=r)
                 for r in unique]
    document_receipts = capture(documents, 'action-documents') if documents else []
    combined = {r['id']: r for r in original}
    combined.update({r['id']: r for r in receipts})
    write_json(root / 'combined-receipts.json', list(combined.values()))
    finding = dict(status='action_sources_captured_not_admitted', provider_requests=len(receipts),
                   public_requests=calls - len(receipts), total_requests=calls,
                   provider_failures=sum(r['status'] != 'returned' for r in receipts),
                   missing_query_ids=[r['id'] for r in missing_queries], query_coverage=coverage,
                   primary_document_matches=len(unique), primary_documents_captured=sum(r['status'] == 'captured' for r in document_receipts),
                   source_records=unique, capture_refs=captures, candidate_returns_computed=0)
    write_json(root / 'result.json', finding)
    bundle = ledger.store.freeze_tree(root)
    ledger.finish(lease['token'], outcome={'finding': finding, 'evidence_refs': [bundle, ref(root / 'combined-receipts.json')]},
        usage=dict(seconds=time.perf_counter() - started, data_calls=calls, storage_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
        reflection=dict(observed=f"Retried{len(receipts)} failed provider calls and captured{finding['primary_documents_captured']} of{len(unique)} selected action announcements.",
            explanation='Issuer action parameters still require date/ratio/halt reconciliation; successful text retrieval alone is not execution admission. All initial and retry failures remain in their own receipts.',
            next_action='Review actual issuer action terms and reconcile all95 selected ETF/LOF sources, then admit corrected Base and funded execution interfaces.',
            memory_application='Preserve source35 transport failures, prior share/factor mismatch and original announcement/clock limits. No tuning or new independent sample.',
            failure_boundary='Missing query/document bytes or contradictory issuer terms keep affected sources unqualified; no candidate return computed.'))
    write_json(OUT / 'action-source36-latest.json', dict(root=str(root), bundle=bundle, finding=finding,
                                                       receipts_ref=ref(root / 'combined-receipts.json')))
    print(json.dumps({k: finding[k] for k in ['status', 'provider_requests', 'public_requests', 'provider_failures', 'missing_query_ids', 'primary_document_matches', 'primary_documents_captured']}), flush=True)


if __name__ == '__main__':
    main()
