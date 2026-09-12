"""Registered bounded acquisition of missing recent block/holder events."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import time
import urllib.request

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-next'
TRIAL = 'TREND-HISTORY-RECENT-EVENT-SOURCE-39'
DIRECTION = 'trend-selected-recent-event-source-extension'
CAPS = {'block_trade': 1000, 'stk_holdertrade': 3000}
FIELDS = {'block_trade': ['ts_code', 'trade_date', 'price', 'vol', 'amount', 'buyer', 'seller'],
          'stk_holdertrade': ['ts_code', 'ann_date', 'holder_name', 'holder_type', 'in_de', 'change_vol', 'change_ratio',
                              'after_share', 'after_ratio', 'avg_price', 'total_share', 'begin_date', 'close_date']}
MAX_CALLS = 400


def intervals(start, end):
    day, final = pd.Timestamp(start), pd.Timestamp(end)
    result = []
    while day <= final:
        last = min(day + pd.offsets.MonthEnd(0), final)
        result.append((day.strftime('%Y%m%d'), last.strftime('%Y%m%d')))
        day = last + pd.Timedelta(days=1)
    return result


def fetch(item, token):
    payload = json.dumps(dict(api_name=item['endpoint'], token=token, params=item['params'],
                              fields=','.join(FIELDS[item['endpoint']]))).encode('utf-8')
    request = urllib.request.Request('https://api.tushare.pro', data=payload,
                                    headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode('utf-8'))
    if data.get('code') != 0:
        return None, data.get('code')
    return pd.DataFrame(data['data']['items'], columns=data['data']['fields']), 0


def main():
    import subprocess
    import sys
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'], 'inspect current source trial before acquiring')
    mandate = deepcopy(ledger.mandate(state))
    snapshot_ref = ref(PREP / 'event-source-snapshot-v1/snapshot.json')
    snapshot = read_json(verify_ref(snapshot_ref, ROOT))
    metadata_ref = ref(PREP / 'recent-source-inventory-v2/inventory.json')
    source_inputs = [snapshot_ref, metadata_ref, ref(__file__)]
    requests = []
    for endpoint, start in [('block_trade', '20260414'), ('stk_holdertrade', '20260415')]:
        for begin, end in intervals(start, '20260908'):
            requests.append(dict(endpoint=endpoint, params=dict(start_date=begin, end_date=end),
                                 cap=CAPS[endpoint], parent=None, attempt=1))
    plan = dict(requests=requests, max_provider_calls=MAX_CALLS, metadata_documentation_queries_charged=2,
        docs=[dict(url='https://tushare.pro/document/2?doc_id=161', endpoint='block_trade', maximum_rows=1000),
              dict(url='https://tushare.pro/document/2?doc_id=175', endpoint='stk_holdertrade', maximum_rows=3000)],
        end_date='20260908', snapshot_ref=snapshot_ref, fields=FIELDS,
        splitting='If a response reaches its documented row cap, keep its raw receipt and split the date interval into two disjoint halves. A capped single day remains unresolved.',
        failures='Retain every failed request; one retry per interval. Never treat an error or cap hit as zero events.',
        materialization='Capture raw source files in the research output only; no production database or provider-cache writes.',
        boundary='Original I09 transformations and state rules must be replayed separately and reconciled with frozen old features before recent candidate accounts.')
    plan_path = PREP / 'recent-event-request-plan-v1.json'
    require(not plan_path.exists(), 'recent source request plan already frozen')
    write_json(plan_path, plan)
    searched = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'trend_following', '--query', 'event source', '--limit', '4'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    search_path = PREP / 'recent-event-source-history-v1.json'
    write_json(search_path, json.loads(searched.stdout))
    ledger.direction(dict(direction_id=DIRECTION, mechanism='Extend the selected original event-input horizon without changing historical formulas',
        difference='Actual source inventory shows block events stopping20260413 and holder-query coverage stopping20260414; capture only their missing recent tail for the same selected definitions.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='backfillable', first_falsifier='Failed or row-capped dates remain unqualified and cannot enter a zero-event recent signal.',
        priority_reason='The user selected all17 original cohorts, including recent periods outside historical source coverage.',
        memory_query='event source', memory_application='Retain original first-vintage, next-open availability-mask and causal-control failures. Acquisition does not qualify efficacy or replace unavailable observations with zeros.',
        history_refs=[ref(search_path), ref(plan_path), *source_inputs],
        reopening=dict(reason='Continue the same678-definition capital retest by preparing its selected missing source intervals; no new economic mechanism.',
                       evidence_refs=[mandate['requirements_ref'], *source_inputs])))
    ledger.decide(dict(mode='focused', direction_id=DIRECTION, reason='Complete known recent source gaps before extending the original event formulas.',
        next_action='Capture bounded block/holder intervals, preserve every cap/error/empty result, archive the snapshot and exact request coverage.'))
    ledger.plan(dict(trial_id=TRIAL, direction_id=DIRECTION, kind='diagnostic', stage='source_check',
        diagnostic_code_ref=ref(__file__), network_requests_ref=ref(plan_path),
        window=dict(start='2026-04-14', end='2026-09-08'), data_refs=[ref(plan_path), ref(search_path), *source_inputs],
        diagnostic_question='Can the exact missing recent block and holder event intervals be frozen with complete uncapped provider-query coverage?',
        resources=dict(seconds=7200., data_calls=MAX_CALLS + 2, storage_bytes=2147483648),
        expected='All leaf intervals return complete date-bounded raw events; original market and mapping rows are preserved in one read-only snapshot.',
        falsifier='Permission/error/cap/date/schema failure leaves explicit missing coverage and prevents that source from admission.',
        memory_application='Known source-preparation work for existing formulas, with two primary-documentation queries charged; no candidate NAV, tuning, new OOS or budget reset.'))
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    root = OUT / TRIAL / lease['token']
    root.mkdir(parents=True)
    started = time.perf_counter()
    receipts, pending, leaves = [], deepcopy(requests), []
    try:
        write_json(root / 'request-plan.json', plan)
        preparation_bundle = ledger.store.freeze_tree(PREP)
        preparation_bytes = sum(p.stat().st_size for p in PREP.rglob('*') if p.is_file())
        token = os.environ.get('TUSHARE_TOKEN', '').strip()
        if not token:
            token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
        require(bool(token), 'existing provider credential is unavailable')
        while pending and len(receipts) < MAX_CALLS:
            item = pending.pop(0)
            number = len(receipts) + 1
            record = dict(item, number=number, requested_at=datetime.now(timezone.utc).isoformat())
            try:
                frame, code = fetch(item, token)
                record['provider_code'] = code
                require(code == 0, 'provider returned an error code')
                path = root / (f'{number:03d}-' + item['endpoint'] + '.parquet')
                frame.to_parquet(path, index=False)
                record.update(rows=len(frame), data_ref=ref(path))
                require(set(FIELDS[item['endpoint']]) <= set(frame.columns), 'provider schema missing requested fields')
                date_field = 'trade_date' if item['endpoint'] == 'block_trade' else 'ann_date'
                require(frame.empty or frame[date_field].astype(str).between(item['params']['start_date'], item['params']['end_date']).all(),
                        'provider events leave requested interval')
                if len(frame) >= item['cap']:
                    record['status'] = 'cap_hit'
                    begin, end = [pd.Timestamp(item['params'][k]) for k in ['start_date', 'end_date']]
                    if begin < end:
                        middle = begin + pd.Timedelta(days=(end - begin).days // 2)
                        for a, b in [(begin, middle), (middle + pd.Timedelta(days=1), end)]:
                            pending.append(dict(item, params=dict(start_date=a.strftime('%Y%m%d'), end_date=b.strftime('%Y%m%d')), parent=number, attempt=1))
                    else:
                        leaves.append(dict(record, coverage='unresolved_single_day_cap'))
                else:
                    record['status'] = 'empty' if frame.empty else 'returned'
                    leaves.append(dict(record, coverage='complete_uncapped_query'))
            except Exception as exc:
                record.update(status='failed', error_type=type(exc).__name__)
                if item['attempt'] == 1:
                    pending.append(dict(item, attempt=2, parent=number))
                else:
                    leaves.append(dict(record, coverage='unresolved_error'))
            receipts.append(record)
            write_json(root / 'receipts.json', receipts)
            write_json(root / 'leaf-coverage.json', leaves)
            ledger.heartbeat(lease['token'], lease_seconds=3600)
            print(json.dumps(dict(calls=len(receipts), pending=len(pending), endpoint=item['endpoint'], status=record['status'], rows=record.get('rows'))), flush=True)
            require(time.perf_counter() - started < 6500, 'recent acquisition exceeded frozen time budget')
            time.sleep(.2)
        combined_refs, coverage = {}, {}
        for endpoint in CAPS:
            chosen = [r for r in leaves if r['endpoint'] == endpoint and r['coverage'] == 'complete_uncapped_query']
            frames = [pd.read_parquet(verify_ref(r['data_ref'], ROOT)) for r in chosen]
            combined = pd.concat(frames, ignore_index=True).drop_duplicates() if frames else pd.DataFrame(columns=FIELDS[endpoint])
            path = root / (endpoint + '-combined.parquet')
            combined.to_parquet(path, index=False)
            combined_refs[endpoint] = ref(path)
            covered = set()
            for r in chosen:
                covered.update(pd.date_range(r['params']['start_date'], r['params']['end_date']).strftime('%Y%m%d'))
            expected_start = '20260414' if endpoint == 'block_trade' else '20260415'
            expected = set(pd.date_range(expected_start, '20260908').strftime('%Y%m%d'))
            coverage[endpoint] = dict(start=expected_start, end='20260908', rows=len(combined),
                complete_calendar_dates=len(covered), missing_calendar_dates=sorted(expected - covered),
                duplicated_query_dates=sum(len(pd.date_range(r['params']['start_date'], r['params']['end_date'])) for r in chosen) - len(covered))
            require(covered <= expected and coverage[endpoint]['duplicated_query_dates'] == 0, 'leaf interval coverage overlaps or leaves the plan')
        complete = all(not c['missing_calendar_dates'] for c in coverage.values()) and not pending
        finding = dict(status='source_acquired_not_admitted' if complete else 'incomplete_source_capture',
            provider_calls=len(receipts), documentation_queries_charged=2, candidate_returns_computed=0,
            coverage=coverage, raw_refs=combined_refs, unresolved_requests=pending,
            preparation_bundle=preparation_bundle, snapshot_ref=snapshot_ref,
            clock_boundary='Provider responses are current revisions. Original event timing, formula future-availability defects, and first-vintage restrictions remain.')
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, preparation_bundle]),
            usage=dict(seconds=time.perf_counter() - started + float(snapshot['seconds']), data_calls=len(receipts) + 2,
                storage_bytes=preparation_bytes + sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(observed='Captured the exact declared recent event-query coverage and retained every raw error, cap and empty response.',
                explanation='Read-only stock/index/event snapshots and returned provider tails are evidence for source reconciliation; they are not candidate results.',
                next_action='Rebuild the original recent event features from frozen files, prove old-formula overlap, and explicitly admit the resulting target/clock source before recent accounts.',
                memory_application='Same selected historical task; no formula tuning, production table writes, synthetic trailing zeros, new prospective sample or deployment authority.',
                failure_boundary='Any unresolved dates remain blocked. A successful response cannot prove first-release availability or repair an original look-ahead mask.'))
        write_json(OUT / 'recent-events39-latest.json', dict(root=str(root), bundle=bundle, finding=finding, receipts_ref=ref(root / 'receipts.json')))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), actual_calls=len(receipts)))
        ledger.store.freeze_tree(root)
        current = ledger.status()['state']
        if current['lease'] and current['lease']['token'] == lease['token']:
            ledger.fail(lease['token'], kind='data', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    main()
